# Phase 6 — Implementation Roadmap & Phased Execution Plan
## Multi-Source Agentic Orchestration Subtasks & Milestones

**Document Version:** 1.0.0  
**Phase:** Phase 6.0 (Implementation Roadmap Baseline)  
**Project:** IP-SAKTI Sahayak  
**Target Environment:** Local Windows 10/11 x64, 8 GB RAM, Python 3.13, FastAPI, React 19 / Vite  

---

## 1. Phased Implementation Structure

Phase 6 implementation is broken down into seven sequential, tightly scoped, and test-driven subtasks:

```
[ Task 6.0: Requirements, Architecture & Governance Design ]  <-- CURRENT TASK
                             |
                             v
[ Task 6.1: Query Understanding, Intent Decomposition & Adapters ]
                             |
                             v
[ Task 6.2: Deterministic DAG Task Planner & State Machine ]
                             |
                             v
[ Task 6.3: Specialist Coordinator, ThreadPool & Circuit Breakers ]
                             |
                             v
[ Task 6.4: Evidence Verification Coordinator & Result Synthesizer ]
                             |
                             v
[ Task 6.5: FastAPI Orchestration Endpoints & Streaming (SSE) ]
                             |
                             v
[ Task 6.6: React Web UI Research Orchestrator & DAG Visualizer ]
                             |
                             v
[ Task 6.7: 15-Scenario Benchmark Evaluation & Phase 6 Sign-Off ]
```

---

## 2. Subtask Breakdown & Acceptance Criteria

### Task 6.1: Query Understanding, Intent Decomposition & Specialist Adapters
- **Objective:** Build the deterministic query analyzer and parameter normalization adapters connecting free-text queries to existing specialist services.
- **Key Deliverables:**
  - `backend/app/services/orchestration/query_understanding.py`: `QueryUnderstandingEngine` with entity linking, domain detection, and context extraction.
  - `backend/app/services/orchestration/adapters/`: Dedicated adapters (`ClassificationAdapter`, `ABSAdapter`, `ClassicalAdapter`, `PriorArtAdapter`, `LegalRAGAdapter`, `GraphAdapter`).
  - Unit test suite: `tests/test_orchestrator_decomposition.py`.
- **Acceptance Criteria:**
  - Decomposes multi-domain queries into typed subtask definitions in $< 1.5$ s.
  - Adapters successfully transform extracted context into valid Pydantic request models without validation errors.
  - Zero modification to existing specialist service code.

### Task 6.2: Deterministic DAG Task Planner & State Machine
- **Objective:** Implement the DAG generation engine, cycle detection, topological sorting, and finite state lifecycle.
- **Key Deliverables:**
  - `backend/app/services/orchestration/planner.py`: `TaskPlanner` implementing Kahn's algorithm, max task limit (8), and depth guard (3).
  - `backend/app/services/orchestration/models.py`: Pydantic models for `TaskNode`, `ExecutionPlan`, `TaskStatus`, and `WorkflowContext`.
  - Unit test suite: `tests/test_orchestrator_planner.py`.
- **Acceptance Criteria:**
  - 100% detection of cyclic dependencies.
  - Topologically sorted plans with deterministic ordering.
  - Strict rejection of plans exceeding 8 tasks or depth 3.

### Task 6.3: Specialist Service Coordinator, Concurrency & Circuit Breakers
- **Objective:** Implement the bounded in-process execution engine, thread pool manager, cancellation mechanics, and circuit breakers.
- **Key Deliverables:**
  - `backend/app/services/orchestration/coordinator.py`: `SpecialistCoordinator` with `ThreadPoolExecutor(max_workers=2)`.
  - `backend/app/services/orchestration/circuit_breaker.py`: Per-specialist circuit breaker with 3-failure threshold and 30 s cooldown.
  - Unit test suite: `tests/test_orchestrator_coordinator.py`.
