# Phase 8.1 Implementation Report: SQLite-Backed Workflow & Event Persistence

**Project:** IP-SAKTI Sahayak  
**Phase:** 8.1 — SQLite-Backed Workflow & Event Persistence  
**Date:** 2026-11-08  
**Architectural Authority:** ADR-015 (Approved SQLite WAL Embedded Architecture), Phase 8.0 Architecture & Roadmap  
**Status:** Completed & Validated (186/186 Tests Passing, 0 Regressions)

---

## 1. Executive Summary

In Phase 8.1, the volatile in-memory state and event storage of the multi-source orchestration subsystem was replaced with durable SQLite-backed persistence (`data/orchestration/workflows.db`), strictly adhering to **ADR-015**.

Prior to Phase 8.1, workflow executions, task lifecycle records, execution events, and synthesized research reports resided solely in Python memory (`WorkflowStateRegistry._store`). A backend process restart, crash, or deployment resulted in total state loss, 404 errors on browser page reloads, and broken Server-Sent Events (SSE) connections.

With Phase 8.1 completed:
- Every workflow lifecycle transition, task execution record, execution event, and final grounded research report is persisted transactionally to SQLite in WAL mode.
- SSE streams support durable replay via standard `Last-Event-ID` headers or `last_event_id` query parameters, ensuring uninterrupted real-time streaming across network reconnections.
- Interrupted `RUNNING` workflows are automatically detected and transitioned safely to `FAILED` with explicit diagnostic summaries upon backend startup.
- Multi-day workflow retention is governed by a 7-day TTL pruning mechanism that safely removes expired terminal workflows while strictly protecting active jobs.
- The entire persistence subsystem operates with zero external service dependencies (no Redis, Postgres, Celery, or Kafka), preserving the single-node 8 GB RAM laptop deployment envelope.

---

## 2. Architectural Compliance (ADR-015)

The implementation strictly satisfies all constraints established in ADR-015:

| Architecture Requirement | ADR-015 Specification | Actual Implementation Status |
| :--- | :--- | :--- |
| **Engine** | Embedded SQLite 3 (`data/orchestration/workflows.db`) | Implemented via standard Python `sqlite3` driver. |
| **Concurrency Mode** | Write-Ahead Logging (`PRAGMA journal_mode = WAL;`) | Initialized on every connection; concurrent readers do not block writers. |
| **Lock Handling** | 5,000 ms busy timeout (`PRAGMA busy_timeout = 5000;`) | Configured via `ORCHESTRATION_BUSY_TIMEOUT_MS = 5000` with exponential backoff. |
| **Data Integrity** | Strict Foreign Keys (`PRAGMA foreign_keys = ON;`) | Enforced on every connection; cascading deletes on workflow pruning. |
| **Read Caching** | LRU in-memory read cache (bounded at 50 workflows) | Maintained in `WorkflowStateRegistry` with write-through updates. |
| **Broker/Daemon Footprint**| Zero external services (no Redis/Kafka/Celery) | Fully verified; zero daemons, zero external ports bound. |
| **Memory Envelope** | Fits comfortably on 8 GB RAM laptop | Resident memory delta is +1.35 MB; total memory footprint is < 85 MB. |

---

## 3. Database Schema & Migration Architecture

Schema migrations are managed programmatically by `MigrationManager` in `backend/app/services/orchestration/persistence.py`. Migration versioning is tracked in the `schema_migrations` table.

### 3.1 Relational Schema

