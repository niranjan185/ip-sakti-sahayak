"""Comprehensive end-to-end provider tests for Bhashini STT and TTS engines."""

import base64
from unittest.mock import AsyncMock, patch
import pytest

from backend.app.core.config import get_settings
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    AudioMimeType,
    SpeechCapabilitiesResponse,
    SpeechProcessingStatus,
    SynthesisResponse,
    TranscriptionResponse,
    VoiceGender,
)
from backend.app.services.speech.exceptions import (
    ProviderInferenceError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    UnsupportedLanguageError,
)
from backend.app.services.speech.providers.bhashini.circuit_breaker import BhashiniCircuitBreaker
from backend.app.services.speech.providers.bhashini.client import BhashiniHttpClient
from backend.app.services.speech.providers.bhashini.config_client import (
    BhashiniConfigClient,
    ResolvedPipelineConfig,
)
from backend.app.services.speech.providers.bhashini.inference_client import BhashiniInferenceClient
from backend.app.services.speech.providers.bhashini.provider import (
    BhashiniSpeechToTextProvider,
    BhashiniTextToSpeechProvider,
)
from backend.app.services.speech.providers.bhashini.response_parser import BhashiniResponseParser
from backend.app.services.speech.registry import SpeechProviderRegistry
from backend.app.services.speech.service import SpeechService
from tests.test_api_security import ASGISyncClient, run_coro
from tests.test_speech_foundation import generate_test_wav


@pytest.fixture
def mock_asr_compute_response():
    return {
        "pipelineResponse": [
            {
                "taskType": "asr",
                "output": [
                    {
                        "source": "क्या पेटेंट अधिनियम की धारा 3(p) के तहत पारंपरिक आयुर्वेदिक ज्ञान का पेटेंट कराया जा सकता है?",
                        "confidence": 0.942,
                    }
                ],
                "config": {"serviceId": "ai4bharat/conformer-hi"},
            }
        ]
    }


@pytest.fixture
def mock_tts_compute_response():
    # 1 second valid WAV
    wav_bytes = generate_test_wav(1.0)
    b64_audio = base64.b64encode(wav_bytes).decode("ascii")
    return {
        "pipelineResponse": [
            {
                "taskType": "tts",
                "audio": [
                    {
                        "audioContent": b64_audio,
                        "audioFormat": "wav",
                    }
                ],
            }
        ]
    }


@pytest.fixture
def mock_resolved_asr_config():
    return ResolvedPipelineConfig(
        task_type="asr",
        language=LanguageCode.HINDI,
        service_id="ai4bharat/conformer-hi",
        model_id="m1",
        callback_url="https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
        auth_header_name="Authorization",
        auth_header_value="test_token_123",
        is_async=False,
    )


@pytest.fixture
def mock_resolved_tts_config():
    return ResolvedPipelineConfig(
        task_type="tts",
        language=LanguageCode.HINDI,
        service_id="ai4bharat/vits-hi",
        model_id="m2",
        callback_url="https://dhruva-api.bhashini.gov.in/services/inference/pipeline",
        auth_header_name="Authorization",
        auth_header_value="test_token_456",
        is_async=False,
        supported_voices=[VoiceGender.FEMALE, VoiceGender.MALE],
    )


# -----------------------------------------------------------------------------
# 1. Bhashini STT Provider Execution
# -----------------------------------------------------------------------------

def test_bhashini_stt_transcription_success(mock_resolved_asr_config, mock_asr_compute_response):
    """Bhashini STT provider successfully executes ASR and extracts transcript with confidence."""
    mock_config_client = AsyncMock()
    mock_config_client.get_pipeline_config.return_value = mock_resolved_asr_config

    mock_http_client = AsyncMock()
    mock_http_client.post_json.return_value = mock_asr_compute_response

    inference_client = BhashiniInferenceClient(http_client=mock_http_client)
    provider = BhashiniSpeechToTextProvider(
        config_client=mock_config_client,
        inference_client=inference_client,
    )

    wav_bytes = generate_test_wav(1.5)
    resp = run_coro(
        provider.transcribe(
            audio_bytes=wav_bytes,
            language=LanguageCode.HINDI,
            duration_seconds=1.5,
        )
    )

    assert isinstance(resp, TranscriptionResponse)
    assert resp.provider_id == "bhashini"
    assert resp.is_mock is False
    assert resp.status == SpeechProcessingStatus.SUCCESS
    assert "पारंपरिक आयुर्वेदिक ज्ञान" in resp.transcript
    assert resp.confidence == 0.942
    assert resp.duration_seconds == 1.5


