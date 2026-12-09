# Phase 6 — Task 6.1: Query Understanding, Intent Decomposition & Specialist Adapters Implementation Report

## Executive Summary

| Project | IP-SAKTI Sahayak |
|---|---|
| **Phase / Task** | Phase 6.1 — Query Understanding, Intent Decomposition & Specialist Adapters |
| **Architectural Decision** | ADR-014: Bounded Deterministic DAG-Based Orchestration |
| **Implementation Scope** | Planning Subsystem & Specialist Adapters (Zero Subtask Execution) |
| **Unit Test Coverage** | 16/16 Passed (100%) (`tests/test_orchestrator_planner.py`) |
| **Regression Suites** | 44/44 Passed (10/10 Category Routing, 24/24 Graph API, 10/10 AQ Remediation) |
| **Data Invariants** | 100% Preserved (SQLite: 2,575 nodes / 5,102 edges / 11,308 provenance / 458 temporal; Chroma: 5,946 legal / 7 formulary) |
| **Production Flags** | `HYBRID_PRODUCTION_ENABLED = False`, `HYBRID_CANARY_ENABLED = False` (0% Traffic) |
| **Readiness Status** | **PASSED & READY FOR TASK 6.2** |

---

## 1. Architecture & Component Boundary Adherence

In strict accordance with **ADR-014** and the Phase 6.0 architectural blueprint, Task 6.1 establishes the foundation of the agentic multi-source orchestration system without introducing autonomous framework dependencies (e.g., LangGraph, CrewAI, AutoGen) or open-ended web scrapers.

### Mandatory Component Boundaries Enforced:
1. **Planning vs Execution Separation**:
   - The subsystem is strictly confined to query parsing, semantic parameter extraction, subtask decomposition, dependency planning, plan validation, and adapter contracts.
   - **Zero specialist tasks are executed during planning.**
2. **In-Process Communication**:
   - Specialist services are accessed strictly through direct in-process Python method calls via typed adapters.
   - **Zero HTTP loopback requests** are made to the application's own REST endpoints (`/api/v1/query`, `/api/v1/graph/`).
3. **Fail-Closed Governance Invariants**:
   - Maximum tasks $N \le 8$ (`ORCHESTRATOR_MAX_TASKS`).
   - Maximum DAG dependency depth $D \le 3$ (`ORCHESTRATOR_MAX_DAG_DEPTH`).
   - Cycles strictly rejected via Kahn's algorithm.
   - Missing or self-dependencies rejected immediately.
   - Unregistered specialists fail validation fail-closed.
4. **Baseline Invariance**:
   - The existing baseline retrieval pipeline, `/api/v1/query`, knowledge graph, and vector collections remain unmodified and 100% operational.

---

## 2. Centralized Orchestration Configuration

All execution governance bounds are centralized in `backend/app/core/config.py` as typed, configurable settings:

```python
# Phase 6 Orchestration Governance Bounds (ADR-014)
ORCHESTRATOR_MAX_TASKS: int = 8
ORCHESTRATOR_MAX_DAG_DEPTH: int = 3
ORCHESTRATOR_INITIAL_WORKERS: int = 1
ORCHESTRATOR_MAX_WORKERS: int = 2
ORCHESTRATOR_MAX_RETRIES_PER_TASK: int = 1
ORCHESTRATOR_MAX_PLANNING_ITERATIONS: int = 1
ORCHESTRATOR_TASK_TIMEOUT_SECONDS: float = 5.0
ORCHESTRATOR_WORKFLOW_TIMEOUT_SECONDS: float = 20.0
ORCHESTRATOR_MAX_EVIDENCE_PER_TASK: int = 5
ORCHESTRATOR_MAX_TOTAL_EVIDENCE: int = 20
ORCHESTRATOR_STATE_CACHE_SIZE: int = 50
```

---

## 3. Data Models & Pydantic Schemas (`backend/app/schemas/orchestrator.py`)

A comprehensive suite of strongly typed Pydantic models was authored to model the entire planning lifecycle:

1. **`TaskType` (Enum)**:
   - `PRODUCT_CLASSIFICATION`
   - `LEGAL_RAG`
   - `ABS_ASSESSMENT`
   - `CLASSICAL_FORMULATION`
   - `PRIOR_ART`
   - `INTERNATIONAL_LEGAL_RESEARCH`
   - `COMPARATIVE_RESEARCH`
   - `BOTANICAL_DISAMBIGUATION`
   - `SYNTHESIS`
2. **`TaskStatus` (Enum)**:
   - `PENDING`, `READY`, `RUNNING`, `COMPLETED`, `FAILED`, `SKIPPED`, `NEEDS_CLARIFICATION`.
3. **`SpecialistServiceId` (Enum)**:
   - Canonical identifiers: `DiagnosticDecisionTreeEngine`, `ProductTaxonomyService`, `ABSDecisionEngine`, `ClassicalRetrievalService`, `PriorArtRetrievalService`, `LegalRetriever`, `BotanicalEntityGovernanceService`, `GraphEngine`, `ResultSynthesizer`.
4. **`ConditionalBranch` & `ABSConditionalContext`**:
   - Explicit structures preserving factual uncertainty (e.g. unknown applicant citizenship/corporate structure) without premature or hallucinated assumptions.
5. **`TaskNode`**:
   - Complete subtask node specification including `task_id`, `task_type`, `specialist`, `jurisdiction`, `dependencies`, `input_context`, `timeout_seconds`, `max_retries`, and `required_evidence`.
6. **`TaskPlan`**:
   - A validated, topologically ordered DAG containing list of `tasks`, `total_tasks`, `dag_depth`, `is_valid`, and `validation_errors`.
7. **`QueryUnderstandingResult`**:
   - Output of semantic query parsing capturing detected domains, sovereign jurisdiction, applicant context, formulation context, commercial context, temporal context, and botanical ambiguities.

---

## 4. Specialist Service Adapters (`backend/app/services/orchestration/adapters/`)

Seven specialist adapters and a common abstract base adapter were implemented, wrapping existing, audited services:

| Adapter | Specialist Service | Primary Target Method | Request Model Constructed | Audit Key Feature |
|---|---|---|---|---|
| `BaseSpecialistAdapter` | Abstract Base | N/A | N/A | Defines `validate_inputs`, `prepare_request`, `get_metadata` |
| `ClassificationAdapter` | `DiagnosticDecisionTreeEngine` | `diagnose` | `DiagnosticSubmissionRequest` | Maps 4-question diagnostic questionnaire with heuristic fallback |
| `ABSAdapter` | `ABSDecisionEngine` | `assess` | `ABSAssessmentRequest` | Preserves applicant uncertainty (`UNKNOWN`); prevents assumed nationality |
| `ClassicalAdapter` | `ClassicalRetrievalService` | `retrieve` / `compare` | `ClassicalRetrievalRequest` / `FormulationComparisonRequest` | Controlled public monograph retrieval; First Schedule citations |
| `PriorArtAdapter` | `PriorArtRetrievalService` | `match_prior_art` | `PriorArtMatchRequest` | 5-tier similarity tiers; directional ingredient overlap $S(A, B)$ |
| `LegalRAGAdapter` | `LegalRetriever` | `retrieve` | `RetrievalRequest` | Strict fail-closed jurisdictional partition boundary guard |
| `BotanicalAdapter` | `BotanicalEntityGovernanceService` | `resolve_term` | `dict(term=...)` | Enforces ADR-011: never collapses multi-species ambiguities |
| `GraphAdapter` | `GraphEngine` | `traverse` / `get_amendments` | `BoundedTraversalRequest` | Enforces strict bound `max_depth <= 2`; prevents traversal DoS |

All adapters strictly construct and validate Pydantic request models **without invoking or executing the underlying services during planning**.

---

## 5. Specialist Adapter Registry (`backend/app/services/orchestration/adapter_registry.py`)

