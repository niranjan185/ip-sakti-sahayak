# Phase 8 — Production Deployment Architecture
## Lightweight Topology, Containerization, Lifespan Pre-Warming & Operational Resilience

**Document Version:** 1.0.0  
**Phase:** Phase 8.0 (Deployment Architecture Baseline)  
**Status:** Approved Architectural Baseline  
**Project:** IP-SAKTI Sahayak  
**Target Host:** Single-Node Linux/Windows x64 Host, 8 GB Physical RAM, 4 CPU Cores, SSD Storage  

---

## 1. Production Deployment Topology

IP-SAKTI Sahayak is architected as an **in-process, zero-external-daemon, edge-deployable application**. It does not require separate database servers (PostgreSQL, MySQL), message brokers (RabbitMQ, Kafka), or distributed caches (Redis). 

All persistence, vector indexing, graph traversal, and orchestration execute within a single containerized or local environment, fronted by a high-performance reverse proxy.

```
┌────────────────────────────────────────────────────────────────────────┐
│                        CLIENT WORKSTATION / BROWSER                    │
│   React 19 SPA (UI, Live DAG View, SSE Event Stream, Citation Viewer)  │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │ HTTPS / WSS / SSE (Port 443/80)
                                     ▼
┌────────────────────────────────────────────────────────────────────────┐
│               REVERSE PROXY & GATEWAY LAYER (Nginx Alpine)             │
│   - TLS 1.3 Termination & HTTP/2                                       │
│   - Static Asset Caching (/dist/* -> Cache-Control: max-age=31536000)   │
│   - SSE Streaming Buffering Disabled (proxy_buffering off)             │
│   - Security Headers Injection (CSP, HSTS, X-Frame, X-Content-Type)    │
│   - Rate Limiting (10 req/min for /workflows, 120 req/min general)     │
│   - Request Payload Capping (client_max_body_size 64k)                 │
└────────────────────────────────────┬───────────────────────────────────┘
                                     │ Reverse Proxy HTTP (Port 8000)
                                     ▼
┌────────────────────────────────────────────────────────────────────────┐
│                 ASGI APPLICATION SERVER (Uvicorn / FastAPI)             │
│                                                                        │
│  Lifespan Context Manager:                                             │
│    - Pre-warms SentenceTransformer ("intfloat/multilingual-e5-small")  │
│    - Pre-mounts SQLite Legal KG & ChromaDB collections                 │
│    - Initializes SQLite State DB (WAL Mode) & Purge Timer              │
│    - Handles Graceful SIGTERM Shutdown & Worker Thread Draining        │
│                                                                        │
│  FastAPI Security & Middleware Pipeline:                               │
│    - Security Headers Middleware                                       │
│    - Request Body Size Enforcement Middleware (64 KB Cap)              │
│    - Sliding-Window In-Memory Rate Limiter                             │
│    - Pluggable Bearer Token / API Key Auth Dependency                  │
│    - Tenant-Scoped Workflow Ownership Verifier                         │
│                                                                        │
│  In-Process Core & Orchestration Engine:                               │
│    - Deterministic Kahn's DAG Planner (N<=8 tasks, Depth<=3)           │
│    - In-Process ThreadPoolExecutor (max_workers=2, 5s task timeout)    │
│    - 7 Specialist Adapters (Direct Python method calls)                │
│    - Evidence Aggregator & Provenance Verifier (SHA-256 checks)        │
│    - Grounded Report Synthesis Engine & Markdown Composer              │
│    - SSE Event Dispatcher with Last-Event-ID Durable Replay            │
└───────────────────────┬─────────────────────────┬──────────────────────┘
                        │ Read-Only               │ Read-Write (WAL)
                        ▼                         ▼
┌───────────────────────────────────┐ ┌──────────────────────────────────┐
│      IMMUTABLE LEGAL DATA LAYER   │ │    PERSISTENT OPERATIONAL STATE  │
│ - SQLite Legal KG (legal_kg.db)   │ │ - SQLite State DB                │
│   (2,575 nodes, 5,102 edges, RO)  │ │   (orchestrator_state.db, WAL)   │
│ - ChromaDB Vector Store           │ │   • workflows (metadata & status)│
│   (5,946 chunks, 7 monographs)    │ │   • workflow_tasks (attempts/ms) │
│ - Corpus Manifest & Chunks        │ │   • workflow_reports (JSON)      │
│   (data/corpus_manifest.json)     │ │   • workflow_events (durable log)│
│                                   │ │   • idempotency_keys (scoped)    │
└───────────────────────────────────┘ └──────────────────────────────────┘
```

