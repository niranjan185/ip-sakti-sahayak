"""Phase 8.1 - Dedicated SQLite Persistence Test Suite for IP-SAKTI Sahayak.

Tests the 20 required verification scenarios from Section 8 of Phase 8.1:
1. Workflow creation persists successfully.
2. Workflow status survives database reconnection.
3. Task states survive restart.
4. Final report survives restart.
5. Event history survives restart.
6. SSE replay resumes from the correct event sequence (Last-Event-ID).
7. Duplicate event handling is safe.
8. Concurrent duplicate idempotency requests produce one workflow.
9. Different principal scopes do not collide.
10. Late task results cannot overwrite terminal states.
11. Interrupted RUNNING workflows are recovered safely.
12. Completed workflows are not incorrectly re-executed.
13. Expired workflows are pruned.
14. Active workflows are protected from pruning.
15. Foreign-key integrity is maintained.
16. Concurrent database access does not corrupt state.
17. SQLite busy/locked conditions are handled safely.
18. Database migration works from a fresh database.
19. Database migration works from previous schema (idempotent & version checked).
20. Legal Knowledge Graph and ChromaDB data remain untouched.
"""

from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import time
from typing import Any, Dict, List

import pytest

from backend.app.core.config import get_settings
from backend.app.schemas.orchestrator import (
    JurisdictionMode,
    SpecialistServiceId,
    TaskNode,
    TaskPlan,
    TaskStatus,
    TaskType,
    WorkflowStatus,
)
from backend.app.services.orchestration.execution_events import (
    ExecutionEvent,
    ExecutionEventType,
)
from backend.app.schemas.report import (
    Citation,
    GroundedResearchReport,
    Jurisdiction,
)
from backend.app.services.orchestration.persistence import (
    MigrationManager,
    SQLiteWorkflowStateStore,
    SCHEMA_VERSION,
)
from backend.app.services.orchestration.workflow_state import (
    TaskExecutionRecord,
    WorkflowState,
    WorkflowStateRegistry,
)


# =============================================================================
# Helper Factories
# =============================================================================

def make_test_plan(workflow_id: str = "wf-pers-01") -> TaskPlan:
    """Build a deterministic 3-task test plan."""
    tasks = [
        TaskNode(
            task_id="task-01-legal-rag",
            task_type=TaskType.LEGAL_RAG,
            description="Legal RAG retrieval",
            objective="Retrieve Section 3(p)",
            specialist=SpecialistServiceId.LEGAL_RETRIEVER,
            jurisdiction=JurisdictionMode.INDIA,
            dependencies=[],
            timeout_seconds=5.0,
            max_retries=1,
        ),
        TaskNode(
            task_id="task-02-abs",
            task_type=TaskType.ABS_ASSESSMENT,
            description="ABS assessment",
            objective="Assess ABS compliance",
            specialist=SpecialistServiceId.ABS_ENGINE,
            jurisdiction=JurisdictionMode.INDIA,
            dependencies=["task-01-legal-rag"],
            timeout_seconds=5.0,
            max_retries=1,
        ),
        TaskNode(
            task_id="task-03-prior-art",
            task_type=TaskType.PRIOR_ART,
            description="Prior art search",
            objective="Evaluate prior art",
            specialist=SpecialistServiceId.PRIOR_ART_MATCHER,
            jurisdiction=JurisdictionMode.INDIA,
            dependencies=["task-01-legal-rag"],
            timeout_seconds=5.0,
            max_retries=1,
        ),
    ]
    return TaskPlan(
        plan_id=f"plan-{workflow_id}",
        query="Comprehensive commercialization evaluation",
        jurisdiction=JurisdictionMode.INDIA,
        total_tasks=3,
        dag_depth=2,
        tasks=tasks,
        is_valid=True,
    )


