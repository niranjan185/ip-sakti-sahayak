# Phase 8 — Requirements Specification
## Production Readiness Assessment, Security Architecture & Operational Hardening

**Document Version:** 1.0.0  
**Phase:** Phase 8.0 (Production Readiness Baseline & Security Architecture)  
**Status:** Approved Baseline  
**Project:** IP-SAKTI Sahayak  
**Target Environment:** Local / On-Premises Linux/Windows x64, 8 GB RAM, Python 3.13, FastAPI, React 19 / Vite, SQLite 3 (WAL mode), ChromaDB  

---

## 1. Executive Summary & Objective

**IP-SAKTI Sahayak** is a domain-specialized, citation-grounded research assistant for Ayurvedic intellectual property rights (IPR), regulatory product classification, Biological Diversity Act (BDA) Access and Benefit-Sharing (ABS), classical Ayurvedic formulary verification, prior-art disclosure analysis, and legal knowledge graph navigation.

With the successful completion of **Phase 6** (Multi-Source Agentic Orchestration), the system possesses a verified, deterministic Directed Acyclic Graph (DAG) query planning and execution engine capable of decomposing complex commercialization inquiries into typed specialist subtasks, aggregating cross-domain legal evidence, and synthesizing structured 13-section research reports.

However, the Phase 6 implementation was developed and evaluated as an **in-memory architectural prototype**. Before the system can be deployed to real-world legal practitioners, researchers, and Ayurvedic MSMEs, it must undergo systematic production hardening, comprehensive security architecture formalization, and operational stabilization.

### Core Phase 8 Objective
Establish a hardened, secure, resource-efficient, and privacy-compliant production baseline for IP-SAKTI Sahayak that:
1. **Guarantees zero degradation of legal safety invariants** (strict citation grounding, zero hallucination, sovereign jurisdictional firewalls, tri-state temporal validity).
2. **Hardens the API against security vulnerabilities** (unauthenticated access, open CORS, arbitrary payload DoS, prompt injection, SSE sniffing, and cross-workflow tampering).
3. **Resolves in-memory lifecycle limitations** by persisting workflow states, task executions, and event logs in an embedded, zero-daemon SQLite WAL database.
4. **Guarantees reliable operation on an 8 GB RAM host** with $< 1.5$ GB peak backend process Resident Set Size (RSS), zero external database services (no Redis, Celery, Kafka, or PostgreSQL), and pre-warmed model lifespans eliminating cold-start latency spikes.
5. **Complies with Indian legal data governance standards**, specifically the **Digital Personal Data Protection Act (DPDPA), 2023** and the **Information Technology Act, 2000**.

---

## 2. Scope Boundaries & Environmental Constraints

### 2.1 In-Scope Capabilities (Phase 8 Production Hardening)
- **Security Architecture & Threat Modeling:** Comprehensive STRIDE threat model, asset classification, attack surface mapping, and risk prioritization.
- **Workflow Persistence Engine:** Zero-daemon, SQLite-backed workflow state registry, task execution log, and event replay store running in Write-Ahead Logging (WAL) mode.
- **Authentication & Authorization Governance:** Lightweight, stateless bearer token / API key authentication with per-user workflow namespace isolation and ownership validation.
- **API Hardening & Defense-in-Depth:** Restricted CORS whitelisting, HTTP security headers (CSP, HSTS, X-Frame-Options, X-Content-Type-Options), strict request size enforcement ($\le 64$ KB), sliding-window rate limiting, and environment-gated API documentation (`/docs`, `/redoc`).
- **SSE Stream Security & Reconnection:** Authenticated Server-Sent Events (SSE) connections with token validation, durable event offset replay from SQLite, and resilient client reconnection.
- **Application Lifecycle & Resource Optimization:** FastAPI lifespan pre-warming of neural embedding models, standardized health endpoints (`/health/live`, `/health/ready`), and graceful worker pool termination.
- **Data Privacy & DPDPA 2023 Alignment:** Query data minimization, PII scrubbing in logging/caching, configurable workflow retention TTL, and transparent statutory consent banners.
- **Lightweight Containerization:** Multi-stage Docker containerization optimized for single-host deployment within an 8 GB RAM envelope.

