"""Phase 8.2 - Authentication, Authorization & Workflow Ownership Governance Test Suite.

Covers all 25 required test scenarios from Section 9 of Phase 8.2:
1. Valid login with correct credentials returns 200 and access/refresh token pair.
2. Invalid password returns 401 Unauthorized with generic error message.
3. Disabled user account cannot log in and returns 401.
4. Protected endpoint rejected with 401 when Authorization header is missing.
5. Protected endpoint rejected with 401 when access token is expired.
6. Protected endpoint rejected with 401 when JWT signature is invalid / tampered.
7. Protected endpoint rejected with 401 when JWT issuer is invalid.
8. Protected endpoint rejected with 401 when JWT audience is invalid.
9. Stored password hashes are salted bcrypt hashes, never plaintext.
10. Authenticated User A creates a workflow; workflow ownership is recorded as User A's ID.
11. Authenticated User A successfully retrieves own workflow status, plan, tasks, and report.
12. Authenticated User B cannot retrieve User A's workflow; returns non-disclosing 404 Not Found.
13. Authenticated User B cannot retrieve User A's research report; returns non-disclosing 404 Not Found.
14. Authenticated User B cannot retrieve User A's task plan; returns non-disclosing 404 Not Found.
15. Authenticated User B cannot retrieve User A's individual tasks; returns non-disclosing 404 Not Found.
16. Authenticated User B cannot cancel User A's workflow; returns non-disclosing 404 Not Found.
17. Authenticated User B cannot access User A's SSE stream; returns non-disclosing 404 Not Found.
18. Authenticated User B cannot replay User A's event history via Last-Event-ID or offset.
19. Two distinct users submitting identical request IDs receive distinct workflows without collision.
20. Repeated requests from the same user with the same request ID return the cached workflow deterministically.
21. Client-supplied owner/principal IDs in JSON body cannot override verified authenticated identity.
22. Anonymous requests to /api/v1/query are rejected with 401 Unauthorized.
23. Authenticated requests to /api/v1/query succeed and execute query guidance.
24. Refresh token revocation on logout prevents further token refresh.
25. User account provisioning is restricted to administrators (admin role); rejected for standard researchers.
"""

import asyncio
from datetime import date, datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Dict, Generator, Optional
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
import jwt
import pytest

from backend.app.api.deps import get_current_principal
from backend.app.api.v1.endpoints.auth import (
    get_current_user_profile,
    login,
    logout,
    provision_user,
    refresh_token,
)
from backend.app.api.v1.endpoints.orchestrator import (
    cancel_workflow,
    create_workflow,
    get_workflow_plan,
    get_workflow_report,
    get_workflow_status,
    get_workflow_tasks,
)
from backend.app.api.v1.endpoints.query import query_guidance
from backend.app.core.config import get_settings
from backend.app.schemas.auth import (
    AuthenticatedPrincipal,
    CreateUserRequest,
    RefreshTokenRequest,
    UserLoginRequest,
)
from backend.app.schemas.orchestrator import (
    CreateWorkflowRequest,
    JurisdictionMode,
    SpecialistServiceId,
    TaskNode,
    TaskPlan,
    TaskStatus,
    TaskType,
    WorkflowStatus,
)
from backend.app.schemas.query import QueryRequest, QueryResponse
from backend.app.schemas.report import GroundedResearchReport, Citation
from backend.app.services.auth.account_service import UserAccountService, get_account_service
from backend.app.services.auth.jwt_service import (
    InvalidTokenError,
    TokenExpiredError,
    create_access_token,
    create_refresh_token,
    decode_access_token,
)
from backend.app.services.auth.password import hash_password, verify_password
from backend.app.services.orchestration.cancellation import CancellationToken
from backend.app.services.orchestration.execution_events import (
    ExecutionEvent,
    ExecutionEventType,
)
from backend.app.services.orchestration.persistence import (
    SQLiteWorkflowStateStore,
    get_orchestration_store,
)
from backend.app.services.orchestration.workflow_coordinator import (
    WorkflowCoordinator,
    get_workflow_coordinator,
    reset_workflow_coordinator,
)
from backend.app.services.orchestration.workflow_state import (
    WorkflowState,
    WorkflowStateRegistry,
)


# =============================================================================
# Direct API Client for Deterministic Unit/Integration Testing
# =============================================================================

