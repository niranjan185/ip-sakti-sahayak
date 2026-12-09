"""Unit tests for Phase 6.1: Query Understanding, Intent Decomposition & Specialist Adapters.

Tests all 15 required planning, validation, and specialist adapter scenarios:
1. Simple legal question (1 Legal RAG task, India jurisdiction)
2. Complex commercialization query (Multi-domain DAG, bounded depth)
3. Missing applicant status (conditional ABS evaluation, no assumed nationality)
4. International query (International jurisdiction, TRIPS)
5. Comparative query (Partitioned Indian and International tasks)
6. Ambiguous botanical identity (Brahmi multi-species ambiguity preserved)
7. Empty input (Validation error)
8. Excessive task generation (Bounded task limit <= 8)
9. Cyclic dependency (Kahn's cycle detection rejection)
10. Missing dependency (Strict rejection of undefined task_id)
11. Invalid specialist (Unregistered specialist rejection)
12. Jurisdiction contamination (Cross-jurisdiction plan rejection)
13. Conditional facts (Unknown facts not converted to confirmed facts)
14. Deterministic planning (Identical inputs yield equivalent plans)
15. Resource limits (Governance limits honored)
"""

import pytest

from backend.app.core.config import get_settings
from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.orchestrator import (
    QueryUnderstandingResult,
    SpecialistServiceId,
    TaskNode,
    TaskPlan,
    TaskStatus,
    TaskType,
)
from backend.app.services.orchestration.adapter_registry import SpecialistAdapterRegistry
from backend.app.services.orchestration.adapters.abs_adapter import ABSAdapter
from backend.app.services.orchestration.adapters.botanical_adapter import BotanicalAdapter
from backend.app.services.orchestration.adapters.classical_adapter import ClassicalAdapter
from backend.app.services.orchestration.adapters.classification_adapter import ClassificationAdapter
from backend.app.services.orchestration.adapters.graph_adapter import GraphAdapter
from backend.app.services.orchestration.adapters.legal_rag_adapter import LegalRAGAdapter
from backend.app.services.orchestration.adapters.prior_art_adapter import PriorArtAdapter
from backend.app.services.orchestration.decomposer import QueryDecomposer
from backend.app.services.orchestration.orchestration_service import OrchestrationPlannerService
from backend.app.services.orchestration.planner import DependencyPlanner
from backend.app.services.orchestration.query_understanding import QueryUnderstandingService
from backend.app.services.orchestration.validator import PlanValidator


@pytest.fixture
def planner_service():
    """Provides a fresh instance of OrchestrationPlannerService."""
    return OrchestrationPlannerService()


@pytest.fixture
def adapter_registry():
    """Provides SpecialistAdapterRegistry."""
    return SpecialistAdapterRegistry()


# =============================================================================
# Test 1: Simple legal question
# =============================================================================
def test_01_simple_legal_question(planner_service):
    """Test 1: Simple legal inquiry produces exactly 1 Legal RAG task under India jurisdiction."""
    query = "Explain the scope of Section 3(p) of the Indian Patents Act regarding traditional knowledge."
    plan = planner_service.plan_workflow(query=query)

    assert plan.is_valid is True
    assert len(plan.validation_errors) == 0
    assert plan.total_tasks == 1
    assert plan.dag_depth == 1
    assert plan.jurisdiction == JurisdictionMode.INDIA

    task = plan.tasks[0]
    assert task.task_type == TaskType.LEGAL_RAG
    assert task.specialist == SpecialistServiceId.LEGAL_RETRIEVER
    assert task.jurisdiction == JurisdictionMode.INDIA
    assert task.status == TaskStatus.READY
    assert len(task.dependencies) == 0
    assert "Section 3(p)" in task.input_context.get("query", "")


