"""Controlled LLM service interface for grounded answer generation.

Manages integration with Google's official `google-genai` SDK with strict
environment-only credential loading (`GEMINI_API_KEY`), feature-flag gating
(disabled by default), explicit model validation without silent fallback,
bounded timeouts/tokens, redacted telemetry, and fail-safe deterministic fallback.
"""

import logging
import time
from typing import Any, List, Optional
from pydantic import BaseModel, Field

from backend.app.core.config import get_settings

logger = logging.getLogger(__name__)

_UNSET = object()


class LLMGenerationMetadata(BaseModel):
    """Sanitized execution telemetry (never contains API keys or raw prompts)."""

    provider: str = "gemini"
    model_name: str = "gemini-3.5-flash-lite"
    status: str = Field(
        default="uninitialized",
        description=(
            "Execution status: success, disabled, production_disabled, missing_api_key, "
            "unsupported_model, sdk_unavailable, timeout, rate_limited, safety_blocked, "
            "malformed_output, api_error"
        ),
    )
    latency_ms: Optional[float] = None
    prompt_tokens: Optional[int] = None
    candidates_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    finish_reason: Optional[str] = None
    error_type: Optional[str] = None
    http_status: Optional[int] = None


class LLMService:
    """Manages Gemini client lifecycle, bounded prompt dispatch, and fail-safe fallback."""

    MAX_PROMPT_CHARACTERS = 32000

    def __init__(
        self,
        provider: Optional[str] = None,
        model_name: Optional[str] = None,
        api_key: Any = _UNSET,
        enabled: Optional[bool] = None,
        production_enabled: Optional[bool] = None,
        allowed_models: Optional[List[str]] = None,
        timeout_seconds: Optional[float] = None,
        max_output_tokens: Optional[int] = None,
        temperature: Optional[float] = None,
        client: Optional[Any] = None,
    ):
        settings = get_settings()
        self.provider = (provider or settings.LLM_PROVIDER or "gemini").strip().lower()
        self.model_name = (model_name or settings.LLM_MODEL_NAME or "gemini-3.5-flash-lite").strip()
        self.allowed_models = list(
            allowed_models if allowed_models is not None else settings.LLM_ALLOWED_MODELS
        )
        self.enabled = settings.LLM_ENABLED if enabled is None else bool(enabled)
        self.production_enabled = (
            settings.LLM_PRODUCTION_ENABLED if production_enabled is None else bool(production_enabled)
        )
        self._environment = (settings.ENVIRONMENT or "development").strip().lower()
        self.timeout_seconds = float(
            timeout_seconds if timeout_seconds is not None else settings.LLM_TIMEOUT_SECONDS
        )
        self.max_output_tokens = int(
            max_output_tokens if max_output_tokens is not None else settings.LLM_MAX_OUTPUT_TOKENS
        )
        self.temperature = float(temperature if temperature is not None else settings.LLM_TEMPERATURE)

        # Read GEMINI_API_KEY exclusively from backend environment settings unless injected for tests
        if api_key is _UNSET:
            self._api_key = settings.get_gemini_api_key()
        else:
            self._api_key = api_key

        self._client = client
        self.last_metadata = LLMGenerationMetadata(
            provider=self.provider,
            model_name=self.model_name,
            status="disabled" if not self.enabled else "ready",
        )

    def __repr__(self) -> str:
        """Safe string representation that never leaks GEMINI_API_KEY."""
        return (
            f"LLMService(provider={self.provider!r}, model_name={self.model_name!r}, "
            f"enabled={self.enabled}, key_present={self.has_api_key})"
        )

    @property
    def has_api_key(self) -> bool:
        """True if a non-empty backend GEMINI_API_KEY is available."""
        return bool(self._api_key and str(self._api_key).strip())

    @property
    def is_model_supported(self) -> bool:
        """True only if configured model matches explicitly permitted Gemini models."""
        return bool(
            self.provider == "gemini"
            and self.model_name
            and self.model_name in self.allowed_models
        )

    @property
    def is_configured(self) -> bool:
        """True only when Gemini is explicitly enabled, allowed in env, model-valid, and keyed."""
        if not self.enabled:
            self.last_metadata = LLMGenerationMetadata(
                provider=self.provider,
                model_name=self.model_name,
                status="disabled",
            )
            return False
        if self._environment == "production" and not self.production_enabled:
            self.last_metadata = LLMGenerationMetadata(
                provider=self.provider,
                model_name=self.model_name,
                status="production_disabled",
            )
            return False
        if not self.is_model_supported:
            self.last_metadata = LLMGenerationMetadata(
                provider=self.provider,
                model_name=self.model_name,
                status="unsupported_model",
            )
            return False
        if not self.has_api_key:
            self.last_metadata = LLMGenerationMetadata(
                provider=self.provider,
                model_name=self.model_name,
                status="missing_api_key",
            )
            return False
        return True

    def get_client(self) -> Optional[Any]:
        """Lazy loader for the official google-genai Client with bounded HTTP timeout."""
        if not self.is_configured:
            return None
        if self._client is None:
            try:
                from google import genai
                from google.genai import types
            except ImportError:
                self.last_metadata = LLMGenerationMetadata(
                    provider=self.provider,
                    model_name=self.model_name,
                    status="sdk_unavailable",
                )
                return None

            timeout_ms = max(1000, int(self.timeout_seconds * 1000))
            self._client = genai.Client(
                api_key=str(self._api_key).strip(),
                http_options=types.HttpOptions(timeout=timeout_ms),
            )
        return self._client

    def _build_generation_config(self) -> Any:
        """Construct bounded google-genai GenerateContentConfig (without importing globally)."""
        try:
            from google.genai import types

            return types.GenerateContentConfig(
                max_output_tokens=self.max_output_tokens,
                temperature=self.temperature,
            )
        except ImportError:
            return {
                "max_output_tokens": self.max_output_tokens,
                "temperature": self.temperature,
            }

    @staticmethod
    def _classify_exception(exc: Exception) -> tuple[str, Optional[int]]:
        """Classify transport/API failures without leaking secrets or prompt text."""
        exc_name = type(exc).__name__
        msg_lower = str(exc).lower()
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        if isinstance(code, str) and code.isdigit():
            code = int(code)

        if isinstance(exc, TimeoutError) or "timeout" in exc_name.lower() or "timed out" in msg_lower:
            return "timeout", code if isinstance(code, int) else None
        if code == 429 or "429" in msg_lower or "resource_exhausted" in msg_lower or "rate limit" in msg_lower:
            return "rate_limited", code if isinstance(code, int) else 429
        return "api_error", code if isinstance(code, int) else None

    @staticmethod
    def _extract_response_text(response: Any) -> tuple[Optional[str], Optional[str], Optional[str]]:
        """Inspect google-genai response for safety blocks, malformed outputs, and usage finish reason."""
        if response is None:
            return None, "malformed_output", None

        # Detect prompt-level safety block
        prompt_feedback = getattr(response, "prompt_feedback", None)
        block_reason = getattr(prompt_feedback, "block_reason", None) if prompt_feedback else None
        if block_reason:
            return None, "safety_blocked", str(block_reason)

        # Inspect candidate finish reason
        finish_reason_str: Optional[str] = None
        candidates = getattr(response, "candidates", None)
        if candidates and isinstance(candidates, (list, tuple)) and len(candidates) > 0:
            raw_finish = getattr(candidates[0], "finish_reason", None)
            if raw_finish is not None:
                finish_reason_str = str(raw_finish)
                upper_finish = finish_reason_str.upper()
                if any(blk in upper_finish for blk in ("SAFETY", "PROHIBITED", "BLOCKLIST", "RECITATION", "SPII")):
                    return None, "safety_blocked", finish_reason_str

        # Extract text safely
        try:
            text_val = getattr(response, "text", None)
        except Exception:
            return None, "malformed_output", finish_reason_str

        if not isinstance(text_val, str) or not text_val.strip():
            return None, "malformed_output", finish_reason_str

        return text_val.strip(), None, finish_reason_str

    def generate_text(self, prompt: str) -> Optional[str]:
        """Generate grounded text via configured Gemini model or return None on any failure."""
        if not self.is_configured:
            return None

        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > self.MAX_PROMPT_CHARACTERS:
            self.last_metadata = LLMGenerationMetadata(
                provider=self.provider,
                model_name=self.model_name,
                status="malformed_output",
                error_type="InvalidPrompt",
            )
            return None

        client = self.get_client()
        if client is None:
            return None

        start_t = time.perf_counter()
        try:
            config = self._build_generation_config()
            response = client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=config,
            )
            elapsed_ms = round((time.perf_counter() - start_t) * 1000.0, 2)
        except Exception as exc:
            elapsed_ms = round((time.perf_counter() - start_t) * 1000.0, 2)
            err_status, http_code = self._classify_exception(exc)
            self.last_metadata = LLMGenerationMetadata(
                provider=self.provider,
                model_name=self.model_name,
                status=err_status,
                latency_ms=elapsed_ms,
                error_type=type(exc).__name__,
                http_status=http_code,
            )
            logger.warning(
                "Gemini generation failed softly: status=%s model=%s error_type=%s http_status=%s",
                err_status,
                self.model_name,
                type(exc).__name__,
                http_code,
            )
            return None

        usage = getattr(response, "usage_metadata", None)
        prompt_tokens = getattr(usage, "prompt_token_count", None) if usage else None
        cand_tokens = getattr(usage, "candidates_token_count", None) if usage else None
        total_tokens = getattr(usage, "total_token_count", None) if usage else None

        text, failure_status, finish_reason = self._extract_response_text(response)
        if failure_status or text is None:
            self.last_metadata = LLMGenerationMetadata(
                provider=self.provider,
                model_name=self.model_name,
                status=failure_status or "malformed_output",
                latency_ms=elapsed_ms,
                prompt_tokens=prompt_tokens,
                candidates_tokens=cand_tokens,
                total_tokens=total_tokens,
                finish_reason=finish_reason,
            )
            return None

        self.last_metadata = LLMGenerationMetadata(
            provider=self.provider,
            model_name=self.model_name,
            status="success",
            latency_ms=elapsed_ms,
            prompt_tokens=prompt_tokens,
            candidates_tokens=cand_tokens,
            total_tokens=total_tokens,
            finish_reason=finish_reason,
        )
        return text
