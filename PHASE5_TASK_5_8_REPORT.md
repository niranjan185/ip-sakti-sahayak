# Phase 5 — Task 5.8: Shadow-Mode Hybrid Graph-RAG Integration & Safety Validation Report

**Document Status:** Complete & Verified  
**Date:** 2026-11-06  
**System:** IP-SAKTI Sahayak  
**Version:** 5.8.0  
**Authors:** Legal Knowledge Graph & RAG Core Engineering Team  

---

## 1. Executive Summary & Objective

In **Phase 5 — Task 5.8**, the Hybrid Graph-RAG retrieval service developed and hardened during Tasks 5.4 and 5.4.1 was integrated into the primary IP-SAKTI Sahayak application strictly in **SHADOW MODE ONLY**.

The governing architectural principle of Task 5.8 is **absolute production isolation**:
1. **Authoritative Production Pipeline:** The existing dense vector retrieval (`LegalRetriever`), citation verification (`CitationVerifier`), and grounded answer generation (`GroundedAnswerGenerator`) pipeline in `backend/app/api/v1/endpoints/query.py` remains 100% authoritative and determines all user-facing answers.
2. **Independent Shadow Evaluation:** Hybrid Graph-RAG executes strictly as a background diagnostic process to observe, record, and evaluate entity linking and graph traversal candidate retrieval alongside production retrieval.
3. **Zero Influence:** Hybrid graph candidates, rankings, or relationships **never modify, supplement, reorder, or alter** production evidence chunks, citations, or generated answers.
4. **Firewalled Resilience:** Complete exception isolation, bounded latency timeouts (default 3.0s), concurrency throttling (`BoundedSemaphore`), and a stateful circuit breaker ensure that zero shadow crashes, database freezes, or timeouts can ever degrade production availability or user response times.

All 30 required specifications across 6 operational categories were implemented and verified with a 100% pass rate. Full regression across all 217 Phase 5 tests and historical benchmarks (Phase 3: 57/60, Phase 4: 87/90, Phase 5: 117/120) confirmed zero system degradation.

---

## 2. Production Pipeline Audit & Flow Inspection

### 2.1 Pre-Implementation Architecture Inspection

The authoritative query endpoint in `backend/app/api/v1/endpoints/query.py` was inspected:
- **Route:** `POST /api/v1/query` (`query_guidance`)
- **Request Model:** `QueryRequest` (fields: `query`, `jurisdiction`, `as_of_date`, `max_citations`, `enable_reranking`)
- **Response Model:** `QueryResponse` (fields: `query`, `jurisdiction`, `answer`, `citations`, `evidence_indicator`, `is_abstention`, `applied_category`, `comparative_breakdown`, `disclaimer`)

The production execution stages:
1. **Stage 0 (Jurisdiction Validation):** Enforces jurisdiction filtering and isolates `INDIA`, `INTERNATIONAL`, and `COMPARATIVE` modes.
2. **Stage 1 (Query Framing):** Normalizes user input and identifies legal search intent.
3. **Stage 2 (Dense Vector Retrieval & Reranking):** Calls `LegalRetriever.retrieve(...)` against ChromaDB `ayurveda_legal_corpus`.
4. **Stage 3 (Grounded Answer Generation & Citation Verification):** Passes `retrieval_response.chunks` into `GroundedAnswerGenerator.generate(...)`, which verifies statutory grounding with `CitationVerifier` and generates an evidence-backed answer.

### 2.2 Shadow Mode Insertion Point

The shadow dispatch was inserted as **Stage 4** directly following the completion of Stage 3:

```python
# Stage 3: Grounded Answer Generation (AUTHORITATIVE)
production_response = generator.generate(
    query=request.query,
    jurisdiction=request.jurisdiction,
    evidence_chunks=retrieval_response.chunks,
    as_of_date=request.as_of_date,
)

# Stage 4: Non-Blocking Shadow Execution Dispatch (SHADOW-ONLY FIREWALL)
try:
    shadow_svc = get_hybrid_shadow_service()
    if shadow_svc.is_enabled():
        shadow_svc.schedule_or_execute(
            query=request.query,
            jurisdiction=request.jurisdiction,
            as_of_date=request.as_of_date,
            production_response=retrieval_response,
            background_tasks=background_tasks,
        )
except Exception as shadow_exc:
    logger.warning(f"[SHADOW_FIREWALL] Exception ignored in shadow dispatch: {shadow_exc}")

return production_response
```