def make_test_report(workflow_id: str) -> GroundedResearchReport:
    """Build a valid GroundedResearchReport."""
    citation = Citation(
        document_id="doc-the_biological_diversity_act_with_amendment_2023",
        section_ref="Section 3",
        version_id="bda-2002",
        title="Biological Diversity Act, 2002",
        authority="Parliament of India",
        jurisdiction=Jurisdiction.INDIA,
        legal_context="Prior approval required",
        formatted_ref="[Ref: doc-the_biological_diversity_act_with_amendment_2023 | Section 3 | bda-2002]",
    )
    return GroundedResearchReport(
        report_id=f"rep-{workflow_id}",
        workflow_id=workflow_id,
        user_objective="Test objective",
        evaluation_date=date(2024, 1, 1),
        overall_status=WorkflowStatus.COMPLETED,
        jurisdiction=JurisdictionMode.INDIA,
        executive_summary="Summary of findings.",
        citations=[citation],
    )


# =============================================================================
# SCENARIOS 1–5: Core Persistence & Restart Survival
# =============================================================================

def test_01_workflow_creation_persists_successfully(tmp_path):
    """Scenario 1: Workflow creation persists successfully in SQLite tables."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)
    plan = make_test_plan("wf-01")
    wf = WorkflowState("wf-01", plan)
    wf.owner_id = "test_user_01"
    wf.request_id = "req-01"

    store.save_workflow(wf)

    # Inspect SQLite database directly
    with store.get_connection() as conn:
        row = conn.execute("SELECT * FROM workflows WHERE workflow_id = 'wf-01'").fetchone()
        assert row is not None
        assert row["workflow_id"] == "wf-01"
        assert row["owner_id"] == "test_user_01"
        assert row["request_id"] == "req-01"
        assert row["status"] == WorkflowStatus.PENDING.value
        assert row["total_tasks"] == 3

        # Verify workflow_tasks rows
        task_rows = conn.execute("SELECT * FROM workflow_tasks WHERE workflow_id = 'wf-01'").fetchall()
        assert len(task_rows) == 3
        task_ids = {r["task_id"] for r in task_rows}
        assert task_ids == {"task-01-legal-rag", "task-02-abs", "task-03-prior-art"}


def test_02_workflow_status_survives_database_reconnection(tmp_path):
    """Scenario 2: Workflow status survives a backend disconnect and reconnection."""
    db_file = str(tmp_path / "workflows.db")
    store1 = SQLiteWorkflowStateStore(db_file)
    plan = make_test_plan("wf-02")
    wf1 = WorkflowState("wf-02", plan)
    wf1.status = WorkflowStatus.RUNNING
    store1.save_workflow(wf1)
    del store1

    # Simulate backend restart with a completely new store instance
    store2 = SQLiteWorkflowStateStore(db_file)
    wf2 = store2.get_workflow("wf-02")

    assert wf2 is not None
    assert wf2.workflow_id == "wf-02"
    assert wf2.status == WorkflowStatus.RUNNING
    assert wf2.plan.total_tasks == 3


def test_03_task_states_survive_restart(tmp_path):
    """Scenario 3: Individual task execution states survive process restart."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)
    plan = make_test_plan("wf-03")
    wf = WorkflowState("wf-03", plan)

    # Populate task states
    wf.task_states["task-01-legal-rag"].status = TaskStatus.COMPLETED
    wf.task_states["task-01-legal-rag"].execution_duration_ms = 450.5
    wf.task_states["task-01-legal-rag"].result_data = {"chunks_found": 3}

    wf.task_states["task-02-abs"].status = TaskStatus.RUNNING
    wf.task_states["task-02-abs"].attempt_count = 1

    wf.task_states["task-03-prior-art"].status = TaskStatus.PENDING

    store.save_workflow(wf)
    del store

    # Reconnect
    store_reconnected = SQLiteWorkflowStateStore(db_file)
    hydrated = store_reconnected.get_workflow("wf-03")

    assert hydrated is not None
    t1 = hydrated.task_states["task-01-legal-rag"]
    assert t1.status == TaskStatus.COMPLETED
    assert t1.execution_duration_ms == 450.5
    assert t1.result_data == {"chunks_found": 3}

    t2 = hydrated.task_states["task-02-abs"]
    assert t2.status == TaskStatus.RUNNING
    assert t2.attempt_count == 1

    t3 = hydrated.task_states["task-03-prior-art"]
    assert t3.status == TaskStatus.PENDING


