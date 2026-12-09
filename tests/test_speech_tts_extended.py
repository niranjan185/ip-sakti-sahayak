"""Extended TTS and Spoken Answer Composition Test Suite (Phase 7 Task 7.4.4).

Verifies:
1. Synthesis request validation: 2000-character boundary, empty text, speed bounding (0.5 to 2.0).
2. Mock provider behavior: deterministic audio output, is_mock=True, provider_id='mock'.
3. Provider error and timeout simulations.
4. Spoken answer composition: DisclaimerPlacement.SEPARATE, BEFORE, and NONE.
5. Multi-segment bounded partitioning for long answers.
6. API endpoint integration:
   - GET /api/v1/speech/disclaimer (200 with localized text, 422 for unsupported language).
   - POST /api/v1/speech/compose (200 with bounded segments and disclaimer metadata).
   - POST /api/v1/speech/synthesize (200 with audio_base64 WAV).
   - Unauthenticated 401 rejection for protected endpoints.
"""

import base64
import os
import pytest
from unittest.mock import patch

from backend.app.core.config import get_settings
from backend.app.main import app
from backend.app.schemas.auth import AuthenticatedPrincipal
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    AudioMimeType,
    DisclaimerPlacement,
    SpeechProcessingStatus,
    SpokenAnswerCompositionRequest,
    SynthesisRequest,
    SynthesisResponse,
    VoiceGender,
)
from backend.app.services.auth.account_service import UserAccountService
from backend.app.services.auth.jwt_service import create_access_token
from backend.app.services.orchestration.persistence import SQLiteWorkflowStateStore
from backend.app.services.speech.exceptions import (
    AudioValidationError,
    ProviderInferenceError,
    ProviderTimeoutError,
    UnsupportedLanguageError,
)
from backend.app.services.speech.mock_provider import MockTextToSpeechProvider
from backend.app.services.speech.service import SpeechService
from backend.app.services.speech.spoken_answer_composer import SpokenAnswerComposer
from backend.app.services.speech.spoken_disclaimers import SpokenDisclaimerService
from backend.app.services.speech.spoken_text_formatter import SpokenTextFormatter
from tests.test_api_security import ASGISyncClient, run_coro


@pytest.fixture(autouse=True)
def clean_speech_rate_limits():
    """Reset rate limiter state before each test."""
    from backend.app.middleware.rate_limit import RateLimitingMiddleware
    RateLimitingMiddleware.reset_all()
    yield
    RateLimitingMiddleware.reset_all()