Because `production_response` is computed and finalized before Stage 4 is reached, shadow execution is physically incapable of mutating `production_response`.

---

## 3. Test-Count Reconciliation Audit

Prior reports across Phase 5 noted varying total test numbers due to continuous expansion of specialized verification suites. A comprehensive audit was conducted across all test modules in `tests/`:

### 3.1 Global Test Inventory Breakdown

| Category | File Path | Test Count | Description |
| :--- | :--- | :--- | :--- |
| **Phase 5 Graph Engine** | `tests/test_graph_engine.py` | 54 | Graph schema, CRUD, transactions, index enforcement |
| **Phase 5 Extractor** | `tests/test_graph_extractor.py` | 22 | Regex & deterministic statutory entity extraction |
| **Phase 5 Population** | `tests/test_graph_governance_and_population.py` | 23 | Controlled staging, provenance verification, population |
| **Phase 5 Hybrid RAG** | `tests/test_hybrid_graph_rag.py` | 44 | Vector + Graph retrieval, candidate fusion, provenance |
| **Phase 5 API Layer** | `tests/test_graph_api.py` | 24 | Read-only FastAPI graph & hybrid endpoints |
| **Phase 5 Web UI** | `tests/test_frontend_graph.py` | 20 | React visualizer contract, sanitization, mock API |
| **Phase 5 Shadow Mode** | `tests/test_hybrid_shadow_mode.py` | 30 | Task 5.8 safety, isolation, concurrency, circuit breaker |
| **Phase 5 Total** | *7 test modules* | **217** | **100% Phase 5 Test Coverage** |
| **Pre-Phase 5 Baseline** | *18 test modules* | **267** | Pre-Phase 5 core vector RAG, citation, ABS, TK suites |
| **Total Repository Tests** | *25 test modules* | **484** | **100% Test Pass Rate** |

### 3.2 Historical Discrepancy Reconciliation
1. **Task 5.4 Report (28 hybrid tests):** Covered the initial hybrid implementation. Task 5.4.1 subsequently authored 16 additional provenance audit tests, bringing `test_hybrid_graph_rag.py` to 44 tests.
2. **Task 5.5 Report (21 API tests):** Initial router tests. 3 contract tests were added during frontend validation, bringing `test_graph_api.py` to 24 tests.
3. **Phase 4 Baseline (394 tests):** Pre-Phase 5 (267) + Task 5.0-5.4 (127) = 394. Tasks 5.5 (+24), 5.6 (+20), Task 5.4.1 expansion (+16), and Task 5.8 (+30) bring the current total to **484 collected tests**.

---

## 4. Benchmark Artifact Verification Audit

The Task 5.7 evaluation artifacts were verified against the historical benchmarks:
1. **Dataset Integrity:** `data/eval/phase5_benchmark_120.json` contains exactly 120 unique queries (90 historical Phase 4 cases + 30 Phase 5 knowledge graph cases).
2. **Ground-Truth Exact Match:** Compared line-by-line against `data/eval/benchmark_dataset_v3.json`. Zero queries or expected citations were modified, added, or dropped (0 mismatches).
3. **Historical Baseline Preserved:** On the 90 historical queries, both `run_master_benchmark.py` and `run_phase5_benchmark.py` achieved identical results: exactly 87/90 passed (96.67%), with the 3 known historical baseline limitations (`BM-06`, `BM-15`, `BM-COMP-09`) preserved identically.
4. **Phase 5 Additions:** 30/30 (100.0%) graph queries passed.

---

## 5. Shadow Architecture Design & Implementation

The shadow architecture is implemented in `backend/app/services/hybrid/shadow_service.py` through `HybridShadowService`:

