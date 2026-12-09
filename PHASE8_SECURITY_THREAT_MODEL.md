# Phase 8 — Security Architecture & Threat Model
## Comprehensive STRIDE Threat Analysis, Asset Classification & Mitigation Architecture

**Document Version:** 1.0.0  
**Phase:** Phase 8.0 (Security Architecture Baseline)  
**Status:** Approved Security Baseline  
**Project:** IP-SAKTI Sahayak  
**Target Environment:** Local / On-Premises Linux/Windows x64, 8 GB RAM, Python 3.13, FastAPI, SQLite 3, ChromaDB  

---

## 1. Introduction & Security Objectives

IP-SAKTI Sahayak provides automated, citation-grounded research assistance in high-stakes legal, regulatory, and intellectual property domains (Ayurveda, Biological Diversity Act, Drugs & Cosmetics Act, Patent Act 1970). 

A security breach or integrity failure in this domain can lead to:
- **Severe legal and commercial damage:** An innovator relying on fabricated or tampered statutory interpretations could face criminal penalties under Section 55 of the Biological Diversity Act or patent revocation under Section 64 of the Patents Act.
- **Exposure of confidential intellectual property:** Ayurvedic innovators submit proprietary botanical formulations, extraction ratios, and commercialization strategies into the query and orchestration engine. Exposure of this data to unauthorized parties destroys patent novelty.
- **Service Denial & Resource Starvation:** On an 8 GB RAM deployment, resource-exhaustion attacks can crash the embedding engine and vector database, causing complete operational failure.

### Security Architecture Objectives
1. **Confidentiality:** Protect user research inquiries, proprietary herbal formulations, and synthesized reports from unauthorized access or cross-tenant leakage.
2. **Integrity:** Mathematically guarantee the immutability of the underlying legal corpus, Knowledge Graph, vector indexes, and synthesized citation linkages.
3. **Availability:** Ensure resilience against denial-of-service (DoS) attacks, concurrent workflow exhaustion, and memory exhaustion within an 8 GB RAM host budget.
4. **Authenticity & Non-Repudiation:** Verify the identity of every interacting client, strictly isolate workflow namespaces, and maintain an immutable audit trail of execution events.
5. **Adversarial Robustness:** Defend the generation and synthesis pipelines against prompt injection, jailbreaks, and attempts to elicit hallucinated citations or bypass mandatory legal disclaimers.

---

## 2. Asset Identification & Classification

| Asset ID | Asset Name | Description | Sensitivity / Impact | Integrity Requirement |
| :--- | :--- | :--- | :--- | :--- |
| **A-01** | **Legal Knowledge Corpus & Manifest** | Raw statutory PDFs, parsed chunks (`5,946` chunks), and cryptographic SHA-256 manifest (`data/corpus_manifest.json`). | Critical / High | **Immutable.** Any unauthorized modification corrupts legal validity across all downstream pipelines. |
| **A-02** | **SQLite Legal Knowledge Graph** | Embedded property graph (`data/graph/legal_kg.db`) containing `2,575` nodes, `5,102` edges, `11,308` provenance links, and `458` temporal validity records. | Critical / High | **Immutable at runtime.** Corruption destroys parent-child statutory hierarchies and temporal filtering. |
| **A-03** | **ChromaDB Vector Indexes** | Neural vector collections (`data/chroma/`) indexing statutory chunks and 7 classical Ayurvedic monographs using `intfloat/multilingual-e5-small`. | High / Medium | **High.** Corrupted embeddings lead to retrieval misses and erroneous safe abstentions. |
| **A-04** | **User Research Inquiries** | Raw natural-language commercialization questions, proprietary botanical ingredient lists, processing methods, and commercial intents. | Confidential / Severe | **Strict Confidentiality.** Exposure destroys trade secret status and patent novelty for applicants. |
| **A-05** | **Synthesized Research Reports** | Multi-page structured reports (`GroundedResearchReport`) containing proprietary legal analyses, ABS risk levels, and prior-art comparisons. | Confidential / Severe | **Confidential & Grounded.** Must not be viewed by unauthorized users or altered in transit. |
| **A-06** | **Workflow State & Telemetry** | Orchestrator state cache / database (`data/orchestrator_state.db`), task execution histories, and SSE event journals. | Medium / Moderate | **Isolated.** Tampering allows unauthorized cancellation or false progress reporting. |
| **A-07** | **System Secrets & Configuration** | API keys, JWT signing keys, CORS origins, and production environment flags (`.env`). | Critical / Severe | **Strictly Protected.** Exposure allows complete authentication bypass and administrative takeover. |

