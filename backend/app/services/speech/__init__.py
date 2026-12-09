"""Speech subsystem package initialization."""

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
from backend.app.services.speech.providers.bhashini.circuit_breaker import (
    BhashiniCircuitBreaker,
    CircuitState,
)
from backend.app.services.speech.providers.bhashini.client import BhashiniHttpClient
from backend.app.services.speech.providers.bhashini.config_client import (
    BhashiniConfigClient,
    ResolvedPipelineConfig,
)
from backend.app.services.speech.providers.bhashini.inference_client import BhashiniInferenceClient
from backend.app.services.speech.providers.bhashini.pipeline_resolver import BhashiniPipelineResolver
from backend.app.services.speech.providers.bhashini.provider import (
    BhashiniSpeechToTextProvider,
    BhashiniTextToSpeechProvider,
)
from backend.app.services.speech.providers.bhashini.retry_policy import BhashiniRetryPolicy
from backend.app.services.speech.providers.bhashini.ssrf_validator import (
    BhashiniSSRFValidator,
    SSRFValidationError,
)
from backend.app.services.speech.registry import SpeechProviderRegistry
from backend.app.services.speech.service import SpeechService
from backend.app.services.speech.spoken_answer_composer import SpokenAnswerComposer
from backend.app.services.speech.spoken_disclaimers import SpokenDisclaimerService
from backend.app.services.speech.spoken_text_formatter import SpokenTextFormatter

__all__ = [
    "SpeechService",
    "SpokenTextFormatter",
    "SpokenDisclaimerService",
    "SpokenAnswerComposer",
    "SpeechToTextProvider",
    "TextToSpeechProvider",
    "SpeechProviderRegistry",
    "AudioValidator",
    "SpeechCapabilityService",
    "MockSpeechToTextProvider",
    "MockTextToSpeechProvider",
    "BhashiniSpeechToTextProvider",
    "BhashiniTextToSpeechProvider",
    "BhashiniHttpClient",
    "BhashiniConfigClient",
    "ResolvedPipelineConfig",
    "BhashiniInferenceClient",
    "BhashiniPipelineResolver",
    "BhashiniCircuitBreaker",
    "CircuitState",
    "BhashiniRetryPolicy",
    "BhashiniSSRFValidator",
    "SSRFValidationError",
    "SpeechError",
    "AudioValidationError",
    "UnsupportedLanguageError",
    "ProviderUnavailableError",
    "ProviderTimeoutError",
    "ProviderInferenceError",
    "SpeechServiceDisabledError",
]