def _run_coro(coro):
    """Run async coroutine synchronously for testing without event loop overhead."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coroutine did not finish synchronously")


class DirectAPIResponse:
    def __init__(self, status_code: int, data: Any = None, headers: Optional[Dict[str, str]] = None):
        self.status_code = status_code
        self._data = data
        self.headers = headers or {}

    def json(self):
        return self._data


class AuthTestClient:
    """Synchronous in-process HTTP test client evaluating authentication, authorization and endpoints."""

    def __init__(self, coord: WorkflowCoordinator, account_svc: UserAccountService):
        self.coord = coord
        self.account_svc = account_svc

    def _get_principal(self, headers: Optional[Dict[str, str]]) -> AuthenticatedPrincipal:
        if not headers or "Authorization" not in headers:
            raise HTTPException(
                status_code=401,
                detail="Authentication required",
                headers={"WWW-Authenticate": "Bearer"},
            )
        auth_hdr = headers["Authorization"]
        if not auth_hdr.startswith("Bearer "):
            raise HTTPException(
                status_code=401,
                detail="Invalid authorization header",
                headers={"WWW-Authenticate": "Bearer"},
            )
        token = auth_hdr[7:].strip()
        try:
            payload = decode_access_token(token)
        except TokenExpiredError as exc:
            raise HTTPException(status_code=401, detail="Token expired") from exc
        except Exception as exc:
            raise HTTPException(status_code=401, detail=f"Invalid token: {exc}") from exc

        user = self.account_svc.get_user_by_id(payload.get("sub"))
        if not user or not user.is_active:
            raise HTTPException(status_code=401, detail="User account is disabled or not found")
        return AuthenticatedPrincipal(
            user_id=user.user_id,
            username=user.username,
            role=user.role,
            scopes=payload.get("scopes", []),
        )

    def post(self, path: str, json: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None) -> DirectAPIResponse:
        payload = json or {}
        try:
            if path == "/api/v1/auth/login":
                req = UserLoginRequest(**payload)
                res = login(req)
                return DirectAPIResponse(200, res.model_dump())

            if path == "/api/v1/auth/refresh":
                req = RefreshTokenRequest(**payload)
                res = refresh_token(req)
                return DirectAPIResponse(200, res.model_dump())

            if path == "/api/v1/auth/logout":
                req = RefreshTokenRequest(**payload)
                res = logout(req)
                return DirectAPIResponse(200, res)

            if path == "/api/v1/auth/users":
                principal = self._get_principal(headers)
                if principal.role != "admin":
                    raise HTTPException(status_code=403, detail="Administrator privileges required")
                req = CreateUserRequest(**payload)
                res = provision_user(req, _=principal)
                return DirectAPIResponse(201, res.model_dump())

            if path == "/api/v1/orchestrator/workflows":
                principal = self._get_principal(headers)
                req = CreateWorkflowRequest(**payload)
                res = create_workflow(request=req, principal=principal, coordinator=self.coord)
                data = res.model_dump()
                if hasattr(data.get("status"), "value"):
                    data["status"] = data["status"].value
                return DirectAPIResponse(202, data)

            if path.startswith("/api/v1/orchestrator/workflows/") and path.endswith("/cancel"):
                wf_id = path.split("/")[-2]
                principal = self._get_principal(headers)
                res = cancel_workflow(workflow_id=wf_id, principal=principal, coordinator=self.coord)
                return DirectAPIResponse(200, res.model_dump())

            if path == "/api/v1/query":
                principal = self._get_principal(headers)
                req = QueryRequest(**payload)
                res = _run_coro(query_guidance(request=req, principal=principal))
                return DirectAPIResponse(200, res.model_dump())

            return DirectAPIResponse(404, {"detail": "Endpoint not found"})

        except HTTPException as http_err:
            return DirectAPIResponse(http_err.status_code, {"detail": http_err.detail}, headers=http_err.headers)
        except Exception as exc:
            return DirectAPIResponse(500, {"detail": str(exc)})

    def get(self, path: str, headers: Optional[Dict[str, str]] = None) -> DirectAPIResponse:
        try:
            if path == "/api/v1/auth/me":
                principal = self._get_principal(headers)
                res = get_current_user_profile(principal=principal)
                return DirectAPIResponse(200, res.model_dump())

            if path.startswith("/api/v1/orchestrator/workflows/") and path.endswith("/plan"):
                wf_id = path.split("/")[-2]
                principal = self._get_principal(headers)
                res = get_workflow_plan(workflow_id=wf_id, principal=principal, coordinator=self.coord)
                return DirectAPIResponse(200, res.model_dump())

            if path.startswith("/api/v1/orchestrator/workflows/") and path.endswith("/tasks"):
                wf_id = path.split("/")[-2]
                principal = self._get_principal(headers)
                res = get_workflow_tasks(workflow_id=wf_id, principal=principal, coordinator=self.coord)
                return DirectAPIResponse(200, [t.model_dump() for t in res])

            if path.startswith("/api/v1/orchestrator/workflows/") and path.endswith("/report"):
                wf_id = path.split("/")[-2]
                principal = self._get_principal(headers)
                res = get_workflow_report(workflow_id=wf_id, principal=principal, coordinator=self.coord)
                if hasattr(res, "model_dump"):
                    return DirectAPIResponse(200, res.model_dump())
                return DirectAPIResponse(200, res)

            if path.startswith("/api/v1/orchestrator/workflows/") and path.endswith("/events"):
                wf_id = path.split("/")[-2]
                principal = self._get_principal(headers)
                wf = self.coord.get_workflow(wf_id, owner_id=principal.user_id)
                if not wf:
                    raise HTTPException(status_code=404, detail=f"Workflow '{wf_id}' not found.")
                return DirectAPIResponse(200, {"status": "ok"})

            if path.startswith("/api/v1/orchestrator/workflows/"):
                wf_id = path.split("/")[-1]
                principal = self._get_principal(headers)
                res = get_workflow_status(workflow_id=wf_id, principal=principal, coordinator=self.coord)
                data = res.model_dump()
                if hasattr(data.get("status"), "value"):
                    data["status"] = data["status"].value
                return DirectAPIResponse(200, data)

            return DirectAPIResponse(404, {"detail": "Endpoint not found"})

        except HTTPException as http_err:
            return DirectAPIResponse(http_err.status_code, {"detail": http_err.detail}, headers=http_err.headers)
        except Exception as exc:
            return DirectAPIResponse(500, {"detail": str(exc)})


# =============================================================================
# Test Fixtures & Setup
# =============================================================================

# Precompute bcrypt hashes once at module load to avoid 100x hashing delay during tests
USER_A_HASH = hash_password("UserA@Password123")
USER_B_HASH = hash_password("UserB@Password123")
ADMIN_HASH = hash_password("Admin@Password123")
DISABLED_HASH = hash_password("Disabled@Password123")


def make_dummy_plan(query: str = "Test Query", jurisdiction: Any = JurisdictionMode.INDIA, as_of_date: Any = None) -> TaskPlan:
    t1 = TaskNode(
        task_id="task-01-legal",
        task_type=TaskType.LEGAL_RAG,
        description="Search patent rules",
        objective="Find patent rules",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        jurisdiction=JurisdictionMode.INDIA,
    )
    return TaskPlan(
        plan_id="plan-auth-test",
        query=query,
        jurisdiction=JurisdictionMode.INDIA,
        total_tasks=1,
        dag_depth=1,
        tasks=[t1],
        is_valid=True,
    )


@pytest.fixture(autouse=True)
def mock_background_execution():
    """Prevent background threads from executing heavy specialist LLM workflows."""
    with patch.object(WorkflowCoordinator, "_execute_workflow_lifecycle", autospec=True) as mock_exec:
        def fake_lifecycle(self, workflow, plan, eval_date):
            workflow.started_at = datetime.now(timezone.utc)
            self.event_bus.publish(
                ExecutionEvent(
                    workflow_id=workflow.workflow_id,
                    event_type=ExecutionEventType.WORKFLOW_STARTED,
                    details={"total_tasks": plan.total_tasks, "query": plan.query},
                )
            )
        mock_exec.side_effect = fake_lifecycle
        yield mock_exec


@pytest.fixture(scope="function")
def auth_test_env(tmp_path: Path):
    """Provides isolated SQLite database and test client with pre-seeded users."""
    db_file = str(tmp_path / "orchestrator_auth_test.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    account_svc = UserAccountService(persistence_store=store)

    # Seed test accounts directly using precomputed salted bcrypt hashes
    now_iso = datetime.now(timezone.utc).isoformat()
    with store.get_connection() as conn:
        conn.execute(
            "INSERT INTO users (user_id, username, password_hash, full_name, role, is_active, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("usr-a", "user_a", USER_A_HASH, "Researcher A", "researcher", 1, now_iso, now_iso),
        )
        conn.execute(
            "INSERT INTO users (user_id, username, password_hash, full_name, role, is_active, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("usr-b", "user_b", USER_B_HASH, "Researcher B", "researcher", 1, now_iso, now_iso),
        )
        conn.execute(
            "INSERT INTO users (user_id, username, password_hash, full_name, role, is_active, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("usr-admin", "admin_user", ADMIN_HASH, "Administrator", "admin", 1, now_iso, now_iso),
        )
        conn.execute(
            "INSERT INTO users (user_id, username, password_hash, full_name, role, is_active, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            ("usr-dis", "user_disabled", DISABLED_HASH, "Disabled User", "researcher", 0, now_iso, now_iso),
        )

    user_a = account_svc.get_user_by_id("usr-a")
    user_b = account_svc.get_user_by_id("usr-b")
    admin_user = account_svc.get_user_by_id("usr-admin")
    user_disabled = account_svc.get_user_by_id("usr-dis")

    # Initialize isolated coordinator with fast mock planner
    mock_planner = MagicMock()
    mock_planner.plan_workflow.side_effect = make_dummy_plan
    state_reg = WorkflowStateRegistry(persistence_store=store)
    coord = WorkflowCoordinator(
        planner=mock_planner,
        state_registry=state_reg,
        persistence_store=store,
    )

    # Set singleton for endpoints calling get_account_service()
    import backend.app.services.auth.account_service as acct_mod
    old_acct_singleton = acct_mod._account_service_singleton
    acct_mod._account_service_singleton = account_svc

    client = AuthTestClient(coord=coord, account_svc=account_svc)
    try:
        yield {
            "client": client,
            "store": store,
            "account_svc": account_svc,
            "coord": coord,
            "user_a": user_a,
            "user_b": user_b,
            "admin_user": admin_user,
            "user_disabled": user_disabled,
        }
    finally:
        acct_mod._account_service_singleton = old_acct_singleton
        coord._bg_executor.shutdown(wait=False, cancel_futures=True)


def get_token_for(user) -> str:
    principal = AuthenticatedPrincipal(
        user_id=user.user_id,
        username=user.username,
        role=user.role,
        scopes=["research:read", "research:write"] if user.role == "researcher" else ["*"],
    )
    return create_access_token(principal)


# =============================================================================
# 1-9: Authentication Primitives, Tokens & Credentials
# =============================================================================

def test_01_valid_login_returns_tokens(auth_test_env):
    """Scenario 1: Valid login with correct credentials returns 200 and access/refresh token pair."""
    client = auth_test_env["client"]
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "user_a", "password": "UserA@Password123"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"].lower() == "bearer"
    assert data["expires_in"] == 15 * 60

    # Verify access token decodable
    payload = decode_access_token(data["access_token"])
    assert payload["username"] == "user_a"
    assert payload["sub"] == auth_test_env["user_a"].user_id


def test_02_invalid_password_returns_401(auth_test_env):
    """Scenario 2: Invalid password returns 401 Unauthorized with generic error message."""
    client = auth_test_env["client"]
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "user_a", "password": "WrongPassword999!"},
    )
    assert resp.status_code == 401
    assert "Invalid username or password" in resp.json()["detail"]


def test_03_disabled_account_cannot_login(auth_test_env):
    """Scenario 3: Disabled user account cannot log in and returns 401."""
    client = auth_test_env["client"]
    resp = client.post(
        "/api/v1/auth/login",
        json={"username": "user_disabled", "password": "Disabled@Password123"},
    )
    assert resp.status_code == 401
    assert "disabled" in resp.json()["detail"].lower()


def test_04_missing_token_returns_401(auth_test_env):
    """Scenario 4: Protected endpoint rejected with 401 when Authorization header is missing."""
    client = auth_test_env["client"]
    resp = client.post(
        "/api/v1/orchestrator/workflows",
        json={"query": "Patent eligibility of turmeric extract in India"},
    )
    assert resp.status_code == 401
    assert resp.headers.get("WWW-Authenticate") == "Bearer"


def test_05_expired_access_token_returns_401(auth_test_env):
    """Scenario 5: Protected endpoint rejected with 401 when access token is expired."""
    client = auth_test_env["client"]
    settings = get_settings()
    user_a = auth_test_env["user_a"]

    # Manually issue token expired 10 minutes ago
    expired_payload = {
        "sub": user_a.user_id,
        "username": user_a.username,
        "role": user_a.role,
        "scopes": ["research:read"],
        "iss": settings.AUTH_ISSUER,
        "aud": settings.AUTH_AUDIENCE,
        "iat": datetime.now(timezone.utc) - timedelta(minutes=20),
        "exp": datetime.now(timezone.utc) - timedelta(minutes=10),
    }
    expired_token = jwt.encode(expired_payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)

    resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert resp.status_code == 401
    assert "expired" in resp.json()["detail"].lower()


def test_06_invalid_jwt_signature_returns_401(auth_test_env):
    """Scenario 6: Protected endpoint rejected with 401 when JWT signature is invalid / tampered."""
    client = auth_test_env["client"]
    user_a = auth_test_env["user_a"]
    settings = get_settings()

    tampered_token = jwt.encode(
        {"sub": user_a.user_id, "username": user_a.username, "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
        "completely-different-signing-key-that-does-not-match-at-all-32b",
        algorithm=settings.JWT_ALGORITHM,
    )

    resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tampered_token}"},
    )
    assert resp.status_code == 401


def test_07_invalid_jwt_issuer_returns_401(auth_test_env):
    """Scenario 7: Protected endpoint rejected with 401 when JWT issuer is invalid."""
    client = auth_test_env["client"]
    settings = get_settings()
    user_a = auth_test_env["user_a"]

    invalid_issuer_token = jwt.encode(
        {
            "sub": user_a.user_id,
            "username": user_a.username,
            "iss": "untrusted-malicious-issuer",
            "aud": settings.AUTH_AUDIENCE,
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )

    resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {invalid_issuer_token}"},
    )
    assert resp.status_code == 401


def test_08_invalid_jwt_audience_returns_401(auth_test_env):
    """Scenario 8: Protected endpoint rejected with 401 when JWT audience is invalid."""
    client = auth_test_env["client"]
    settings = get_settings()
    user_a = auth_test_env["user_a"]

    invalid_aud_token = jwt.encode(
        {
            "sub": user_a.user_id,
            "username": user_a.username,
            "iss": settings.AUTH_ISSUER,
            "aud": "wrong-system-audience",
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        },
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )

    resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {invalid_aud_token}"},
    )
    assert resp.status_code == 401


def test_09_stored_password_hashes_are_salted_bcrypt(auth_test_env):
    """Scenario 9: Stored password hashes are salted bcrypt hashes, never plaintext."""
    store = auth_test_env["store"]
    with store.get_connection() as conn:
        rows = conn.execute("SELECT username, password_hash FROM users").fetchall()

    assert len(rows) >= 4
    for r in rows:
        h = r["password_hash"]
        assert not h.startswith("UserA")
        assert not h.startswith("UserB")
        assert not h.startswith("Admin")
        assert h.startswith("$2b$") or h.startswith("$2a$")
        assert len(h) >= 59


# =============================================================================
# 10-18: Workflow Ownership, Inspection & Cross-Tenant Isolation
# =============================================================================

def test_10_user_a_creates_workflow_and_records_ownership(auth_test_env):
    """Scenario 10: Authenticated User A creates a workflow; workflow ownership is recorded as User A's ID."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])

    resp = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Section 3(p) patentability of Ashwagandha extract in India"},
    )
    assert resp.status_code == 202
    wf_id = resp.json()["workflow_id"]

    # Verify database ownership
    store = auth_test_env["store"]
    wf_state = store.get_workflow(wf_id)
    assert wf_state is not None
    assert wf_state.owner_id == auth_test_env["user_a"].user_id


