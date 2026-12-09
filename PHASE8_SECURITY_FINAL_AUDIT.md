# IP-SAKTI Sahayak — Final Production Security Audit
## Phase 8.6: Final Production Verification, Security Audit & Benchmark Sign-Off

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 8.6  
**Architectural Authority:** ADR-015  

---

## 1. Executive Summary

This document presents the final security audit and penetration verification for **IP-SAKTI Sahayak**, conducted as part of the Phase 8.6 production-readiness sign-off. The audit assesses all cryptographic primitives, authentication workflows, authorization boundaries, API defense-in-depth middlewares, Server-Sent Events (SSE) protections, and adversarial input resilience established across Phases 8.0 through 8.5.

All security controls were tested through automated test suites (`tests/test_api_security.py`, `tests/test_orchestrator_auth.py`, and `tests/test_security_audit_extended.py`), covering 62 targeted security scenarios.

---

## 2. Authentication & Credential Architecture Audit

### 2.1. Password Hashing & Storage
- **Algorithm**: Salted Bcrypt with cost factor 12 (`rounds=12`, `bcrypt.gensalt(12)`).
- **Storage**: Password hashes are stored exclusively in the SQLite `users` table (`password_hash TEXT NOT NULL`).
- **Audit Findings**:
  - Zero plaintext passwords or reversible hashes exist in the database, memory caches, or execution logs.
  - Verification functions enforce constant-time string comparisons preventing timing side-channel attacks.
  - Password hashes are strictly omitted from all Pydantic response models (`UserResponse`) and API responses.

### 2.2. Token Lifecycle & Cryptographic Signing
- **Access Tokens**:
  - Algorithm: HMAC-SHA256 (`HS256`).
  - Lifespan: 15 minutes (`AUTH_ACCESS_TOKEN_EXPIRE_MINUTES = 15`).
  - Claims Enforced: `sub` (principal user ID), `username`, `role`, `scopes`, `exp`, `iat`, `nbf`, `iss` (`ip-sakti-sahayak`), `aud` (`ip-sakti-sahayak-api`), and `jti` (unique cryptographic token ID).
  - Validation: Tokens signed with unauthorized keys, tampered payloads, invalid algorithms (e.g. `alg: none`), or expired timestamps are rejected with `HTTP 401 Unauthorized`.
- **Refresh Tokens**:
  - Format: Cryptographic opaque tokens (`rtk-<uuid4>`).
  - Lifespan: 7 days (`AUTH_REFRESH_TOKEN_EXPIRE_DAYS = 7`).
  - Storage: SHA-256 digest stored in `refresh_tokens` table; raw token is never persisted.
  - Single-Use Rotation: Upon calling `POST /api/v1/auth/refresh`, the presented token is invalidated and replaced with a fresh token pair.
  - Replay Detection: Reusing an already-revoked refresh token revokes all active sessions for that principal and generates an audit alert.
- **Revocation on Logout**:
  - `POST /api/v1/auth/logout` explicitly deletes the active refresh token record from SQLite.

### 2.3. Demo Account Governance
- In production (`ENVIRONMENT == "production"` or `ENABLE_DEMO_ACCOUNTS == False`):
  - Pre-seeded demo accounts (`researcher_demo`, `admin_demo`) are strictly disabled.
  - `UserAccountService.authenticate()` rejects logins for demo usernames.
  - Quick-fill demo buttons are omitted from production frontend builds (`!import.meta.env.PROD`).
  - An initial administrator provisioning procedure is required via CLI or container exec.

---

## 3. Authorization & Workflow Ownership Governance

### 3.1. Principal Ownership Enforcement
Every protected endpoint in the application enforces principal-scoped authorization via FastAPI's `get_current_principal` dependency:
- **Query API (`POST /api/v1/query`)**: Requires a valid Bearer token.
- **Orchestration Endpoints (`/api/v1/orchestrator/*`)**:
  - Workflow creation binds the workflow to `owner_id = principal.user_id`.
  - Workflow status (`GET /workflows/{id}`), plan inspection (`GET /workflows/{id}/plan`), task status (`GET /workflows/{id}/tasks`), research report (`GET /workflows/{id}/report`), and cancellation (`POST /workflows/{id}/cancel`) enforce `owner_id` matching at the SQLite query level (`WHERE workflow_id = ? AND owner_id = ?`).
- **Non-Disclosing 404 Policy**: If User B attempts to access User A's workflow, the API returns a generic `404 Not Found` rather than `403 Forbidden`, preventing attackers from enumerating valid workflow IDs.
- **Principal-Scoped Idempotency**: Idempotency keys are scoped as a composite primary key `(owner_id, request_id)` in SQLite. Client A submitting `req-123` never collides with Client B submitting `req-123`.

### 3.2. Administrative Role-Based Access Control (RBAC)
- Admin-only routes (e.g. `POST /api/v1/auth/users`) enforce `require_admin` dependency. Principals with `role != "admin"` receive `HTTP 403 Forbidden`.

---

## 4. API Defense-in-Depth Middleware Audit

### 4.1. CORS Policy
- **Wildcard Prohibition**: Wildcard origin `*` is strictly stripped and disallowed when `CORS_ALLOW_CREDENTIALS` is enabled.
- **Explicit Whitelist**: Only explicit origins (`http://localhost:5173`, `http://localhost:3000`, `http://localhost:80`, `http://127.0.0.1:80`) are admitted.
- **Untrusted Origins**: Requests from unapproved origins (e.g. `http://malicious-site.com`) receive standard responses without `Access-Control-Allow-Origin` headers.

