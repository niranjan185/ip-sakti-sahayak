"""Deterministic DAG Task Execution Engine for Phase 6 Multi-Source Orchestration.

Consumes validated TaskPlans, schedules subtasks by dependency completion, manages
finite state transitions, invokes specialist adapters via thread-pooled concurrency,
enforces timeouts and retries, and protects state immutability.
"""

from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from datetime import datetime, timezone
import logging
import time
from typing import Any, Dict, List, Optional, Set, Tuple
import uuid

from backend.app.core.config import get_settings
from backend.app.schemas.orchestrator import TaskNode, TaskPlan, TaskStatus, WorkflowStatus
from backend.app.services.orchestration.adapter_registry import SpecialistAdapterRegistry
from backend.app.services.orchestration.cancellation import CancellationToken
from backend.app.services.orchestration.execution_context import TaskExecutionContext
from backend.app.services.orchestration.execution_events import (
    ExecutionEvent,
    ExecutionEventBus,
    ExecutionEventType,
)
from backend.app.services.orchestration.state_machine import TaskStateMachine
from backend.app.services.orchestration.task_executor import TaskExecutionResult, TaskExecutor
from backend.app.services.orchestration.task_scheduler import TaskScheduler
from backend.app.services.orchestration.validator import PlanValidator
from backend.app.services.orchestration.workflow_state import WorkflowState, WorkflowStateRegistry

logger = logging.getLogger(__name__)