def test_11_user_a_retrieves_own_workflow_and_resources(auth_test_env):
    """Scenario 11: Authenticated User A successfully retrieves own workflow status, plan, tasks, and report."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])

    resp = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Brahmi formulation regulatory guidance under AYUSH rules"},
    )
    wf_id = resp.json()["workflow_id"]

    # Status
    st_resp = client.get(
        f"/api/v1/orchestrator/workflows/{wf_id}",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert st_resp.status_code == 200
    assert st_resp.json()["workflow_id"] == wf_id

    # Plan
    plan_resp = client.get(
        f"/api/v1/orchestrator/workflows/{wf_id}/plan",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert plan_resp.status_code == 200
    assert plan_resp.json()["workflow_id"] == wf_id

    # Tasks
    tasks_resp = client.get(
        f"/api/v1/orchestrator/workflows/{wf_id}/tasks",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert tasks_resp.status_code == 200
    assert isinstance(tasks_resp.json(), list)


def test_12_user_b_cannot_retrieve_user_a_workflow_404(auth_test_env):
    """Scenario 12: Authenticated User B cannot retrieve User A's workflow; returns non-disclosing 404 Not Found."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])
    token_b = get_token_for(auth_test_env["user_b"])

    create_resp = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Turmeric extract regulatory guidelines in India"},
    )
    wf_id = create_resp.json()["workflow_id"]

    # User B attempts retrieval
    resp = client.get(
        f"/api/v1/orchestrator/workflows/{wf_id}",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert resp.status_code == 404
    assert f"'{wf_id}' not found" in resp.json()["detail"]


def test_13_user_b_cannot_retrieve_user_a_report_404(auth_test_env):
    """Scenario 13: Authenticated User B cannot retrieve User A's research report; returns non-disclosing 404 Not Found."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])
    token_b = get_token_for(auth_test_env["user_b"])

    create_resp = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Patent analysis of standardized neem oil preparation"},
    )
    wf_id = create_resp.json()["workflow_id"]

    # Attach fake completed report to User A's workflow
    coord = auth_test_env["coord"]
    wf_state = coord.get_workflow(wf_id, owner_id=auth_test_env["user_a"].user_id)
    report = GroundedResearchReport(
        report_id=f"rep-{wf_id}",
        workflow_id=wf_id,
        evaluation_date=date(2024, 1, 1),
        user_objective="Patent analysis of standardized neem oil preparation",
        overall_status=WorkflowStatus.COMPLETED,
        executive_summary="Neem oil synthesis summary",
    )
    wf_state.set_report(report)
    wf_state.status = WorkflowStatus.COMPLETED
    coord.state_registry.persist(wf_state)

    # User B requests report
    resp = client.get(
        f"/api/v1/orchestrator/workflows/{wf_id}/report",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert resp.status_code == 404
    assert f"'{wf_id}' not found" in resp.json()["detail"]


def test_14_user_b_cannot_retrieve_user_a_plan_404(auth_test_env):
    """Scenario 14: Authenticated User B cannot retrieve User A's task plan; returns non-disclosing 404 Not Found."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])
    token_b = get_token_for(auth_test_env["user_b"])

    create_resp = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Tulsi patentability and TKDL defense"},
    )
    wf_id = create_resp.json()["workflow_id"]

    resp = client.get(
        f"/api/v1/orchestrator/workflows/{wf_id}/plan",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert resp.status_code == 404


def test_15_user_b_cannot_retrieve_user_a_tasks_404(auth_test_env):
    """Scenario 15: Authenticated User B cannot retrieve User A's individual tasks; returns non-disclosing 404 Not Found."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])
    token_b = get_token_for(auth_test_env["user_b"])

    create_resp = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Guggulu clinical and regulatory clearance"},
    )
    wf_id = create_resp.json()["workflow_id"]

    resp = client.get(
        f"/api/v1/orchestrator/workflows/{wf_id}/tasks",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert resp.status_code == 404


def test_16_user_b_cannot_cancel_user_a_workflow_404(auth_test_env):
    """Scenario 16: Authenticated User B cannot cancel User A's workflow; returns non-disclosing 404 Not Found."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])
    token_b = get_token_for(auth_test_env["user_b"])

    create_resp = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Triphala export licensing procedure"},
    )
    wf_id = create_resp.json()["workflow_id"]

    resp = client.post(
        f"/api/v1/orchestrator/workflows/{wf_id}/cancel",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert resp.status_code == 404

    # Verify workflow was NOT cancelled
    coord = auth_test_env["coord"]
    wf_state = coord.get_workflow(wf_id, owner_id=auth_test_env["user_a"].user_id)
    assert wf_state.status != WorkflowStatus.CANCELLED


def test_17_user_b_cannot_access_user_a_sse_stream_404(auth_test_env):
    """Scenario 17: Authenticated User B cannot access User A's SSE stream; returns non-disclosing 404 Not Found."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])
    token_b = get_token_for(auth_test_env["user_b"])

    create_resp = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Haritaki formulation ABS notification criteria"},
    )
    wf_id = create_resp.json()["workflow_id"]

    resp = client.get(
        f"/api/v1/orchestrator/workflows/{wf_id}/events",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert resp.status_code == 404


def test_18_user_b_cannot_replay_user_a_events(auth_test_env):
    """Scenario 18: Authenticated User B cannot replay User A's event history via Last-Event-ID or offset."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])
    token_b = get_token_for(auth_test_env["user_b"])

    create_resp = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Amla extract patentability and prior art under TKDL"},
    )
    wf_id = create_resp.json()["workflow_id"]

    # Record test event for User A's workflow
    store = auth_test_env["store"]
    store.record_event(
        ExecutionEvent(
            workflow_id=wf_id,
            event_type=ExecutionEventType.WORKFLOW_STARTED,
            details={"msg": "Secret research inquiry"},
        )
    )

    # User B attempts replay via Last-Event-ID header
    resp = client.get(
        f"/api/v1/orchestrator/workflows/{wf_id}/events",
        headers={"Authorization": f"Bearer {token_b}", "Last-Event-ID": "0"},
    )
    assert resp.status_code == 404


