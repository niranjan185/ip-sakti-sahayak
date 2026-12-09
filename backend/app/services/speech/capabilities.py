"""Language-specific STT and TTS capability declarations and resolution."""

from typing import Dict, List, Optional

from backend.app.core.config import get_settings
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    LanguageCapability,
    SpeechCapabilitiesResponse,
    VoiceGender,
)
from backend.app.services.speech.base import SpeechToTextProvider, TextToSpeechProvider


class SpeechCapabilityService:
    """Manages language definitions and resolves capability declarations across active providers."""

    LANGUAGE_METADATA: Dict[LanguageCode, str] = {
        LanguageCode.ENGLISH: "English",
        LanguageCode.HINDI: "Hindi (हिन्दी)",
        LanguageCode.TELUGU: "Telugu (తెలుగు)",
        LanguageCode.TAMIL: "Tamil (தமிழ்)",
        LanguageCode.KANNADA: "Kannada (ಕನ್ನಡ)",
        LanguageCode.MALAYALAM: "Malayalam (മലയാളം)",
    }

    def get_supported_languages(self) -> List[LanguageCode]:
        """Return the six scheduled language codes supported by IP-SAKTI Sahayak."""
        return list(self.LANGUAGE_METADATA.keys())

    def get_language_name(self, code: LanguageCode) -> str:
        """Return human-readable display name for language code."""
        return self.LANGUAGE_METADATA.get(code, code.value)

    def reconcile_capabilities(
        self,
        stt_provider: Optional[SpeechToTextProvider] = None,
        tts_provider: Optional[TextToSpeechProvider] = None,
    ) -> SpeechCapabilitiesResponse:
        """Combine active STT and TTS provider capabilities into a unified declaration."""
        settings = get_settings()
        speech_enabled = getattr(settings, "SPEECH_ENABLED", False)
        configured_provider = getattr(settings, "SPEECH_PROVIDER", "mock")
        speech_external_enabled = getattr(settings, "SPEECH_EXTERNAL_ENABLED", False)

        has_user_id = bool(getattr(settings, "BHASHINI_USER_ID", None))
        has_api_key = bool(getattr(settings, "BHASHINI_ULCA_API_KEY", None))
        bhashini_configured = bool(has_user_id and has_api_key)

        speech_mb = getattr(settings, "SPEECH_MAX_UPLOAD_MB", 10)
        max_duration = getattr(settings, "SPEECH_MAX_DURATION_SECONDS", 60)
        allowed_mimes = getattr(
            settings,
            "SPEECH_ALLOWED_MIME_TYPES",
            ["audio/wav", "audio/webm", "audio/ogg", "audio/mpeg", "audio/mp4"],
        )

        stt_id = stt_provider.provider_id if stt_provider else "none"
        tts_id = tts_provider.provider_id if tts_provider else "none"
        is_mock = bool(
            (stt_provider and stt_provider.is_mock) or (tts_provider and tts_provider.is_mock)
        )

        # Build composite capabilities across the 6 core languages
        language_map: Dict[str, LanguageCapability] = {}
        for code in self.get_supported_languages():
            lang_name = self.get_language_name(code)

            # Check STT support
            stt_supported = False
            stt_models: List[str] = []
            streaming = False
            if stt_provider:
                if stt_provider.is_mock:
                    stt_supported = True
                    stt_models = [f"mock-{code.value}-asr"]
                elif stt_provider.provider_id == "bhashini":
                    stt_supported = bool(speech_external_enabled and bhashini_configured)
                    stt_models = ["bhashini-dhruva-asr"] if stt_supported else []

            # Check TTS support
            tts_supported = False
            tts_voices: List[VoiceGender] = []
            if tts_provider:
                if tts_provider.is_mock:
                    tts_supported = True
                    tts_voices = [VoiceGender.FEMALE, VoiceGender.MALE]
                elif tts_provider.provider_id == "bhashini":
                    tts_supported = bool(speech_external_enabled and bhashini_configured)
                    tts_voices = [VoiceGender.FEMALE, VoiceGender.MALE] if tts_supported else []

            language_map[code.value] = LanguageCapability(
                language=code,
                language_name=lang_name,
                stt_supported=stt_supported,
                tts_supported=tts_supported,
                stt_models=stt_models,
                tts_voices=tts_voices,
                streaming_supported=streaming,
            )

        return SpeechCapabilitiesResponse(
            speech_enabled=speech_enabled,
            active_stt_provider=stt_id,
            active_tts_provider=tts_id,
            configured_provider=configured_provider,
            available_providers=["mock", "bhashini"],
            speech_external_enabled=speech_external_enabled,
            bhashini_configured=bhashini_configured,
            languages=language_map,
            max_upload_size_bytes=speech_mb * 1024 * 1024,
            max_duration_seconds=max_duration,
            allowed_mime_types=allowed_mimes,
            is_mock=is_mock,
        )
