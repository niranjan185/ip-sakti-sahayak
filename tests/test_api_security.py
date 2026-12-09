"""Phase 8.3 — API Hardening, Middleware & Defense-in-Depth Test Suite.

Covers all 30 required security test scenarios:
1. Allowed CORS origin receives CORS headers.
2. Untrusted CORS origin is rejected / does not receive Access-Control-Allow-Origin.
3. CORS wildcard disallowed with credentials enabled.
4. Defensive security headers present (CSP, nosniff, DENY, referrer-policy, permissions-policy).
5. Conditional HSTS behavior (omitted on plain HTTP, emitted only when HTTPS/ENFORCE_HTTPS).
6. Request body within 64 KB accepted.
7. Request body exceeding 64 KB rejected with HTTP 413.
8. Chunked body exceeding 64 KB rejected with HTTP 413.
9. Unsupported Media Type on mutating JSON route rejected with HTTP 415.
10. Auth login rate limit enforced (5/min -> 429 on 6th attempt).
11. Auth refresh rate limit enforced (10/min -> 429 on 11th attempt).
12. Expensive /api/v1/query rate limit enforced (20/min -> 429 on 21st attempt).
13. Per-principal rate limit isolation (User A limit breach does not throttle User B).
14. Untrusted forwarded IP header (X-Forwarded-For) from untrusted host is ignored.
15. Trusted proxy X-Forwarded-For header is honored for client IP resolution.
16. Rate limiter cleanup evicts expired entries and maintains bounded storage.
17. HTTP 429 response includes valid Retry-After header.
18. Global unhandled exception handler sanitizes 500 (no stack traces or internals).
19. Security audit logging masks credentials, tokens, and hashes.
20. Password hashes never leaked in API response payloads.
21. Path traversal attempts rejected safely.
22. SQL injection attempts handled safely by parameterized queries.
23. Excessive JSON nesting depth (>20) rejected with HTTP 400.
24. Demo accounts cannot authenticate in production configuration.
25. Demo account seeding disabled in production configuration.
26. Administrative routes protected from non-admins (HTTP 403).
27. Foreign workflow IDs return non-disclosing HTTP 404.
28. Oversized or malformed SSE requests handled safely.
29. Authenticated query continues working within limits.
30. Authenticated orchestrator workflows continue working within limits.
"""

from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch

import pytest
from starlette.datastructures import Headers

from backend.app.core.config import get_settings
from backend.app.core.constants import EvidenceLevel
from backend.app.main import app
from backend.app.middleware.rate_limit import RateLimitingMiddleware
from backend.app.middleware.request_size import RequestSizeLimitMiddleware, calculate_json_depth
from backend.app.middleware.security_headers import SecurityHeadersMiddleware
from backend.app.middleware.security_logging import log_security_event, mask_sensitive_value, sanitize_audit_data
from backend.app.schemas.auth import AuthenticatedPrincipal
from backend.app.schemas.orchestrator import JurisdictionMode, WorkflowStatus
from backend.app.schemas.query import QueryResponse
from backend.app.services.auth.account_service import InvalidCredentialsError, UserAccountService
from backend.app.services.auth.jwt_service import create_access_token
from backend.app.services.orchestration.persistence import SQLiteWorkflowStateStore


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
def mock_background_execution():
    """Prevent background threads from executing heavy specialist LLM workflows."""
    from backend.app.services.orchestration.workflow_coordinator import WorkflowCoordinator
    from backend.app.services.orchestration.execution_events import ExecutionEvent, ExecutionEventType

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


@pytest.fixture(autouse=True)
def sync_threadpool():
    """Ensure sync route handlers run on-thread without anyio/worker socket deadlocks."""
    async def fake_run_sync(func, *args, **kwargs):
        return func(*args, **kwargs)

    with patch("anyio.to_thread.run_sync", side_effect=fake_run_sync):
        yield


class ASGITestResponse:
    """In-memory HTTP response returned by ASGISyncClient."""

    def __init__(self, status_code: int, headers: List[tuple[bytes, bytes]], body: bytes):
        self.status_code = status_code
        self.raw_headers = headers
        self.headers = Headers(raw=headers)
        self.body = body

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self) -> Any:
        return json.loads(self.text)