### 2.2 Out-of-Scope Capabilities (Strict Freezes)
- **No External Infrastructure Daemons:** The system shall NOT introduce Redis, Celery, RabbitMQ, Kafka, PostgreSQL, or Elasticsearch. The lightweight embedded architecture (SQLite + ChromaDB) must be preserved.
- **No Public Cloud Deployment:** Deployment to public cloud clusters, multi-region failover, Kubernetes orchestration, or distributed consensus protocols is strictly out of scope.
- **No Corpus Modifications:** The legal knowledge corpus, SQLite Knowledge Graph (`2,575` nodes, `5,102` edges, `11,308` provenance records, `458` temporal validity records), and ChromaDB collections (`5,946` chunks, `7` monographs) remain strictly immutable.
- **No Modification of Core API Schemas:** Existing contracts for `/api/v1/query` and the structural shape of `/api/v1/orchestrator/*` responses shall not be broken.
- **No Autonomous Agent Loops or Web Scraping:** In accordance with ADR-001 and ADR-014, autonomous ReAct loops, live web browsing, and dynamic tool synthesis remain permanently forbidden.
- **No Automated Legal Decision-Making:** The system remains strictly an evidence-grounded research assistant; mandatory legal disclaimers must never be suppressed.

---

## 3. Production Objectives & Architectural Principles

### 3.1 Architectural Principles
1. **Deterministic Boundedness:** All operations (query parsing, task planning, execution, aggregation, synthesis) must have mathematically provable bounds on runtime, memory, and depth.
2. **Zero Citation Hallucination:** The system must never emit a statutory reference, Gazette notification, or classical treatise citation that is not cryptographically grounded in the verified corpus manifest (`data/corpus_manifest.json`).
3. **Fail-Closed Security:** Unauthenticated requests, malformed payloads, rate-limit violations, and unregistered specialist calls must fail safely with explicit, standardized HTTP error codes without leaking system internals.
4. **Resource Parsimony (8 GB RAM Budget):** The entire application stack (backend ASGI, embedding model, SQLite, ChromaDB, and frontend static server) must operate smoothly on a standard 8 GB RAM laptop or edge workstation without memory starvation or swap thrashing.
5. **State Durability & Crash Recovery:** If the backend process crashes or restarts, all active and completed workflow states, task statuses, and emitted events must be recoverable from disk.

---

## 4. Functional Requirements (FR)

### FR-1: Persistent Workflow Lifecycle Management
- **FR-1.1:** The orchestrator state registry must persist all workflow metadata (`workflow_id`, `user_id`, `query_text`, `status`, `progress_percent`, `created_at`, `updated_at`, `completed_at`, `error_message`) to an embedded SQLite database (`data/orchestrator_state.db`).
- **FR-1.2:** The task execution state of each subtask (`task_id`, `domain`, `status`, `attempt_count`, `admitted_evidence_count`, `error_message`, `execution_time_ms`) must be persisted atomically on transition.
- **FR-1.3:** The synthesized research report (`GroundedResearchReport` JSON) must be stored in the persistent database upon successful completion.
- **FR-1.4:** The SQLite database must operate in Write-Ahead Logging (`PRAGMA journal_mode=WAL;`) with `PRAGMA synchronous=NORMAL;` and a busy timeout of at least 5,000 ms to support concurrent non-blocking reads and writes.

### FR-2: Client Session & Workflow Recovery
- **FR-2.1:** When a user reloads or revisits the web UI, the frontend must be able to restore the workflow from its stored `workflow_id` via `GET /api/v1/orchestrator/workflows/{id}`, receiving the exact state even if the backend process restarted in the interim.
- **FR-2.2:** Reconnecting to `GET /api/v1/orchestrator/workflows/{id}/events` must replay all past lifecycle events up to the current state from persistent storage using standard `Last-Event-ID` header negotiation or query parameter.

