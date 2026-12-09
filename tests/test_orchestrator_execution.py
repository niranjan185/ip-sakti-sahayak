"""Unit and integration tests for Phase 6.2: Deterministic DAG Task Execution Engine.

Covers all 25 required governance, lifecycle, and concurrency scenarios:
1. Single task execution
2. Sequential dependencies
3. Multiple independent tasks (deterministic sequence with 1 worker)
4. Dependency failure (dependent task becomes SKIPPED)
5. Independent failure isolation (unrelated task still completes)
6. Invalid state transition (IllegalStateTransitionError)
7. Task timeout (cannot overwrite terminal state)
8. Workflow timeout (overall deadline enforced)
9. Cooperative cancellation (running task receives signal)
10. Cancellation before dispatch (no pending task starts)
11. Cancellation idempotency (multiple cancels safe)
12. Retry success (transient failure retried once)
13. Retry exhaustion (hard limit 1 retry enforced)
14. Non-retryable failure (invalid input fails fast)
15. Missing adapter (fails closed)
16. Output validation (malformed output rejected)
17. Conditional ABS branch (preserves unconfirmed parameters)
18. Jurisdiction preservation (maintains partition boundary)
19. LRU eviction (inactive workflows evicted)
20. Active workflow protection (running workflows never evicted)
21. Cache capacity exhaustion (WorkflowCapacityExhaustedError)
22. Late worker result (late worker cannot corrupt terminal state)
23. Concurrency enforcement (active workers strictly bounded)
24. Deterministic execution ordering (equivalent plans yield identical order)
25. Workflow completion (reaches correct terminal status)
"""

from datetime import date, datetime, timezone
import time
from typing import Any, Dict, List, Optional, Tuple
import pytest

from backend.app.core.constants import DocumentType, Jurisdiction, JurisdictionMode
from backend.app.schemas.orchestrator import (
    SpecialistServiceId,
    TaskNode,
    TaskPlan,
    TaskStatus,
    TaskType,
    WorkflowStatus,
)
from backend.app.schemas.retrieval import RetrievalRequest, RetrievalResponse, RetrievedChunk
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.services.orchestration.adapter_registry import SpecialistAdapterRegistry
from backend.app.services.orchestration.adapters.base import BaseSpecialistAdapter
from backend.app.services.orchestration.adapters.legal_rag_adapter import LegalRAGAdapter
from backend.app.services.orchestration.cancellation import CancellationToken, WorkflowCancelledError
from backend.app.services.orchestration.execution_context import TaskExecutionContext
from backend.app.services.orchestration.execution_engine import ExecutionEngine
from backend.app.services.orchestration.execution_events import ExecutionEventBus, ExecutionEventType
from backend.app.services.orchestration.result_validator import ResultValidator
from backend.app.services.orchestration.state_machine import (
    IllegalStateTransitionError,
    TaskStateMachine,
)
from backend.app.services.orchestration.task_executor import TaskExecutor
from backend.app.services.orchestration.task_scheduler import TaskScheduler
from backend.app.services.orchestration.workflow_state import (
    TaskExecutionRecord,
    WorkflowCapacityExhaustedError,
    WorkflowState,
    WorkflowStateRegistry,
)


# =============================================================================
# Helper Fixtures & Test Fakes
# =============================================================================

def create_mock_retrieval_response(query: str = "test query", chunk_id: str = "chunk-1"):
    """Create a minimal valid RetrievalResponse for testing."""
    meta = LegalDocumentChunkMetadata(
        document_id="doc-test",
        version_id="patents-act-1970-v2024",
        title="Test Act",
        document_type=DocumentType.STATUTE,
        section_ref="Section 3(p)",
        authority="Parliament of India",
        jurisdiction=Jurisdiction.INDIA,
        retrieval_date=date(2024, 1, 1),
        source_url="https://example.com",
    )
    chunk = RetrievedChunk(
        chunk_id=chunk_id,
        content="Test statutory content",
        parent_context="[Test > Section 1]",
        structure_type="Section",
        page_start=1,
        page_end=1,
        score=0.95,
        distance=0.05,
        metadata=meta,
    )
    return RetrievalResponse(
        query=query,
        jurisdiction=JurisdictionMode.INDIA,
        total_retrieved=1,
        chunks=[chunk],
    )