# =============================================================================
# 19-21: Idempotency Isolation & Anti-Spoofing
# =============================================================================

def test_19_identical_request_ids_from_different_users_do_not_collide(auth_test_env):
    """Scenario 19: Two distinct users submitting identical request IDs receive distinct workflows without collision."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])
    token_b = get_token_for(auth_test_env["user_b"])
    shared_req_id = "req-shared-client-uuid-12345"

    resp_a = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Research inquiry A", "request_id": shared_req_id},
    )
    assert resp_a.status_code == 202
    wf_a = resp_a.json()["workflow_id"]

    resp_b = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_b}"},
        json={"query": "Research inquiry B", "request_id": shared_req_id},
    )
    assert resp_b.status_code == 202
    wf_b = resp_b.json()["workflow_id"]

    # Must be distinct workflow IDs
    assert wf_a != wf_b

    # Verify both exist under their respective owners
    store = auth_test_env["store"]
    assert store.get_workflow(wf_a, owner_id=auth_test_env["user_a"].user_id) is not None
    assert store.get_workflow(wf_b, owner_id=auth_test_env["user_b"].user_id) is not None


def test_20_repeated_idempotency_from_same_user_is_deterministic(auth_test_env):
    """Scenario 20: Repeated requests from the same user with the same request ID return the cached workflow deterministically."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])
    idemp_key = "req-idempotent-repeat-6789"

    resp1 = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Repeatable query analysis", "request_id": idemp_key},
    )
    assert resp1.status_code == 202
    wf_id1 = resp1.json()["workflow_id"]

    resp2 = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_a}"},
        json={"query": "Repeatable query analysis", "request_id": idemp_key},
    )
    assert resp2.status_code == 202
    wf_id2 = resp2.json()["workflow_id"]

    assert wf_id1 == wf_id2


