"""Request-Body Size Limit and Input Hardening ASGI Middleware."""

import json
import logging
from typing import Any, List, Optional
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.app.core.config import get_settings

logger = logging.getLogger(__name__)


def calculate_json_depth(obj: Any) -> int:
    """Recursively calculate nesting depth of parsed JSON objects and lists."""
    if isinstance(obj, dict):
        if not obj:
            return 1
        return 1 + max(calculate_json_depth(v) for v in obj.values())
    elif isinstance(obj, list):
        if not obj:
            return 1
        return 1 + max(calculate_json_depth(item) for item in obj)
    return 1


class RequestSizeLimitMiddleware:
    """Enforces 64 KB request body limits, Content-Type validation, and JSON depth caps."""

    def __init__(self, app: ASGIApp, max_body_size: Optional[int] = None, max_json_depth: Optional[int] = None):
        self.app = app
        self.max_body_size = max_body_size
        self.max_json_depth = max_json_depth

    async def _send_error_response(self, send: Send, status_code: int, detail: str) -> None:
        payload = json.dumps({"detail": detail}).encode("utf-8")
        await send({
            "type": "http.response.start",
            "status": status_code,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(payload)).encode("utf-8")),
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
        path = scope.get("path", "")
        if path.startswith("/api/v1/speech/"):
            speech_mb = getattr(settings, "SPEECH_MAX_UPLOAD_MB", 10)
            max_size = speech_mb * 1024 * 1024
        else:
            max_size = self.max_body_size or getattr(settings, "MAX_REQUEST_BODY_SIZE_BYTES", 65536)
        max_depth = self.max_json_depth or getattr(settings, "MAX_JSON_DEPTH", 20)

        headers = Headers(scope=scope)
        method = scope.get("method", "GET").upper()
        content_length_header = headers.get("content-length")
        content_type = headers.get("content-type", "")

        # 1. Validate Content-Length header if present
        if content_length_header is not None:
            try:
                content_length = int(content_length_header.strip())
                if content_length < 0:
                    await self._send_error_response(send, 400, "Malformed Content-Length: cannot be negative")
                    return
            except ValueError:
                await self._send_error_response(send, 400, "Malformed Content-Length header")
                return

            if content_length > max_size:
                logger.warning("Rejected request exceeding declared Content-Length: %d > %d", content_length, max_size)
                await self._send_error_response(
                    send, 413, f"Request payload exceeds maximum allowed size of {max_size} bytes"
                )
                return

        # 2. Content-Type validation for mutating requests with bodies
        # Only inspect JSON API endpoints under /api/v1/, excluding dedicated speech routes
        if method in ("POST", "PUT", "PATCH") and path.startswith("/api/v1/") and not path.startswith("/api/v1/speech/"):
            has_body = (content_length_header is not None and int(content_length_header) > 0) or (
                content_length_header is None and "chunked" in headers.get("transfer-encoding", "").lower()
            )
            if has_body and content_type:
                media_type = content_type.split(";")[0].strip().lower()
                # Accept application/json or similar valid API payloads
                if media_type in ("application/xml", "text/xml", "text/html", "application/x-www-form-urlencoded"):
                    await self._send_error_response(
                        send, 415, f"Unsupported Media Type '{media_type}': expected application/json"
                    )
                    return

        # 3. Stream body with cumulative byte counter (safely handles chunked bodies & avoids memory attacks)
        buffered_messages: List[Message] = []
        accumulated_bytes = 0
        full_body = bytearray()
        oversized = False

        while True:
            message = await receive()
            if message["type"] == "http.request":
                chunk = message.get("body", b"")
                accumulated_bytes += len(chunk)

                if accumulated_bytes > max_size:
                    oversized = True
                    break

                full_body.extend(chunk)
                buffered_messages.append(message)

                if not message.get("more_body", False):
                    break
            elif message["type"] == "http.disconnect":
                return

        if oversized:
            logger.warning("Rejected streamed request body exceeding byte cap: %d bytes", accumulated_bytes)
            await self._send_error_response(
                send, 413, f"Request payload exceeds maximum allowed size of {max_size} bytes"
            )
            return

        # 4. JSON Depth Validation if body is JSON
        if full_body and "application/json" in content_type.lower():
            try:
                parsed_json = json.loads(full_body.decode("utf-8"))
                depth = calculate_json_depth(parsed_json)
                if depth > max_depth:
                    logger.warning("Rejected request exceeding JSON nesting depth: %d > %d", depth, max_depth)
                    await self._send_error_response(
                        send, 400, f"JSON nesting depth of {depth} exceeds maximum allowed limit of {max_depth} levels"
                    )
                    return
            except json.JSONDecodeError:
                # Let downstream FastAPI / Pydantic handle standard JSON decode errors
                pass

        # 5. Yield buffered body to downstream application
        async def replay_receive() -> Message:
            if buffered_messages:
                return buffered_messages.pop(0)
            return await receive()

        await self.app(scope, replay_receive, send)

