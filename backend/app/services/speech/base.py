"""Abstract provider interfaces for Speech-to-Text and Text-to-Speech."""

from abc import ABC, abstractmethod
from typing import Dict, Optional

from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    LanguageCapability,
    SynthesisResponse,
    TranscriptionResponse,
    VoiceGender,
)


class SpeechToTextProvider(ABC):
    """Abstract interface for Speech-to-Text (ASR) providers."""

    @property
    @abstractmethod
    def provider_id(self) -> str:
        """Unique identifier of the STT provider (e.g., 'mock', 'bhashini', 'browser')."""
        pass

    @property
    @abstractmethod
    def is_mock(self) -> bool:
        """Whether this provider is an offline test double."""
        pass

    @abstractmethod
    async def transcribe(
        self,
        audio_bytes: bytes,
        language: LanguageCode,
        mime_type: str = "audio/wav",
        enable_punctuation: bool = True,
        domain_bias: Optional[str] = None,
        **kwargs,
    ) -> TranscriptionResponse:
        """Transcribe speech audio buffer into structured text.

        Args:
            audio_bytes: Raw binary audio payload.
            language: Expected language code.
            mime_type: Declared or detected audio MIME type.
            enable_punctuation: Whether to punctuate transcribed output.
            domain_bias: Optional domain hint (e.g. 'legal_ayurveda').

        Returns:
            TranscriptionResponse containing transcript, language, and metadata.
        """
        pass

    @abstractmethod
    async def get_capabilities(self) -> Dict[LanguageCode, LanguageCapability]:
        """Return language-by-language support map for this STT provider."""
        pass


class TextToSpeechProvider(ABC):
    """Abstract interface for Text-to-Speech (TTS) providers."""

    @property
    @abstractmethod
    def provider_id(self) -> str:
        """Unique identifier of the TTS provider."""
        pass

    @property
    @abstractmethod
    def is_mock(self) -> bool:
        """Whether this provider is an offline test double."""
        pass

    @abstractmethod
    async def synthesize(
        self,
        text: str,
        language: LanguageCode,
        voice_gender: VoiceGender = VoiceGender.FEMALE,
        speed: float = 1.0,
        **kwargs,
    ) -> SynthesisResponse:
        """Synthesize written text into spoken audio buffer.

        Args:
            text: Normalized text to synthesize.
            language: Target spoken language.
            voice_gender: Preferred acoustic gender profile.
            speed: Playback speed multiplier (0.5 to 2.0).

        Returns:
            SynthesisResponse containing base64 audio and metadata.
        """
        pass

    @abstractmethod
    async def get_capabilities(self) -> Dict[LanguageCode, LanguageCapability]:
        """Return language-by-language support map for this TTS provider."""
        pass
