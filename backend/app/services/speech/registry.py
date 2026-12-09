"""Provider registry managing active Speech-to-Text and Text-to-Speech engines."""

import threading
from typing import Dict, List, Optional

from backend.app.core.config import get_settings
from backend.app.services.speech.base import SpeechToTextProvider, TextToSpeechProvider
from backend.app.services.speech.exceptions import ProviderUnavailableError
from backend.app.services.speech.mock_provider import (
    MockSpeechToTextProvider,
    MockTextToSpeechProvider,
)
from backend.app.services.speech.providers.bhashini.provider import (
    BhashiniSpeechToTextProvider,
    BhashiniTextToSpeechProvider,
)


class SpeechProviderRegistry:
    """Thread-safe registry for managing and selecting speech providers."""

    _instance: Optional["SpeechProviderRegistry"] = None
    _lock = threading.Lock()

    def __init__(self):
        settings = get_settings()
        default_provider = getattr(settings, "SPEECH_PROVIDER", "mock")

        self._stt_providers: Dict[str, SpeechToTextProvider] = {}
        self._tts_providers: Dict[str, TextToSpeechProvider] = {}
        self._active_stt_id: str = "mock"
        self._active_tts_id: str = "mock"
        self._internal_lock = threading.Lock()

        # Pre-register default mock providers
        self.register_stt_provider(MockSpeechToTextProvider())
        self.register_tts_provider(MockTextToSpeechProvider())

        # Pre-register Bhashini cloud providers
        self.register_stt_provider(BhashiniSpeechToTextProvider())
        self.register_tts_provider(BhashiniTextToSpeechProvider())

        # Set default active provider if available
        if default_provider in self._stt_providers:
            self._active_stt_id = default_provider
        if default_provider in self._tts_providers:
            self._active_tts_id = default_provider

    @classmethod
    def get_instance(cls) -> "SpeechProviderRegistry":
        """Singleton accessor for global registry."""
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    def register_stt_provider(self, provider: SpeechToTextProvider) -> None:
        """Register an STT provider instance."""
        with self._internal_lock:
            self._stt_providers[provider.provider_id] = provider

    def register_tts_provider(self, provider: TextToSpeechProvider) -> None:
        """Register a TTS provider instance."""
        with self._internal_lock:
            self._tts_providers[provider.provider_id] = provider

    def set_active_stt_provider(self, provider_id: str) -> None:
        """Select active STT provider by identifier."""
        with self._internal_lock:
            if provider_id not in self._stt_providers:
                raise ProviderUnavailableError(
                    provider_id=provider_id,
                    detail=f"STT provider '{provider_id}' is not registered. Available: {list(self._stt_providers.keys())}",
                )
            self._active_stt_id = provider_id

    def set_active_tts_provider(self, provider_id: str) -> None:
        """Select active TTS provider by identifier."""
        with self._internal_lock:
            if provider_id not in self._tts_providers:
                raise ProviderUnavailableError(
                    provider_id=provider_id,
                    detail=f"TTS provider '{provider_id}' is not registered. Available: {list(self._tts_providers.keys())}",
                )
            self._active_tts_id = provider_id

    def get_stt_provider(self, provider_id: Optional[str] = None) -> SpeechToTextProvider:
        """Retrieve the requested or currently active STT provider."""
        with self._internal_lock:
            target_id = provider_id or self._active_stt_id
            if target_id not in self._stt_providers:
                raise ProviderUnavailableError(provider_id=target_id)
            return self._stt_providers[target_id]

    def get_tts_provider(self, provider_id: Optional[str] = None) -> TextToSpeechProvider:
        """Retrieve the requested or currently active TTS provider."""
        with self._internal_lock:
            target_id = provider_id or self._active_tts_id
            if target_id not in self._tts_providers:
                raise ProviderUnavailableError(provider_id=target_id)
            return self._tts_providers[target_id]

    def list_stt_providers(self) -> List[str]:
        with self._internal_lock:
            return list(self._stt_providers.keys())

    def list_tts_providers(self) -> List[str]:
        with self._internal_lock:
            return list(self._tts_providers.keys())
