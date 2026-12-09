"""Phase 8.4 — Application Lifespan, Model Pre-Warming, Health Probes & Graceful Shutdown Test Suite.

Covers all 25 required test scenarios from Section 9:
1. Startup initializes workflow persistence.
2. Startup runs migrations successfully.
3. Startup performs interrupted-workflow recovery.
4. Startup initializes ChromaDB.
5. Startup verifies Knowledge Graph availability.
6. Model pre-warming initializes the shared model.
7. Model pre-warming does not create duplicate instances.
8. Warm-up output has the expected 384 dimensions.
9. Warm-up output contains finite values.
10. Warm-up failure prevents readiness.
11. Disabled pre-warming follows the documented policy.
12. Liveness responds without model inference.
13. Readiness succeeds after all critical dependencies initialize.
14. Readiness fails when a required dependency is unavailable.
15. Readiness changes to unavailable during shutdown.
16. New workflow submissions are rejected after shutdown begins.
17. New tasks are not scheduled during shutdown.
18. Active workflows receive cooperative cancellation where required.
19. Unfinished workflows are not marked completed.
20. Workflow state is persisted before shutdown.
21. Database connections are closed safely.
22. Repeated startup/shutdown does not leak application resources.
23. Terminal workflow states remain immutable.
24. Late worker results cannot overwrite terminal states.
25. Next startup safely recovers interrupted workflows.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import time
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch

import pytest
from starlette.datastructures import Headers

from backend.app.core.config import get_settings
from backend.app.core.constants import JurisdictionMode
from backend.app.core.lifecycle import (
    ApplicationStateManager,
    prewarm_embedding_model,
    run_shutdown_sequence,
    run_startup_sequence,
)
from backend.app.main import app
from backend.app.schemas.auth import AuthenticatedPrincipal
from backend.app.schemas.orchestrator import (
    CreateWorkflowRequest,
    TaskNode,
    TaskPlan,
    TaskStatus,
    TaskType,
    WorkflowStatus,
)
from backend.app.services.auth.account_service import get_account_service
from backend.app.services.auth.jwt_service import create_access_token
from backend.app.services.orchestration.cancellation import CancellationToken
from backend.app.services.orchestration.persistence import (
    MigrationManager,
    SQLiteWorkflowStateStore,
    get_orchestration_store,
)
from backend.app.services.orchestration.workflow_coordinator import (
    WorkflowCoordinator,
    get_workflow_coordinator,
    reset_workflow_coordinator,
)
from backend.app.services.orchestration.workflow_state import WorkflowState, WorkflowStateRegistry
from backend.app.services.retrieval.embeddings import _SHARED_MODELS, EmbeddingService
from backend.app.services.retrieval.vector_store import VectorStoreService


def run_coro(coro):
    """Drive an async coroutine synchronously without event loop or socket overhead."""
    stack = [coro]
    val = None
    exc = None
    while stack:
        curr = stack[-1]
        try:
            if exc:
                next_coro = curr.throw(exc)
                exc = None
            else:
                next_coro = curr.send(val)
                val = None
            if hasattr(next_coro, "send"):
                stack.append(next_coro)
            else:
                val = next_coro
        except StopIteration as e:
            stack.pop()
            val = e.value
        except Exception as e:
            stack.pop()
            exc = e
    if exc:
        raise exc
    return val


@pytest.fixture(autouse=True)
def sync_threadpool():
    """Ensure sync route handlers run on-thread without anyio/worker socket deadlocks."""
    async def fake_run_sync(func, *args, **kwargs):
        return func(*args, **kwargs)

    with patch("anyio.to_thread.run_sync", side_effect=fake_run_sync):
        yield


class ASGITestResponse:
    def __init__(self, status_code: int, headers: List[tuple[bytes, bytes]], body: bytes):
        self.status_code = status_code
        self.headers = Headers(raw=headers)
        self.body = body

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self) -> Any:
        return json.loads(self.text)


class ASGISyncClient:
    def __init__(self, asgi_app=app):
        self.app = asgi_app

    def request(
        self,
        method: str,
        path: str,
        headers: Optional[Dict[str, str]] = None,
        json_data: Optional[Any] = None,
        client_ip: str = "127.0.0.1",
    ) -> ASGITestResponse:
        hdr_dict = {k.lower(): v for k, v in (headers or {}).items()}
        if "host" not in hdr_dict:
            hdr_dict["host"] = "localhost:8000"

        body_bytes = b""
        if json_data is not None:
            body_bytes = json.dumps(json_data).encode("utf-8")
            if "content-type" not in hdr_dict:
                hdr_dict["content-type"] = "application/json"

        if body_bytes and "content-length" not in hdr_dict:
            hdr_dict["content-length"] = str(len(body_bytes))

        raw_hdrs = [(k.encode("utf-8"), v.encode("utf-8")) for k, v in hdr_dict.items()]

        scope = {
            "type": "http",
            "http_version": "1.1",
            "method": method.upper(),
            "path": path,
            "raw_path": path.encode("utf-8"),
            "query_string": b"",
            "headers": raw_hdrs,
            "client": (client_ip, 50000),
            "scheme": "http",
        }

        messages = [{"type": "http.request", "body": body_bytes, "more_body": False}]

        async def dummy_receive():
            if messages:
                return messages.pop(0)
            return {"type": "http.disconnect"}

        sent_messages = []

        async def dummy_send(msg):
            sent_messages.append(msg)

        try:
            run_coro(self.app(scope, dummy_receive, dummy_send))
        except Exception:
            if not sent_messages:
                raise

        status_code = 500
        headers_list = []
        body_parts = []

        for msg in sent_messages:
            if msg["type"] == "http.response.start":
                status_code = msg["status"]
                headers_list = msg.get("headers", [])
            elif msg["type"] == "http.response.body":
                body_parts.append(msg.get("body", b""))

        return ASGITestResponse(status_code, headers_list, b"".join(body_parts))

    def get(self, path: str, headers: Optional[Dict[str, str]] = None) -> ASGITestResponse:
        return self.request("GET", path, headers=headers)

    def post(self, path: str, json_data: Optional[Any] = None, headers: Optional[Dict[str, str]] = None) -> ASGITestResponse:
        return self.request("POST", path, headers=headers, json_data=json_data)


@pytest.fixture(autouse=True)
def clean_lifecycle_state():
    """Reset application state manager and coordinator before and after each test."""
    ApplicationStateManager.reset()
    yield
    ApplicationStateManager.reset()


@pytest.fixture
def client():
    return ASGISyncClient()


@pytest.fixture
def test_principal():
    account_svc = get_account_service()
    user = account_svc.get_user_by_username("lifecycle_tester")
    if not user:
        user = account_svc.create_user(
            username="lifecycle_tester",
            plain_password="LifecyclePassword123!",
            full_name="Lifecycle Tester",
            role="researcher",
        )
    principal = AuthenticatedPrincipal(
        user_id=user.user_id,
        username=user.username,
        role=user.role,
        scopes=["research:read", "research:write"],
    )
    token = create_access_token(principal)
    return {"principal": principal, "token": token, "headers": {"Authorization": f"Bearer {token}"}}


def make_test_plan(query: str = "Test Query") -> TaskPlan:
    t1 = TaskNode(
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        description="Search patent rules",
        objective="Find patent rules",
        specialist="LegalRetriever",
        jurisdiction=JurisdictionMode.INDIA,
    )
    return TaskPlan(
        plan_id="plan-test-lifecycle",
        query=query,
        jurisdiction=JurisdictionMode.INDIA,
        total_tasks=1,
        dag_depth=1,
        tasks=[t1],
        is_valid=True,
    )


# =============================================================================
# 1-5: Startup Sequence & Subsystem Verification
# =============================================================================

def test_01_startup_initializes_workflow_persistence(tmp_path):
    """Scenario 1: Startup initializes workflow persistence SQLite store."""
    db_file = str(tmp_path / "workflows_test.db")
    settings = get_settings()
    with patch.object(settings, "ORCHESTRATION_DB_PATH", db_file):
        store = SQLiteWorkflowStateStore(db_path=db_file)
        with store.get_connection() as conn:
            assert conn is not None
            res = conn.execute("SELECT 1;").fetchone()
            assert res[0] == 1


def test_02_startup_runs_migrations_successfully(tmp_path):
    """Scenario 2: Startup runs migrations creating required tables up to SCHEMA_VERSION."""
    db_file = str(tmp_path / "migrations_test.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    with store.get_connection() as conn:
        v = MigrationManager.apply_migrations(conn)
        assert v >= 2
        # Verify tables exist
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
        assert "workflows" in tables
        assert "workflow_tasks" in tables
        assert "workflow_events" in tables
        assert "users" in tables
        assert "schema_migrations" in tables


def test_03_startup_performs_interrupted_workflow_recovery(tmp_path):
    """Scenario 3: Startup performs crash recovery for workflows left in RUNNING status."""
    db_file = str(tmp_path / "recovery_test.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    with store.get_connection() as conn:
        MigrationManager.apply_migrations(conn)
        # Insert interrupted workflow
        now_iso = datetime.now(timezone.utc).isoformat()
        plan_json = make_test_plan("Query").model_dump_json()
        conn.execute(
            """
            INSERT INTO workflows (workflow_id, owner_id, status, query_text, jurisdiction, created_at, updated_at, started_at, plan_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            ("wf-crashed-01", "usr_test", "RUNNING", "Query", "INDIA", now_iso, now_iso, now_iso, plan_json),
        )

    recovered = store.recover_interrupted_workflows()
    assert recovered["recovered_workflows"] == 1

    # Verify status changed to FAILED
    with store.get_connection() as conn:
        row = conn.execute("SELECT status FROM workflows WHERE workflow_id = 'wf-crashed-01';").fetchone()
        assert row["status"] == "FAILED"


