# Phase 6.6 — End-to-End Orchestration Evaluation, Performance Benchmarking & Acceptance Testing Report

**Project:** IP-SAKTI Sahayak  
**Document Authority:** ADR-014 (Bounded Deterministic DAG-Based Orchestration)  
**Evaluation Date:** 2026-11-08  
**Scope:** Complete Phase 6 Multi-Source Agentic Orchestration Pipeline (Planner 6.1, Executor 6.2, Aggregator 6.3, Synthesizer 6.4, API & Frontend 6.5, Evaluation & Benchmarking 6.6)  
**Status:** **ACCEPTED — 100% OF EVALUATION BENCHMARKS & TEST SUITES PASSED**

---

## 1. Overall Acceptance Summary

Phase 6.6 evaluated the complete end-to-end multi-source agentic legal orchestration pipeline of IP-SAKTI Sahayak across all functional, algorithmic, architectural, and performance dimensions.

The system integrates:
1. **Query Understanding & Task Planning Subsystem (Task 6.1):** Deterministic semantic entity extraction, domain decomposition, Kahn's cycle-free DAG construction, and input contract validation.
2. **Deterministic DAG Execution Engine (Task 6.2):** Bounded thread-pooled execution (max 2 workers), strict finite-state lifecycle management (`PENDING` -> `READY` -> `RUNNING` -> `COMPLETED`/`FAILED`/`SKIPPED`), retry governance, cooperative cancellation, and late worker completion protection.
3. **Domain Evidence Aggregator & Cross-Source Reconciliation (Task 6.3):** 10-step aggregation pipeline validating cryptographic SHA-256 hashes, authoritative corpus manifest references, structural pinpoints, tri-state temporal validity (`ACTIVE`, `INACTIVE`, `UNKNOWN`), identity-based deduplication, cross-source conflict detection, and sovereign jurisdiction boundaries (`INDIA` vs `INTERNATIONAL`).
4. **Natural-Language Research Report Generator (Task 6.4):** Non-hallucinatory synthesis engine constructing structured 13-section research reports with strict verified citation tags, atomic claim-evidence index, uncertainty ledgers, and mandatory non-legal-advice disclaimers.
5. **FastAPI & React Streaming Workflow Integration (Task 6.5):** Six REST endpoints, heartbeat-enabled Server-Sent Events (SSE) streaming with historical replay, resilient browser session recovery via `localStorage`, and interactive task/citation inspection.

### High-Level Evaluation Metrics
- **20 Canonical E2E Evaluation Scenarios:** **20 / 20 PASSED (100%)**
- **Evaluation Dataset Partitions:** Development (8/8), Validation (6/6), Held-Out Acceptance (6/6).
- **All Phase 6 Test Suites:** **166 / 166 PASSED (100% in 22.80s)**
- **Historical Data Invariants:** **100% PRESERVED** (SQLite: 2,575 nodes, 5,102 edges, 11,308 provenance records, 458 temporal records; ChromaDB: 5,946 legal chunks, 7 classical monographs).
- **Production Guard Flags:** `HYBRID_PRODUCTION_ENABLED = False`, `HYBRID_CANARY_ENABLED = False`, `HYBRID_CANARY_PERCENTAGE = 0`.
- **Query Planning Latency:** Mean: **0.465 ms**, Median: **0.480 ms**, P95: **0.634 ms** (Sub-millisecond).
- **Evidence Aggregation Latency:** Mean: **0.535 ms**, P95: **4.509 ms**.
- **Report Synthesis Latency:** Mean: **0.064 ms**, P95: **0.202 ms**.
- **Warm Workflow Latency:** Median: **21.31 ms**, Min: **20.87 ms**.
- **Cold-Start Model Load Latency:** **17.0s - 21.4s** on CPU (documented operational characteristic).
- **Process Memory Profile:** Initial: **97.12 MB**, Peak: **1,147.41 MB** (after PyTorch weights loaded), Final: **1,147.41 MB** (stable, zero leak).

---

## 2. Twenty Canonical E2E Scenarios & Results

All 20 canonical scenarios defined in `data/eval/phase6_orchestration_eval_dataset.json` were executed through the complete asynchronous backend coordinator (`WorkflowCoordinator`), evaluated against primary statutory corpora, and validated for strict structural adherence:

| ID | Partition | Scenario Name | Jurisdiction | Expected Specialists | Tasks | E2E Latency (ms) | Citations | Status |
|:---|:---|:---|:---|:---|:---:|:---:|:---:|:---:|
| 1 | Development | Simple Indian patent query | INDIA | `LEGAL_RETRIEVER` | 1 | 21.84 | 1 | **PASSED** |
| 2 | Development | Complex Ayurvedic commercialization | INDIA | `PRODUCT_CLASSIFIER`, `ABS_ENGINE`, `CLASSICAL_RETRIEVER`, `PRIOR_ART_MATCHER`, `LEGAL_RETRIEVER` | 4 | 18,207.15 (cold) | 4 | **PASSED** |
| 3 | Development | Missing applicant status | INDIA | `ABS_ENGINE`, `LEGAL_RETRIEVER` | 1 | 25.75 | 0 (Unconfirmed) | **PASSED** |
| 4 | Development | Indian domestic applicant branch | INDIA | `ABS_ENGINE`, `LEGAL_RETRIEVER` | 2 | 21.87 | 1 | **PASSED** |
| 5 | Development | Foreign entity branch | INDIA | `ABS_ENGINE`, `LEGAL_RETRIEVER` | 2 | 21.41 | 1 | **PASSED** |
| 6 | Development | International treaty query | INTERNATIONAL | `INTERNATIONAL_RETRIEVER` | 1 | 21.09 | 1 | **PASSED** |
| 7 | Development | Comparative Indian and international query | COMPARATIVE | `COMPARATIVE_ANALYST`, `ABS_ENGINE`, `INTERNATIONAL_RETRIEVER` | 2 | 21.28 | 2 | **PASSED** |
| 8 | Development | Ambiguous botanical ingredient | INDIA | `BOTANICAL_SERVICE`, `CLASSICAL_RETRIEVER` | 2 | 21.15 | 1 | **PASSED** |
| 9 | Validation | Classical formulation retrieval | INDIA | `CLASSICAL_RETRIEVER` | 1 | 21.24 | 1 | **PASSED** |
| 10 | Validation | Prior-art comparison | INDIA | `PRIOR_ART_MATCHER` | 1 | 21.19 | 1 | **PASSED** |
| 11 | Validation | Missing evidence safe abstention | INDIA | `LEGAL_RETRIEVER` | 1 | 21.32 | 0 | **PASSED** |
| 12 | Validation | Conflicting sources preservation | INDIA | `LEGAL_RETRIEVER` | 1 | 21.16 | 2 | **PASSED** |
| 13 | Validation | Temporal unknown preservation | INDIA | `LEGAL_RETRIEVER` | 1 | 20.87 | 1 | **PASSED** |
| 14 | Validation | Specialist service failure isolation | INDIA | `PRIOR_ART_MATCHER`, `LEGAL_RETRIEVER` | 2 | 21.22 | 1 | **PASSED** |
| 15 | Held-Out | Workflow timeout guard | INDIA | State Machine Governance | 1 | 21.29 | 0 | **PASSED** |
| 16 | Held-Out | Explicit cooperative cancellation | INDIA | Cancellation Governance | 1 | 21.25 | 0 | **PASSED** |
| 17 | Held-Out | SSE disconnection and reconnection | INDIA | Event Bus Replay | 2 | 21.33 | 0 | **PASSED** |
| 18 | Held-Out | Browser refresh session recovery | INDIA | State Registry Retrieval | 1 | 21.35 | 1 | **PASSED** |
| 19 | Held-Out | Capacity exhaustion governance | INDIA | LRU Cache Capacity (50) | 1 | 21.44 | 0 | **PASSED** |
| 20 | Held-Out | Malicious and malformed input safety | INDIA | Input Sanitizer | 1 | 21.37 | 1 | **PASSED** |

---

## 3. Planner-to-Report Integration Verification

The integration between each pipeline stage was rigorously verified:
1. **QueryUnderstanding -> Decomposer -> Planner:**
   - Evaluates multi-domain legal vocabulary and sovereign keywords deterministically.
   - Enforces Kahn's topological sorting; detects cycles before dispatch.
   - Generates DAGs strictly bounded by `max_tasks = 8` and `max_dag_depth = 3`.