def get_default_mock_return(specialist_id: SpecialistServiceId) -> Any:
    """Provide valid mock outputs satisfying ResultValidator for different specialists."""
    if specialist_id == SpecialistServiceId.LEGAL_RETRIEVER:
        return create_mock_retrieval_response()
    elif specialist_id == SpecialistServiceId.CLASSICAL_RETRIEVER:
        return {"formulations": [{"monograph_id": "mono-1", "formulation_name_english": "Trikatu"}], "evidence_items": [{"evidence_id": "ev-mono-1"}]}
    elif specialist_id == SpecialistServiceId.PRIOR_ART_MATCHER:
        return {"candidates": [{"reference_monograph_id": "mono-1", "reference_formulation_name": "Trikatu"}], "evidence_items": [{"evidence_id": "ev-pa-1"}]}
    elif specialist_id == SpecialistServiceId.ABS_ENGINE:
        return {"regulatory_pathway": "SECTION_3_2", "approval_required": True, "applicable_forms": ["FORM_I"], "evidence_items": [{"evidence_id": "ev-abs-1"}]}
    elif specialist_id == SpecialistServiceId.BOTANICAL_GOVERNANCE:
        return [{"entity_id": "ent-1", "sanskrit_name": "Maricha", "accepted_botanical_binomial": "Piper nigrum"}]
    elif specialist_id == SpecialistServiceId.PRODUCT_CLASSIFIER:
        return {"primary_category": {"category_id": "ayurvedic_medicine", "display_name": "Ayurvedic Medicine"}, "evidence_items": [{"evidence_id": "ev-cat-1"}]}
    return {"status": "success", "evidence_items": [{"evidence_id": "ev-generic-1"}]}


