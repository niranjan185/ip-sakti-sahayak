"""Workflow state models and bounded LRU registry for Phase 6 Orchestration.

Maintains lifecycle states, task records, and execution event logs with thread-safe
synchronization, protecting active workflows from eviction under capacity bounds.
"""

from collections import OrderedDict
from datetime import datetime, timezone
import logging
import sqlite3
import threading
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.core.config import get_settings
from backend.app.schemas.orchestrator import TaskPlan, TaskStatus, TaskType, WorkflowStatus
from backend.app.services.orchestration.cancellation import CancellationToken
from backend.app.services.orchestration.execution_events import ExecutionEvent

logger = logging.getLogger(__name__)


class WorkflowCapacityExhaustedError(RuntimeError):
    """Raised when maximum concurrent active workflow capacity is exhausted and no LRU eviction is safe."""
    pass


class TaskExecutionRecord(BaseModel):
    """Execution status and output record for an individual subtask."""
    task_id: str
    task_type: TaskType
    status: TaskStatus = TaskStatus.PENDING
    attempt_count: int = 0
    execution_duration_ms: float = 0.0
    result_data: Optional[Any] = None
    evidence_items: List[Dict[str, Any]] = Field(default_factory=list)
    failure_reason: Optional[str] = None
    state_history: List[Dict[str, Any]] = Field(default_factory=list)