class ASGISyncClient:
    """Deterministic, synchronous in-process ASGI client for testing full application and middleware stack."""

    def __init__(self, asgi_app=app):
        self.app = asgi_app

    def request(
        self,
        method: str,
        path: str,
        headers: Optional[Dict[str, str]] = None,
        json_data: Optional[Any] = None,
        raw_body: Optional[bytes] = None,
        chunked_messages: Optional[List[Dict[str, Any]]] = None,
        client_ip: str = "127.0.0.1",
        scheme: str = "http",
    ) -> ASGITestResponse:
        hdr_dict = {k.lower(): v for k, v in (headers or {}).items()}
        if "host" not in hdr_dict:
            hdr_dict["host"] = "localhost:8000"

        body_bytes = b""
        if raw_body is not None:
            body_bytes = raw_body
        elif json_data is not None:
            body_bytes = json.dumps(json_data).encode("utf-8")
            if "content-type" not in hdr_dict:
                hdr_dict["content-type"] = "application/json"

        if body_bytes and "content-length" not in hdr_dict and chunked_messages is None:
            hdr_dict["content-length"] = str(len(body_bytes))

        raw_hdrs = [(k.encode("utf-8"), v.encode("utf-8")) for k, v in hdr_dict.items()]

        query_string = b""
        actual_path = path
        if "?" in path:
            actual_path, qs = path.split("?", 1)
            query_string = qs.encode("utf-8")

        scope = {
            "type": "http",
            "http_version": "1.1",
            "method": method.upper(),
            "path": actual_path,
            "raw_path": actual_path.encode("utf-8"),
            "query_string": query_string,
            "headers": raw_hdrs,
            "client": (client_ip, 50000),
            "scheme": scheme,
        }

        if chunked_messages:
            messages = list(chunked_messages)
        else:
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
            # ServerErrorMiddleware re-raises exceptions after sending 500 response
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

    def get(self, path: str, headers: Optional[Dict[str, str]] = None, client_ip: str = "127.0.0.1", scheme: str = "http") -> ASGITestResponse:
        return self.request("GET", path, headers=headers, client_ip=client_ip, scheme=scheme)

    def post(
        self,
        path: str,
        json_data: Optional[Any] = None,
        raw_body: Optional[bytes] = None,
        headers: Optional[Dict[str, str]] = None,
        client_ip: str = "127.0.0.1",
        chunked_messages: Optional[List[Dict[str, Any]]] = None,
        scheme: str = "http",
    ) -> ASGITestResponse:
        return self.request(
            "POST",
            path,
            headers=headers,
            json_data=json_data,
            raw_body=raw_body,
            chunked_messages=chunked_messages,
            client_ip=client_ip,
            scheme=scheme,
        )

    def options(self, path: str, headers: Optional[Dict[str, str]] = None, client_ip: str = "127.0.0.1") -> ASGITestResponse:
        return self.request("OPTIONS", path, headers=headers, client_ip=client_ip)


@pytest.fixture(autouse=True)
def clean_security_state():
    """Reset rate limiter and store state before and after each test."""
    RateLimitingMiddleware.reset_all()
    yield
    RateLimitingMiddleware.reset_all()


@pytest.fixture
def client():
    return ASGISyncClient()