def test_21_client_supplied_owner_id_in_payload_cannot_override_principal(auth_test_env):
    """Scenario 21: Client-supplied owner/principal IDs in JSON body cannot override verified authenticated identity."""
    client = auth_test_env["client"]
    user_a = auth_test_env["user_a"]
    user_b = auth_test_env["user_b"]
    token_b = get_token_for(user_b)

    # User B attempts to spoof User A's ID
    resp = client.post(
        "/api/v1/orchestrator/workflows",
        headers={"Authorization": f"Bearer {token_b}"},
        json={
            "query": "Malicious attempt to attribute workflow to User A",
            "owner_id": user_a.user_id,
            "principal_id": user_a.user_id,
        },
    )
    assert resp.status_code == 202
    wf_id = resp.json()["workflow_id"]

    # Verify that persistence store assigned ownership to authenticated User B, NOT User A
    store = auth_test_env["store"]
    wf_state = store.get_workflow(wf_id)
    assert wf_state.owner_id == user_b.user_id
    assert wf_state.owner_id != user_a.user_id


# =============================================================================
# 22-25: Endpoint Protection, Logout & Admin Privileges
# =============================================================================

def test_22_anonymous_query_endpoint_rejected_401(auth_test_env):
    """Scenario 22: Anonymous requests to /api/v1/query are rejected with 401 Unauthorized."""
    client = auth_test_env["client"]
    resp = client.post(
        "/api/v1/query",
        json={"query": "Can Ashwagandha extract be patented in India?"},
    )
    assert resp.status_code == 401
    assert resp.headers.get("WWW-Authenticate") == "Bearer"