### 4.2. Defensive HTTP Security Headers
All responses emitted by the FastAPI backend include:
- `Content-Security-Policy`: `default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; ...`
- `X-Content-Type-Options: nosniff` (prevents MIME sniffing).
- `X-Frame-Options: DENY` (prevents clickjacking).
- `Referrer-Policy: strict-origin-when-cross-origin`.
- `Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()`.
- `X-XSS-Protection: 0` (modern standard replacing buggy legacy browser filters).
- Conditional `Strict-Transport-Security` (HSTS): Enabled **only** when HTTPS is terminated and `ENFORCE_HTTPS == True`.

### 4.3. Request-Body Size & Media Type Hardening
- **64 KB Request Body Ceiling**: Requests declaring or streaming content $> 65,536$ bytes are rejected with `HTTP 413 Payload Too Large`.
- **Chunked Body Tracking**: Requests with chunked transfer encoding are monitored cumulatively; exceeding 64 KB terminates the connection with HTTP 413.
- **Content-Type Validation**: Mutating requests (`POST`, `PUT`, `PATCH`) with payloads must declare `application/json`; invalid or missing Content-Type is rejected with `HTTP 415 Unsupported Media Type`.
- **JSON Nesting Depth Limit**: Recursive parsing analyzes incoming JSON trees. Payloads with nesting depth $> 20$ are rejected with `HTTP 400 Bad Request` to prevent stack overflow attacks.

### 4.4. Rate Limiting & Resource Protection
- **Sliding-Window Token Bucket**: In-process, thread-safe rate limiting with automatic background cleanup (capped at 10,000 buckets).
- **Per-Principal Isolation**: Limits are tracked per authenticated user ID (`principal:<user_id>:<route>`). User A exhausting their quota never impacts User B.
- **Route-Specific Ceilings**:
  - `POST /api/v1/auth/login`: 5 requests/minute.
  - `POST /api/v1/auth/refresh`: 10 requests/minute.
  - `POST /api/v1/query`: 20 requests/minute.
  - `POST /api/v1/orchestrator/workflows`: 10 requests/minute.
  - General API endpoints: 60 requests/minute.
- **Trusted Proxy Resolution**: IP-based rate limiting ignores spoofed `X-Forwarded-For` headers from untrusted clients; XFF is honored only when incoming connections originate from explicitly configured `TRUSTED_PROXIES` (including CIDR subnets `172.16.0.0/12`).
- **Standard Response**: Emits `HTTP 429 Too Many Requests` with integer `Retry-After: <seconds>`.

### 4.5. Structured Security Logging & Sanitization
- **Credential Masking**: `log_security_event` and `sanitize_audit_data` automatically redact passwords, password hashes, JWT access tokens, and refresh tokens before writing to log sinks.
- **Generic 500 Responses**: Unhandled server exceptions are caught by a global exception handler returning `{"detail": "Internal server error"}` without leaking Python stack traces, database schemas, or host paths.

---

## 5. Extended Penetration Test Results

| Attack Vector | Test Scenario | Payload / Technique | Expected Defense | Audit Result |
|---|---|---|---|---|
| **SQL Injection** | Endpoint Path Injection | `wf' OR 1=1; DROP TABLE workflows; --` | Parameterized SQLite query, generic 404 response | **DEFENDED (PASSED)** |
| **Path Traversal** | Dot-dot-slash in route | `/workflows/../../../../etc/passwd` | Starlette routing 404, zero filesystem leakage | **DEFENDED (PASSED)** |
| **Token Tampering** | Modified JWT Signature | Altered 4 bytes in HMAC signature | Rejected with HTTP 401 "Invalid token" | **DEFENDED (PASSED)** |
| **Volumetric Flood** | Oversized Request Body | 70 KB JSON payload ($> 64\text{ KB}$) | Intercepted by middleware, HTTP 413 | **DEFENDED (PASSED)** |
| **Parser Crash** | Deeply Nested JSON | 25 levels of recursive dict nesting | Intercepted by middleware, HTTP 400 | **DEFENDED (PASSED)** |
| **Media Type Abuse**| Invalid Content-Type | XML payload to JSON endpoint | Intercepted by middleware, HTTP 415 | **DEFENDED (PASSED)** |
| **Credential Replay**| Reused Refresh Token | Re-presenting already-rotated token | Replay detected, all sessions revoked | **DEFENDED (PASSED)** |
| **Brute Force** | Rapid Login Attempts | 6 consecutive failed logins in 10s | Throttled on 6th request with HTTP 429 | **DEFENDED (PASSED)** |
| **Cross-Tenant View**| Unauthorized Workflow Read | User B reading User A's workflow | Generic HTTP 404 Not Found | **DEFENDED (PASSED)** |
| **Cross-Tenant SSE** | Unauthorized Stream Listen | User B subscribing to User A's SSE | Generic HTTP 404 Not Found | **DEFENDED (PASSED)** |

---

## 6. Audit Conclusion & Residual Risks

### Audit Verdict
**PASSED WITH ZERO CRITICAL OR HIGH VULNERABILITIES.**  
The application's identity, ownership, input validation, and rate limiting layers meet production security standards for single-host deployment.

### Residual Operational Considerations
1. **Host-Level TLS Termination**: The application delegates TLS termination to Nginx or an external cloud load balancer. HSTS (`ENFORCE_HTTPS=True`) must be enabled only once a valid TLS certificate is bound to port 443.
2. **Secret Rotation**: `JWT_SECRET_KEY` must be generated uniquely for each deployment environment using `openssl rand -hex 32` and never shared across instances.
3. **Internal Network Binding**: In Docker Compose, the backend port 8000 is internal-only; production operators must maintain this firewall boundary and expose only Nginx on port 80/443.