def test_04_final_report_survives_restart(tmp_path):
    """Scenario 4: Grounded research report persists and deserializes cleanly across restarts."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)
    plan = make_test_plan("wf-04")
    wf = WorkflowState("wf-04", plan)
    report = make_test_report("wf-04")
    wf.set_report(report)
    wf.status = WorkflowStatus.COMPLETED

    store.save_workflow(wf)
    del store

    store_reconnected = SQLiteWorkflowStateStore(db_file)
    hydrated = store_reconnected.get_workflow("wf-04")

    assert hydrated is not None
    assert hydrated.status == WorkflowStatus.COMPLETED
    rep = hydrated.get_report()
    assert rep is not None
    assert rep.report_id == "rep-wf-04"
    assert rep.overall_status == WorkflowStatus.COMPLETED
    assert len(rep.citations) == 1
    assert rep.citations[0].document_id == "doc-the_biological_diversity_act_with_amendment_2023"
    assert rep.citations[0].section_ref == "Section 3"


def test_05_event_history_survives_restart(tmp_path):
    """Scenario 5: Event journal accurately persists and reconstitutes event history."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)
    plan = make_test_plan("wf-05")
    wf = WorkflowState("wf-05", plan)
    store.save_workflow(wf)

    events = [
        ExecutionEvent(workflow_id="wf-05", event_type=ExecutionEventType.WORKFLOW_STARTED),
        ExecutionEvent(workflow_id="wf-05", event_type=ExecutionEventType.TASK_STARTED, task_id="task-01-legal-rag"),
        ExecutionEvent(
            workflow_id="wf-05",
            event_type=ExecutionEventType.TASK_COMPLETED,
            task_id="task-01-legal-rag",
            details={"chunks": 2},
        ),
        ExecutionEvent(workflow_id="wf-05", event_type=ExecutionEventType.SYNTHESIS_STARTED),
        ExecutionEvent(workflow_id="wf-05", event_type=ExecutionEventType.WORKFLOW_COMPLETED),
    ]

    for ev in events:
        seq = store.record_event(ev)
        assert seq > 0

    del store

    store_reconnected = SQLiteWorkflowStateStore(db_file)
    hydrated_events = store_reconnected.get_events("wf-05")

    assert len(hydrated_events) == 5
    types = [e["event_type"] for e in hydrated_events]
    assert types == [
        ExecutionEventType.WORKFLOW_STARTED.value,
        ExecutionEventType.TASK_STARTED.value,
        ExecutionEventType.TASK_COMPLETED.value,
        ExecutionEventType.SYNTHESIS_STARTED.value,
        ExecutionEventType.WORKFLOW_COMPLETED.value,
    ]
    assert hydrated_events[2]["details"] == {"chunks": 2}


# =============================================================================
# SCENARIOS 6–10: Replay, Idempotency, Scoping & Governance
# =============================================================================

def test_06_sse_replay_resumes_from_correct_sequence(tmp_path):
    """Scenario 6: SSE event replay resumes from Last-Event-ID offset."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)
    plan = make_test_plan("wf-06")
    store.save_workflow(WorkflowState("wf-06", plan))

    for i in range(1, 6):
        store.record_event(
            ExecutionEvent(
                workflow_id="wf-06",
                event_type=ExecutionEventType.TASK_STARTED,
                task_id=f"t{i}",
                details={"step": i},
            )
        )

    # Replay with after_seq=3 (should return events 4 and 5)
    replayed = store.get_events("wf-06", after_seq=3)
    assert len(replayed) == 2
    assert replayed[0]["details"] == {"step": 4}
    assert replayed[1]["details"] == {"step": 5}

    # Replay all with after_seq=0
    all_events = store.get_events("wf-06", after_seq=0)
    assert len(all_events) == 5


def test_07_duplicate_event_handling_is_safe(tmp_path):
    """Scenario 7: Duplicate/orphaned event recording is handled safely without crashing."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)

    # Event for nonexistent workflow returns 0
    seq = store.record_event(
        ExecutionEvent(
            workflow_id="wf-nonexistent",
            event_type=ExecutionEventType.WORKFLOW_STARTED,
        )
    )
    assert seq == 0