### FR-3: User Identity & Workflow Ownership Isolation
- **FR-3.1:** All orchestration endpoints must identify the requesting user/client via an `Authorization: Bearer <token>` or `X-API-Key: <key>` header.
- **FR-3.2:** Every created workflow must be strictly bound to the `user_id` extracted from the credentials.
- **FR-3.3:** Any attempt by User A to inspect (`GET /workflows/{id}`), read the plan (`GET /workflows/{id}/plan`), stream events (`GET /workflows/{id}/events`), or cancel (`POST /workflows/{id}/cancel`) a workflow owned by User B must be rejected with HTTP 403 Forbidden.
- **FR-3.4:** The request idempotency cache must be scoped per-user: `(user_id, request_id) -> workflow_id`.

### FR-4: Model Pre-Warming & Zero-Cold-Start Retrieval
- **FR-4.1:** The FastAPI application lifespan context manager (`lifespan`) must pre-load the SentenceTransformer embedding model (`intfloat/multilingual-e5-small`) into memory during application startup.
- **FR-4.2:** Application startup must execute a dummy embedding inference to warm PyTorch CPU kernels before accepting incoming HTTP requests.
- **FR-4.3:** Initial request latency must not exceed normal warm retrieval latency ($< 250$ ms), completely eliminating the 17–21 second cold-start delay.

### FR-5: Health Diagnostics & Observability
- **FR-5.1:** Implement `GET /health/live` returning HTTP 200 `{"status": "alive"}` immediately to verify the ASGI process is responsive.
- **FR-5.2:** Implement `GET /health/ready` verifying:
  - SQLite Legal Knowledge Graph accessibility and table integrity.
  - SQLite Workflow State database accessibility and write readiness.
  - ChromaDB vector store collection readiness (`5,946` chunks).
  - SentenceTransformer model readiness.
  - Background threadpool worker availability.
- **FR-5.3:** If any critical subsystem is unavailable, `/health/ready` must return HTTP 503 Service Unavailable with a detailed diagnostics payload.

### FR-6: Graceful Process Lifecycle & Worker Pool Termination
- **FR-6.1:** Upon receiving `SIGTERM` or `SIGINT`, the backend lifespan shutdown handler must signal cooperative cancellation (`cancellation_token.cancel()`) to all currently running workflows.
- **FR-6.2:** Active background worker threads in `WorkflowCoordinator._bg_executor` and `ExecutionEngine` must be given a bounded grace period (maximum 5.0 seconds) to terminate cleanly.
- **FR-6.3:** Any workflows that do not complete within the grace period must be marked as `FAILED` with error message `"Process terminated during execution"` in SQLite before the database connection closes.

---

## 5. Security & Threat Mitigation Requirements (SR)

### SR-1: Authentication & Authorization Governance
- **SR-1.1:** Implement a pluggable, lightweight authentication dependency for FastAPI supporting:
  - Fixed-token development mode (configured via environment variable `API_AUTH_TOKEN`).
  - Signed JWT token verification for multi-user deployments.
- **SR-1.2:** Unauthenticated requests to protected endpoints (`/api/v1/orchestrator/*`, `/api/v1/query`) must be rejected with HTTP 401 Unauthorized.
- **SR-1.3:** Health endpoints (`/health`, `/health/live`, `/health/ready`) and static frontend assets must remain accessible without authentication.

### SR-2: Cross-Origin Resource Sharing (CORS) Lockdown
- **SR-2.1:** Remove wildcard CORS (`allow_origins=["*"]`) combined with `allow_credentials=True`.
- **SR-2.2:** Configure explicit origin whitelisting via environment variable `CORS_ALLOWED_ORIGINS` (defaulting strictly to `["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:3000"]`).
- **SR-2.3:** Disallow wildcard origins when credentials (`cookies`, `Authorization` headers) are supported.

### SR-3: HTTP Security Headers Middleware
- **SR-3.1:** Implement a custom ASGI security headers middleware injecting the following headers into every response:
  - `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ws:; frame-ancestors 'none';`
  - `X-Frame-Options: DENY` (clickjacking defense).
  - `X-Content-Type-Options: nosniff` (MIME-sniffing defense).
  - `Referrer-Policy: strict-origin-when-cross-origin`.
  - `Permissions-Policy: geolocation=(), camera=(), microphone=()`.
  - `Strict-Transport-Security: max-age=31536000; includeSubDomains` (when running under HTTPS).