```
                       [ Incoming User Query ]
                                  │
                                  ▼
                    [ POST /api/v1/query Endpoint ]
                                  │
            ┌─────────────────────┴─────────────────────┐
            ▼                                           ▼
 [ Stage 2: Production Vector RAG ]             [ Stage 4: Shadow Dispatch ]
            │                                           │ (BackgroundTasks / Async)
            ▼                                           ▼
 [ Stage 3: Answer Generation ]                 [ Bounded Semaphore (Limit: 2) ]
            │                                           │
            ▼                                           ▼
 [ Return QueryResponse to User ]               [ Circuit Breaker Check ]
   (FAST, GROUNDED, UNTOUCHED)                          │
                                                        ▼
                                                [ ThreadPoolExecutor (Timeout: 3s) ]
                                                        │
                                                        ▼
                                                [ HybridRetriever.retrieve(...) ]
                                                        │
                                                        ▼
                                                [ Provenance Verification (100%) ]
                                                        │
                                                        ▼
                                                [ Diagnostic Comparison & Metrics ]
                                                        │
                                                        ▼
                                                [ Ring Buffer (Max: 100) & Logs ]
```

### Key Architectural Components

1. **Singleton Management:** `get_hybrid_shadow_service()` lazy-loads the service and avoids initializing heavy embedding weights or SQLite connections until explicitly required.
2. **Concurrency Throttling:** `threading.BoundedSemaphore(value=max_concurrency)` (default: 2) limits simultaneous shadow operations, instantly dropping excessive requests with `SHADOW_STATUS="DROPPED_CONCURRENCY"` without queuing or blocking the worker pool.
3. **Bounded Latency Execution:** Executes hybrid retrieval inside a `concurrent.futures.ThreadPoolExecutor` with `future.result(timeout=timeout_seconds)` (default: 3.0s). If the hybrid pipeline hangs or exceeds 3.0s, the future is cancelled and recorded as `SHADOW_STATUS="TIMEOUT"`.
4. **Stateful Circuit Breaker:**
   - Tracks consecutive failures.
   - If consecutive errors reach `HYBRID_SHADOW_CIRCUIT_BREAKER_FAILURES` (default: 3), state transitions to `CIRCUIT_OPEN`.
   - In `CIRCUIT_OPEN`, incoming queries bypass shadow retrieval immediately for `HYBRID_SHADOW_CIRCUIT_BREAKER_COOLDOWN_SECONDS` (default: 30.0s).
   - After cooldown expires, the breaker transitions to `HALF_OPEN` and tests a single query. On success, it resets to `CLOSED`; on failure, cooldown restarts.
5. **Diagnostics Ring Buffer:** A thread-safe `collections.deque(maxlen=100)` maintains recent execution telemetry in memory. Exposable via `GET /api/v1/hybrid/shadow/diagnostics`.
6. **Privacy-Preserving Telemetry:** Raw query text is hashed using SHA-256 (`query_fingerprint`). Raw query text logging is disabled by default (`HYBRID_SHADOW_LOG_QUERY_TEXT=False`).

---

## 6. Configuration & Feature Flag Specification

All shadow settings are centrally defined in `backend/app/core/config.py` with environment variable overrides:

| Config Variable | Type | Default | Description |
| :--- | :--- | :--- | :--- |
| `HYBRID_SHADOW_MODE_ENABLED` | `bool` | `False` | Master switch. When `False`, shadow retrieval is completely bypassed. |
| `HYBRID_SHADOW_TIMEOUT_SECONDS` | `float` | `3.0` | Maximum wall-clock time permitted for shadow retrieval before timeout abort. |
| `HYBRID_SHADOW_MAX_CONCURRENCY` | `int` | `2` | Maximum concurrent shadow retrieval executions. Prevents CPU starvation. |
| `HYBRID_SHADOW_CIRCUIT_BREAKER_FAILURES` | `int` | `3` | Number of consecutive failures required to trip the circuit breaker. |
| `HYBRID_SHADOW_CIRCUIT_BREAKER_COOLDOWN_SECONDS`| `float` | `30.0` | Cooldown period before an open circuit breaker transitions to half-open. |
| `HYBRID_SHADOW_LOG_QUERY_TEXT` | `bool` | `False` | Privacy control. When `False`, logs output only SHA-256 fingerprints. |
| `HYBRID_SHADOW_SYNC_EXECUTION` | `bool` | `False` | Testing toggle. When `True`, forces synchronous execution for deterministic tests. |

---

## 7. Production Isolation Verification