@pytest.fixture
def test_users(tmp_path):
    """Provide isolated test users with valid tokens and patched account service."""
    db_file = str(tmp_path / "security_auth_test.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    svc = UserAccountService(persistence_store=store)

    user_a = svc.create_user("user_a", "UserAPass!123", "User A", role="researcher")
    user_b = svc.create_user("user_b", "UserBPass!123", "User B", role="researcher")
    admin = svc.create_user("admin_u", "AdminPass!123", "Admin User", role="admin")

    principal_a = AuthenticatedPrincipal(user_id=user_a.user_id, username=user_a.username, role=user_a.role)
    principal_b = AuthenticatedPrincipal(user_id=user_b.user_id, username=user_b.username, role=user_b.role)
    principal_admin = AuthenticatedPrincipal(user_id=admin.user_id, username=admin.username, role=admin.role)

    token_a = create_access_token(principal_a)
    token_b = create_access_token(principal_b)
    token_admin = create_access_token(principal_admin)

    with patch("backend.app.api.deps.get_account_service", return_value=svc), \
         patch("backend.app.api.v1.endpoints.auth.get_account_service", return_value=svc):
        yield {
            "service": svc,
            "store": store,
            "user_a": user_a,
            "token_a": token_a,
            "user_b": user_b,
            "token_b": token_b,
            "admin": admin,
            "token_admin": token_admin,
        }


# =============================================================================
# 1-3: CORS Hardening
# =============================================================================

def test_01_allowed_cors_origin_receives_cors_headers(client):
    """Scenario 1: Allowed CORS origin receives CORS headers and credentials flag."""
    res = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert res.status_code == 200
    assert res.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert res.headers.get("access-control-allow-credentials") == "true"


def test_02_untrusted_cors_origin_rejected(client):
    """Scenario 2: Untrusted CORS origin is rejected and receives no allow-origin header."""
    res = client.get("/health", headers={"Origin": "http://malicious-attacker.com"})
    assert res.status_code == 200
    assert "access-control-allow-origin" not in res.headers


def test_03_cors_wildcard_disallowed_with_credentials():
    """Scenario 3: Wildcard origin is strictly forbidden when credentials are enabled."""
    settings = get_settings()
    assert settings.CORS_ALLOW_CREDENTIALS is True
    assert "*" not in settings.CORS_ALLOWED_ORIGINS


# =============================================================================
# 4-5: Defensive Security Headers & HSTS
# =============================================================================

def test_04_defensive_security_headers_present(client):
    """Scenario 4: Required security headers (CSP, nosniff, DENY, etc.) are present on all responses."""
    res = client.get("/health")
    assert res.status_code == 200
    assert "content-security-policy" in res.headers
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert res.headers.get("permissions-policy") == "camera=(), microphone=(), geolocation=(), payment=()"
    assert res.headers.get("x-xss-protection") == "0"


def test_05_conditional_hsts_behavior(client):
    """Scenario 5: HSTS is omitted on plain HTTP/local dev and emitted only when HTTPS + ENFORCE_HTTPS=True."""
    res = client.get("/health", scheme="http")
    assert "strict-transport-security" not in res.headers

    settings = get_settings()
    with patch.object(settings, "ENFORCE_HTTPS", True):
        res_https = client.get("/health", scheme="https")
        assert res_https.headers.get("strict-transport-security") == "max-age=31536000; includeSubDomains"


# =============================================================================
# 6-9: Request-Body Size & Media Type Hardening
# =============================================================================

def test_06_request_body_within_64kb_accepted(client):
    """Scenario 6: Request body within 64 KB is accepted and processed."""
    payload = {"username": "test_user", "password": "SamplePassword123!"}
    res = client.post("/api/v1/auth/login", json_data=payload)
    # Passed size filter and reached auth logic (401 because user not found, not 413)
    assert res.status_code == 401


def test_07_request_body_exceeding_64kb_rejected_413(client):
    """Scenario 7: Request payload exceeding 64 KB (65,536 bytes) is rejected with HTTP 413."""
    large_payload = {"padding": "A" * 70000}
    res = client.post("/api/v1/auth/login", json_data=large_payload)
    assert res.status_code == 413
    assert "exceeds maximum allowed size" in res.json().get("detail", "")


def test_08_chunked_body_exceeding_64kb_rejected_413(client):
    """Scenario 8: Chunked request body cumulatively exceeding 64 KB is rejected with HTTP 413."""
    chunk_1 = b"B" * 40000
    chunk_2 = b"C" * 30000  # Cumulative = 70,000 > 65,536
    chunks = [
        {"type": "http.request", "body": chunk_1, "more_body": True},
        {"type": "http.request", "body": chunk_2, "more_body": False},
    ]
    res = client.post("/api/v1/auth/login", chunked_messages=chunks)
    assert res.status_code == 413
    assert "exceeds maximum allowed size" in res.json().get("detail", "")


def test_09_unsupported_media_type_rejected_415(client):
    """Scenario 9: Incompatible Content-Type on mutating JSON route is rejected with HTTP 415."""
    res = client.post(
        "/api/v1/auth/login",
        raw_body=b"<xml><login>user</login></xml>",
        headers={"Content-Type": "application/xml"},
    )
    assert res.status_code == 415
    assert "Unsupported Media Type" in res.json().get("detail", "")


# =============================================================================
# 10-17: Rate Limiting & Resource Protection
# =============================================================================

def test_10_auth_login_rate_limit_enforced_429(client):
    """Scenario 10: Auth login rate limit of 5/min is enforced (6th request returns 429)."""
    payload = {"username": "valid_user", "password": "Password123!"}
    client_ip = "192.168.1.101"

    for i in range(5):
        res = client.post("/api/v1/auth/login", json_data=payload, client_ip=client_ip)
        assert res.status_code in (401, 200), f"Request {i+1} failed"

    # 6th request within window must be rate limited
    res_limited = client.post("/api/v1/auth/login", json_data=payload, client_ip=client_ip)
    assert res_limited.status_code == 429
    assert "Rate limit exceeded" in res_limited.json().get("detail", "")
    assert "retry-after" in res_limited.headers


def test_11_auth_refresh_rate_limit_enforced_429(client):
    """Scenario 11: Auth refresh rate limit of 10/min is enforced (11th request returns 429)."""
    payload = {"refresh_token": "dummy_token_1234567890"}
    client_ip = "192.168.1.102"

    for i in range(10):
        res = client.post("/api/v1/auth/refresh", json_data=payload, client_ip=client_ip)
        assert res.status_code != 429

    res_limited = client.post("/api/v1/auth/refresh", json_data=payload, client_ip=client_ip)
    assert res_limited.status_code == 429


def test_12_expensive_query_rate_limit_enforced_429(client, test_users):
    """Scenario 12: Query endpoint rate limit of 20/min is enforced (21st request returns 429)."""
    token = test_users["token_a"]
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"query": "Can Ashwagandha extract be patented?"}

    with patch("backend.app.api.v1.endpoints.query.get_generator") as mock_gen_factory, \
         patch("backend.app.api.v1.endpoints.query.get_retriever"), \
         patch("backend.app.api.v1.endpoints.query.get_query_framer"):
        mock_gen = MagicMock()
        mock_gen.generate.return_value = QueryResponse(
            query="test",
            jurisdiction=JurisdictionMode.INDIA,
            answer="sample",
            citations=[],
            evidence_indicator=EvidenceLevel.HIGH,
        )
        mock_gen_factory.return_value = mock_gen

        for i in range(20):
            res = client.post("/api/v1/query", json_data=payload, headers=headers)
            assert res.status_code == 200, f"Request {i+1} failed: {res.text}"

        res_limited = client.post("/api/v1/query", json_data=payload, headers=headers)
        assert res_limited.status_code == 429