```sql
-- Schema Migration Ledger
CREATE TABLE IF NOT EXISTS schema_migrations (
    version INTEGER PRIMARY KEY,
    description TEXT NOT NULL,
    applied_at TEXT NOT NULL
);

-- Core Workflow Lifecycle Table
CREATE TABLE IF NOT EXISTS workflows (
    workflow_id TEXT PRIMARY KEY,
    request_id TEXT,
    owner_id TEXT NOT NULL,
    status TEXT NOT NULL,
    query_text TEXT NOT NULL,
    jurisdiction TEXT NOT NULL,
    total_tasks INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    started_at TEXT,
    completed_at TEXT,
    error_summary TEXT,
    plan_json TEXT NOT NULL,
    report_json TEXT,
    expires_at TEXT,
    version INTEGER NOT NULL DEFAULT 1
);

-- Specialist Task Execution States
CREATE TABLE IF NOT EXISTS workflow_tasks (
    workflow_id TEXT NOT NULL,
    task_id TEXT NOT NULL,
    task_type TEXT NOT NULL,
    specialist TEXT NOT NULL,
    status TEXT NOT NULL,
    dependencies_json TEXT NOT NULL DEFAULT '[]',
    execution_order INTEGER NOT NULL DEFAULT 0,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    execution_duration_ms REAL NOT NULL DEFAULT 0.0,
    result_json TEXT,
    evidence_count INTEGER NOT NULL DEFAULT 0,
    failure_reason TEXT,
    started_at TEXT,
    completed_at TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (workflow_id, task_id),
    FOREIGN KEY (workflow_id) REFERENCES workflows(workflow_id) ON DELETE CASCADE
);

-- Durable Execution Event Journal
CREATE TABLE IF NOT EXISTS workflow_events (
    event_seq INTEGER PRIMARY KEY AUTOINCREMENT,
    workflow_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    task_id TEXT,
    previous_state TEXT,
    new_state TEXT,
    attempt_number INTEGER,
    payload_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    FOREIGN KEY (workflow_id) REFERENCES workflows(workflow_id) ON DELETE CASCADE
);

-- Scoped Idempotency Records
CREATE TABLE IF NOT EXISTS idempotency_records (
    owner_id TEXT NOT NULL,
    request_id TEXT NOT NULL,
    workflow_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    PRIMARY KEY (owner_id, request_id),
    FOREIGN KEY (workflow_id) REFERENCES workflows(workflow_id) ON DELETE CASCADE
);

-- Performance Indexes
CREATE INDEX IF NOT EXISTS idx_workflows_owner ON workflows(owner_id);
CREATE INDEX IF NOT EXISTS idx_workflows_status ON workflows(status);
CREATE INDEX IF NOT EXISTS idx_workflows_expires ON workflows(expires_at);
CREATE INDEX IF NOT EXISTS idx_workflow_tasks_lookup ON workflow_tasks(workflow_id, task_id);
CREATE INDEX IF NOT EXISTS idx_workflow_events_replay ON workflow_events(workflow_id, event_seq);
CREATE INDEX IF NOT EXISTS idx_idempotency_lookup ON idempotency_records(owner_id, request_id);
```

---

## 4. State Machine & Registry Integration

### 4.1 Write-Through State Registry
`WorkflowStateRegistry` was enhanced to wrap `SQLiteWorkflowStateStore`:
- **Write-Through Persistence:** Calls to `register(workflow)` and `persist(workflow)` immediately write updates to SQLite within an immediate write transaction.
- **LRU In-Memory Read Cache:** Lookups via `get(workflow_id)` hit the RAM dictionary (`OrderedDict`) in sub-millisecond time. On cache miss, the registry hydrates the workflow state, task execution records, event journal, and synthesized report from SQLite.
- **Capacity Governance:** Active workflows are protected from LRU eviction. Eviction of inactive completed workflows only removes them from RAM cache while leaving the persisted record untouched in SQLite.

### 4.2 Late Result Protection
Worker threads occasionally produce results after a task or workflow has timed out or reached a terminal state. In `SQLiteWorkflowStateStore.update_task_state`:
- If a task is already in `COMPLETED`, `SKIPPED`, or `FAILED` state, late incoming state writes are discarded and logged, preventing corruption of terminal records.

---

## 5. Durable SSE Streaming & Event Replay

The Server-Sent Events endpoint `GET /api/v1/orchestrator/workflows/{workflow_id}/events` now supports persistent replay:
1. **Reconnection Header:** Standard `Last-Event-ID` header (or query param `last_event_id`) is parsed as an integer sequence offset.
2. **Durable History Replay:** SQLite `workflow_events` are retrieved where `event_seq > last_event_id` and yielded immediately to the client with `id: <event_seq>`.
3. **Live Stream Transition:** For non-terminal workflows, the SSE generator subscribes to live events on `ExecutionEventBus` while deduplicating any overlapping sequence IDs.
4. **Clean Disconnection:** Client aborts or socket closures cleanly unsubscribe live listeners without leaking background threads or memory.