@pytest.fixture
def auth_context(tmp_path):
    """Provide isolated authenticated user with token and patched account service."""
    db_file = str(tmp_path / "tts_auth_test.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    svc = UserAccountService(persistence_store=store)

    user = svc.create_user("tts_tester", "TestPass!123", "TTS Tester", role="researcher")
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


@pytest.fixture
def speech_service():
    return SpeechService()


# -----------------------------------------------------------------------------
# 1. Synthesis Request Validation & Bounds
# -----------------------------------------------------------------------------

def test_synthesis_empty_text_rejection(speech_service: SpeechService):
    with pytest.raises(AudioValidationError, match="cannot be empty"):
        run_coro(
            speech_service.synthesize(
                text="   ",
                language=LanguageCode.ENGLISH,
                bypass_enabled_check=True,
            )
        )


def test_synthesis_2000_char_boundary(speech_service: SpeechService):
    oversized = "A" * 2001
    with pytest.raises(AudioValidationError, match="exceeds maximum synthesis limit of 2,000 characters"):
        run_coro(
            speech_service.synthesize(
                text=oversized,
                language=LanguageCode.ENGLISH,
                bypass_enabled_check=True,
            )
        )


def test_synthesis_speed_bounding(speech_service: SpeechService):
    with pytest.raises(AudioValidationError, match="must be between 0.5 and 2.0"):
        run_coro(
            speech_service.synthesize(
                text="Valid legal text.",
                language=LanguageCode.ENGLISH,
                speed=0.2,
                bypass_enabled_check=True,
            )
        )

    with pytest.raises(AudioValidationError, match="must be between 0.5 and 2.0"):
        run_coro(
            speech_service.synthesize(
                text="Valid legal text.",
                language=LanguageCode.ENGLISH,
                speed=2.5,
                bypass_enabled_check=True,
            )
        )


def test_synthesis_mock_success(speech_service: SpeechService):
    resp = run_coro(
        speech_service.synthesize(
            text="Section 3(p) excludes traditional knowledge.",
            language=LanguageCode.HINDI,
            voice_gender=VoiceGender.FEMALE,
            speed=1.0,
            bypass_enabled_check=True,
        )
    )
    assert resp.status == SpeechProcessingStatus.SUCCESS
    assert resp.is_mock is True
    assert resp.provider_id == "mock"
    assert resp.mime_type == AudioMimeType.WAV
    assert len(resp.audio_base64) > 100

    # Verify base64 decodes into valid RIFF WAV bytes
    raw_bytes = base64.b64decode(resp.audio_base64)
    assert raw_bytes[:4] == b"RIFF"
    assert raw_bytes[8:12] == b"WAVE"


def test_synthesis_mock_error_and_timeout():
    mock_tts = MockTextToSpeechProvider()

    # Test simulated timeout
    mock_tts.configure_simulation(simulate_timeout=True, timeout_seconds=1.5)
    with pytest.raises(ProviderTimeoutError):
        run_coro(mock_tts.synthesize("Text", LanguageCode.ENGLISH))

    # Test simulated inference error
    mock_tts.configure_simulation(simulate_error=True, error_message="Inference crashed")
    with pytest.raises(ProviderInferenceError, match="Inference crashed"):
        run_coro(mock_tts.synthesize("Text", LanguageCode.ENGLISH))


# -----------------------------------------------------------------------------
# 2. Spoken Answer Composition & Segmentation
# -----------------------------------------------------------------------------

def test_composer_separate_disclaimer():
    composer = SpokenAnswerComposer()
    req = SpokenAnswerCompositionRequest(
        text="### Statutory Position:\nUnder Section 3(p), traditional knowledge cannot be patented.",
        language=LanguageCode.ENGLISH,
        disclaimer_placement=DisclaimerPlacement.SEPARATE,
        max_segment_chars=1200,
    )
    result = composer.compose_spoken_answer(req)
    assert result.disclaimer_placement == DisclaimerPlacement.SEPARATE
    assert len(result.segments) >= 1
    # Separate placement: answer segments do not contain the disclaimer
    assert "Legal Disclaimer." not in result.segments[0]
    assert "Statutory Position" in result.segments[0]
    # Disclaimer is accessible separately
    assert "Legal Disclaimer." in result.disclaimer_text
    assert len(result.disclaimer_segments) >= 1


def test_composer_before_disclaimer():
    composer = SpokenAnswerComposer()
    req = SpokenAnswerCompositionRequest(
        text="Under Section 3(p), traditional knowledge cannot be patented.",
        language=LanguageCode.ENGLISH,
        disclaimer_placement=DisclaimerPlacement.BEFORE,
        max_segment_chars=1200,
    )
    result = composer.compose_spoken_answer(req)
    assert result.disclaimer_placement == DisclaimerPlacement.BEFORE
    # Leading segment must contain the disclaimer
    assert "Legal Disclaimer." in result.segments[0]
    # Trailing segment contains the answer
    assert any("Section 3(p)" in seg for seg in result.segments)


def test_composer_none_disclaimer():
    composer = SpokenAnswerComposer()
    req = SpokenAnswerCompositionRequest(
        text="Under Section 3(p), traditional knowledge cannot be patented.",
        language=LanguageCode.ENGLISH,
        disclaimer_placement=DisclaimerPlacement.NONE,
        max_segment_chars=1200,
    )
    result = composer.compose_spoken_answer(req)
    assert result.disclaimer_placement == DisclaimerPlacement.NONE
    assert "Legal Disclaimer." not in result.speech_text
    assert "Section 3(p)" in result.speech_text


def test_composer_bounded_segmentation():
    composer = SpokenAnswerComposer()
    # 3 paragraphs of legal text
    p1 = "Paragraph 1: Section 3(p) exclusions under Indian Patents Act 1970. " * 8
    p2 = "Paragraph 2: Section 6 approval under Biological Diversity Act 2002. " * 8
    p3 = "Paragraph 3: Article 27.3(b) TRIPS international intellectual property frameworks. " * 8
    full_text = f"{p1}\n\n{p2}\n\n{p3}"

    req = SpokenAnswerCompositionRequest(
        text=full_text,
        language=LanguageCode.ENGLISH,
        disclaimer_placement=DisclaimerPlacement.SEPARATE,
        max_segment_chars=800,
    )
    result = composer.compose_spoken_answer(req)
    assert len(result.segments) >= 3
    for seg in result.segments:
        assert len(seg) <= 800
        assert len(seg) > 0


# -----------------------------------------------------------------------------
# 3. API Endpoint Integration Tests
# -----------------------------------------------------------------------------

def test_api_disclaimer_endpoint_success(client, auth_context):
    resp = client.get(
        "/api/v1/speech/disclaimer?language=hi",
        headers=auth_context["headers"],
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["language"] == "hi"
    assert "वैधानिक अस्वीकरण" in data["disclaimer_text"]
    assert data["human_reviewed"] is False
    assert "pending_formal_human_advocate_review" in data["review_status"]
    assert len(data["semantic_points"]) == 5


def test_api_disclaimer_unsupported_language(client, auth_context):
    resp = client.get(
        "/api/v1/speech/disclaimer?language=fr",
        headers=auth_context["headers"],
    )
    assert resp.status_code == 422
    assert "Invalid or unsupported language code" in resp.json()["detail"]


def test_api_compose_endpoint_success(client, auth_context):
    resp = client.post(
        "/api/v1/speech/compose",
        headers=auth_context["headers"],
        json_data={
            "text": "### Statutory Analysis:\nSection 3(p) excludes traditional knowledge.",
            "language": "te",
            "disclaimer_placement": "separate",
            "max_segment_chars": 1200,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["language"] == "te"
    assert data["disclaimer_placement"] == "separate"
    assert len(data["segments"]) >= 1
    assert "చట్టపరమైన నిరాకరణ" in data["disclaimer_text"]
    assert data["segment_count"] == len(data["segments"])


def test_api_synthesize_endpoint_success(client, auth_context):
    settings = get_settings()
    orig = settings.SPEECH_ENABLED
    try:
        settings.SPEECH_ENABLED = True
        resp = client.post(
            "/api/v1/speech/synthesize",
            headers=auth_context["headers"],
            json_data={
                "text": "Section 3(p) excludes traditional knowledge.",
                "language": "en",
                "voice_gender": "female",
                "speed": 1.0,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_mock"] is True
        assert data["provider_id"] == "mock"
        assert len(data["audio_base64"]) > 50
    finally:
        settings.SPEECH_ENABLED = orig


def test_api_endpoints_unauthenticated_rejection(client):
    # Missing Bearer token on compose
    resp = client.post(
        "/api/v1/speech/compose",
        json_data={"text": "Hello", "language": "en"},
    )
    assert resp.status_code == 401

    # Missing Bearer token on disclaimer
    resp = client.get("/api/v1/speech/disclaimer?language=en")
    assert resp.status_code == 401

    # Missing Bearer token on synthesize
    resp = client.post(
        "/api/v1/speech/synthesize",
        json_data={"text": "Hello", "language": "en"},
    )
    assert resp.status_code == 401
