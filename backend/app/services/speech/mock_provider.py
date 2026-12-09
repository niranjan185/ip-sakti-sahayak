"""Deterministic offline mock providers for Speech-to-Text and Text-to-Speech."""

import base64
import io
import math
import struct
import wave
from typing import Dict, List, Optional

from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    AudioMimeType,
    LanguageCapability,
    SpeechProcessingStatus,
    SynthesisResponse,
    TranscriptionResponse,
    VoiceGender,
)
from backend.app.services.speech.base import SpeechToTextProvider, TextToSpeechProvider
from backend.app.services.speech.exceptions import (
    ProviderInferenceError,
    ProviderTimeoutError,
    UnsupportedLanguageError,
)


class MockSpeechToTextProvider(SpeechToTextProvider):
    """Deterministic offline STT test provider."""

    DETERMINISTIC_TRANSCRIPTS: Dict[LanguageCode, str] = {
        LanguageCode.ENGLISH: "Can traditional Ayurvedic knowledge be patented under Section 3(p) of the Patents Act?",
        LanguageCode.HINDI: "क्या पेटेंट अधिनियम की धारा 3(p) के तहत पारंपरिक आयुर्वेदिक ज्ञान का पेटेंट कराया जा सकता है?",
        LanguageCode.TELUGU: "పేటెంట్ చట్టం సెక్షన్ 3(p) ప్రకారం సాంప్రదాయ ఆయుర్వేద పరిజ్ఞానానికి పేటెంట్ పొందవచ్చా?",
        LanguageCode.TAMIL: "காப்புரிமைச் சட்டம் பிரிவு 3(p)-ன் கீழ் பாரம்பரிய ஆயுர்வேத அறிவுக்கு காப்புரிமை பெற முடியுமா?",
        LanguageCode.KANNADA: "ಪೇಟೆಂಟ್ ಕಾಯ್ದೆಯ ಸೆಕ್ಷನ್ 3(p) ಅಡಿಯಲ್ಲಿ ಸಾಂಪ್ರದಾಯಿಕ ಆಯುರ್ವೇದ ಜ್ಞಾನಕ್ಕೆ ಪೇಟೆಂಟ್ ಪಡೆಯಲು ಸಾಧ್ಯವೇ?",
        LanguageCode.MALAYALAM: "പേറ്റന്റ് നിയമത്തിലെ സെക്ഷൻ 3(p) പ്രകാരം പരമ്പരാഗത ആയുർവേദ അറിവിന് പേറ്റന്റ് നേടാൻ കഴിയുമോ?",
    }

    def __init__(
        self,
        simulate_error: bool = False,
        simulate_timeout: bool = False,
        timeout_seconds: float = 5.0,
        error_message: str = "Simulated mock ASR failure",
    ):
        self._simulate_error = simulate_error
        self._simulate_timeout = simulate_timeout
        self._timeout_seconds = timeout_seconds
        self._error_message = error_message
        self._custom_transcripts: Dict[LanguageCode, str] = {}
        self._scenario_transcripts: Dict[str, str] = {}

    @property
    def provider_id(self) -> str:
        return "mock"

    @property
    def is_mock(self) -> bool:
        return True

    def configure_simulation(
        self,
        simulate_error: bool = False,
        simulate_timeout: bool = False,
        error_message: str = "Simulated mock ASR failure",
        timeout_seconds: float = 5.0,
        custom_transcripts: Optional[Dict[LanguageCode, str]] = None,
        scenario_transcripts: Optional[Dict[str, str]] = None,
    ) -> None:
        """Dynamically configure simulation behavior for testing."""
        self._simulate_error = simulate_error
        self._simulate_timeout = simulate_timeout
        self._error_message = error_message
        self._timeout_seconds = timeout_seconds
        if custom_transcripts is not None:
            self._custom_transcripts = dict(custom_transcripts)
        if scenario_transcripts is not None:
            self._scenario_transcripts = dict(scenario_transcripts)

    def register_scenario_transcripts(self, scenario_transcripts: Dict[str, str]) -> None:
        """Register scenario-specific transcripts indexed by scenario ID."""
        self._scenario_transcripts.update(scenario_transcripts)

    async def transcribe(
        self,
        audio_bytes: bytes,
        language: LanguageCode,
        mime_type: str = "audio/wav",
        enable_punctuation: bool = True,
        domain_bias: Optional[str] = None,
        **kwargs,
    ) -> TranscriptionResponse:
        """Return deterministic mock transcript for language or simulate configured fault."""
        if self._simulate_timeout:
            raise ProviderTimeoutError(provider_id=self.provider_id, timeout_seconds=self._timeout_seconds)

        if self._simulate_error:
            raise ProviderInferenceError(provider_id=self.provider_id, detail=self._error_message)

        scenario_id = kwargs.get("scenario_id")
        if scenario_id and scenario_id in self._scenario_transcripts:
            transcript = self._scenario_transcripts[scenario_id]
        elif language in self._custom_transcripts:
            transcript = self._custom_transcripts[language]
        elif language in self.DETERMINISTIC_TRANSCRIPTS:
            transcript = self.DETERMINISTIC_TRANSCRIPTS[language]
        else:
            raise UnsupportedLanguageError(language=language.value, operation="STT transcription")

        if not enable_punctuation:
            transcript = transcript.replace("?", "").replace(",", "").replace(".", "")

        # Estimate duration from bytes (approx 16000 bytes/sec for 16kHz 16-bit mono)
        dur = max(0.5, round(len(audio_bytes) / 32000.0, 2))

        return TranscriptionResponse(
            transcript=transcript,
            language=language,
            confidence=0.98,
            provider_id=self.provider_id,
            duration_seconds=dur,
            status=SpeechProcessingStatus.SUCCESS,
            is_mock=True,
        )

    async def get_capabilities(self) -> Dict[LanguageCode, LanguageCapability]:
        caps = {}
        for code in self.DETERMINISTIC_TRANSCRIPTS.keys():
            caps[code] = LanguageCapability(
                language=code,
                language_name=code.value.upper(),
                stt_supported=True,
                tts_supported=False,
                stt_models=["mock-conformer-asr"],
                streaming_supported=False,
            )
        return caps