---

## 3. Trust Boundaries & Data Flow Architecture

The system is decomposed into four distinct security zones separated by three explicit trust boundaries:

```
[ UNTRUSTED ZONE: Public Internet / External Network ]
        │
        │ 1. HTTPS / TLS 1.3 Requests
        ▼
══════════════════════════════════════════════════════════ [ TRUST BOUNDARY 1 ]
[ REVERSE PROXY / PERIMETER GATEWAY (Nginx / Caddy) ]
   - TLS Termination & HTTP/2
   - IP Rate Limiting (120 req/min)
   - Connection Pooling & Request Size Cap (64 KB)
        │
        │ 2. Filtered Reverse Proxy Stream
        ▼
══════════════════════════════════════════════════════════ [ TRUST BOUNDARY 2 ]
[ FASTAPI APPLICATION CONTAINER / PROCESS ]
   - Security Headers Middleware (CSP, HSTS, X-Frame)
   - Strict CORS Policy (Explicit Whitelist, No Wildcards)
   - Authentication & JWT / API Key Verification Dependency
   - User Namespace Isolation & Workflow Ownership Enforcement
   - Sliding-Window Rate Limiting Middleware
   - Request Body Size Enforcement Middleware (64 KB cap)
   - Prompt Injection & Payload Sanitization
        │
        │ 3. In-Process Python Method Invocations
        ▼
══════════════════════════════════════════════════════════ [ TRUST BOUNDARY 3 ]
[ ORCHESTRATION & SPECIALIST EXECUTION ENGINE ]
   - Task Decomposer & DAG Planner (Kahn's Algorithm, N<=8, Depth<=3)
   - Execution Engine & ThreadPoolExecutor (max_workers=2, 5s timeout)
   - Specialist Adapters (Classification, ABS, Classical, Prior-Art, RAG, KG)
   - Evidence Aggregator & Cross-Source Reconciliation
   - Grounded Report Synthesis Engine
        │
        │ 4. Local File I/O & Read-Only / WAL Queries
        ▼
[ STORAGE & PERSISTENCE LAYER ]
   - SQLite Legal Knowledge Graph (`legal_kg.db`, Read-Only at runtime)
   - ChromaDB Vector Store (`data/chroma/`, Read-Only at runtime)
   - SQLite Workflow State Store (`orchestrator_state.db`, WAL Mode)
   - Legal Corpus & Cryptographic Manifest (`corpus_manifest.json`, Immutable)
```

---

## 4. Threat Actor Profiles & Personas

1. **TA-1: Unauthenticated External Adversary (Script Kiddie / Scanner):**
   - *Motivation:* Automated reconnaissance, exploiting open APIs, abusing unauthenticated endpoints for free LLM inference, resource exhaustion (DoS).
   - *Capabilities:* Automated vulnerability scanners, brute-force tools, HTTP flooding, large payload injection.
   - *Target:* Public endpoints (`/api/v1/orchestrator/workflows`, `/api/v1/query`, `/docs`).

2. **TA-2: Malicious Registered User / Cross-Tenant Adversary:**
   - *Motivation:* Corporate espionage, stealing competitor patent filings, accessing other innovators' proprietary Ayurvedic formulation queries.
   - *Capabilities:* Valid user authentication, crafting targeted requests to inspect, stream, or cancel other users' workflows by guessing or sniffing `workflow_id`.
   - *Target:* Workflow inspection (`GET /workflows/{id}`), event streaming (`GET /workflows/{id}/events`), and cancellation (`POST /workflows/{id}/cancel`).

3. **TA-3: Adversarial Prompter / Jailbreak Attacker:**
   - *Motivation:* Forcing the assistant to generate false legal assurances ("This formulation is 100% exempt from BDA approval"), bypass Section 3(p) warnings, fabricate judicial precedents, or reveal internal system prompts.
   - *Capabilities:* Prompt injection techniques, token smuggling, instruction hijacking, multi-turn cognitive traps.
   - *Target:* Input query string processed by Query Understanding, LLM Generation, and Synthesis engines.

4. **TA-4: Automated Corpus Scraper / Competitor:**
   - *Motivation:* Bulk scraping the curated, structured Ayurvedic Knowledge Graph and processed legal chunks to duplicate IP-SAKTI Sahayak's proprietary database.
   - *Capabilities:* High-frequency automated API queries traversing the Knowledge Graph and vector search.
   - *Target:* `/api/v1/graph/*`, `/api/v1/query`, `/api/v1/orchestrator/*`.

