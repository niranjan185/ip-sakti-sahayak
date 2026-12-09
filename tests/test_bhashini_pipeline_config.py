"""Tests for Bhashini ULCA pipeline configuration resolution, discovery, and caching."""

import time
from unittest.mock import AsyncMock, patch
import pytest

from backend.app.core.config import get_settings
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import VoiceGender
from backend.app.services.speech.exceptions import (
    ProviderInferenceError,
    ProviderUnavailableError,
    UnsupportedLanguageError,
)
from backend.app.services.speech.providers.bhashini.client import BhashiniHttpClient
from backend.app.services.speech.providers.bhashini.config_client import (
    BhashiniConfigClient,
    ResolvedPipelineConfig,
)
from backend.app.services.speech.providers.bhashini.pipeline_resolver import BhashiniPipelineResolver
from backend.app.services.speech.providers.bhashini.ssrf_validator import BhashiniSSRFValidator
from tests.test_api_security import run_coro


@pytest.fixture
def mock_http_client():
    client = BhashiniHttpClient()
    client.post_json = AsyncMock()
    return client


@pytest.fixture
def valid_asr_config_response():
    return {
        "pipelineResponseConfig": [
            {
                "taskType": "asr",
                "config": [
                    {
                        "serviceId": "ai4bharat/conformer-hi",
                        "modelId": "model-asr-hi-001",
                        "language": {"sourceLanguage": "hi"},
                    }
                ],
            }
        ],
        "pipelineInferenceAPIEndPoint": {
            "callbackUrl": "https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
            "inferenceApiKey": {
                "name": "Authorization",
                "value": "mock_inference_token_xyz_123",
            },
            "isAsync": False,
        },
    }


@pytest.fixture
def valid_tts_config_response():
    return {
        "pipelineResponseConfig": [
            {
                "taskType": "tts",
                "config": [
                    {
                        "serviceId": "ai4bharat/vits-te",
                        "modelId": "model-tts-te-001",
                        "language": {"sourceLanguage": "te"},
                        "supportedVoices": ["female", "male"],
                    }
                ],
            }
        ],
        "pipelineInferenceAPIEndPoint": {
            "callbackUrl": "https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
            "inferenceApiKey": {
                "name": "Authorization",
                "value": "mock_inference_token_tts_456",
            },
            "isAsync": False,
        },
    }


# -----------------------------------------------------------------------------
# 1. Pipeline Resolver Tests
# -----------------------------------------------------------------------------

def test_pipeline_resolver_language_support():
    """Pipeline resolver recognizes all 6 scheduled languages and rejects unsupported ones."""
    resolver = BhashiniPipelineResolver()

    for lang in [
        LanguageCode.ENGLISH,
        LanguageCode.HINDI,
        LanguageCode.TELUGU,
        LanguageCode.TAMIL,
        LanguageCode.KANNADA,
        LanguageCode.MALAYALAM,
    ]:
        assert resolver.is_language_supported(lang) is True

    assert resolver.is_language_supported(LanguageCode.UNKNOWN) is False

    with pytest.raises(UnsupportedLanguageError):
        resolver.resolve_stt_pipeline_id(LanguageCode.UNKNOWN)

    with pytest.raises(UnsupportedLanguageError):
        resolver.resolve_tts_pipeline_id(LanguageCode.UNKNOWN)


def test_pipeline_resolver_precedence_and_mapping():
    """Specific language pipeline mappings take precedence over fallback default ID."""
    resolver = BhashiniPipelineResolver(
        stt_pipelines={"hi": "p_stt_hi_custom", "te": "p_stt_te_custom"},
        tts_pipelines={"ta": "p_tts_ta_custom"},
        default_pipeline_id="p_default_fallback",
    )

    # Explicit mappings
    assert resolver.resolve_stt_pipeline_id(LanguageCode.HINDI) == "p_stt_hi_custom"
    assert resolver.resolve_stt_pipeline_id(LanguageCode.TELUGU) == "p_stt_te_custom"
    assert resolver.resolve_tts_pipeline_id(LanguageCode.TAMIL) == "p_tts_ta_custom"

    # Fallback to default
    assert resolver.resolve_stt_pipeline_id(LanguageCode.KANNADA) == "p_default_fallback"
    assert resolver.resolve_tts_pipeline_id(LanguageCode.ENGLISH) == "p_default_fallback"


