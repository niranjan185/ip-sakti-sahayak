"""SQLite-backed workflow and event persistence store for Phase 8.1.

Implements durable, bounded, zero-external-daemon persistence for:
1. Workflow lifecycle records and synthesized research reports.
2. Granular subtask execution records with terminal state governance.
3. Durable, ordered Server-Sent Events (SSE) with offset replay.
4. Tenant-scoped idempotency keys preventing duplicate workflow submissions.
5. Deterministic startup crash recovery and 7-day TTL pruning.

Complies strictly with ADR-015: SQLite WAL mode with 5,000ms busy timeouts.
"""

from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import logging
from pathlib import Path
import sqlite3
import threading
import time
from typing import Any, Callable, Dict, Generator, List, Optional, Tuple, TypeVar

from backend.app.core.config import get_settings
from backend.app.schemas.orchestrator import (
    TaskNode,
    TaskPlan,
    TaskStatus,
    TaskType,
    WorkflowStatus,
)
from backend.app.schemas.report import GroundedResearchReport
from backend.app.services.orchestration.execution_events import (
    ExecutionEvent,
    ExecutionEventType,
)
from backend.app.services.orchestration.workflow_state import (
    TaskExecutionRecord,
    WorkflowState,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")

SCHEMA_VERSION = 2


class PersistenceError(Exception):
    """Base exception for persistence operations."""
    pass


class ConcurrencyLockError(PersistenceError):
    """Raised when database lock contention exceeds busy timeout."""
    pass


class MigrationManager:
    """Manages transactional SQLite schema migrations."""

    MIGRATIONS: Dict[int, str] = {
        1: """
        -- Schema Version 1: Core Orchestration Persistence Tables

        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            description TEXT NOT NULL,
            applied_at TEXT NOT NULL
        );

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

        CREATE TABLE IF NOT EXISTS workflow_events (
            event_seq INTEGER PRIMARY KEY AUTOINCREMENT,
            workflow_id TEXT NOT NULL,
            event_type TEXT NOT NULL,
            task_id TEXT,
            previous_state TEXT,
            new_state TEXT,
            attempt_number INTEGER DEFAULT 1,
            payload_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            FOREIGN KEY (workflow_id) REFERENCES workflows(workflow_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS idempotency_records (
            owner_id TEXT NOT NULL,
            request_id TEXT NOT NULL,
            workflow_id TEXT NOT NULL,
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            PRIMARY KEY (owner_id, request_id),
            FOREIGN KEY (workflow_id) REFERENCES workflows(workflow_id) ON DELETE CASCADE
        );

        -- Lookup and Replay Indexes
        CREATE INDEX IF NOT EXISTS idx_workflows_owner ON workflows(owner_id);
        CREATE INDEX IF NOT EXISTS idx_workflows_status ON workflows(status);
        CREATE INDEX IF NOT EXISTS idx_workflows_expires ON workflows(expires_at);
        CREATE INDEX IF NOT EXISTS idx_workflow_tasks_lookup ON workflow_tasks(workflow_id, task_id);
        CREATE INDEX IF NOT EXISTS idx_workflow_events_replay ON workflow_events(workflow_id, event_seq);
        CREATE INDEX IF NOT EXISTS idx_idempotency_lookup ON idempotency_records(owner_id, request_id);
        """,
        2: """
        -- Schema Version 2: Identity & User Account Persistence
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            full_name TEXT,
            role TEXT NOT NULL DEFAULT 'researcher',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS refresh_tokens (
            token_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            token_hash TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            revoked_at TEXT,
            created_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);
        CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user ON refresh_tokens(user_id);
        """
    }

    @classmethod
    def apply_migrations(cls, conn: sqlite3.Connection) -> int:
        """Apply all unapplied schema migrations transactionally."""
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                description TEXT NOT NULL,
                applied_at TEXT NOT NULL
            );
            """
        )
        cur = conn.cursor()
        cur.execute("SELECT version FROM schema_migrations ORDER BY version ASC")
        applied_versions = {row[0] for row in cur.fetchall()}

        latest_applied = max(applied_versions) if applied_versions else 0
        applied_count = 0

        for version in sorted(cls.MIGRATIONS.keys()):
            if version not in applied_versions:
                logger.info("Applying database migration v%d...", version)
                script = cls.MIGRATIONS[version]
                conn.executescript(script)
                conn.execute(
                    "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?)",
                    (version, f"Migration v{version}", datetime.now(timezone.utc).isoformat()),
                )
                conn.commit()
                applied_count += 1
                latest_applied = version

        return latest_applied


class SQLiteWorkflowStateStore:
    """Durable, thread-safe SQLite-backed workflow state store operating in WAL mode."""

    def __init__(
        self,
        db_path: Optional[str] = None,
        busy_timeout_ms: Optional[int] = None,
        retention_days: Optional[int] = None,
    ) -> None:
        settings = get_settings()
        self.db_path = str(db_path or getattr(settings, "ORCHESTRATION_DB_PATH", "./data/orchestration/workflows.db"))
        self.busy_timeout_ms = busy_timeout_ms or getattr(settings, "ORCHESTRATION_BUSY_TIMEOUT_MS", 5000)
        self.retention_days = retention_days or getattr(settings, "ORCHESTRATOR_STATE_RETENTION_DAYS", 7)
        self.default_principal = getattr(settings, "ORCHESTRATOR_DEFAULT_PRINCIPAL", "default_local_user")
        self._write_lock = threading.Lock()

        # Ensure directory exists
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

        # Initialize schema & WAL mode
        self.initialize_schema()

    def initialize_schema(self) -> None:
        """Run migrations and configure SQLite parameters."""
        with self.get_connection() as conn:
            MigrationManager.apply_migrations(conn)

    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Produce a configured, thread-isolated SQLite connection."""
        conn = sqlite3.connect(
            self.db_path,
            timeout=float(self.busy_timeout_ms) / 1000.0,
            isolation_level=None,  # Autocommit mode by default; transactions managed explicitly
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(f"PRAGMA busy_timeout = {self.busy_timeout_ms};")
        try:
            yield conn
        finally:
            conn.close()

    def _execute_write(self, func: Callable[[sqlite3.Connection], T]) -> T:
        """Execute a write transaction with thread-locking and SQLite retry backoff."""
        with self._write_lock:
            max_retries = 3
            backoff = 0.05
            for attempt in range(max_retries):
                try:
                    with self.get_connection() as conn:
                        conn.execute("BEGIN IMMEDIATE;")
                        result = func(conn)
                        conn.execute("COMMIT;")
                        return result
                except sqlite3.OperationalError as ex:
                    if "locked" in str(ex).lower() or "busy" in str(ex).lower():
                        if attempt == max_retries - 1:
                            logger.error("Database lock contention exceeded retry bounds: %s", ex)
                            raise ConcurrencyLockError(f"Database write lock timeout: {ex}") from ex
                        time.sleep(backoff)
                        backoff *= 2
                    else:
                        raise

    # -------------------------------------------------------------------------
    # 1. Workflow Lifecycle Persistence
    # -------------------------------------------------------------------------

    def save_workflow(
        self,
        workflow: WorkflowState,
        owner_id: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> None:
        """Persist or update a WorkflowState and all its associated subtask states."""
        owner = owner_id or getattr(workflow, "owner_id", self.default_principal)
        req_id = request_id or getattr(workflow, "request_id", None)
        now_iso = datetime.now(timezone.utc).isoformat()

        # Calculate expires_at if workflow reached terminal status
        expires_at = None
        if workflow.is_terminal():
            completion_time = workflow.completed_at or datetime.now(timezone.utc)
            expires_at = (completion_time + timedelta(days=self.retention_days)).isoformat()

        # Serialize report if present
        report_json = None
        report_obj = workflow.get_report()
        if report_obj is not None:
            if hasattr(report_obj, "model_dump_json"):
                report_json = report_obj.model_dump_json()
            elif isinstance(report_obj, dict):
                report_json = json.dumps(report_obj)

        plan_json = workflow.plan.model_dump_json()

        def _do_save(conn: sqlite3.Connection):
            # Upsert workflow row
            conn.execute(
                """
                INSERT INTO workflows (
                    workflow_id, request_id, owner_id, status, query_text, jurisdiction,
                    total_tasks, created_at, updated_at, started_at, completed_at,
                    error_summary, plan_json, report_json, expires_at, version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(workflow_id) DO UPDATE SET
                    status = CASE 
                        WHEN workflows.status IN ('COMPLETED', 'PARTIALLY_COMPLETED', 'FAILED', 'CANCELLED', 'TIMED_OUT') 
                        THEN workflows.status 
                        ELSE excluded.status 
                    END,
                    updated_at = excluded.updated_at,
                    started_at = COALESCE(excluded.started_at, workflows.started_at),
                    completed_at = COALESCE(excluded.completed_at, workflows.completed_at),
                    error_summary = COALESCE(excluded.error_summary, workflows.error_summary),
                    report_json = COALESCE(excluded.report_json, workflows.report_json),
                    expires_at = COALESCE(excluded.expires_at, workflows.expires_at);
                """,
                (
                    workflow.workflow_id,
                    req_id,
                    owner,
                    workflow.status.value,
                    workflow.plan.query,
                    workflow.plan.jurisdiction.value,
                    workflow.plan.total_tasks,
                    workflow.created_at.isoformat(),
                    now_iso,
                    workflow.started_at.isoformat() if workflow.started_at else None,
                    workflow.completed_at.isoformat() if workflow.completed_at else None,
                    workflow.error_summary,
                    plan_json,
                    report_json,
                    expires_at,
                ),
            )

            # Upsert all task states
            for task_id, rec in workflow.task_states.items():
                result_json = None
                if rec.result_data is not None:
                    try:
                        if hasattr(rec.result_data, "model_dump_json"):
                            result_json = rec.result_data.model_dump_json()
                        else:
                            result_json = json.dumps(rec.result_data)
                    except Exception:
                        result_json = str(rec.result_data)

                # Get matching task node from plan for specialist & dependencies
                node = next((t for t in workflow.plan.tasks if t.task_id == task_id), None)
                specialist = node.specialist.value if node else "UnknownSpecialist"
                deps = json.dumps(node.dependencies if node else [])

                conn.execute(
                    """
                    INSERT INTO workflow_tasks (
                        workflow_id, task_id, task_type, specialist, status,
                        dependencies_json, execution_order, attempt_count,
                        execution_duration_ms, result_json, evidence_count,
                        failure_reason, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(workflow_id, task_id) DO UPDATE SET
                        status = excluded.status,
                        attempt_count = excluded.attempt_count,
                        execution_duration_ms = excluded.execution_duration_ms,
                        result_json = excluded.result_json,
                        evidence_count = excluded.evidence_count,
                        failure_reason = excluded.failure_reason,
                        updated_at = excluded.updated_at;
                    """,
                    (
                        workflow.workflow_id,
                        task_id,
                        rec.task_type.value,
                        specialist,
                        rec.status.value,
                        deps,
                        0,
                        rec.attempt_count,
                        rec.execution_duration_ms,
                        result_json,
                        len(rec.evidence_items),
                        rec.failure_reason,
                        now_iso,
                    ),
                )

        self._execute_write(_do_save)

    def get_workflow(self, workflow_id: str, owner_id: Optional[str] = None) -> Optional[WorkflowState]:
        """Reconstruct a complete WorkflowState from persisted SQLite tables.
        
        If owner_id is provided, strictly enforces principal ownership at the SQL query level.
        """
        with self.get_connection() as conn:
            cur = conn.cursor()
            if owner_id is not None:
                cur.execute(
                    "SELECT * FROM workflows WHERE workflow_id = ? AND owner_id = ?",
                    (workflow_id, owner_id),
                )
            else:
                cur.execute("SELECT * FROM workflows WHERE workflow_id = ?", (workflow_id,))
            wf_row = cur.fetchone()
            if not wf_row:
                return None

            # Reconstruct TaskPlan
            plan = TaskPlan.model_validate_json(wf_row["plan_json"])

            # Reconstruct WorkflowState container
            workflow = WorkflowState(
                workflow_id=wf_row["workflow_id"],
                plan=plan,
            )
            workflow.owner_id = wf_row["owner_id"]
            workflow.request_id = wf_row["request_id"]
            workflow.status = WorkflowStatus(wf_row["status"])
            workflow.created_at = datetime.fromisoformat(wf_row["created_at"])
            workflow.started_at = datetime.fromisoformat(wf_row["started_at"]) if wf_row["started_at"] else None
            workflow.completed_at = datetime.fromisoformat(wf_row["completed_at"]) if wf_row["completed_at"] else None
            workflow.error_summary = wf_row["error_summary"]

            # Reconstruct report if available
            if wf_row["report_json"]:
                try:
                    report = GroundedResearchReport.model_validate_json(wf_row["report_json"])
                    workflow.set_report(report)
                except Exception as ex:
                    logger.warning("Failed to deserialize report for workflow %s: %s", workflow_id, ex)

            # Reconstruct task states
            cur.execute(
                "SELECT * FROM workflow_tasks WHERE workflow_id = ? ORDER BY task_id ASC",
                (workflow_id,),
            )
            for t_row in cur.fetchall():
                tid = t_row["task_id"]
                result_data = None
                if t_row["result_json"]:
                    try:
                        result_data = json.loads(t_row["result_json"])
                    except Exception:
                        result_data = t_row["result_json"]

                workflow.task_states[tid] = TaskExecutionRecord(
                    task_id=tid,
                    task_type=TaskType(t_row["task_type"]),
                    status=TaskStatus(t_row["status"]),
                    attempt_count=t_row["attempt_count"],
                    execution_duration_ms=t_row["execution_duration_ms"],
                    result_data=result_data,
                    failure_reason=t_row["failure_reason"],
                )

            # Reconstruct historical events
            cur.execute(
                "SELECT * FROM workflow_events WHERE workflow_id = ? ORDER BY event_seq ASC",
                (workflow_id,),
            )
            for e_row in cur.fetchall():
                payload = json.loads(e_row["payload_json"])
                workflow.events.append(
                    ExecutionEvent(
                        workflow_id=workflow_id,
                        event_type=ExecutionEventType(e_row["event_type"]),
                        timestamp=datetime.fromisoformat(e_row["created_at"]),
                        task_id=e_row["task_id"],
                        previous_state=TaskStatus(e_row["previous_state"]) if e_row["previous_state"] else None,
                        new_state=TaskStatus(e_row["new_state"]) if e_row["new_state"] else None,
                        attempt_number=e_row["attempt_number"] or 1,
                        details=payload,
                    )
                )

            return workflow

    def update_workflow_status(
        self,
        workflow_id: str,
        status: WorkflowStatus,
        error_summary: Optional[str] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
    ) -> bool:
        """Update workflow status while enforcing terminal state transition guards."""
        now_iso = datetime.now(timezone.utc).isoformat()
        terminal_statuses = {
            WorkflowStatus.COMPLETED.value,
            WorkflowStatus.PARTIALLY_COMPLETED.value,
            WorkflowStatus.FAILED.value,
            WorkflowStatus.CANCELLED.value,
            WorkflowStatus.TIMED_OUT.value,
        }

        def _do_update(conn: sqlite3.Connection) -> bool:
            cur = conn.cursor()
            cur.execute("SELECT status FROM workflows WHERE workflow_id = ?", (workflow_id,))
            row = cur.fetchone()
            if not row:
                return False

            current_status = row["status"]
            # Guard: do not allow transitioning away from terminal status
            if current_status in terminal_statuses:
                logger.warning(
                    "Rejected invalid status transition for terminal workflow %s: '%s' -> '%s'",
                    workflow_id,
                    current_status,
                    status.value,
                )
                return False

            expires_at = None
            if status.value in terminal_statuses:
                comp_time = completed_at or datetime.now(timezone.utc)
                expires_at = (comp_time + timedelta(days=self.retention_days)).isoformat()

            conn.execute(
                """
                UPDATE workflows SET
                    status = ?,
                    updated_at = ?,
                    error_summary = COALESCE(?, error_summary),
                    started_at = COALESCE(?, started_at),
                    completed_at = COALESCE(?, completed_at),
                    expires_at = COALESCE(?, expires_at)
                WHERE workflow_id = ?;
                """,
                (
                    status.value,
                    now_iso,
                    error_summary,
                    started_at.isoformat() if started_at else None,
                    completed_at.isoformat() if completed_at else None,
                    expires_at,
                    workflow_id,
                ),
            )
            return True

        return self._execute_write(_do_update)

    def update_task_state(
        self,
        workflow_id: str,
        task_id: str,
        status: TaskStatus,
        attempt_count: int = 0,
        duration_ms: float = 0.0,
        failure_reason: Optional[str] = None,
        result_data: Optional[Any] = None,
        evidence_count: int = 0,
    ) -> bool:
        """Update individual task state with terminal state protection."""
        now_iso = datetime.now(timezone.utc).isoformat()
        terminal_task_states = {
            TaskStatus.COMPLETED.value,
            TaskStatus.FAILED.value,
            TaskStatus.SKIPPED.value,
        }

        result_json = None
        if result_data is not None:
            try:
                if hasattr(result_data, "model_dump_json"):
                    result_json = result_data.model_dump_json()
                else:
                    result_json = json.dumps(result_data)
            except Exception:
                result_json = str(result_data)

        def _do_update_task(conn: sqlite3.Connection) -> bool:
            cur = conn.cursor()
            cur.execute(
                "SELECT status FROM workflow_tasks WHERE workflow_id = ? AND task_id = ?",
                (workflow_id, task_id),
            )
            row = cur.fetchone()
            if row:
                current_status = row["status"]
                # LATE WORKER PROTECTION: if task is already terminal, drop late updates!
                if current_status in terminal_task_states:
                    logger.warning(
                        "Dropped late update for task %s in workflow %s; already terminal '%s'",
                        task_id,
                        workflow_id,
                        current_status,
                    )
                    return False

            conn.execute(
                """
                UPDATE workflow_tasks SET
                    status = ?,
                    attempt_count = MAX(attempt_count, ?),
                    execution_duration_ms = ?,
                    failure_reason = ?,
                    result_json = COALESCE(?, result_json),
                    evidence_count = ?,
                    updated_at = ?
                WHERE workflow_id = ? AND task_id = ?;
                """,
                (
                    status.value,
                    attempt_count,
                    duration_ms,
                    failure_reason,
                    result_json,
                    evidence_count,
                    now_iso,
                    workflow_id,
                    task_id,
                ),
            )
            return True

        return self._execute_write(_do_update_task)

    # -------------------------------------------------------------------------
    # 2. Durable Event Persistence & Replay
    # -------------------------------------------------------------------------

    def record_event(self, event: ExecutionEvent) -> int:
        """Append an execution event to the durable event journal. Returns event_seq."""
        payload_str = json.dumps(event.details) if event.details else "{}"
        now_iso = event.timestamp.isoformat()

        def _do_record(conn: sqlite3.Connection) -> int:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM workflows WHERE workflow_id = ?", (event.workflow_id,))
            if not cur.fetchone():
                return 0

            cur.execute(
                """
                INSERT INTO workflow_events (
                    workflow_id, event_type, task_id, previous_state, new_state,
                    attempt_number, payload_json, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.workflow_id,
                    event.event_type.value,
                    event.task_id,
                    event.previous_state.value if event.previous_state else None,
                    event.new_state.value if event.new_state else None,
                    event.attempt_number,
                    payload_str,
                    now_iso,
                ),
            )
            return cur.lastrowid

        return self._execute_write(_do_record)

    def get_events(
        self,
        workflow_id: str,
        owner_id: Optional[str] = None,
        after_seq: Optional[int] = None,
        limit: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """Retrieve ordered events for a workflow, optionally verifying owner_id."""
        with self.get_connection() as conn:
            cur = conn.cursor()
            if owner_id is not None:
                cur.execute(
                    "SELECT 1 FROM workflows WHERE workflow_id = ? AND owner_id = ?",
                    (workflow_id, owner_id),
                )
                if not cur.fetchone():
                    return []

            query = "SELECT * FROM workflow_events WHERE workflow_id = ?"
            params: List[Any] = [workflow_id]

            if after_seq is not None:
                query += " AND event_seq > ?"
                params.append(after_seq)

            query += " ORDER BY event_seq ASC"

            if limit is not None:
                query += " LIMIT ?"
                params.append(limit)

            cur.execute(query, tuple(params))
            results = []
            for row in cur.fetchall():
                results.append({
                    "event_seq": row["event_seq"],
                    "workflow_id": row["workflow_id"],
                    "event_type": row["event_type"],
                    "task_id": row["task_id"],
                    "previous_state": row["previous_state"],
                    "new_state": row["new_state"],
                    "attempt_number": row["attempt_number"],
                    "details": json.loads(row["payload_json"]),
                    "created_at": row["created_at"],
                })
            return results

    # -------------------------------------------------------------------------
    # 3. Tenant-Scoped Idempotency Records
    # -------------------------------------------------------------------------

    def get_idempotent_workflow(self, owner_id: str, request_id: str) -> Optional[str]:
        """Retrieve existing workflow_id for an unexpired (owner_id, request_id) pair."""
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT workflow_id FROM idempotency_records
                WHERE owner_id = ? AND request_id = ? AND expires_at > ?
                """,
                (owner_id, request_id, now_iso),
            )
            row = cur.fetchone()
            return row["workflow_id"] if row else None

    def register_idempotency_key(
        self,
        owner_id: str,
        request_id: str,
        workflow_id: str,
        ttl_hours: int = 24,
    ) -> bool:
        """Register an idempotency key atomically. Returns True if registered, False if collision."""
        now = datetime.now(timezone.utc)
        expires_at = (now + timedelta(hours=ttl_hours)).isoformat()

        def _do_reg(conn: sqlite3.Connection) -> bool:
            try:
                conn.execute(
                    """
                    INSERT INTO idempotency_records (
                        owner_id, request_id, workflow_id, created_at, expires_at
                    ) VALUES (?, ?, ?, ?, ?)
                    """,
                    (owner_id, request_id, workflow_id, now.isoformat(), expires_at),
                )
                return True
            except sqlite3.IntegrityError:
                # Collision: another thread/request registered this key first
                return False

        return self._execute_write(_do_reg)

    # -------------------------------------------------------------------------
    # 4. Crash Recovery on Startup
    # -------------------------------------------------------------------------

    def recover_interrupted_workflows(self) -> Dict[str, int]:
        """Detect workflows interrupted by process termination and safely mark them FAILED.
        
        Guarantees:
        - Completed/partially completed workflows retain their status and report.
        - Cancelled workflows retain their status.
        - Previously RUNNING or PENDING workflows are safely transitioned to FAILED.
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        recovery_summary = {"recovered_workflows": 0, "recovered_tasks": 0}

        def _do_recovery(conn: sqlite3.Connection):
            cur = conn.cursor()
            # 1. Identify interrupted workflows
            cur.execute(
                """
                SELECT workflow_id FROM workflows
                WHERE status IN ('PENDING', 'RUNNING')
                """
            )
            interrupted_ids = [row["workflow_id"] for row in cur.fetchall()]

            if not interrupted_ids:
                return

            recovery_summary["recovered_workflows"] = len(interrupted_ids)

            # 2. Mark workflows as FAILED
            for wf_id in interrupted_ids:
                conn.execute(
                    """
                    UPDATE workflows SET
                        status = 'FAILED',
                        updated_at = ?,
                        completed_at = ?,
                        error_summary = 'Process terminated during execution'
                    WHERE workflow_id = ?
                    """,
                    (now_iso, now_iso, wf_id),
                )

                # Record execution event
                conn.execute(
                    """
                    INSERT INTO workflow_events (
                        workflow_id, event_type, payload_json, created_at
                    ) VALUES (?, 'WORKFLOW_FAILED', ?, ?)
                    """,
                    (wf_id, json.dumps({"error": "Process terminated during execution"}), now_iso),
                )

                # 3. Mark in-flight tasks as FAILED
                cur.execute(
                    """
                    UPDATE workflow_tasks SET
                        status = 'FAILED',
                        failure_reason = 'Process terminated during execution',
                        updated_at = ?
                    WHERE workflow_id = ? AND status IN ('PENDING', 'READY', 'RUNNING')
                    """,
                    (now_iso, wf_id),
                )
                recovery_summary["recovered_tasks"] += cur.rowcount

            logger.info(
                "Completed startup crash recovery: %d workflows, %d tasks safely finalized.",
                recovery_summary["recovered_workflows"],
                recovery_summary["recovered_tasks"],
            )

        self._execute_write(_do_recovery)
        return recovery_summary

    # -------------------------------------------------------------------------
    # 5. 7-Day Retention & Pruning
    # -------------------------------------------------------------------------

    def prune_expired_workflows(self, retention_days: Optional[int] = None) -> Dict[str, int]:
        """Prune expired terminal workflows and associated tasks/events.
        
        Strictly preserves active (RUNNING, PENDING) workflows.
        """
        days = retention_days if retention_days is not None else self.retention_days
        now_dt = datetime.now(timezone.utc)
        now_iso = now_dt.isoformat()
        cutoff_iso = (now_dt - timedelta(days=days)).isoformat()
        prune_stats = {"pruned_workflows": 0, "pruned_idempotency": 0}

        def _do_prune(conn: sqlite3.Connection):
            cur = conn.cursor()
            # 1. Select eligible expired workflows
            cur.execute(
                """
                SELECT workflow_id FROM workflows
                WHERE status NOT IN ('PENDING', 'RUNNING')
                  AND (
                      (expires_at IS NOT NULL AND expires_at <= ?)
                      OR (completed_at IS NOT NULL AND completed_at <= ?)
                  )
                """,
                (now_iso, cutoff_iso),
            )
            expired_ids = [row["workflow_id"] for row in cur.fetchall()]

            if expired_ids:
                # With ON DELETE CASCADE, deleting from workflows deletes tasks and events
                placeholders = ",".join("?" for _ in expired_ids)
                conn.execute(
                    f"DELETE FROM workflows WHERE workflow_id IN ({placeholders})",
                    tuple(expired_ids),
                )
                prune_stats["pruned_workflows"] = len(expired_ids)

            # 2. Prune expired idempotency keys
            cur.execute(
                "DELETE FROM idempotency_records WHERE expires_at <= ?",
                (now_iso,),
            )
            prune_stats["pruned_idempotency"] = cur.rowcount

            logger.info(
                "Executed TTL retention pruning: removed %d expired workflows, %d idempotency records.",
                prune_stats["pruned_workflows"],
                prune_stats["pruned_idempotency"],
            )

        self._execute_write(_do_prune)
        return prune_stats

    # -------------------------------------------------------------------------
    # 6. Observability & Diagnostics
    # -------------------------------------------------------------------------

    def check_integrity(self) -> bool:
        """Verify SQLite database integrity."""
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("PRAGMA integrity_check;")
            row = cur.fetchone()
            return row is not None and row[0] == "ok"

    def get_stats(self) -> Dict[str, Any]:
        """Return diagnostic storage and table counts."""
        db_file = Path(self.db_path)
        file_size = db_file.stat().st_size if db_file.exists() else 0
        wal_file = Path(f"{self.db_path}-wal")
        wal_size = wal_file.stat().st_size if wal_file.exists() else 0

        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM workflows")
            wf_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM workflow_tasks")
            task_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM workflow_events")
            event_count = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM idempotency_records")
            idemp_count = cur.fetchone()[0]

            return {
                "workflows_count": wf_count,
                "tasks_count": task_count,
                "events_count": event_count,
                "idempotency_count": idemp_count,
                "database_size_bytes": file_size,
                "wal_size_bytes": wal_size,
                "total_size_bytes": file_size + wal_size,
                "integrity_ok": self.check_integrity(),
            }


_shared_persistence_store: Optional[SQLiteWorkflowStateStore] = None


def get_orchestration_store(db_path: Optional[str] = None) -> SQLiteWorkflowStateStore:
    """Return shared application singleton SQLiteWorkflowStateStore."""
    global _shared_persistence_store
    if _shared_persistence_store is None or (db_path and _shared_persistence_store.db_path != db_path):
        _shared_persistence_store = SQLiteWorkflowStateStore(db_path=db_path)
    return _shared_persistence_store
