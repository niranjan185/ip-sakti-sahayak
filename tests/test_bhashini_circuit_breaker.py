"""Tests for Bhashini circuit breaker, fault isolation, and retry policies."""

import time
from unittest.mock import AsyncMock
import httpx
import pytest

from backend.app.services.speech.exceptions import (
    AudioValidationError,
    ProviderUnavailableError,
    UnsupportedLanguageError,
)
from backend.app.services.speech.providers.bhashini.circuit_breaker import (
    BhashiniCircuitBreaker,
    CircuitState,
)
from backend.app.services.speech.providers.bhashini.retry_policy import BhashiniRetryPolicy
from tests.test_api_security import run_coro


# -----------------------------------------------------------------------------
# 1. Circuit Breaker State Transitions
# -----------------------------------------------------------------------------

def test_circuit_breaker_starts_closed():
    """Circuit breaker initializes in CLOSED state with zero failures."""
    cb = BhashiniCircuitBreaker(name="test_stt", failure_threshold=3, reset_timeout_seconds=0.1)
    assert cb.state == CircuitState.CLOSED
    assert cb.failure_count == 0
    assert cb.can_execute() is True


def test_circuit_breaker_trips_to_open_on_threshold():
    """Circuit trips to OPEN once consecutive failures reach threshold."""
    cb = BhashiniCircuitBreaker(name="test_stt", failure_threshold=3, reset_timeout_seconds=0.1)

    cb.record_failure()
    assert cb.state == CircuitState.CLOSED
    assert cb.failure_count == 1

    cb.record_failure()
    assert cb.state == CircuitState.CLOSED
    assert cb.failure_count == 2

    cb.record_failure()
    assert cb.state == CircuitState.OPEN
    assert cb.failure_count == 3

    # Further calls fail fast with ProviderUnavailableError
    with pytest.raises(ProviderUnavailableError) as exc:
        cb.can_execute()
    assert "circuit breaker is OPEN" in str(exc.value)


def test_circuit_breaker_half_open_recovery():
    """Circuit transitions to HALF_OPEN after timeout and recovers to CLOSED on success."""
    cb = BhashiniCircuitBreaker(name="test_stt", failure_threshold=2, reset_timeout_seconds=0.05)

    cb.record_failure()
    cb.record_failure()
    assert cb.state == CircuitState.OPEN

    # Wait for reset timeout
    time.sleep(0.06)

    # State transitions to HALF_OPEN and permits 1 trial request
    assert cb.state == CircuitState.HALF_OPEN
    assert cb.can_execute() is True

    # Concurrent trial while probe in flight is blocked
    with pytest.raises(ProviderUnavailableError) as exc:
        cb.can_execute()
    assert "awaiting trial request result" in str(exc.value)

    # Success during trial resets circuit to CLOSED
    cb.record_success()
    assert cb.state == CircuitState.CLOSED
    assert cb.failure_count == 0
    assert cb.can_execute() is True


def test_circuit_breaker_half_open_failure_reopens():
    """Failure during trial request immediately trips circuit back to OPEN."""
    cb = BhashiniCircuitBreaker(name="test_stt", failure_threshold=2, reset_timeout_seconds=0.05)

    cb.record_failure()
    cb.record_failure()
    assert cb.state == CircuitState.OPEN

    time.sleep(0.06)
    assert cb.can_execute() is True  # Enters HALF_OPEN trial

    # Trial probe fails
    cb.record_failure()
    assert cb.state == CircuitState.OPEN

    with pytest.raises(ProviderUnavailableError):
        cb.can_execute()


def test_stt_and_tts_circuits_are_independent():
    """Failure in STT circuit does not trip or impact the TTS circuit breaker."""
    stt_cb = BhashiniCircuitBreaker(name="bhashini_stt", failure_threshold=2)
    tts_cb = BhashiniCircuitBreaker(name="bhashini_tts", failure_threshold=2)

    # Trip STT circuit
    stt_cb.record_failure()
    stt_cb.record_failure()
    assert stt_cb.state == CircuitState.OPEN

    # TTS circuit remains healthy and functional
    assert tts_cb.state == CircuitState.CLOSED
    assert tts_cb.can_execute() is True