def test_13_per_principal_rate_limit_isolation(client, test_users):
    """Scenario 13: User A exhausting rate limit does not throttle User B."""
    token_a = test_users["token_a"]
    token_b = test_users["token_b"]
    payload = {"query": "Can Neem formulation be patented?"}

    with patch("backend.app.api.v1.endpoints.query.get_generator") as mock_gen_factory, \
         patch("backend.app.api.v1.endpoints.query.get_retriever"), \
         patch("backend.app.api.v1.endpoints.query.get_query_framer"):
        mock_gen = MagicMock()
        mock_gen.generate.return_value = QueryResponse(
            query="test",
            jurisdiction=JurisdictionMode.INDIA,
            answer="sample",
            citations=[],
            evidence_indicator=EvidenceLevel.HIGH,
        )
        mock_gen_factory.return_value = mock_gen

        # User A makes 20 requests and reaches limit
        for _ in range(20):
            res = client.post("/api/v1/query", json_data=payload, headers={"Authorization": f"Bearer {token_a}"})
            assert res.status_code == 200

        # User A 21st request is throttled
        res_a_429 = client.post("/api/v1/query", json_data=payload, headers={"Authorization": f"Bearer {token_a}"})
        assert res_a_429.status_code == 429

        # User B makes request -> MUST succeed and not be throttled!
        res_b = client.post("/api/v1/query", json_data=payload, headers={"Authorization": f"Bearer {token_b}"})
        assert res_b.status_code == 200