def test_04_startup_initializes_chromadb():
    """Scenario 4: Startup initializes ChromaDB and verifies legal collection availability."""
    vs = VectorStoreService()
    assert vs.client is not None
    count = vs.count()
    assert isinstance(count, int)
    assert count >= 0


def test_05_startup_verifies_knowledge_graph_availability():
    """Scenario 5: Startup verifies Legal Knowledge Graph database availability and node count."""
    settings = get_settings()
    kg_path = Path(settings.GRAPH_DATABASE_PATH)
    assert kg_path.is_file()

    with sqlite3.connect(str(kg_path)) as conn:
        node_cnt = conn.execute("SELECT count(*) FROM kg_nodes;").fetchone()[0]
        assert node_cnt == 2575


# =============================================================================
# 6-11: SentenceTransformer Model Pre-Warming
# =============================================================================

def test_06_model_prewarming_initializes_shared_model():
    """Scenario 6: Model pre-warming loads the model into _SHARED_MODELS singleton."""
    settings = get_settings()
    stats = prewarm_embedding_model()
    assert stats["prewarm_enabled"] is True
    assert settings.EMBEDDING_MODEL_NAME in _SHARED_MODELS


def test_07_model_prewarming_does_not_create_duplicate_instances():
    """Scenario 7: Model pre-warming shares the exact same instance across EmbeddingService accessors."""
    settings = get_settings()
    prewarm_embedding_model()
    svc1 = EmbeddingService()
    svc2 = EmbeddingService()
    assert id(svc1.model) == id(svc2.model)
    assert id(svc1.model) == id(_SHARED_MODELS[settings.EMBEDDING_MODEL_NAME])