# -----------------------------------------------------------------------------
# 2. Retry Policy Behavior
# -----------------------------------------------------------------------------

def test_retry_policy_identifies_transient_vs_non_retryable():
    """Retry policy distinguishes transient transport errors from fatal client errors."""
    policy = BhashiniRetryPolicy(max_retries=1)

    # Transient errors -> retryable
    assert policy.is_retryable(httpx.ConnectError("Connection refused")) is True
    assert policy.is_retryable(httpx.ConnectTimeout("Connect timeout")) is True
    assert policy.is_retryable(httpx.ReadTimeout("Read timeout")) is True

    resp_503 = httpx.Response(503, request=httpx.Request("POST", "https://api.test"))
    assert policy.is_retryable(httpx.HTTPStatusError("503", request=resp_503.request, response=resp_503)) is True

    resp_429 = httpx.Response(429, request=httpx.Request("POST", "https://api.test"))
    assert policy.is_retryable(httpx.HTTPStatusError("429", request=resp_429.request, response=resp_429)) is True

    # Non-retryable errors -> never retried
    resp_400 = httpx.Response(400, request=httpx.Request("POST", "https://api.test"))
    assert policy.is_retryable(httpx.HTTPStatusError("400", request=resp_400.request, response=resp_400)) is False

    resp_401 = httpx.Response(401, request=httpx.Request("POST", "https://api.test"))
    assert policy.is_retryable(httpx.HTTPStatusError("401", request=resp_401.request, response=resp_401)) is False

    resp_422 = httpx.Response(422, request=httpx.Request("POST", "https://api.test"))
    assert policy.is_retryable(httpx.HTTPStatusError("422", request=resp_422.request, response=resp_422)) is False

    assert policy.is_retryable(AudioValidationError("Bad audio")) is False
    assert policy.is_retryable(UnsupportedLanguageError("fr")) is False


def test_retry_policy_successful_retry_after_transient_failure():
    """Policy retries on transient network error and succeeds on second attempt."""
    policy = BhashiniRetryPolicy(max_retries=1, base_delay_seconds=0.01)
    cb = BhashiniCircuitBreaker(name="test", failure_threshold=3)

    mock_func = AsyncMock()
    # First attempt raises transient connect error; second attempt returns valid dict
    mock_func.side_effect = [
        httpx.ConnectError("Network glitch"),
        {"status": "success", "pipelineResponse": []},
    ]

    result = run_coro(policy.execute(mock_func, circuit_breaker=cb, operation_name="test_call"))
    assert result["status"] == "success"
    assert mock_func.call_count == 2
    assert cb.state == CircuitState.CLOSED
    assert cb.failure_count == 0


def test_retry_policy_exhausted_retries_trips_circuit():
    """Exhausting retry attempts records failure in circuit breaker and raises original error."""
    policy = BhashiniRetryPolicy(max_retries=1, base_delay_seconds=0.01)
    cb = BhashiniCircuitBreaker(name="test", failure_threshold=2)

    mock_func = AsyncMock()
    mock_func.side_effect = httpx.ConnectError("Permanent outage")

    with pytest.raises(httpx.ConnectError):
        run_coro(policy.execute(mock_func, circuit_breaker=cb))

    assert mock_func.call_count == 2
    assert cb.failure_count == 1  # 1 failure recorded for this overall operation


def test_retry_policy_does_not_retry_non_retryable_error():
    """Non-retryable 401 raises immediately without second attempt."""
    policy = BhashiniRetryPolicy(max_retries=2, base_delay_seconds=0.01)
    cb = BhashiniCircuitBreaker(name="test", failure_threshold=3)

    resp_401 = httpx.Response(401, request=httpx.Request("POST", "https://api.test"))
    mock_func = AsyncMock(side_effect=httpx.HTTPStatusError("Unauthorized", request=resp_401.request, response=resp_401))

    with pytest.raises(httpx.HTTPStatusError):
        run_coro(policy.execute(mock_func, circuit_breaker=cb))

    # Crucial: only 1 call made, no redundant billable retries
    assert mock_func.call_count == 1