def test_bhashini_stt_missing_confidence_no_fabrication(mock_resolved_asr_config):
    """When Bhashini output omits confidence, response sets confidence=None without fabrication."""
    response_no_confidence = {
        "pipelineResponse": [
            {
                "taskType": "asr",
                "output": [
                    {
                        "source": "Kannada legal transcript",
                        # NO confidence field
                    }
                ],
            }
        ]
    }

    mock_config_client = AsyncMock()
    mock_config_client.get_pipeline_config.return_value = mock_resolved_asr_config

    mock_http_client = AsyncMock()
    mock_http_client.post_json.return_value = response_no_confidence

    provider = BhashiniSpeechToTextProvider(
        config_client=mock_config_client,
        inference_client=BhashiniInferenceClient(http_client=mock_http_client),
    )

    wav_bytes = generate_test_wav(1.0)
    resp = run_coro(provider.transcribe(wav_bytes, language=LanguageCode.KANNADA))

    assert resp.transcript == "Kannada legal transcript"
    # Invariant: confidence must be None, NOT fabricated 1.0 or 0.98!
    assert resp.confidence is None


def test_bhashini_stt_empty_transcript_handling(mock_resolved_asr_config):
    """Provider handles empty or whitespace-only transcript without crashing."""
    response_empty = {
        "pipelineResponse": [
            {
                "taskType": "asr",
                "output": [{"source": "   "}],
            }
        ]
    }

    mock_config_client = AsyncMock()
    mock_config_client.get_pipeline_config.return_value = mock_resolved_asr_config
    mock_http_client = AsyncMock()
    mock_http_client.post_json.return_value = response_empty

    provider = BhashiniSpeechToTextProvider(
        config_client=mock_config_client,
        inference_client=BhashiniInferenceClient(http_client=mock_http_client),
    )

    wav_bytes = generate_test_wav(1.0)
    resp = run_coro(provider.transcribe(wav_bytes, language=LanguageCode.MALAYALAM))
    assert resp.transcript == ""


# -----------------------------------------------------------------------------
# 2. Bhashini TTS Provider Execution
# -----------------------------------------------------------------------------

def test_bhashini_tts_synthesis_success(mock_resolved_tts_config, mock_tts_compute_response):
    """Bhashini TTS provider synthesizes text and returns valid base64 audio payload."""
    mock_config_client = AsyncMock()
    mock_config_client.get_pipeline_config.return_value = mock_resolved_tts_config

    mock_http_client = AsyncMock()
    mock_http_client.post_json.return_value = mock_tts_compute_response

    provider = BhashiniTextToSpeechProvider(
        config_client=mock_config_client,
        inference_client=BhashiniInferenceClient(http_client=mock_http_client),
    )

    resp = run_coro(
        provider.synthesize(
            text="धारा 3(p) के तहत पारंपरिक ज्ञान पेटेंट योग्य नहीं है।",
            language=LanguageCode.HINDI,
            voice_gender=VoiceGender.FEMALE,
            speed=1.0,
        )
    )

    assert isinstance(resp, SynthesisResponse)
    assert resp.provider_id == "bhashini"
    assert resp.is_mock is False
    assert resp.mime_type == AudioMimeType.WAV
    assert resp.status == SpeechProcessingStatus.SUCCESS

    decoded_wav = base64.b64decode(resp.audio_base64)
    assert decoded_wav.startswith(b"RIFF")
    assert b"WAVE" in decoded_wav[:12]