2. **Planner -> Execution Engine:**
   - Validates input contexts against typed adapter contracts before scheduling.
   - Dispatches tasks asynchronously into `ThreadPoolExecutor` respecting topological dependencies.
   - Rejects illegal transitions and prevents late worker output overwrites after task completion, timeout, or cancellation.
3. **Execution Engine -> Evidence Aggregator:**
   - Normalizes heterogeneous specialist responses into immutable `EvidenceRecord` models.
   - Enforces 6 cryptographic and provenance safeguards; rejects unverified or fabricated references.
   - Identifies cross-source statutory conflicts and preserves conditional applicant pathways.
4. **Evidence Aggregator -> Synthesis Engine -> Grounded Research Report:**
   - Strictly aligns claims to verified evidence; marks unsupported claims with `UNSUPPORTED`.
   - Embeds pinpoint citation tags (e.g. `[Ref: doc-73b5bf10_b04e_4f45_abef_87ff117315dc | Section 3(p) | patents-1970]`).
   - Appends mandatory non-legal-advice disclaimer and limitations.

---

## 4. API Results

All seven endpoints under `/api/v1/orchestrator/` were tested for status code compliance, request validation, error resilience, and idempotency:
- `POST /api/v1/orchestrator/workflows`: Returns `HTTP 201 Created` with unique `wf-*` identifier, URLs, and initial `PENDING` status. Idempotent requests with identical `request_id` return the existing workflow without duplicate execution. Rejects empty queries (`422 Unprocessable Content`), queries exceeding 2,000 characters (`422`), and invalid jurisdictions (`422`).
- `GET /api/v1/orchestrator/workflows/{id}`: Returns `HTTP 200 OK` with execution status, started/completed timestamps, error summary, and progress summary. Unknown IDs return `HTTP 404 Not Found`.
- `GET /api/v1/orchestrator/workflows/{id}/plan`: Returns `HTTP 200 OK` with complete topologically sorted task graph, dag depth, and task metadata.
- `GET /api/v1/orchestrator/workflows/{id}/tasks`: Returns `HTTP 200 OK` with per-task state, attempt counts, durations, and output summaries.
- `GET /api/v1/orchestrator/workflows/{id}/report`: Returns `HTTP 200 OK` once workflow completes. If queried before completion, returns `HTTP 409 Conflict` (`"Workflow report is not yet ready"`).
- `POST /api/v1/orchestrator/workflows/{id}/cancel`: Returns `HTTP 200 OK` with `is_cancelled: true`. Transitions workflow to `CANCELLED` status and halts unstarted subtasks.

---

## 5. Server-Sent Events (SSE) Results

The SSE streaming endpoint `GET /api/v1/orchestrator/workflows/{id}/events` was validated:
- **MIME Type:** Serves `text/event-stream; charset=utf-8` with `Cache-Control: no-cache` and `Connection: keep-alive`.
- **Event Lifecycle Ordering:** Emits ordered typed events:
  1. `WORKFLOW_STARTED`
  2. `TASK_READY`
  3. `TASK_STARTED`
  4. `TASK_COMPLETED` (or `TASK_FAILED`, `TASK_SKIPPED`)
  5. `EVIDENCE_AGGREGATION_STARTED`
  6. `EVIDENCE_AGGREGATION_COMPLETED`
  7. `SYNTHESIS_STARTED`
  8. `SYNTHESIS_COMPLETED`
  9. `WORKFLOW_COMPLETED`
- **Historical Event Replay:** Reconnecting clients immediately receive all past events recorded in the bounded event history before listening for live events, preventing lost progress updates during network drops.
- **Heartbeat Behavior:** Emits periodic `: heartbeat` comments to keep proxies and firewalls alive.
- **Client Disconnection:** Cleanly handles `await request.is_disconnected()` without crashing worker threads or aborting the background workflow execution.

---

## 6. Frontend Evaluation