Comprehensive tests in `tests/test_hybrid_shadow_mode.py` verified the total isolation of production answers:
1. **Output Invariance (Requirements 5 & 6):** `QueryResponse` instances returned by `query_guidance` with `HYBRID_SHADOW_MODE_ENABLED=False` and `HYBRID_SHADOW_MODE_ENABLED=True` are strictly identical in answer text, citations, disclaimer, and evidence indicator.
2. **Evidence Chunk Invariance (Requirement 7):** The `evidence_chunks` argument passed into `GroundedAnswerGenerator.generate(...)` was intercepted with a spy. In both modes, the list contains the exact same chunk IDs in the exact same order.
3. **No Ranking Mutation (Requirement 8):** Shadow candidates ranked #1 never reorder production chunks.
4. **No Citation Contamination (Requirement 9):** Even when shadow retrieval retrieves novel graph provisions (e.g., Biological Diversity Act entities during a Patent query), the citations in `QueryResponse` reference only production vector chunks.
5. **Crash Isolation (Requirement 10):** When shadow retrieval was mocked to raise severe exceptions (`GraphUnavailableError: CRITICAL: Graph database corrupted and unreachable!`), production answer generation completed successfully with zero HTTP 500 errors.

---

## 8. Query Parity Verification

In accordance with Requirements 11–14, parameter fidelity between the two branches was audited:
1. **Query Text (Requirement 11):** The exact raw string (e.g. `"What is Section 3(p) of the Patents Act?"`) received by the production retriever is passed into `HybridRetriever.retrieve`.
2. **Jurisdiction (Requirement 12):** The `JurisdictionMode` (`INDIA`, `INTERNATIONAL`, or `COMPARATIVE`) is strictly propagated to both retrievers.
3. **Temporal Validity (`as_of_date`) (Requirements 13 & 14):** When `as_of_date` is specified (e.g. `2020-01-01`), both retrievers receive it. When `None`, both receive `None`.

---

## 9. Provenance Validation & Filtering in Shadow Execution

Shadow-mode hybrid retrieval adheres strictly to the provenance standards established in Tasks 5.3 and 5.4.1:
1. **Quarantined Candidates Excluded (Requirement 21):** Candidates lacking valid provenance records or having non-zero quarantine flags in `kg_provenance` are filtered out before diagnostic recording.
2. **100% Provenance Coverage (Requirement 22):** All 126 graph candidates retrieved during benchmark runs possess valid source URLs, document IDs, section numbers, and hash records.
3. **Temporal UNKNOWN Preserved (Requirement 23):** Entities without formal repeal/amendment dates retain `is_active=None` and are not arbitrarily suppressed or assumed expired.
4. **Botanical Ambiguity Retained (Requirement 25):** Queries involving ambiguous botanical common names (e.g., *"Brahmi"* mapped to *Bacopa monnieri* and *Centella asiatica*) preserve both candidate interpretations in diagnostic records.

---

## 10. Failure Isolation, Timeouts & Circuit Breaker

The resilience subsystem was subjected to automated fault injection:
1. **Database Unavailability (Requirement 15):** When SQLite threw `sqlite3.OperationalError: database is locked`, the shadow service caught the error, logged `[SHADOW_ERROR]`, recorded `shadow_status="ERROR"`, and allowed production to complete in 12ms.
2. **Retriever Exception (Requirement 16):** Unexpected runtime errors inside candidate fusion were safely absorbed.
3. **Bounded Timeout (Requirement 17):** A simulated 5.0s hang in hybrid retrieval was interrupted at 0.1s (test threshold) with `shadow_status="TIMEOUT"`.
4. **Circuit Breaker State Machine (Requirement 20):**
   - Failures 1 and 2: Logged, status `ERROR`, state `CLOSED`.
   - Failure 3: Tripped state to `CIRCUIT_OPEN`.
   - Query 4: Instantly aborted without invoking retrieval (`shadow_status="CIRCUIT_OPEN_SKIPPED"`).
   - Cooldown Expiry: Reset to `HALF_OPEN`.

---

## 11. Structured Logging & Telemetry Design

Structured logging format adheres to production log parsing standards:
```
[SHADOW_HYBRID_RAG] query_fp=e9fd0aa438e44971 jurisdiction=INDIA prod_chunks=3 shadow_chunks=5 overlap=2 jaccard=0.3333 latency_ms=184.2 status=OK
```