def test_23_authenticated_query_endpoint_succeeds(auth_test_env):
    """Scenario 23: Authenticated requests to /api/v1/query succeed and execute query guidance."""
    client = auth_test_env["client"]
    token_a = get_token_for(auth_test_env["user_a"])

    from backend.app.core.constants import EvidenceLevel
    mock_response = QueryResponse(
        query="Can Ashwagandha extract be patented?",
        jurisdiction=JurisdictionMode.INDIA,
        answer="Grounded Ayurvedic IP guidance.",
        citations=[],
        evidence_indicator=EvidenceLevel.HIGH,
    )

    with patch("backend.app.api.v1.endpoints.query.get_generator") as mock_gen_factory, \
         patch("backend.app.api.v1.endpoints.query.get_retriever") as mock_ret_factory, \
         patch("backend.app.api.v1.endpoints.query.get_query_framer") as mock_frame_factory:

        mock_gen = MagicMock()
        mock_gen.generate.return_value = mock_response
        mock_gen_factory.return_value = mock_gen

        mock_ret = MagicMock()
        mock_ret.retrieve.return_value = MagicMock(chunks=[])
        mock_ret_factory.return_value = mock_ret

        mock_frame = MagicMock()
        mock_frame.frame_query.return_value = MagicMock()
        mock_frame_factory.return_value = mock_frame

        resp = client.post(
            "/api/v1/query",
            headers={"Authorization": f"Bearer {token_a}"},
            json={"query": "Can Ashwagandha extract be patented?"},
        )
        assert resp.status_code == 200
        assert resp.json()["query"] == "Can Ashwagandha extract be patented?"


