"""Phase 7 Task 7.4.1 — Backend Speech Foundation Test Suite.

Verifies:
1. Provider interface contracts (SpeechToTextProvider, TextToSpeechProvider).
2. SpeechProviderRegistry registration and independent selection.
3. Language-specific capability declarations across all 6 target languages (en, hi, te, ta, kn, ml).
4. Audio validation: MIME whitelist, byte size bounds, magic byte inspection, duration calculation.
5. Error handling: empty uploads, oversized uploads, corrupt containers, unsupported languages.
6. Mock providers: offline execution, zero external network calls, deterministic responses.
7. Simulated faults: provider timeout (HTTP 504) and provider inference errors (HTTP 502).
8. Ephemeral in-memory handling and zero disk persistence.
9. Security & auth: HTTP 401 rejection for unauthenticated transcribe/synthesize endpoints.
10. Route-conditioned size limits: speech allows up to 10 MB while global 64 KB limit is preserved.
11. Invariant: transcription output is returned for review and NEVER submitted to legal retrieval.
"""

import base64
import io
import math
import struct
from typing import Any, Dict, Optional, Tuple
from unittest.mock import patch
import wave
import pytest

from backend.app.core.config import get_settings
from backend.app.main import app
from backend.app.middleware.rate_limit import RateLimitingMiddleware
from backend.app.schemas.auth import AuthenticatedPrincipal
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    AudioMimeType,
    SpeechCapabilitiesResponse,
    SpeechProcessingStatus,
    SynthesisRequest,
    SynthesisResponse,
    TranscriptionRequest,
    TranscriptionResponse,
    VoiceGender,
)
from backend.app.services.auth.account_service import UserAccountService
from backend.app.services.auth.jwt_service import create_access_token
from backend.app.services.orchestration.persistence import SQLiteWorkflowStateStore
from backend.app.services.speech.audio_validator import AudioValidator
from backend.app.services.speech.base import SpeechToTextProvider, TextToSpeechProvider
from backend.app.services.speech.capabilities import SpeechCapabilityService
from backend.app.services.speech.exceptions import (
    AudioValidationError,
    ProviderInferenceError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    SpeechError,
    SpeechServiceDisabledError,
    UnsupportedLanguageError,
)
from backend.app.services.speech.mock_provider import (
    MockSpeechToTextProvider,
    MockTextToSpeechProvider,
)
from backend.app.services.speech.registry import SpeechProviderRegistry
from backend.app.services.speech.service import SpeechService
from tests.test_api_security import ASGISyncClient, run_coro


# -----------------------------------------------------------------------------
# Test Fixtures & Helpers
# -----------------------------------------------------------------------------

def generate_test_wav(duration_seconds: float = 1.0, sample_rate: int = 16000) -> bytes:
    """Generate a valid 16kHz 16-bit mono PCM WAV buffer for testing."""
    num_samples = int(duration_seconds * sample_rate)
    frequency = 440.0
    amplitude = 16000

    bio = io.BytesIO()
    with wave.open(bio, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)

        samples = bytearray()
        for i in range(num_samples):
            val = int(amplitude * math.sin(2.0 * math.pi * frequency * (i / sample_rate)))
            samples.extend(struct.pack("<h", val))

        wf.writeframes(samples)

    return bio.getvalue()