class MockTextToSpeechProvider(TextToSpeechProvider):
    """Deterministic offline TTS test provider generating synthetic WAV audio buffers."""

    SUPPORTED_LANGUAGES: List[LanguageCode] = [
        LanguageCode.ENGLISH,
        LanguageCode.HINDI,
        LanguageCode.TELUGU,
        LanguageCode.TAMIL,
        LanguageCode.KANNADA,
        LanguageCode.MALAYALAM,
    ]

    def __init__(
        self,
        simulate_error: bool = False,
        simulate_timeout: bool = False,
        timeout_seconds: float = 5.0,
        error_message: str = "Simulated mock TTS failure",
    ):
        self._simulate_error = simulate_error
        self._simulate_timeout = simulate_timeout
        self._timeout_seconds = timeout_seconds
        self._error_message = error_message

    @property
    def provider_id(self) -> str:
        return "mock"

    @property
    def is_mock(self) -> bool:
        return True

    def configure_simulation(
        self,
        simulate_error: bool = False,
        simulate_timeout: bool = False,
        timeout_seconds: float = 5.0,
        error_message: str = "Simulated mock TTS failure",
    ) -> None:
        """Dynamically configure simulation behavior for testing."""
        self._simulate_error = simulate_error
        self._simulate_timeout = simulate_timeout
        self._timeout_seconds = timeout_seconds
        self._error_message = error_message

    async def synthesize(
        self,
        text: str,
        language: LanguageCode,
        voice_gender: VoiceGender = VoiceGender.FEMALE,
        speed: float = 1.0,
        **kwargs,
    ) -> SynthesisResponse:
        """Generate a valid deterministic PCM WAV tone representing spoken output."""
        if self._simulate_timeout:
            raise ProviderTimeoutError(provider_id=self.provider_id, timeout_seconds=self._timeout_seconds)

        if self._simulate_error:
            raise ProviderInferenceError(provider_id=self.provider_id, detail=self._error_message)

        if language not in self.SUPPORTED_LANGUAGES:
            raise UnsupportedLanguageError(language=language.value, operation="TTS synthesis")

        # Generate a valid, lightweight 1-second 16kHz 16-bit mono sine wave (440 Hz)
        audio_wav_bytes = self._generate_mock_wav(duration_seconds=1.0)
        audio_b64 = base64.b64encode(audio_wav_bytes).decode("ascii")

        return SynthesisResponse(
            audio_base64=audio_b64,
            mime_type=AudioMimeType.WAV,
            sampling_rate=16000,
            provider_id=self.provider_id,
            character_count=len(text),
            duration_seconds=1.0,
            status=SpeechProcessingStatus.SUCCESS,
            is_mock=True,
        )

    def _generate_mock_wav(self, duration_seconds: float = 1.0, sample_rate: int = 16000) -> bytes:
        """Generate deterministic valid PCM WAV binary bytes for test synthesis."""
        num_samples = int(duration_seconds * sample_rate)
        frequency = 440.0  # A4 tone
        amplitude = 16000  # Within 16-bit signed range (-32768 to 32767)

        bio = io.BytesIO()
        with wave.open(bio, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)  # 16-bit
            wf.setframerate(sample_rate)

            samples = bytearray()
            for i in range(num_samples):
                val = int(amplitude * math.sin(2.0 * math.pi * frequency * (i / sample_rate)))
                samples.extend(struct.pack("<h", val))

            wf.writeframes(samples)

        return bio.getvalue()

    async def get_capabilities(self) -> Dict[LanguageCode, LanguageCapability]:
        caps = {}
        for code in self.SUPPORTED_LANGUAGES:
            caps[code] = LanguageCapability(
                language=code,
                language_name=code.value.upper(),
                stt_supported=False,
                tts_supported=True,
                tts_voices=[VoiceGender.FEMALE, VoiceGender.MALE],
                streaming_supported=False,
            )
        return caps
