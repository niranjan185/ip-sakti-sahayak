"""Bhashini ULCA pipeline configuration discovery and caching client."""

from dataclasses import dataclass, field
import logging
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

from backend.app.core.config import get_settings
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import VoiceGender
from backend.app.services.speech.exceptions import (
    ProviderInferenceError,
    ProviderUnavailableError,
    UnsupportedLanguageError,
)
from backend.app.services.speech.providers.bhashini.client import BhashiniHttpClient
from backend.app.services.speech.providers.bhashini.ssrf_validator import BhashiniSSRFValidator

logger = logging.getLogger(__name__)


@dataclass
class ResolvedPipelineConfig:
    """Resolved inference configuration for a specific task and language."""
    task_type: str                   # "asr" or "tts"
    language: LanguageCode
    service_id: str
    model_id: Optional[str]
    callback_url: str
    auth_header_name: str            # typically "Authorization"
    auth_header_value: str           # Bearer token from pipelineInferenceAPIEndPoint
    is_async: bool = False
    supported_voices: List[VoiceGender] = field(default_factory=list)
    audio_format: str = "wav"
    sampling_rate: int = 16000
    cached_at: float = field(default_factory=time.time)


class BhashiniConfigClient:
    """Discovers and caches ULCA pipeline endpoint routing and authorization credentials."""

    def __init__(
        self,
        http_client: Optional[BhashiniHttpClient] = None,
        ssrf_validator: Optional[BhashiniSSRFValidator] = None,
        cache_ttl_seconds: float = 3600.0,
    ):
        self.http_client = http_client or BhashiniHttpClient()
        self.ssrf_validator = ssrf_validator or BhashiniSSRFValidator()
        self.cache_ttl_seconds = cache_ttl_seconds
        self._cache: Dict[Tuple[str, str, Optional[str]], ResolvedPipelineConfig] = {}
        self._lock = threading.Lock()

    def clear_cache(self) -> None:
        """Clear cached pipeline configuration entries."""
        with self._lock:
            self._cache.clear()

    def _ensure_credentials(self) -> Tuple[str, str]:
        """Validate presence of Bhashini API keys and external network permissions."""
        settings = get_settings()

        # Invariant: external calls must be explicitly enabled
        if not getattr(settings, "SPEECH_EXTERNAL_ENABLED", False):
            raise ProviderUnavailableError(
                provider_id="bhashini",
                detail="External speech provider calls are disabled (SPEECH_EXTERNAL_ENABLED=False).",
            )

        user_id = getattr(settings, "BHASHINI_USER_ID", None)
        api_key = getattr(settings, "BHASHINI_ULCA_API_KEY", None)

        if not user_id or not api_key:
            raise ProviderUnavailableError(
                provider_id="bhashini",
                detail="Bhashini credentials not configured (BHASHINI_USER_ID or BHASHINI_ULCA_API_KEY is missing).",
            )

        return user_id, api_key

    async def get_pipeline_config(
        self,
        task_type: str,
        language: LanguageCode,
        pipeline_id: Optional[str] = None,
    ) -> ResolvedPipelineConfig:
        """Fetch and resolve pipeline configuration for a task and language, utilizing in-memory cache.

        Args:
            task_type: Either 'asr' (STT) or 'tts' (TTS).
            language: The target LanguageCode.
            pipeline_id: Optional pipeline ID override.

        Returns:
            ResolvedPipelineConfig ready for inference execution.

        Raises:
            ProviderUnavailableError: If credentials are not configured or external calls disabled.
            UnsupportedLanguageError: If the model is unavailable for the requested language.
            ProviderInferenceError: On malformed configuration responses or SSRF violations.
        """
        cache_key = (task_type, language.value, pipeline_id)

        # 1. Check in-memory cache
        with self._lock:
            cached = self._cache.get(cache_key)
            if cached and (time.time() - cached.cached_at < self.cache_ttl_seconds):
                return cached

        # 2. Check credentials & security
        user_id, api_key = self._ensure_credentials()
        settings = get_settings()
        config_url = getattr(
            settings,
            "BHASHINI_CONFIG_URL",
            "https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline",
        )

        # SSRF check on config URL
        validated_config_url = self.ssrf_validator.validate_url(config_url, purpose="Bhashini Config URL")

        # 3. Construct request payload
        task_config: Dict[str, Any] = {
            "taskType": task_type,
            "config": {
                "language": {
                    "sourceLanguage": language.value,
                }
            },
        }

        request_body: Dict[str, Any] = {
            "pipelineTasks": [task_config],
        }
        if pipeline_id:
            request_body["pipelineRequestConfig"] = {"pipelineId": pipeline_id}

        headers = {
            "userID": user_id,
            "ulcaApiKey": api_key,
            "Content-Type": "application/json",
        }

        # 4. Execute request
        response_data = await self.http_client.post_json(
            url=validated_config_url,
            headers=headers,
            payload=request_body,
            operation_name=f"Bhashini pipeline config ({task_type}, {language.value})",
        )

        # 5. Parse and validate response
        resolved_config = self._parse_config_response(
            response_data=response_data,
            task_type=task_type,
            language=language,
        )

        # 6. Store in bounded cache
        with self._lock:
            # Prevent unbounded growth
            if len(self._cache) > 100:
                self._cache.clear()
            self._cache[cache_key] = resolved_config

        return resolved_config

    def _parse_config_response(
        self,
        response_data: Dict[str, Any],
        task_type: str,
        language: LanguageCode,
    ) -> ResolvedPipelineConfig:
        """Parse, validate, and extract inference routing details from Bhashini response."""
        if not isinstance(response_data, dict):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="Malformed Bhashini configuration response: expected JSON object.",
            )

        # Parse pipelineResponseConfig
        response_configs = response_data.get("pipelineResponseConfig")
        if not response_configs or not isinstance(response_configs, list):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail=f"Bhashini configuration response missing 'pipelineResponseConfig' for {task_type}.",
            )

        # Find matching task configuration
        target_task_config: Optional[Dict[str, Any]] = None
        for item in response_configs:
            if isinstance(item, dict) and item.get("taskType") == task_type:
                target_task_config = item
                break

        if not target_task_config:
            raise UnsupportedLanguageError(
                language=language.value,
                operation=f"Bhashini {task_type.upper()} pipeline: task not configured for this language.",
            )

        # Extract serviceId and model info from config list or dict
        config_entry = target_task_config.get("config")
        service_id: Optional[str] = None
        model_id: Optional[str] = None
        supported_voices: List[VoiceGender] = []

        if isinstance(config_entry, list) and config_entry:
            first_cfg = config_entry[0]
            service_id = first_cfg.get("serviceId")
            model_id = first_cfg.get("modelId")
            raw_voices = first_cfg.get("supportedVoices", [])
            for v in raw_voices:
                v_str = str(v).lower()
                if "female" in v_str:
                    supported_voices.append(VoiceGender.FEMALE)
                elif "male" in v_str:
                    supported_voices.append(VoiceGender.MALE)
        elif isinstance(config_entry, dict):
            service_id = config_entry.get("serviceId")
            model_id = config_entry.get("modelId")

        if not service_id:
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail=f"Bhashini configuration for {task_type} missing 'serviceId'.",
            )

        # Parse pipelineInferenceAPIEndPoint
        inference_endpoint_info = response_data.get("pipelineInferenceAPIEndPoint")
        if not inference_endpoint_info or not isinstance(inference_endpoint_info, dict):
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="Bhashini configuration response missing 'pipelineInferenceAPIEndPoint'.",
            )

        # Read and validate callback URL (Mandatory SSRF Validation)
        raw_callback = inference_endpoint_info.get("callbackUrl") or inference_endpoint_info.get("endpoint")
        if not raw_callback:
            raise ProviderInferenceError(
                provider_id="bhashini",
                detail="Bhashini configuration missing 'callbackUrl' in 'pipelineInferenceAPIEndPoint'.",
            )

        validated_callback = self.ssrf_validator.validate_url(
            raw_callback,
            purpose=f"Bhashini inference callback URL ({service_id})",
        )

        # Read inference authorization token
        api_key_info = inference_endpoint_info.get("inferenceApiKey", {})
        auth_name = "Authorization"
        auth_val = ""
        if isinstance(api_key_info, dict):
            auth_name = api_key_info.get("name", "Authorization")
            auth_val = api_key_info.get("value", "")

        is_async = bool(inference_endpoint_info.get("isAsync", False))

        return ResolvedPipelineConfig(
            task_type=task_type,
            language=language,
            service_id=service_id,
            model_id=model_id,
            callback_url=validated_callback,
            auth_header_name=auth_name,
            auth_header_value=auth_val,
            is_async=is_async,
            supported_voices=supported_voices or [VoiceGender.FEMALE, VoiceGender.MALE],
        )