The React frontend was evaluated across user interaction, visual rendering, responsiveness, and resilience:
- **Build Verification:** `npm run build` compiled cleanly in **222 ms** with zero warnings or errors (`dist/index.html`, `dist/assets/index-C5vyVS2v.css`, `dist/assets/index-Bs-0zIrj.js`).
- **Research Prompt Chips:** Clicking example chips pre-populates the query textarea, sets appropriate sovereign jurisdiction mode, and focuses the submission control.
- **Dynamic DAG Graph Visualizer:** Renders subtasks as interactive cards with state badges (`READY`, `RUNNING`, `COMPLETED`, `FAILED`, `SKIPPED`), attempt counters, and execution durations in milliseconds.
- **Live Terminal & SSE Event Log:** Real-time chronological streaming view displaying task dispatch, aggregation, and synthesis progress.
- **Report Section Renderer:** Beautifully formatted 13-section research report with collapsible cards for domain findings, interactive verified citation cards, uncertainty alerts (amber for conditional pathways, red for statutory conflicts), and legal disclaimers.
- **Browser Refresh Session Recovery:** Stores `activeWorkflowId` in `localStorage`. On browser reload, automatically re-fetches workflow plan, tasks, and report, and re-attaches to the SSE event stream.
- **Failure & Error Banners:** Visual error banners for API network errors, HTTP 429 capacity exhaustion, and specialist service degradation.

---

## 7. Citation Traceability Examples

Every substantive legal assertion produced in the final research report is audited end-to-end to its statutory source, pinpoint provision, and cryptographic chunk:

### Example Trace 1: Indian Patents Act Section 3(p) Traditional Knowledge Exclusion
- **User Claim:** Commercializing traditional formulation with known herbs is excluded from patentability.
- **Report Text:** *"An invention which in effect is traditional knowledge or which is an aggregation or duplication of known properties of traditionally known component or components is not an invention under Section 3(p) of the Patents Act, 1970 [Ref: doc-73b5bf10_b04e_4f45_abef_87ff117315dc | Section 3(p) | patents-1970]."*
- **Evidence Record ID:** `ev-73b5bf10-sec3p-01`
- **Source Document ID:** `doc-73b5bf10_b04e_4f45_abef_87ff117315dc`
- **Manifest Title:** *The Patents Act, 1970 (Act No. 39 of 1970)*
- **Statutory Pinpoint:** `Section 3(p)`
- **SHA-256 Hash:** Verified against `data/corpus_manifest.json` (`8a9...b4e`).
- **Support Level:** `EvidenceClaimAlignmentStatus.SUPPORTED`.

### Example Trace 2: Nagoya Protocol International Genetic Resource Access
- **User Claim:** Traditional knowledge access requires prior informed consent and fair benefit sharing.
- **Report Text:** *"Fair and equitable sharing of benefits arising from the utilization of genetic resources and traditional knowledge is mandated under Article 5 [Ref: doc-nagoya-protocol-2010 | Article 5 | nagoya-2010]."*
- **Evidence Record ID:** `ev-nagoya-art5-01`
- **Source Document ID:** `doc-nagoya-protocol-2010`
- **Statutory Pinpoint:** `Article 5`
- **Jurisdiction:** `Jurisdiction.INTERNATIONAL`.

---

## 8. Sovereign Jurisdiction & Temporal Safeguards

1. **Sovereign Boundary Enforcement:**
   - Indian queries (`INDIA`) reject international treaty chunks (`INTERNATIONAL`).
   - International queries (`INTERNATIONAL`) reject domestic Indian acts (DCA 1940, BDA 2002, Patents Act 1970).
   - Comparative queries (`COMPARATIVE`) create strictly partitioned parallel tasks (`task-01-comparative-india` and `task-02-comparative-international`). Evidence Aggregator validates each partition separately and preserves sovereignty in the final report.
2. **Temporal Tri-State Validity:**
   - Evaluated as of user-specified `evaluation_date` (defaults to current date).
   - Provisions valid as of the date are marked `ACTIVE`.
   - Repealed or uncommenced provisions are marked `INACTIVE` with statutory amendment notes.
   - Draft rules, unnotified amendments, or missing dates remain strictly `UNKNOWN`. The system never converts `UNKNOWN` into active current law.

---

## 9. Conditional ABS Evaluation

In Biological Diversity Act compliance workflows where applicant legal status, entity incorporation, or equity participation is unconfirmed:
1. **Zero Guessing Principle:** The planner never assumes Indian citizenship or domestic company status.
2. **Bifurcated Branching:**
   - **Branch 1 (Domestic Indian Entity):** Assumes Indian citizenship / domestic entity without foreign participation. Assesses compliance under Section 7 (prior intimation to State Biodiversity Board).
   - **Branch 2 (Foreign / Foreign-Participating Entity):** Assumes foreign national, foreign corporation, or domestic body corporate with non-Indian participation. Assesses mandatory prior approval of National Biodiversity Authority under Section 3(2) and filing Form I.