---

## 2. Single-Node Containerization Architecture

The deployment architecture utilizes a **multi-stage Docker build** that produces a minimal, secure, and resource-bounded container image.

### 2.1 Multi-Stage Dockerfile Concept
- **Stage 1 (Frontend Builder):** Uses `node:20-alpine` to compile the React 19 application (`npm run build`), generating static assets in `/frontend/dist`.
- **Stage 2 (Backend Runtime):** Uses `python:3.13-slim` (Debian Bookworm) with CPU-only wheels for PyTorch (`torch --index-url https://download.pytorch.org/whl/cpu`) to keep image size small ($\approx 850$ MB total).
- **Security Posture:** Non-root user (`appuser:10001`), no compiler tools in runtime stage, read-only root filesystem.

### 2.2 Docker Compose Specification (`docker-compose.yml`)
The orchestration stack comprises two lightweight containers connected via an internal bridge network:

```yaml
version: "3.8"

services:
  gateway:
    image: nginx:1.27-alpine
    container_name: ip_sakti_gateway
    restart: unless-stopped
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./docker/nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./frontend/dist:/usr/share/nginx/html:ro
      - ./docker/certs:/etc/nginx/certs:ro
    depends_on:
      - backend
    networks:
      - ip_sakti_net
    deploy:
      resources:
        limits:
          cpus: "0.5"
          memory: 128M

  backend:
    build:
      context: .
      dockerfile: Dockerfile
    container_name: ip_sakti_backend
    restart: unless-stopped
    environment:
      - ENVIRONMENT=production
      - API_AUTH_TOKEN=${API_AUTH_TOKEN}
      - CORS_ALLOWED_ORIGINS=https://ipsakti.local,http://localhost
      - ORCHESTRATOR_MAX_WORKERS=2
      - ORCHESTRATOR_TASK_TIMEOUT_SECONDS=5.0
      - ORCHESTRATOR_WORKFLOW_TIMEOUT_SECONDS=20.0
      - ORCHESTRATOR_STATE_RETENTION_DAYS=7
    volumes:
      - ./data/graph/legal_kg.db:/app/data/graph/legal_kg.db:ro
      - ./data/chroma:/app/data/chroma:ro
      - ./data/corpus_manifest.json:/app/data/corpus_manifest.json:ro
      - ./data/processed/structural_chunks:/app/data/processed/structural_chunks:ro
      - orchestrator_state_vol:/app/data/state
    networks:
      - ip_sakti_net
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/health/ready"]
      interval: 15s
      timeout: 5s
      retries: 3
      start_period: 30s
    deploy:
      resources:
        limits:
          cpus: "2.5"
          memory: 1800M

networks:
  ip_sakti_net:
    driver: bridge

volumes:
  orchestrator_state_vol:
    driver: local
```

---

## 3. FastAPI Lifespan Model Pre-Warming Strategy

### 3.1 The Cold-Start Problem
As established in the Phase 8.0 Audit, the SentenceTransformer neural model (`intfloat/multilingual-e5-small`) and PyTorch shared libraries require 17.2 to 21.4 seconds to load from disk on CPU. If loaded lazily on the first user query, the user experiences an unacceptable timeout.

### 3.2 Lifespan Pre-Warming Sequence
The FastAPI `@asynccontextmanager async def lifespan(app: FastAPI)` pattern eliminates cold start latency entirely:

```python
@asynccontextmanager
async def lifespan(app: FastAPI):
    # ─── STARTUP SEQUENCE ───
    logger.info("Initializing IP-SAKTI Sahayak application lifecycle...")
    
    # 1. Mount and verify SQLite Legal Knowledge Graph in read-only mode
    kg_path = settings.DATA_DIR / "graph" / "legal_kg.db"
    assert kg_path.exists(), f"Legal Knowledge Graph not found at {kg_path}"
    graph_engine = GraphEngine(db_path=str(kg_path))
    app.state.graph_engine = graph_engine
    logger.info("Legal Knowledge Graph mounted (2,575 nodes, 5,102 edges).")
    
    # 2. Mount ChromaDB vector store
    chroma_dir = settings.DATA_DIR / "chroma"
    assert chroma_dir.exists(), f"ChromaDB directory not found at {chroma_dir}"
    vector_service = VectorStoreService(persist_directory=str(chroma_dir))
    app.state.vector_service = vector_service
    logger.info("ChromaDB vector store mounted.")
    
    # 3. Pre-warm SentenceTransformer embedding model & execute dummy inference
    logger.info("Pre-warming SentenceTransformer model: %s...", settings.EMBEDDING_MODEL_NAME)
    start_warm = time.perf_counter()
    retriever = LegalRetriever(vector_service=vector_service)
    # Execute dummy forward pass to warm PyTorch CPU kernels
    _ = retriever.embedding_model.encode(["IP-SAKTI Sahayak Warmup Query"])
    warm_elapsed = time.perf_counter() - start_warm
    app.state.retriever = retriever
    logger.info("SentenceTransformer pre-warmed successfully in %.2f seconds.", warm_elapsed)
    
    # 4. Initialize Persistent SQLite Workflow State Database in WAL Mode
    state_db_path = settings.DATA_DIR / "state" / "orchestrator_state.db"
    state_store = SQLiteWorkflowStateStore(db_path=str(state_db_path))
    state_store.initialize_schema()
    app.state.workflow_state_store = state_store
    
    # 5. Initialize Workflow Coordinator with persistent state
    coordinator = WorkflowCoordinator(state_store=state_store)
    app.state.workflow_coordinator = coordinator
    
    # 6. Start background 7-day TTL state pruning scheduler
    purge_task = asyncio.create_task(state_store.start_periodic_pruning(interval_hours=24))
    
    # Mark system as ready for incoming traffic
    app.state.is_ready = True
    logger.info("IP-SAKTI Sahayak fully initialized and READY for traffic.")
    
    yield  # ─── APPLICATION RUNS HERE ───
    
    # ─── SHUTDOWN SEQUENCE ───
    logger.info("Initiating graceful shutdown sequence...")
    app.state.is_ready = False  # Mark readiness probe as unhealthy immediately
    
    # Cancel background maintenance task
    purge_task.cancel()
    
    # Gracefully shut down WorkflowCoordinator & cancel active jobs
    await coordinator.shutdown(grace_period_seconds=5.0)
    
    # Checkpoint and close SQLite state database
    state_store.close()
    
    logger.info("IP-SAKTI Sahayak shutdown complete.")
```

---

## 4. Standardized Health Probes Specification

To support container orchestration, load balancers, and monitoring systems, the application exposes two standardized health probes:

### 4.1 Liveness Probe (`GET /health/live`)
- **Purpose:** Verifies that the ASGI event loop is unblocked and responsive.
- **Processing Time:** $< 0.1$ ms.
- **Authentication:** Unauthenticated.
- **Response Contract:**
  ```json
  HTTP/1.1 200 OK
  Content-Type: application/json

  {
    "status": "alive",
    "timestamp": "2026-11-08T09:30:00Z"
  }
  ```