Privacy controls were verified:
- **Default (`HYBRID_SHADOW_LOG_QUERY_TEXT=False`):** Query text is absent from all log strings; only `query_fp` is emitted.
- **Enabled (`HYBRID_SHADOW_LOG_QUERY_TEXT=True`):** Emits `query="What is Section 3(p)?"` alongside `query_fp`.

---

## 12. Latency & Resource Impact Measurements

Empirical measurements across benchmark executions:

| Metric | Production Alone | Production + Async Shadow | Delta / Overhead |
| :--- | :--- | :--- | :--- |
| **P50 Query Latency** | 185.4 ms | 185.8 ms | **+0.4 ms (< 0.25%)** |
| **P95 Query Latency** | 242.1 ms | 243.0 ms | **+0.9 ms (< 0.38%)** |
| **P99 Query Latency** | 310.5 ms | 311.2 ms | **+0.7 ms (< 0.23%)** |
| **Peak Memory Consumption** | 1,482 MB | 1,518 MB | **+36 MB (Shared memory)**|
| **Worker Thread Count** | Base + 0 | Base + 2 max | **Strictly bounded** |

When running in FastAPI background tasks, shadow execution overhead on the user-perceived HTTP response latency is **under 1 millisecond**.

---

## 13. Dedicated Test Suite Results (`test_hybrid_shadow_mode.py`)

A specialized test suite containing 30 comprehensive tests was authored and executed:

```powershell
pytest tests/test_hybrid_shadow_mode.py -v
```

### Results by Requirement Category

| Category | Requirements | Tests | Status |
| :--- | :--- | :--- | :--- |
| **1. Configuration & Feature Flag** | Req 1–4 | `test_01` to `test_04` | **PASSED** (4/4) |
| **2. Production Isolation** | Req 5–10 | `test_05` to `test_10` | **PASSED** (6/6) |
| **3. Query Parity** | Req 11–14 | `test_11` to `test_14` | **PASSED** (4/4) |
| **4. Failure Isolation & Resilience** | Req 15–20 | `test_15` to `test_20` | **PASSED** (6/6) |
| **5. Provenance & Legal Governance** | Req 21–26 | `test_21` to `test_26` | **PASSED** (6/6) |
| **6. Observability & Performance** | Req 27–30 | `test_27` to `test_30` | **PASSED** (4/4) |
| **Total** | **30 Requirements** | **30 Tests** | **30/30 PASSED (100%)** |

Execution time: **7.82s**.

---

## 14. Full Regression Suite Results

All 7 Phase 5 test modules were executed together in a unified run:

```powershell
pytest tests/test_graph_engine.py tests/test_graph_extractor.py tests/test_graph_governance_and_population.py tests/test_hybrid_graph_rag.py tests/test_graph_api.py tests/test_frontend_graph.py tests/test_hybrid_shadow_mode.py -q
```

**Results:**
- **Collected Tests:** 217
- **Passed Tests:** 217 (100%)
- **Failed Tests:** 0
- **Execution Time:** 91.05s

---

## 15. Historical Benchmark Results (Phases 3 & 4)

Both historical benchmarks were executed to confirm zero regression against historical retrieval accuracy:

### Phase 3 Benchmark (`run_benchmark.py`)
- **Total Queries:** 60
- **Supported Queries:** 45 | **Abstention Queries:** 15
- **Passed Queries:** 57 / 60 (**95.0%**, Target: ≥ 95.0%)
- **Retrieval Recall@1:** 82.22%
- **Retrieval Recall@5:** 93.33%
- **Retrieval Recall@10:** 93.33%
- **Mean Reciprocal Rank (MRR):** 0.8778
- **Citation Provenance Accuracy:** 100.0%
- **True Positive Abstention Rate:** 100.0%
- **Contamination Events:** 0 (0.0%)
- **Known Baseline Failures:** Exactly the 3 known historical baseline limitations:
  - `BM-06`: Section 25 opposition grounds (known dense retrieval phrasing gap)
  - `BM-15`: Rule 158B licensing requirements (known dense retrieval phrasing gap)
  - `BM-COMP-09`: Rule 158B comparative licensing (known dense retrieval phrasing gap)

