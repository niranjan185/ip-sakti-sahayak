"""Phase 8.6 — Extended Security Audit & Penetration Scenarios Suite.
Validates OWASP API Top 10 defenses, token security, and adversarial inputs.
"""

from datetime import datetime, timedelta, timezone
import json
import sqlite3
import pytest
from starlette.datastructures import Headers

from backend.app.core.config import get_settings
from backend.app.main import app
from backend.app.middleware.rate_limit import RateLimitingMiddleware
from backend.app.schemas.auth import AuthenticatedPrincipal
from backend.app.services.auth.account_service import get_account_service
from backend.app.services.auth.jwt_service import create_access_token, decode_access_token
from backend.app.services.auth.password import hash_password, verify_password


from unittest.mock import patch

@pytest.fixture(autouse=True)
def sync_threadpool():
    """Ensure sync route handlers run on-thread without anyio/worker socket deadlocks."""
    async def fake_run_sync(func, *args, **kwargs):
        return func(*args, **kwargs)

    with patch("anyio.to_thread.run_sync", side_effect=fake_run_sync):
        yield


class ASGITestResponse:
    def __init__(self, status_code: int, headers: list, body: bytes):
        self.status_code = status_code
        self.headers = Headers(raw=headers)
        self.body = body

    @property
    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")

    def json(self):
        return json.loads(self.text)


class ASGISyncClient:
    def __init__(self, asgi_app=app):
        self.app = asgi_app

    def request(self, method: str, path: str, headers: dict = None, json_data=None, raw_body=None, client_ip="127.0.0.1"):
        body_bytes = b""
        if raw_body is not None:
            body_bytes = raw_body
        elif json_data is not None:
            body_bytes = json.dumps(json_data).encode("utf-8")

        raw_headers = []
        if headers:
            for k, v in headers.items():
                raw_headers.append((k.lower().encode("latin-1"), v.encode("latin-1")))

        has_ct = any(k.lower() == b"content-type" for k, _ in raw_headers)
        if json_data is not None and not has_ct:
            raw_headers.append((b"content-type", b"application/json"))
        has_cl = any(k.lower() == b"content-length" for k, _ in raw_headers)
        if body_bytes and not has_cl:
            raw_headers.append((b"content-length", str(len(body_bytes)).encode("latin-1")))

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": method.upper(),
            "path": path,
            "raw_path": path.encode("latin-1"),
            "query_string": b"",
            "headers": raw_headers,
            "client": (client_ip, 12345),
            "server": ("testserver", 80),
        }

        messages = [
            {"type": "http.request", "body": body_bytes, "more_body": False}
        ]

        async def dummy_receive():
            if messages:
                return messages.pop(0)
            return {"type": "http.disconnect"}

        sent_messages = []

        async def dummy_send(msg):
            sent_messages.append(msg)

        # Run synchronously
        stack = [self.app(scope, dummy_receive, dummy_send)]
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
        if exc and not sent_messages:
            raise exc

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

    def get(self, path: str, headers: dict = None, client_ip="127.0.0.1"):
        return self.request("GET", path, headers=headers, client_ip=client_ip)

    def post(self, path: str, json_data=None, headers: dict = None, raw_body=None, client_ip="127.0.0.1"):
        return self.request("POST", path, headers=headers, json_data=json_data, raw_body=raw_body, client_ip=client_ip)


@pytest.fixture
def client():
    RateLimitingMiddleware.reset_all()
    return ASGISyncClient()


