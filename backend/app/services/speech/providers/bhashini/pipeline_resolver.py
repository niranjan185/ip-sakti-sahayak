"""Language-to-Pipeline resolver for Bhashini ULCA tasks."""

import json
import logging
from typing import Dict, Optional

from backend.app.core.config import get_settings
from backend.app.schemas.multilingual import LanguageCode
from backend.app.services.speech.exceptions import UnsupportedLanguageError

logger = logging.getLogger(__name__)


class BhashiniPipelineResolver:
    """Resolves language-specific pipeline IDs for STT and TTS tasks."""

    SUPPORTED_LANGUAGES = {
        LanguageCode.ENGLISH,
        LanguageCode.HINDI,
        LanguageCode.TELUGU,
        LanguageCode.TAMIL,
        LanguageCode.KANNADA,
        LanguageCode.MALAYALAM,
    }

    def __init__(
        self,
        stt_pipelines: Optional[Dict[str, str]] = None,
        tts_pipelines: Optional[Dict[str, str]] = None,
        default_pipeline_id: Optional[str] = None,
    ):
        settings = get_settings()

        raw_stt = stt_pipelines or getattr(settings, "BHASHINI_STT_PIPELINES", {})
        if isinstance(raw_stt, str):
            try:
                raw_stt = json.loads(raw_stt)
            except Exception:
                raw_stt = {}
        self.stt_pipelines = raw_stt

        raw_tts = tts_pipelines or getattr(settings, "BHASHINI_TTS_PIPELINES", {})
        if isinstance(raw_tts, str):
            try:
                raw_tts = json.loads(raw_tts)
            except Exception:
                raw_tts = {}
        self.tts_pipelines = raw_tts

        self.default_pipeline_id = default_pipeline_id or getattr(settings, "BHASHINI_PIPELINE_ID", None)

    def is_language_supported(self, language: LanguageCode) -> bool:
        """Check if language belongs to the scheduled Indic 6-language matrix."""
        return language in self.SUPPORTED_LANGUAGES

    def resolve_stt_pipeline_id(self, language: LanguageCode) -> Optional[str]:
        """Resolve specific pipeline ID for STT transcription in target language.

        Raises:
            UnsupportedLanguageError: If language is not one of the supported 6 languages.
        """
        if not self.is_language_supported(language):
            raise UnsupportedLanguageError(
                language=language.value,
                operation="Bhashini STT transcription",
            )

        lang_key = language.value
        # 1. Check language-specific pipeline map
        if lang_key in self.stt_pipelines:
            return self.stt_pipelines[lang_key]

        # 2. Fallback to default pipeline ID if defined
        return self.default_pipeline_id

    def resolve_tts_pipeline_id(self, language: LanguageCode) -> Optional[str]:
        """Resolve specific pipeline ID for TTS synthesis in target language.

        Raises:
            UnsupportedLanguageError: If language is not one of the supported 6 languages.
        """
        if not self.is_language_supported(language):
            raise UnsupportedLanguageError(
                language=language.value,
                operation="Bhashini TTS synthesis",
            )

        lang_key = language.value
        # 1. Check language-specific pipeline map
        if lang_key in self.tts_pipelines:
            return self.tts_pipelines[lang_key]

        # 2. Fallback to default pipeline ID if defined
        return self.default_pipeline_id