class WorkflowState:
    """Thread-safe state container for an executing or completed orchestration workflow."""

    def __init__(
        self,
        workflow_id: str,
        plan: TaskPlan,
        cancellation_token: Optional[CancellationToken] = None,
        owner_id: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> None:
        self.workflow_id = workflow_id
        self.plan = plan
        settings = get_settings()
        self.owner_id = owner_id or getattr(settings, "ORCHESTRATOR_DEFAULT_PRINCIPAL", "default_local_user")
        self.request_id = request_id
        self.status = WorkflowStatus.PENDING
        self.created_at = datetime.now(timezone.utc)
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.cancellation_token = cancellation_token or CancellationToken()
        self.active_workers: int = 0
        self._lock = threading.Lock()

        # Initialize task records from plan
        self.task_states: Dict[str, TaskExecutionRecord] = {}
        for task in plan.tasks:
            self.task_states[task.task_id] = TaskExecutionRecord(
                task_id=task.task_id,
                task_type=task.task_type,
                status=task.status,
            )

        self.events: List[ExecutionEvent] = []
        self.evidence_package: Optional[Any] = None
        self.report: Optional[Any] = None
        self.error_summary: Optional[str] = None

    def set_report(self, report: Any) -> None:
        """Safely attach synthesized research report."""
        with self._lock:
            self.report = report

    def get_report(self) -> Optional[Any]:
        """Retrieve attached report safely."""
        with self._lock:
            return self.report

    def set_evidence_package(self, package: Any) -> None:
        """Safely attach aggregated evidence package."""
        with self._lock:
            self.evidence_package = package

    def get_evidence_package(self) -> Optional[Any]:
        """Retrieve attached evidence package safely."""
        with self._lock:
            return self.evidence_package

    def is_active(self) -> bool:
        """True if the workflow is pending, running, or has actively executing worker threads."""
        with self._lock:
            if self.active_workers > 0:
                return True
            return self.status in [WorkflowStatus.PENDING, WorkflowStatus.RUNNING]

    def is_terminal(self) -> bool:
        """True if the workflow has reached a terminal execution status."""
        with self._lock:
            return self.status in [
                WorkflowStatus.COMPLETED,
                WorkflowStatus.PARTIALLY_COMPLETED,
                WorkflowStatus.NEEDS_CLARIFICATION,
                WorkflowStatus.FAILED,
                WorkflowStatus.CANCELLED,
                WorkflowStatus.TIMED_OUT,
            ]

    def get_completed_tasks(self) -> List[str]:
        """List task IDs that reached COMPLETED status."""
        with self._lock:
            return [tid for tid, rec in self.task_states.items() if rec.status == TaskStatus.COMPLETED]

    def get_failed_tasks(self) -> List[str]:
        """List task IDs that reached FAILED status."""
        with self._lock:
            return [tid for tid, rec in self.task_states.items() if rec.status == TaskStatus.FAILED]

    def get_skipped_tasks(self) -> List[str]:
        """List task IDs that reached SKIPPED status."""
        with self._lock:
            return [tid for tid, rec in self.task_states.items() if rec.status == TaskStatus.SKIPPED]

    def record_event(self, event: ExecutionEvent) -> None:
        """Safely record an execution lifecycle event."""
        with self._lock:
            self.events.append(event)


class WorkflowStateRegistry:
    """Thread-safe, bounded in-memory LRU state cache for orchestration workflows with SQLite backing."""

    def __init__(
        self,
        capacity: Optional[int] = None,
        persistence_store: Optional[Any] = None,
    ) -> None:
        settings = get_settings()
        self.capacity = capacity or getattr(settings, "ORCHESTRATOR_STATE_CACHE_SIZE", 50)
        self.persistence = persistence_store
        self._store: OrderedDict[str, WorkflowState] = OrderedDict()
        self._lock = threading.RLock()

    def register(self, workflow: WorkflowState) -> None:
        """Register a workflow in the bounded LRU cache and persist to SQLite if configured.
        
        Raises:
            WorkflowCapacityExhaustedError: If all slots are occupied by active workflows.
        """
        with self._lock:
            wf_id = workflow.workflow_id
            if wf_id in self._store:
                self._store.move_to_end(wf_id)
                self._store[wf_id] = workflow
            else:
                if len(self._store) >= self.capacity:
                    # Find oldest non-active workflow to evict
                    evicted_id = None
                    for candidate_id, candidate_wf in self._store.items():
                        if not candidate_wf.is_active():
                            evicted_id = candidate_id
                            break

                    if evicted_id is None:
                        raise WorkflowCapacityExhaustedError(
                            f"Workflow state cache capacity ({self.capacity}) exhausted. "
                            f"All registered workflows are actively executing and cannot be evicted."
                        )

                    logger.info("LRU evicting inactive workflow state: %s", evicted_id)
                    del self._store[evicted_id]

                self._store[wf_id] = workflow

        # Write-through persistence
        if self.persistence is not None:
            try:
                self.persistence.save_workflow(workflow)
            except Exception as ex:
                logger.error("Failed to persist workflow %s to SQLite: %s", workflow.workflow_id, ex)

    def persist(self, workflow: WorkflowState) -> None:
        """Explicitly write-through a workflow's current state to persistence store."""
        with self._lock:
            if workflow.workflow_id not in self._store:
                return
        if hasattr(workflow, "cancellation_token") and workflow.cancellation_token.reason == "Registry cleared":
            return
        if self.persistence is not None:
            try:
                self.persistence.save_workflow(workflow)
            except Exception as ex:
                logger.error("Failed to persist workflow %s state to SQLite: %s", workflow.workflow_id, ex)

    def get(self, workflow_id: str, owner_id: Optional[str] = None) -> Optional[WorkflowState]:
        """Retrieve a workflow state by ID, checking RAM cache then SQLite persistence, enforcing owner_id."""
        with self._lock:
            if workflow_id in self._store:
                candidate = self._store[workflow_id]
                if owner_id is not None and getattr(candidate, "owner_id", None) != owner_id:
                    # Non-disclosing ownership check
                    return None
                self._store.move_to_end(workflow_id)
                return candidate

        # Cache miss: check persistence store if configured
        if self.persistence is not None:
            try:
                wf = self.persistence.get_workflow(workflow_id, owner_id=owner_id)
                if wf is not None:
                    with self._lock:
                        if len(self._store) < self.capacity:
                            self._store[workflow_id] = wf
                        else:
                            for candidate_id, candidate_wf in list(self._store.items()):
                                if not candidate_wf.is_active():
                                    del self._store[candidate_id]
                                    self._store[workflow_id] = wf
                                    break
                    return wf
            except Exception as ex:
                logger.warning("Error fetching workflow %s from persistence: %s", workflow_id, ex)

        return None

    def remove(self, workflow_id: str) -> bool:
        """Remove a workflow from the cache."""
        with self._lock:
            if workflow_id in self._store:
                del self._store[workflow_id]
                return True
            return False

    def size(self) -> int:
        """Count of currently retained workflow states."""
        with self._lock:
            return len(self._store)

    def __len__(self) -> int:
        """Allow len(registry)."""
        return self.size()

    def __bool__(self) -> bool:
        """Always evaluate to True even when empty."""
        return True

    def clear(self) -> None:
        """Clear all retained states (primarily for testing)."""
        with self._lock:
            for wf in self._store.values():
                if hasattr(wf, "cancellation_token"):
                    wf.cancellation_token.cancel("Registry cleared")
            self._store.clear()
        if self.persistence is not None:
            def _do_clear(conn: sqlite3.Connection):
                conn.execute("DELETE FROM workflows;")
                conn.execute("DELETE FROM idempotency_records;")
            try:
                self.persistence._execute_write(_do_clear)
            except Exception as ex:
                logger.warning("Error clearing persistence in clear(): %s", ex)

