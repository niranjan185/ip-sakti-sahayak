# IP-SAKTI Sahayak — Health Probes Architecture & API Contract
## Phase 8.4: Lifespan Model Pre-Warming, Health Probes & Graceful Shutdown

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 8.4  
**Architectural Authority:** ADR-015  

---

## 1. Executive Summary

Phase 8.4 formalizes production health inspection by separating liveness checks from readiness checks in compliance with cloud and container orchestration standards (Kubernetes, Docker, systemd, AWS ECS). Prior to Phase 8.4, the application exposed only an uncalibrated `/health` endpoint that could report 200 OK while the embedding model was unloaded, migrations were pending, or active workflow shutdown was underway.

The new architecture provides:
1. **Liveness Probe (`GET /health/live`)**: Ultra-fast (< 1 ms), non-blocking, zero-inference check determining whether the web worker is alive and responsive.
2. **Readiness Probe (`GET /health/ready`)**: Verifies that all 5 critical operational subsystems are fully initialized and capable of processing traffic without errors.
3. **Backward Compatibility (`GET /health`, `GET /`)**: Retained for existing frontends and monitoring agents.
4. **Information Leakage Prevention**: Probes strictly conceal internal filesystem paths, database connection parameters, and credentials.

---

## 2. API Contract & Probe Specifications

### 2.1. Liveness Probe: `GET /health/live`

- **Purpose**: Verifies that the ASGI event loop and threadpool are responsive. Used by process supervisors to trigger process restarts if the worker is deadlocked.
- **Cost**: Near 0 ms (in-memory boolean check). Does **not** perform disk I/O, database transactions, or neural model inference.
- **Response Codes**:
  - `200 OK`: Application process is running and not in terminal shutdown.
  - `503 Service Unavailable`: Application is actively executing shutdown sequence.

#### Response Payload (200 OK)
```json
{
  "status": "alive",
  "timestamp": "2026-11-08T06:35:10.123456Z"
}
```

---

### 2.2. Readiness Probe: `GET /health/ready`

- **Purpose**: Informs reverse proxies (Nginx, Caddy, Kubernetes Ingress) whether this worker instance should receive incoming user traffic.
- **Cost**: Sub-millisecond (reads in-memory subsystem readiness registry populated during startup and continuously maintained).
- **Subsystem Verification Matrix**:

| Subsystem | Readiness Verification Standard | Failure Condition |
|---|---|---|
| **Workflow Persistence Store** | SQLite WAL database file exists, can acquire read transaction (`SELECT 1`). | Database locked, corrupt, or missing. |
| **ChromaDB Legal Corpus** | ChromaDB client initialized; `ayurveda_legal_corpus` collection is accessible. | Vector store directory missing or unreadable. |
| **Legal Knowledge Graph** | SQLite graph database exists; `kg_nodes` table accessible and queryable. | Graph DB unmounted or schema invalid. |
| **Embedding Model** | Model singleton loaded; pre-warming 384-d vector validated (or marked disabled). | Pre-warm failed, unhandled exception during load. |
| **Workflow Coordinator** | Coordinator initialized; background worker threadpool alive; not in shutdown. | Threadpool terminated or coordinator uninitialized. |

- **Response Codes**:
  - `200 OK`: All 5 subsystems are `"ready"`.
  - `503 Service Unavailable`: Any subsystem is `"unready"`, `"failed"`, or application is shutting down.

#### Response Payload (200 OK)
```json
{
  "status": "ready",
  "timestamp": "2026-11-08T06:35:10.123456Z",
  "environment": "production",
  "components": {
    "workflow_persistence": "ready",
    "chroma_db": "ready",
    "legal_kg": "ready",
    "embedding_model": "ready",
    "workflow_coordinator": "ready"
  }
}
```

#### Response Payload (503 Service Unavailable — Degraded or Startup Pending)
```json
{
  "status": "unready",
  "timestamp": "2026-11-08T06:35:10.123456Z",
  "environment": "production",
  "components": {
    "workflow_persistence": "ready",
    "chroma_db": "ready",
    "legal_kg": "failed",
    "embedding_model": "ready",
    "workflow_coordinator": "ready"
  }
}
```

#### Response Payload (503 Service Unavailable — Shutdown Phase)
```json
{
  "status": "unready",
  "timestamp": "2026-11-08T06:35:10.123456Z",
  "environment": "production",
  "components": {
    "application": "shutting_down"
  }
}
```

---

### 2.3. Backward Compatibility Endpoints

#### Legacy `GET /health`
Delegates internally to `check_readiness()`:
- Returns `{"status": "healthy", ...}` when all subsystems ready (200 OK).
- Returns `{"status": "unhealthy", ...}` with HTTP 503 if any subsystem fails or is shutting down.

#### Root `GET /`
Returns static service metadata:
```json
{
  "message": "Welcome to IP-SAKTI Sahayak API",
  "status": "active",
  "docs_url": "/docs"
}
```

---

## 3. Defense-in-Depth & Non-Disclosure Governance

In strict compliance with ADR-015 and Phase 8.0 security recommendations:
1. **Zero Secret Disclosure**: Probes never return database passwords, secret keys, JWT configurations, or environment variable dumps.
2. **Path Obfuscation**: Probes disclose abstract component names (`"workflow_persistence"`, `"legal_kg"`), never host filesystem paths (e.g., `D:\projects\...` or `/data/orchestration/...`).
3. **No Denial-of-Service Vector**: Readiness checks do **not** run vector similarity searches or multi-hop knowledge graph queries. Doing so would allow an unauthenticated attacker to exhaust server CPU by repeatedly curling `/health/ready`.