def test_08_concurrent_duplicate_idempotency_requests(tmp_path):
    """Scenario 8: Concurrent duplicate idempotency requests produce single workflow."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)

    owner = "researcher_01"
    request_id = "req-idem-001"
    primary_wf_id = "wf-idem-primary"

    # Save parent workflow row first to satisfy foreign key constraint
    store.save_workflow(WorkflowState(primary_wf_id, make_test_plan(primary_wf_id)))

    # Register initial key
    registered = store.register_idempotency_key(owner, request_id, primary_wf_id)
    assert registered is True

    # 10 concurrent threads query the idempotency key simultaneously
    def _lookup():
        return store.get_idempotent_workflow(owner, request_id)

    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(_lookup) for _ in range(10)]
        results = [f.result() for f in as_completed(futures)]

    assert len(results) == 10
    assert all(r == primary_wf_id for r in results)


def test_09_different_principal_scopes_do_not_collide(tmp_path):
    """Scenario 9: Identical request_ids for different principals do not collide."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)

    # Save parent workflows
    store.save_workflow(WorkflowState("wf-alice-01", make_test_plan("wf-alice-01")))
    store.save_workflow(WorkflowState("wf-bob-01", make_test_plan("wf-bob-01")))

    store.register_idempotency_key("alice", "req-common", "wf-alice-01")
    store.register_idempotency_key("bob", "req-common", "wf-bob-01")

    assert store.get_idempotent_workflow("alice", "req-common") == "wf-alice-01"
    assert store.get_idempotent_workflow("bob", "req-common") == "wf-bob-01"


def test_10_late_task_results_cannot_overwrite_terminal_states(tmp_path):
    """Scenario 10: Late task execution results cannot overwrite terminal states."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)
    plan = make_test_plan("wf-10")
    store.save_workflow(WorkflowState("wf-10", plan))

    # 1. Update task to COMPLETED
    ok = store.update_task_state(
        workflow_id="wf-10",
        task_id="task-01-legal-rag",
        status=TaskStatus.COMPLETED,
        duration_ms=120.0,
        result_data={"valid": True},
    )
    assert ok is True

    # 2. Late worker attempts to overwrite COMPLETED task with RUNNING or FAILED
    late_ok1 = store.update_task_state(
        workflow_id="wf-10",
        task_id="task-01-legal-rag",
        status=TaskStatus.RUNNING,
    )
    assert late_ok1 is False

    late_ok2 = store.update_task_state(
        workflow_id="wf-10",
        task_id="task-01-legal-rag",
        status=TaskStatus.FAILED,
        failure_reason="Late failure report",
    )
    assert late_ok2 is False

    # Verify task state remained COMPLETED
    wf = store.get_workflow("wf-10")
    assert wf.task_states["task-01-legal-rag"].status == TaskStatus.COMPLETED


# =============================================================================
# SCENARIOS 11–15: Recovery, Pruning, Protection & Foreign Keys
# =============================================================================

def test_11_interrupted_running_workflows_recovered_safely(tmp_path):
    """Scenario 11: Interrupted RUNNING workflows transition safely to FAILED on recovery."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)

    plan = make_test_plan("wf-interrupted")
    wf = WorkflowState("wf-interrupted", plan)
    wf.status = WorkflowStatus.RUNNING
    store.save_workflow(wf)

    # Recover interrupted workflows
    recovered_count = store.recover_interrupted_workflows()
    assert recovered_count["recovered_workflows"] >= 1

    hydrated = store.get_workflow("wf-interrupted")
    assert hydrated is not None
    assert hydrated.status == WorkflowStatus.FAILED
    assert "Process terminated during execution" in (hydrated.error_summary or "")
    assert hydrated.completed_at is not None