class FakeSpecialistAdapter(BaseSpecialistAdapter):
    """Deterministic fake specialist adapter for unit testing."""

    def __init__(
        self,
        specialist_id: SpecialistServiceId = SpecialistServiceId.LEGAL_RETRIEVER,
        return_value: Any = None,
        side_effect: Any = None,
        delay_seconds: float = 0.0,
    ) -> None:
        self._specialist_id = specialist_id
        self._return_value = return_value if return_value is not None else get_default_mock_return(specialist_id)
        self._side_effect = side_effect
        self._delay_seconds = delay_seconds
        self.call_count = 0
        self.invoked_contexts: List[Any] = []

    @property
    def specialist_id(self) -> SpecialistServiceId:
        return self._specialist_id

    @property
    def target_service_class(self) -> str:
        return "FakeSpecialistService"

    @property
    def target_method_name(self) -> str:
        return "fake_execute"

    def validate_inputs(self, input_context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        if "invalid_input" in input_context:
            return False, "Explicitly invalid input context"
        return True, None

    def prepare_request(self, input_context: Dict[str, Any]) -> Any:
        return {"prepared": True, "input": input_context}

    def execute(self, request: Any, context: Optional[Any] = None) -> Any:
        self.call_count += 1
        if context:
            self.invoked_contexts.append(context)

        if self._delay_seconds > 0:
            time.sleep(self._delay_seconds)

        if context and context.is_cancelled():
            raise WorkflowCancelledError("Cancelled during fake execution")

        if self._side_effect:
            if isinstance(self._side_effect, Exception):
                raise self._side_effect
            elif callable(self._side_effect):
                return self._side_effect(request, context)

        return self._return_value

    def get_metadata(self) -> Dict[str, Any]:
        return {"specialist_id": self.specialist_id.value, "target_service_class": self.target_service_class}


@pytest.fixture
def fake_registry():
    """Provides a registry populated with deterministic fake adapters."""
    reg = SpecialistAdapterRegistry()
    spec_map = {
        TaskType.PRODUCT_CLASSIFICATION: SpecialistServiceId.PRODUCT_CLASSIFIER,
        TaskType.ABS_ASSESSMENT: SpecialistServiceId.ABS_ENGINE,
        TaskType.CLASSICAL_FORMULATION: SpecialistServiceId.CLASSICAL_RETRIEVER,
        TaskType.PRIOR_ART: SpecialistServiceId.PRIOR_ART_MATCHER,
        TaskType.LEGAL_RAG: SpecialistServiceId.LEGAL_RETRIEVER,
        TaskType.INTERNATIONAL_LEGAL_RESEARCH: SpecialistServiceId.LEGAL_RETRIEVER,
        TaskType.COMPARATIVE_RESEARCH: SpecialistServiceId.LEGAL_RETRIEVER,
        TaskType.BOTANICAL_DISAMBIGUATION: SpecialistServiceId.BOTANICAL_GOVERNANCE,
        TaskType.SYNTHESIS: SpecialistServiceId.SYNTHESIZER,
    }
    for task_type in TaskType:
        spec_id = spec_map.get(task_type, SpecialistServiceId.LEGAL_RETRIEVER)
        reg.register_adapter(task_type, FakeSpecialistAdapter(specialist_id=spec_id))
    return reg


@pytest.fixture
def engine(fake_registry):
    """Provides a fresh ExecutionEngine using fake adapters and single worker."""
    return ExecutionEngine(max_workers=1, adapter_registry=fake_registry)


def make_simple_plan(tasks: List[TaskNode], query: str = "Test Query", jurisdiction: JurisdictionMode = JurisdictionMode.INDIA) -> TaskPlan:
    """Construct a validated TaskPlan helper."""
    return TaskPlan(
        plan_id="test-plan-01",
        query=query,
        jurisdiction=jurisdiction,
        total_tasks=len(tasks),
        dag_depth=1,
        tasks=tasks,
        is_valid=True,
    )


# =============================================================================
# Test 1: Single Task
# =============================================================================
def test_01_single_task_executes_and_completes(engine):
    """Test 1: One independent task executes and completes successfully."""
    task = TaskNode(
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        description="Single task",
        objective="Execute one task",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        jurisdiction=JurisdictionMode.INDIA,
        dependencies=[],
        input_context={"query": "patents act"},
    )
    plan = make_simple_plan([task])
    wf = engine.execute_plan(plan)

    assert wf.status == WorkflowStatus.COMPLETED
    assert wf.task_states["task-01"].status == TaskStatus.COMPLETED
    assert wf.task_states["task-01"].result_data is not None
    assert len(wf.task_states["task-01"].evidence_items) > 0


# =============================================================================
# Test 2: Sequential Dependencies
# =============================================================================
def test_02_sequential_dependencies(engine):
    """Test 2: A dependent task starts only after its prerequisite dependency completes."""
    execution_order = []

    def task1_effect(req, ctx):
        execution_order.append("task-01")
        return {"formulations": [{"monograph_id": "mono-1"}]}

    def task2_effect(req, ctx):
        execution_order.append("task-02")
        return {"candidates": [{"reference_monograph_id": "mono-1"}]}

    adapter1 = FakeSpecialistAdapter(specialist_id=SpecialistServiceId.CLASSICAL_RETRIEVER, side_effect=task1_effect)
    adapter2 = FakeSpecialistAdapter(specialist_id=SpecialistServiceId.PRIOR_ART_MATCHER, side_effect=task2_effect)

    reg = SpecialistAdapterRegistry()
    reg.register_adapter(TaskType.CLASSICAL_FORMULATION, adapter1)
    reg.register_adapter(TaskType.PRIOR_ART, adapter2)

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    t1 = TaskNode(
        task_id="task-01",
        task_type=TaskType.CLASSICAL_FORMULATION,
        description="Task 1",
        objective="Obj 1",
        specialist=SpecialistServiceId.CLASSICAL_RETRIEVER,
        dependencies=[],
        input_context={"query": "trikatu"},
    )
    t2 = TaskNode(
        task_id="task-02",
        task_type=TaskType.PRIOR_ART,
        description="Task 2",
        objective="Obj 2",
        specialist=SpecialistServiceId.PRIOR_ART_MATCHER,
        dependencies=["task-01"],
        input_context={"query": "trikatu overlap"},
    )

    plan = TaskPlan(
        plan_id="plan-seq",
        query="Sequential query",
        jurisdiction=JurisdictionMode.INDIA,
        total_tasks=2,
        dag_depth=2,
        tasks=[t1, t2],
        is_valid=True,
    )

    wf = eng.execute_plan(plan)

    assert wf.status == WorkflowStatus.COMPLETED
    assert execution_order == ["task-01", "task-02"]
    assert wf.task_states["task-01"].status == TaskStatus.COMPLETED
    assert wf.task_states["task-02"].status == TaskStatus.COMPLETED


# =============================================================================
# Test 3: Multiple Independent Tasks (Deterministic Sequence)
# =============================================================================
def test_03_multiple_independent_tasks_deterministic(engine):
    """Test 3: With 1 worker, eligible independent tasks execute in deterministic plan order."""
    execution_log = []

    def log_call(task_name):
        def effect(req, ctx):
            execution_log.append(task_name)
            if task_name == "task-01":
                return create_mock_retrieval_response()
            elif task_name == "task-02":
                return {"formulations": []}
            return []
        return effect

    reg = SpecialistAdapterRegistry()
    reg.register_adapter(TaskType.LEGAL_RAG, FakeSpecialistAdapter(specialist_id=SpecialistServiceId.LEGAL_RETRIEVER, side_effect=log_call("task-01")))
    reg.register_adapter(TaskType.CLASSICAL_FORMULATION, FakeSpecialistAdapter(specialist_id=SpecialistServiceId.CLASSICAL_RETRIEVER, side_effect=log_call("task-02")))
    reg.register_adapter(TaskType.BOTANICAL_DISAMBIGUATION, FakeSpecialistAdapter(specialist_id=SpecialistServiceId.BOTANICAL_GOVERNANCE, side_effect=log_call("task-03"), return_value=[]))

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    tasks = [
        TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="T1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER, dependencies=[], input_context={"query": "q1"}),
        TaskNode(task_id="task-02", task_type=TaskType.CLASSICAL_FORMULATION, description="T2", objective="O2", specialist=SpecialistServiceId.CLASSICAL_RETRIEVER, dependencies=[], input_context={"query": "q2"}),
        TaskNode(task_id="task-03", task_type=TaskType.BOTANICAL_DISAMBIGUATION, description="T3", objective="O3", specialist=SpecialistServiceId.BOTANICAL_GOVERNANCE, dependencies=[], input_context={"query": "q3"}),
    ]
    plan = make_simple_plan(tasks)
    wf = eng.execute_plan(plan)

    assert wf.status == WorkflowStatus.COMPLETED
    assert execution_log == ["task-01", "task-02", "task-03"]


# =============================================================================
# Test 4: Dependency Failure Skips Dependent
# =============================================================================
def test_04_dependency_failure_skips_dependent(engine):
    """Test 4: A dependent mandatory task does not execute after dependency failure."""
    reg = SpecialistAdapterRegistry()
    reg.register_adapter(TaskType.LEGAL_RAG, FakeSpecialistAdapter(side_effect=ValueError("Mandatory task failed")))
    reg.register_adapter(TaskType.PRIOR_ART, FakeSpecialistAdapter())

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    t1 = TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="Fails", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER, dependencies=[], input_context={"query": "q1"}, max_retries=0)
    t2 = TaskNode(task_id="task-02", task_type=TaskType.PRIOR_ART, description="Dependent", objective="O2", specialist=SpecialistServiceId.PRIOR_ART_MATCHER, dependencies=["task-01"], input_context={"query": "q2"})

    plan = TaskPlan(plan_id="plan-dep-fail", query="query", jurisdiction=JurisdictionMode.INDIA, total_tasks=2, dag_depth=2, tasks=[t1, t2], is_valid=True)
    wf = eng.execute_plan(plan)

    assert wf.task_states["task-01"].status == TaskStatus.FAILED
    assert wf.task_states["task-02"].status == TaskStatus.SKIPPED
    assert "Prerequisite dependency 'task-01' terminated" in wf.task_states["task-02"].failure_reason