5. **TA-5: Compromised Local Process / Host Threat:**
   - *Motivation:* File tampering, injecting malicious nodes into the Knowledge Graph, tampering with the corpus manifest.
   - *Capabilities:* Local user access on the host operating system.
   - *Target:* `data/` directory, SQLite database files, ChromaDB directories.

---

## 5. Comprehensive STRIDE Threat Analysis

### 5.1 Spoofing (S)

| ID | Threat Description | Affected Component | Impact | Pre-Mitigation Risk | Mitigation Architecture | Post-Mitigation Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **S-01** | **Anonymous Workflow Creation & Execution:** Attacker invokes `POST /api/v1/orchestrator/workflows` without identity, exhausting resources anonymously. | `/api/v1/orchestrator/workflows` | High | **High** | Mandatory `get_current_user` FastAPI dependency requiring signed JWT or valid API key. Rejects unauthenticated requests with HTTP 401. | **Low** |
| **S-02** | **SSE Stream Hijacking:** Attacker connects to `GET /workflows/{id}/events` without authentication by guessing a UUID, listening to live research outputs. | SSE Endpoint | High | **High** | Enforce token validation on SSE connections via Authorization header or authenticated query parameter `?token=`. Reject unauthorized listeners with 401. | **Low** |
| **S-03** | **Tenant Identity Impersonation:** Attacker supplies arbitrary `user_id` in request headers or body to forge workflow ownership. | Auth Middleware | High | **High** | Extract and verify `user_id` strictly from cryptographically signed JWT claims or server-side API key mappings; ignore client-supplied identity fields. | **Very Low** |

### 5.2 Tampering (T)

| ID | Threat Description | Affected Component | Impact | Pre-Mitigation Risk | Mitigation Architecture | Post-Mitigation Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **T-01** | **Corpus & Manifest Tampering on Disk:** Malicious actor alters text chunks or SHA-256 hashes to inject misleading legal provisions. | `data/corpus_manifest.json`, chunks | Critical | **High** | Cryptographic startup verification: compute SHA-256 hashes of corpus chunks and manifest on startup; enforce read-only filesystem permissions on `data/raw/` and `data/processed/`. | **Low** |
| **T-02** | **Unauthorized Workflow Cancellation:** Tenant A issues `POST /workflows/{id}/cancel` targeting Tenant B's active workflow, terminating their research job. | `/workflows/{id}/cancel` | High | **High** | Strict Ownership Check: verify `workflow.user_id == current_user.id`. Return HTTP 403 Forbidden on mismatch. | **Very Low** |
| **T-03** | **Knowledge Graph Poisoning:** Runtime modification of nodes/edges in `legal_kg.db` to alter statutory parent-child relationships. | `backend/app/services/graph/` | Critical | **High** | Open `legal_kg.db` in strict URI read-only mode (`file:data/graph/legal_kg.db?mode=ro`) during application runtime. | **Very Low** |
| **T-04** | **Citation Tag Fabrication:** Compromised generation prompt outputs fake citations (e.g., `[BDA-Sec-999]`) to mislead the user. | `CitationIntegrator`, `SynthesisValidator` | Severe | **High** | Post-generation cryptographic grounding audit: `SynthesisValidator` rejects any citation tag not present in `AggregatedEvidencePackage` and corpus manifest. | **Very Low** |

### 5.3 Repudiation (R)

| ID | Threat Description | Affected Component | Impact | Pre-Mitigation Risk | Mitigation Architecture | Post-Mitigation Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **R-01** | **Untracked Workflow Actions:** User initiates or cancels a critical commercialization query, but lack of audit logs prevents attribution. | Workflow Coordinator | Medium | **Medium** | Immutable execution event log persisted to SQLite `workflow_events` table recording `timestamp`, `user_id`, `workflow_id`, `action`, and `client_ip`. | **Low** |
| **R-02** | **Disavowal of Regulatory Warnings:** User claims system never warned them about mandatory Biological Diversity Act approval. | Research Report Generator | High | **High** | Every generated report deterministically includes an immutable statutory audit header and non-legal-advice disclaimer recorded in the persistent database. | **Very Low** |

### 5.4 Information Disclosure (I)

