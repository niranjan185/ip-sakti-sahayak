# IP-SAKTI Sahayak — Graceful Shutdown & Workflow Draining Architecture
## Phase 8.4: Lifespan Model Pre-Warming, Health Probes & Graceful Shutdown

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 8.4  
**Architectural Authority:** ADR-015  

---

## 1. Executive Summary

In a high-integrity legal and IP research assistant, abrupt process termination during complex multi-stage orchestration risks leaving SQLite databases in uncommitted states, corrupting WAL journals, creating orphaned background worker threads, and leaving users uncertain whether their legal research completed or failed.

Phase 8.4 implements a bounded, deterministic graceful shutdown sequence managed through FastAPI's lifespan context (`run_shutdown_sequence` in `backend.app.core.lifecycle`). The sequence stops accepting new work, signals active orchestration workflows to cancel cooperatively, drains background execution pools within a configurable grace period, flushes SQLite WAL journals safely, and guarantees that interrupted workflows are deterministically recovered upon the next startup.

---

## 2. Shutdown Lifecycle Progression

The shutdown workflow executes through 5 ordered stages:

```
[ SIGTERM / SIGINT Received ]
               │
               ▼
┌──────────────────────────────────────────────┐
│ Stage 1: Mark Application Shutting Down     │
│ - Set ApplicationStateManager._is_shutting_down │
│ - Invert readiness probe: /health/ready -> 503 │
│ - Reject new /api/v1/orchestrator/workflows (503)│
└──────────────────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────┐
│ Stage 2: Signal Active Workflows             │
│ - Iterate active workflows in StateRegistry   │
│ - Fire CancellationToken.cancel(...)         │
│ - Update status to CANCELLED and persist     │
└──────────────────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────┐
│ Stage 3: Drain Background Executors          │
│ - Coordinator executor: cancel pending tasks │
│ - Wait up to SHUTDOWN_GRACE_PERIOD_SECONDS (5s) │
│ - Terminate executor worker threads          │
└──────────────────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────┐
│ Stage 4: Flush Database & Checkpoint WAL     │
│ - Execute PRAGMA wal_checkpoint(PASSIVE)     │
│ - Flush in-memory SQLite state buffers       │
│ - Safely close thread-local connections      │
└──────────────────────────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────────┐
│ Stage 5: Finalize Application State          │
│ - Log shutdown completion metrics            │
│ - Exit process cleanly                       │
└──────────────────────────────────────────────┘
```

---

## 3. Cooperative Cancellation & In-Flight Work

### 3.1. Cooperative Cancellation Semantics
Each workflow registered in `WorkflowState` holds a dedicated `CancellationToken`. When the shutdown begins:
1. `WorkflowCoordinator.shutdown()` acquires the registry lock.
2. For each workflow with status `PENDING` or `RUNNING`:
   - Calls `wf.cancellation_token.cancel("Application shutting down")`.
   - Sets `wf.status = WorkflowStatus.CANCELLED`.
   - Records `completed_at = datetime.now(timezone.utc)`.
   - Calls `state_registry.persist(wf)` to write the cancellation state directly to SQLite.
3. In-flight specialist adapters (Legal RAG, ABS Specialist, Prior Art) check `cancellation_token.is_cancelled()` at task boundaries and immediately abort long-running vector/graph scans without throwing unhandled exceptions.

### 3.2. Late Worker Result Rejection
To prevent race conditions where a background worker finishes computation after its workflow was cancelled:
- **SQLite Database Guard**: In `SQLiteWorkflowStateStore.update_workflow_status`, terminal states (`COMPLETED`, `PARTIALLY_COMPLETED`, `FAILED`, `CANCELLED`, `TIMED_OUT`) are immutable. Any SQL update attempting to transition away from a terminal status is rejected.
- **Upsert Guard**: In `save_workflow`, SQLite uses a conditional `CASE` expression:
  ```sql
  ON CONFLICT(workflow_id) DO UPDATE SET
      status = CASE 
          WHEN workflows.status IN ('COMPLETED', 'PARTIALLY_COMPLETED', 'FAILED', 'CANCELLED', 'TIMED_OUT') 
          THEN workflows.status 
          ELSE excluded.status 
      END
  ```
- **Task-Level Guard**: In `update_task_state`, tasks already in terminal states reject subsequent state modifications.

---

## 4. Bounded Draining & Timeout Governance

Shutdown execution is strictly time-bounded to prevent zombie processes from hanging container managers or host operating systems:

```python
# Governed by Settings
SHUTDOWN_GRACE_PERIOD_SECONDS: float = 5.0
```

1. **New Submissions**: Instantly rejected with HTTP 503 Service Unavailable:
   `{"detail": "Application is shutting down. New workflow submissions are rejected."}`
2. **Executor Shutdown**: Background `ThreadPoolExecutor` instances are signaled with `cancel_futures=True`. If tasks do not terminate within the grace period, the process proceeds to database flushing and exits without indefinite blocking.

---

## 5. Safe SQLite WAL Flushing & Next-Startup Recovery

### 5.1. WAL Passive Checkpointing
Before database connection teardown, `run_shutdown_sequence` executes:
```sql
PRAGMA wal_checkpoint(PASSIVE);
```
Passive checkpointing flushes committed transactions from the `-wal` file back into the primary `.db` file as far as possible without blocking active readers. This prevents WAL file bloat and ensures database files remain cleanly inspectable offline.

### 5.2. Next-Startup Crash Recovery
If a process is killed abruptly (e.g. `SIGKILL`, power failure, hardware fault) during execution before graceful shutdown can complete:
- Workflows that were `RUNNING` or `PENDING` remain recorded in SQLite.
- During Stage 5 of the *next* startup sequence, `store.recover_interrupted_workflows()` runs:
  1. Identifies all workflows left in `PENDING` or `RUNNING` status.
  2. Updates their status to `FAILED` with `error_summary = "Process terminated during execution"`.
  3. Records an audit event `ExecutionEventType.WORKFLOW_FAILED`.
  4. Marks any incomplete subtasks as `FAILED`.
- The system returns to a consistent state with zero dangling or corrupted workflows.