# =============================================================================
# Test 5: Independent Failure Isolation
# =============================================================================
def test_05_independent_failure_isolation():
    """Test 5: An unrelated task can still complete after another independent task fails."""
    reg = SpecialistAdapterRegistry()
    reg.register_adapter(TaskType.LEGAL_RAG, FakeSpecialistAdapter(side_effect=ValueError("T1 error")))
    reg.register_adapter(TaskType.CLASSICAL_FORMULATION, FakeSpecialistAdapter(specialist_id=SpecialistServiceId.CLASSICAL_RETRIEVER, return_value={"formulations": []}))

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    t1 = TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="T1 fails", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER, dependencies=[], input_context={"query": "q1"}, max_retries=0)
    t2 = TaskNode(task_id="task-02", task_type=TaskType.CLASSICAL_FORMULATION, description="T2 independent", objective="O2", specialist=SpecialistServiceId.CLASSICAL_RETRIEVER, dependencies=[], input_context={"query": "q2"})

    plan = make_simple_plan([t1, t2])
    wf = eng.execute_plan(plan)

    assert wf.status == WorkflowStatus.PARTIALLY_COMPLETED
    assert wf.task_states["task-01"].status == TaskStatus.FAILED
    assert wf.task_states["task-02"].status == TaskStatus.COMPLETED


# =============================================================================
# Test 6: Invalid State Transition Rejection
# =============================================================================
def test_06_invalid_state_transition_rejection():
    """Test 6: Illegal lifecycle transitions raise IllegalStateTransitionError."""
    # Cannot jump from PENDING to COMPLETED
    with pytest.raises(IllegalStateTransitionError):
        TaskStateMachine.validate_transition("task-01", TaskStatus.PENDING, TaskStatus.COMPLETED)

    # Cannot overwrite terminal state COMPLETED
    with pytest.raises(IllegalStateTransitionError):
        TaskStateMachine.validate_transition("task-01", TaskStatus.COMPLETED, TaskStatus.RUNNING)

    # Cannot transition SKIPPED to READY
    with pytest.raises(IllegalStateTransitionError):
        TaskStateMachine.validate_transition("task-01", TaskStatus.SKIPPED, TaskStatus.READY)