def test_bhashini_tts_corrupt_base64_rejected(mock_resolved_tts_config):
    """Corrupt or non-base64 audio response raises ProviderInferenceError."""
    corrupt_response = {
        "pipelineResponse": [
            {
                "taskType": "tts",
                "audio": [{"audioContent": "!!! This is not valid base64 !!!"}],
            }
        ]
    }

    mock_config_client = AsyncMock()
    mock_config_client.get_pipeline_config.return_value = mock_resolved_tts_config
    mock_http_client = AsyncMock()
    mock_http_client.post_json.return_value = corrupt_response

    provider = BhashiniTextToSpeechProvider(
        config_client=mock_config_client,
        inference_client=BhashiniInferenceClient(http_client=mock_http_client),
    )

    with pytest.raises(ProviderInferenceError) as exc:
        run_coro(provider.synthesize("Test legal text", LanguageCode.HINDI))
    assert "Failed to decode base64" in str(exc.value)


# -----------------------------------------------------------------------------
# 3. Asynchronous Pipeline Polling
# -----------------------------------------------------------------------------

def test_bhashini_async_pipeline_polling_success(mock_resolved_asr_config, mock_asr_compute_response):
    """Asynchronous pipeline pending state polls until status completed."""
    # 1. Config declares async
    mock_resolved_asr_config.is_async = True

    # 2. Initial compute call returns job ID and status pending
    initial_compute_resp = {
        "jobId": "job_bhashini_async_999",
        "status": "pending",
        "pollUrl": "https://dhruva-api.bhashini.gov.in/services/inference/status",
        "pollInterval": 0.01,
    }

    # 3. Polling GET returns completed result
    mock_http_client = AsyncMock()
    mock_http_client.post_json.return_value = initial_compute_resp
    mock_http_client.get_json.return_value = mock_asr_compute_response

    mock_config_client = AsyncMock()
    mock_config_client.get_pipeline_config.return_value = mock_resolved_asr_config

    provider = BhashiniSpeechToTextProvider(
        config_client=mock_config_client,
        inference_client=BhashiniInferenceClient(http_client=mock_http_client),
    )

    wav_bytes = generate_test_wav(1.0)
    resp = run_coro(provider.transcribe(wav_bytes, LanguageCode.HINDI))

    assert resp.status == SpeechProcessingStatus.SUCCESS
    assert "पारंपरिक" in resp.transcript
    mock_http_client.get_json.assert_called_once()


def test_bhashini_async_pipeline_polling_timeout(mock_resolved_asr_config):
    """Async pipeline that never completes raises ProviderTimeoutError after deadline."""
    mock_resolved_asr_config.is_async = True

    initial_compute_resp = {
        "jobId": "job_bhashini_async_timeout",
        "status": "pending",
        "pollUrl": "https://dhruva-api.bhashini.gov.in/services/inference/status",
        "pollInterval": 0.02,
    }

    mock_http_client = AsyncMock()
    mock_http_client.post_json.return_value = initial_compute_resp
    # Continually returns pending
    mock_http_client.get_json.return_value = {"status": "pending"}

    mock_config_client = AsyncMock()
    mock_config_client.get_pipeline_config.return_value = mock_resolved_asr_config

    inference_client = BhashiniInferenceClient(http_client=mock_http_client)
    # Monkeypatch tight 0.05s timeout for testing
    inference_client._poll_async_result = lambda initial_response, config: BhashiniInferenceClient._poll_async_result(
        inference_client, initial_response, config, max_duration_seconds=0.05
    )

    provider = BhashiniSpeechToTextProvider(
        config_client=mock_config_client,
        inference_client=inference_client,
    )

    wav_bytes = generate_test_wav(1.0)
    with pytest.raises(ProviderTimeoutError) as exc:
        run_coro(provider.transcribe(wav_bytes, LanguageCode.HINDI))
    assert "timed out" in str(exc.value)


# -----------------------------------------------------------------------------
# 4. Registry Integration & Independent Selection
# -----------------------------------------------------------------------------

