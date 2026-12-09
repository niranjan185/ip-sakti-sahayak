# IP-SAKTI Sahayak — Docker Containerization & Deployment Architecture
## Phase 8.5: Lightweight Docker Containerization & Single-Host Deployment

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 8.5  
**Architectural Authority:** ADR-015  

---

## 1. Executive Summary

Phase 8.5 establishes a lightweight, secure, reproducible single-host container architecture for the IP-SAKTI Sahayak legal and IP research assistant. The architecture containerizes the FastAPI backend and React/Vite frontend into isolated, unprivileged Docker containers orchestrated via Docker Compose.

In strict compliance with ADR-015:
- **Zero External Daemons**: No Redis, PostgreSQL, Celery, RabbitMQ, or external cache brokers.
- **Single-Host 8 GB RAM Laptop Target**: Bounded resource limits capping the backend container at 1.8 GB RAM and frontend at 128 MB RAM, leaving > 5.5 GB headroom for the host operating system.
- **Single Uvicorn Worker**: Preserves in-process shared model caching (`intfloat/multilingual-e5-small`), in-process sliding-window rate limiting, in-process lifecycle state, and SQLite WAL consistency.
- **Defense-in-Depth Network Isolation**: The backend is exposed exclusively on an internal Docker bridge network (`ipsakti_network`); only Nginx publishes port 80 to the host.
- **Dedicated SSE Unbuffered Streaming**: Nginx explicitly disables proxy buffering and caching on orchestrator workflow event streams (`/api/v1/orchestrator/workflows/.+/events`).

---

## 2. Container Topology & Network Architecture

```
                    Host Browser / Client (Port 80)
                                 │
                                 ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Docker Host (8 GB RAM)                       │
│                                                                 │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │ frontend (ipsakti-frontend)                              │  │
│  │ - Base: nginx:1.27-alpine                                 │  │
│  │ - Port: 80:80 (HTTP)                                      │  │
│  │ - Static Assets: /usr/share/nginx/html (React/Vite SPA)   │  │
│  │ - Memory Limit: 128 MB RAM                                │  │
│  │ - Non-root execution                                      │  │
│  └─────────────────────────────┬─────────────────────────────┘  │
│                                │                                │
│                     ipsakti_network (Bridge)                    │
│                     (Internal, Port 8000)                       │
│                                │                                │
│                                ▼                                │
│  ┌───────────────────────────────────────────────────────────┐  │
│  │ backend (ipsakti-backend)                                │  │
│  │ - Base: python:3.13-slim                                  │  │
│  │ - Uvicorn: 1 worker (0.0.0.0:8000)                        │  │
│  │ - Memory Limit: 1,800 MB (1.8 GB) RAM                     │  │
│  │ - User: appuser:appgroup (UID 10001)                      │  │
│  │ - Lifespan: Model Pre-warm & Cooperative Shutdown         │  │
│  └──────┬──────────────────────┬──────────────────────┬──────┘  │
└─────────┼──────────────────────┼──────────────────────┼─────────┘
          │                      │                      │
          ▼                      ▼                      ▼
┌──────────────────┐   ┌──────────────────┐   ┌──────────────────┐
│orchestration_data│   │    graph_data    │   │   chroma_data    │
│  (workflows.db)  │   │  (legal_kg.db)   │   │  (Vector Store)  │
└──────────────────┘   └──────────────────┘   └──────────────────┘
                                 │
                                 ▼
                       ┌──────────────────┐
                       │   model_cache    │
                       │ (HuggingFace Hub)│
                       └──────────────────┘
```

---

## 3. Multi-Stage Container Specifications

### 3.1. Backend Container (`backend/Dockerfile`)
The backend image uses a 2-stage build to isolate compilation tools from the runtime environment:

1. **Stage 1: `builder` (`python:3.13-slim`)**:
   - Installs minimal C-compiler toolchain (`build-essential`) for compiling native wheels (e.g. `bcrypt`).
   - Creates an isolated virtual environment at `/opt/venv`.
   - Explicitly installs CPU-only PyTorch wheels from `https://download.pytorch.org/whl/cpu`. This avoids the default PyPI CUDA packages, saving **~2.0 GB** of disk space and reducing image download times by 75%.
   - Installs all application dependencies from `backend/requirements.txt`.
2. **Stage 2: `runtime` (`python:3.13-slim`)**:
   - Copies `/opt/venv` from builder stage.
   - Installs minimal runtime dependency `libgomp1` (required for OpenMP multi-threading in PyTorch CPU inference).
   - Creates a dedicated non-root system user and group (`appuser:appgroup`, UID/GID 10001).
   - Creates writable persistent volume mount directories (`/app/data/orchestration`, `/app/data/graph`, `/app/data/chroma_db`, `/app/data/model_cache`, `/tmp`) with ownership assigned to `appuser:appgroup`.
   - Copies application source code (`backend/` $\rightarrow$ `/app/backend`).
   - Switches execution context to `USER appuser`.
   - Configures health check probing `/health/live` using Python standard library `urllib.request`.
   - Starts single-worker Uvicorn with `--timeout-graceful-shutdown 5`.

### 3.2. Frontend Container (`frontend/Dockerfile`)
The frontend image uses a 2-stage build separating Node.js build tooling from the web server runtime:

1. **Stage 1: `builder` (`node:20-alpine`)**:
   - Installs dependencies from `frontend/package.json` cleanly (`npm install --no-audit --no-fund`).
   - Sets `ENV VITE_API_BASE_URL=""` so that frontend API calls use relative paths (`/api/...`), allowing Nginx to reverse-proxy them to the backend without cross-origin configuration.
   - Executes `npm run build` using Vite to produce optimized static HTML, CSS, and JS assets in `/app/dist`.
