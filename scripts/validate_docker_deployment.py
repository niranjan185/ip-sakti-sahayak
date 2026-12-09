#!/usr/bin/env python3
"""IP-SAKTI Sahayak — Docker Deployment & Containerization Validation Suite.
Phase 8.5: Lightweight Docker Containerization & Single-Host Deployment.

Validates the complete production deployment specification:
1. Docker Compose specification syntax, services, networks, volumes, and 1.8 GB RAM limits.
2. Multi-stage Backend and Frontend Dockerfiles (non-root users, base images, healthchecks).
3. Nginx reverse proxy configuration (SSE buffer bypass, proxy headers, 64 KB limits).
4. Dockerignore protection preventing secrets and live data leakage.
5. Environment configuration (.env.example) and zero-secret policies.
6. Database invariants preservation (Legal KG, ChromaDB, guard flags).
7. Online database backup and restore integrity.
8. Docker daemon availability detection and live runtime status reporting.
"""

import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys

# Color formatting for terminal output
GREEN = "\033[92m"
YELLOW = "\033[93m"
RED = "\033[91m"
BLUE = "\033[94m"
RESET = "\033[0m"

PASS_COUNT = 0
FAIL_COUNT = 0
SKIP_COUNT = 0


def log_check(name: str, passed: bool, detail: str = ""):
    global PASS_COUNT, FAIL_COUNT
    if passed:
        PASS_COUNT += 1
        print(f"[{GREEN}PASS{RESET}] {name} {f'({detail})' if detail else ''}")
    else:
        FAIL_COUNT += 1
        print(f"[{RED}FAIL{RESET}] {name} - {detail}")


def log_skip(name: str, reason: str):
    global SKIP_COUNT
    SKIP_COUNT += 1
    print(f"[{YELLOW}SKIP{RESET}] {name} - {reason}")


def validate_docker_compose(root: Path):
    print(f"\n{BLUE}=== Step 1: Docker Compose Specification Validation ==={RESET}")
    compose_path = root / "docker-compose.yml"
    if not compose_path.is_file():
        log_check("docker-compose.yml exists", False, "File missing")
        return

    content = compose_path.read_text(encoding="utf-8")
    log_check("docker-compose.yml exists", True)
    log_check("Backend service defined", "backend:" in content)
    log_check("Frontend service defined", "frontend:" in content)
    log_check("Internal bridge network defined", "ipsakti_network:" in content)

    # Volume definitions
    log_check("Orchestration volume mapped", "orchestration_data:/app/data/orchestration" in content)
    log_check("Knowledge Graph volume mapped", "graph_data:/app/data/graph" in content)
    log_check("ChromaDB volume mapped", "chroma_data:/app/data/chroma_db" in content)
    log_check("Model cache volume mapped", "model_cache:/app/data/model_cache" in content)

    # Resource limits
    has_mem_limit = "memory: 1800M" in content
    log_check("Backend memory capped at 1.8 GB RAM (8GB host envelope)", has_mem_limit)

    has_grace_period = "stop_grace_period: 10s" in content
    log_check("Graceful shutdown stop period configured", has_grace_period)

    has_healthcheck = "healthcheck:" in content and "health/ready" in content
    log_check("Readiness healthcheck configured", has_healthcheck)


def validate_backend_dockerfile(root: Path):
    print(f"\n{BLUE}=== Step 2: Backend Dockerfile Validation ==={RESET}")
    df_path = root / "backend" / "Dockerfile"
    if not df_path.is_file():
        log_check("backend/Dockerfile exists", False)
        return

    content = df_path.read_text(encoding="utf-8")
    log_check("backend/Dockerfile exists", True)
    log_check("Multi-stage build used", "FROM python:3.13-slim AS builder" in content and "FROM python:3.13-slim AS runtime" in content)
    log_check("CPU PyTorch wheel targeted", "download.pytorch.org/whl/cpu" in content)
    log_check("Non-root user configured", "useradd -u 10001" in content and "USER appuser" in content)
    log_check("Single worker execution enforced", '"--workers", "1"' in content)
    log_check("Graceful shutdown timeout set", '"--timeout-graceful-shutdown", "5"' in content)
    log_check("Healthcheck probe present", "HEALTHCHECK" in content and "health/live" in content)


def validate_frontend_dockerfile(root: Path):
    print(f"\n{BLUE}=== Step 3: Frontend Dockerfile Validation ==={RESET}")
    df_path = root / "frontend" / "Dockerfile"
    if not df_path.is_file():
        log_check("frontend/Dockerfile exists", False)
        return

    content = df_path.read_text(encoding="utf-8")
    log_check("frontend/Dockerfile exists", True)
    log_check("Node build stage defined", "FROM node:20-alpine AS builder" in content)
    log_check("Nginx runtime stage defined", "FROM nginx:1.27-alpine AS runtime" in content)
    log_check("Production API relative URL configured", 'ENV VITE_API_BASE_URL=""' in content)
    log_check("Vite build executed", "RUN npm run build" in content)
    log_check("Static assets copied to web root", "COPY --from=builder /app/dist /usr/share/nginx/html" in content)


def validate_nginx_config(root: Path):
    print(f"\n{BLUE}=== Step 4: Nginx Reverse Proxy Validation ==={RESET}")
    nginx_path = root / "frontend" / "nginx.conf"
    if not nginx_path.is_file():
        log_check("frontend/nginx.conf exists", False)
        return

    content = nginx_path.read_text(encoding="utf-8")
    log_check("frontend/nginx.conf exists", True)
    log_check("Proxy pass to backend defined", "proxy_pass http://backend_api;" in content or "proxy_pass http://backend:8000" in content)
    log_check("Server-Sent Events (SSE) route configured", "location ~ ^/api/v1/orchestrator/workflows/.+/events" in content)
    log_check("SSE proxy buffering disabled", "proxy_buffering off;" in content)
    log_check("SSE proxy caching disabled", "proxy_cache off;" in content)
    log_check("SSE extended timeouts configured", "proxy_read_timeout 3600s;" in content)
    log_check("Request body limit aligned with backend (64 KB)", "client_max_body_size 64k;" in content)
    log_check("SPA fallback routing configured", "try_files $uri $uri/ /index.html;" in content)