def test_registry_registers_both_mock_and_bhashini():
    """SpeechProviderRegistry lists both 'mock' and 'bhashini' for STT and TTS."""
    registry = SpeechProviderRegistry()

    assert "mock" in registry.list_stt_providers()
    assert "bhashini" in registry.list_stt_providers()

    assert "mock" in registry.list_tts_providers()
    assert "bhashini" in registry.list_tts_providers()

    stt_bhashini = registry.get_stt_provider("bhashini")
    assert isinstance(stt_bhashini, BhashiniSpeechToTextProvider)
    assert stt_bhashini.is_mock is False

    tts_bhashini = registry.get_tts_provider("bhashini")
    assert isinstance(tts_bhashini, BhashiniTextToSpeechProvider)
    assert tts_bhashini.is_mock is False


def test_registry_independent_selection():
    """STT can be set to 'bhashini' while TTS remains 'mock', and vice versa."""
    registry = SpeechProviderRegistry()

    registry.set_active_stt_provider("bhashini")
    registry.set_active_tts_provider("mock")

    assert registry.get_stt_provider().provider_id == "bhashini"
    assert registry.get_tts_provider().provider_id == "mock"

    registry.set_active_stt_provider("mock")
    registry.set_active_tts_provider("bhashini")

    assert registry.get_stt_provider().provider_id == "mock"
    assert registry.get_tts_provider().provider_id == "bhashini"


# -----------------------------------------------------------------------------
# 5. Dynamic Capabilities & Safety Invariants
# -----------------------------------------------------------------------------

def test_capabilities_reports_readiness_without_leaking_secrets():
    """GET /api/v1/speech/capabilities exposes operational state without secrets."""
    settings = get_settings()
    orig_ext = settings.SPEECH_EXTERNAL_ENABLED
    orig_uid = settings.BHASHINI_USER_ID
    orig_key = settings.BHASHINI_ULCA_API_KEY
    try:
        # Case 1: Unconfigured
        settings.SPEECH_EXTERNAL_ENABLED = False
        settings.BHASHINI_USER_ID = None
        settings.BHASHINI_ULCA_API_KEY = None

        client = ASGISyncClient()
        resp = client.get("/api/v1/speech/capabilities")
        assert resp.status_code == 200
        data = resp.json()

        assert data["speech_external_enabled"] is False
        assert data["bhashini_configured"] is False
        assert data["active_stt_provider"] == "mock"
        assert "available_providers" in data
        assert "bhashini" in data["available_providers"]

        # Crucial: No secret keys in response!
        resp_text = resp.text
        assert "BHASHINI_ULCA_API_KEY" not in resp_text
        assert "BHASHINI_USER_ID" not in resp_text
        assert "secret" not in resp_text.lower()
    finally:
        settings.SPEECH_EXTERNAL_ENABLED = orig_ext
        settings.BHASHINI_USER_ID = orig_uid
        settings.BHASHINI_ULCA_API_KEY = orig_key


def test_legal_safety_invariant_zero_blind_submission():
    """Core Invariant: Bhashini STT transcript is returned for review; NEVER auto-submitted to query."""
    settings = get_settings()
    orig_sp = settings.SPEECH_PROVIDER
    try:
        settings.SPEECH_PROVIDER = "bhashini"

        # Mock STT provider response
        mock_provider = AsyncMock()
        mock_provider.provider_id = "bhashini"
        mock_provider.is_mock = False
        mock_provider.transcribe.return_value = TranscriptionResponse(
            transcript="Can traditional knowledge be patented?",
            language=LanguageCode.ENGLISH,
            confidence=0.95,
            provider_id="bhashini",
            is_mock=False,
        )

        service = SpeechService()
        service.registry.register_stt_provider(mock_provider)

        wav_bytes = generate_test_wav(1.0)
        resp = run_coro(
            service.transcribe(
                audio_bytes=wav_bytes,
                language=LanguageCode.ENGLISH,
                provider_id="bhashini",
                bypass_enabled_check=True,
            )
        )

        assert isinstance(resp, TranscriptionResponse)
        assert resp.transcript == "Can traditional knowledge be patented?"
        assert resp.provider_id == "bhashini"
        # Asserts no legal query fields exist
        assert not hasattr(resp, "citations")
        assert not hasattr(resp, "claims")
        assert not hasattr(resp, "jurisdiction")
    finally:
        settings.SPEECH_PROVIDER = orig_sp
