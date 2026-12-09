"""Defensive HTTP Security Headers ASGI Middleware."""

from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.app.core.config import get_settings


class SecurityHeadersMiddleware:
    """Injects defensive HTTP security headers into all responses."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        settings = get_settings()

        async def send_wrapper(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)

                if getattr(settings, "SECURITY_HEADERS_ENABLED", True):
                    # 1. Content-Security-Policy (CSP)
                    if "content-security-policy" not in headers:
                        headers["content-security-policy"] = settings.CSP_POLICY

                    # 2. Prevent MIME-sniffing
                    headers["x-content-type-options"] = "nosniff"

                    # 3. Anti-clickjacking / framing protection
                    headers["x-frame-options"] = "DENY"

                    # 4. Strict referrer policy
                    headers["referrer-policy"] = "strict-origin-when-cross-origin"

                    # 5. Restrict dangerous browser hardware APIs
                    headers["permissions-policy"] = "camera=(), microphone=(), geolocation=(), payment=()"

                    # 6. Disable legacy buggy XSS auditor in favor of CSP
                    headers["x-xss-protection"] = "0"

                    # 7. Strict-Transport-Security (HSTS) - ONLY when HTTPS is explicitly enforced
                    is_https = (
                        scope.get("scheme") == "https"
                        or Headers(scope=scope).get("x-forwarded-proto") == "https"
                        or getattr(settings, "ENFORCE_HTTPS", False)
                    )
                    if is_https and getattr(settings, "ENFORCE_HTTPS", False):
                        headers["strict-transport-security"] = "max-age=31536000; includeSubDomains"

            await send(message)

        await self.app(scope, receive, send_wrapper)

