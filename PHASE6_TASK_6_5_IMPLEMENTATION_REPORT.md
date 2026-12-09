# Phase 6.5 Implementation Report — FastAPI Orchestration Endpoints, SSE Streaming & Frontend Workflow Integration

## Project
**IP-SAKTI Sahayak**  
*A Multilingual Retrieval-Augmented AI Assistant for Intellectual Property, Traditional Knowledge, Access and Benefit Sharing, and Regulatory Guidance for Ayurveda.*

---

## Executive Summary
In Task 6.5, the complete Phase 6 multi-source orchestration pipeline (Task 6.1 Planner, Task 6.2 Execution Engine, Task 6.3 Evidence Aggregator, Task 6.4 Synthesis Engine) was integrated into the FastAPI application backend and the React 19 / Vite frontend.

The subsystem delivers:
1. Seven REST and streaming endpoints under `/api/v1/orchestrator/`.
2. Asynchronous, non-blocking workflow execution via a dedicated threadpool without blocking FastAPI's ASGI event loop.
3. Server-Sent Events (SSE) streaming with historical event replay, periodic idle heartbeats (`: heartbeat`), and client disconnect protection.
4. Bounded state management enforcing max 50 workflows with active execution eviction protection.
5. Client-provided `request_id` idempotency caching to prevent duplicate concurrent workflows.
6. A responsive React UI (`OrchestratorView.jsx`, `OrchestratorView.css`) offering query intake with example prompts, live execution progress bar, visual DAG task pipeline cards, real-time lifecycle event log, grounded research report viewer, and session recovery via `localStorage`.
7. 100% test pass rate across 38 new API and SSE test scenarios in `tests/test_orchestrator_api.py` and 144 cumulative Phase 6 tests with zero regressions.
8. Zero modifications to existing `/api/v1/query` routes, SQLite databases, ChromaDB collections, or production hybrid flags (`HYBRID_PRODUCTION_ENABLED = False`, `HYBRID_CANARY_ENABLED = False`, `HYBRID_CANARY_PERCENTAGE = 0`).

---

## 1. Backend Architecture
The Phase 6.5 backend architecture centers around `WorkflowCoordinator` (`backend/app/services/orchestration/workflow_coordinator.py`), which acts as the master coordinator and service facade between HTTP/SSE transport layers and the underlying orchestration components:

```
                      +---------------------------------------+
                      |       FastAPI Router Endpoints        |
                      |  /workflows, /plan, /tasks, /events   |
                      +-------------------+-------------------+
                                          |
                                          v
+-----------------------------------------------------------------------------------+
|                        WorkflowCoordinator (Service Facade)                       |
|                                                                                   |
|  +--------------------+   +---------------------+   +--------------------------+  |
|  | Idempotency Cache  |   | State Registry (50) |   | ExecutionEventBus        |  |
|  +--------------------+   +---------------------+   +--------------------------+  |
|                                     |                                             |
|                                     v                                             |
|  +-----------------------------------------------------------------------------+  |
|  | Dedicated Background ThreadPoolExecutor (max_workers=2)                     |  |
|  |                                                                             |  |
|  |  1. OrchestrationPlannerService.plan_workflow()                             |  |
|  |  2. ExecutionEngine.execute_plan()                                          |  |
|  |  3. EvidenceAggregator.aggregate_evidence()                                 |  |
|  |  4. SynthesisEngine.synthesize_report()                                     |  |
|  +-----------------------------------------------------------------------------+  |
+-----------------------------------------------------------------------------------+
```

- **Separation of Concerns:** The FastAPI endpoint module (`backend/app/api/v1/endpoints/orchestrator.py`) handles HTTP transport, Pydantic validation, status codes, and SSE framing. It delegates all orchestration logic to `WorkflowCoordinator`.
- **Dependency Injection:** The router utilizes FastAPI's `Depends(get_workflow_coordinator)` for clean dependency injection and testing configurability.

---

## 2. Endpoint Contracts

All endpoints are registered under the prefix `/api/v1/orchestrator`:

### 2.1 `POST /api/v1/orchestrator/workflows`
- **Purpose:** Intake complex research questions, generate a validated DAG plan, register state, and launch background asynchronous execution.
- **Status Code:** `202 Accepted`.
- **Request Body:**
  ```json
  {
    "query": "Commercialization of Ayurvedic formulation in India",
    "jurisdiction": "INDIA",
    "evaluation_date": "2024-01-01",
    "request_id": "req-idem-1234"
  }
  ```
- **Response Body:**
  ```json
  {
    "workflow_id": "wf-8244855d",
    "status": "PENDING",
    "status_url": "/api/v1/orchestrator/workflows/wf-8244855d",
    "events_url": "/api/v1/orchestrator/workflows/wf-8244855d/events",
    "report_url": "/api/v1/orchestrator/workflows/wf-8244855d/report",
    "created_at": "2026-11-07T18:10:20.963902+00:00"
  }
  ```
- **Error Codes:** `400 Bad Request` (planning failure), `422 Unprocessable Entity` (validation error), `429 Too Many Requests` (capacity exhaustion).

### 2.2 `GET /api/v1/orchestrator/workflows/{id}`
- **Purpose:** Inspect workflow lifecycle state, progress metrics, and task status breakdown.
- **Status Code:** `200 OK`.
- **Response Body:**
  ```json
  {
    "workflow_id": "wf-8244855d",
    "status": "RUNNING",
    "created_at": "2026-11-07T18:10:20.963902+00:00",
    "started_at": "2026-11-07T18:10:21.050123+00:00",
    "completed_at": null,
    "progress_percent": 66.7,
    "total_tasks": 3,
    "completed_tasks": 2,
    "running_tasks": 1,
    "failed_tasks": 0,
    "skipped_tasks": 0,
    "clarification_tasks": 0,
    "error_summary": null
  }
  ```
- **Error Codes:** `404 Not Found`.

### 2.3 `GET /api/v1/orchestrator/workflows/{id}/plan`
- **Purpose:** Inspect the validated DAG task plan, subtask objectives, and dependency structure.
- **Status Code:** `200 OK`.
- **Response Body:**
  ```json
  {
    "plan_id": "plan-wf-8244855d",
    "workflow_id": "wf-8244855d",
    "query": "Commercialization of Ayurvedic formulation in India",
    "jurisdiction": "INDIA",
    "total_tasks": 3,
    "dag_depth": 2,
    "tasks": [...],
    "is_valid": true
  }
  ```

### 2.4 `GET /api/v1/orchestrator/workflows/{id}/tasks`
- **Purpose:** Inspect granular subtask execution records, attempt counts, diagnostics, and evidence output counts.
- **Status Code:** `200 OK`.
- **Response Body:**
  ```json
  [
    {
      "task_id": "task-01-legal-rag",
      "task_type": "LEGAL_RAG",
      "specialist": "LEGAL_RETRIEVER",
      "objective": "Retrieve patent statutory provisions",
      "status": "COMPLETED",
      "dependencies": [],
      "attempt_count": 1,
      "failure_reason": null,
      "evidence_count": 4
    }
  ]
  ```

### 2.5 `GET /api/v1/orchestrator/workflows/{id}/report`
- **Purpose:** Retrieve the authoritative synthesized 13-section research report.
- **Status Codes:**
  - `200 OK`: Returns full `GroundedResearchReport` when workflow status is `COMPLETED` or `PARTIALLY_COMPLETED`.
  - `202 Accepted`: Returns `{"status": "PENDING", "message": "..."}` if workflow or synthesis is still in progress.
  - `409 Conflict`: Returns HTTP 409 if workflow terminated in `FAILED` status before a report could be synthesized.
  - `404 Not Found`: Workflow does not exist.

### 2.6 `POST /api/v1/orchestrator/workflows/{id}/cancel`
- **Purpose:** Request cooperative cancellation of an active workflow.
- **Status Code:** `200 OK`.
- **Response Body:**
  ```json
  {
    "workflow_id": "wf-8244855d",
    "status": "RUNNING",
    "is_cancelled": true,
    "message": "Cooperative cancellation requested. Running tasks will stop safely."
  }
  ```