# =============================================================================
# Test 2: Complex commercialization query
# =============================================================================
def test_02_complex_commercialization_query(planner_service):
    """Test 2: Complex commercialization inquiry produces multi-domain DAG with depth <= 3 and tasks <= 8."""
    query = (
        "A company wants to commercialize a proprietary Ayurvedic syrup containing Trikatu and Brahmi, "
        "filing a patent in India. What are the drug classification, ABS requirements, prior art overlap, "
        "and Section 3(p) patentability issues?"
    )
    plan = planner_service.plan_workflow(query=query)

    assert plan.is_valid is True
    assert len(plan.validation_errors) == 0
    assert 2 <= plan.total_tasks <= 8
    assert 1 <= plan.dag_depth <= 3
    assert plan.jurisdiction == JurisdictionMode.INDIA

    task_types = [t.task_type for t in plan.tasks]
    assert TaskType.PRODUCT_CLASSIFICATION in task_types
    assert TaskType.ABS_ASSESSMENT in task_types
    assert TaskType.PRIOR_ART in task_types
    assert TaskType.BOTANICAL_DISAMBIGUATION in task_types

    # Verify topological ordering: dependencies appear before dependents
    task_map = {t.task_id: idx for idx, t in enumerate(plan.tasks)}
    for task in plan.tasks:
        for dep_id in task.dependencies:
            assert task_map[dep_id] < task_map[task.task_id], (
                f"Dependency '{dep_id}' must appear before dependent '{task.task_id}' in topological order."
            )


# =============================================================================
# Test 3: Missing applicant status
# =============================================================================
def test_03_missing_applicant_status_conditional_abs(planner_service):
    """Test 3: Missing applicant status does NOT assume Indian nationality and generates conditional ABS branches."""
    query = "What are the biological diversity ABS compliance requirements for using Withania somnifera in a formulation?"
    plan = planner_service.plan_workflow(query=query)

    assert plan.is_valid is True
    abs_tasks = [t for t in plan.tasks if t.task_type == TaskType.ABS_ASSESSMENT]
    assert len(abs_tasks) >= 1
    abs_task = abs_tasks[0]

    # Must contain conditional context with domestic and foreign branches
    assert abs_task.conditional_context is not None
    cond = abs_task.conditional_context
    assert cond["applicant_legal_status_known"] is False
    assert len(cond["branches"]) >= 2

    branch_ids = [b["branch_id"] for b in cond["branches"]]
    assert "DOMESTIC_INDIAN" in branch_ids
    assert "FOREIGN_ENTITY" in branch_ids

    # Domestic branch focuses on Section 7 SBB
    domestic_branch = next(b for b in cond["branches"] if b["branch_id"] == "DOMESTIC_INDIAN")
    assert any("Section 7" in s for s in domestic_branch["relevant_sections"])

    # Foreign branch focuses on Section 3/6 NBA
    foreign_branch = next(b for b in cond["branches"] if b["branch_id"] == "FOREIGN_ENTITY")
    assert any("Section 3(1)" in s for s in foreign_branch["relevant_sections"])


# =============================================================================
# Test 4: International query
# =============================================================================
def test_04_international_query(planner_service):
    """Test 4: International inquiry operates strictly under International jurisdiction."""
    query = "What are the TRIPS Article 27.3(b) patentability exclusions and Nagoya Protocol rules for traditional knowledge?"
    plan = planner_service.plan_workflow(query=query)

    assert plan.is_valid is True
    assert plan.jurisdiction == JurisdictionMode.INTERNATIONAL
    for task in plan.tasks:
        assert task.jurisdiction == JurisdictionMode.INTERNATIONAL


# =============================================================================
# Test 5: Comparative query
# =============================================================================
def test_05_comparative_query(planner_service):
    """Test 5: Comparative query generates separate Indian and International subtasks preserving boundaries."""
    query = "Compare Indian traditional knowledge protection under Section 3(p) with international standards under TRIPS"
    plan = planner_service.plan_workflow(query=query)

    assert plan.is_valid is True
    assert plan.jurisdiction == JurisdictionMode.COMPARATIVE
    assert plan.total_tasks == 2

    task_jurisdictions = {t.jurisdiction for t in plan.tasks}
    assert JurisdictionMode.INDIA in task_jurisdictions
    assert JurisdictionMode.INTERNATIONAL in task_jurisdictions


# =============================================================================
# Test 6: Ambiguous botanical identity
# =============================================================================
def test_06_ambiguous_botanical_identity(planner_service):
    """Test 6: Query with ambiguous botanical term 'Brahmi' preserves multi-species ambiguity."""
    query = "Research prior art and Section 3(p) for a memory formulation containing Brahmi"
    understanding = planner_service.understand_only(query=query)

    assert len(understanding.botanical_ambiguities) >= 1
    amb = understanding.botanical_ambiguities[0]
    assert amb["term"].lower() == "brahmi"
    assert any("Bacopa monnieri" in c for c in amb["candidates"])
    assert any("Centella asiatica" in c for c in amb["candidates"])

    plan = planner_service.plan_workflow(query=query)
    botanical_tasks = [t for t in plan.tasks if t.task_type == TaskType.BOTANICAL_DISAMBIGUATION]
    assert len(botanical_tasks) == 1


