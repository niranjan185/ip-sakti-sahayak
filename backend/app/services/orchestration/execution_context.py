"""Execution context models for Phase 6 Orchestration.

Maintains typed parameter bindings, upstream dependency outputs, deadline budgets,
sovereign jurisdiction boundaries, and cancellation tokens across specialist subtasks.
"""

from dataclasses import dataclass, field
import time
from typing import Any, Dict, Optional

from backend.app.core.constants import JurisdictionMode
from backend.app.services.orchestration.cancellation import CancellationToken


@dataclass
class TaskExecutionContext:
    """Restricted execution context supplied to a specialist task during invocation."""
    workflow_id: str
    task_id: str
    jurisdiction: JurisdictionMode
    input_context: Dict[str, Any]
    upstream_outputs: Dict[str, Any] = field(default_factory=dict)
    conditional_context: Optional[Dict[str, Any]] = None
    cancellation_token: CancellationToken = field(default_factory=CancellationToken)
    task_deadline: float = field(default_factory=lambda: time.time() + 5.0)
    workflow_deadline: float = field(default_factory=lambda: time.time() + 20.0)
    attempt_number: int = 1

    def remaining_task_seconds(self) -> float:
        """Remaining time budget for this specific subtask in seconds."""
        return max(0.0, self.task_deadline - time.time())

    def remaining_workflow_seconds(self) -> float:
        """Remaining time budget for the overall workflow in seconds."""
        return max(0.0, self.workflow_deadline - time.time())

    def effective_remaining_seconds(self) -> float:
        """Tightest remaining timeout constraint across subtask and workflow."""
        return min(self.remaining_task_seconds(), self.remaining_workflow_seconds())

    def is_expired(self) -> bool:
        """Check whether either the task deadline or workflow deadline has elapsed."""
        return self.effective_remaining_seconds() <= 0.0

    def is_cancelled(self) -> bool:
        """Check whether cooperative cancellation has been signaled."""
        return self.cancellation_token.is_cancelled()

    def check_cancelled(self) -> None:
        """Raise WorkflowCancelledError if cancellation has been signaled."""
        self.cancellation_token.check_cancelled()

    def get_upstream_result(self, dependency_task_id: str) -> Optional[Any]:
        """Safely access structured output produced by an upstream dependency task."""
        return self.upstream_outputs.get(dependency_task_id)

