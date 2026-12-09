"""Deterministic DAG Task Scheduler for Phase 6 Orchestration.

Evaluates prerequisite dependency resolution, computes ready tasks, propagates
upstream failure skipping, and enforces deterministic task selection ordering.
"""

import logging
from typing import List, Optional, Set, Tuple

from backend.app.schemas.orchestrator import TaskNode, TaskPlan, TaskStatus
from backend.app.services.orchestration.state_machine import TaskStateMachine
from backend.app.services.orchestration.workflow_state import WorkflowState

logger = logging.getLogger(__name__)


class TaskScheduler:
    """Schedules tasks within a DAG according to dependency completion status and worker concurrency."""

    @classmethod
    def evaluate_dependencies(cls, workflow: WorkflowState) -> List[Tuple[str, TaskStatus, str]]:
        """Evaluate PENDING tasks and identify state transitions (to READY or SKIPPED).
        
        Returns:
            List of tuples: (task_id, new_status, reason)
        """
        transitions: List[Tuple[str, TaskStatus, str]] = []
        task_nodes_map = {t.task_id: t for t in workflow.plan.tasks}

        for task in workflow.plan.tasks:
            rec = workflow.task_states.get(task.task_id)
            if rec is None or rec.status != TaskStatus.PENDING:
                continue

            # Case A: Task has zero dependencies -> READY
            if not task.dependencies:
                transitions.append((task.task_id, TaskStatus.READY, "Zero dependencies; immediately eligible"))
                continue

            # Case B: Evaluate upstream dependency states
            all_completed = True
            blocking_dep_id = None
            blocking_status = None

            for dep_id in task.dependencies:
                dep_rec = workflow.task_states.get(dep_id)
                if dep_rec is None:
                    all_completed = False
                    blocking_dep_id = dep_id
                    blocking_status = TaskStatus.FAILED
                    break

                if dep_rec.status in [TaskStatus.FAILED, TaskStatus.SKIPPED, TaskStatus.NEEDS_CLARIFICATION]:
                    all_completed = False
                    blocking_dep_id = dep_id
                    blocking_status = dep_rec.status
                    break
                elif dep_rec.status != TaskStatus.COMPLETED:
                    all_completed = False
                    # Dependency still pending or running

            if blocking_dep_id is not None:
                # Upstream dependency failed, skipped, or needs clarification -> skip this task
                reason = f"Prerequisite dependency '{blocking_dep_id}' terminated in state '{blocking_status.value}'"
                transitions.append((task.task_id, TaskStatus.SKIPPED, reason))
            elif all_completed:
                transitions.append((task.task_id, TaskStatus.READY, "All prerequisite dependencies successfully COMPLETED"))

        return transitions

    @classmethod
    def select_next_tasks(
        cls,
        workflow: WorkflowState,
        available_slots: int,
    ) -> List[TaskNode]:
        """Select next batch of READY tasks deterministically up to available worker capacity."""
        if available_slots <= 0:
            return []

        task_nodes_map = {t.task_id: t for t in workflow.plan.tasks}
        ready_tasks: List[TaskNode] = []

        # Iterate in deterministic plan order
        for task in workflow.plan.tasks:
            rec = workflow.task_states.get(task.task_id)
            if rec and rec.status == TaskStatus.READY:
                ready_tasks.append(task)
                if len(ready_tasks) >= available_slots:
                    break

        return ready_tasks

    @classmethod
    def skip_unstarted_tasks_on_cancellation(
        cls, workflow: WorkflowState, reason: str = "Workflow cancelled"
    ) -> List[Tuple[str, TaskStatus, str]]:
        """Identify all PENDING and READY tasks to transition to SKIPPED when workflow is cancelled."""
        transitions: List[Tuple[str, TaskStatus, str]] = []
        for task in workflow.plan.tasks:
            rec = workflow.task_states.get(task.task_id)
            if rec and rec.status in [TaskStatus.PENDING, TaskStatus.READY]:
                transitions.append((task.task_id, TaskStatus.SKIPPED, reason))
        return transitions

