"""Task Executor for Phase 6 Multi-Source Orchestration.

Manages execution of an individual specialist subtask, enforces input validation,
context propagation, timeout guards, retry categorization, and output validation.
"""

from dataclasses import dataclass, field
import logging
import time
from typing import Any, Dict, List, Optional

from backend.app.schemas.orchestrator import TaskNode, TaskStatus
from backend.app.services.orchestration.adapter_registry import SpecialistAdapterRegistry
from backend.app.services.orchestration.cancellation import WorkflowCancelledError
from backend.app.services.orchestration.execution_context import TaskExecutionContext
from backend.app.services.orchestration.result_validator import ResultValidator

logger = logging.getLogger(__name__)


# Explicit transient error types eligible for a single retry
TRANSIENT_ERROR_TYPES = (
    TimeoutError,
    ConnectionError,
    OSError,
)


@dataclass
class TaskExecutionResult:
    """Outcome report for an executed subtask attempt."""
    task_id: str
    status: TaskStatus
    result_data: Optional[Any] = None
    evidence_items: List[Dict[str, Any]] = field(default_factory=list)
    duration_ms: float = 0.0
    failure_reason: Optional[str] = None
    is_retryable: bool = False


class TaskExecutor:
    """Executes a single specialist task against its registered adapter."""

    def __init__(self, adapter_registry: Optional[SpecialistAdapterRegistry] = None) -> None:
        self.adapter_registry = adapter_registry or SpecialistAdapterRegistry()

    def execute_task(
        self,
        task: TaskNode,
        context: TaskExecutionContext,
    ) -> TaskExecutionResult:
        """Execute a subtask within the provided execution context."""
        start_time = time.perf_counter()

        # 1. Pre-execution cancellation check
        if context.is_cancelled():
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.SKIPPED,
                failure_reason="Workflow cancelled before subtask execution",
                is_retryable=False,
            )

        # 2. Pre-execution timeout check
        if context.is_expired():
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                failure_reason="Execution deadline elapsed before subtask dispatch",
                is_retryable=False,
            )

        # 3. Lookup registered specialist adapter
        try:
            adapter = self.adapter_registry.get_adapter(task.task_type)
        except (KeyError, ValueError) as ex:
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                failure_reason=f"No registered specialist adapter for TaskType '{task.task_type.value}': {ex}",
                is_retryable=False,
            )

        # 4. Context propagation from upstream dependencies
        enriched_input = dict(task.input_context)
        for dep_id in task.dependencies:
            upstream_res = context.get_upstream_result(dep_id)
            if upstream_res is not None:
                # Propagate relevant upstream signals
                if hasattr(upstream_res, "formulations") and upstream_res.formulations:
                    # Classical formulation result -> propagate monograph ID or name to prior-art / ABS
                    monograph_ids = [f.monograph_id for f in upstream_res.formulations if hasattr(f, "monograph_id")]
                    if monograph_ids and "target_monograph_ids" not in enriched_input:
                        enriched_input["target_monograph_ids"] = monograph_ids
                elif isinstance(upstream_res, list):
                    # Botanical disambiguation result -> propagate candidate species
                    species = [getattr(e, "accepted_botanical_binomial", None) for e in upstream_res if hasattr(e, "accepted_botanical_binomial")]
                    species = [s for s in species if s]
                    if species and "botanical_identifiers" not in enriched_input:
                        enriched_input["botanical_identifiers"] = species

        # 5. Validate input context via adapter
        is_valid_input, input_err = adapter.validate_inputs(enriched_input)
        if not is_valid_input:
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                failure_reason=f"Input context validation failed: {input_err}",
                is_retryable=False,
            )

        # 6. Prepare typed request model
        try:
            prepared_request = adapter.prepare_request(enriched_input)
        except Exception as ex:
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                failure_reason=f"Request preparation error: {str(ex)}",
                is_retryable=False,
            )

        # 7. Execute specialist service
        raw_output = None
        try:
            # Check cancellation immediately before calling underlying service
            context.check_cancelled()

            raw_output = adapter.execute(prepared_request, context=context)

            # Check cancellation immediately after service execution returns
            if context.is_cancelled():
                return TaskExecutionResult(
                    task_id=task.task_id,
                    status=TaskStatus.SKIPPED,
                    failure_reason="Workflow cancelled during subtask execution",
                    is_retryable=False,
                )

        except WorkflowCancelledError:
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.SKIPPED,
                failure_reason="Subtask aborted due to cooperative workflow cancellation",
                is_retryable=False,
            )
        except TRANSIENT_ERROR_TYPES as ex:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            logger.warning("Transient error in task '%s': %s", task.task_id, ex)
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                duration_ms=duration_ms,
                failure_reason=f"Transient service error: {str(ex)}",
                is_retryable=True,
            )
        except Exception as ex:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            logger.error("Non-retryable error in task '%s': %s", task.task_id, ex, exc_info=True)
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                duration_ms=duration_ms,
                failure_reason=f"Specialist execution error: {str(ex)}",
                is_retryable=False,
            )

        duration_ms = (time.perf_counter() - start_time) * 1000.0

        # Check if deadline expired during execution
        if context.is_expired():
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                duration_ms=duration_ms,
                failure_reason="Subtask exceeded timeout limit",
                is_retryable=True,  # Timeouts are considered transient/retryable once
            )

        # 8. Validate output structure and extract evidence
        is_valid_out, out_err, evidence_items = ResultValidator.validate_task_result(
            task_type=task.task_type,
            result=raw_output,
            context=context,
        )
        if not is_valid_out:
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.FAILED,
                duration_ms=duration_ms,
                failure_reason=f"Output validation failed: {out_err}",
                is_retryable=False,
            )

        # 9. Check if output indicates an explicit clarification requirement
        if hasattr(raw_output, "clarification_required") and getattr(raw_output, "clarification_required"):
            return TaskExecutionResult(
                task_id=task.task_id,
                status=TaskStatus.NEEDS_CLARIFICATION,
                result_data=raw_output,
                evidence_items=evidence_items,
                duration_ms=duration_ms,
                failure_reason=getattr(raw_output, "clarification_prompt", "Missing critical information"),
                is_retryable=False,
            )

        # 10. Normal successful completion
        return TaskExecutionResult(
            task_id=task.task_id,
            status=TaskStatus.COMPLETED,
            result_data=raw_output,
            evidence_items=evidence_items,
            duration_ms=duration_ms,
            failure_reason=None,
            is_retryable=False,
        )