| ID | Threat Description | Affected Component | Impact | Pre-Mitigation Risk | Mitigation Architecture | Post-Mitigation Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **I-01** | **Cross-Tenant Workflow Sniffing:** Attacker enumerates or guesses `workflow_id` (`wf-[hex]`) to read other users' confidential formulation reports. | `/workflows/{id}`, `/report` | Critical | **Critical** | Database-backed ownership filter: `SELECT ... WHERE workflow_id = ? AND user_id = ?`. If workflow exists but belongs to another user, return HTTP 403. | **Very Low** |
| **I-02** | **Stack Trace & Internals Leakage:** Unhandled exceptions dump Python file paths, virtualenv paths, and database query parameters to HTTP clients. | Global Exception Handler | Medium | **Medium** | Global exception handler catch-all returning sanitized JSON errors `{"error": "Internal server error", "code": "INTERNAL_ERROR", "request_id": "..."}` without stack traces. | **Low** |
| **I-03** | **Sensitive Data Leakage via OpenAPI Docs:** Publicly accessible `/docs` and `/redoc` reveal internal schema details and API parameters. | FastAPI OpenAPI routes | Low | **Medium** | Disable `/docs`, `/redoc`, and `/openapi.json` when `ENVIRONMENT=production`. | **Very Low** |
| **I-04** | **Query Text Exposure in Server Logs:** Plain-text logging of research queries records proprietary formulations in server access logs. | Logging Middleware | High | **High** | Implement data minimization logging: log only HTTP method, path, status, and duration; scrub or mask query strings from logs. | **Low** |

### 5.5 Denial of Service (DoS)

| ID | Threat Description | Affected Component | Impact | Pre-Mitigation Risk | Mitigation Architecture | Post-Mitigation Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **D-01** | **Memory Exhaustion via Huge JSON Payloads:** Attacker sends a 100 MB POST body to `/workflows`, exhausting server RAM on an 8 GB host. | ASGI HTTP Parsing | High | **Critical** | Request Body Size Middleware: reject any request with `Content-Length > 65,536` bytes with HTTP 413 Payload Too Large before buffering. | **Very Low** |
| **D-02** | **Workflow State Capacity Exhaustion:** Attacker floods system with rapid workflow creations, filling the 50-workflow LRU cache and locking out legitimate users. | `WorkflowStateRegistry` | High | **High** | Sliding-window rate limiting (10 req/min/user) + SQLite persistent backing (removes arbitrary 50 in-memory capacity ceiling). | **Low** |
| **D-03** | **SSE Connection Starvation:** Attacker opens hundreds of concurrent SSE connections without closing them, exhausting thread pools and sockets. | `GET /workflows/{id}/events` | High | **High** | Limit concurrent active SSE connections per user (max 3); enforce idle disconnect timeout (300s) if client stops acknowledging heartbeats. | **Low** |
| **D-04** | **PyTorch CPU Core Starvation:** Multiple complex queries execute dense vector embeddings simultaneously, driving CPU to 100% and starving the OS. | `LegalRetriever`, `ExecutionEngine` | High | **High** | `ThreadPoolExecutor(max_workers=2)` strictly bounds concurrency; per-task timeout (5.0s) and workflow timeout (20.0s) terminate runaway operations. | **Low** |

### 5.6 Elevation of Privilege (E)

| ID | Threat Description | Affected Component | Impact | Pre-Mitigation Risk | Mitigation Architecture | Post-Mitigation Risk |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **E-01** | **Direct Specialist Adapter Invocation:** Attacker attempts to bypass DAG planning and invoke specialist adapters with unauthorized parameters. | Specialist Adapters | High | **High** | Specialist adapters are strictly in-process Python classes not directly exposed to HTTP routing; all execution flows through `WorkflowCoordinator`. | **Very Low** |
| **E-02** | **Role Escalation to Administrator:** Regular user alters JWT payload or header to claim administrative status for system reconfiguration. | JWT Verification | High | **High** | Cryptographically signed tokens (HMAC-SHA256) with securely stored server-side secret; strict signature verification on every request. | **Very Low** |

---

## 6. Threat Risk Assessment & Prioritization Matrix

Each threat is assessed using the **DREAD / CVSS-aligned Risk Rating**:
- **Risk Score** = $\text{Impact} \times \text{Likelihood}$ (Scale: 1 to 25)