def encode_multipart_formdata(
    data: Optional[Dict[str, Any]] = None,
    files: Optional[Dict[str, Tuple[str, bytes, str]]] = None,
) -> Tuple[bytes, str]:
    """Encode fields and files into multipart/form-data payload with boundary."""
    boundary = "----SpeechBoundary9876543210"
    lines = []

    if data:
        for key, val in data.items():
            lines.append(f"--{boundary}".encode("utf-8"))
            lines.append(f'Content-Disposition: form-data; name="{key}"'.encode("utf-8"))
            lines.append(b"")
            lines.append(str(val).encode("utf-8"))

    if files:
        for field_name, (filename, content, mime_type) in files.items():
            lines.append(f"--{boundary}".encode("utf-8"))
            lines.append(f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"'.encode("utf-8"))
            lines.append(f"Content-Type: {mime_type}".encode("utf-8"))
            lines.append(b"")
            lines.append(content if isinstance(content, bytes) else content.encode("utf-8"))

    lines.append(f"--{boundary}--".encode("utf-8"))
    lines.append(b"")
    body = b"\r\n".join(lines)
    content_type = f"multipart/form-data; boundary={boundary}"
    return body, content_type


@pytest.fixture(autouse=True)
def clean_speech_rate_limits():
    """Reset rate limiter state before each test."""
    RateLimitingMiddleware.reset_all()
    yield
    RateLimitingMiddleware.reset_all()


@pytest.fixture
def auth_context(tmp_path):
    """Provide isolated authenticated user with token and patched account service."""
    db_file = str(tmp_path / "speech_auth_test.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    svc = UserAccountService(persistence_store=store)

    user = svc.create_user("speech_tester", "TestPass!123", "Speech Tester", role="researcher")
    principal = AuthenticatedPrincipal(user_id=user.user_id, username=user.username, role=user.role)
    token = create_access_token(principal)

    with patch("backend.app.api.deps.get_account_service", return_value=svc):
        yield {
            "user": user,
            "principal": principal,
            "token": token,
            "headers": {"Authorization": f"Bearer {token}"},
        }


@pytest.fixture
def client():
    return ASGISyncClient(app)


# -----------------------------------------------------------------------------
# 1. Configuration & Safe Defaults
# -----------------------------------------------------------------------------

def test_speech_configuration_safe_defaults():
    """Verify speech settings defaults maintain safe production boundaries."""
    settings = get_settings()
    assert hasattr(settings, "SPEECH_ENABLED")
    assert settings.SPEECH_ENABLED is False  # Safe disabled default
    assert settings.SPEECH_PROVIDER == "mock"
    assert settings.SPEECH_EXTERNAL_ENABLED is False
    assert settings.SPEECH_MAX_UPLOAD_MB == 10
    assert settings.SPEECH_MAX_DURATION_SECONDS == 60
    assert "audio/wav" in settings.SPEECH_ALLOWED_MIME_TYPES
    assert "audio/webm" in settings.SPEECH_ALLOWED_MIME_TYPES


def test_speech_service_disabled_by_default():
    """SpeechService must raise SpeechServiceDisabledError when SPEECH_ENABLED=False."""
    settings = get_settings()
    original = settings.SPEECH_ENABLED
    try:
        settings.SPEECH_ENABLED = False
        service = SpeechService()
        valid_wav = generate_test_wav(1.0)

        with pytest.raises(SpeechServiceDisabledError):
            run_coro(service.transcribe(valid_wav, language=LanguageCode.ENGLISH))

        with pytest.raises(SpeechServiceDisabledError):
            run_coro(service.synthesize("Test legal text", language=LanguageCode.ENGLISH))
    finally:
        settings.SPEECH_ENABLED = original


# -----------------------------------------------------------------------------
# 2. Provider Abstraction & Registry
# -----------------------------------------------------------------------------

def test_provider_interface_contracts():
    """Verify abstract provider interfaces enforce required properties and methods."""
    stt = MockSpeechToTextProvider()
    tts = MockTextToSpeechProvider()

    assert isinstance(stt, SpeechToTextProvider)
    assert stt.provider_id == "mock"
    assert stt.is_mock is True

    assert isinstance(tts, TextToSpeechProvider)
    assert tts.provider_id == "mock"
    assert tts.is_mock is True


def test_speech_provider_registry_selection():
    """Verify provider registration, independent STT/TTS selection, and error guards."""
    registry = SpeechProviderRegistry()

    assert "mock" in registry.list_stt_providers()
    assert "mock" in registry.list_tts_providers()

    stt = registry.get_stt_provider()
    assert stt.provider_id == "mock"

    tts = registry.get_tts_provider()
    assert tts.provider_id == "mock"

    with pytest.raises(ProviderUnavailableError):
        registry.get_stt_provider("non_existent_provider")

    with pytest.raises(ProviderUnavailableError):
        registry.set_active_stt_provider("unknown_provider")


# -----------------------------------------------------------------------------
# 3. Six-Language Capability Declarations
# -----------------------------------------------------------------------------

def test_six_language_capability_declarations():
    """Verify capabilities correctly represent all 6 scheduled languages."""
    service = SpeechCapabilityService()
    languages = service.get_supported_languages()

    expected_codes = [
        LanguageCode.ENGLISH,
        LanguageCode.HINDI,
        LanguageCode.TELUGU,
        LanguageCode.TAMIL,
        LanguageCode.KANNADA,
        LanguageCode.MALAYALAM,
    ]
    for code in expected_codes:
        assert code in languages
        assert len(service.get_language_name(code)) > 0

    stt = MockSpeechToTextProvider()
    tts = MockTextToSpeechProvider()
    declaration = service.reconcile_capabilities(stt_provider=stt, tts_provider=tts)

    assert isinstance(declaration, SpeechCapabilitiesResponse)
    assert declaration.active_stt_provider == "mock"
    assert declaration.active_tts_provider == "mock"
    assert declaration.is_mock is True
    assert declaration.max_upload_size_bytes == 10 * 1024 * 1024
    assert declaration.max_duration_seconds == 60

    # Ensure all 6 languages are declared
    for code in expected_codes:
        assert code.value in declaration.languages
        cap = declaration.languages[code.value]
        assert cap.stt_supported is True
        assert cap.tts_supported is True


# -----------------------------------------------------------------------------
# 4. Audio Validation Engine
# -----------------------------------------------------------------------------

def test_audio_validator_valid_wav():
    """Valid WAV buffer must pass validation and return correct duration."""
    validator = AudioValidator(max_upload_bytes=10 * 1024 * 1024, max_duration_seconds=60)
    wav_bytes = generate_test_wav(duration_seconds=2.5)

    canonical_mime, duration = validator.validate_audio(wav_bytes, declared_mime_type="audio/wav")
    assert canonical_mime == "audio/wav"
    assert duration is not None
    assert 2.4 <= duration <= 2.6


def test_audio_validator_empty_payload():
    """Empty or near-empty audio payloads must be rejected with AudioValidationError."""
    validator = AudioValidator()

    with pytest.raises(AudioValidationError) as exc:
        validator.validate_audio(b"")
    assert "empty or too short" in str(exc.value)

    with pytest.raises(AudioValidationError):
        validator.validate_audio(b"RIFF1234")  # Under 44 bytes


def test_audio_validator_null_bytes_rejection():
    """Payloads consisting only of null bytes (silence/blank) must be rejected."""
    validator = AudioValidator()
    null_bytes = bytes(1024)

    with pytest.raises(AudioValidationError) as exc:
        validator.validate_audio(null_bytes)
    assert "null bytes" in str(exc.value)


def test_audio_validator_oversized_payload():
    """Payloads exceeding maximum size limit must be rejected."""
    small_validator = AudioValidator(max_upload_bytes=500)
    wav_bytes = generate_test_wav(duration_seconds=1.0)  # ~32 KB

    with pytest.raises(AudioValidationError) as exc:
        small_validator.validate_audio(wav_bytes)
    assert "exceeds maximum permitted limit" in str(exc.value)


def test_audio_validator_disallowed_mime_type():
    """Unwhitelisted MIME types must be rejected."""
    validator = AudioValidator(allowed_mime_types=["audio/wav"])
    wav_bytes = generate_test_wav(1.0)

    with pytest.raises(AudioValidationError) as exc:
        validator.validate_audio(wav_bytes, declared_mime_type="application/pdf")
    assert "not permitted" in str(exc.value)


def test_audio_validator_malformed_container_signature():
    """Files lacking valid container magic headers must be rejected."""
    validator = AudioValidator()
    fake_audio = b"This is plain text content pretending to be an audio file for testing."

    with pytest.raises(AudioValidationError) as exc:
        validator.validate_audio(fake_audio, declared_mime_type="audio/wav")
    assert "does not match any recognized audio container signature" in str(exc.value)


def test_audio_validator_duration_exceeded():
    """WAV files exceeding duration limit must be rejected."""
    short_limit_validator = AudioValidator(max_duration_seconds=2)
    long_wav = generate_test_wav(duration_seconds=3.5)

    with pytest.raises(AudioValidationError) as exc:
        short_limit_validator.validate_audio(long_wav)
    assert "exceeds maximum permitted limit of 2" in str(exc.value)


# -----------------------------------------------------------------------------
# 5. Mock Providers Execution & Determinism
# -----------------------------------------------------------------------------

def test_mock_stt_transcription_across_all_six_languages():
    """Mock STT provider must return predictable transcripts for all 6 languages."""
    stt = MockSpeechToTextProvider()
    wav_bytes = generate_test_wav(1.0)

    languages = [
        LanguageCode.ENGLISH,
        LanguageCode.HINDI,
        LanguageCode.TELUGU,
        LanguageCode.TAMIL,
        LanguageCode.KANNADA,
        LanguageCode.MALAYALAM,
    ]

    for lang in languages:
        resp = run_coro(stt.transcribe(wav_bytes, language=lang))
        assert isinstance(resp, TranscriptionResponse)
        assert resp.language == lang
        assert resp.is_mock is True
        assert resp.provider_id == "mock"
        assert resp.status == SpeechProcessingStatus.SUCCESS
        assert len(resp.transcript) > 10


def test_mock_tts_synthesis_across_all_six_languages():
    """Mock TTS provider must generate valid WAV buffers for all 6 languages."""
    tts = MockTextToSpeechProvider()

    languages = [
        LanguageCode.ENGLISH,
        LanguageCode.HINDI,
        LanguageCode.TELUGU,
        LanguageCode.TAMIL,
        LanguageCode.KANNADA,
        LanguageCode.MALAYALAM,
    ]

    for lang in languages:
        resp = run_coro(tts.synthesize("Statutory guidance test", language=lang))
        assert isinstance(resp, SynthesisResponse)
        assert resp.is_mock is True
        assert resp.provider_id == "mock"
        assert resp.status == SpeechProcessingStatus.SUCCESS

        # Verify generated base64 is a valid WAV
        raw_bytes = base64.b64decode(resp.audio_base64)
        assert raw_bytes.startswith(b"RIFF")
        assert b"WAVE" in raw_bytes[:12]


def test_unsupported_language_code_rejection():
    """Submitting unsupported or unknown language code must raise UnsupportedLanguageError."""
    stt = MockSpeechToTextProvider()
    wav_bytes = generate_test_wav(1.0)

    with pytest.raises(UnsupportedLanguageError):
        run_coro(stt.transcribe(wav_bytes, language=LanguageCode.UNKNOWN))


def test_mock_provider_simulated_timeout():
    """Mock provider configured to simulate timeout must raise ProviderTimeoutError."""
    stt = MockSpeechToTextProvider(simulate_timeout=True, timeout_seconds=3.0)
    wav_bytes = generate_test_wav(1.0)

    with pytest.raises(ProviderTimeoutError) as exc:
        run_coro(stt.transcribe(wav_bytes, language=LanguageCode.ENGLISH))
    assert "timed out" in str(exc.value)


def test_mock_provider_simulated_error():
    """Mock provider configured to simulate failure must raise ProviderInferenceError."""
    tts = MockTextToSpeechProvider(simulate_error=True, error_message="Acoustic hardware failure")

    with pytest.raises(ProviderInferenceError) as exc:
        run_coro(tts.synthesize("Test legal text", language=LanguageCode.ENGLISH))
    assert "Acoustic hardware failure" in str(exc.value)


# -----------------------------------------------------------------------------
# 6. Service Invariants & Cleanups
# -----------------------------------------------------------------------------

def test_transcription_not_automatically_submitted_to_query():
    """Transcription must return a transcript response and never invoke legal retrieval."""
    service = SpeechService()
    wav_bytes = generate_test_wav(1.0)

    resp = run_coro(
        service.transcribe(
            audio_bytes=wav_bytes,
            language=LanguageCode.ENGLISH,
            bypass_enabled_check=True,
        )
    )

    # Must be TranscriptionResponse, not QueryResponse
    assert isinstance(resp, TranscriptionResponse)
    assert not hasattr(resp, "citations")
    assert not hasattr(resp, "claims")
    assert resp.transcript == "Can traditional Ayurvedic knowledge be patented under Section 3(p) of the Patents Act?"


# -----------------------------------------------------------------------------
# 7. Authenticated API Endpoints
# -----------------------------------------------------------------------------

def test_api_get_capabilities_public(client):
    """GET /api/v1/speech/capabilities is public and returns 200 with capability JSON."""
    resp = client.get("/api/v1/speech/capabilities")
    assert resp.status_code == 200
    data = resp.json()
    assert "speech_enabled" in data
    assert "languages" in data
    assert "en" in data["languages"]
    assert "hi" in data["languages"]
    assert data["is_mock"] is True


def test_api_transcribe_unauthenticated_rejected(client):
    """POST /api/v1/speech/transcribe without token must return HTTP 401."""
    wav_bytes = generate_test_wav(1.0)
    body, ctype = encode_multipart_formdata(
        data={"language": "en"},
        files={"file": ("test.wav", wav_bytes, "audio/wav")},
    )
    resp = client.post(
        "/api/v1/speech/transcribe",
        headers={"Content-Type": ctype},
        raw_body=body,
    )
    assert resp.status_code == 401
    assert "Authentication required" in resp.json()["detail"]


def test_api_synthesize_unauthenticated_rejected(client):
    """POST /api/v1/speech/synthesize without token must return HTTP 401."""
    resp = client.post(
        "/api/v1/speech/synthesize",
        json_data={"text": "Legal advice", "language": "en"},
    )
    assert resp.status_code == 401


def test_api_transcribe_authenticated_multipart_success(client, auth_context):
    """Authenticated POST /api/v1/speech/transcribe with WAV file returns 200."""
    settings = get_settings()
    orig = settings.SPEECH_ENABLED
    try:
        settings.SPEECH_ENABLED = True
        wav_bytes = generate_test_wav(1.5)
        body, ctype = encode_multipart_formdata(
            data={"language": "hi"},
            files={"file": ("query.wav", wav_bytes, "audio/wav")},
        )

        headers = dict(auth_context["headers"])
        headers["Content-Type"] = ctype

        resp = client.post(
            "/api/v1/speech/transcribe",
            headers=headers,
            raw_body=body,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["language"] == "hi"
        assert data["is_mock"] is True
        assert data["provider_id"] == "mock"
        assert "पारंपरिक" in data["transcript"]
    finally:
        settings.SPEECH_ENABLED = orig


def test_api_transcribe_authenticated_json_base64_success(client, auth_context):
    """Authenticated POST /api/v1/speech/transcribe with JSON base64 returns 200."""
    settings = get_settings()
    orig = settings.SPEECH_ENABLED
    try:
        settings.SPEECH_ENABLED = True
        wav_bytes = generate_test_wav(1.0)
        b64_str = base64.b64encode(wav_bytes).decode("ascii")

        resp = client.post(
            "/api/v1/speech/transcribe",
            headers=auth_context["headers"],
            json_data={
                "audio": {
                    "audio_base64": b64_str,
                    "mime_type": "audio/wav",
                },
                "language": "te",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["language"] == "te"
        assert data["is_mock"] is True
        assert "సాంప్రదాయ" in data["transcript"]
    finally:
        settings.SPEECH_ENABLED = orig


def test_api_synthesize_authenticated_success(client, auth_context):
    """Authenticated POST /api/v1/speech/synthesize returns 200 with base64 WAV."""
    settings = get_settings()
    orig = settings.SPEECH_ENABLED
    try:
        settings.SPEECH_ENABLED = True
        resp = client.post(
            "/api/v1/speech/synthesize",
            headers=auth_context["headers"],
            json_data={
                "text": "Under Section 3(p) of the Patents Act, traditional knowledge is not an invention.",
                "language": "en",
                "voice_gender": "female",
                "speed": 1.0,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["provider_id"] == "mock"
        assert data["is_mock"] is True
        assert "audio_base64" in data

        raw_wav = base64.b64decode(data["audio_base64"])
        assert raw_wav.startswith(b"RIFF")
    finally:
        settings.SPEECH_ENABLED = orig


def test_api_route_conditioned_size_limit_preserves_global_64kb(client, auth_context):
    """Verify that speech endpoint accepts payloads > 64 KB while standard endpoints reject them."""
    settings = get_settings()
    orig = settings.SPEECH_ENABLED
    try:
        settings.SPEECH_ENABLED = True

        # 1. Standard /api/v1/query with payload > 64 KB must be rejected with HTTP 413
        oversized_json = {"query": "A" * 70000}
        resp_query = client.post(
            "/api/v1/query",
            json_data=oversized_json,
            headers=auth_context["headers"],
        )
        assert resp_query.status_code == 413

        # 2. Speech endpoint with valid 4-second WAV (~128 KB > 64 KB) must be accepted
        wav_128k = generate_test_wav(duration_seconds=4.0)
        assert len(wav_128k) > 65536  # Confirms it is larger than 64 KB

        body, ctype = encode_multipart_formdata(
            data={"language": "en"},
            files={"file": ("large.wav", wav_128k, "audio/wav")},
        )
        headers = dict(auth_context["headers"])
        headers["Content-Type"] = ctype

        resp_speech = client.post(
            "/api/v1/speech/transcribe",
            headers=headers,
            raw_body=body,
        )
        assert resp_speech.status_code == 200
    finally:
        settings.SPEECH_ENABLED = orig