---

## 6. Lifecycle Recovery & TTL Pruning

### 6.1 Interrupted Workflow Recovery
On backend startup (in `backend/app/main.py` lifespan context):
- `coordinator.recover_interrupted_workflows()` scans SQLite for workflows in `RUNNING` or `PENDING` state.
- In-flight tasks are marked `FAILED` with failure reason: `"Process terminated during execution"`.
- Workflows are transitioned to `FAILED` with `error_summary = "Process terminated during execution"`, completed timestamp set to UTC now, and `expires_at` set to now + 7 days.
- Prevents workflows from hanging indefinitely in `RUNNING` state after a server restart.

### 6.2 7-Day TTL Pruning
- `coordinator.prune_expired_workflows()` runs against `expires_at <= now_utc`.
- Active workflows (`RUNNING`, `PENDING`) are strictly protected from deletion.
- Completed workflows older than 7 days (`ORCHESTRATOR_STATE_RETENTION_DAYS = 7`) are pruned, cascading deletion across `workflow_tasks`, `workflow_events`, and `idempotency_records`.

---

## 7. Security & Principal Scoping

- **Scope Boundary:** Full user authentication is deferred to Task 8.2. In Task 8.1, workflows are tagged with server-controlled principal identifier `"default_local_user"`.
- **Idempotency Isolation:** Idempotency keys are composite `(owner_id, request_id)` primary keys. Different users reusing the same client `request_id` cannot collide or access another user's execution.
- **Traceback Protection:** API endpoints maintain strict sanitization, returning safe error payloads without leaking raw internal SQLite exceptions or stack traces.

---

## 8. Empirical Performance & Resource Benchmark

Empirical measurements were conducted using `scratch/benchmark_persistence.py` measuring 50 full multi-source workflows, 100 execution events, report hydrations, and TTL pruning:

```
============================================================
PHASE 8.1 SQLITE PERSISTENCE PERFORMANCE BENCHMARK RESULTS
============================================================
```

| Operation | Metric | Latency (ms) | Target Bounds | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Workflow Creation Write** | Median | **5.54 ms** | < 25.0 ms | **PASSED** |
| | P95 | **7.61 ms** | < 50.0 ms | **PASSED** |
| **Workflow Status Update** | Median | **6.05 ms** | < 25.0 ms | **PASSED** |
| | P95 | **9.03 ms** | < 50.0 ms | **PASSED** |
| **Workflow Hydration Read** | Median | **1.41 ms** | < 10.0 ms | **PASSED** |
| | P95 | **1.85 ms** | < 20.0 ms | **PASSED** |
| **Event Append Write** | Median | **5.40 ms** | < 20.0 ms | **PASSED** |
| | P95 | **6.84 ms** | < 40.0 ms | **PASSED** |
| **Event Replay Read** | Median | **1.20 ms** | < 10.0 ms | **PASSED** |
| | P95 | **2.62 ms** | < 25.0 ms | **PASSED** |
| **TTL Retention Pruning** | 30 Workflows | **6.04 ms** | < 100.0 ms | **PASSED** |

### Storage & Memory Impact
- **Database File Size:** **252.0 KB** for 50 full multi-source workflows (average **5.16 KB** per workflow).
- **Projected Storage for 10,000 Workflows:** ~51.6 MB (well within laptop disk envelope).
- **Memory Consumption:** Initial process RSS was **79.75 MB**, final RSS after 50 workflows and 100 events was **81.10 MB** (delta: **+1.35 MB**).

---

## 9. Verification & Test Suite Summary

A dedicated test suite `tests/test_orchestrator_persistence.py` was developed covering all 20 required verification scenarios. Full regression testing was performed across the entire orchestration test suite.

### 9.1 Dedicated Persistence Test Suite (`tests/test_orchestrator_persistence.py`)