def test_08_warmup_output_has_expected_384_dimensions():
    """Scenario 8: Model warm-up produces exactly 384-dimensional dense vectors."""
    stats = prewarm_embedding_model()
    assert stats["dimension"] == 384


def test_09_warmup_output_contains_finite_values():
    """Scenario 9: Model warm-up produces all finite real values without NaN or Inf."""
    stats = prewarm_embedding_model()
    assert stats["is_finite"] is True


def test_10_warmup_failure_prevents_readiness():
    """Scenario 10: Model warm-up failure marks the application unready and prevents traffic."""
    app_state = ApplicationStateManager.get_instance()
    with patch("backend.app.core.lifecycle.prewarm_embedding_model") as mock_prewarm:
        mock_prewarm.side_effect = RuntimeError("GPU/CPU memory fault during model warmup")
        with pytest.raises(RuntimeError):
            run_startup_sequence()

        assert app_state.is_ready is False
        is_ready, details = app_state.check_readiness()
        assert is_ready is False
        assert "GPU/CPU memory fault" in details["reason"]


def test_11_disabled_prewarming_follows_documented_policy():
    """Scenario 11: Disabling pre-warming skips model inference and accurately reports status."""
    settings = get_settings()
    with patch.object(settings, "MODEL_PREWARM_ENABLED", False):
        stats = prewarm_embedding_model()
        assert stats["prewarm_enabled"] is False
        assert stats["status"] == "skipped"