### 4.2 Readiness Probe (`GET /health/ready`)
- **Purpose:** Verifies that all required subsystems, databases, and neural models are operational and ready to process complex queries.
- **Processing Time:** $< 2.0$ ms.
- **Authentication:** Unauthenticated.
- **Response Contract (Healthy - HTTP 200):**
  ```json
  HTTP/1.1 200 OK
  Content-Type: application/json

  {
    "status": "ready",
    "checks": {
      "embedding_model_warmed": true,
      "legal_knowledge_graph_readable": true,
      "chromadb_vector_store_ready": true,
      "sqlite_state_store_writable": true,
      "worker_threads_available": true
    },
    "metrics": {
      "active_workflows": 1,
      "total_persisted_workflows": 42,
      "uptime_seconds": 3600
    }
  }
  ```
- **Response Contract (Degraded / Unhealthy - HTTP 503):**
  ```json
  HTTP/1.1 503 Service Unavailable
  Content-Type: application/json

  {
    "status": "unready",
    "checks": {
      "embedding_model_warmed": false,
      "legal_knowledge_graph_readable": true,
      "chromadb_vector_store_ready": true,
      "sqlite_state_store_writable": true,
      "worker_threads_available": true
    },
    "error": "Embedding model warmup in progress"
  }
  ```

---

## 5. Graceful Process Lifecycle & Worker Termination

Abrupt process termination (`SIGKILL`) causes state corruption, orphaned locks, and truncated user reports. The system enforces a strict 4-step graceful shutdown protocol triggered by `SIGTERM` or `SIGINT`:

```
[ SIGTERM / SIGINT Received by Uvicorn ]
                   │
                   ▼ Step 1: Reject New Requests
       app.state.is_ready = False
       GET /health/ready returns 503
       Reverse proxy stops routing new traffic
                   │
                   ▼ Step 2: Signal Cooperative Cancellation
       For each active workflow:
           workflow.cancellation_token.cancel()
           Emit SSE event: "WORKFLOW_CANCELLED (Shutdown)"
                   │
                   ▼ Step 3: Drain Worker Pool with Timeout
       coordinator._bg_executor.shutdown(wait=True, timeout=5.0s)
       Wait up to 5.0 seconds for in-flight tasks to exit
       If tasks remain: mark status = FAILED ("Process shutdown")
                   │
                   ▼ Step 4: Flush & Close Databases
       PRAGMA wal_checkpoint(TRUNCATE);
       Close SQLite state database & Graph DB connections
       Exit process cleanly (Exit Code 0)
```

---

## 6. Storage Persistence, Backup & Disaster Recovery

### 6.1 Persistent Storage Layout
```
/app/data/
├── corpus_manifest.json          [Read-Only Bind Mount]
├── raw/                          [Read-Only Bind Mount]
├── processed/
│   └── structural_chunks/        [Read-Only Bind Mount]
├── graph/
│   └── legal_kg.db               [Read-Only Bind Mount, URI: file:...mode=ro]
├── chroma/                       [Read-Only Bind Mount]
└── state/                        [Read-Write Named Volume]
    ├── orchestrator_state.db     [Main SQLite DB in WAL Mode]
    ├── orchestrator_state.db-wal [Write-Ahead Log]
    └── orchestrator_state.db-shm [Shared Memory Index]
```

### 6.2 SQLite WAL Concurrency & Locking Configuration
To eliminate `database is locked` errors during concurrent task state writes:
```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA busy_timeout = 5000;
PRAGMA foreign_keys = ON;
PRAGMA cache_size = -2000; -- 2 MB memory cache
```

### 6.3 Online Non-Blocking Backup Strategy
Because `orchestrator_state.db` runs in WAL mode, backups can be taken without locking or stopping the application using the SQLite Online Backup API:
```bash
# Automated daily backup command executed via cron or background job
sqlite3 /app/data/state/orchestrator_state.db ".backup /backups/orchestrator_state_$(date +%Y%m%d_%H%M%S).db"
```

### 6.4 Disaster Recovery & Integrity Verification
On application startup, the SQLite state database executes:
```sql
PRAGMA integrity_check;
```
If corruption is detected (e.g., following a hard power failure), the startup sequence automatically renames the corrupt file to `orchestrator_state.db.corrupt.<timestamp>` and initializes a fresh database schema, preventing boot loops while preserving forensics.