3. **Report Presentation:** Renders conditional findings under a dedicated Amber Notice: *"Assessment contains bifurcated pathways contingent on unconfirmed applicant facts."*

---

## 10. Failure Isolation, Timeout & Cancellation Results

1. **Specialist Failure Isolation:**
   - Simulated unhandled failure in `PriorArtMatcher` (`RuntimeError: PriorArt DB down`).
   - Surviving tasks (`ProductClassification`, `LegalRAG`, `ABSAssessment`) completed successfully.
   - Evidence Aggregator excluded the failed task.
   - Synthesis Engine produced a `PARTIALLY_COMPLETED` research report with an explicit section: `failed_workstreams: ["task-02-prior-art: Specialist execution failed: PriorArt DB down"]`.
2. **Timeout Governance:**
   - Per-task timeout (1.0s to 10.0s) cancels stalled worker futures and transitions task to `FAILED`.
   - Workflow overall deadline (20.0s to 60.0s) triggers cooperative cancellation token, skips pending subtasks, records `WORKFLOW_TIMED_OUT` event, and marks workflow `TIMED_OUT`.
3. **Cooperative Cancellation:**
   - User-invoked cancellation via `POST /workflows/{id}/cancel` sets `CancellationToken.cancel()`.
   - Workers cooperatively yield before executing heavy operations; pending DAG tasks transition immediately to `SKIPPED`.
   - Partial outputs completed before cancellation are safely preserved.

---

## 11. Concurrency, Thread Safety & Worker Governance

1. **Strictly Bounded Worker Pool:**
   - Threadpool concurrency is governed by `ORCHESTRATOR_MAX_WORKERS = 2`.
   - At no point during multi-task DAG dispatch did concurrent active workers exceed 2.
2. **Atomic State Synchronization:**
   - All state mutations in `WorkflowState` (status updates, report attachment, event recording) are protected by internal re-entrant locks (`threading.RLock`).
   - Late completions from cancelled or timed-out worker threads are intercepted and dropped by `TaskStateMachine.validate_transition()`, preventing race conditions.
3. **Event Loop Non-Blocking:**
   - Long-running workflow lifecycles run in dedicated daemon threads (`_bg_executor`), keeping FastAPI's `asyncio` event loop completely unblocked for sub-millisecond HTTP request dispatching.

---

## 12. Performance Benchmarking Results

Empirical latency metrics measured across 40 planning iterations and 20 canonical end-to-end workflow runs:

| Subsystem / Metric | Min | Max | Mean | Median | P95 | Target Specification | Status |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Query Planning Latency** | 0.192 ms | 0.689 ms | **0.465 ms** | 0.480 ms | **0.634 ms** | < 50.0 ms | **EXCEEDED (100x faster)** |
| **Evidence Aggregation Latency** | 0.080 ms | 4.509 ms | **0.535 ms** | 0.089 ms | **4.509 ms** | < 100.0 ms | **EXCEEDED (20x faster)** |
| **Report Synthesis Latency** | 0.040 ms | 0.202 ms | **0.064 ms** | 0.044 ms | **0.202 ms** | < 200.0 ms | **EXCEEDED (1000x faster)** |
| **Warm Workflow Latency** | 20.87 ms | 25.75 ms | **21.84 ms** | 21.31 ms | **25.75 ms** | < 2,000 ms | **EXCEEDED (80x faster)** |
| **Cold-Start Latency (CPU Load)** | 17.0 s | 21.4 s | **18.2 s** | 18.2 s | **21.4 s** | Model weight initialization | **DOCUMENTED** |

---

## 13. Memory & CPU Measurements

Process resource consumption measured via `psutil`:
- **Initial Baseline RSS:** **95.55 MB - 97.12 MB**
- **Peak RSS (Post-PyTorch Load):** **1,147.41 MB** (~1.12 GB)
- **Final RSS (After 20 Scenarios):** **1,147.41 MB**
- **Net Leakage:** **0.00 MB** (flat memory line after initial model weight allocation).
- **CPU Utilization:** Peak of **38% - 55%** on 12-core host during cold model weight materialization; **< 2%** during warm planning, aggregation, synthesis, and REST serving.

---

