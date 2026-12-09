"""Bounded retry policy with exponential backoff and jitter for transient provider faults."""

import asyncio
import logging
import random
import time
from typing import Any, Awaitable, Callable, Optional, Set
import httpx

from backend.app.core.config import get_settings
from backend.app.services.speech.exceptions import (
    AudioValidationError,
    ProviderInferenceError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    UnsupportedLanguageError,
)
from backend.app.services.speech.providers.bhashini.circuit_breaker import BhashiniCircuitBreaker

logger = logging.getLogger(__name__)


class BhashiniRetryPolicy:
    """Manages retry attempts for transient Bhashini network and server errors."""

    TRANSIENT_STATUS_CODES: Set[int] = {429, 502, 503, 504}
    NON_RETRYABLE_STATUS_CODES: Set[int] = {400, 401, 403, 404, 422}

    def __init__(
        self,
        max_retries: Optional[int] = None,
        base_delay_seconds: float = 0.5,
        backoff_multiplier: float = 2.0,
        max_delay_seconds: float = 5.0,
    ):
        settings = get_settings()
        self.max_retries = max_retries if max_retries is not None else getattr(settings, "BHASHINI_MAX_RETRIES", 1)
        self.base_delay_seconds = base_delay_seconds
        self.backoff_multiplier = backoff_multiplier
        self.max_delay_seconds = max_delay_seconds

    def is_retryable(self, exc: Exception) -> bool:
        """Determine whether an error is transient and eligible for retry."""
        # Never retry client-side domain or validation errors
        if isinstance(exc, (AudioValidationError, UnsupportedLanguageError)):
            return False

        # In case of custom provider errors, check their inner status if attached
        if hasattr(exc, "status_code"):
            status = getattr(exc, "status_code")
            if status in self.NON_RETRYABLE_STATUS_CODES:
                return False
            if status in self.TRANSIENT_STATUS_CODES:
                return True

        # HTTPX transient transport errors
        if isinstance(
            exc,
            (
                httpx.ConnectError,
                httpx.ConnectTimeout,
                httpx.ReadTimeout,
                httpx.WriteTimeout,
                httpx.PoolTimeout,
                httpx.NetworkError,
            ),
        ):
            return True

        # HTTPX HTTP status errors
        if isinstance(exc, httpx.HTTPStatusError):
            if exc.response.status_code in self.NON_RETRYABLE_STATUS_CODES:
                return False
            return exc.response.status_code in self.TRANSIENT_STATUS_CODES

        return False

    def get_retry_delay(self, attempt: int, response: Optional[httpx.Response] = None) -> float:
        """Calculate backoff delay respecting Retry-After header and jitter."""
        if response is not None and "retry-after" in response.headers:
            try:
                retry_after_str = response.headers.get("retry-after", "")
                val = float(retry_after_str)
                return min(val, 10.0)  # Bound to at most 10 seconds
            except ValueError:
                pass

        # Exponential backoff with random jitter
        exp_delay = self.base_delay_seconds * (self.backoff_multiplier ** attempt)
        jitter = random.uniform(0.0, 0.2 * exp_delay)
        return min(exp_delay + jitter, self.max_delay_seconds)

    async def execute(
        self,
        func: Callable[[], Awaitable[Any]],
        circuit_breaker: Optional[BhashiniCircuitBreaker] = None,
        operation_name: str = "Bhashini operation",
    ) -> Any:
        """Execute async operation with circuit breaker guarding and bounded retries."""
        last_exc: Optional[Exception] = None

        for attempt in range(self.max_retries + 1):
            if circuit_breaker is not None:
                circuit_breaker.can_execute()

            try:
                result = await func()
                if circuit_breaker is not None:
                    circuit_breaker.record_success()
                return result

            except Exception as exc:
                last_exc = exc
                is_transient = self.is_retryable(exc)

                if is_transient and attempt < self.max_retries:
                    resp = getattr(exc, "response", None) if isinstance(exc, httpx.HTTPStatusError) else None
                    delay = self.get_retry_delay(attempt, resp)
                    logger.warning(
                        "Transient failure in %s (attempt %d/%d): %s. Retrying in %.2fs...",
                        operation_name,
                        attempt + 1,
                        self.max_retries + 1,
                        exc,
                        delay,
                    )
                    try:
                        await asyncio.sleep(delay)
                    except RuntimeError:
                        time.sleep(delay)
                    continue

                # Non-retryable or retries exhausted
                if circuit_breaker is not None:
                    circuit_breaker.record_failure(exc)
                raise exc

        if last_exc:
            raise last_exc
