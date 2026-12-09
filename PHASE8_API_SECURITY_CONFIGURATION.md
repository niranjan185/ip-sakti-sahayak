# IP-SAKTI Sahayak — Phase 8.3 API Security Configuration Manual

**Milestone:** Phase 8.3 — API Hardening, Middleware & Defense-in-Depth  
**Architectural Authority:** ADR-015 (Production Hardening & Lightweight Security Architecture)  
**Status:** Implemented & Verified  

---

## 1. Executive Summary

This document specifies the defensive HTTP middleware architecture and security configuration implemented in Phase 8.3 for **IP-SAKTI Sahayak**. The system protects against unauthorized cross-origin requests, MIME-sniffing, UI redressing (clickjacking), denial-of-service via oversized payloads or malicious JSON recursion, credential stuffing and endpoint flooding, while remaining entirely lightweight, single-host, and database-daemon free.

All controls operate in-process via pure ASGI middleware layers wrapped around FastAPI.

---

## 2. Security Middleware Architecture & Execution Flow

Incoming requests pass sequentially through the outermost protocol safeguards to inner application logic. Responses inherit defensive security headers and sanitized payloads on egress.

```
                           +----------------------------------------+
                           |           Incoming HTTP Request        |
                           +----------------------------------------+
                                              |
                                              v
                           +----------------------------------------+
                           |         1. CORSMiddleware              |
                           |   - Whitelist origins (no wildcard '*')|
                           |   - Restrict methods & headers         |
                           |   - Intercept OPTIONS preflight        |
                           +----------------------------------------+
                                              |
                                              v
                           +----------------------------------------+
                           |     2. SecurityHeadersMiddleware       |
                           |   - Injects CSP, nosniff, DENY,        |
                           |     permissions & referrer policy      |
                           |   - Conditional HSTS on HTTPS          |
                           +----------------------------------------+
                                              |
                                              v
                           +----------------------------------------+
                           |    3. RequestSizeLimitMiddleware       |
                           |   - Max body size: 64 KB (65,536 B)    |
                           |   - Validate Content-Length header     |
                           |   - Stream & count chunked payloads    |
                           |   - Validate mutating Content-Type     |
                           |   - Enforce JSON nesting depth <= 20   |
                           +----------------------------------------+
                                              |
                                              v
                           +----------------------------------------+
                           |      4. RateLimitingMiddleware         |
                           |   - Sliding-window (60s) bucket        |
                           |   - Resolve Authenticated Principal    |
                           |   - Fallback to Client IP              |
                           |   - Trusted proxy verification         |
                           |   - Route limits: 5/10/20/60 req/min   |
                           |   - HTTP 429 with Retry-After header   |
                           +----------------------------------------+
                                              |
                                              v
                           +----------------------------------------+
                           |    FastAPI Routing & Route Handlers    |
                           |   - Global Exception Handler (Sanitized|
                           |     500 Internal Server Error)         |
                           |   - Ownership & Dependency Resolution  |
                           +----------------------------------------+
```

---

## 3. Configuration Parameters (`backend/app/core/config.py`)

All security parameters are declaratively configurable via environment variables or `.env` file:

| Environment Variable | Default Value | Description |
|----------------------|---------------|-------------|
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000,http://127.0.0.1:8000` | Explicitly allowed origins for browser cross-origin requests. Disallows `*` when credentials are true. |
| `CORS_ALLOW_CREDENTIALS` | `True` | Whether to allow authorization headers and session cookies in cross-origin requests. |
| `CORS_ALLOWED_METHODS` | `["GET", "POST", "OPTIONS"]` | Permitted HTTP verbs across CORS requests. |
| `CORS_ALLOWED_HEADERS` | `["Authorization", "Content-Type", "Accept", "X-Request-ID", "Last-Event-ID", "X-Canary-Auth-Token"]` | Permitted request headers across CORS requests. |
| `CORS_EXPOSE_HEADERS` | `["Last-Event-ID", "Retry-After", "Content-Disposition"]` | Headers exposed to browser frontend scripts. |
| `SECURITY_HEADERS_ENABLED` | `True` | Master toggle for defensive HTTP response headers. |
| `ENFORCE_HTTPS` | `False` (Dev) / `True` (Prod) | Enables `Strict-Transport-Security` (HSTS). Strictly omitted over plain HTTP. |
| `CSP_POLICY` | `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; ...` | Content Security Policy preventing malicious script injection while supporting Vite/React. |
| `MAX_REQUEST_BODY_SIZE_BYTES` | `65536` (64 KB) | Hard ceiling on incoming HTTP request body sizes (JSON and chunked). |
| `MAX_JSON_DEPTH` | `20` | Maximum allowable nesting level for JSON dictionaries and arrays. |
| `RATE_LIMIT_ENABLED` | `True` | Master switch for in-process rate limiting. |
| `RATE_LIMIT_LOGIN_PER_MINUTE` | `5` | Request limit for `/api/v1/auth/login`. |
| `RATE_LIMIT_REFRESH_PER_MINUTE` | `10` | Request limit for `/api/v1/auth/refresh`. |
| `RATE_LIMIT_QUERY_PER_MINUTE` | `20` | Request limit for expensive LLM `/api/v1/query`. |
| `RATE_LIMIT_ORCHESTRATOR_PER_MINUTE` | `10` | Request limit for multi-source `/api/v1/orchestrator/workflows` (POST). |
| `RATE_LIMIT_DEFAULT_PER_MINUTE` | `60` | Default request ceiling for general API routes. |
| `TRUSTED_PROXIES` | `["127.0.0.1", "::1"]` | IP addresses of reverse proxies authorized to supply client IP via `X-Forwarded-For`. |
| `ENABLE_DEMO_ACCOUNTS` | `True` (Dev) / `False` (Prod) | Allows pre-seeded demo accounts in non-production. |