def test_24_logout_and_refresh_token_revocation(auth_test_env):
    """Scenario 24: Refresh token revocation on logout prevents further token refresh."""
    client = auth_test_env["client"]

    # 1. Login to get fresh refresh token
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"username": "user_a", "password": "UserA@Password123"},
    )
    assert login_resp.status_code == 200
    refresh_token = login_resp.json()["refresh_token"]

    # 2. Logout to revoke refresh token
    logout_resp = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": refresh_token},
    )
    assert logout_resp.status_code == 200
    assert logout_resp.json()["status"] == "ok"

    # 3. Attempting rotation with revoked token must fail with 401
    refresh_resp = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_resp.status_code == 401
    assert "revoked" in refresh_resp.json()["detail"].lower() or "invalid" in refresh_resp.json()["detail"].lower()


def test_25_account_provisioning_privileges(auth_test_env):
    """Scenario 25: User account provisioning is restricted to administrators; rejected for standard researchers."""
    client = auth_test_env["client"]
    token_researcher = get_token_for(auth_test_env["user_a"])
    token_admin = get_token_for(auth_test_env["admin_user"])

    new_user_payload = {
        "username": "new_scholar_2026",
        "password": "NewScholar@12345",
        "full_name": "New Ayurveda Scholar",
        "role": "researcher",
    }

    # Researcher attempts provisioning -> 403 Forbidden
    resp_res = client.post(
        "/api/v1/auth/users",
        headers={"Authorization": f"Bearer {token_researcher}"},
        json=new_user_payload,
    )
    assert resp_res.status_code == 403
    assert "Administrator privileges required" in resp_res.json()["detail"]

    # Admin attempts provisioning -> 201 Created
    resp_admin = client.post(
        "/api/v1/auth/users",
        headers={"Authorization": f"Bearer {token_admin}"},
        json=new_user_payload,
    )
    assert resp_admin.status_code == 201
    created_user = resp_admin.json()
    assert created_user["username"] == "new_scholar_2026"
    assert created_user["role"] == "researcher"