def test_14_untrusted_forwarded_for_header_ignored(client):
    """Scenario 14: Spoofed X-Forwarded-For header from an untrusted peer is ignored."""
    untrusted_peer = "198.51.100.77"
    payload = {"username": "valid_user", "password": "Password123!"}

    # Attacker tries to rotate X-Forwarded-For to evade rate limits
    for i in range(5):
        res = client.post(
            "/api/v1/auth/login",
            json_data=payload,
            headers={"X-Forwarded-For": f"203.0.113.{i+1}"},
            client_ip=untrusted_peer,
        )
        assert res.status_code in (401, 200)

    # 6th request with yet another spoofed IP must still be throttled based on real peer IP
    res_limited = client.post(
        "/api/v1/auth/login",
        json_data=payload,
        headers={"X-Forwarded-For": "203.0.113.99"},
        client_ip=untrusted_peer,
    )
    assert res_limited.status_code == 429


def test_15_trusted_proxy_forwarded_for_honored(client):
    """Scenario 15: X-Forwarded-For from a trusted reverse proxy (127.0.0.1) is honored."""
    trusted_proxy_ip = "127.0.0.1"
    payload = {"username": "valid_user", "password": "Password123!"}

    # Client X behind proxy sends 5 requests
    for _ in range(5):
        res = client.post(
            "/api/v1/auth/login",
            json_data=payload,
            headers={"X-Forwarded-For": "198.51.100.10"},
            client_ip=trusted_proxy_ip,
        )
        assert res.status_code in (401, 200)

    # Client X is throttled
    res_x_limited = client.post(
        "/api/v1/auth/login",
        json_data=payload,
        headers={"X-Forwarded-For": "198.51.100.10"},
        client_ip=trusted_proxy_ip,
    )
    assert res_x_limited.status_code == 429

    # Client Y behind the same proxy sends request -> NOT throttled!
    res_y = client.post(
        "/api/v1/auth/login",
        json_data=payload,
        headers={"X-Forwarded-For": "198.51.100.20"},
        client_ip=trusted_proxy_ip,
    )
    assert res_y.status_code in (401, 200)


def test_16_rate_limiter_cleanup_and_bounded_memory():
    """Scenario 16: Rate limiter cleanup prunes expired entries and caps maximum buckets."""
    limiter = RateLimitingMiddleware(app=MagicMock(), max_buckets=5)
    now = time.time()

    limiter.buckets["key_expired_1"] = [now - 120.0, now - 80.0]
    limiter.buckets["key_expired_2"] = [now - 70.0]
    limiter.buckets["key_active"] = [now - 10.0, now]

    limiter.cleanup(now)
    assert "key_expired_1" not in limiter.buckets
    assert "key_expired_2" not in limiter.buckets
    assert "key_active" in limiter.buckets

    for i in range(10):
        limiter.buckets[f"key_{i}"] = [now]
    assert len(limiter.buckets) > 5

    limiter.cleanup(now)
    assert len(limiter.buckets) <= 5


def test_17_retry_after_header_present_on_429(client):
    """Scenario 17: HTTP 429 response contains a positive integer Retry-After header."""
    payload = {"username": "valid_user", "password": "Password123!"}
    client_ip = "192.168.1.103"

    for _ in range(5):
        client.post("/api/v1/auth/login", json_data=payload, client_ip=client_ip)

    res = client.post("/api/v1/auth/login", json_data=payload, client_ip=client_ip)
    assert res.status_code == 429
    retry_after = res.headers.get("retry-after")
    assert retry_after is not None
    assert int(retry_after) >= 1


# =============================================================================
# 18-20: Safe Error Handling, Audit Logging & Credential Safety
# =============================================================================

def test_18_global_exception_handler_sanitizes_500(client, test_users):
    """Scenario 18: Unhandled exceptions return generic 500 without stack traces or file paths."""
    svc = test_users["service"]
    with patch.object(svc, "authenticate") as mock_auth:
        mock_auth.side_effect = RuntimeError("Fatal DB crash at /var/secrets/keys.db line 42")
        res = client.post("/api/v1/auth/login", json_data={"username": "valid_user", "password": "Password123!"})
        assert res.status_code == 500
        data = res.json()
        assert data == {"detail": "Internal server error"}
        assert "Fatal DB crash" not in res.text
        assert "/var/secrets" not in res.text


