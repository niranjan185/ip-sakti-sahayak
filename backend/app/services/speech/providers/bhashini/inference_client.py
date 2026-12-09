"""Inference client for executing Dhruva pipeline compute calls."""

import asyncio
import base64
import logging
import time
from typing import Any, Dict, Optional

from backend.app.core.config import get_settings
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    SynthesisResponse,
    TranscriptionResponse,
    VoiceGender,
)
from backend.app.services.speech.exceptions import (
    ProviderInferenceError,
    ProviderTimeoutError,
)
from backend.app.services.speech.providers.bhashini.circuit_breaker import BhashiniCircuitBreaker
from backend.app.services.speech.providers.bhashini.client import BhashiniHttpClient
from backend.app.services.speech.providers.bhashini.config_client import ResolvedPipelineConfig
from backend.app.services.speech.providers.bhashini.response_parser import BhashiniResponseParser
from backend.app.services.speech.providers.bhashini.retry_policy import BhashiniRetryPolicy

logger = logging.getLogger(__name__)


class BhashiniInferenceClient:
    """Dispatches compute requests to Dhruva inference gateways with resilience and async polling."""

    def __init__(
        self,
        http_client: Optional[BhashiniHttpClient] = None,
        response_parser: Optional[BhashiniResponseParser] = None,
        retry_policy: Optional[BhashiniRetryPolicy] = None,
    ):
        self.http_client = http_client or BhashiniHttpClient()
        self.response_parser = response_parser or BhashiniResponseParser()
        self.retry_policy = retry_policy or BhashiniRetryPolicy()

    async def compute_asr(
        self,
        audio_bytes: bytes,
        config: ResolvedPipelineConfig,
        language: LanguageCode,
        circuit_breaker: Optional[BhashiniCircuitBreaker] = None,
        duration_seconds: Optional[float] = None,
    ) -> TranscriptionResponse:
        """Execute ASR compute inference call.

        Args:
            audio_bytes: Raw binary audio to transcribe.
            config: Resolved pipeline configuration containing callbackUrl and auth.
            language: Requested LanguageCode.
            circuit_breaker: Circuit breaker guarding ASR operations.
            duration_seconds: Validated audio duration.

        Returns:
            TranscriptionResponse.
        """
        # Encode audio payload
        b64_audio = base64.b64encode(audio_bytes).decode("ascii")

        # Build payload
        payload = {
            "pipelineTasks": [
                {
                    "taskType": "asr",
                    "config": {
                        "language": {
                            "sourceLanguage": language.value,
                        },
                        "serviceId": config.service_id,
                        "audioFormat": config.audio_format,
                        "samplingRate": config.sampling_rate,
                    },
                }
            ],
            "inputData": {
                "audio": [
                    {
                        "audioContent": b64_audio,
                    }
                ]
            },
        }

        headers = {
            "Content-Type": "application/json",
        }
        if config.auth_header_name and config.auth_header_value:
            headers[config.auth_header_name] = config.auth_header_value

        # Execute with retry policy and circuit breaker
        async def _call():
            return await self.http_client.post_json(
                url=config.callback_url,
                headers=headers,
                payload=payload,
                operation_name=f"Bhashini ASR compute ({language.value})",
            )

        response_data = await self.retry_policy.execute(
            func=_call,
            circuit_breaker=circuit_breaker,
            operation_name=f"Bhashini ASR ({language.value})",
        )

        # Handle async polling if indicated
        if config.is_async or response_data.get("status") in ("pending", "processing"):
            response_data = await self._poll_async_result(
                initial_response=response_data,
                config=config,
            )

        return self.response_parser.parse_asr_response(
            response_data=response_data,
            language=language,
            duration_seconds=duration_seconds,
        )

    async def compute_tts(
        self,
        text: str,
        config: ResolvedPipelineConfig,
        language: LanguageCode,
        voice_gender: VoiceGender = VoiceGender.FEMALE,
        speed: float = 1.0,
        circuit_breaker: Optional[BhashiniCircuitBreaker] = None,
    ) -> SynthesisResponse:
        """Execute TTS compute inference call.

        Args:
            text: Text to synthesize.
            config: Resolved pipeline configuration.
            language: Requested LanguageCode.
            voice_gender: Preferred acoustic gender profile.
            speed: Speech playback speed multiplier.
            circuit_breaker: Circuit breaker guarding TTS operations.

        Returns:
            SynthesisResponse.
        """
        payload = {
            "pipelineTasks": [
                {
                    "taskType": "tts",
                    "config": {
                        "language": {
                            "sourceLanguage": language.value,
                        },
                        "serviceId": config.service_id,
                        "gender": voice_gender.value,
                        "samplingRate": config.sampling_rate,
                        "speed": speed,
                    },
                }
            ],
            "inputData": {
                "input": [
                    {
                        "source": text,
                    }
                ]
            },
        }

        headers = {
            "Content-Type": "application/json",
        }
        if config.auth_header_name and config.auth_header_value:
            headers[config.auth_header_name] = config.auth_header_value

        async def _call():
            return await self.http_client.post_json(
                url=config.callback_url,
                headers=headers,
                payload=payload,
                operation_name=f"Bhashini TTS compute ({language.value})",
            )

        response_data = await self.retry_policy.execute(
            func=_call,
            circuit_breaker=circuit_breaker,
            operation_name=f"Bhashini TTS ({language.value})",
        )

        # Handle async polling if needed
        if config.is_async or response_data.get("status") in ("pending", "processing"):
            response_data = await self._poll_async_result(
                initial_response=response_data,
                config=config,
            )

        return self.response_parser.parse_tts_response(
            response_data=response_data,
            language=language,
            character_count=len(text),
        )

    async def _poll_async_result(
        self,
        initial_response: Dict[str, Any],
        config: ResolvedPipelineConfig,
        max_duration_seconds: float = 30.0,
    ) -> Dict[str, Any]:
        """Poll asynchronous job status with bounded timeout deadline and intervals."""
        poll_url = initial_response.get("pollUrl") or initial_response.get("statusUrl") or config.callback_url
        job_id = initial_response.get("jobId") or initial_response.get("id")

        poll_interval = float(initial_response.get("pollInterval", 1.0))
        poll_interval = max(0.5, min(poll_interval, 5.0))  # Bound between 0.5s and 5.0s

        headers = {
            "Content-Type": "application/json",
        }
        if config.auth_header_name and config.auth_header_value:
            headers[config.auth_header_name] = config.auth_header_value

        start_time = time.time()
        while time.time() - start_time < max_duration_seconds:
            try:
                await asyncio.sleep(poll_interval)
            except RuntimeError:
                time.sleep(poll_interval)

            if job_id and poll_url == config.callback_url:
                # Query job by ID
                poll_target = f"{poll_url}?jobId={job_id}"
            else:
                poll_target = poll_url

            status_resp = await self.http_client.get_json(
                url=poll_target,
                headers=headers,
                operation_name=f"Bhashini async poll ({job_id})",
            )

            job_status = (status_resp.get("status") or "").lower()
            if job_status == "completed" or "pipelineResponse" in status_resp:
                return status_resp
            elif job_status in ("failed", "error"):
                error_msg = status_resp.get("error") or status_resp.get("message") or "Async processing failed"
                raise ProviderInferenceError(
                    provider_id="bhashini",
                    detail=f"Bhashini async inference failed: {error_msg}",
                )

        raise ProviderTimeoutError(
            provider_id="bhashini",
            timeout_seconds=max_duration_seconds,
        )