The `SpecialistAdapterRegistry` acts as the single source of truth for task-to-adapter mapping:
- Maps `TaskType` and `SpecialistServiceId` to instantiated adapter singletons.
- Implements `get_adapter(task_type: TaskType)`: raises `KeyError` fail-closed if an unregistered or unsupported task type is requested (never hallucinates an adapter).
- Implements `supports_task_type(task_type: Any) -> bool`.
- Implements `list_adapters() -> Dict[str, Dict[str, Any]]`: generates comprehensive audit metadata for all registered specialists.

---

## 6. Intent Classification & Capability Mapping (`backend/app/services/orchestration/intent_classifier.py`)

Deterministic regex patterns, statutory terminology, and pharmacopoeial synonyms are compiled to classify user queries into one or more `TaskType` domains:
- **Product Classification**: Detects ASU drug, proprietary medicine, Schedule 1 / First Schedule, cosmetics, FSSAI health supplements.
- **ABS Assessment**: Detects Biological Diversity Act, NBA, SBB, Section 3, Section 7, Form I, Form III, commercial utilization.
- **Classical Formulation**: Detects monographs, Trikatu, Triphala, Churna, Ghrita, Asava, Charaka, Sushruta, AFI, API.
- **Prior-Art**: Detects novelty, inventive step, non-obviousness, composition overlap, prior art, anticipation.
- **Legal RAG**: Detects Section 3(p), Section 3(d), Section 3(e), Patents Act, TKDL, traditional knowledge exclusions.
- **International Research**: Detects TRIPS Article 27.3(b), CBD, Nagoya Protocol, WIPO.
- **Comparative Research**: Detects cross-jurisdiction comparisons ("compare India and TRIPS", "India vs international").
- **Botanical Disambiguation**: Detects classical plant vernaculars with known taxonomic multi-species ambiguities (e.g. Brahmi, Shankhpushpi, Rasna).

---

## 7. Query Understanding & Parameter Extraction (`backend/app/services/orchestration/query_understanding.py`)

The `QueryUnderstandingService` parses free-form natural language inquiries and emits a typed `QueryUnderstandingResult`:
1. **Input Normalization & Length Validation**:
   - Rejects empty, whitespace-only queries.
   - Enforces 2000 character upper bound.
2. **Sovereign Jurisdiction Determination**:
   - Explicitly requested jurisdiction takes priority.
   - Detects `COMPARATIVE` mode, `INTERNATIONAL` mode, or defaults to `INDIA`.
3. **Applicant Context Extraction**:
   - Detects explicit citizenship ("Indian citizen", "Foreign company", "MNC", "NRI").
   - **Crucial Invariant**: If applicant nationality is omitted, records `citizenship = "UNKNOWN"` and `is_known = False`. **Never assumes Indian citizenship.**
4. **Formulation & Commercial Extraction**:
   - Identifies candidate classical formulations, ingredients, and dosage forms.
   - Detects commercial utilization vs research-only vs export.
5. **Temporal Context Extraction**:
   - Extracts point-in-time amendment years (e.g. 2023, 2024).
6. **Botanical Multi-Species Ambiguity Detection**:
   - Identifies candidate botanical terms (filtering common English stopwords).
   - Validates against `BotanicalEntityGovernanceService`.
   - Records ambiguous candidates (e.g. `Brahmi` mapping to *Bacopa monnieri* and *Centella asiatica*).

---

## 8. Query Decomposer & Subtask Generation (`backend/app/services/orchestration/decomposer.py`)

Transforms `QueryUnderstandingResult` into discrete `TaskNode` objects:
- **Simple Single-Domain Inquiries**:
  - Emits exactly 1 task (e.g. single `LEGAL_RAG` task for "Explain Section 3(p)").
- **Complex Multi-Domain Inquiries**:
  - Level 0 (depth 1): Parallel discovery subtasks (`BOTANICAL_DISAMBIGUATION`, `PRODUCT_CLASSIFICATION`, `CLASSICAL_FORMULATION`, `LEGAL_RAG`).
  - Level 1 (depth 2): Dependent analysis subtasks:
    - `PRIOR_ART` depends on `CLASSICAL_FORMULATION` monograph evidence.
    - `ABS_ASSESSMENT` depends on `BOTANICAL_DISAMBIGUATION` entity resolution.
  - Generates DAG with depth $\le 2$ (well within $D \le 3$ limit).