| Test Case | Scenario Description | Status | Duration |
| :--- | :--- | :--- | :--- |
| `test_01` | Workflow creation persists successfully in SQLite tables | **PASSED** | 0.08s |
| `test_02` | Workflow status survives database reconnection | **PASSED** | 0.06s |
| `test_03` | Individual task execution states survive process restart | **PASSED** | 0.07s |
| `test_04` | Grounded research report persists and deserializes cleanly | **PASSED** | 0.08s |
| `test_05` | Event journal accurately persists and reconstitutes event history | **PASSED** | 0.09s |
| `test_06` | SSE event replay resumes from Last-Event-ID sequence offset | **PASSED** | 0.08s |
| `test_07` | Duplicate/orphaned event handling is safe without crashing | **PASSED** | 0.04s |
| `test_08` | Concurrent duplicate idempotency requests produce single workflow | **PASSED** | 0.12s |
| `test_09` | Identical request_ids for different principals do not collide | **PASSED** | 0.08s |
| `test_10` | Late task execution results cannot overwrite terminal states | **PASSED** | 0.07s |
| `test_11` | Interrupted RUNNING workflows transition safely to FAILED | **PASSED** | 0.08s |
| `test_12` | Completed workflows are not recovered or corrupted | **PASSED** | 0.06s |
| `test_13` | Expired workflows and cascading task/event rows are pruned | **PASSED** | 0.09s |
| `test_14` | Active (RUNNING/PENDING) workflows are protected from pruning | **PASSED** | 0.07s |
| `test_15` | Foreign key integrity is strictly enforced by SQLite | **PASSED** | 0.05s |
| `test_16` | Concurrent database access does not corrupt state | **PASSED** | 0.22s |
| `test_17` | SQLite busy timeout allows sequential write execution | **PASSED** | 0.05s |
| `test_18` | MigrationManager runs cleanly on a brand new database | **PASSED** | 0.06s |
| `test_19` | MigrationManager is idempotent on repeated runs | **PASSED** | 0.05s |
| `test_20` | Legal Knowledge Graph and ChromaDB data remain untouched | **PASSED** | 0.11s |

**Result:** **20 / 20 PASSED** in 3.27s.

### 9.2 Complete Orchestration Regression Suite

```
collected 186 items

tests/test_orchestrator_planner.py ................                      [ 16 passed ]
tests/test_orchestrator_execution.py .........................           [ 25 passed ]
tests/test_orchestrator_aggregation.py ..............................    [ 30 passed ]
tests/test_orchestrator_synthesis.py ................................... [ 35 passed ]
tests/test_orchestrator_api.py ......................................    [ 38 passed ]
tests/test_orchestrator_persistence.py ....................              [ 20 passed ]
tests/test_orchestrator_e2e.py ......................                    [ 22 passed ]

============================ 186 passed in 26.54s =============================
```

**Overall Test Health:** **186 / 186 PASSED (100%)**

---

## 10. System Invariants & Guard Flags Verification

Prior to completing Task 8.1, all system invariants were verified:

1. **Production Guard Flags:**
   - `HYBRID_PRODUCTION_ENABLED = False` (Confirmed)
   - `HYBRID_CANARY_ENABLED = False` (Confirmed)
   - `HYBRID_CANARY_PERCENTAGE = 0` (Confirmed)
2. **Legal Knowledge Graph Invariants (`./data/graph/legal_kg.db`):**
   - Nodes: **2,575** (100% matched)
   - Edges: **5,102** (100% matched)
   - Provenance records: **11,308** (100% matched)
   - Temporal validity records: **458** (100% matched)
3. **ChromaDB Legal Corpus (`./data/chroma_db`):**
   - Statutory and regulatory chunks: **5,946** (100% matched)
   - Classical formulary monographs: **7** (100% matched)

---

## 11. Readiness Assessment for Task 8.2

Task 8.1 is fully completed and all acceptance criteria are satisfied. The orchestration state layer is now fully durable and ready for **Phase 8.2: Authentication, Authorization & Workflow Ownership Governance**.

Per the implementation prompt instructions:
> *"Stop after Phase 8.1 and await user approval before Phase 8.2."*

