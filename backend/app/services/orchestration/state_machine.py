"""Finite State Machine & Lifecycle Transition Governance for Phase 6 Orchestration.

Enforces strict legal state transitions for task nodes, prevents silent overwrites
of terminal states, and audits transition histories with timezone-aware timestamps.
"""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, Optional, Set, Tuple

from backend.app.schemas.orchestrator import TaskStatus

logger = logging.getLogger(__name__)


class IllegalStateTransitionError(ValueError):
    """Raised when an illegal or unauthorized task state transition is attempted."""
    pass


class TaskStateMachine:
    """Enforces legal lifecycle transitions for subtask nodes in an execution DAG."""

    # Set of permitted directed transitions (from_state, to_state)
    LEGAL_TRANSITIONS: Set[Tuple[TaskStatus, TaskStatus]] = {
        # Initial dependency resolution
        (TaskStatus.PENDING, TaskStatus.READY),
        (TaskStatus.PENDING, TaskStatus.SKIPPED),
        # Worker allocation
        (TaskStatus.READY, TaskStatus.RUNNING),
        (TaskStatus.READY, TaskStatus.SKIPPED),
        # Execution outcomes
        (TaskStatus.RUNNING, TaskStatus.COMPLETED),
        (TaskStatus.RUNNING, TaskStatus.FAILED),
        (TaskStatus.RUNNING, TaskStatus.NEEDS_CLARIFICATION),
        (TaskStatus.RUNNING, TaskStatus.SKIPPED),
        # Retry transitions
        (TaskStatus.RUNNING, TaskStatus.READY),
        (TaskStatus.FAILED, TaskStatus.READY),
    }

    # Truly terminal states that cannot be overwritten once set
    TERMINAL_STATES: Set[TaskStatus] = {
        TaskStatus.COMPLETED,
        TaskStatus.SKIPPED,
        TaskStatus.NEEDS_CLARIFICATION,
        TaskStatus.FAILED,
    }

    @classmethod
    def can_transition(cls, from_state: TaskStatus, to_state: TaskStatus) -> bool:
        """Check whether a transition is permitted by the state machine."""
        if from_state in cls.TERMINAL_STATES:
            return False
        return (from_state, to_state) in cls.LEGAL_TRANSITIONS

    @classmethod
    def validate_transition(
        cls,
        task_id: str,
        from_state: TaskStatus,
        to_state: TaskStatus,
        reason: Optional[str] = None,
    ) -> None:
        """Validate state transition, raising IllegalStateTransitionError if unauthorized.
        
        Raises:
            IllegalStateTransitionError: If the transition is illegal or attempts to overwrite a terminal state.
        """
        if from_state in cls.TERMINAL_STATES:
            raise IllegalStateTransitionError(
                f"Cannot transition task '{task_id}' from terminal state '{from_state.value}' "
                f"to '{to_state.value}'. Terminal states are immutable."
            )

        if (from_state, to_state) not in cls.LEGAL_TRANSITIONS:
            raise IllegalStateTransitionError(
                f"Illegal state transition for task '{task_id}': "
                f"'{from_state.value}' -> '{to_state.value}' is not permitted by governance rules. "
                f"Reason: {reason or 'None provided'}."
            )

    @classmethod
    def create_transition_record(
        cls,
        task_id: str,
        from_state: TaskStatus,
        to_state: TaskStatus,
        reason: str,
        attempt_number: int = 1,
        error_code: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Audit and format a state transition record."""
        cls.validate_transition(task_id, from_state, to_state, reason=reason)
        return {
            "task_id": task_id,
            "previous_state": from_state.value,
            "new_state": to_state.value,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "reason": reason,
            "attempt_number": attempt_number,
            "error_code": error_code,
        }