- **Acceptance Criteria:**
  - Strict concurrency bound: never exceeds 2 active worker threads.
  - Individual task timeout (5.0 s) aborts hanging tasks without crashing the thread pool.
  - Cooperative cancellation aborts workflows within $\le 500$ ms.
  - Circuit breaker trips after 3 failures and fast-fails subsequent calls.

### Task 6.4: Multi-Source Evidence Verification Coordinator & Result Synthesizer
- **Objective:** Implement the multi-source evidence validation pipeline and 13-section research synthesis report generator.
- **Key Deliverables:**
  - `backend/app/services/orchestration/evidence_verifier.py`: `EvidenceVerificationCoordinator` validating provenance, chunk IDs, and jurisdiction tags.
  - `backend/app/services/orchestration/synthesizer.py`: `ResultSynthesizer` assembling the complete 13-section report.
  - Unit test suite: `tests/test_orchestrator_synthesis.py`.
- **Acceptance Criteria:**
  - 100% rejection of fabricated citations.
  - Complete 13-section report generated with explicit reporting of failed or skipped tasks.
  - Mandatory legal and medical disclaimers always attached.

### Task 6.5: FastAPI Orchestration Endpoints & Streaming Interface
- **Objective:** Expose the orchestration engine via clean REST endpoints and real-time Server-Sent Events (SSE).
- **Key Deliverables:**
  - `backend/app/api/v1/endpoints/orchestrator.py`: FastAPI router with `/workflows`, `/workflows/{id}`, `/plan`, `/tasks/{id}`, `/report`, and `/events`.
  - `backend/app/api/v1/router.py`: Register orchestrator router.
  - Unit test suite: `tests/test_orchestrator_api.py`.
- **Acceptance Criteria:**
  - All endpoints pass OpenAPI schema validation.
  - SSE stream pushes live task state transitions.
  - Synchronous `/api/v1/query` remains completely unaffected.

### Task 6.6: React Web UI Research Orchestrator & DAG Visualizer
- **Objective:** Build the interactive frontend interface for submitting multi-domain queries and visualizing live execution progress.
- **Key Deliverables:**
  - `frontend/src/components/orchestrator/OrchestratorView.jsx`
  - `frontend/src/components/orchestrator/DAGVisualizer.jsx`
  - `frontend/src/components/orchestrator/SynthesisReportViewer.jsx`
  - Navigation tab in `Header.jsx`.
- **Acceptance Criteria:**
  - Clean production build with `npm run build`.
  - Real-time SVG rendering of DAG nodes and states.
  - Unfinished tasks never show green checkmarks.

### Task 6.7: Comprehensive 15-Scenario Evaluation, Benchmark Execution & Final Sign-Off
- **Objective:** Execute the complete 15-scenario evaluation suite, verify benchmark invariance, and compile the Phase 6 sign-off report.
- **Key Deliverables:**
  - `tests/test_orchestrator_evaluation.py`: Automated 15-scenario test runner.
  - `data/eval/phase6_orchestration_eval_results.json`: Empirical results.
  - `PHASE6_FINAL_EVALUATION_REPORT.md`: Comprehensive sign-off report.
- **Acceptance Criteria:**
  - All 15 scenarios meet target criteria.
  - Historical benchmarks (Phase 3: 57/60, Phase 4: 87/90, Phase 5: 117/120) remain 100% green.
  - Database invariants preserved.

---

## 3. Strict Preconditions for Task 6.1 Authorization

Before implementation of Task 6.1 begins:
1. Architectural review of Phase 6 design documents (`PHASE6_REQUIREMENTS.md`, `PHASE6_ARCHITECTURE_DESIGN.md`, `PHASE6_ORCHESTRATION_WORKFLOW.md`, `PHASE6_EXECUTION_GOVERNANCE.md`, `PHASE6_API_CONTRACTS.md`, `PHASE6_EVALUATION_PLAN.md`, `PHASE6_IMPLEMENTATION_ROADMAP.md`).
2. ADR-014 formally approved in `DECISIONS.md`.
3. Explicit user authorization to begin Task 6.1.

