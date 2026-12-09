"""Cooperative cancellation token implementation for Phase 6 Orchestration.

Provides thread-safe, idempotent cooperative cancellation signaling across
in-flight worker threads and workflow scheduling loops.
"""

from datetime import datetime, timezone
import threading
from typing import Optional


class WorkflowCancelledError(Exception):
    """Raised when an operation is aborted due to workflow cancellation."""
    pass


class CancellationToken:
    """Thread-safe cooperative cancellation token."""

    def __init__(self) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._reason: Optional[str] = None
        self._cancelled_at: Optional[datetime] = None

    def cancel(self, reason: str = "User requested cancellation") -> None:
        """Signal cancellation cooperatively. Idempotent across multiple calls."""
        with self._lock:
            if not self._event.is_set():
                self._reason = reason
                self._cancelled_at = datetime.now(timezone.utc)
                self._event.set()

    def is_cancelled(self) -> bool:
        """Check whether cancellation has been requested."""
        return self._event.is_set()

    def check_cancelled(self) -> None:
        """Raise WorkflowCancelledError if cancellation has been requested."""
        if self._event.is_set():
            raise WorkflowCancelledError(self._reason or "Workflow was cancelled.")

    @property
    def reason(self) -> Optional[str]:
        """Human-readable cancellation reason."""
        with self._lock:
            return self._reason

    @property
    def cancelled_at(self) -> Optional[datetime]:
        """Timestamp when cancellation was signaled (UTC)."""
        with self._lock:
            return self._cancelled_at

    def wait(self, timeout: Optional[float] = None) -> bool:
        """Wait until cancelled or timeout elapsed."""
        return self._event.wait(timeout=timeout)