# =============================================================================
# Test 7: Empty or excessive input
# =============================================================================
def test_07_empty_or_excessive_input(planner_service):
    """Test 7: Empty or whitespace query and excessively long queries raise ValueError."""
    with pytest.raises(ValueError, match="empty or whitespace"):
        planner_service.plan_workflow(query="")

    with pytest.raises(ValueError, match="empty or whitespace"):
        planner_service.plan_workflow(query="   ")

    # Excessively long query (> 2000 chars)
    long_query = "Section 3(p) " * 200
    assert len(long_query) > 2000
    with pytest.raises(ValueError, match="exceeds maximum allowable"):
        planner_service.plan_workflow(query=long_query)


# =============================================================================
# Test 8: Excessive task generation limit
# =============================================================================
def test_08_excessive_task_generation_limit(adapter_registry):
    """Test 8: Plans with more than MAX_TASKS (8) fail validation."""
    validator = PlanValidator(adapter_registry=adapter_registry)

    # Construct plan with 9 tasks
    tasks = [
        TaskNode(
            task_id=f"task-{i:02d}",
            task_type=TaskType.LEGAL_RAG,
            description=f"Task {i}",
            objective="Objective",
            specialist=SpecialistServiceId.LEGAL_RETRIEVER,
            jurisdiction=JurisdictionMode.INDIA,
            dependencies=[],
            status=TaskStatus.READY,
            input_context={"query": "test query"},
        )
        for i in range(1, 10)
    ]

    plan = TaskPlan(
        plan_id="plan-excessive",
        query="test query",
        jurisdiction=JurisdictionMode.INDIA,
        total_tasks=len(tasks),
        dag_depth=1,
        tasks=tasks,
    )

    is_valid, errors = validator.validate_plan(plan)
    assert is_valid is False
    assert any("Task count violation" in e for e in errors)


# =============================================================================
# Test 9: Cyclic dependency rejection
# =============================================================================
def test_09_cyclic_dependency_rejection():
    """Test 9: Kahn's cycle detection identifies cycles and raises ValueError."""
    planner = DependencyPlanner()

    # Cyclic dependency: Task A -> Task B -> Task A
    task_a = TaskNode(
        task_id="task-a",
        task_type=TaskType.LEGAL_RAG,
        description="Task A",
        objective="Objective",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        dependencies=["task-b"],
        input_context={"query": "query a"},
    )
    task_b = TaskNode(
        task_id="task-b",
        task_type=TaskType.LEGAL_RAG,
        description="Task B",
        objective="Objective",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        dependencies=["task-a"],
        input_context={"query": "query b"},
    )

    with pytest.raises(ValueError, match="Cyclic dependency detected"):
        planner.build_plan(query="test", tasks=[task_a, task_b])


# =============================================================================
# Test 10: Missing dependency rejection
# =============================================================================
def test_10_missing_dependency_rejection():
    """Test 10: Tasks referencing undefined dependencies or self-dependencies are rejected."""
    planner = DependencyPlanner()

    # Missing dependency
    task_missing = TaskNode(
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        description="Task 1",
        objective="Objective",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        dependencies=["non-existent-task"],
        input_context={"query": "test query"},
    )
    with pytest.raises(ValueError, match="Missing dependency detected"):
        planner.build_plan(query="test", tasks=[task_missing])

    # Self-dependency
    task_self = TaskNode(
        task_id="task-02",
        task_type=TaskType.LEGAL_RAG,
        description="Task 2",
        objective="Objective",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        dependencies=["task-02"],
        input_context={"query": "test query"},
    )
    with pytest.raises(ValueError, match="Self-dependency detected"):
        planner.build_plan(query="test", tasks=[task_self])


