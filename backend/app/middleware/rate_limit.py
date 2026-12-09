"""Rate limiting and resource protection ASGI middleware."""

import json
import logging
import math
import threading
import time
from typing import Dict, List, Optional
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.app.core.config import get_settings
from backend.app.middleware.security_logging import log_security_event
from backend.app.services.auth.jwt_service import decode_access_token

logger = logging.getLogger(__name__)


class RateLimitingMiddleware:
    """In-process, sliding-window rate limiting middleware with principal isolation and trusted proxy handling."""

    _instance: Optional["RateLimitingMiddleware"] = None

    def __init__(self, app: ASGIApp, max_buckets: int = 10000):
        self.app = app
        self.max_buckets = max_buckets
        self.buckets: Dict[str, List[float]] = {}
        self.lock = threading.Lock()
        self._request_counter = 0
        RateLimitingMiddleware._instance = self

    @classmethod
    def get_instance(cls) -> Optional["RateLimitingMiddleware"]:
        return cls._instance

    @classmethod
    def reset_all(cls) -> None:
        """Convenience method to reset active middleware instance state."""
        if cls._instance is not None:
            cls._instance.reset()

    def reset(self) -> None:
        """Clear all rate limiting buckets (useful for test isolation)."""
        with self.lock:
            self.buckets.clear()
            self._request_counter = 0

    def cleanup(self, now: float) -> None:
        """Purge expired timestamp records and maintain bounded memory storage."""
        window_start = now - 60.0
        keys_to_delete = []

        for key, timestamps in self.buckets.items():
            valid_timestamps = [t for t in timestamps if t > window_start]
            if not valid_timestamps:
                keys_to_delete.append(key)
            else:
                self.buckets[key] = valid_timestamps

        for key in keys_to_delete:
            del self.buckets[key]

        # If still over threshold, prune excess oldest buckets
        if len(self.buckets) > self.max_buckets:
            excess = len(self.buckets) - self.max_buckets
            for k in list(self.buckets.keys())[:excess]:
                del self.buckets[k]

    def _determine_limit(self, path: str, method: str) -> Optional[tuple[str, int]]:
        """Determine route category and rate limit per minute. Returns (category, limit)."""
        settings = get_settings()
        clean_path = path.rstrip("/")

        if clean_path == "/api/v1/auth/login":
            return ("auth_login", getattr(settings, "RATE_LIMIT_LOGIN_PER_MINUTE", 5))
        if clean_path == "/api/v1/auth/refresh":
            return ("auth_refresh", getattr(settings, "RATE_LIMIT_REFRESH_PER_MINUTE", 10))
        if clean_path == "/api/v1/query":
            return ("query", getattr(settings, "RATE_LIMIT_QUERY_PER_MINUTE", 20))
        if clean_path == "/api/v1/orchestrator/workflows" and method == "POST":
            return ("orchestrator_create", getattr(settings, "RATE_LIMIT_ORCHESTRATOR_PER_MINUTE", 10))
        if clean_path.startswith("/api/v1/speech"):
            return ("speech", getattr(settings, "RATE_LIMIT_SPEECH_PER_MINUTE", 10))
        if clean_path.startswith("/api/v1/"):
            return ("general_api", getattr(settings, "RATE_LIMIT_DEFAULT_PER_MINUTE", 60))

        # Non-API endpoints (e.g. /health, /docs) are not rate-limited
        return None

    def _resolve_identity(self, headers: Headers, client_host: str) -> tuple[str, str, Optional[str]]:
        """Resolve client IP and rate-limiting identity (principal or IP).
        
        Returns:
            (identity_key, client_ip, principal_id)
        """
        settings = get_settings()
        trusted_proxies = getattr(settings, "TRUSTED_PROXIES", ["127.0.0.1", "::1"])

        # 1. Resolve client IP with trusted proxy check
        client_ip = client_host
        is_trusted = client_host in trusted_proxies
        if not is_trusted:
            for tp in trusted_proxies:
                if "/" in tp:
                    try:
                        import ipaddress
                        if ipaddress.ip_address(client_host) in ipaddress.ip_network(tp, strict=False):
                            is_trusted = True
                            break
                    except Exception:
                        pass

        if is_trusted:
            xff = headers.get("x-forwarded-for")
            if xff:
                # Untrusted/multiple proxies could append, but the first IP is client IP
                client_ip = xff.split(",")[0].strip()

        # 2. Check for authenticated principal
        auth_header = headers.get("authorization")
        if auth_header and auth_header.startswith("Bearer "):
            raw_token = auth_header[7:].strip()
            try:
                payload = decode_access_token(raw_token)
                principal_id = payload.get("sub")
                if principal_id:
                    return (f"principal:{principal_id}", client_ip, principal_id)
            except Exception:
                # Invalid or expired token: fall back to client IP
                pass

        return (f"ip:{client_ip}", client_ip, None)

    async def _send_429(self, send: Send, retry_after: int) -> None:
        payload = json.dumps({
            "detail": f"Rate limit exceeded. Try again in {retry_after} seconds."
        }).encode("utf-8")

        await send({
            "type": "http.response.start",
            "status": 429,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(payload)).encode("utf-8")),
                (b"retry-after", str(retry_after).encode("utf-8")),
            ],
        })
        await send({
            "type": "http.response.body",
            "body": payload,
        })

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        settings = get_settings()
        if not getattr(settings, "RATE_LIMIT_ENABLED", True):
            await self.app(scope, receive, send)
            return

        path = scope.get("path", "")
        method = scope.get("method", "GET").upper()

        route_info = self._determine_limit(path, method)
        if route_info is None:
            await self.app(scope, receive, send)
            return

        category, limit = route_info
        headers = Headers(scope=scope)
        client = scope.get("client")
        client_host = client[0] if client else "127.0.0.1"

        identity, client_ip, principal_id = self._resolve_identity(headers, client_host)
        bucket_key = f"{identity}:{category}"
        now = time.time()

        with self.lock:
            self._request_counter += 1
            if self._request_counter % 50 == 0:
                self.cleanup(now)

            window_start = now - 60.0
            timestamps = [t for t in self.buckets.get(bucket_key, []) if t > window_start]

            if len(timestamps) >= limit:
                oldest = timestamps[0]
                retry_after = max(1, int(math.ceil(60.0 - (now - oldest))))
                log_security_event(
                    event_type="RATE_LIMIT_EXCEEDED",
                    client_ip=client_ip,
                    principal_id=principal_id,
                    path=path,
                    status_code=429,
                    detail=f"Rate limit of {limit}/min exceeded for {category}",
                )
                await self._send_429(send, retry_after)
                return

            timestamps.append(now)
            self.buckets[bucket_key] = timestamps

        await self.app(scope, receive, send)