@pytest.fixture
def auth_users():
    svc = get_account_service()
    user_alice = svc.get_user_by_username("audit_alice")
    if not user_alice:
        user_alice = svc.create_user("audit_alice", "AliceSecurePass123!", "Alice Auditor", "researcher")

    user_bob = svc.get_user_by_username("audit_bob")
    if not user_bob:
        user_bob = svc.create_user("audit_bob", "BobSecurePass123!", "Bob Auditor", "researcher")

    p_alice = AuthenticatedPrincipal(user_id=user_alice.user_id, username="audit_alice", role="researcher", scopes=["research:read", "research:write"])
    p_bob = AuthenticatedPrincipal(user_id=user_bob.user_id, username="audit_bob", role="researcher", scopes=["research:read", "research:write"])

    return {
        "alice": {"principal": p_alice, "token": create_access_token(p_alice), "headers": {"Authorization": f"Bearer {create_access_token(p_alice)}"}},
        "bob": {"principal": p_bob, "token": create_access_token(p_bob), "headers": {"Authorization": f"Bearer {create_access_token(p_bob)}"}},
    }


def test_sec_01_sql_injection_in_endpoint_path_handled_safely(client, auth_users):
    """Scenario 1: SQL injection payload in URL path produces 404/422 without SQL crash or leakage."""
    malicious_id = "wf' OR 1=1; DROP TABLE workflows; --"
    res = client.get(f"/api/v1/orchestrator/workflows/{malicious_id}", headers=auth_users["alice"]["headers"])
    assert res.status_code in (400, 404, 422)
    assert "syntax error" not in res.text.lower()
    assert "sqlite" not in res.text.lower()


def test_sec_02_path_traversal_attempts_blocked(client, auth_users):
    """Scenario 2: Path traversal attempts in URL or payload are neutralized."""
    traversal_path = "/api/v1/orchestrator/workflows/../../../../etc/passwd"
    res = client.get(traversal_path, headers=auth_users["alice"]["headers"])
    assert res.status_code in (404, 400)
    assert "root:" not in res.text


def test_sec_03_tampered_jwt_signature_rejected(client, auth_users):
    """Scenario 3: Tampered JWT token signature is rejected with HTTP 401."""
    valid_token = auth_users["alice"]["token"]
    parts = valid_token.split(".")
    tampered_sig = parts[2][:-4] + "ABCD"
    tampered_token = f"{parts[0]}.{parts[1]}.{tampered_sig}"

    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tampered_token}"})
    assert res.status_code == 401
    assert "invalid token" in res.json().get("detail", "").lower()


def test_sec_04_oversized_payload_rejected_with_413(client, auth_users):
    """Scenario 4: Request body exceeding 64 KB (65,536 bytes) is blocked with HTTP 413."""
    oversized_data = {"query": "A" * 70000}
    res = client.post("/api/v1/query", json_data=oversized_data, headers=auth_users["alice"]["headers"])
    assert res.status_code == 413
    assert "exceeds maximum allowed size" in res.json().get("detail", "").lower()


def test_sec_05_deeply_nested_json_rejected_with_400(client, auth_users):
    """Scenario 5: Malicious JSON with nesting depth > 20 is blocked with HTTP 400."""
    nested = {"k": "v"}
    for _ in range(25):
        nested = {"nested": nested}

    res = client.post("/api/v1/query", json_data=nested, headers=auth_users["alice"]["headers"])
    assert res.status_code == 400
    assert "nesting depth" in res.json().get("detail", "").lower()


def test_sec_06_unsupported_media_type_rejected_with_415(client, auth_users):
    """Scenario 6: Mutating request with unsupported Content-Type is rejected with HTTP 415."""
    res = client.post(
        "/api/v1/query",
        raw_body=b"<xml><query>Test</query></xml>",
        headers={"Content-Type": "application/xml", "Authorization": auth_users["alice"]["headers"]["Authorization"]}
    )
    assert res.status_code == 415
    assert "unsupported media type" in res.json().get("detail", "").lower()


def test_sec_07_defensive_security_headers_present(client):
    """Scenario 7: Critical security headers are present on all responses."""
    res = client.get("/health/live")
    assert res.status_code == 200
    h = res.headers
    assert h.get("x-content-type-options") == "nosniff"
    assert h.get("x-frame-options") == "DENY"
    assert "strict-origin-when-cross-origin" in h.get("referrer-policy", "")
    assert "camera=()" in h.get("permissions-policy", "")
