"""Execution events and observability for Phase 6 Orchestration.

Produces structured, inspectable execution lifecycle events across workflow
and task state transitions without logging confidential user queries or raw document contents.
"""

from datetime import datetime, timezone
from enum import Enum
import logging
import threading
from typing import Any, Callable, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.schemas.orchestrator import TaskStatus

logger = logging.getLogger(__name__)


class ExecutionEventType(str, Enum):
    """Canonical event types for orchestration execution observability."""
    WORKFLOW_STARTED = "WORKFLOW_STARTED"
    TASK_READY = "TASK_READY"
    TASK_STARTED = "TASK_STARTED"
    TASK_COMPLETED = "TASK_COMPLETED"
    TASK_FAILED = "TASK_FAILED"
    TASK_RETRYING = "TASK_RETRYING"
    TASK_SKIPPED = "TASK_SKIPPED"
    TASK_NEEDS_CLARIFICATION = "TASK_NEEDS_CLARIFICATION"
    WORKFLOW_CANCEL_REQUESTED = "WORKFLOW_CANCEL_REQUESTED"
    WORKFLOW_CANCELLED = "WORKFLOW_CANCELLED"
    WORKFLOW_COMPLETED = "WORKFLOW_COMPLETED"
    WORKFLOW_FAILED = "WORKFLOW_FAILED"
    WORKFLOW_TIMED_OUT = "WORKFLOW_TIMED_OUT"
    EVIDENCE_AGGREGATION_STARTED = "EVIDENCE_AGGREGATION_STARTED"
    EVIDENCE_AGGREGATION_COMPLETED = "EVIDENCE_AGGREGATION_COMPLETED"
    SYNTHESIS_STARTED = "SYNTHESIS_STARTED"
    SYNTHESIS_COMPLETED = "SYNTHESIS_COMPLETED"


class ExecutionEvent(BaseModel):
    """Structured, inspectable execution lifecycle event."""
    workflow_id: str
    event_type: ExecutionEventType
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    task_id: Optional[str] = None
    previous_state: Optional[TaskStatus] = None
    new_state: Optional[TaskStatus] = None
    attempt_number: int = 1
    details: Dict[str, Any] = Field(default_factory=dict)


class ExecutionEventBus:
    """Thread-safe event dispatcher collecting and notifying execution observers."""

    def __init__(self) -> None:
        self._listeners: List[Callable[[ExecutionEvent], None]] = []
        self._lock = threading.Lock()

    def subscribe(self, listener: Callable[[ExecutionEvent], None]) -> None:
        """Register a callback for published events."""
        with self._lock:
            if listener not in self._listeners:
                self._listeners.append(listener)

    def unsubscribe(self, listener: Callable[[ExecutionEvent], None]) -> None:
        """Unregister a callback."""
        with self._lock:
            if listener in self._listeners:
                self._listeners.remove(listener)

    def publish(self, event: ExecutionEvent) -> None:
        """Dispatch event to all registered listeners safely."""
        with self._lock:
            current_listeners = list(self._listeners)

        for listener in current_listeners:
            try:
                listener(event)
            except Exception as ex:
                logger.warning("Execution event listener raised exception: %s", ex)