# -----------------------------------------------------------------------------
# 2. Config Client Credentials & Flags Guards
# -----------------------------------------------------------------------------

def test_config_client_fails_when_external_calls_disabled():
    """Config discovery must raise ProviderUnavailableError when SPEECH_EXTERNAL_ENABLED=False."""
    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        settings.SPEECH_EXTERNAL_ENABLED = False
        settings.BHASHINI_USER_ID = "valid_user_id"
        settings.BHASHINI_ULCA_API_KEY = "valid_api_key"

        client = BhashiniConfigClient()
        with pytest.raises(ProviderUnavailableError) as exc:
            run_coro(client.get_pipeline_config("asr", LanguageCode.HINDI))
        assert "SPEECH_EXTERNAL_ENABLED=False" in str(exc.value)
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key


def test_config_client_fails_when_credentials_missing():
    """Config discovery must raise ProviderUnavailableError when API key or User ID is missing."""
    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        settings.SPEECH_EXTERNAL_ENABLED = True
        settings.BHASHINI_USER_ID = None
        settings.BHASHINI_ULCA_API_KEY = None

        client = BhashiniConfigClient()
        with pytest.raises(ProviderUnavailableError) as exc:
            run_coro(client.get_pipeline_config("asr", LanguageCode.HINDI))
        assert "credentials not configured" in str(exc.value)
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key


# -----------------------------------------------------------------------------
# 3. Successful Pipeline Config & Response Parsing
# -----------------------------------------------------------------------------

def test_config_client_successful_asr_resolution(mock_http_client, valid_asr_config_response):
    """Successful config response resolves service ID, model ID, callback URL, and auth header."""
    mock_http_client.post_json.return_value = valid_asr_config_response

    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        settings.SPEECH_EXTERNAL_ENABLED = True
        settings.BHASHINI_USER_ID = "test_user_123"
        settings.BHASHINI_ULCA_API_KEY = "test_key_456"

        client = BhashiniConfigClient(http_client=mock_http_client)
        cfg = run_coro(client.get_pipeline_config("asr", LanguageCode.HINDI, pipeline_id="p_hindi_stt"))

        assert isinstance(cfg, ResolvedPipelineConfig)
        assert cfg.task_type == "asr"
        assert cfg.language == LanguageCode.HINDI
        assert cfg.service_id == "ai4bharat/conformer-hi"
        assert cfg.model_id == "model-asr-hi-001"
        assert cfg.callback_url == "https://dhruva-api.bhashini.gov.in/services/inference/pipeline"
        assert cfg.auth_header_name == "Authorization"
        assert cfg.auth_header_value == "mock_inference_token_xyz_123"
        assert cfg.is_async is False

        # Verify call arguments sent to HTTP client
        mock_http_client.post_json.assert_called_once()
        args, kwargs = mock_http_client.post_json.call_args
        headers = kwargs.get("headers", {})
        payload = kwargs.get("payload", {})
        assert headers["userID"] == "test_user_123"
        assert headers["ulcaApiKey"] == "test_key_456"
        assert payload["pipelineRequestConfig"]["pipelineId"] == "p_hindi_stt"
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key


def test_config_client_successful_tts_resolution(mock_http_client, valid_tts_config_response):
    """Successful TTS config response resolves voices and TTS service parameters."""
    mock_http_client.post_json.return_value = valid_tts_config_response

    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        settings.SPEECH_EXTERNAL_ENABLED = True
        settings.BHASHINI_USER_ID = "test_user_123"
        settings.BHASHINI_ULCA_API_KEY = "test_key_456"

        client = BhashiniConfigClient(http_client=mock_http_client)
        cfg = run_coro(client.get_pipeline_config("tts", LanguageCode.TELUGU))

        assert cfg.task_type == "tts"
        assert cfg.language == LanguageCode.TELUGU
        assert cfg.service_id == "ai4bharat/vits-te"
        assert VoiceGender.FEMALE in cfg.supported_voices
        assert VoiceGender.MALE in cfg.supported_voices
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key