### SR-4: Request Payload & Size Limits
- **SR-4.1:** Implement request size validation middleware enforcing a strict maximum payload size of **64 KB** on all POST/PUT requests.
- **SR-4.2:** Payloads exceeding the limit must be immediately rejected with HTTP 413 Payload Too Large before buffering into memory, preventing memory exhaustion attacks.

### SR-5: Rate Limiting & Anti-Abuse Controls
- **SR-5.1:** Implement an in-memory sliding-window rate limiter keyed by client IP or authenticated `user_id`.
- **SR-5.2:** Enforce the following baseline rate limits:
  - `POST /api/v1/orchestrator/workflows`: Maximum 10 requests per minute per user/IP.
  - `POST /api/v1/query`: Maximum 30 requests per minute per user/IP.
  - General inspection endpoints: Maximum 120 requests per minute per user/IP.
- **SR-5.3:** Rate-limited requests must return HTTP 429 Too Many Requests with a `Retry-After` header.

### SR-6: Input Sanitization & Adversarial Prompt Hardening
- **SR-6.1:** Query intake validation must reject inputs containing null bytes, non-printable control characters, or strings exceeding 2,000 characters.
- **SR-6.2:** Implement heuristic prompt injection filtering to detect attempts to bypass legal disclaimers, extract system prompts, or command the LLM to fabricate statutory citations.
- **SR-6.3:** Grounded answer generation and synthesis engines must enforce system prompt guardrails requiring explicit citation grounding and immediate fallback to safe abstention if evidence is missing.

### SR-7: API Documentation Hardening
- **SR-7.1:** OpenAPI Swagger UI (`/docs`) and ReDoc (`/redoc`) must be conditionally enabled based on the `ENVIRONMENT` configuration setting (`ENVIRONMENT=development`).
- **SR-7.2:** In production mode (`ENVIRONMENT=production`), interactive API documentation routes must return HTTP 404 Not Found.

### SR-8: SSE Stream Security
- **SR-8.1:** The SSE streaming endpoint `GET /api/v1/orchestrator/workflows/{id}/events` must enforce token validation.
- **SR-8.2:** Because the standard browser `EventSource` API does not support custom HTTP headers, the endpoint must accept the token via a validated query parameter `?token=<jwt_or_key>` in addition to the standard `Authorization` header.
- **SR-8.3:** SSE connections with missing or invalid tokens must be rejected with HTTP 401 Unauthorized before upgrading to an event stream.

---

## 6. Privacy, Governance & Regulatory Compliance (PR)

### PR-1: Digital Personal Data Protection Act (DPDPA) 2023 Alignment
- **PR-1.1:** Research queries entered into IP-SAKTI Sahayak may contain personal data (inventor names, applicant identity, proprietary botanical harvest locations). The system must treat all query text as confidential business and personal data.
- **PR-1.2:** The system must implement data minimization: personal identifiers shall not be extracted, indexed, or shared with third-party logging services.

### PR-2: Query Anonymization & Logging Controls
- **PR-2.1:** Standard application access logs must NOT log full query strings or payload bodies in plain text.
- **PR-2.2:** When debug logging is enabled, sensitive fields must be masked (e.g., query strings truncated or hashed).

### PR-3: Data Retention & Automated Workflow Purging
- **PR-3.1:** Persistent workflow records and event streams in `orchestrator_state.db` must have a configurable Time-To-Live (TTL), defaulting to **7 days** (`ORCHESTRATOR_STATE_RETENTION_DAYS=7`).
- **PR-3.2:** A scheduled vacuum and pruning task must purge completed workflows and associated events older than the TTL.

### PR-4: User Notice & Statutory Disclaimer
- **PR-4.1:** The web interface must display a prominent, non-dismissible statutory disclaimer stating that IP-SAKTI Sahayak provides research assistance based on indexed legal texts and does not constitute formal legal advice or representation.

---

## 7. Reliability, Operational & Performance Constraints (RC)