# =============================================================================
# Test 11: Invalid specialist rejection
# =============================================================================
def test_11_invalid_specialist_rejection(adapter_registry):
    """Test 11: Tasks with unsupported task types fail validation."""
    validator = PlanValidator(adapter_registry=adapter_registry)

    # Synthesis task type currently has no registered adapter in Task 6.1
    unsupported_task = TaskNode(
        task_id="task-synth",
        task_type=TaskType.SYNTHESIS,
        description="Synthesis",
        objective="Synthesize",
        specialist=SpecialistServiceId.SYNTHESIZER,
        dependencies=[],
        input_context={"query": "test query"},
    )

    plan = TaskPlan(
        plan_id="plan-invalid-specialist",
        query="test query",
        jurisdiction=JurisdictionMode.INDIA,
        total_tasks=1,
        dag_depth=1,
        tasks=[unsupported_task],
    )

    is_valid, errors = validator.validate_plan(plan)
    assert is_valid is False
    assert any("Unsupported task_type 'SYNTHESIS'" in e for e in errors)


# =============================================================================
# Test 12: Jurisdiction contamination rejection
# =============================================================================
def test_12_jurisdiction_contamination_rejection(adapter_registry):
    """Test 12: PlanValidator rejects task plans with cross-jurisdiction contamination."""
    validator = PlanValidator(adapter_registry=adapter_registry)

    # Workflow is INDIA, but task is INTERNATIONAL
    contaminated_task = TaskNode(
        task_id="task-contaminated",
        task_type=TaskType.INTERNATIONAL_LEGAL_RESEARCH,
        description="Intl task in Indian plan",
        objective="Objective",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        jurisdiction=JurisdictionMode.INTERNATIONAL,
        dependencies=[],
        input_context={"query": "test query", "jurisdiction": "INTERNATIONAL"},
    )

    plan = TaskPlan(
        plan_id="plan-contaminated",
        query="Indian patent query",
        jurisdiction=JurisdictionMode.INDIA,
        total_tasks=1,
        dag_depth=1,
        tasks=[contaminated_task],
    )

    is_valid, errors = validator.validate_plan(plan)
    assert is_valid is False
    assert any("Jurisdiction contamination" in e for e in errors)


# =============================================================================
# Test 13: Conditional facts preservation
# =============================================================================
def test_13_conditional_facts_preservation(planner_service):
    """Test 13: Confirmed facts are preserved when explicitly provided; unknown facts remain unconfirmed."""
    # Scenario A: Explicit Indian citizen in initial_context
    init_context = {
        "applicant": {
            "citizenship": "INDIAN",
            "entity_type": "INDIVIDUAL",
        }
    }
    understanding_known = planner_service.understand_only(
        query="What are the ABS requirements for Withania somnifera?",
        initial_context=init_context,
    )
    assert understanding_known.applicant_context["is_known"] is True
    assert understanding_known.applicant_context["citizenship"] == "INDIAN"

    # Scenario B: Unspecified applicant in query
    understanding_unknown = planner_service.understand_only(
        query="What are the ABS requirements for Withania somnifera?"
    )
    assert understanding_unknown.applicant_context["is_known"] is False
    assert understanding_unknown.applicant_context["citizenship"] == "UNKNOWN"


# =============================================================================
# Test 14: Deterministic planning
# =============================================================================
def test_14_deterministic_planning(planner_service):
    """Test 14: Identical inputs produce equivalent, deterministic TaskPlans."""
    query = "Explain Section 3(p) and evaluate ABS requirements for Trikatu Churna"

    plan1 = planner_service.plan_workflow(query=query)
    plan2 = planner_service.plan_workflow(query=query)

    assert plan1.total_tasks == plan2.total_tasks
    assert plan1.dag_depth == plan2.dag_depth
    assert [t.task_id for t in plan1.tasks] == [t.task_id for t in plan2.tasks]
    assert [t.task_type for t in plan1.tasks] == [t.task_type for t in plan2.tasks]
    assert [t.dependencies for t in plan1.tasks] == [t.dependencies for t in plan2.tasks]