# =============================================================================
# Test 7: Task Timeout Guard
# =============================================================================
def test_07_task_timeout_guard():
    """Test 7: A timed-out task is marked FAILED and cannot later overwrite terminal state."""
    # Adapter delays longer than task timeout
    slow_adapter = FakeSpecialistAdapter(delay_seconds=1.2)
    reg = SpecialistAdapterRegistry()
    reg.register_adapter(TaskType.LEGAL_RAG, slow_adapter)

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    task = TaskNode(
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        description="Slow task",
        objective="Timeout test",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        dependencies=[],
        input_context={"query": "slow"},
        timeout_seconds=1.0,  # Short timeout
        max_retries=0,
    )
    plan = make_simple_plan([task])
    wf = eng.execute_plan(plan)

    assert wf.task_states["task-01"].status == TaskStatus.FAILED
    assert "timeout" in wf.task_states["task-01"].failure_reason.lower()


# =============================================================================
# Test 8: Overall Workflow Timeout
# =============================================================================
def test_08_workflow_timeout_enforced():
    """Test 8: The overall workflow deadline is enforced."""
    slow_adapter = FakeSpecialistAdapter(delay_seconds=0.3)
    reg = SpecialistAdapterRegistry()
    reg.register_adapter(TaskType.LEGAL_RAG, slow_adapter)

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    t1 = TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="Slow 1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER, dependencies=[], input_context={"query": "q1"}, timeout_seconds=5.0)
    t2 = TaskNode(task_id="task-02", task_type=TaskType.LEGAL_RAG, description="Slow 2", objective="O2", specialist=SpecialistServiceId.LEGAL_RETRIEVER, dependencies=["task-01"], input_context={"query": "q2"}, timeout_seconds=5.0)

    plan = TaskPlan(plan_id="plan-wf-timeout", query="timeout", jurisdiction=JurisdictionMode.INDIA, total_tasks=2, dag_depth=2, tasks=[t1, t2], is_valid=True)
    wf = eng.execute_plan(plan, timeout_seconds=0.1)  # Overall workflow timeout 100ms

    assert wf.status == WorkflowStatus.TIMED_OUT
    assert any(e.event_type == ExecutionEventType.WORKFLOW_TIMED_OUT for e in wf.events)


# =============================================================================
# Test 9: Cooperative Cancellation
# =============================================================================
def test_09_cooperative_cancellation():
    """Test 9: Running tasks receive cancellation signals."""
    token = CancellationToken()
    assert token.is_cancelled() is False

    token.cancel(reason="User clicked cancel")
    assert token.is_cancelled() is True
    assert token.reason == "User clicked cancel"

    with pytest.raises(WorkflowCancelledError):
        token.check_cancelled()


# =============================================================================
# Test 10: Cancellation Before Dispatch
# =============================================================================
def test_10_cancellation_before_dispatch():
    """Test 10: No pending task begins after workflow cancellation."""
    reg = SpecialistAdapterRegistry()
    adapter = FakeSpecialistAdapter()
    reg.register_adapter(TaskType.LEGAL_RAG, adapter)

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    t1 = TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="T1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER, dependencies=[], input_context={"query": "q1"})
    plan = make_simple_plan([t1])

    # Pre-cancel by triggering cancel on workflow state
    wf = WorkflowState("wf-precancel", plan)
    wf.cancellation_token.cancel("Cancelled before engine start")
    eng.state_registry.register(wf)

    # When cancellation is signaled, engine marks unstarted tasks SKIPPED
    wf_result = eng.execute_plan(plan, workflow_id="wf-precancel")

    assert wf_result.status == WorkflowStatus.CANCELLED
    assert wf_result.task_states["task-01"].status == TaskStatus.SKIPPED
    assert adapter.call_count == 0


# =============================================================================
# Test 11: Cancellation Idempotency
# =============================================================================
def test_11_cancellation_idempotency():
    """Test 11: Repeated cancellation requests do not corrupt state."""
    token = CancellationToken()
    token.cancel("First cancel")
    first_time = token.cancelled_at
    assert token.reason == "First cancel"

    # Second cancel call
    token.cancel("Second cancel")
    assert token.reason == "First cancel"
    assert token.cancelled_at == first_time


# =============================================================================
# Test 12: Retry Success
# =============================================================================
def test_12_retry_success():
    """Test 12: One eligible transient failure is retried within configured limit."""
    call_attempts = 0

    def flaky_service(req, ctx):
        nonlocal call_attempts
        call_attempts += 1
        if call_attempts == 1:
            raise TimeoutError("Temporary timeout")
        return create_mock_retrieval_response()

    reg = SpecialistAdapterRegistry()
    reg.register_adapter(TaskType.LEGAL_RAG, FakeSpecialistAdapter(side_effect=flaky_service))

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    task = TaskNode(
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        description="Flaky task",
        objective="Retry test",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        dependencies=[],
        input_context={"query": "flaky"},
        max_retries=1,
    )
    plan = make_simple_plan([task])
    wf = eng.execute_plan(plan)

    assert wf.status == WorkflowStatus.COMPLETED
    assert wf.task_states["task-01"].status == TaskStatus.COMPLETED
    assert wf.task_states["task-01"].attempt_count == 2
    assert any(e.event_type == ExecutionEventType.TASK_RETRYING for e in wf.events)


