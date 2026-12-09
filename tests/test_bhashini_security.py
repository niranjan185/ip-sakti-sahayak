"""Security, SSRF defense, privacy, and credential leakage prevention tests for Bhashini integration."""

import logging
from unittest.mock import AsyncMock, patch
import pytest

from backend.app.core.config import get_settings
from backend.app.schemas.multilingual import LanguageCode
from backend.app.services.speech.exceptions import (
    ProviderInferenceError,
    ProviderUnavailableError,
)
from backend.app.services.speech.providers.bhashini.client import BhashiniHttpClient
from backend.app.services.speech.providers.bhashini.config_client import BhashiniConfigClient
from backend.app.services.speech.providers.bhashini.inference_client import BhashiniInferenceClient
from backend.app.services.speech.providers.bhashini.provider import BhashiniSpeechToTextProvider
from backend.app.services.speech.providers.bhashini.ssrf_validator import (
    BhashiniSSRFValidator,
    SSRFValidationError,
)
from tests.test_api_security import run_coro


# -----------------------------------------------------------------------------
# 1. SSRF Protection & Target Validation
# -----------------------------------------------------------------------------

def test_ssrf_validator_accepts_valid_bhashini_endpoints():
    """Validator accepts official Bhashini and Dhruva HTTPS endpoints."""
    validator = BhashiniSSRFValidator()

    valid_urls = [
        "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline",
        "https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
        "https://bhashini.gov.in/api/v1/compute",
        "https://sub.ulcacontrib.org/v1/test",
    ]
    for url in valid_urls:
        assert validator.validate_url(url) == url


def test_ssrf_validator_rejects_insecure_http_scheme():
    """Insecure HTTP URLs are strictly forbidden."""
    validator = BhashiniSSRFValidator()
    with pytest.raises(SSRFValidationError) as exc:
        validator.validate_url("http://dhruva-api.bhashini.gov.in/services/inference")
    assert "Insecure scheme 'http'" in str(exc.value)


def test_ssrf_validator_rejects_loopback_and_localhost():
    """Loopback addresses and localhost aliases are rejected."""
    validator = BhashiniSSRFValidator()

    loopbacks = [
        "https://localhost/services/inference",
        "https://127.0.0.1/services/inference",
        "https://127.0.0.1:443/services/inference",
        "https://broadcasthost/leak",
    ]
    for url in loopbacks:
        with pytest.raises(SSRFValidationError):
            validator.validate_url(url)


def test_ssrf_validator_rejects_private_cloud_metadata_and_lan_ips():
    """Private IP ranges and cloud metadata endpoints (169.254.169.254) are rejected."""
    validator = BhashiniSSRFValidator()

    private_targets = [
        "https://10.0.0.1/services/inference",
        "https://192.168.1.50/api",
        "https://172.16.0.1/compute",
        "https://169.254.169.254/latest/meta-data/",
    ]
    for url in private_targets:
        with pytest.raises(SSRFValidationError):
            validator.validate_url(url)


def test_ssrf_validator_rejects_untrusted_arbitrary_domains():
    """Arbitrary external domains not in the Bhashini allowlist are rejected."""
    validator = BhashiniSSRFValidator()

    untrusted = [
        "https://evil-attacker.com/dhruva-api.bhashini.gov.in",
        "https://google.com/search",
        "https://webhook.site/abc-123",
        "https://api.github.com/repos",
    ]
    for url in untrusted:
        with pytest.raises(SSRFValidationError) as exc:
            validator.validate_url(url)
        assert "not in the approved Bhashini host allowlist" in str(exc.value)


def test_ssrf_validator_rejects_non_standard_ports():
    """HTTPS endpoints with non-standard ports (e.g. 8080, 8443) are rejected."""
    validator = BhashiniSSRFValidator()
    with pytest.raises(SSRFValidationError) as exc:
        validator.validate_url("https://dhruva-api.bhashini.gov.in:8080/services/inference")
    assert "Non-standard port" in str(exc.value)


# -----------------------------------------------------------------------------
# 2. Credential Protection & Redaction
# -----------------------------------------------------------------------------

def test_credentials_redacted_from_client_logs(caplog):
    """Client debug logging must mask Authorization tokens and ULCA API keys."""
    caplog.set_level(logging.DEBUG)

    mock_httpx = AsyncMock()
    mock_resp = AsyncMock()
    mock_resp.status_code = 200
    mock_resp.is_error = False
    mock_resp.headers = {"content-length": "50"}
    mock_resp.json = lambda: {"status": "ok"}
    mock_httpx.post.return_value = mock_resp

    client = BhashiniHttpClient(client=mock_httpx)

    secret_key = "super_secret_ulca_key_99999"
    secret_auth = "Bearer secret_inference_token_88888"

    run_coro(
        client.post_json(
            url="https://dhruva-api.bhashini.gov.in/test",
            headers={"ulcaApiKey": secret_key, "Authorization": secret_auth, "Accept": "application/json"},
            payload={"test": 1},
        )
    )

    log_output = caplog.text
    # Secret values must NEVER appear in logs
    assert secret_key not in log_output
    assert secret_auth not in log_output
    assert "***" in log_output


# -----------------------------------------------------------------------------
# 3. Guard Flags: No Network Calls When Disabled or Missing Credentials
# -----------------------------------------------------------------------------

def test_no_external_calls_when_external_flag_disabled():
    """No external HTTP network calls are made when SPEECH_EXTERNAL_ENABLED=False."""
    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        settings.SPEECH_EXTERNAL_ENABLED = False
        settings.BHASHINI_USER_ID = "uid"
        settings.BHASHINI_ULCA_API_KEY = "key"

        mock_http = AsyncMock()
        provider = BhashiniSpeechToTextProvider(
            config_client=BhashiniConfigClient(http_client=mock_http),
        )

        with pytest.raises(ProviderUnavailableError) as exc:
            run_coro(provider.transcribe(b"dummy_wav_bytes", LanguageCode.HINDI))

        assert "SPEECH_EXTERNAL_ENABLED=False" in str(exc.value)
        # Verify ZERO calls reached the network client
        assert mock_http.post_json.call_count == 0
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key


def test_no_external_calls_when_credentials_missing():
    """No external HTTP network calls are made when credentials are empty."""
    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        settings.SPEECH_EXTERNAL_ENABLED = True
        settings.BHASHINI_USER_ID = None
        settings.BHASHINI_ULCA_API_KEY = None

        mock_http = AsyncMock()
        provider = BhashiniSpeechToTextProvider(
            config_client=BhashiniConfigClient(http_client=mock_http),
        )

        with pytest.raises(ProviderUnavailableError) as exc:
            run_coro(provider.transcribe(b"dummy_wav_bytes", LanguageCode.HINDI))

        assert "credentials not configured" in str(exc.value)
        assert mock_http.post_json.call_count == 0
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key


# -----------------------------------------------------------------------------
# 4. Oversized Provider Response Ceiling
# -----------------------------------------------------------------------------

def test_oversized_provider_response_rejected():
    """Provider response exceeding 15 MB safety ceiling raises ProviderInferenceError."""
    mock_httpx = AsyncMock()
    mock_resp = AsyncMock()
    mock_resp.headers = {"content-length": str(20 * 1024 * 1024)}  # 20 MB > 15 MB
    mock_httpx.post.return_value = mock_resp

    client = BhashiniHttpClient(client=mock_httpx)

    with pytest.raises(ProviderInferenceError) as exc:
        run_coro(
            client.post_json(
                url="https://dhruva-api.bhashini.gov.in/test",
                headers={},
                payload={},
            )
        )
    assert "safety ceiling" in str(exc.value)