### RC-1: Host Resource Budget (Strict 8 GB RAM Envelope)
- **RC-1.1:** Total resident memory (RSS) consumed by the backend FastAPI process (including Python runtime, PyTorch CPU libraries, SentenceTransformer weights, SQLite connections, and ChromaDB cache) must not exceed **1.5 GB**.
- **RC-1.2:** Peak memory overhead during concurrent orchestration execution (2 worker threads) must not exceed **150 MB** above baseline.
- **RC-1.3:** The system must run stably alongside the operating system and web browser on an 8 GB RAM workstation without triggering OOM killer or swapping.

### RC-2: In-Process Lightweight Architecture
- **RC-2.1:** All specialist services (Product Classifier, ABS Engine, Classical Formulary, Prior-Art Matcher, Legal RAG, KG Engine) must be invoked in-process via direct Python method calls.
- **RC-2.2:** Zero external daemon services are permitted. Persistence must rely solely on file-based SQLite and local ChromaDB directory storage.

### RC-3: Latency & Throughput Targets
- **RC-3.1:** Query decomposition and DAG task planning latency: $< 2.0$ ms (P95).
- **RC-3.2:** Pre-warmed vector retrieval latency: $< 200$ ms (P95) on CPU.
- **RC-3.3:** Cross-source evidence aggregation latency: $< 10.0$ ms (P95).
- **RC-3.4:** Markdown report synthesis latency: $< 5.0$ ms (P95) in deterministic fallback mode.
- **RC-3.5:** Total warm end-to-end multi-source workflow latency: $< 5.0$ seconds (P95) when executing up to 8 subtasks with 2 worker threads.

### RC-4: Storage Persistence & Concurrency Guarantees
- **RC-4.1:** SQLite state database must utilize WAL mode to allow concurrent readers while a task state update is written.
- **RC-4.2:** SQLite write operations must be wrapped in transactional retry blocks with exponential backoff if `sqlite3.OperationalError: database is locked` occurs.
- **RC-4.3:** Vector store writes during corpus updates must be strictly serialized to prevent index corruption.

---

## 8. Acceptance Criteria & Verification Matrix

| Requirement ID | Verification Method | Success Criteria |
| :--- | :--- | :--- |
| **FR-1** | Unit & Integration Test | Workflow state, tasks, and reports survive backend process restart; full state reloaded from SQLite. |
| **FR-2** | E2E Browser Test | Frontend reloads with active `workflow_id` and restores progress and reports without 404 errors. |
| **FR-3** | Security Test | Unauthenticated access returns 401; cross-user inspection returns 403 Forbidden. |
| **FR-4** | Benchmark Script | First query latency $< 300$ ms post-startup; zero 17–21s cold start spikes observed. |
| **FR-5** | HTTP Probe Test | `GET /health/live` returns 200; `GET /health/ready` returns 200 with all subsystem checks passing. |
| **FR-6** | SIGTERM Test | On shutdown, running tasks are cancelled gracefully within 5s; DB closed without lock file leak. |
| **SR-1** | Security Test | Missing token rejected; invalid token rejected; valid token admitted. |
| **SR-2** | CORS Audit | Preflight request from unauthorized origin rejected; wildcard origin disallowed with credentials. |
| **SR-3** | Header Scan | All 6 security headers present on every HTTP response. |
| **SR-4** | Payload Test | POST request $> 64$ KB immediately rejected with HTTP 413. |
| **SR-5** | Rate Limit Test | 11th workflow creation within 60s receives HTTP 429 with `Retry-After` header. |
| **SR-6** | Adversarial Test | Prompt injection attempts detected and safely neutralized without leaking prompt templates. |
| **SR-7** | Config Test | In production mode, `/docs` and `/redoc` return HTTP 404. |
| **SR-8** | SSE Security Test | SSE connection without valid token rejected with HTTP 401 before stream connection. |
| **PR-1 - PR-4** | Privacy Audit | No raw queries in standard logs; 7-day TTL pruning successfully deletes expired workflows. |
| **RC-1** | Memory Profiler | Backend RSS $\le 1.5$ GB under sustained 10-query concurrent load on 8 GB RAM host. |
| **RC-3** | Latency Benchmark | Warm multi-source workflow completes in $< 5.0$ seconds on CPU. |

