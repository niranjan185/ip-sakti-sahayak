"""Lightweight, thread-safe circuit breaker for external Bhashini API calls."""

from enum import Enum
import threading
import time
from typing import Optional

from backend.app.core.config import get_settings
from backend.app.services.speech.exceptions import ProviderUnavailableError


class CircuitState(str, Enum):
    """Operational states of the circuit breaker."""
    CLOSED = "CLOSED"        # Normal execution: requests pass through
    OPEN = "OPEN"            # Fast failure: requests rejected without outbound calls
    HALF_OPEN = "HALF_OPEN"  # Trial probe: 1 request permitted to verify recovery


class BhashiniCircuitBreaker:
    """Thread-safe circuit breaker isolating independent STT and TTS provider pipelines."""

    def __init__(
        self,
        name: str = "bhashini",
        failure_threshold: Optional[int] = None,
        reset_timeout_seconds: Optional[float] = None,
    ):
        settings = get_settings()
        self.name = name
        self.failure_threshold = failure_threshold or getattr(settings, "BHASHINI_CIRCUIT_FAILURE_THRESHOLD", 5)
        self.reset_timeout_seconds = reset_timeout_seconds or getattr(settings, "BHASHINI_CIRCUIT_RESET_SECONDS", 30.0)

        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time: float = 0.0
        self._lock = threading.Lock()
        self._trial_in_flight = False

    @property
    def state(self) -> CircuitState:
        with self._lock:
            if self._state == CircuitState.OPEN:
                elapsed = time.time() - self._last_failure_time
                if elapsed >= self.reset_timeout_seconds:
                    self._state = CircuitState.HALF_OPEN
                    self._trial_in_flight = False
            return self._state

    @property
    def failure_count(self) -> int:
        with self._lock:
            return self._failure_count

    @property
    def last_failure_time(self) -> float:
        with self._lock:
            return self._last_failure_time

    def can_execute(self) -> bool:
        """Check whether the circuit allows request execution.

        Returns:
            True if execution is permitted.

        Raises:
            ProviderUnavailableError: If the circuit is OPEN or trial probe is already active.
        """
        with self._lock:
            now = time.time()
            if self._state == CircuitState.OPEN:
                elapsed = now - self._last_failure_time
                if elapsed >= self.reset_timeout_seconds:
                    self._state = CircuitState.HALF_OPEN
                    self._trial_in_flight = True
                    return True
                remaining = max(0.1, round(self.reset_timeout_seconds - elapsed, 1))
                raise ProviderUnavailableError(
                    provider_id="bhashini",
                    detail=f"Bhashini {self.name} circuit breaker is OPEN due to repeated failures ({self._failure_count}). Retry after {remaining}s.",
                )

            if self._state == CircuitState.HALF_OPEN:
                if self._trial_in_flight:
                    raise ProviderUnavailableError(
                        provider_id="bhashini",
                        detail=f"Bhashini {self.name} circuit breaker is HALF-OPEN awaiting trial request result.",
                    )
                self._trial_in_flight = True
                return True

            return True

    def record_success(self) -> None:
        """Record successful invocation, resetting circuit back to CLOSED state."""
        with self._lock:
            self._failure_count = 0
            self._trial_in_flight = False
            self._state = CircuitState.CLOSED

    def record_failure(self, exc: Optional[Exception] = None) -> None:
        """Record upstream failure, tripping circuit to OPEN if threshold reached."""
        with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()
            self._trial_in_flight = False

            if self._state == CircuitState.HALF_OPEN or self._failure_count >= self.failure_threshold:
                self._state = CircuitState.OPEN

    def reset(self) -> None:
        """Manually reset the circuit breaker to closed state."""
        with self._lock:
            self._state = CircuitState.CLOSED
            self._failure_count = 0
            self._last_failure_time = 0.0
            self._trial_in_flight = False