# =============================================================================
# Test 15: Resource limits governance
# =============================================================================
def test_15_resource_limits_governance():
    """Test 15: Centralized settings from config are properly exposed and respected."""
    settings = get_settings()

    assert settings.ORCHESTRATOR_MAX_TASKS == 8
    assert settings.ORCHESTRATOR_MAX_DAG_DEPTH == 3
    assert settings.ORCHESTRATOR_INITIAL_WORKERS == 1
    assert settings.ORCHESTRATOR_MAX_WORKERS == 2
    assert settings.ORCHESTRATOR_MAX_RETRIES_PER_TASK == 1
    assert settings.ORCHESTRATOR_MAX_PLANNING_ITERATIONS == 1
    assert settings.ORCHESTRATOR_TASK_TIMEOUT_SECONDS == 5.0
    assert settings.ORCHESTRATOR_WORKFLOW_TIMEOUT_SECONDS == 20.0


# =============================================================================
# Test 16: Specialist Adapter Contracts
# =============================================================================
def test_16_specialist_adapter_contracts(adapter_registry):
    """Test 16: All registered specialist adapters validate inputs and prepare typed requests."""
    # 1. Classification
    cls_adapter = adapter_registry.get_adapter(TaskType.PRODUCT_CLASSIFICATION)
    assert isinstance(cls_adapter, ClassificationAdapter)
    ok, _ = cls_adapter.validate_inputs({"query": "Trikatu Churna Ayurvedic medicine"})
    assert ok is True
    req = cls_adapter.prepare_request({"query": "Trikatu Churna Ayurvedic medicine"})
    assert hasattr(req, "answers")
    assert "q_primary_purpose" in req.answers

    # 2. ABS
    abs_adapter = adapter_registry.get_adapter(TaskType.ABS_ASSESSMENT)
    assert isinstance(abs_adapter, ABSAdapter)
    ok, _ = abs_adapter.validate_inputs({"resources": ["Withania somnifera"]})
    assert ok is True
    req = abs_adapter.prepare_request({"resources": ["Withania somnifera"]})
    assert hasattr(req, "applicant")

    # 3. Classical
    classical_adapter = adapter_registry.get_adapter(TaskType.CLASSICAL_FORMULATION)
    assert isinstance(classical_adapter, ClassicalAdapter)
    ok, _ = classical_adapter.validate_inputs({"formulation_name": "Trikatu Churna"})
    assert ok is True
    req = classical_adapter.prepare_request({"formulation_name": "Trikatu Churna"})
    assert hasattr(req, "formulation_name")

    # 4. Prior-Art
    prior_art_adapter = adapter_registry.get_adapter(TaskType.PRIOR_ART)
    assert isinstance(prior_art_adapter, PriorArtAdapter)
    ok, _ = prior_art_adapter.validate_inputs({"ingredients": ["Shunthi", "Maricha"]})
    assert ok is True
    req = prior_art_adapter.prepare_request({"ingredients": ["Shunthi", "Maricha"]})
    assert hasattr(req, "proposed_formulation")

    # 5. Legal RAG
    legal_adapter = adapter_registry.get_adapter(TaskType.LEGAL_RAG)
    assert isinstance(legal_adapter, LegalRAGAdapter)
    ok, _ = legal_adapter.validate_inputs({"query": "Section 3(p)"})
    assert ok is True
    req = legal_adapter.prepare_request({"query": "Section 3(p)"})
    assert hasattr(req, "jurisdiction")

    # 6. Botanical
    botanical_adapter = adapter_registry.get_adapter(TaskType.BOTANICAL_DISAMBIGUATION)
    assert isinstance(botanical_adapter, BotanicalAdapter)
    ok, _ = botanical_adapter.validate_inputs({"term": "Brahmi"})
    assert ok is True
    req = botanical_adapter.prepare_request({"term": "Brahmi"})
    assert req == {"term": "Brahmi"}

    # 7. Graph Engine
    graph_adapter = adapter_registry.get_adapter_by_service_id(SpecialistServiceId.GRAPH_ENGINE)
    assert isinstance(graph_adapter, GraphAdapter)
    ok, _ = graph_adapter.validate_inputs({"start_node_id": "sec-patents-1970-3p", "max_depth": 2})
    assert ok is True
    req = graph_adapter.prepare_request({"start_node_id": "sec-patents-1970-3p", "max_depth": 2})
    assert hasattr(req, "start_node_id")

    # 8. List adapters returns metadata
    metadata = adapter_registry.list_adapters()
    assert len(metadata) >= 7
    for key, item in metadata.items():
        assert "target_service_class" in item
        assert "target_method_name" in item
