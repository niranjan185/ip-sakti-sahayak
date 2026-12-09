# Phase 8 — Implementation Roadmap
## Production Hardening, Security Architecture & Operational Stabilization

**Document Version:** 1.0.0  
**Phase:** Phase 8.0 (Implementation Roadmap Baseline)  
**Status:** Approved Roadmap Baseline  
**Project:** IP-SAKTI Sahayak  
**Target Environment:** Local / On-Premises Linux/Windows x64, 8 GB RAM, Python 3.13, FastAPI, SQLite 3, ChromaDB  

---

## 1. Overview & Phasing Strategy

Phase 8 transitions IP-SAKTI Sahayak from an evaluated research orchestration prototype into a secure, hardened, resilient, and production-ready research platform.

To manage risk, preserve data invariants, and maintain mathematical citation guarantees, Phase 8 is partitioned into **six bounded, sequential subtasks (Tasks 8.1 to 8.6)**. Each task has explicit prerequisites, architectural scope, required deliverables, test suites, and strict acceptance criteria.

```
┌────────────────────────────────────────────────────────────────────────┐
│ Phase 8.0: Production Readiness Assessment & Security Architecture     │
│ [CURRENT BASELINE - Approved Requirements, Threat Model & Roadmap]     │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Task 8.1: SQLite-Backed Workflow & Event Persistence                   │
│ - Zero-daemon SQLite WAL database (orchestrator_state.db)              │
│ - Durable workflows, tasks, reports, and event replay                  │
│ - Automated 7-day TTL pruning background task                          │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Task 8.2: Authentication, Authorization & Workflow Ownership Governance│
│ - Pluggable bearer token / API key authentication dependency           │
│ - Tenant-isolated workflow namespaces (user_id binding)                │
│ - Authenticated SSE streaming & per-user idempotency scoping           │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Task 8.3: API Hardening, Middleware & Defense-in-Depth                 │
│ - Restricted CORS whitelisting (elimination of wildcard + credentials) │
│ - Security headers middleware (CSP, HSTS, X-Frame-Options, etc.)       │
│ - 64 KB request payload capping & sliding-window rate limiting         │
│ - Input sanitization & environment-gated API documentation             │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Task 8.4: Lifespan Model Pre-Warming, Health Probes & Graceful Shutdown│
│ - Pre-warm SentenceTransformer in lifespan startup (<250ms 1st query)  │
│ - Standardized /health/live and /health/ready probes                   │
│ - Graceful SIGTERM worker thread draining (5.0s timeout) & WAL flush   │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Task 8.5: Lightweight Docker Containerization & Single-Host Deploy     │
│ - Multi-stage Dockerfile (Node 20 frontend + Python 3.13 slim backend)  │
│ - Nginx reverse proxy configuration with SSE buffer bypass             │
│ - Docker Compose configuration bounded to 1.8 GB RAM envelope          │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Task 8.6: Final Production Verification, Security Audit & Benchmark    │
│ - OWASP API security penetration & adversarial injection audit        │
│ - Multi-user concurrency & memory stability test on 8 GB RAM host     │
│ - Verification of historical database invariants & benchmark baselines │
│ - Production sign-off and milestone closure                            │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 2. Detailed Task Breakdown

### Task 8.1: SQLite-Backed Workflow & Event Persistence
- **Classification:** Implementation (Backend Persistence).
- **Prerequisites:** Phase 8.0 baseline approval.
- **Architectural Scope:**
  1. Design and implement `SQLiteWorkflowStateStore` in `backend/app/services/orchestration/persistence.py`.
  2. Implement SQLite schema:
     - `workflows`: `workflow_id` (PK), `user_id`, `query_text`, `status`, `progress_percent`, `created_at`, `updated_at`, `completed_at`, `error_message`.
     - `workflow_tasks`: `task_id` (PK), `workflow_id` (FK), `domain`, `status`, `attempt_count`, `admitted_evidence_count`, `error_message`, `execution_time_ms`.
     - `workflow_reports`: `workflow_id` (PK), `report_json`, `created_at`.
     - `workflow_events`: `event_seq` (PK Auto), `workflow_id` (FK), `event_type`, `event_data`, `created_at`.
     - `idempotency_keys`: `user_id`, `request_id`, `workflow_id`, `created_at`.
  3. Configure SQLite connection with `PRAGMA journal_mode=WAL;`, `PRAGMA synchronous=NORMAL;`, and `PRAGMA busy_timeout=5000;`.
  4. Refactor `WorkflowStateRegistry` to use `SQLiteWorkflowStateStore` as write-through persistent store with in-memory LRU read cache.
  5. Enable durable event streaming: rehydrate past events from `workflow_events` table supporting `Last-Event-ID`.
  6. Implement periodic 7-day TTL pruner purging old completed workflows.
- **Deliverables:**
  - `backend/app/services/orchestration/persistence.py`
  - Refactored `backend/app/services/orchestration/state_registry.py`
  - Refactored `backend/app/services/orchestration/workflow_coordinator.py`
  - Test Suite: `tests/test_workflow_persistence.py` (Persistence, restart recovery, WAL concurrency, TTL pruning).
- **Acceptance Criteria:**
  - Workflows created in one process can be completely read, queried, and inspected after process termination.
  - Zero `database is locked` errors during concurrent task updates.
  - Reconnecting to SSE stream replays all historical events from SQLite.

---

### Task 8.2: Authentication, Authorization & Workflow Ownership Governance
- **Classification:** Implementation (Security & Auth).
- **Prerequisites:** Task 8.1 completed.
- **Architectural Scope:**
  1. Implement `backend/app/core/security.py` providing:
     - Token generation and verification (HMAC-SHA256 signed JWT).
     - Fixed API key support for single-user/development mode.
     - FastAPI dependency `get_current_user` returning `UserIdentity(id, username, roles)`.
  2. Add `user_id` column to `workflows` table and `WorkflowState` schema.
  3. Inject `get_current_user` into all `/api/v1/orchestrator/*` and `/api/v1/query` routes.
  4. Enforce strict ownership validation:
     - `GET /workflows/{id}`: HTTP 403 if `workflow.user_id != user.id`.
     - `GET /workflows/{id}/plan`: HTTP 403 if unauthorized.
     - `GET /workflows/{id}/tasks`: HTTP 403 if unauthorized.
     - `GET /workflows/{id}/report`: HTTP 403 if unauthorized.
     - `POST /workflows/{id}/cancel`: HTTP 403 if unauthorized.
  5. Secure SSE endpoint: accept token via standard `Authorization: Bearer <token>` header or `?token=<token>` query parameter.
  6. Scope request idempotency to `(user_id, request_id)`.
  7. Update frontend `api.js` to send authentication headers and pass token to `EventSource`.
- **Deliverables:**
  - `backend/app/core/security.py`
  - Updated `backend/app/api/v1/endpoints/orchestrator.py`
  - Updated `backend/app/schemas/orchestrator.py`
  - Updated `frontend/src/api.js`
  - Test Suite: `tests/test_auth_ownership.py` (Unauthenticated 401, cross-user 403, SSE token auth, scoped idempotency).
- **Acceptance Criteria:**
  - Unauthenticated access rejected with 401.
  - Cross-tenant inspection or cancellation rejected with 403.
  - SSE connections require valid credentials.

---

### Task 8.3: API Hardening, Middleware & Defense-in-Depth
- **Classification:** Implementation (API Hardening).
- **Prerequisites:** Task 8.2 completed.
- **Architectural Scope:**
  1. Restrict CORS in `backend/app/main.py`: read `CORS_ALLOWED_ORIGINS` from config; strictly disallow wildcard `*` with credentials.
  2. Implement custom ASGI `SecurityHeadersMiddleware`:
     - `Content-Security-Policy: default-src 'self'; ...`
     - `X-Frame-Options: DENY`
     - `X-Content-Type-Options: nosniff`
     - `Referrer-Policy: strict-origin-when-cross-origin`
  3. Implement `RequestSizeLimitMiddleware` enforcing a strict maximum payload size of 64 KB on all incoming POST/PUT requests (returns HTTP 413).
  4. Implement sliding-window rate limiting middleware (`RateLimitMiddleware`) enforcing 10 workflow creations per minute per user/IP (returns HTTP 429 with `Retry-After`).
  5. Add input sanitization utility in query intake (rejects null bytes, strips control chars, enforces 2,000 char cap).
  6. Conditionally disable OpenAPI documentation (`/docs`, `/redoc`, `/openapi.json`) when `ENVIRONMENT=production`.
- **Deliverables:**
  - `backend/app/middleware/security.py`
  - `backend/app/middleware/rate_limit.py`
  - `backend/app/middleware/request_size.py`
  - Updated `backend/app/main.py`
  - Test Suite: `tests/test_api_hardening.py` (CORS preflight, headers check, 413 payload size, 429 rate limit, docs gating).
- **Acceptance Criteria:**
  - 100% of responses carry all required security headers.
  - Payloads $> 64$ KB immediately rejected with 413.
  - Rate limiting triggers cleanly on 11th request.
  - Interactive docs inaccessible in production.

---

### Task 8.4: Lifespan Model Pre-Warming, Health Probes & Graceful Shutdown
- **Classification:** Implementation (Lifecycle & Reliability).
- **Prerequisites:** Task 8.1 & 8.3 completed.
- **Architectural Scope:**
  1. Refactor `lifespan` in `backend/app/main.py`:
     - Load `intfloat/multilingual-e5-small` into memory during startup.
     - Execute dummy embedding inference to warm PyTorch CPU kernels.
     - Initialize SQLite state database and verify Legal Knowledge Graph and ChromaDB.
  2. Implement standardized health probes:
     - `GET /health/live`: Fast liveness probe (HTTP 200).
     - `GET /health/ready`: Comprehensive readiness probe inspecting model warmup, Knowledge Graph, ChromaDB, and SQLite state store.
  3. Implement graceful shutdown protocol:
     - Listen for `SIGTERM` / `SIGINT`.
     - Set `is_ready = False`.
     - Signal cooperative cancellation to all running workflows.
     - Drain background worker thread pool with 5.0-second timeout.
     - Flush SQLite WAL checkpoints and close database connections cleanly.
- **Deliverables:**
  - Updated `backend/app/main.py`
  - Updated `backend/app/services/orchestration/workflow_coordinator.py`
  - Test Suite: `tests/test_lifespan_health.py` (Model pre-warming latency, /health/live, /health/ready degraded vs ready, graceful shutdown).
- **Acceptance Criteria:**
  - Initial query latency $< 250$ ms post-startup (zero cold-start delay).
  - `/health/ready` returns 503 during startup and 200 when ready.
  - Graceful shutdown cancels in-flight workflows without database corruption.

---

### Task 8.5: Lightweight Docker Containerization & Single-Host Deployment
- **Classification:** Infrastructure & Deployment.
- **Prerequisites:** Tasks 8.1 to 8.4 completed.
- **Architectural Scope:**
  1. Author production multi-stage `Dockerfile`:
     - Stage 1: Build React 19 frontend with Node 20.
     - Stage 2: Minimal Python 3.13 slim backend with CPU-only PyTorch.
  2. Configure Nginx Alpine reverse proxy (`docker/nginx/nginx.conf`):
     - Static file serving from `/dist`.
     - Reverse proxy `/api/` to backend.
     - Disable proxy buffering for SSE (`proxy_buffering off;`).
     - Request body size limit `client_max_body_size 64k;`.
  3. Author `docker-compose.yml` enforcing:
     - Backend resource limits: `cpus: "2.5"`, `memory: 1800M`.
     - Read-only volume mounts for legal corpus, knowledge graph, and vector database.
     - Persistent volume for SQLite state store.
  4. Create deployment verification script (`scripts/verify_deployment.sh` / `.ps1`).
- **Deliverables:**
  - `Dockerfile`
  - `docker/nginx/nginx.conf`
  - `docker-compose.yml`
  - `scripts/verify_deployment.py`
- **Acceptance Criteria:**
  - Stack builds and starts cleanly in Docker.
  - Peak container memory remains $< 1.5$ GB under active query load.
  - SSE events stream seamlessly through Nginx without buffering delay.

---

### Task 8.6: Final Production Verification, Security Audit & Benchmark Sign-Off
- **Classification:** Verification, Security Audit & Acceptance.
- **Prerequisites:** Tasks 8.1 through 8.5 completed.
- **Architectural Scope:**
  1. Automated Security Penetration Audit:
     - Test OWASP API vulnerabilities: unauthenticated access, IDOR (cross-tenant access), SQL injection, XSS, rate limiting bypass.
     - Adversarial prompt injection testing against LLM synthesis guardrails.
  2. High-Concurrency Stress Test:
     - Run 20 concurrent multi-source workflows.
     - Monitor process RSS via `psutil` to verify zero memory leaks and containment within 1.5 GB.
  3. Database Invariant Audit:
     - Verify SQLite Knowledge Graph: 2,575 nodes, 5,102 edges, 11,308 provenance records, 458 temporal records.
     - Verify ChromaDB: 5,946 chunks, 7 classical monographs.
     - Verify production guard flags: `HYBRID_PRODUCTION_ENABLED = False`.
  4. Master Regression Suite Execution:
     - Run all 166 cumulative Phase 6 tests + all new Phase 8 tests.
  5. Author Final Production Sign-Off Report (`PHASE8_TASK_8_6_FINAL_REPORT.md`).
- **Deliverables:**
  - `tests/test_production_security_audit.py`
  - `data/eval/phase8_production_benchmark_results.json`
  - `PHASE8_TASK_8_6_FINAL_REPORT.md`
- **Acceptance Criteria:**
  - 100% test pass rate across all suites.
  - Zero critical or high security vulnerabilities.
  - 100% preservation of all database invariants.

---

## 3. Implementation Schedule & Dependencies

| Task ID | Component | Est. Complexity | Dependencies |
| :--- | :--- | :--- | :--- |
| **Task 8.1** | SQLite Workflow & Event Persistence | Medium | Phase 8.0 Approval |
| **Task 8.2** | Authentication & Ownership Governance | Medium | Task 8.1 |
| **Task 8.3** | API Hardening & Security Middleware | Medium | Task 8.2 |
| **Task 8.4** | Lifespan Pre-Warming & Graceful Shutdown | Low-Medium | Task 8.1, Task 8.3 |
| **Task 8.5** | Docker Containerization & Compose | Medium | Task 8.4 |
| **Task 8.6** | Final Security Audit & Production Sign-Off | High | Tasks 8.1 – 8.5 |

