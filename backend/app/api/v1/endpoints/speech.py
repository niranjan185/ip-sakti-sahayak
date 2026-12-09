"""API endpoints for speech recognition, synthesis, and capability inspection."""

import base64
import logging
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)

from backend.app.api.deps import get_current_principal
from backend.app.schemas.auth import AuthenticatedPrincipal
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    ComposedSpokenAnswer,
    SpeechCapabilitiesResponse,
    SpokenAnswerCompositionRequest,
    SpokenDisclaimerResponse,
    SynthesisRequest,
    SynthesisResponse,
    TranscriptionRequest,
    TranscriptionResponse,
)
from backend.app.services.speech.exceptions import (
    AudioValidationError,
    ProviderInferenceError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    SpeechServiceDisabledError,
    UnsupportedLanguageError,
)
from backend.app.services.speech.service import SpeechService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/speech", tags=["Speech Interface"])

# Singleton speech service instance
_speech_service: Optional[SpeechService] = None


async def get_speech_service() -> SpeechService:
    """Dependency provider for speech service."""
    global _speech_service
    if _speech_service is None:
        _speech_service = SpeechService()
    return _speech_service


@router.get(
    "/capabilities",
    response_model=SpeechCapabilitiesResponse,
    summary="Inspect multilingual speech capabilities and active providers",
)
async def get_capabilities(
    speech_service: SpeechService = Depends(get_speech_service),
) -> SpeechCapabilitiesResponse:
    """Return language-by-language support declarations for STT and TTS across active providers."""
    return speech_service.get_capabilities(enforce_enabled=False)


@router.post(
    "/transcribe",
    response_model=TranscriptionResponse,
    summary="Transcribe speech audio into text for user review",
)
async def transcribe_audio(
    request: Request,
    file: Optional[UploadFile] = File(None, description="Multipart audio file upload"),
    language: Optional[str] = Form(None, description="Language code for speech (e.g. 'en', 'hi')"),
    enable_punctuation: bool = Form(True, description="Enable formatted punctuation"),
    domain_bias: Optional[str] = Form("legal_ayurveda", description="Domain context hint"),
    json_request: Optional[TranscriptionRequest] = None,
    current_principal: AuthenticatedPrincipal = Depends(get_current_principal),
    speech_service: SpeechService = Depends(get_speech_service),
) -> TranscriptionResponse:
    """Transcribe speech audio into text.

    CRITICAL LEGAL INVARIANT:
    The returned transcript is delivered strictly to the user for review and editing.
    It is NEVER automatically submitted to the legal query pipeline.
    """
    audio_bytes: Optional[bytes] = None
    declared_mime: Optional[str] = None
    target_language = LanguageCode.ENGLISH

    # 1. Parse from multipart form upload if provided
    if file is not None:
        declared_mime = file.content_type
        audio_bytes = await file.read()
        if language:
            try:
                target_language = LanguageCode(language.strip().lower())
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=f"Invalid or unsupported language code '{language}'.",
                )
    # 2. Parse from JSON body if multipart was not used
    else:
        try:
            body = await request.json()
            if body and "audio" in body and body["audio"] and "audio_base64" in body["audio"]:
                b64_str = body["audio"]["audio_base64"]
                declared_mime = body["audio"].get("mime_type", "audio/wav")
                try:
                    audio_bytes = base64.b64decode(b64_str)
                except Exception:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Malformed base64 audio encoding.",
                    )
                if "language" in body and body["language"]:
                    try:
                        target_language = LanguageCode(body["language"].strip().lower())
                    except ValueError:
                        raise HTTPException(
                            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                            detail=f"Invalid or unsupported language code '{body['language']}'.",
                        )
                enable_punctuation = body.get("enable_punctuation", True)
                domain_bias = body.get("domain_bias", "legal_ayurveda")
        except Exception as e:
            if isinstance(e, HTTPException):
                raise e

    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No audio payload provided. Provide an audio file via multipart form or JSON audio_base64.",
        )

    try:
        response = await speech_service.transcribe(
            audio_bytes=audio_bytes,
            language=target_language,
            declared_mime_type=declared_mime,
            enable_punctuation=enable_punctuation,
            domain_bias=domain_bias,
        )
        return response
    except AudioValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=e.detail)
    except UnsupportedLanguageError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=e.detail)
    except ProviderTimeoutError as e:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=e.detail)
    except SpeechServiceDisabledError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=e.detail)
    except ProviderUnavailableError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=e.detail)
    except ProviderInferenceError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=e.detail)
    except Exception as e:
        logger.exception("Unexpected error during speech transcription: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during speech transcription.",
        )


@router.post(
    "/synthesize",
    response_model=SynthesisResponse,
    summary="Synthesize written legal text into spoken audio",
)
async def synthesize_speech(
    request: SynthesisRequest,
    current_principal: AuthenticatedPrincipal = Depends(get_current_principal),
    speech_service: SpeechService = Depends(get_speech_service),
) -> SynthesisResponse:
    """Synthesize verified text into a spoken audio buffer."""
    try:
        return await speech_service.synthesize(
            text=request.text,
            language=request.language,
            voice_gender=request.voice_gender,
            speed=request.speed,
        )
    except AudioValidationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=e.detail)
    except UnsupportedLanguageError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=e.detail)
    except ProviderTimeoutError as e:
        raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=e.detail)
    except SpeechServiceDisabledError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=e.detail)
    except ProviderUnavailableError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=e.detail)
    except ProviderInferenceError as e:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=e.detail)
    except Exception as e:
        logger.exception("Unexpected error during speech synthesis: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error during speech synthesis.",
        )


@router.get(
    "/disclaimer",
    response_model=SpokenDisclaimerResponse,
    summary="Retrieve localized spoken legal disclaimer",
)
async def get_spoken_disclaimer(
    language: Optional[str] = None,
    domain: Optional[str] = Query(default="general", description="Regulatory or legal domain"),
    current_principal: AuthenticatedPrincipal = Depends(get_current_principal),
    speech_service: SpeechService = Depends(get_speech_service),
) -> SpokenDisclaimerResponse:
    """Retrieve deterministic localized legal disclaimer for speech synthesis."""
    target_lang = LanguageCode.ENGLISH
    if language:
        try:
            target_lang = LanguageCode(language.strip().lower())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid or unsupported language code '{language}'.",
            )
    try:
        return speech_service.get_spoken_disclaimer(language=target_lang, domain=domain)
    except UnsupportedLanguageError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=e.detail)
    except Exception as e:
        logger.exception("Unexpected error retrieving spoken disclaimer: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error retrieving spoken disclaimer.",
        )


@router.post(
    "/compose",
    response_model=ComposedSpokenAnswer,
    summary="Format and compose a legal answer for sequential TTS playback",
)
async def compose_spoken_answer(
    request: SpokenAnswerCompositionRequest,
    current_principal: AuthenticatedPrincipal = Depends(get_current_principal),
    speech_service: SpeechService = Depends(get_speech_service),
) -> ComposedSpokenAnswer:
    """Format markdown answer, apply localized disclaimer, and partition into bounded segments."""
    try:
        return speech_service.compose_spoken_answer(request=request)
    except UnsupportedLanguageError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=e.detail)
    except Exception as e:
        logger.exception("Unexpected error composing spoken answer: %s", str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal server error composing spoken answer.",
        )