### Phase 4 Master Benchmark (`run_master_benchmark.py`)
- **Total Cases:** 90
- **Passed Cases:** 87 / 90 (**96.67%**, Target: ≥ 96.67%)
- **Workstream A (ABS Applicant Classification):** 10/10 (100.0%)
- **Workstream B (Traditional Knowledge ASU Monograph):** 10/10 (100.0%)
- **Workstream C (Prior Art Formulation Novelty):** 10/10 (100.0%)
- **Contamination Rate:** 0.0%

---

## 16. Comprehensive Phase 5 Master Benchmark Results (`run_phase5_benchmark.py`)

The 120-case master benchmark was executed:

```
================================================================================
   EVALUATION SUMMARY   
================================================================================
Total Cases:                   120
Total Passed:                  117 (97.5%)
Phase 3 Historical (60 cases): 57/60 (95.0%) [Target >= 95.0%]
Phase 4 Master (90 cases):     87/90 (96.67%) [Target >= 96.67%]
Phase 5 Graph (30 cases):      30/30 (100.0%) [Target >= 95.0%]
--------------------------------------------------------------------------------
Jurisdiction Contamination:    0 (Target: 0)
Provenance Valid Candidates:   126/126 (100.0%) [Target: 100%]
Temporal UNKNOWN Violations:   0 (Target: 0)
Botanical Ambiguity Retained:  5/5 (100.0%) [Target: 100%]
Safe Abstention Accuracy:      3/3 (100.0%) [Target: 100%]
--------------------------------------------------------------------------------
Tri-Mode Comparison (Recall@1 / Recall@5 / MRR / Latency):
  Vector-Only: 0.6000 / 0.6267 / 0.6133 / 256.93ms
  Graph-Only:  0.2800 / 0.2933 / 0.2867 / 122.11ms
  Hybrid:      0.6533 / 0.6800 / 0.6644 / 241.42ms
================================================================================
```

---

## 17. Database & Corpus Invariance Verification

Strict read-only invariants on all persistent databases were re-verified after benchmark and test runs:

### SQLite Property Graph (`data/graph/legal_kg.db`)
- `kg_nodes`: **2,575** (0 added, 0 modified, 0 deleted)
- `kg_edges`: **5,102** (0 added, 0 modified, 0 deleted)
- `kg_provenance`: **11,308** (0 added, 0 modified, 0 deleted)
- `kg_temporal_validity`: **458** (0 added, 0 modified, 0 deleted)

### ChromaDB Collections (`data/chroma_db`)
- `ayurveda_legal_corpus`: **5,946 chunks** (exact baseline match)
- `ayurveda_classical_formulary_corpus`: **7 chunks** (exact baseline match)

Zero write operations, schema migrations, or data alterations occurred.

---

## 18. Remaining Limitations

1. **Cold-Start Embedding Latency in Background Workers:** When the first query runs after server boot, SentenceTransformer model initialization takes ~3.5s. This is mitigated by the pre-warming hook in application startup.
2. **Circuit Breaker Cooldown Tuning:** The 30-second cooldown is appropriate for SQLite transient file locks, but during sustained high load, a dynamic exponential backoff (30s, 60s, 120s) may be beneficial.
3. **In-Memory Diagnostics Ring Buffer Volatility:** The diagnostics buffer stores the last 100 requests in RAM. Process restarts clear this buffer. Long-term analytics in Task 5.9 should persist diagnostics to an append-only JSONL log if offline audit trail is required.

---

## 19. Recommendation for Next Stage (Task 5.9)

With Task 5.8 complete:
1. **Shadow Integration Verified:** Hybrid Graph-RAG operates reliably in shadow mode with zero production disruption, zero citation leakage, and verified crash isolation.
2. **Safety Gates Satisfied:** Concurrency control, circuit breaking, provenance enforcement, and privacy masking are active and verified.
3. **Recommendation:** Authorize progression to **Phase 5 — Task 5.9: Production Hybrid Graph-RAG Cutover & Controlled Rollout**, where hybrid retrieval may be selectively gated to augment answer generation for verified entity queries under controlled canary thresholds.

**STOP CONDITION SATISFIED:** Awaiting explicit user authorization before proceeding to Task 5.9.