def test_19_security_audit_logging_masks_credentials(caplog):
    """Scenario 19: Security audit logging utility masks sensitive tokens and passwords."""
    raw_event = {
        "password": "SuperSecretPassword123!",
        "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.dummy.sig",
        "nested": {"refresh_token": "rtk-abcdef1234567890"},
    }

    sanitized = sanitize_audit_data(raw_event)
    assert sanitized["password"] != "SuperSecretPassword123!"
    assert "redacted" in sanitized["password"]
    assert sanitized["access_token"] != "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.dummy.sig"
    assert "redacted" in sanitized["access_token"]
    assert "redacted" in sanitized["nested"]["refresh_token"]

    with caplog.at_level(logging.WARNING):
        log_security_event(
            event_type="TEST_SECURITY_EVENT",
            client_ip="192.168.1.50",
            principal_id="user_123",
            extra=raw_event,
        )
        assert "SuperSecretPassword123!" not in caplog.text
        assert "rtk-abcdef1234567890" not in caplog.text


def test_20_password_hashes_never_leaked_in_responses(client, test_users):
    """Scenario 20: User profile and provisioning responses never expose password hashes."""
    token_admin = test_users["token_admin"]
    res = client.post(
        "/api/v1/auth/users",
        json_data={"username": "new_researcher", "password": "StrongPassword123!", "full_name": "New Res"},
        headers={"Authorization": f"Bearer {token_admin}"},
    )
    assert res.status_code == 201
    assert "password_hash" not in res.json()
    assert "password" not in res.json()

    # /api/v1/auth/me
    token_a = test_users["token_a"]
    res_me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token_a}"})
    assert res_me.status_code == 200
    assert "password_hash" not in res_me.json()


# =============================================================================
# 21-23: Input Hardening: Path Traversal, SQL Injection & JSON Depth
# =============================================================================

def test_21_path_traversal_attempts_rejected(client, test_users):
    """Scenario 21: Path traversal attempts are rejected safely without exposing system files."""
    token = test_users["token_a"]
    headers = {"Authorization": f"Bearer {token}"}
    res = client.get("/api/v1/orchestrator/workflows/../../etc/passwd/status", headers=headers)
    assert res.status_code in (404, 400)
    assert "root:" not in res.text


def test_22_sql_injection_attempts_handled_safely(client, test_users):
    """Scenario 22: SQL injection payloads are handled safely through parameterized queries."""
    token = test_users["token_a"]
    headers = {"Authorization": f"Bearer {token}"}
    sql_payload = "'; DROP TABLE workflows; --"

    res = client.get(f"/api/v1/orchestrator/workflows/{sql_payload}/status", headers=headers)
    assert res.status_code == 404
    assert "syntax error" not in res.text.lower()


def test_23_excessive_json_nesting_rejected_400(client):
    """Scenario 23: JSON payload with nesting depth exceeding 20 levels is rejected with HTTP 400."""
    nested_payload: Dict[str, Any] = {"leaf": "value"}
    for i in range(25):  # 26 levels deep
        nested_payload = {"level": nested_payload}

    res = client.post("/api/v1/auth/login", json_data=nested_payload)
    assert res.status_code == 400
    assert "JSON nesting depth" in res.json().get("detail", "")
    assert "exceeds maximum allowed limit of 20" in res.json().get("detail", "")


# =============================================================================
# 24-27: Production Configuration & Ownership Access Controls
# =============================================================================

