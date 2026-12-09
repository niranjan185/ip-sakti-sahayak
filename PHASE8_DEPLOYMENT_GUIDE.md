# IP-SAKTI Sahayak — Production Deployment Guide
## Phase 8.5: Lightweight Docker Containerization & Single-Host Deployment

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 8.5  
**Architectural Authority:** ADR-015  

---

## 1. System Requirements & Prerequisites

| Requirement | Minimum Specification | Recommended Specification |
|---|---|---|
| **Host Operating System** | Linux (Ubuntu 22.04+, Debian 12+), macOS (Apple Silicon/Intel), Windows 11 with WSL2 | Ubuntu 24.04 LTS x86_64 |
| **System Memory (RAM)** | 8.0 GB Physical RAM | 8.0 GB or 16.0 GB |
| **Available Disk Space** | 10.0 GB free SSD storage | 20.0 GB free NVMe SSD storage |
| **CPU Cores** | 2 Physical Cores (x86_64 or ARM64) | 4+ Cores |
| **Docker Engine** | Docker Engine 24.0+ | Docker Engine 27.0+ |
| **Docker Compose** | Docker Compose v2.20+ (`docker compose`) | Docker Compose v2.29+ |

---

## 2. Pre-Deployment Configuration

### 2.1. Clone Repository & Prepare Environment File
```bash
git clone https://github.com/your-org/ip-sakti-sahayak.git
cd ip-sakti-sahayak

# Copy the production environment template
cp .env.example .env
```

### 2.2. Generate Cryptographic Secrets
Generate a strong 32-byte hex key for JWT token signing. **Never use default or development keys in production!**
```bash
# Generate secret on Linux / macOS / WSL:
openssl rand -hex 32
```
Edit `.env` and configure:
```ini
ENVIRONMENT=production
DEBUG=False
JWT_SECRET_KEY=<paste_generated_32_byte_hex_key_here>
ENABLE_DEMO_ACCOUNTS=False
```

### 2.3. Initial Knowledge Graph & Vector Corpus Seed
Ensure the pre-built legal knowledge graph and vector corpus are placed into `./data`:
```bash
# Verify data directory structure before starting:
ls -la data/graph/legal_kg.db
ls -la data/chroma_db/chroma.sqlite3
```
If using named Docker volumes, the data can be populated into the volumes directly using `scripts/restore_databases.py` or by using host bind mounts.

---

## 3. Container Build & Deployment

### 3.1. Build Production Images
```bash
# Build multi-stage backend and frontend containers
docker compose build --no-cache
```

### 3.2. Start Application in Detached Mode
```bash
# Launch containers in detached background mode
docker compose up -d
```

### 3.3. Verify Service Health Status
Monitor container health progression:
```bash
docker compose ps
```
Expected output once pre-warming completes (~25–35 seconds):
```text
NAME                IMAGE                    COMMAND                  SERVICE    STATUS                  PORTS
ipsakti-backend     ip-sakti-sahayak-backend   "uvicorn backend.app…"   backend    Up (healthy)            8000/tcp
ipsakti-frontend    ip-sakti-sahayak-frontend  "nginx -g 'daemon of…"   frontend   Up (healthy)            0.0.0.0:80->80/tcp
```

### 3.4. Verify Health Probes
```bash
# Check Liveness probe (returns 200 OK immediately)
curl -i http://localhost/health/live

# Check Readiness probe (returns 200 OK once all 5 subsystems are operational)
curl -i http://localhost/health/ready
```

Expected readiness output:
```json
{
  "status": "ready",
  "timestamp": "2026-11-08T06:45:00.000000Z",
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

---

## 4. Initial Administrator Account Provisioning

In production mode (`ENABLE_DEMO_ACCOUNTS=False`), pre-seeded demo accounts are completely omitted. An initial administrator must be created:

### 4.1. Run Provisioning Script Inside Container
```bash
docker compose exec backend python -c "
from backend.app.services.auth.account_service import get_account_service
svc = get_account_service()
admin = svc.create_user(
    username='admin_production',
    plain_password='ChangeThisAdminPasswordImmediately123!',
    full_name='System Administrator',
    role='admin'
)
print(f'Administrator created: {admin.username} (ID: {admin.user_id})')
"
```

### 4.2. Verify Admin Login
```bash
curl -X POST http://localhost/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin_production", "password": "ChangeThisAdminPasswordImmediately123!"}'
```

---

## 5. Operations, Maintenance & Troubleshooting

### 5.1. Viewing Real-Time Logs
```bash
# Follow backend application logs
docker compose logs -f backend

# Follow Nginx access and error logs
docker compose logs -f frontend
```

### 5.2. Graceful Shutdown
To stop the services without interrupting active database transactions or corrupting SQLite WAL files:
```bash
# docker compose down sends SIGTERM, allowing FastAPI's 5.0s graceful shutdown
docker compose down
```

### 5.3. Troubleshooting Guide

#### Problem 1: Port 80 Already in Use
If port 80 is occupied by another local service (e.g. Apache, IIS, local Nginx):
In `docker-compose.yml`, change the frontend port mapping:
```yaml
ports:
  - "8080:80"
```
Then access the application at `http://localhost:8080`.

#### Problem 2: Backend Container Unhealthy During Startup
The first startup downloads and caches `intfloat/multilingual-e5-small` (~130 MB). On slow network connections, this may take longer than the 40s healthcheck start period:
- Inspect logs: `docker compose logs backend`
- If model download timed out, verify internet access or increase `start_period: 90s` in `docker-compose.yml`.

#### Problem 3: Out of Memory (OOM) Killed
If the host has less than 8 GB RAM and Docker kills the backend container (`exit code 137`):
- Verify host memory: `free -h`
- Check Docker resource limits in Docker Desktop / daemon settings. Ensure Docker is allocated at least 4.0 GB of RAM.