class ExecutionEngine:
    """Coordinates deterministic DAG execution, thread-pooled worker dispatch, and lifecycle state."""

    def __init__(
        self,
        max_workers: Optional[int] = None,
        adapter_registry: Optional[SpecialistAdapterRegistry] = None,
        state_registry: Optional[WorkflowStateRegistry] = None,
        validator: Optional[PlanValidator] = None,
        executor: Optional[TaskExecutor] = None,
        event_bus: Optional[ExecutionEventBus] = None,
    ) -> None:
        settings = get_settings()
        self.initial_workers = max_workers or getattr(settings, "ORCHESTRATOR_INITIAL_WORKERS", 1)
        self.max_configured_workers = getattr(settings, "ORCHESTRATOR_MAX_WORKERS", 2)
        # Concurrency strictly bounded between 1 and configured maximum
        self.max_workers = max(1, min(self.max_configured_workers, self.initial_workers))

        self.adapter_registry = adapter_registry or SpecialistAdapterRegistry()
        self.state_registry = state_registry if state_registry is not None else WorkflowStateRegistry()
        self.validator = validator or PlanValidator(adapter_registry=self.adapter_registry)
        self.executor = executor or TaskExecutor(adapter_registry=self.adapter_registry)
        self.event_bus = event_bus or ExecutionEventBus()

    def execute_plan(
        self,
        plan: TaskPlan,
        workflow_id: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        workflow: Optional[WorkflowState] = None,
    ) -> WorkflowState:
        """Execute a validated TaskPlan deterministically through registered specialist adapters.
        
        Raises:
            ValueError: If the input plan is invalid or fails validation.
        """
        # 1. Validate plan before execution
        is_valid, validation_errors = self.validator.validate_plan(plan)
        if not is_valid:
            raise ValueError(
                f"Cannot execute invalid task plan. Governance violations: {validation_errors}"
            )

        workflow_id = workflow_id or (workflow.workflow_id if workflow else f"wf-{uuid.uuid4().hex[:8]}")
        settings = get_settings()
        workflow_timeout = timeout_seconds or getattr(settings, "ORCHESTRATOR_WORKFLOW_TIMEOUT_SECONDS", 20.0)

        # 2. Initialize and register WorkflowState (or adopt pre-registered workflow)
        if workflow is not None:
            cancellation_token = workflow.cancellation_token
        else:
            existing_wf = self.state_registry.get(workflow_id)
            if existing_wf is not None:
                workflow = existing_wf
                cancellation_token = workflow.cancellation_token
            else:
                cancellation_token = CancellationToken()
                workflow = WorkflowState(
                    workflow_id=workflow_id,
                    plan=plan,
                    cancellation_token=cancellation_token,
                )
                self.state_registry.register(workflow)

        # Handle pre-cancellation
        if cancellation_token.is_cancelled():
            if cancellation_token.reason == "Registry cleared":
                return workflow
            workflow.status = WorkflowStatus.CANCELLED
            workflow.completed_at = datetime.now(timezone.utc)
            skip_transitions = TaskScheduler.skip_unstarted_tasks_on_cancellation(
                workflow, reason=cancellation_token.reason or "Workflow cancelled before execution"
            )
            for task_id, new_status, reason in skip_transitions:
                rec = workflow.task_states[task_id]
                rec.status = TaskStatus.SKIPPED
                rec.failure_reason = reason
            return workflow

        # Mark workflow started
        workflow.started_at = datetime.now(timezone.utc)
        workflow.status = WorkflowStatus.RUNNING

        start_event = ExecutionEvent(
            workflow_id=workflow_id,
            event_type=ExecutionEventType.WORKFLOW_STARTED,
            details={"total_tasks": plan.total_tasks, "max_workers": self.max_workers},
        )
        workflow.record_event(start_event)
        self.event_bus.publish(start_event)

        workflow_deadline = time.time() + workflow_timeout
        active_futures: Dict[Future, Tuple[TaskNode, TaskExecutionContext]] = {}

        # 3. Dedicated thread pool bounded to configured max_workers
        with ThreadPoolExecutor(max_workers=self.max_workers) as thread_pool:
            while True:
                # A. Evaluate dependencies and identify newly READY or SKIPPED tasks
                transitions = TaskScheduler.evaluate_dependencies(workflow)
                for task_id, new_status, reason in transitions:
                    rec = workflow.task_states[task_id]
                    try:
                        record_dict = TaskStateMachine.create_transition_record(
                            task_id=task_id,
                            from_state=rec.status,
                            to_state=new_status,
                            reason=reason,
                            attempt_number=rec.attempt_count + 1,
                        )
                        prev_state = rec.status
                        rec.status = new_status
                        if new_status == TaskStatus.SKIPPED:
                            rec.failure_reason = reason
                        rec.state_history.append(record_dict)

                        event_type = (
                            ExecutionEventType.TASK_READY
                            if new_status == TaskStatus.READY
                            else ExecutionEventType.TASK_SKIPPED
                        )
                        ev = ExecutionEvent(
                            workflow_id=workflow_id,
                            event_type=event_type,
                            task_id=task_id,
                            previous_state=prev_state,
                            new_state=new_status,
                            details={"reason": reason},
                        )
                        workflow.record_event(ev)
                        self.event_bus.publish(ev)
                    except Exception as ex:
                        logger.error("State transition error for task %s: %s", task_id, ex)

                # B. Check cancellation
                if cancellation_token.is_cancelled():
                    # Skip all unstarted tasks
                    skip_transitions = TaskScheduler.skip_unstarted_tasks_on_cancellation(
                        workflow, reason=cancellation_token.reason or "Workflow cancelled"
                    )
                    for task_id, new_status, reason in skip_transitions:
                        rec = workflow.task_states[task_id]
                        if rec.status not in TaskStateMachine.TERMINAL_STATES:
                            rec.status = TaskStatus.SKIPPED
                            rec.failure_reason = reason
                            ev = ExecutionEvent(
                                workflow_id=workflow_id,
                                event_type=ExecutionEventType.TASK_SKIPPED,
                                task_id=task_id,
                                details={"reason": reason},
                            )
                            workflow.record_event(ev)
                            self.event_bus.publish(ev)

                # C. Check workflow deadline
                if time.time() >= workflow_deadline and not cancellation_token.is_cancelled():
                    logger.warning("Workflow %s exceeded overall deadline of %.1fs", workflow_id, workflow_timeout)
                    cancellation_token.cancel("Workflow timeout exceeded")
                    timeout_event = ExecutionEvent(
                        workflow_id=workflow_id,
                        event_type=ExecutionEventType.WORKFLOW_TIMED_OUT,
                        details={"workflow_timeout_seconds": workflow_timeout},
                    )
                    workflow.record_event(timeout_event)
                    self.event_bus.publish(timeout_event)
                    continue

                # D. Select and dispatch next READY tasks up to available worker slots
                available_slots = self.max_workers - workflow.active_workers
                if available_slots > 0 and not cancellation_token.is_cancelled():
                    tasks_to_dispatch = TaskScheduler.select_next_tasks(workflow, available_slots)
                    for task in tasks_to_dispatch:
                        rec = workflow.task_states[task.task_id]
                        # Transition READY -> RUNNING
                        try:
                            transition_rec = TaskStateMachine.create_transition_record(
                                task_id=task.task_id,
                                from_state=rec.status,
                                to_state=TaskStatus.RUNNING,
                                reason="Allocated thread pool worker",
                                attempt_number=rec.attempt_count + 1,
                            )
                            prev_state = rec.status
                            rec.status = TaskStatus.RUNNING
                            rec.attempt_count += 1
                            rec.state_history.append(transition_rec)

                            workflow.active_workers += 1

                            # Build execution context
                            upstream_data = {
                                dep_id: workflow.task_states[dep_id].result_data
                                for dep_id in task.dependencies
                                if dep_id in workflow.task_states and workflow.task_states[dep_id].result_data is not None
                            }

                            task_deadline = time.time() + task.timeout_seconds
                            ctx = TaskExecutionContext(
                                workflow_id=workflow_id,
                                task_id=task.task_id,
                                jurisdiction=task.jurisdiction,
                                input_context=dict(task.input_context),
                                upstream_outputs=upstream_data,
                                conditional_context=task.conditional_context,
                                cancellation_token=cancellation_token,
                                task_deadline=task_deadline,
                                workflow_deadline=workflow_deadline,
                                attempt_number=rec.attempt_count,
                            )

                            future = thread_pool.submit(self.executor.execute_task, task, ctx)
                            active_futures[future] = (task, ctx)

                            start_ev = ExecutionEvent(
                                workflow_id=workflow_id,
                                event_type=ExecutionEventType.TASK_STARTED,
                                task_id=task.task_id,
                                previous_state=prev_state,
                                new_state=TaskStatus.RUNNING,
                                attempt_number=rec.attempt_count,
                            )
                            workflow.record_event(start_ev)
                            self.event_bus.publish(start_ev)
                        except Exception as ex:
                            logger.error("Failed to dispatch task %s: %s", task.task_id, ex)

                # E. If no active futures remain, check if workflow reached complete termination
                if not active_futures:
                    # Check if all tasks have reached a terminal state
                    all_terminal = all(
                        rec.status in TaskStateMachine.TERMINAL_STATES
                        for rec in workflow.task_states.values()
                    )
                    if all_terminal or cancellation_token.is_cancelled():
                        break
                    # If some tasks are pending but cannot become ready, scheduler will resolve them in next loop
                    time.sleep(0.01)
                    continue

                # F. Wait for at least one active future to complete (with timeout bound)
                done, _ = wait(list(active_futures.keys()), timeout=0.05, return_when=FIRST_COMPLETED)
                for future in done:
                    task, ctx = active_futures.pop(future)
                    workflow.active_workers = max(0, workflow.active_workers - 1)
                    rec = workflow.task_states[task.task_id]

                    try:
                        result: TaskExecutionResult = future.result()
                    except Exception as ex:
                        logger.error("Unhandled exception from worker future for task %s: %s", task.task_id, ex)
                        result = TaskExecutionResult(
                            task_id=task.task_id,
                            status=TaskStatus.FAILED,
                            failure_reason=f"Worker exception: {str(ex)}",
                            is_retryable=False,
                        )

                    # LATE WORKER RESULT PROTECTION:
                    # If task already reached a terminal state (e.g. timed out or cancelled), late result is dropped!
                    if rec.status in TaskStateMachine.TERMINAL_STATES:
                        logger.warning(
                            "Dropped late worker result for task '%s'; task is already in terminal state '%s'",
                            task.task_id,
                            rec.status.value,
                        )
                        continue

                    # Process execution outcome
                    if result.status == TaskStatus.COMPLETED:
                        rec.status = TaskStatus.COMPLETED
                        rec.result_data = result.result_data
                        rec.evidence_items = result.evidence_items
                        rec.execution_duration_ms = result.duration_ms
                        rec.failure_reason = None

                        ev = ExecutionEvent(
                            workflow_id=workflow_id,
                            event_type=ExecutionEventType.TASK_COMPLETED,
                            task_id=task.task_id,
                            previous_state=TaskStatus.RUNNING,
                            new_state=TaskStatus.COMPLETED,
                            attempt_number=rec.attempt_count,
                            details={"duration_ms": result.duration_ms, "evidence_count": len(result.evidence_items)},
                        )
                        workflow.record_event(ev)
                        self.event_bus.publish(ev)

                    elif result.status == TaskStatus.NEEDS_CLARIFICATION:
                        rec.status = TaskStatus.NEEDS_CLARIFICATION
                        rec.result_data = result.result_data
                        rec.evidence_items = result.evidence_items
                        rec.execution_duration_ms = result.duration_ms
                        rec.failure_reason = result.failure_reason

                        ev = ExecutionEvent(
                            workflow_id=workflow_id,
                            event_type=ExecutionEventType.TASK_NEEDS_CLARIFICATION,
                            task_id=task.task_id,
                            previous_state=TaskStatus.RUNNING,
                            new_state=TaskStatus.NEEDS_CLARIFICATION,
                            attempt_number=rec.attempt_count,
                            details={"clarification_prompt": result.failure_reason},
                        )
                        workflow.record_event(ev)
                        self.event_bus.publish(ev)

                    elif result.status == TaskStatus.SKIPPED:
                        rec.status = TaskStatus.SKIPPED
                        rec.failure_reason = result.failure_reason

                        ev = ExecutionEvent(
                            workflow_id=workflow_id,
                            event_type=ExecutionEventType.TASK_SKIPPED,
                            task_id=task.task_id,
                            previous_state=TaskStatus.RUNNING,
                            new_state=TaskStatus.SKIPPED,
                            attempt_number=rec.attempt_count,
                            details={"reason": result.failure_reason},
                        )
                        workflow.record_event(ev)
                        self.event_bus.publish(ev)

                    else:  # FAILED
                        rec.execution_duration_ms = result.duration_ms
                        rec.failure_reason = result.failure_reason

                        # Check retry eligibility
                        can_retry = (
                            result.is_retryable
                            and rec.attempt_count <= task.max_retries
                            and not cancellation_token.is_cancelled()
                            and time.time() < workflow_deadline
                        )

                        if can_retry:
                            # Transition back to READY for a retry
                            rec.status = TaskStatus.READY
                            retry_ev = ExecutionEvent(
                                workflow_id=workflow_id,
                                event_type=ExecutionEventType.TASK_RETRYING,
                                task_id=task.task_id,
                                previous_state=TaskStatus.RUNNING,
                                new_state=TaskStatus.READY,
                                attempt_number=rec.attempt_count,
                                details={"reason": result.failure_reason},
                            )
                            workflow.record_event(retry_ev)
                            self.event_bus.publish(retry_ev)
                        else:
                            rec.status = TaskStatus.FAILED
                            fail_ev = ExecutionEvent(
                                workflow_id=workflow_id,
                                event_type=ExecutionEventType.TASK_FAILED,
                                task_id=task.task_id,
                                previous_state=TaskStatus.RUNNING,
                                new_state=TaskStatus.FAILED,
                                attempt_number=rec.attempt_count,
                                details={"failure_reason": result.failure_reason},
                            )
                            workflow.record_event(fail_ev)
                            self.event_bus.publish(fail_ev)

        # 4. Finalize overall workflow terminal status
        workflow.completed_at = datetime.now(timezone.utc)
        statuses = [rec.status for rec in workflow.task_states.values()]

        if cancellation_token.is_cancelled():
            if "timeout" in str(cancellation_token.reason).lower():
                workflow.status = WorkflowStatus.TIMED_OUT
            else:
                workflow.status = WorkflowStatus.CANCELLED
        elif all(s == TaskStatus.COMPLETED for s in statuses):
            workflow.status = WorkflowStatus.COMPLETED
        elif any(s == TaskStatus.NEEDS_CLARIFICATION for s in statuses):
            workflow.status = WorkflowStatus.NEEDS_CLARIFICATION
        elif all(s in [TaskStatus.FAILED, TaskStatus.SKIPPED] for s in statuses):
            workflow.status = WorkflowStatus.FAILED
        else:
            workflow.status = WorkflowStatus.PARTIALLY_COMPLETED

        final_event_type = (
            ExecutionEventType.WORKFLOW_CANCELLED
            if workflow.status == WorkflowStatus.CANCELLED
            else (
                ExecutionEventType.WORKFLOW_COMPLETED
                if workflow.status in [WorkflowStatus.COMPLETED, WorkflowStatus.PARTIALLY_COMPLETED]
                else ExecutionEventType.WORKFLOW_FAILED
            )
        )
        end_event = ExecutionEvent(
            workflow_id=workflow_id,
            event_type=final_event_type,
            details={
                "status": workflow.status.value,
                "completed_tasks": len(workflow.get_completed_tasks()),
                "failed_tasks": len(workflow.get_failed_tasks()),
                "skipped_tasks": len(workflow.get_skipped_tasks()),
            },
        )
        workflow.record_event(end_event)
        self.event_bus.publish(end_event)

        return workflow

    def cancel_workflow(self, workflow_id: str, reason: str = "User requested cancellation") -> bool:
        """Cooperatively cancel an in-flight workflow by ID. Idempotent across multiple calls."""
        workflow = self.state_registry.get(workflow_id)
        if workflow is None:
            return False

        workflow.cancellation_token.cancel(reason=reason)
        cancel_req_event = ExecutionEvent(
            workflow_id=workflow_id,
            event_type=ExecutionEventType.WORKFLOW_CANCEL_REQUESTED,
            details={"reason": reason},
        )
        workflow.record_event(cancel_req_event)
        self.event_bus.publish(cancel_req_event)
        return True