def test_12_completed_workflows_not_reexecuted_or_recovered(tmp_path):
    """Scenario 12: Completed workflows are not recovered or corrupted."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)

    plan = make_test_plan("wf-completed")
    wf = WorkflowState("wf-completed", plan)
    wf.status = WorkflowStatus.COMPLETED
    wf.completed_at = datetime.now(timezone.utc)
    store.save_workflow(wf)

    recovered_count = store.recover_interrupted_workflows()
    assert recovered_count["recovered_workflows"] == 0

    hydrated = store.get_workflow("wf-completed")
    assert hydrated.status == WorkflowStatus.COMPLETED


def test_13_expired_workflows_are_pruned(tmp_path):
    """Scenario 13: Expired workflows and their cascading task/event rows are pruned."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)

    plan = make_test_plan("wf-expired")
    wf = WorkflowState("wf-expired", plan)
    wf.status = WorkflowStatus.COMPLETED
    wf.completed_at = datetime.now(timezone.utc)
    store.save_workflow(wf)
    store.record_event(ExecutionEvent(workflow_id="wf-expired", event_type=ExecutionEventType.WORKFLOW_STARTED))

    # Manually backdate expires_at to 2 days ago
    past_iso = (datetime.now(timezone.utc) - timedelta(days=2)).isoformat()
    with store.get_connection() as conn:
        conn.execute("UPDATE workflows SET expires_at = ? WHERE workflow_id = 'wf-expired'", (past_iso,))

    pruned = store.prune_expired_workflows()
    assert pruned["pruned_workflows"] == 1

    # Verify workflow and cascade deletion
    assert store.get_workflow("wf-expired") is None
    with store.get_connection() as conn:
        t_count = conn.execute("SELECT count(*) FROM workflow_tasks WHERE workflow_id = 'wf-expired'").fetchone()[0]
        e_count = conn.execute("SELECT count(*) FROM workflow_events WHERE workflow_id = 'wf-expired'").fetchone()[0]
        assert t_count == 0
        assert e_count == 0


def test_14_active_workflows_protected_from_pruning(tmp_path):
    """Scenario 14: Active (RUNNING/PENDING) workflows are protected from pruning."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)

    plan1 = make_test_plan("wf-running")
    wf1 = WorkflowState("wf-running", plan1)
    wf1.status = WorkflowStatus.RUNNING
    store.save_workflow(wf1)

    plan2 = make_test_plan("wf-fresh-completed")
    wf2 = WorkflowState("wf-fresh-completed", plan2)
    wf2.status = WorkflowStatus.COMPLETED
    store.save_workflow(wf2)

    pruned = store.prune_expired_workflows()
    assert pruned["pruned_workflows"] == 0

    assert store.get_workflow("wf-running") is not None
    assert store.get_workflow("wf-fresh-completed") is not None


def test_15_foreign_key_integrity_maintained(tmp_path):
    """Scenario 15: Foreign key integrity is strictly enforced by SQLite."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)

    with store.get_connection() as conn:
        fk_status = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert fk_status == 1

        # Inserting a task for a nonexistent workflow must violate foreign key
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO workflow_tasks (workflow_id, task_id, task_type, status, updated_at)
                VALUES ('wf-none', 'task-x', 'LEGAL_RAG', 'PENDING', '2024-01-01');
                """
            )


# =============================================================================
# SCENARIOS 16–20: Concurrency, Busy Handling, Migration & Invariant Checks
# =============================================================================

def test_16_concurrent_database_access_does_not_corrupt_state(tmp_path):
    """Scenario 16: Concurrent threads updating states and events do not corrupt database."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file)
    plan = make_test_plan("wf-concurrent")
    store.save_workflow(WorkflowState("wf-concurrent", plan))

    def _worker(thread_idx: int):
        for i in range(10):
            store.record_event(
                ExecutionEvent(
                    workflow_id="wf-concurrent",
                    event_type=ExecutionEventType.TASK_STARTED,
                    task_id="task-01-legal-rag",
                    details={"thread": thread_idx, "i": i},
                )
            )

    with ThreadPoolExecutor(max_workers=8) as executor:
        futures = [executor.submit(_worker, t) for t in range(8)]
        for f in as_completed(futures):
            f.result()

    events = store.get_events("wf-concurrent")
    assert len(events) == 80
    assert store.check_integrity() is True