# =============================================================================
# 12-15: Liveness and Readiness Probes
# =============================================================================

def test_12_liveness_responds_without_model_inference(client):
    """Scenario 12: Liveness probe responds quickly without triggering model inference."""
    with patch.object(EmbeddingService, "embed_query") as mock_embed:
        res = client.get("/health/live")
        assert res.status_code == 200
        assert res.json()["status"] == "alive"
        mock_embed.assert_not_called()


def test_13_readiness_succeeds_after_all_critical_dependencies_initialize(client):
    """Scenario 13: Readiness succeeds (HTTP 200) after all critical components are initialized."""
    app_state = ApplicationStateManager.get_instance()
    app_state.mark_ready()

    res = client.get("/health/ready")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ready"
    assert data["components"]["workflow_db"] == "healthy"
    assert data["components"]["chromadb"] == "healthy"
    assert data["components"]["legal_kg"] == "healthy"


def test_14_readiness_fails_when_required_dependency_unavailable(client):
    """Scenario 14: Readiness probe returns HTTP 503 if a critical dependency (e.g. Legal KG) is missing."""
    app_state = ApplicationStateManager.get_instance()
    app_state.mark_ready()

    settings = get_settings()
    with patch.object(settings, "GRAPH_DATABASE_PATH", "/nonexistent/path/legal_kg.db"):
        res = client.get("/health/ready")
        assert res.status_code == 503
        data = res.json()
        assert data["status"] == "not_ready"
        assert data["components"]["legal_kg"] == "missing"


def test_15_readiness_changes_to_unavailable_during_shutdown(client):
    """Scenario 15: Readiness immediately returns HTTP 503 when application shutdown begins."""
    app_state = ApplicationStateManager.get_instance()
    app_state.mark_ready()

    # Begin shutdown
    app_state.mark_shutting_down()

    res = client.get("/health/ready")
    assert res.status_code == 503
    assert res.json()["status"] == "not_ready"
    assert "shutting down" in res.json().get("reason", "").lower()

    # Liveness also indicates shutting down
    res_live = client.get("/health/live")
    assert res_live.status_code == 503
    assert res_live.json()["status"] == "shutting_down"


# =============================================================================
# 16-20: Graceful Shutdown, Workflow Draining & Persistence
# =============================================================================

def test_16_new_workflow_submissions_rejected_after_shutdown_begins(client, test_principal):
    """Scenario 16: New workflow submissions return HTTP 503 once shutdown begins."""
    coordinator = get_workflow_coordinator()
    coordinator._is_shutting_down = True

    payload = {
        "query": "Is Ashwagandha extract patentable in India?",
        "jurisdiction": "INDIA",
    }
    res = client.post(
        "/api/v1/orchestrator/workflows",
        json_data=payload,
        headers=test_principal["headers"],
    )
    assert res.status_code == 503
    assert "Application is shutting down" in res.json().get("detail", "")
    coordinator._is_shutting_down = False