# -----------------------------------------------------------------------------
# 4. In-Memory Caching & Eviction
# -----------------------------------------------------------------------------

def test_config_client_in_memory_caching(mock_http_client, valid_asr_config_response):
    """Repeated calls for same task and language return cached config without extra HTTP calls."""
    mock_http_client.post_json.return_value = valid_asr_config_response

    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        settings.SPEECH_EXTERNAL_ENABLED = True
        settings.BHASHINI_USER_ID = "u"
        settings.BHASHINI_ULCA_API_KEY = "k"

        client = BhashiniConfigClient(http_client=mock_http_client, cache_ttl_seconds=3600.0)

        cfg1 = run_coro(client.get_pipeline_config("asr", LanguageCode.HINDI))
        cfg2 = run_coro(client.get_pipeline_config("asr", LanguageCode.HINDI))

        assert cfg1 is cfg2
        # Only 1 HTTP call executed due to cache hit
        assert mock_http_client.post_json.call_count == 1

        # Clear cache and verify subsequent call makes a new request
        client.clear_cache()
        cfg3 = run_coro(client.get_pipeline_config("asr", LanguageCode.HINDI))
        assert mock_http_client.post_json.call_count == 2
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key


def test_config_client_cache_ttl_expiration(mock_http_client, valid_asr_config_response):
    """Expired cache entry triggers fresh HTTP discovery request."""
    mock_http_client.post_json.return_value = valid_asr_config_response

    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        settings.SPEECH_EXTERNAL_ENABLED = True
        settings.BHASHINI_USER_ID = "u"
        settings.BHASHINI_ULCA_API_KEY = "k"

        # Ultra-short TTL of 0.05 seconds
        client = BhashiniConfigClient(http_client=mock_http_client, cache_ttl_seconds=0.05)
        run_coro(client.get_pipeline_config("asr", LanguageCode.HINDI))
        assert mock_http_client.post_json.call_count == 1

        time.sleep(0.06)  # Wait for expiration

        run_coro(client.get_pipeline_config("asr", LanguageCode.HINDI))
        assert mock_http_client.post_json.call_count == 2
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key


# -----------------------------------------------------------------------------
# 5. Malformed Response & Missing Tasks
# -----------------------------------------------------------------------------

def test_config_client_missing_task_in_response(mock_http_client):
    """Response missing requested taskType raises UnsupportedLanguageError."""
    # Response has translation instead of asr
    mock_http_client.post_json.return_value = {
        "pipelineResponseConfig": [
            {
                "taskType": "translation",
                "config": [{"serviceId": "nmt-001"}],
            }
        ],
        "pipelineInferenceAPIEndPoint": {
            "callbackUrl": "https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
        },
    }

    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        settings.SPEECH_EXTERNAL_ENABLED = True
        settings.BHASHINI_USER_ID = "u"
        settings.BHASHINI_ULCA_API_KEY = "k"

        client = BhashiniConfigClient(http_client=mock_http_client)
        with pytest.raises(UnsupportedLanguageError):
            run_coro(client.get_pipeline_config("asr", LanguageCode.HINDI))
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key


def test_config_client_missing_endpoint_info(mock_http_client):
    """Response missing pipelineInferenceAPIEndPoint raises ProviderInferenceError."""
    mock_http_client.post_json.return_value = {
        "pipelineResponseConfig": [
            {
                "taskType": "asr",
                "config": [{"serviceId": "ai4bharat/conformer-hi"}],
            }
        ]
        # Missing pipelineInferenceAPIEndPoint
    }

    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        settings.SPEECH_EXTERNAL_ENABLED = True
        settings.BHASHINI_USER_ID = "u"
        settings.BHASHINI_ULCA_API_KEY = "k"

        client = BhashiniConfigClient(http_client=mock_http_client)
        with pytest.raises(ProviderInferenceError) as exc:
            run_coro(client.get_pipeline_config("asr", LanguageCode.HINDI))
        assert "pipelineInferenceAPIEndPoint" in str(exc.value)
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key