```
        ┌────────────────────────────────────────────────────────┐
        │                        IMPACT                          │
        │      Low (1)      Medium (2)    High (3)   Severe (5)  │
┌───────┼────────────────────────────────────────────────────────┤
│Likely │                 I-04, D-02      S-01, S-02   I-01      │
│  (5)  │                                                        │
├───────┼────────────────────────────────────────────────────────┤
│Probab.│                 R-01            D-01, D-03   T-02      │
│  (3)  │                                                        │
├───────┼────────────────────────────────────────────────────────┤
│Unlik. │  I-03           I-02            D-04, T-04   T-01, T-03│
│  (1)  │                                 S-03, E-01   E-02      │
└───────┴────────────────────────────────────────────────────────┘
```

### Critical Vulnerabilities Requiring Immediate Remediation:
1. **I-01 (Cross-Tenant Workflow Sniffing):** Current implementation stores workflows in a global in-memory registry accessible by any client with the `workflow_id`. Requires immediate user ownership binding.
2. **S-01 & S-02 (Unauthenticated Workflow Creation & SSE Sniffing):** Current endpoints lack authentication dependencies. Anyone with network access can create workflows and tap SSE streams.
3. **D-01 (Unbounded Payload DoS):** FastAPI default allows unbounded JSON payloads, making an 8 GB RAM laptop vulnerable to memory exhaustion crashes.
4. **CORS Misconfiguration:** Current `CORSMiddleware` in `main.py` uses `allow_origins=["*"]` with `allow_credentials=True`, violating browser security standards and enabling cross-site data theft.

---

## 7. Security Controls Architecture & Defense-in-Depth

```
Layer 1: Network & Perimeter
   └── Reverse Proxy (TLS 1.3, Rate Limiting: 120/min, 64 KB Body Cap)

Layer 2: Transport & Headers
   └── Security Headers Middleware (CSP, HSTS, X-Frame-Options: DENY, X-Content-Type: nosniff)
   └── Strict CORS Whitelist (Explicit Origins, No Wildcards)

Layer 3: Authentication & Authorization
   └── HTTP Bearer / API Key Dependency
   └── User-Workflow Namespace Isolation (user_id ownership check)
   └── Per-User Idempotency Cache Scoping

Layer 4: Request Intake & Sanitization
   └── 64 KB Payload Size Enforcement Middleware
   └── Query Sanitization (2,000 char cap, null byte check)
   └── Sliding-Window Rate Limiter (10 workflows/min/user)

Layer 5: Execution & Isolation
   └── Bounded Deterministic DAG (Kahn's Algorithm, N<=8, Depth<=3)
   └── ThreadPoolExecutor Concurrency Bounding (max_workers=2)
   └── Strict Per-Task (5s) and Workflow (20s) Timeout Enforcers
   └── In-Process Python Method Execution (No HTTP Loopbacks)

Layer 6: Evidence & Citation Governance
   └── Cryptographic Corpus Grounding (SHA-256 Manifest)
   └── Citation Integrator & Grounding Verifier (Rejects fabricated tags)
   └── Sovereign Jurisdictional Firewall (INDIA vs INTERNATIONAL)
   └── Tri-State Temporal Validity Filter (ACTIVE, INACTIVE, UNKNOWN)

Layer 7: Storage & State Persistence
   └── SQLite WAL Mode with Busy Timeout (5,000 ms)
   └── Read-Only URI Mode for Legal Knowledge Graph (`legal_kg.db?mode=ro`)
   └── Automated 7-Day TTL Pruning of Completed Workflows
```

---

## 8. Residual Risks & Accepted Constraints

1. **Local Host OS Security:**
   - *Risk:* An attacker with root/administrator access on the host operating system can read SQLite database files or manipulate files directly on disk.
   - *Acceptance:* Operating system perimeter security is out of scope for the application layer. Host-level filesystem permissions and disk encryption (e.g., BitLocker / LUKS) must be maintained by the host administrator.
2. **Prompt Injection in Optional LLM Synthesis Mode:**
   - *Risk:* An adversarial user might construct an input designed to persuade the LLM to output non-factual advice.
   - *Mitigation & Acceptance:* In Phase 6.4, we established a **deterministic fallback composer** and a post-synthesis **`SynthesisValidator`** that mathematically verifies all citations and claim links against the `AggregatedEvidencePackage`. If the LLM generates an ungrounded citation or hallucinates a statute, the validator rejects the output and triggers deterministic safe fallback.
3. **8 GB RAM Host Contention:**
   - *Risk:* If external applications (e.g., heavy IDEs, multiple browser tabs) consume 7 GB of RAM, the backend may face memory pressure.
   - *Mitigation & Acceptance:* Backend process RSS is bounded to $\le 1.5$ GB. Production operations should run on a dedicated machine or container with memory limits.

