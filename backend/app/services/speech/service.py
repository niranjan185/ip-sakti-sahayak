"""High-level speech service orchestrator.

Coordinates audio validation, provider selection, ephemeral file cleanup,
and error handling. Enforces the invariant that recognized transcripts
are returned strictly for user review and never automatically dispatched to legal retrieval.
"""

import gc
import logging
from typing import List, Optional

from backend.app.core.config import get_settings
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    ComposedSpokenAnswer,
    SpeechCapabilitiesResponse,
    SpokenAnswerCompositionRequest,
    SpokenDisclaimerResponse,
    SynthesisResponse,
    TranscriptionResponse,
    VoiceGender,
)
from backend.app.services.speech.audio_validator import AudioValidator
from backend.app.services.speech.capabilities import SpeechCapabilityService
from backend.app.services.speech.exceptions import (
    AudioValidationError,
    SpeechServiceDisabledError,
)
from backend.app.services.speech.registry import SpeechProviderRegistry
from backend.app.services.speech.spoken_answer_composer import SpokenAnswerComposer
from backend.app.services.speech.spoken_disclaimers import SpokenDisclaimerService
from backend.app.services.speech.spoken_text_formatter import SpokenTextFormatter

logger = logging.getLogger(__name__)


class SpeechService:
    """Service orchestrating audio validation and speech inference."""

    def __init__(
        self,
        registry: Optional[SpeechProviderRegistry] = None,
        validator: Optional[AudioValidator] = None,
        capability_service: Optional[SpeechCapabilityService] = None,
        formatter: Optional[SpokenTextFormatter] = None,
        disclaimer_service: Optional[SpokenDisclaimerService] = None,
        composer: Optional[SpokenAnswerComposer] = None,
    ):
        self.registry = registry or SpeechProviderRegistry.get_instance()
        self.validator = validator or AudioValidator()
        self.capability_service = capability_service or SpeechCapabilityService()
        self.formatter = formatter or SpokenTextFormatter()
        self.disclaimer_service = disclaimer_service or SpokenDisclaimerService()
        self.composer = composer or SpokenAnswerComposer(
            formatter=self.formatter,
            disclaimer_service=self.disclaimer_service,
        )

    def _ensure_speech_enabled(self) -> None:
        """Verify that the speech subsystem is active in application configuration."""
        settings = get_settings()
        if not getattr(settings, "SPEECH_ENABLED", False):
            raise SpeechServiceDisabledError()

    def get_capabilities(self, enforce_enabled: bool = False) -> SpeechCapabilitiesResponse:
        """Return declaration of supported languages and active providers."""
        if enforce_enabled:
            self._ensure_speech_enabled()

        stt_provider = self.registry.get_stt_provider()
        tts_provider = self.registry.get_tts_provider()
        return self.capability_service.reconcile_capabilities(
            stt_provider=stt_provider,
            tts_provider=tts_provider,
        )

    async def transcribe(
        self,
        audio_bytes: bytes,
        language: LanguageCode,
        declared_mime_type: Optional[str] = None,
        enable_punctuation: bool = True,
        domain_bias: Optional[str] = "legal_ayurveda",
        provider_id: Optional[str] = None,
        bypass_enabled_check: bool = False,
        **kwargs,
    ) -> TranscriptionResponse:
        """Validate audio, execute transcription via active provider, and ensure memory cleanup.

        NOTE: The resulting transcript is returned solely for user inspection and editing.
        It is NEVER automatically submitted to the legal query pipeline.
        """
        if not bypass_enabled_check:
            self._ensure_speech_enabled()

        if isinstance(language, str):
            language = LanguageCode(language.strip().lower())

        # 1. Validate audio format, size, duration, and magic bytes
        canonical_mime, duration_seconds = self.validator.validate_audio(
            audio_bytes=audio_bytes,
            declared_mime_type=declared_mime_type,
        )

        # 2. Resolve active STT provider
        provider = self.registry.get_stt_provider(provider_id=provider_id)

        # 3. Execute transcription with guaranteed ephemeral cleanup
        try:
            logger.info(
                "Executing STT transcription: provider=%s, language=%s, byte_size=%d",
                provider.provider_id,
                language.value,
                len(audio_bytes),
            )
            response = await provider.transcribe(
                audio_bytes=audio_bytes,
                language=language,
                mime_type=canonical_mime,
                enable_punctuation=enable_punctuation,
                domain_bias=domain_bias,
                duration_seconds=duration_seconds,
                **kwargs,
            )
            if duration_seconds is not None and response.duration_seconds is None:
                response.duration_seconds = duration_seconds
            return response
        finally:
            # Enforce immediate memory cleanup of audio buffer
            del audio_bytes
            gc.collect()

    async def synthesize(
        self,
        text: str,
        language: LanguageCode,
        voice_gender: VoiceGender = VoiceGender.FEMALE,
        speed: float = 1.0,
        provider_id: Optional[str] = None,
        bypass_enabled_check: bool = False,
    ) -> SynthesisResponse:
        """Synthesize provided legal text into a spoken audio buffer."""
        if not bypass_enabled_check:
            self._ensure_speech_enabled()

        clean_text = text.strip()
        if not clean_text:
            raise AudioValidationError("Text for speech synthesis cannot be empty.")

        if len(clean_text) > 2000:
            raise AudioValidationError(
                f"Text length ({len(clean_text)} characters) exceeds maximum synthesis limit of 2,000 characters."
            )

        if not (0.5 <= speed <= 2.0):
            raise AudioValidationError("Speech playback speed multiplier must be between 0.5 and 2.0.")

        provider = self.registry.get_tts_provider(provider_id=provider_id)

        logger.info(
            "Executing TTS synthesis: provider=%s, language=%s, char_len=%d",
            provider.provider_id,
            language.value,
            len(clean_text),
        )
        return await provider.synthesize(
            text=clean_text,
            language=language,
            voice_gender=voice_gender,
            speed=speed,
        )

    def get_spoken_disclaimer(
        self,
        language: LanguageCode,
        domain: Optional[str] = "general",
    ) -> SpokenDisclaimerResponse:
        """Retrieve deterministic localized legal disclaimer for speech synthesis with optional domain notice."""
        return self.disclaimer_service.get_disclaimer(language=language, domain=domain)

    def format_spoken_text(
        self,
        text: str,
        language: LanguageCode = LanguageCode.ENGLISH,
    ) -> str:
        """Format raw markdown legal answer into clean spoken-ready prose."""
        return self.formatter.format_for_speech(text=text, language=language)

    def segment_spoken_text(
        self,
        text: str,
        max_chars: int = 1200,
    ) -> List[str]:
        """Partition speech text into bounded segments preserving sentence boundaries."""
        return self.formatter.segment_spoken_text(text=text, max_chars=max_chars)

    def compose_spoken_answer(
        self,
        request: SpokenAnswerCompositionRequest,
    ) -> ComposedSpokenAnswer:
        """Orchestrate formatting, localized disclaimer retrieval, and bounded segmentation."""
        return self.composer.compose_spoken_answer(request=request)