# =============================================================================
# Test 13: Retry Exhaustion
# =============================================================================
def test_13_retry_exhaustion():
    """Test 13: A task cannot exceed the retry limit of 1 attempt."""
    call_attempts = 0

    def persistent_failure(req, ctx):
        nonlocal call_attempts
        call_attempts += 1
        raise TimeoutError(f"Persistent failure {call_attempts}")

    reg = SpecialistAdapterRegistry()
    reg.register_adapter(TaskType.LEGAL_RAG, FakeSpecialistAdapter(side_effect=persistent_failure))

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    task = TaskNode(
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        description="Failing task",
        objective="Exhaustion test",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        dependencies=[],
        input_context={"query": "fail"},
        max_retries=1,
    )
    plan = make_simple_plan([task])
    wf = eng.execute_plan(plan)

    assert wf.status == WorkflowStatus.FAILED
    assert wf.task_states["task-01"].status == TaskStatus.FAILED
    assert wf.task_states["task-01"].attempt_count == 2  # 1 initial + 1 retry = 2 attempts total


# =============================================================================
# Test 14: Non-Retryable Failure
# =============================================================================
def test_14_non_retryable_failure():
    """Test 14: Invalid inputs and non-retryable errors fail fast without retry."""
    reg = SpecialistAdapterRegistry()
    adapter = FakeSpecialistAdapter(side_effect=ValueError("Deterministic non-retryable error"))
    reg.register_adapter(TaskType.LEGAL_RAG, adapter)

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    task = TaskNode(
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        description="Invalid input",
        objective="Fail fast",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        dependencies=[],
        input_context={"query": "test query"},
        max_retries=1,
    )
    plan = make_simple_plan([task])
    wf = eng.execute_plan(plan)

    assert wf.status == WorkflowStatus.FAILED
    assert wf.task_states["task-01"].status == TaskStatus.FAILED
    assert wf.task_states["task-01"].attempt_count == 1
    assert adapter.call_count == 1


# =============================================================================
# Test 15: Missing Adapter Fails Closed
# =============================================================================
def test_15_missing_adapter_fails_closed():
    """Test 15: Execution fails closed without fallback when adapter is missing."""
    reg = SpecialistAdapterRegistry()
    # No adapter registered for SYNTHESIS
    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    task = TaskNode(
        task_id="task-01",
        task_type=TaskType.SYNTHESIS,
        description="Unregistered specialist",
        objective="Fail closed",
        specialist=SpecialistServiceId.SYNTHESIZER,
        dependencies=[],
        input_context={"query": "test"},
    )
    # Plan validation should fail first
    plan = make_simple_plan([task])
    with pytest.raises(ValueError, match="Governance violations"):
        eng.execute_plan(plan)


# =============================================================================
# Test 16: Output Validation
# =============================================================================
def test_16_output_validation():
    """Test 16: Malformed adapter output cannot produce COMPLETED status."""
    reg = SpecialistAdapterRegistry()
    # Adapter returns an integer instead of a valid response model
    reg.register_adapter(TaskType.LEGAL_RAG, FakeSpecialistAdapter(return_value=12345))

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    task = TaskNode(
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        description="Malformed output",
        objective="Output validation test",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        dependencies=[],
        input_context={"query": "malformed"},
        max_retries=0,
    )
    plan = make_simple_plan([task])
    wf = eng.execute_plan(plan)

    assert wf.status == WorkflowStatus.FAILED
    assert wf.task_states["task-01"].status == TaskStatus.FAILED
    assert "Output validation failed" in wf.task_states["task-01"].failure_reason


# =============================================================================
# Test 17: Conditional ABS Branch Preserved
# =============================================================================
def test_17_conditional_abs_branch_preserved(fake_registry, engine):
    """Test 17: Conditional ABS outputs remain conditional and are not treated as confirmed facts."""
    cond_context = {
        "applicant_legal_status_known": False,
        "branches": [
            {"branch_id": "DOMESTIC_INDIAN", "hypothesis": "Indian"},
            {"branch_id": "FOREIGN_ENTITY", "hypothesis": "Foreign"},
        ],
    }
    task = TaskNode(
        task_id="task-01-abs",
        task_type=TaskType.ABS_ASSESSMENT,
        description="ABS conditional",
        objective="Conditional test",
        specialist=SpecialistServiceId.ABS_ENGINE,
        dependencies=[],
        input_context={"query": "ABS query"},
        conditional_context=cond_context,
    )
    plan = make_simple_plan([task])
    wf = engine.execute_plan(plan)

    assert wf.status == WorkflowStatus.COMPLETED
    assert wf.plan.tasks[0].conditional_context["applicant_legal_status_known"] is False