---

## 4. Middleware Specifications

### 4.1. CORS Hardening
- **Wildcard Prohibition:** Wildcard origin `*` is strictly disallowed when `CORS_ALLOW_CREDENTIALS` is enabled. If configured, startup logic strips `*` and warns administrators.
- **Explicit Origins:** Restricts origin access strictly to authorized frontend origins.
- **Preflight Support:** Starlette's `CORSMiddleware` handles `OPTIONS` preflight queries natively.

### 4.2. Defensive HTTP Security Headers
Every HTTP response, including error responses, is injected with standard defensive headers:
- `Content-Security-Policy`: Restricts scripts, styles, frames, and object loading to `'self'`.
- `X-Content-Type-Options: nosniff`: Prevents browsers from MIME-sniffing away from declared `Content-Type`.
- `X-Frame-Options: DENY`: Prevents clickjacking attacks by forbidding rendering in iframes or frames.
- `Referrer-Policy: strict-origin-when-cross-origin`: Restricts referrer disclosure across external origins.
- `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()`: Restricts sensitive browser device hardware APIs.
- `X-XSS-Protection: 0`: Disables legacy buggy XSS auditor in favor of standard CSP.
- `Strict-Transport-Security`: Set to `max-age=31536000; includeSubDomains` **only** when `is_https and ENFORCE_HTTPS=True`. Never emitted over plain HTTP to prevent local dev breakage.

### 4.3. Request Size & Input Hardening
- **Header Check:** Evaluates `Content-Length`. If `> 65,536` bytes, returns `HTTP 413 Payload Too Large` immediately before buffering. Rejects malformed or negative headers with `HTTP 400 Bad Request`.
- **Chunked Body Streaming:** For chunked transfers without `Content-Length`, streams chunks and tracks cumulative bytes. Terminates immediately with `HTTP 413` if cumulative bytes exceed 64 KB.
- **Content-Type Validation:** Mutating requests (`POST`, `PUT`, `PATCH`) under `/api/v1/` with a body must have `Content-Type: application/json` or `application/problem+json`. Unsupported media types (`application/xml`, `text/html`, etc.) are rejected with `HTTP 415 Unsupported Media Type`.
- **JSON Nesting Recursion Cap:** Validates parsed JSON depth using `calculate_json_depth`. If nesting exceeds 20 levels, returns `HTTP 400 Bad Request`.

### 4.4. Rate Limiting & Resource Protection
- **Sliding Window:** Tracks millisecond request timestamps within a 60-second window.
- **Principal Scope Isolation:** If `Authorization: Bearer <token>` is present and contains a valid access token, the bucket key is `principal:<user_id>:<route_category>`. User A exhausting their quota never throttles User B.
- **Client IP & Untrusted Proxy Protection:** For unauthenticated requests or invalid tokens, client IP is used (`ip:<client_ip>:<route_category>`). If the immediate peer IP is **not** in `TRUSTED_PROXIES`, client-supplied `X-Forwarded-For` headers are completely ignored, preventing IP spoofing.
- **Memory Boundedness:** Maximum 10,000 buckets with periodic TTL cleanup (pruning expired timestamps and deleting empty buckets).
- **HTTP 429 & Retry-After:** On breach, emits `HTTP 429 Too Many Requests` with a valid integer `Retry-After: <seconds>` header.

### 4.5. Safe Error Handling & Audit Logging
- **Global 500 Sanitization:** Unhandled exceptions are logged with full tracebacks internally but return clean `{"detail": "Internal server error"}` to clients with no server file paths or Python internals.
- **Credential Masking:** `log_security_event` and `sanitize_audit_data` mask passwords, password hashes, access tokens, and refresh tokens before writing to log streams.
- **Production Demo Safety:** In production (`ENVIRONMENT="production"` or `ENABLE_DEMO_ACCOUNTS=False`), demo account authentication is denied and seeding is skipped. Frontend quick-fill controls are omitted from production builds.

---

## 5. Verification & Test Suite

The configuration is verified by the automated test suite `tests/test_api_security.py` (30/30 passing):

```bash
$env:PYTHONPATH = "D:\projects\ip-sakti-sahayak;D:\projects\ip-sakti-sahayak\.venv\Lib\site-packages"
python -m pytest tests/test_api_security.py -v
```

All tests execute in-process within 14 seconds without background daemons, socket conflicts, or event loop deadlocks.