### 2.7 `GET /api/v1/orchestrator/workflows/{id}/events`
- **Purpose:** Server-Sent Events (SSE) streaming endpoint delivering real-time lifecycle and execution events.
- **Content-Type:** `text/event-stream`.
- **Headers:** `Cache-Control: no-cache`, `Connection: keep-alive`, `X-Accel-Buffering: no`.

---

## 3. Workflow Lifecycle
The workflow transitions strictly through deterministic lifecycle states managed by `WorkflowState`:
1. `PENDING`: Created by `POST /workflows`, plan validated, queued in executor.
2. `RUNNING`: Worker thread picked up lifecycle, DAG tasks actively executing.
3. `COMPLETED`: All planned tasks executed, evidence aggregated, report validated and persisted.
4. `PARTIALLY_COMPLETED`: Non-critical specialist tasks failed or timed out, but surviving evidence supported a partial grounded report.
5. `NEEDS_CLARIFICATION`: Essential applicant context (e.g. citizenship for Section 3 vs Section 4 ABS) was missing; conditional branches preserved.
6. `CANCELLED`: User invoked `POST /cancel`; running tasks stopped cooperatively.
7. `TIMED_OUT`: Workflow exceeded total allowable execution timeout (120s max).
8. `FAILED`: Unrecoverable system or validator error occurred.

---

## 4. Execution Integration
`WorkflowCoordinator` coordinates the four Phase 6 phases in its worker loop:
1. **Planning (Phase 6.1):** `OrchestrationPlannerService.plan_workflow` constructs and validates a DAG plan.
2. **Execution (Phase 6.2):** `ExecutionEngine.execute_plan` executes tasks in topological order through registered specialist adapters with per-task timeouts and retry governance.
3. **Evidence Aggregation (Phase 6.3):** `EvidenceAggregator.aggregate_evidence` extracts specialist outputs, validates provenance, classifies temporal status, deduplicates evidence, and detects statutory conflicts.
4. **Report Synthesis (Phase 6.4):** `SynthesisEngine.synthesize_report` composes the canonical 13-section report, maps claims to verified evidence, formats conditional scenarios, runs `SynthesisValidator`, and stores the report on `WorkflowState`.

---

## 5. SSE Implementation
The SSE streaming endpoint utilizes Starlette's `StreamingResponse`:
- **Format:** Strict adherence to W3C Server-Sent Events standard:
  ```
  id: 1
  event: WORKFLOW_STARTED
  data: {"workflow_id": "wf-123", "event_type": "WORKFLOW_STARTED", "timestamp": "...", ...}

  : heartbeat

  ```
- **Heartbeat Mechanism:** When no execution events occur for 2.0 seconds, the generator yields an SSE comment (`: heartbeat\n\n`) to prevent intermediate proxies, firewalls, and browsers from dropping the persistent HTTP connection.
- **Terminal Clean-Up:** When a terminal event (`WORKFLOW_COMPLETED`, `WORKFLOW_FAILED`, `WORKFLOW_CANCELLED`, `WORKFLOW_TIMED_OUT`) is delivered and the internal queue is drained, the generator completes normally, closing the HTTP stream.

---

## 6. Event History and Reconnection
To ensure robustness against network interruptions and late-connecting frontend clients:
- **Historical Event Recording:** Every `ExecutionEvent` published during workflow execution is recorded into `workflow.events` within a thread-safe lock.
- **Reconnection Replay:** When a client opens `GET /events`, the generator first replays all events recorded in `workflow.events` in sequential order (setting incrementing `id:` counters).
- **Smooth Transition to Live:** Once historical events have been replayed:
  - If the workflow is already terminal, the generator terminates immediately.
  - If the workflow is still active, the generator subscribes to `coordinator.event_bus` and yields newly emitted live events.

---