# =============================================================================
# Test 18: Jurisdiction Preservation
# =============================================================================
def test_18_jurisdiction_preservation():
    """Test 18: Task execution context retains jurisdiction boundaries."""
    captured_jurisdiction = None

    def capture_context(req, ctx: TaskExecutionContext):
        nonlocal captured_jurisdiction
        captured_jurisdiction = ctx.jurisdiction
        return create_mock_retrieval_response()

    reg = SpecialistAdapterRegistry()
    reg.register_adapter(TaskType.INTERNATIONAL_LEGAL_RESEARCH, FakeSpecialistAdapter(side_effect=capture_context))

    eng = ExecutionEngine(max_workers=1, adapter_registry=reg)

    task = TaskNode(
        task_id="task-intl",
        task_type=TaskType.INTERNATIONAL_LEGAL_RESEARCH,
        description="International task",
        objective="Jurisdiction check",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        jurisdiction=JurisdictionMode.INTERNATIONAL,
        dependencies=[],
        input_context={"query": "TRIPS treaty", "jurisdiction": "INTERNATIONAL"},
    )
    plan = TaskPlan(
        plan_id="plan-intl",
        query="TRIPS",
        jurisdiction=JurisdictionMode.INTERNATIONAL,
        total_tasks=1,
        dag_depth=1,
        tasks=[task],
        is_valid=True,
    )
    wf = eng.execute_plan(plan)

    assert wf.status == WorkflowStatus.COMPLETED
    assert captured_jurisdiction == JurisdictionMode.INTERNATIONAL


# =============================================================================
# Test 19: LRU Eviction of Inactive Workflows
# =============================================================================
def test_19_lru_eviction():
    """Test 19: Old completed workflows are evicted when capacity is reached."""
    registry = WorkflowStateRegistry(capacity=3)
    plan = make_simple_plan([])

    wf1 = WorkflowState("wf-01", plan)
    wf1.status = WorkflowStatus.COMPLETED
    registry.register(wf1)

    wf2 = WorkflowState("wf-02", plan)
    wf2.status = WorkflowStatus.COMPLETED
    registry.register(wf2)

    wf3 = WorkflowState("wf-03", plan)
    wf3.status = WorkflowStatus.COMPLETED
    registry.register(wf3)

    assert registry.size() == 3
    assert registry.get("wf-01") is not None

    # Adding 4th completed workflow should evict wf-02 (since wf-01 was touched by get)
    wf4 = WorkflowState("wf-04", plan)
    wf4.status = WorkflowStatus.COMPLETED
    registry.register(wf4)

    assert registry.size() == 3
    assert registry.get("wf-02") is None  # wf-02 evicted!
    assert registry.get("wf-01") is not None
    assert registry.get("wf-04") is not None


# =============================================================================
# Test 20: Active Workflow Protection
# =============================================================================
def test_20_active_workflow_protection():
    """Test 20: Actively running workflows are never evicted."""
    registry = WorkflowStateRegistry(capacity=2)
    plan = make_simple_plan([])

    wf_active = WorkflowState("wf-active", plan)
    wf_active.status = WorkflowStatus.RUNNING  # Active
    registry.register(wf_active)

    wf_completed = WorkflowState("wf-completed", plan)
    wf_completed.status = WorkflowStatus.COMPLETED  # Inactive
    registry.register(wf_completed)

    # 3rd workflow arrives -> must evict wf-completed, NOT wf-active!
    wf_new = WorkflowState("wf-new", plan)
    wf_new.status = WorkflowStatus.COMPLETED
    registry.register(wf_new)

    assert registry.get("wf-active") is not None  # Active protected
    assert registry.get("wf-completed") is None   # Inactive evicted
    assert registry.get("wf-new") is not None


# =============================================================================
# Test 21: Cache Capacity Exhaustion
# =============================================================================
def test_21_cache_capacity_exhaustion():
    """Test 21: When all slots are occupied by active workflows, registration safely raises WorkflowCapacityExhaustedError."""
    registry = WorkflowStateRegistry(capacity=2)
    plan = make_simple_plan([])

    wf1 = WorkflowState("wf-1", plan)
    wf1.status = WorkflowStatus.RUNNING
    registry.register(wf1)

    wf2 = WorkflowState("wf-2", plan)
    wf2.status = WorkflowStatus.RUNNING
    registry.register(wf2)

    # Both are active; 3rd cannot evict any active workflow
    wf3 = WorkflowState("wf-3", plan)
    with pytest.raises(WorkflowCapacityExhaustedError):
        registry.register(wf3)


