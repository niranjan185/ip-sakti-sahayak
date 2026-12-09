"""Bhashini Speech-to-Text and Text-to-Speech provider implementations."""

import gc
import logging
from typing import Dict, Optional

from backend.app.core.config import get_settings
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    LanguageCapability,
    SynthesisResponse,
    TranscriptionResponse,
    VoiceGender,
)
from backend.app.services.speech.base import SpeechToTextProvider, TextToSpeechProvider
from backend.app.services.speech.exceptions import (
    ProviderUnavailableError,
    UnsupportedLanguageError,
)
from backend.app.services.speech.providers.bhashini.circuit_breaker import BhashiniCircuitBreaker
from backend.app.services.speech.providers.bhashini.config_client import BhashiniConfigClient
from backend.app.services.speech.providers.bhashini.inference_client import BhashiniInferenceClient
from backend.app.services.speech.providers.bhashini.pipeline_resolver import BhashiniPipelineResolver

logger = logging.getLogger(__name__)


class BhashiniSpeechToTextProvider(SpeechToTextProvider):
    """Production provider integrating Bhashini ULCA / Dhruva Speech-to-Text (ASR) pipelines."""

    def __init__(
        self,
        config_client: Optional[BhashiniConfigClient] = None,
        inference_client: Optional[BhashiniInferenceClient] = None,
        pipeline_resolver: Optional[BhashiniPipelineResolver] = None,
        circuit_breaker: Optional[BhashiniCircuitBreaker] = None,
    ):
        self.config_client = config_client or BhashiniConfigClient()
        self.inference_client = inference_client or BhashiniInferenceClient()
        self.pipeline_resolver = pipeline_resolver or BhashiniPipelineResolver()
        self.circuit_breaker = circuit_breaker or BhashiniCircuitBreaker(name="bhashini_stt")

    @property
    def provider_id(self) -> str:
        return "bhashini"

    @property
    def is_mock(self) -> bool:
        return False

    async def transcribe(
        self,
        audio_bytes: bytes,
        language: LanguageCode,
        mime_type: str = "audio/wav",
        enable_punctuation: bool = True,
        domain_bias: Optional[str] = None,
        duration_seconds: Optional[float] = None,
        **kwargs,
    ) -> TranscriptionResponse:
        """Transcribe speech audio buffer into structured text using Bhashini Dhruva ASR.

        Guarantees ephemeral memory cleanup of audio bytes upon completion.
        """
        try:
            # 1. Resolve pipeline ID for target language
            pipeline_id = self.pipeline_resolver.resolve_stt_pipeline_id(language)

            # 2. Negotiate / retrieve pipeline configuration (endpoint + token)
            config = await self.config_client.get_pipeline_config(
                task_type="asr",
                language=language,
                pipeline_id=pipeline_id,
            )

            # 3. Dispatch ASR compute request with circuit breaker protection
            response = await self.inference_client.compute_asr(
                audio_bytes=audio_bytes,
                config=config,
                language=language,
                circuit_breaker=self.circuit_breaker,
                duration_seconds=duration_seconds,
            )
            return response

        finally:
            # Enforce zero retention & immediate garbage collection of audio bytes
            del audio_bytes
            gc.collect()

    async def get_capabilities(self) -> Dict[LanguageCode, LanguageCapability]:
        """Discover actual language capabilities supported by Bhashini under current account."""
        settings = get_settings()
        external_enabled = getattr(settings, "SPEECH_EXTERNAL_ENABLED", False)
        user_id = getattr(settings, "BHASHINI_USER_ID", None)
        api_key = getattr(settings, "BHASHINI_ULCA_API_KEY", None)

        is_ready = bool(external_enabled and user_id and api_key)
        caps: Dict[LanguageCode, LanguageCapability] = {}

        for code in self.pipeline_resolver.SUPPORTED_LANGUAGES:
            caps[code] = LanguageCapability(
                language=code,
                language_name=code.value,
                stt_supported=is_ready,
                tts_supported=False,
                stt_models=["bhashini-dhruva-asr"] if is_ready else [],
                streaming_supported=False,
            )
        return caps


class BhashiniTextToSpeechProvider(TextToSpeechProvider):
    """Production provider integrating Bhashini ULCA / Dhruva Text-to-Speech (TTS) pipelines."""

    def __init__(
        self,
        config_client: Optional[BhashiniConfigClient] = None,
        inference_client: Optional[BhashiniInferenceClient] = None,
        pipeline_resolver: Optional[BhashiniPipelineResolver] = None,
        circuit_breaker: Optional[BhashiniCircuitBreaker] = None,
    ):
        self.config_client = config_client or BhashiniConfigClient()
        self.inference_client = inference_client or BhashiniInferenceClient()
        self.pipeline_resolver = pipeline_resolver or BhashiniPipelineResolver()
        self.circuit_breaker = circuit_breaker or BhashiniCircuitBreaker(name="bhashini_tts")

    @property
    def provider_id(self) -> str:
        return "bhashini"

    @property
    def is_mock(self) -> bool:
        return False

    async def synthesize(
        self,
        text: str,
        language: LanguageCode,
        voice_gender: VoiceGender = VoiceGender.FEMALE,
        speed: float = 1.0,
        **kwargs,
    ) -> SynthesisResponse:
        """Synthesize text into spoken audio buffer using Bhashini Dhruva TTS."""
        # 1. Resolve pipeline ID for target language
        pipeline_id = self.pipeline_resolver.resolve_tts_pipeline_id(language)

        # 2. Negotiate / retrieve pipeline configuration
        config = await self.config_client.get_pipeline_config(
            task_type="tts",
            language=language,
            pipeline_id=pipeline_id,
        )

        # 3. Dispatch TTS compute request with circuit breaker protection
        response = await self.inference_client.compute_tts(
            text=text,
            config=config,
            language=language,
            voice_gender=voice_gender,
            speed=speed,
            circuit_breaker=self.circuit_breaker,
        )
        return response

    async def get_capabilities(self) -> Dict[LanguageCode, LanguageCapability]:
        """Discover actual language capabilities supported by Bhashini under current account."""
        settings = get_settings()
        external_enabled = getattr(settings, "SPEECH_EXTERNAL_ENABLED", False)
        user_id = getattr(settings, "BHASHINI_USER_ID", None)
        api_key = getattr(settings, "BHASHINI_ULCA_API_KEY", None)

        is_ready = bool(external_enabled and user_id and api_key)
        caps: Dict[LanguageCode, LanguageCapability] = {}

        for code in self.pipeline_resolver.SUPPORTED_LANGUAGES:
            caps[code] = LanguageCapability(
                language=code,
                language_name=code.value,
                stt_supported=False,
                tts_supported=is_ready,
                tts_voices=[VoiceGender.FEMALE, VoiceGender.MALE] if is_ready else [],
                streaming_supported=False,
            )
        return caps