## 7. Async and Thread-Safety Behavior
- **Non-Blocking FastAPI Event Loop:** The FastAPI route handler `create_workflow` is completely non-blocking: intake, validation, and plan generation run in <50ms, and the workflow lifecycle is submitted to `ThreadPoolExecutor`. The HTTP 202 response is returned immediately.
- **Thread Safety:**
  - `WorkflowState` uses reentrant locks (`threading.RLock`) to guard mutable state fields (`status`, `task_states`, `events`, `report`, `evidence_package`).
  - `WorkflowStateRegistry` protects the LRU store with a dedicated lock.
  - `ExecutionEventBus` uses a thread lock to serialize subscriber registration and dispatch.
- **Client Disconnect Handling:** In `stream_workflow_events`, client disconnects are detected via `await request.is_disconnected()`. A disconnect breaks the generator loop, cleanly unsubscribes the live queue, and exits without aborting the background workflow.

---

## 8. Capacity and Idempotency
- **Bounded State Registry:** The in-memory registry is strictly bounded to `ORCHESTRATOR_STATE_CACHE_SIZE = 50`. Workflows in active terminal states are protected from eviction.
- **Capacity Exhaustion (HTTP 429):** If 50 active workflows exist and no completed workflow can be evicted, `WorkflowCapacityExhaustedError` is raised and translated to `HTTP 429 Too Many Requests`.
- **Request Idempotency:** Clients may optionally supply a `request_id` (e.g. UUID). The coordinator maintains a cache mapping `request_id -> workflow_id`. Duplicate submissions return the existing workflow response without triggering redundant background execution.

---

## 9. Authentication and Ownership Behavior
- **Documented Limitation:** In this thesis research prototype without multi-user authentication, isolation is enforced pseudonymously via unguessable random identifiers (`wf-{uuid4().hex[:8]}`).
- **Route Validation:** All retrieval endpoints validate that the requested `workflow_id` exists in the registry; unknown IDs return `HTTP 404 Not Found`.

---

## 10. Frontend Integration
The frontend integration consists of modular components in `frontend/src/`:
- **`OrchestratorView.jsx` & `OrchestratorView.css`:**
  - **Query Intake:** Clean text area with example prompts covering Single Domain Patent Rules, Complex Multi-Source Commercialization, Cross-Border Export ABS, and Classical ASU Formularies.
  - **Progress Visualizer:** Real-time progress bar computing task completion percentage with status badges.
  - **DAG Task Pipeline:** Visual cards for each subtask showing specialist type, execution status (`PENDING`, `RUNNING`, `COMPLETED`, `FAILED`, `SKIPPED`), attempt count, and admitted evidence count.
  - **Live Execution Timeline:** Terminal-style real-time log displaying SSE event streaming output with timestamps.
  - **Report Viewer:** Rendered Markdown report with copy and download options, executive summary, product classification, ABS scenario, and citation list.
  - **Session Recovery:** Persists active `workflowId` to `localStorage`, allowing page refresh without losing research progress.
- **`Header.jsx` & `App.jsx`:** Added `🔄 Multi-Source Orchestrator` navigation button and mode switching.
- **`api.js`:** Clean helper functions for all 7 orchestrator endpoints.
- **Build Verification:** `npm run build` completed cleanly in 219ms with zero errors.

---

## 11. Citation Presentation
Verified citations in the synthesized report are surfaced cleanly:
- Formatted pinpoint references (e.g. `[Ref: doc-patent | Rule 12 | v2024]`) link substantive claims directly to verified statutory provisions.
- An interactive **Authoritative Statutory Citations** table in the report view displays Document ID, Pinpoint Section Reference, Statutory Authority, and Canonical Reference string.
- Mandatory legal research disclaimer is pinned to all report views.

---

## 12. Test Results (Task 6.5)
The test suite `tests/test_orchestrator_api.py` covers all 38 required test scenarios:

| Test ID | Scenario Description | Status |
|:---|:---|:---:|
| `test_01` | Valid workflow creation (POST /workflows -> 202 Accepted) | **PASSED** |
| `test_02` | Invalid empty query (<3 chars rejected with 422) | **PASSED** |
| `test_03` | Excessively long query (>2000 chars rejected with 422) | **PASSED** |
| `test_04` | Invalid jurisdiction (rejected with 422) | **PASSED** |
| `test_05` | Unknown workflow ID (returns 404 Not Found) | **PASSED** |
| `test_06` | Workflow status retrieval (task counts, progress metrics) | **PASSED** |
| `test_07` | Plan retrieval (safe read-only DAG subtasks) | **PASSED** |
| `test_08` | Task retrieval (granular task status, attempts, evidence counts) | **PASSED** |
| `test_09` | Report retrieval before completion (returns 202 Accepted) | **PASSED** |
| `test_10` | Report retrieval after completion (returns full GroundedResearchReport) | **PASSED** |
| `test_11` | Partial report retrieval (returns report on PARTIALLY_COMPLETED) | **PASSED** |
| `test_12` | Workflow cooperative cancellation (POST /cancel -> 200) | **PASSED** |
| `test_13` | Repeated cancellation (idempotent, returns 200 without error) | **PASSED** |
| `test_14` | Workflow capacity exhaustion (capacity 50 -> returns 429) | **PASSED** |
| `test_15` | Idempotent workflow creation (same request_id returns existing wf) | **PASSED** |
| `test_16` | Workflow state isolation (distinct workflows do not bleed state) | **PASSED** |
| `test_17` | Correct SSE content type (text/event-stream) | **PASSED** |
| `test_18` | Workflow start event streamed | **PASSED** |
| `test_19` | Task start event streamed | **PASSED** |
| `test_20` | Task completion event streamed | **PASSED** |
| `test_21` | Evidence aggregation event streamed | **PASSED** |
| `test_22` | Synthesis event streamed | **PASSED** |
| `test_23` | Workflow completion event streamed | **PASSED** |
| `test_24` | Heartbeat behavior (idle comment format) | **PASSED** |
| `test_25` | Reconnection behavior / historical event replay | **PASSED** |
| `test_26` | Unknown workflow ID for SSE (returns 404) | **PASSED** |
| `test_27` | Client disconnect cleanup (listener unsubscribed cleanly) | **PASSED** |
| `test_28` | Client disconnect does not cancel active workflow | **PASSED** |
| `test_29` | No duplicate event delivery caused by repeated subscription | **PASSED** |
| `test_30` | Bounded event history within workflow state lifetime | **PASSED** |
| `test_31` | Concurrent workflow creation produces distinct valid workflows | **PASSED** |
| `test_32` | Concurrent status inspection returns consistent 200 responses | **PASSED** |
| `test_33` | Non-blocking execution (POST /workflows responds in <1s) | **PASSED** |
| `test_34` | Ownership enforcement and pseudonym isolation | **PASSED** |
| `test_35` | No cross-workflow event leakage | **PASSED** |
| `test_36` | Safe error responses without internal traceback leakage | **PASSED** |
| `test_37` | Worker and capacity limits governance (capacity = 50) | **PASSED** |
| `test_38` | Process restart limitation tested and documented | **PASSED** |

**Result:** **38 / 38 PASS** in 2.09s.

---

## 13. Full Regression Results
Regression execution across all Phase 6 test modules:
```
tests/test_orchestrator_planner.py     16 / 16 PASS  (1.71s)
tests/test_orchestrator_execution.py   25 / 25 PASS  (3.34s)
tests/test_orchestrator_aggregation.py 30 / 30 PASS  (1.71s)
tests/test_orchestrator_synthesis.py   35 / 35 PASS  (2.01s)
tests/test_orchestrator_api.py         38 / 38 PASS  (2.09s)
------------------------------------------------------------
Total Phase 6 Tests:                  144 / 144 PASS (3.96s)
```
Pass rate: **100%**. Zero regressions.

---

## 14. Database and Corpus Invariant Verification
Verification via `scratch/verify_invariants.py`:
- **SQLite Legal Knowledge Graph:**
  - Nodes: `2,575` (Expected: 2,575) -> **PASS**
  - Edges: `5,102` (Expected: 5,102) -> **PASS**
  - Provenance Records: `11,308` (Expected: 11,308) -> **PASS**
  - Temporal Records: `458` (Expected: 458) -> **PASS**