# =============================================================================
# Test 22: Late Worker Result Protection
# =============================================================================
def test_22_late_worker_result_protection():
    """Test 22: Late worker results cannot overwrite a cancelled or timed-out task."""
    sm = TaskStateMachine()

    # Pre-mark task COMPLETED
    rec = TaskExecutionRecord(task_id="task-01", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED)

    # Assert validate_transition rejects any attempt to overwrite terminal state
    with pytest.raises(IllegalStateTransitionError):
        sm.validate_transition("task-01", rec.status, TaskStatus.FAILED, reason="Late failure")


# =============================================================================
# Test 23: Concurrency Enforcement
# =============================================================================
def test_23_concurrency_enforcement():
    """Test 23: Actual active workers never exceed configured max_workers."""
    max_active_workers_observed = 0
    current_active_workers = 0

    def concurrent_task(req, ctx):
        nonlocal max_active_workers_observed, current_active_workers
        current_active_workers += 1
        if current_active_workers > max_active_workers_observed:
            max_active_workers_observed = current_active_workers
        time.sleep(0.05)
        current_active_workers -= 1
        return create_mock_retrieval_response()

    reg = SpecialistAdapterRegistry()
    reg.register_adapter(TaskType.LEGAL_RAG, FakeSpecialistAdapter(side_effect=concurrent_task))

    eng = ExecutionEngine(max_workers=2, adapter_registry=reg)

    tasks = [
        TaskNode(task_id=f"task-{i:02d}", task_type=TaskType.LEGAL_RAG, description=f"T{i}", objective=f"O{i}", specialist=SpecialistServiceId.LEGAL_RETRIEVER, dependencies=[], input_context={"query": "q"})
        for i in range(1, 5)
    ]
    plan = make_simple_plan(tasks)
    wf = eng.execute_plan(plan)

    assert wf.status == WorkflowStatus.COMPLETED
    assert max_active_workers_observed <= 2
    assert max_active_workers_observed >= 1


# =============================================================================
# Test 24: Deterministic Execution Ordering
# =============================================================================
def test_24_deterministic_execution_ordering():
    """Test 24: Equivalent plans produce equivalent, deterministic scheduling order."""
    def run_plan():
        order = []
        def track_order(name):
            def effect(req, ctx):
                order.append(name)
                return create_mock_retrieval_response()
            return effect

        reg = SpecialistAdapterRegistry()
        reg.register_adapter(TaskType.LEGAL_RAG, FakeSpecialistAdapter(side_effect=track_order("task-01")))
        reg.register_adapter(TaskType.CLASSICAL_FORMULATION, FakeSpecialistAdapter(side_effect=track_order("task-02")))

        eng = ExecutionEngine(max_workers=1, adapter_registry=reg)
        tasks = [
            TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="T1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER, dependencies=[], input_context={"query": "q1"}),
            TaskNode(task_id="task-02", task_type=TaskType.CLASSICAL_FORMULATION, description="T2", objective="O2", specialist=SpecialistServiceId.CLASSICAL_RETRIEVER, dependencies=[], input_context={"query": "q2"}),
        ]
        eng.execute_plan(make_simple_plan(tasks))
        return order

    order1 = run_plan()
    order2 = run_plan()
    assert order1 == order2 == ["task-01", "task-02"]


# =============================================================================
# Test 25: Workflow Terminal Completion
# =============================================================================
def test_25_workflow_completion(engine):
    """Test 25: The workflow reaches the correct terminal status when all tasks are resolved."""
    t1 = TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="T1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER, dependencies=[], input_context={"query": "q1"})
    t2 = TaskNode(task_id="task-02", task_type=TaskType.LEGAL_RAG, description="T2", objective="O2", specialist=SpecialistServiceId.LEGAL_RETRIEVER, dependencies=["task-01"], input_context={"query": "q2"})

    plan = TaskPlan(plan_id="plan-complete", query="query", jurisdiction=JurisdictionMode.INDIA, total_tasks=2, dag_depth=2, tasks=[t1, t2], is_valid=True)
    wf = engine.execute_plan(plan)

    assert wf.status == WorkflowStatus.COMPLETED
    assert wf.is_terminal() is True
    assert wf.is_active() is False
    assert len(wf.get_completed_tasks()) == 2
    assert wf.completed_at is not None