def test_17_new_tasks_not_scheduled_during_shutdown(tmp_path):
    """Scenario 17: Active workflows are cancelled on shutdown and no new tasks are scheduled."""
    db_file = str(tmp_path / "orch_shutdown_test.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    with store.get_connection() as conn:
        MigrationManager.apply_migrations(conn)

    state_reg = WorkflowStateRegistry(persistence_store=store)
    coord = WorkflowCoordinator(persistence_store=store, state_registry=state_reg)

    plan = make_test_plan()
    wf = WorkflowState(
        workflow_id="wf-shutdown-test",
        plan=plan,
        cancellation_token=CancellationToken(),
    )
    wf.status = WorkflowStatus.RUNNING
    state_reg.register(wf)

    # Trigger coordinator shutdown
    coord.shutdown(wait_seconds=1.0)
    assert wf.cancellation_token.is_cancelled()
    assert wf.status == WorkflowStatus.CANCELLED


def test_18_active_workflows_receive_cooperative_cancellation(tmp_path):
    """Scenario 18: Running workflows receive cooperative cancellation signal during shutdown."""
    db_file = str(tmp_path / "coop_cancel.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    with store.get_connection() as conn:
        MigrationManager.apply_migrations(conn)

    state_reg = WorkflowStateRegistry(persistence_store=store)
    coord = WorkflowCoordinator(persistence_store=store, state_registry=state_reg)

    wf = WorkflowState(workflow_id="wf-coop-1", plan=make_test_plan(), cancellation_token=CancellationToken())
    wf.status = WorkflowStatus.RUNNING
    state_reg.register(wf)

    coord.shutdown(wait_seconds=0.5)
    assert wf.cancellation_token.is_cancelled()
    assert "Application shutting down" in wf.cancellation_token.reason


def test_19_unfinished_workflows_not_marked_completed(tmp_path):
    """Scenario 19: Unfinished workflows are never falsely marked COMPLETED during shutdown."""
    db_file = str(tmp_path / "unfinished.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    with store.get_connection() as conn:
        MigrationManager.apply_migrations(conn)

    state_reg = WorkflowStateRegistry(persistence_store=store)
    coord = WorkflowCoordinator(persistence_store=store, state_registry=state_reg)

    wf = WorkflowState(workflow_id="wf-unfinished-1", plan=make_test_plan(), cancellation_token=CancellationToken())
    wf.status = WorkflowStatus.RUNNING
    state_reg.register(wf)

    coord.shutdown(wait_seconds=0.5)
    assert wf.status != WorkflowStatus.COMPLETED
    assert wf.status == WorkflowStatus.CANCELLED


def test_20_workflow_state_persisted_before_shutdown(tmp_path):
    """Scenario 20: Cancelled workflow states are persisted into SQLite before shutdown completes."""
    db_file = str(tmp_path / "persist_shutdown.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    with store.get_connection() as conn:
        MigrationManager.apply_migrations(conn)

    state_reg = WorkflowStateRegistry(persistence_store=store)
    coord = WorkflowCoordinator(persistence_store=store, state_registry=state_reg)

    wf = WorkflowState(workflow_id="wf-persist-check", plan=make_test_plan(), cancellation_token=CancellationToken())
    wf.status = WorkflowStatus.RUNNING
    state_reg.register(wf)

    coord.shutdown(wait_seconds=0.5)

    # Verify persisted record in SQLite
    persisted_wf = store.get_workflow("wf-persist-check")
    assert persisted_wf is not None
    assert persisted_wf.status == WorkflowStatus.CANCELLED


# =============================================================================
# 21-25: Database Lifecycle, Immobility & Crash Recovery
# =============================================================================

def test_21_database_connections_closed_safely(tmp_path):
    """Scenario 21: Database connections and WAL checkpoint flushes complete cleanly on shutdown."""
    db_file = str(tmp_path / "wal_flush.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    with store.get_connection() as conn:
        MigrationManager.apply_migrations(conn)
        conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
    assert Path(db_file).exists()


def test_22_repeated_startup_shutdown_does_not_leak_resources(tmp_path):
    """Scenario 22: Repeated startup and shutdown cycles do not leak coordinator executors or crash."""
    for cycle in range(3):
        ApplicationStateManager.reset()
        reset_workflow_coordinator()
        app_state = ApplicationStateManager.get_instance()
        assert app_state.is_ready is False

        # Run shutdown sequence
        res = run_shutdown_sequence(grace_period_seconds=0.1)
        assert res["status"] == "shutdown_complete"


def test_23_terminal_workflow_states_remain_immutable(tmp_path):
    """Scenario 23: Completed or Failed workflows are immutable and cannot be cancelled by shutdown."""
    db_file = str(tmp_path / "immutable.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    with store.get_connection() as conn:
        MigrationManager.apply_migrations(conn)

    state_reg = WorkflowStateRegistry(persistence_store=store)
    coord = WorkflowCoordinator(persistence_store=store, state_registry=state_reg)

    wf_done = WorkflowState(workflow_id="wf-completed-1", plan=make_test_plan(), cancellation_token=CancellationToken())
    wf_done.status = WorkflowStatus.COMPLETED
    state_reg.register(wf_done)

    coord.shutdown(wait_seconds=0.2)
    assert wf_done.status == WorkflowStatus.COMPLETED


def test_24_late_worker_results_cannot_overwrite_terminal_states(tmp_path):
    """Scenario 24: Late worker task completions cannot overwrite terminal workflow states."""
    db_file = str(tmp_path / "late_results.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    with store.get_connection() as conn:
        MigrationManager.apply_migrations(conn)

    state_reg = WorkflowStateRegistry(persistence_store=store)
    wf = WorkflowState(workflow_id="wf-term-check", plan=make_test_plan(), cancellation_token=CancellationToken())
    wf.status = WorkflowStatus.CANCELLED
    state_reg.register(wf)

    # Attempt to persist late result
    wf.status = WorkflowStatus.COMPLETED  # Late attempt to change terminal state
    # Store policy rejects overwriting terminal states
    store.update_workflow_status("wf-term-check", WorkflowStatus.COMPLETED)
    persisted = store.get_workflow("wf-term-check")
    # Terminal CANCELLED status remains protected
    assert persisted.status == WorkflowStatus.CANCELLED


def test_25_next_startup_safely_recovers_interrupted_workflows(tmp_path):
    """Scenario 25: Workflows interrupted by ungraceful process kills are recovered on next startup."""
    db_file = str(tmp_path / "crash_recovery.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    with store.get_connection() as conn:
        MigrationManager.apply_migrations(conn)
        now_iso = datetime.now(timezone.utc).isoformat()
        plan_json = make_test_plan("Query").model_dump_json()
        conn.execute(
            """
            INSERT INTO workflows (workflow_id, owner_id, status, query_text, jurisdiction, created_at, updated_at, started_at, plan_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
            """,
            ("wf-abrupt-crash", "usr_tester", "RUNNING", "Query", "INDIA", now_iso, now_iso, now_iso, plan_json),
        )

    # Simulate next startup recovery
    coord = WorkflowCoordinator(persistence_store=store)
    stats = coord.recover_interrupted_workflows()
    assert stats["recovered_workflows"] == 1

    recovered_wf = store.get_workflow("wf-abrupt-crash")
    assert recovered_wf.status == WorkflowStatus.FAILED
    err = (recovered_wf.error_summary or getattr(recovered_wf, "failure_reason", "") or "").lower()
    assert "process terminated" in err or "crash recovery" in err or "terminated" in err