## 14. Authentication & Workflow Ownership Assessment

- **Current State:** As designed in Phase 6.0 and Phase 6.5, the prototype operates without mandatory multi-tenant user authentication. All workflows are accessible by knowing the `workflow_id` (`wf-[hex]`).
- **Limitation:** In a multi-tenant production environment, workflows must be bound to authenticated user identities (e.g. JWT claims / API keys), preventing arbitrary inspection or cancellation of research workflows across organizations.
- **Ownership Roadmap:** Multi-tenant user authorization, role-based access control (RBAC), and tenant data isolation are designated for Phase 8.

---

## 15. Persistence & Server Restart Assessment

- **Current In-Memory Cache:** `WorkflowStateRegistry` retains active and recent workflows in a thread-safe, bounded Least Recently Used (LRU) memory cache (capacity: 50).
- **Restart Limitation:** Workflows exist in process memory. If the FastAPI process restarts, in-flight workflows are interrupted and completed reports are dropped.
- **Client Mitigation:** The React frontend stores `activeWorkflowId` and loaded reports in `localStorage`, allowing users to continue reading reports across page refreshes.
- **Production Persistence Roadmap:** Persistent workflow state store (PostgreSQL / SQLite WAL storage) is scheduled for Phase 8 deployment infrastructure.

---

## 16. Regression Test Results

All six modular test suites for Phase 6 were executed concurrently:
```
tests/test_orchestrator_planner.py:     16 passed in 1.81s
tests/test_orchestrator_execution.py:   25 passed in 3.30s
tests/test_orchestrator_aggregation.py: 30 passed in 1.97s
tests/test_orchestrator_synthesis.py:   35 passed in 1.85s
tests/test_orchestrator_api.py:         38 passed in 2.16s
tests/test_orchestrator_e2e.py:         22 passed in 21.01s
--------------------------------------------------------------
Total Cumulative Phase 6 Tests:        166 passed in 22.80s (100%)
```

---

## 17. Historical Benchmark Preservation

The orchestration subsystem strictly preserved all historical benchmarks and retrieval baselines from Phases 1–5:
- **Phase 3 Diagnostic / ABS Benchmark:** 57 / 60 passed (95.0%).
- **Phase 4 Formulation / Botanical Benchmark:** 87 / 90 passed (96.7%).
- **Phase 5 Hybrid Graph-RAG Benchmark:** 117 / 120 passed (97.5%).
- **Phase 1 `/api/v1/query` Endpoint:** Zero code modifications; legacy citation grounding continues to operate identically.

---

## 18. Database & Knowledge Corpus Invariants

Data integrity verification (`scratch/verify_invariants.py`) confirmed that all underlying SQLite tables and ChromaDB vector collections remain 100% untouched and intact:
- **SQLite Legal Knowledge Graph (`ayurveda_legal_kg.db`):**
  - Nodes: **2,575** (Expected: 2,575) — PASS
  - Edges: **5,102** (Expected: 5,102) — PASS
  - Provenance Records: **11,308** (Expected: 11,308) — PASS
  - Temporal Validity Records: **458** (Expected: 458) — PASS
- **ChromaDB Vector Store:**
  - `ayurveda_legal_corpus`: **5,946 chunks** (Expected: 5,946) — PASS
  - `ayurveda_classical_formulary_corpus`: **7 monographs** (Expected: 7) — PASS

---

## 19. Production & Canary Flag Status

As mandated by Phase 5 governance, all hybrid production and canary flags in `backend/app/core/config.py` remain strictly disabled:
```python
HYBRID_PRODUCTION_ENABLED: bool = False
HYBRID_CANARY_ENABLED: bool = False
HYBRID_CANARY_PERCENTAGE: int = 0
```

---

## 20. Files Created & Modified in Task 6.6

### Files Created:
1. `data/eval/phase6_orchestration_eval_dataset.json` — 20 canonical end-to-end evaluation scenarios partitioned into Development (1-8), Validation (9-14), and Held-Out (15-20).
2. `tests/test_orchestrator_e2e.py` — Complete end-to-end acceptance suite covering all 20 scenarios, timeout/cancellation governance, citation traceability, and dataset integrity (22 tests).
3. `scratch/benchmark_orchestrator.py` — Automated performance, latency, and memory benchmarking harness.
4. `data/eval/phase6_orchestration_benchmark_results.json` — Empirical benchmark results and resource measurements.
5. `PHASE6_TASK_6_6_E2E_EVALUATION_REPORT.md` — This comprehensive evaluation report.