2. **Stage 2: `runtime` (`nginx:1.27-alpine`)**:
   - Removes default Nginx welcome pages.
   - Copies custom `frontend/nginx.conf` into `/etc/nginx/nginx.conf`.
   - Copies `/app/dist` from the builder stage into `/usr/share/nginx/html`.
   - Grants read/write permissions on cache and log directories (`/var/cache/nginx`, `/var/log/nginx`, `/tmp`) for non-root compatibility.
   - Exposes HTTP port 80.
   - Configures health check probing `http://localhost:80/` with `curl`.

---

## 4. Nginx Reverse Proxy Architecture

The Nginx configuration (`frontend/nginx.conf`) is custom-engineered to handle three distinct traffic patterns:

### 4.1. Server-Sent Events (SSE) Streaming
Orchestrator workflows emit real-time task progression, subtask logs, and synthesized research tokens over SSE. Nginx is configured with:
```nginx
location ~ ^/api/v1/orchestrator/workflows/.+/events {
    proxy_pass http://backend_api;
    proxy_http_version 1.1;

    # Critical for real-time streaming
    proxy_buffering off;
    proxy_cache off;
    chunked_transfer_encoding on;

    # Clear Connection header for HTTP/1.1 persistent streaming
    proxy_set_header Connection '';

    # Forward identity and reconnection headers
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header Authorization $http_authorization;
    proxy_set_header Last-Event-ID $http_last_event_id;

    # Extended timeouts (1 hour) for complex DAG queries
    proxy_read_timeout 3600s;
    proxy_send_timeout 3600s;
    proxy_connect_timeout 10s;
}
```

### 4.2. General REST APIs
All other endpoints under `/api/` are forwarded to `http://backend:8000` with standard connection pooling (`keepalive 32;`) and 60-second timeouts. Request body sizes are capped at `client_max_body_size 64k;` to match the backend middleware limit.

### 4.3. React SPA Routing & Asset Caching
Static assets (`/assets/`) with content-hash filenames are served with immutable 1-year caching (`public, max-age=31536000, immutable`). The root `/index.html` is served with `no-cache, no-store, must-revalidate` so that frontend updates are delivered instantly to users.

---

## 5. Storage & Volume Mapping Architecture

To ensure zero data loss across container recreations, upgrades, and restarts, all stateful directories are mounted to named Docker volumes or host directories:

| Persistent Directory | Container Path | Volume Name | Data Type & Safeguards |
|---|---|---|---|
| **Workflow State** | `/app/data/orchestration` | `orchestration_data` | SQLite WAL database (`workflows.db`), subtask states, event logs, idempotency records. |
| **Legal Knowledge Graph** | `/app/data/graph` | `graph_data` | SQLite Legal KG (`legal_kg.db`, 2,575 nodes, 5,102 edges, 11,308 provenance records). |
| **ChromaDB Vector Store** | `/app/data/chroma_db` | `chroma_data` | ChromaDB vector collections (`ayurveda_legal_corpus`, 5,946 chunks; formulary, 7 chunks). |
| **Hugging Face Model Cache**| `/app/data/model_cache` | `model_cache` | Cached weights for `intfloat/multilingual-e5-small`. Avoids re-downloading on container restarts. |

### Named Volumes vs. Host Bind Mounts
- **Named Volumes (Default in `docker-compose.yml`)**: Managed by Docker engine in `/var/lib/docker/volumes/`. High performance, automatic non-root permission handling, portable across operating systems (Linux, macOS, Windows WSL2).
- **Host Bind Mounts (Optional for Development)**: Direct mapping from local directory (e.g. `./data:/app/data`). Allows direct host file inspection and editing. Must ensure UID 10001 write permissions on Linux hosts (`chown -R 10001:10001 ./data`).

---

## 6. Resource Limits & 8 GB RAM Envelope

The target production host is an **8 GB RAM laptop**. The resource allocation is engineered with explicit headroom margins:

```
┌────────────────────────────────────────────────────────┐
│ Total Host RAM: 8,192 MB (8.0 GB)                      │
│                                                        │
│ ┌──────────────────────┐  ┌───────────┐  ┌───────────┐ │
│ │ Backend Container    │  │ Frontend  │  │ Available │ │
│ │ Limit: 1,800 MB      │  │ Limit:    │  │ Host RAM: │ │
│ │ Peak RSS: 1,194.4 MB │  │ 128 MB    │  │ 6,264 MB  │ │
│ │ (PyTorch CPU,        │  │ (Nginx)   │  │ (> 6.1 GB)│ │
│ │ ChromaDB, SQLite)    │  │           │  │           │ │
│ └──────────────────────┘  └───────────┘  └───────────┘ │
└────────────────────────────────────────────────────────┘
```

- **Backend Memory Limit**: `1800M` (`deploy.resources.limits.memory: 1800M`).
- **Backend Memory Reservation**: `1200M` (`deploy.resources.reservations.memory: 1200M`).
- **Frontend Memory Limit**: `128M` (`deploy.resources.limits.memory: 128M`).
- **CPU Limits**: Backend capped at `2.0` cores; Frontend capped at `0.5` cores.
- **Host Safety Margin**: With backend peak steady-state RSS at **1,194.4 MB**, the backend operates at ~66% of its 1.8 GB container limit, leaving over **6.2 GB** for the host OS and other processes.