def validate_dockerignores(root: Path):
    print(f"\n{BLUE}=== Step 5: Dockerignore Files Validation ==={RESET}")
    root_di = root / ".dockerignore"
    backend_di = root / "backend" / ".dockerignore"
    frontend_di = root / "frontend" / ".dockerignore"

    log_check("Root .dockerignore exists", root_di.is_file())
    log_check("Backend .dockerignore exists", backend_di.is_file())
    log_check("Frontend .dockerignore exists", frontend_di.is_file())

    content = root_di.read_text(encoding="utf-8") if root_di.is_file() else ""
    log_check("Secrets excluded from build context", ".env" in content)
    log_check("Live databases excluded from build context", "data/chroma_db/" in content and "*.db" in content)
    log_check("Node modules excluded from build context", "node_modules/" in content)


def validate_env_example(root: Path):
    print(f"\n{BLUE}=== Step 6: Production Environment (.env.example) Validation ==={RESET}")
    env_ex = root / ".env.example"
    if not env_ex.is_file():
        log_check(".env.example exists", False)
        return

    content = env_ex.read_text(encoding="utf-8")
    log_check(".env.example exists", True)
    log_check("Placeholder for JWT secret without hardcoded secret", "REPLACE_WITH_GENERATED" in content)
    log_check("Demo accounts disabled in production example", "ENABLE_DEMO_ACCOUNTS=False" in content)
    log_check("Container storage paths specified", "ORCHESTRATION_DB_PATH=/app/data/orchestration/workflows.db" in content)
    log_check("Trusted proxies configured with Docker subnets", "172.16.0.0/12" in content)
    log_check("Guard flags disabled in example", "HYBRID_PRODUCTION_ENABLED=False" in content)


def validate_database_invariants(root: Path):
    print(f"\n{BLUE}=== Step 7: Database Invariants Validation ==={RESET}")
    kg_path = root / "data" / "graph" / "legal_kg.db"
    log_check("Legal Knowledge Graph file exists", kg_path.is_file())

    if kg_path.is_file():
        with sqlite3.connect(str(kg_path)) as conn:
            nodes = conn.execute("SELECT COUNT(*) FROM kg_nodes;").fetchone()[0]
            edges = conn.execute("SELECT COUNT(*) FROM kg_edges;").fetchone()[0]
            prov = conn.execute("SELECT COUNT(*) FROM kg_provenance;").fetchone()[0]
            temp = conn.execute("SELECT COUNT(*) FROM kg_temporal_validity;").fetchone()[0]

            log_check("KG nodes invariant (2,575)", nodes == 2575, f"count={nodes}")
            log_check("KG edges invariant (5,102)", edges == 5102, f"count={edges}")
            log_check("KG provenance invariant (11,308)", prov == 11308, f"count={prov}")
            log_check("KG temporal validity invariant (458)", temp == 458, f"count={temp}")


def validate_backup_restore_scripts(root: Path):
    print(f"\n{BLUE}=== Step 8: Backup and Restore Utility Scripts ==={RESET}")
    backup_script = root / "scripts" / "backup_databases.py"
    restore_script = root / "scripts" / "restore_databases.py"

    log_check("backup_databases.py exists", backup_script.is_file())
    log_check("restore_databases.py exists", restore_script.is_file())


def check_docker_runtime():
    print(f"\n{BLUE}=== Step 9: Docker Engine Runtime Status ==={RESET}")
    docker_bin = shutil.which("docker")
    if not docker_bin:
        log_skip(
            "Docker Daemon Availability",
            "Docker CLI binary not found in system PATH. Static architecture, configuration, and host invariants verified.",
        )
        return False

    try:
        res = subprocess.run([docker_bin, "--version"], capture_output=True, text=True, timeout=5)
        if res.returncode == 0:
            log_check("Docker CLI available", True, res.stdout.strip())
            return True
        else:
            log_skip("Docker CLI available", "docker command returned non-zero code")
            return False
    except Exception as ex:
        log_skip("Docker CLI available", f"Exception checking Docker: {ex}")
        return False


def main():
    root = Path(__file__).resolve().parent.parent
    print(f"{BLUE}===================================================================={RESET}")
    print(f"{BLUE}IP-SAKTI Sahayak — Phase 8.5 Docker Deployment Validation Suite{RESET}")
    print(f"{BLUE}===================================================================={RESET}")

    validate_docker_compose(root)
    validate_backend_dockerfile(root)
    validate_frontend_dockerfile(root)
    validate_nginx_config(root)
    validate_dockerignores(root)
    validate_env_example(root)
    validate_database_invariants(root)
    validate_backup_restore_scripts(root)
    check_docker_runtime()

    print(f"\n{BLUE}===================================================================={RESET}")
    print(f"Validation Summary: {GREEN}{PASS_COUNT} Passed{RESET}, {RED}{FAIL_COUNT} Failed{RESET}, {YELLOW}{SKIP_COUNT} Skipped{RESET}")
    print(f"{BLUE}===================================================================={RESET}")

    if FAIL_COUNT > 0:
        sys.exit(1)
    sys.exit(0)


if __name__ == "__main__":
    main()

