# Phase 8.2 — Authentication, Authorization & Workflow Ownership Governance Architecture

## Architectural Authority: ADR-015

This document establishes the verified cryptographic authentication, role-based authorization, and tenancy workflow ownership model for **IP-SAKTI Sahayak**.

---

## 1. Executive Summary & Design Principles

Phase 8.0 identified critical security vulnerabilities:
- Unauthenticated access on core query and orchestration endpoints (`/api/v1/query`, `/api/v1/orchestrator/*`).
- Vulnerability to workflow ID guessing and enumeration.
- SSE progress streaming accessible without ownership checks.
- Cross-tenant idempotency collision risks.

Phase 8.2 rectifies these vulnerabilities by enforcing:
1. **Verified Principal Identity:** Every protected endpoint requires an authenticated principal verified via HMAC-SHA256 JSON Web Tokens.
2. **Cryptographic Server-Derivation:** Principal identity is derived strictly from server-side cryptographic verification of access tokens, never trusting client-supplied identity claims (`owner_id`, `user_id`, or `principal_id` in request payloads).
3. **Database Query-Level Ownership Isolation:** Ownership filtering is enforced at the SQL query level (`WHERE workflow_id = ? AND owner_id = ?`), preventing information disclosure and privilege escalation.
4. **Non-Disclosing 404 Not Found Policy:** Inaccessible or foreign workflows return a generic `404 Not Found` rather than `403 Forbidden`, preventing resource enumeration or validation of workflow existence.
5. **Zero External Daemons:** Uses pure Python (`pyjwt`, `bcrypt`) and SQLite WAL persistence, requiring no external PostgreSQL, Redis, Celery, or Keycloak daemon.

---

## 2. Authentication Primitives & Token Lifecycle

### 2.1 Cryptographic Algorithms & Parameters
- **Password Hashing:** Salted Bcrypt with cost factor 12 (`rounds=12`), generating 60-character `$2b$` hashes. Plaintext passwords never touch persistence stores.
- **Access Tokens:** Signed HMAC-SHA256 (`HS256`) JSON Web Tokens with a 32+ byte cryptographic secret (`JWT_SECRET_KEY`).
  - Standard Claims: `sub` (user_id), `username`, `role`, `scopes`, `iss`, `aud`, `iat`, `exp`, `nbf`.
  - Expiration Window: 15 minutes (`AUTH_ACCESS_TOKEN_EXPIRE_MINUTES = 15`).
  - Issuer: `ip-sakti-sahayak`.
  - Audience: `ip-sakti-sahayak-api`.
- **Refresh Tokens:** Opaque cryptographically random tokens (`rtk-<uuid>`) stored as SHA-256 digests in SQLite.
  - Expiration Window: 7 days (`AUTH_REFRESH_TOKEN_EXPIRE_DAYS = 7`).
  - Rotation: Single-use rotation on `/api/v1/auth/refresh`. Using a refresh token issues a new token pair and revokes the predecessor.
  - Revocation: Instant invalidation on `/api/v1/auth/logout`.

```
+-----------------------------------------------------------------------------------+
|                            JWT TOKEN STRUCTURE                                    |
+-----------------------------------------------------------------------------------+
| Header:    {"alg": "HS256", "typ": "JWT"}                                         |
| Payload:   {"sub": "usr-8a21f3", "username": "dr_sharma", "role": "researcher",  |
|             "iss": "ip-sakti-sahayak", "aud": "ip-sakti-sahayak-api",            |
|             "iat": 1731000000, "exp": 1731000900, "scopes": ["research:write"]}  |
| Signature: HMAC-SHA256(Base64(Header) + "." + Base64(Payload), SECRET_KEY)       |
+-----------------------------------------------------------------------------------+
```

---

## 3. Relational Persistence Schema (Migration Version 2)

Phase 8.2 extends `data/orchestration/workflows.db` with Migration 2, introducing `users` and `refresh_tokens`:

```sql
-- Migration 2: Users and Refresh Tokens
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT,
    role TEXT NOT NULL DEFAULT 'researcher',
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_users_username ON users(username);

CREATE TABLE IF NOT EXISTS refresh_tokens (
    token_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    revoked_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_user ON refresh_tokens(user_id);
CREATE INDEX IF NOT EXISTS idx_refresh_tokens_hash ON refresh_tokens(token_hash);
```

---

## 4. Authorization & Workflow Ownership Governance

### 4.1 Ownership Derivation & Enforcement
1. When a user calls `POST /api/v1/orchestrator/workflows`, FastAPI dependency `get_current_principal` validates the Bearer token, extracts `principal.user_id`, and passes it directly to `coordinator.create_workflow(..., owner_id=principal.user_id)`.
2. Any client-supplied `owner_id` or `principal_id` in the JSON request body is completely ignored and overridden.
3. Every subsequent lifecycle and inspection method (`get_status`, `get_plan`, `get_tasks`, `get_report`, `cancel_workflow`, `get_events`) enforces the authenticated `owner_id` in SQL:
   ```sql
   SELECT * FROM workflows WHERE workflow_id = ? AND owner_id = ?;
   ```
4. If a user queries or attempts to cancel another user's workflow, SQLite returns zero rows, the state registry returns `None`, and the endpoint raises `HTTP 404 Not Found`.

### 4.2 Cross-Tenant Idempotency Scoping
Idempotency keys are strictly scoped by composite tuple `(owner_id, request_id)`:
```sql
SELECT workflow_id FROM idempotency_records WHERE owner_id = ? AND request_id = ?;
```
If User A and User B submit the exact same `request_id`, both receive independent, isolated workflows with zero cross-tenant collision.

---

## 5. Authenticated Server-Sent Events (SSE) Streaming

Standard browser `EventSource` lacks native support for custom `Authorization: Bearer <token>` headers. Exposing access tokens in URL query strings poses severe security hazards (logging in access logs, browser history, proxy logs).

Phase 8.2 implements authenticated streaming using standard browser `fetch()` and `ReadableStream`:
- **Protocol:** HTTP GET `/api/v1/orchestrator/workflows/{id}/events`.
- **Headers:** `Authorization: Bearer <token>`, `Accept: text/event-stream`, `Last-Event-ID: <seq>`.
- **Ownership Verification:** Before initiating the event stream generator, the endpoint verifies ownership (`coordinator.get_workflow(wf_id, owner_id=principal.user_id)`). Unauthorized users receive `404 Not Found`.
- **Durable Replay Isolation:** Event replay via `persistence_store.get_events(wf_id, owner_id=principal.user_id, after_seq=...)` enforces owner matching at the SQL layer.

---

## 6. Role-Based Access Control (RBAC)

| Role | Permissions |
|---|---|
| `researcher` | Full access to own research workflows, legal queries, ABS assessments, classical explorer, prior art matcher. Forbidden from user management (`403 Forbidden`). |
| `admin` | All researcher capabilities plus user account provisioning (`POST /api/v1/auth/users`) and administrative oversight. |

---

## 7. Security Invariants Verification Summary

1. **Non-Disclosing 404s:** Cross-tenant workflow inspection, report retrieval, task inspection, plan retrieval, cancellation, and SSE streams return `404 Not Found`.
2. **Zero Plaintext Credentials:** Password hashes verified as valid salted bcrypt hashes with cost factor 12.
3. **Database Invariants Untouched:** Legal Knowledge Graph (`legal_kg.db`) unchanged at `2,575` nodes, `5,102` edges, `11,308` provenance records, `458` temporal records.
4. **Safety Guard Flags Preserved:** `HYBRID_PRODUCTION_ENABLED = False`, `HYBRID_CANARY_ENABLED = False`, `HYBRID_CANARY_PERCENTAGE = 0`.