- **Comparative Inquiries**:
  - Generates isolated, parallel tasks: Task 1 under `JurisdictionMode.INDIA` and Task 2 under `JurisdictionMode.INTERNATIONAL`.
  - Zero mixing of jurisdictional retrieval partitions.
- **Conditional ABS Branching**:
  - When applicant status is unconfirmed, attaches `ABSConditionalContext` with dual branches:
    - Branch 1: `DOMESTIC_INDIAN` (Section 7 SBB intimation).
    - Branch 2: `FOREIGN_ENTITY` (Section 3/6 NBA Form I/III approval).
    - Clarification prompt suggested for user interactive resolution.

---

## 9. Dependency Planning & Cycle Detection (`backend/app/services/orchestration/planner.py`)

The `DependencyPlanner`:
1. Validates all task dependencies:
   - Rejects self-dependencies (`task_id in dependencies`).
   - Rejects references to non-existent task IDs.
2. Constructs adjacency lists and computes in-degrees.
3. Implements **Kahn's Algorithm** for topological sorting:
   - Detects cycles fail-closed; reports exact task IDs involved in the cycle.
4. Computes maximum DAG dependency depth:
   - Tracks longest path from root tasks to terminal tasks.
5. Emits topologically ordered `TaskPlan`.

---

## 10. Plan Validation & Governance Enforcement (`backend/app/services/orchestration/validator.py`)

The `PlanValidator` verifies all execution governance invariants before any plan can be executed:
- Enforces `total_tasks <= 8` (`ORCHESTRATOR_MAX_TASKS`).
- Enforces `dag_depth <= 3` (`ORCHESTRATOR_MAX_DAG_DEPTH`).
- Checks all `task_id` uniqueness.
- Checks specialist registration via `SpecialistAdapterRegistry`.
- Validates input contexts using each adapter's `validate_inputs`.
- Enforces sovereign jurisdiction hygiene:
  - Plan jurisdiction `INDIA` forbids `INTERNATIONAL` tasks.
  - Plan jurisdiction `INTERNATIONAL` forbids `INDIA` tasks.
  - Comparative plans allow partitioned tasks without cross-contamination.
- Verifies conditional ABS tasks preserve unconfirmed facts with at least two branches.

---

## 11. Top-Level Orchestration Planner Service (`backend/app/services/orchestration/orchestration_service.py`)

The `OrchestrationPlannerService` unifies the entire planning subsystem:
- Provides `plan_workflow(query, jurisdiction, as_of_date, initial_context) -> TaskPlan`.
- Provides `understand_only(query, ...) -> QueryUnderstandingResult`.
- Provides `get_adapter_registry() -> SpecialistAdapterRegistry`.
- Adheres strictly to Phase 6.1 boundary: **does NOT execute specialist tasks**.

---

## 12. Conditional ABS Evaluation & Unconfirmed Parameter Integrity

A core safety guarantee introduced in Task 6.1 is the formal prohibition against hallucinating or assuming applicant nationality in ABS evaluations:
- Under Section 3(1) and Section 7 of the Biological Diversity Act, 2002 (amended 2023), regulatory compliance pathways diverge completely depending on applicant citizenship and foreign shareholding/control.
- When a user query does not provide applicant details:
  - `applicant_legal_status_known` is set to `False`.
  - The plan generates two explicit hypothesis branches (`DOMESTIC_INDIAN` and `FOREIGN_ENTITY`).
  - Required missing facts (e.g. Certificate of Incorporation, foreign equity participation) are itemized.
  - A clarification prompt is generated for user interaction.

---

## 13. Comprehensive Test Suite & Scenario Verification (`tests/test_orchestrator_planner.py`)

A comprehensive unit test suite was authored and executed, verifying all 15 required planning and governance scenarios:

| # | Test Name | Scenario Description | Status |
|---|---|---|:---:|
| 1 | `test_01_simple_legal_question` | 1 Legal RAG task, India jurisdiction, Section 3(p) | **PASSED** |
| 2 | `test_02_complex_commercialization_query` | Multi-domain DAG (Classification, ABS, Prior-Art, Botanical, Patents), depth $\le 3$, tasks $\le 8$ | **PASSED** |
| 3 | `test_03_missing_applicant_status_conditional_abs` | Unspecified applicant generates dual conditional branches (Domestic SBB vs Foreign NBA) | **PASSED** |
| 4 | `test_04_international_query` | TRIPS Art 27.3(b) inquiry strictly under International jurisdiction | **PASSED** |
| 5 | `test_05_comparative_query` | Separate Indian and International subtasks preserving sovereign boundaries | **PASSED** |
| 6 | `test_06_ambiguous_botanical_identity` | Preserves *Bacopa monnieri* vs *Centella asiatica* ambiguity for Brahmi | **PASSED** |
| 7 | `test_07_empty_or_excessive_input` | Rejects empty queries and $> 2000$ char queries with `ValueError` | **PASSED** |
| 8 | `test_08_excessive_task_generation_limit` | Rejects task plans exceeding `ORCHESTRATOR_MAX_TASKS` (8) | **PASSED** |
| 9 | `test_09_cyclic_dependency_rejection` | Kahn's cycle detection identifies cyclic tasks and raises `ValueError` | **PASSED** |
| 10 | `test_10_missing_dependency_rejection` | Rejects undefined dependency IDs and self-dependencies | **PASSED** |
| 11 | `test_11_invalid_specialist_rejection` | Unregistered task types / specialists fail validation fail-closed | **PASSED** |
| 12 | `test_12_jurisdiction_contamination_rejection` | Rejects cross-jurisdiction task in Indian/International workflow | **PASSED** |
| 13 | `test_13_conditional_facts_preservation` | Confirmed facts preserved when provided; unknown facts never assumed | **PASSED** |
| 14 | `test_14_deterministic_planning` | Identical inputs produce equivalent, deterministic TaskPlans | **PASSED** |
| 15 | `test_15_resource_limits_governance` | Centralized settings from `backend/app/core/config.py` verified | **PASSED** |
| 16 | `test_16_specialist_adapter_contracts` | All 8 specialist adapters validate inputs and prepare typed requests | **PASSED** |

**Test Execution Result:** `16 passed in 3.28s`.

---

## 14. Invariant Preservation Verification

Data invariants were audited and verified using `scratch/verify_invariants.py`:

```
=== SQLITE INVARIANTS ===
Nodes: 2575 (expected 2575) -> PASS
Edges: 5102 (expected 5102) -> PASS
Provenance: 11308 (expected 11308) -> PASS
Temporal: 458 (expected 458) -> PASS

=== CHROMADB INVARIANTS ===
ayurveda_legal_corpus: 5946 (expected 5946) -> PASS
ayurveda_classical_formulary_corpus: 7 (expected 7) -> PASS

ALL DATA INVARIANTS PRESERVED: True
```

Production deployment flags remain strictly disabled:
- `HYBRID_PRODUCTION_ENABLED = False`
- `HYBRID_CANARY_ENABLED = False`
- `HYBRID_CANARY_PERCENTAGE = 0`

---

## 15. Regression Test Results

Regression testing across adjacent subsystems confirmed zero regressions:
- `tests/test_category_routing.py`: 10/10 PASSED
- `tests/test_graph_api.py`: 24/24 PASSED
- `tests/test_answer_quality_remediation.py`: 10/10 PASSED

---

## 16. Roadmap Alignment & Transition to Phase 6.2

With Task 6.1 complete and validated, the multi-source planning subsystem is ready to interface with the execution runtime in **Task 6.2**:
- **Task 6.2 Scope**:
  - Deterministic DAG task execution engine.
  - Finite State Machine transitions (`PENDING -> READY -> RUNNING -> COMPLETED/FAILED`).
  - In-process `ThreadPoolExecutor` bounded concurrency (`MAX_WORKERS = 2`).
  - Cooperative cancellation token ($\le 500$ ms) and subtask timeout guards ($5.0$ s).
  - Task state caching via LRU cache (`SIZE = 50`).
- **Authorization Request**:
  - The implementation is clean, modular, fully tested, and ready for review.