- **ChromaDB Vector Store:**
  - `ayurveda_legal_corpus`: `5,946` chunks (Expected: 5,946) -> **PASS**
  - `ayurveda_classical_formulary_corpus`: `7` monographs (Expected: 7) -> **PASS**

All data invariants preserved 100%.

---

## 15. Production Flag Verification
Inspected in `backend/app/core/config.py`:
- `HYBRID_PRODUCTION_ENABLED: bool = False` -> **Verified False**
- `HYBRID_CANARY_ENABLED: bool = False` -> **Verified False**
- `HYBRID_CANARY_PERCENTAGE: int = 0` -> **Verified 0**

---

## 16. Files Created and Modified

### Created Files
- `backend/app/api/v1/endpoints/orchestrator.py`: FastAPI router implementing all 7 orchestration endpoints and SSE generator.
- `backend/app/services/orchestration/workflow_coordinator.py`: Master service facade managing async background execution, idempotency, lifecycle dispatch, state inspection, cancellation, and event bus registration.
- `frontend/src/components/OrchestratorView.jsx`: React component providing query intake, progress bar, DAG visualizer cards, event timeline, report viewer, and session recovery.
- `frontend/src/components/OrchestratorView.css`: Dedicated CSS styling matching application design system.
- `tests/test_orchestrator_api.py`: 38-scenario integration test suite.
- `PHASE6_TASK_6_5_IMPLEMENTATION_REPORT.md`: This implementation report.

### Modified Files
- `backend/app/api/v1/router.py`: Registered `orchestrator.router` under prefix `/orchestrator`.
- `backend/app/services/orchestration/execution_events.py`: Added 4 new lifecycle event types (`EVIDENCE_AGGREGATION_STARTED`, `EVIDENCE_AGGREGATION_COMPLETED`, `SYNTHESIS_STARTED`, `SYNTHESIS_COMPLETED`).
- `backend/app/services/orchestration/workflow_state.py`: Added report and evidence package fields, accessors, and error summary tracking.
- `backend/app/schemas/orchestrator.py`: Added API request/response schemas (`CreateWorkflowRequest`, `CreateWorkflowResponse`, `WorkflowStatusResponse`, `TaskPlanResponse`, `TaskInspectionItem`, `CancelWorkflowResponse`).
- `backend/app/services/orchestration/query_understanding.py`: Robustness fix ensuring `jurisdiction` string-to-enum normalization.
- `backend/app/services/orchestration/__init__.py`: Re-exported `WorkflowCoordinator` and `get_workflow_coordinator`.
- `frontend/src/api.js`: Added 7 orchestration API client functions.
- `frontend/src/components/Header.jsx`: Added `🔄 Multi-Source Orchestrator` nav button.
- `frontend/src/App.jsx` & `frontend/src/App.css`: Rendered `OrchestratorView` and welcome screen card.
- `TODO.md`: Checked off Task 6.5 items.
- `CHANGELOG.md`: Documented Phase 6.5 deliverables.

---

## 17. Known Limitations
1. **In-Memory State Persistence:** Workflow states, execution histories, and cached reports are stored in memory via `WorkflowStateRegistry`. If the FastAPI server process restarts, active and completed workflows are cleared.
2. **Pseudonymous Ownership:** In the current prototype, multi-tenant user authentication is not implemented; workflows are isolated pseudonymously via unique random identifiers (`wf-...`).
3. **SSE Connection Limits:** Browsers limit simultaneous HTTP/1.1 connections to the same host (typically 6 connections). HTTP/2 or WebSocket upgrade is recommended for high-concurrency production deployments.

---

## 18. Recommendation for Task 6.6
With the backend API endpoints, SSE streaming pipeline, and initial React orchestration view operating reliably and passing 100% of tests, the project is ready to proceed to **Task 6.6 — React Web UI Research Orchestrator & DAG Visualizer Enhancement** (or **Task 6.7 — Comprehensive 15-Scenario Evaluation & Phase 6 Sign-Off**).