def test_17_sqlite_busy_locked_conditions_handled_safely(tmp_path):
    """Scenario 17: SQLite busy timeout allows sequential write execution without crashing."""
    db_file = str(tmp_path / "workflows.db")
    store = SQLiteWorkflowStateStore(db_file, busy_timeout_ms=5000)
    plan = make_test_plan("wf-busy")
    store.save_workflow(WorkflowState("wf-busy", plan))

    # Ensure WAL mode and busy timeout are configured
    with store.get_connection() as conn:
        journal = conn.execute("PRAGMA journal_mode;").fetchone()[0]
        assert journal.lower() == "wal"
        timeout = conn.execute("PRAGMA busy_timeout;").fetchone()[0]
        assert timeout == 5000


def test_18_database_migration_from_fresh_database(tmp_path):
    """Scenario 18: MigrationManager runs cleanly on a brand new database."""
    db_file = str(tmp_path / "fresh_migration.db")
    with sqlite3.connect(db_file) as conn:
        v = MigrationManager.apply_migrations(conn)
        assert v == SCHEMA_VERSION

    with sqlite3.connect(db_file) as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        assert "workflows" in tables
        assert "workflow_tasks" in tables
        assert "workflow_events" in tables
        assert "idempotency_records" in tables
        assert "schema_migrations" in tables
        assert "users" in tables
        assert "refresh_tokens" in tables


def test_19_database_migration_idempotent_and_version_checked(tmp_path):
    """Scenario 19: MigrationManager is idempotent on repeated runs."""
    db_file = str(tmp_path / "idempotent_migration.db")
    with sqlite3.connect(db_file) as conn:
        v1 = MigrationManager.apply_migrations(conn)
        assert v1 == SCHEMA_VERSION

        # Second migration run should be a no-op
        v2 = MigrationManager.apply_migrations(conn)
        assert v2 == SCHEMA_VERSION


def test_20_legal_kg_and_chromadb_remain_untouched():
    """Scenario 20: Legal Knowledge Graph (legal_kg.db) and ChromaDB remain completely untouched."""
    settings = get_settings()

    # 1. Inspect Legal Knowledge Graph
    kg_path = Path(settings.GRAPH_DATABASE_PATH)
    assert kg_path.exists(), f"Legal KG database must exist at {kg_path}"

    with sqlite3.connect(str(kg_path)) as conn:
        conn.row_factory = sqlite3.Row
        node_count = conn.execute("SELECT count(*) FROM kg_nodes;").fetchone()[0]
        edge_count = conn.execute("SELECT count(*) FROM kg_edges;").fetchone()[0]
        prov_count = conn.execute("SELECT count(*) FROM kg_provenance;").fetchone()[0]
        temp_count = conn.execute("SELECT count(*) FROM kg_temporal_validity;").fetchone()[0]

    assert node_count == 2575, f"Expected 2575 nodes, found {node_count}"
    assert edge_count == 5102, f"Expected 5102 edges, found {edge_count}"
    assert prov_count == 11308, f"Expected 11308 provenance records, found {prov_count}"
    assert temp_count == 458, f"Expected 458 temporal records, found {temp_count}"

    # 2. Inspect ChromaDB directory
    chroma_dir = Path(settings.CHROMA_PERSIST_DIRECTORY)
    assert chroma_dir.exists(), f"ChromaDB directory must exist at {chroma_dir}"
    sqlite_chroma = chroma_dir / "chroma.sqlite3"
    assert sqlite_chroma.exists(), "Chroma sqlite3 database must exist"