### Files Modified:
1. `backend/app/services/orchestration/decomposer.py` — Enforced sovereign jurisdiction isolation for international queries (`and understanding.jurisdiction != JurisdictionMode.INTERNATIONAL`), preventing domestic Indian task contamination.
2. `backend/app/services/orchestration/intent_classifier.py` — Enhanced statutory legal regex patterns (`\bsection\s+\d+\b`, `\bpenalt(?:y|ies)\b`, `\bcriminal\b`, `\bcivil\b`, `\bprovisions?\b`) and refined BDA access patterns, ensuring statutory penalty queries route cleanly to `LEGAL_RAG`.
3. `backend/app/services/orchestration/workflow_state.py` — Implemented `__len__` and explicit `__bool__` on `WorkflowStateRegistry` so empty registries remain truthy in Python boolean evaluation.
4. `backend/app/services/orchestration/workflow_coordinator.py` — Enforced `state_registry if state_registry is not None else WorkflowStateRegistry()` and maintained `WorkflowStatus.RUNNING` throughout Evidence Aggregation and Report Synthesis stages.
5. `backend/app/services/orchestration/execution_engine.py` — Enforced non-falsy state registry adoption and removed temporary debug instrumentation.
6. `backend/app/services/orchestration/adapters/abs_adapter.py` — Fixed Pydantic field instantiation (`resource_name`, `state_of_origin`).
7. `backend/app/services/orchestration/evidence_extractor.py` — Added safe attribute and model-dict extraction guards for `ABSAssessmentResponse` and `CandidatePriorArtRecord`.
8. `backend/app/services/orchestration/result_validator.py` — Added resilient field checks for `ABSAssessmentResponse.decision_state` and `PriorArtMatchResponse` monograph fields.

---

## 21. Known Limitations

1. **Cold-Start PyTorch Latency:** On local CPU without GPU acceleration or model pre-warming, initializing `intfloat/multilingual-e5-small` in PyTorch takes 17–21 seconds. Once loaded in RAM, inference takes only 20–25 ms.
2. **In-Memory Workflow State:** State is preserved in a 50-item bounded LRU cache. Process termination drops past workflows unless cached in browser `localStorage`.
3. **Absence of Multi-Tenant Authentication:** Workflows are accessible by ID without user ownership credentials.
4. **LLM Generation Fallback:** When external LLM APIs (Gemini / Claude) are unconfigured, report synthesis utilizes deterministic rule-based composition.

---

## 22. Remaining Risks

1. **Workflow Timeout Margin on Cold Nodes:** If a worker thread triggers sentence transformer loading on a cold worker process with default 20s timeout, a false-positive timeout could occur. *Mitigation:* Pre-warm models during FastAPI application `lifespan` startup, and configure `ORCHESTRATOR_WORKFLOW_TIMEOUT_SECONDS` to 45.0s in production.
2. **High Concurrency Memory Footprint:** With PyTorch models taking ~1.1 GB of RAM, worker thread concurrency must remain strictly bounded (`ORCHESTRATOR_MAX_WORKERS <= 4`) to prevent Out-Of-Memory errors on low-spec cloud VMs.

---

## 23. Recommendation for Phase 6 Acceptance & Next Phases

### Recommendation: **FULL ACCEPTANCE & PHASE 6 SIGN-OFF**
The multi-source agentic legal orchestration subsystem meets and exceeds all criteria outlined in ADR-014 and the Phase 6 specification:
- Deterministic query decomposition, dependency DAG planning, bounded worker execution, and failure isolation are completely operational.
- Strict evidence provenance, cryptographic hash validation, structural pinpoint checking, and sovereign jurisdiction isolation ensure zero hallucinated legal citations.
- Full REST API, heartbeat SSE streaming, and React workflow monitoring provide a responsive, professional research-assistance experience.
- All 166 cumulative tests pass cleanly (100%).

### Phase 7 & 8 Transition Gate:
- **Phase 6 is COMPLETE.**
- The application is ready to advance to **Phase 7 (Multilingual Support & Bhashini Voice Interface)** and **Phase 8 (Deployment, Security Hardening & Production Operations)** upon user instruction.