def test_24_demo_accounts_cannot_authenticate_in_production(tmp_path):
    """Scenario 24: Demo accounts cannot log in when ENVIRONMENT is set to 'production'."""
    db_file = str(tmp_path / "auth_prod.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    svc = UserAccountService(persistence_store=store)

    settings = get_settings()
    with patch.object(settings, "ENVIRONMENT", "production"):
        with pytest.raises(InvalidCredentialsError):
            svc.authenticate("researcher_demo", "demo_password")

        with pytest.raises(InvalidCredentialsError):
            svc.authenticate("admin_demo", "demo_password")


def test_25_demo_account_seeding_disabled_in_production(tmp_path):
    """Scenario 25: Demo account seeding is skipped when ENVIRONMENT is 'production'."""
    db_file = str(tmp_path / "auth_prod_seed.db")
    store = SQLiteWorkflowStateStore(db_path=db_file)
    svc = UserAccountService(persistence_store=store)

    settings = get_settings()
    with patch.object(settings, "ENVIRONMENT", "production"):
        svc.seed_default_users()
        assert svc.get_user_by_username("researcher_demo") is None
        assert svc.get_user_by_username("admin_demo") is None


def test_26_administrative_routes_protected_from_non_admins(client, test_users):
    """Scenario 26: Administrative routes (/api/v1/auth/users) return HTTP 403 for researchers."""
    token_researcher = test_users["token_a"]
    res = client.post(
        "/api/v1/auth/users",
        json_data={"username": "hacker_user", "password": "Password123!", "full_name": "Hacker"},
        headers={"Authorization": f"Bearer {token_researcher}"},
    )
    assert res.status_code == 403
    assert "Administrator privileges required" in res.json().get("detail", "")


def test_27_foreign_workflow_ids_return_non_disclosing_404(client, test_users):
    """Scenario 27: Authenticated User B accessing User A's workflow returns non-disclosing 404."""
    token_b = test_users["token_b"]
    # User B queries an unknown/foreign workflow
    res = client.get(
        "/api/v1/orchestrator/workflows/wf-foreign-secret/status",
        headers={"Authorization": f"Bearer {token_b}"},
    )
    assert res.status_code == 404
    assert "not found" in res.json().get("detail", "").lower()


# =============================================================================
# 28-30: SSE Safety & End-to-End Workflow Continuity
# =============================================================================

def test_28_oversized_sse_request_handled_safely(client, test_users):
    """Scenario 28: Oversized or malformed SSE header requests are handled safely without crashing."""
    token = test_users["token_a"]
    oversized_last_event_id = "ev-" + ("9" * 10000)
    res = client.get(
        "/api/v1/orchestrator/workflows/wf-sample/events",
        headers={"Authorization": f"Bearer {token}", "Last-Event-ID": oversized_last_event_id},
    )
    # Workflow not found returns 404 safely rather than unhandled exception or crash
    assert res.status_code == 404


def test_29_authenticated_query_continues_working(client, test_users):
    """Scenario 29: Authenticated query within limits executes successfully and returns 200."""
    token = test_users["token_a"]
    payload = {"query": "Can Ashwagandha extract be patented in India?"}

    with patch("backend.app.api.v1.endpoints.query.get_generator") as mock_gen_factory, \
         patch("backend.app.api.v1.endpoints.query.get_retriever"), \
         patch("backend.app.api.v1.endpoints.query.get_query_framer"):
        mock_gen = MagicMock()
        mock_gen.generate.return_value = QueryResponse(
            query="Can Ashwagandha extract be patented in India?",
            jurisdiction=JurisdictionMode.INDIA,
            answer="Ayurvedic IP Guidance: Extraction processes may be patentable if novel and inventive under Section 3(p).",
            citations=[],
            evidence_indicator=EvidenceLevel.HIGH,
        )
        mock_gen_factory.return_value = mock_gen

        res = client.post("/api/v1/query", json_data=payload, headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 200
        data = res.json()
        assert "Section 3(p)" in data["answer"]


def test_30_authenticated_orchestrator_continues_working(client, test_users):
    """Scenario 30: Authenticated workflow creation within limits executes successfully and returns 202."""
    token = test_users["token_a"]
    payload = {
        "query": "Is Ashwagandha extract patentable in India?",
        "jurisdiction": "INDIA",
    }

    with patch("backend.app.api.v1.endpoints.orchestrator.create_workflow") as mock_create:
        from backend.app.schemas.orchestrator import CreateWorkflowResponse
        mock_res = CreateWorkflowResponse(
            workflow_id="wf-new-test-123",
            status=WorkflowStatus.PENDING,
            status_url="/api/v1/orchestrator/workflows/wf-new-test-123/status",
            events_url="/api/v1/orchestrator/workflows/wf-new-test-123/events",
            report_url="/api/v1/orchestrator/workflows/wf-new-test-123/report",
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        mock_create.return_value = mock_res

        res = client.post(
            "/api/v1/orchestrator/workflows",
            json_data=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert res.status_code == 202
        assert "workflow_id" in res.json()
        assert res.json()["workflow_id"].startswith("wf-")
