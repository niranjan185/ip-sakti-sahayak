# IP-SAKTI Sahayak — Read-Only Deployment Resource Audit

**Audit Date:** 2026-12-07  
**Mode:** Strict Read-Only Assessment (zero changes made to application code, `.env`, databases, ChromaDB, or Docker files)  
**Priority:** ₹0 recurring cost, occasional academic demonstrations, preservation of all existing data, minimal architectural changes

---

## Executive Verdict

1. **Can the current IP-SAKTI Sahayak architecture run on free Render or Railway without major modifications?**  
   **No.** Both **Render Free (`512 MB RAM`)** and **Railway Free (`0.5 GB / 512 MB RAM`)** fall well below the backend's **`730–1,194 MB` RSS** requirement when loading `intfloat/multilingual-e5-small` on PyTorch CPU, causing Out-Of-Memory (OOM) crashes. In addition, Render Free has **no persistent disks** (wiping `workflows.db`, `legal_kg.db`, and `chroma_db` on every 15-minute spin-down), and Railway Free's **`0.5 GB` (`500–512 MB`)** volume ceiling is exceeded by `470.44 MB` HuggingFace model cache + `68.42 MB` active data (`538.86 MB`).

2. **Is Oracle Cloud necessary to preserve the current architecture?**  
   **Yes, among true ₹0/month always-on cloud hosts.** Oracle Cloud Always Free (`VM.Standard.A1.Flex` Ampere ARM64, up to 4 OCPUs / 24 GB RAM / 200 GB Block Volume) is the only examined ₹0 cloud host capable of running the existing single-host Docker Compose stack (PyTorch CPU + local ChromaDB + SQLite WAL + SSE) without externalizing embeddings or databases. *(Trade-offs: initial `Out of host capacity` provisioning retries and 7-day idle reclamation monitoring.)*

3. **What is the cheapest reliable architecture for occasional academic demonstrations?**  
   - **24/7 Cloud URL (₹0):** **Vercel Hobby (React/Vite SPA) + Oracle Cloud Always Free Ampere A1 VM** (2 OCPU / 8–12 GB RAM, running the FastAPI backend container with persistent volumes behind HTTPS Nginx/Caddy + strict CORS + `ENABLE_DEMO_ACCOUNTS=False`).
   - **Zero-Provisioning Scheduled-Demo Alternative (₹0):** Run the existing Docker Compose stack on your **8 GB RAM laptop** behind a free **Cloudflare Tunnel** during evaluation sessions, guaranteeing zero OOM risk and zero cloud reclamation/capacity friction.

---

## 1. Existing Deployment Configuration Inspection

Inspected: [`backend/Dockerfile`](file:///D:/projects/ip-sakti-sahayak/backend/Dockerfile), [`frontend/Dockerfile`](file:///D:/projects/ip-sakti-sahayak/frontend/Dockerfile), [`docker-compose.yml`](file:///D:/projects/ip-sakti-sahayak/docker-compose.yml), [`frontend/nginx.conf`](file:///D:/projects/ip-sakti-sahayak/frontend/nginx.conf), [`.dockerignore`](file:///D:/projects/ip-sakti-sahayak/.dockerignore), [`.env.example`](file:///D:/projects/ip-sakti-sahayak/.env.example), [`backend/requirements.txt`](file:///D:/projects/ip-sakti-sahayak/backend/requirements.txt), [`frontend/package.json`](file:///D:/projects/ip-sakti-sahayak/frontend/package.json), [`backend/app/core/lifecycle.py`](file:///D:/projects/ip-sakti-sahayak/backend/app/core/lifecycle.py), [`backend/app/core/config.py`](file:///D:/projects/ip-sakti-sahayak/backend/app/core/config.py), [`scripts/backup_databases.py`](file:///D:/projects/ip-sakti-sahayak/scripts/backup_databases.py), and [`scripts/restore_databases.py`](file:///D:/projects/ip-sakti-sahayak/scripts/restore_databases.py).

| Component | Configuration Summary |
| :--- | :--- |
| **Backend Container (`ipsakti-backend`)** | Multi-stage `python:3.13-slim`, CPU-only `torch` (`download.pytorch.org/whl/cpu`), non-root `appuser` (UID `10001`), single worker (`uvicorn --workers 1 --timeout-graceful-shutdown 5`), internal port `8000` (`expose` only), cap `1800M` RAM / `2.0` CPUs, healthcheck `GET /health/ready`. |
| **Frontend Container (`ipsakti-frontend`)** | Multi-stage `node:20-alpine` Vite build (`VITE_API_BASE_URL=""` for same-origin proxy) -> `nginx:1.27-alpine` on port `80`, cap `128M` RAM / `0.5` CPU, SSE proxy route (`proxy_buffering off`, `3600s` read timeout) + `/api/` + `/health/` reverse proxy. |
| **Internal Network** | Bridge network `ipsakti_network`; backend port `8000` is not published externally in `docker-compose.yml`. |
| **Persistent Volumes** | `orchestration_data:/app/data/orchestration`, `graph_data:/app/data/graph`, `chroma_data:/app/data/chroma_db`, `model_cache:/app/data/model_cache`. |
| **Startup Lifecycle** | 11-stage lifespan startup (`MODEL_PREWARM_ENABLED=True`) loads `intfloat/multilingual-e5-small` locally and runs a 384-d verification pass before `/health/ready` returns `200 OK`. |
| **Critical Dependency Gap Found** | [`backend/requirements.txt`](file:///D:/projects/ip-sakti-sahayak/backend/requirements.txt) omits **`python-multipart`**, which is installed locally in `.venv` (`0.0.34`) and required at import time by [`speech.py`](file:///D:/projects/ip-sakti-sahayak/backend/app/api/v1/endpoints/speech.py). Building `backend/Dockerfile` unmodified will fail on startup until `python-multipart` is listed in `requirements.txt`. |

### Environment Variables Audit (Secret Values Never Exposed)
Checked against active configuration via `get_settings()`:
- **Configured:** `GEMINI_API_KEY` present (`True`), `ENVIRONMENT="development"`, `LLM_MODEL_NAME="gemini-3.5-flash-lite"`, `MODEL_PREWARM_ENABLED=True`, `LLM_ENABLED=True` (development flag currently on locally), `LLM_PRODUCTION_ENABLED=False`.
- **Non-Production State Requiring Hardening Before Deployment:** `JWT_SECRET_KEY` currently uses the built-in insecure development fallback (`JWT_IS_DEFAULT=True`), `ENABLE_DEMO_ACCOUNTS=True`, `BHASHINI_ULCA_API_KEY` not set (`False`).

---

## 2. Actual Storage Measurements (Measured Read-Only)

| Category | Workspace Path | Measured Disk Size | Classification |
| :--- | :--- | ---: | :--- |
| **ChromaDB Vector Store** | `data/chroma_db/` (`chroma.sqlite3` `44.62 MB` + HNSW segments `10.56 MB`; `5,956` embeddings: `5,949` legal + `7` formulary) | **55.18 MB** | **1. Active Runtime Data** |
| **SQLite Knowledge Graph** | `data/graph/legal_kg.db` (`12.83 MB`) + `-shm` (`0.03 MB`) (`2,575` nodes, `5,102` edges, `11,308` provenance, `458` temporal) | **12.86 MB** | **1. Active Runtime Data** |
| **Orchestration & Auth DB** | `data/orchestration/workflows.db` | **0.38 MB** | **1. Active Runtime Data** |
| **Frontend Static Build** | `frontend/dist/` | **0.63 MB** | **1. Active Runtime Data (Frontend)** |
| **Active Embedding Model Cache** | `~/.cache/huggingface/hub/models--intfloat--multilingual-e5-small` | **470.44 MB** | **3. Model Cache (Downloadable at deploy/startup)** |
| **Secondary Cached Model** | `~/.cache/huggingface/hub/models--sentence-transformers--all-MiniLM-L6-v2` | **87.34 MB** | **3. Unused Local Model Cache** |
| **Source PDFs & Legacy Corpus** | `databases/` (17 PDFs + `0.18 MB` `chroma/`) + `data/raw/` (`6.72 MB`) + `db zip.zip` (`51.26 MB`) | **114.13 MB** | **2. Source Docs (Storable outside runtime)** |
| **Processed Chunk JSONs & Taxonomy** | `data/processed/` (`14.91 MB`) + `data/taxonomy/` (`0.05 MB`) | **14.96 MB** | **2. Offline Ingestion Artifacts** |
| **KG Backups & Staging Artifacts** | `data/graph/backup/` (`6` snapshots, `76.99 MB`) + `data/graph/staging/` (`19.86 MB`) | **96.85 MB** | **5. Backups & Staging** |
| **Eval Benchmarks & Legacy Stores** | `data/eval/` (`6.62 MB`) + `data/chroma/` (`0.18 MB`) + `data/chromadb/` (`0.18 MB`) + `data/vector_store/` (`0.36 MB`) | **7.34 MB** | **4. Temporary / Eval Artifacts** |
| **Local Python `.venv`** | `.venv/` (incl. PyTorch CPU, CUDA-free runtime, libs) | **1,421.56 MB** | Dev Environment |

- **Total Minimum Active Backend Runtime Data (without model):** **`68.42 MB`** (`55.18 + 12.86 + 0.38 MB`).
- **Total Active Runtime + Active Model Cache (`e5-small`):** **`538.86 MB`**.
- **Railway `0.5 GB` (`500–512 MB`) Volume Check:** Cannot fit `538.86 MB` (`data` + `model_cache`) on a `0.5 GB` Railway Free volume. Storing only `68.42 MB` active DBs + 1 backup snapshot (`~136.8 MB`) fits the `0.5 GB` volume *if* `HF_HOME` stays ephemeral (`470.44 MB` re-downloaded on every sleep/wake), **but Railway Free still fails due to its `512 MB` RAM limit**.

---

## 3. Memory and CPU Requirements

All metrics below come from documented repository benchmarks (`PHASE8_PERFORMANCE_FINAL_BENCHMARK.md`, `PHASE8_MODEL_PREWARMING.md`, and `POST_PHASE7_RQ1_3_FINAL_RECONCILIATION.md`) measured on Windows 11 / Intel Core / Python 3.13 / PyTorch CPU (no new memory-stress benchmarks executed during this audit):

| Stage / Workload | Documented Process RSS | Notes & Source |
| :--- | ---: | :--- |
| **Baseline FastAPI (before model load)** | `84.1 MB` – `240.68 MB` | `PHASE8_MODEL_PREWARMING.md` (`84.1 MB`) / `PHASE8_PERFORMANCE_FINAL_BENCHMARK.md` (`240.68 MB`) |
| **After `e5-small` Model Load + Pre-Warm** | `869.90 MB` – `1,194.4 MB` | Startup forward pass under `torch.inference_mode()` (`+1,058.8 MB` delta in Phase 8.4) |
| **Ordinary Query (Isolated Script Steady-State)** | `487.3 MB` | `POST_PHASE7_RQ1_3_FINAL_RECONCILIATION.md` (single benchmark script without FastAPI/Uvicorn/orchestration overhead) |
| **Multi-Source Orchestration Workflow (Peak)** | **`730.16 MB`** | `PHASE8_PERFORMANCE_FINAL_BENCHMARK.md` (`5` consecutive DAG workflows; settled at `708.66 MB`, zero leak) |
| **Multi-Suite Peak / Simultaneous Load** | `~1,200 MB` (`~1.2 GB`) | `POST_PHASE7_RQ1_2_TEST_REPORT.md` peak across test executions; `ThreadPoolExecutor(max_workers=2)` used under `--workers 1` |
| **Frontend Nginx Container** | `18.40 MB` | `PHASE8_PERFORMANCE_FINAL_BENCHMARK.md` |

- **Can a 512 MB RAM backend run the current application reliably?**  
  **No.** PyTorch CPU + `SentenceTransformer("intfloat/multilingual-e5-small")` + ChromaDB + FastAPI drives RSS to `730–1,194 MB`, exceeding `512 MB` by `42%–133%` and guaranteeing OOM termination on Render Free (`512 MB`) and Railway Free (`512 MB`). Even setting `MODEL_PREWARM_ENABLED=False` only defers the OOM crash to the first semantic search query.
- **CPU & Inference Requirements:** `intfloat/multilingual-e5-small` produces 384-d vectors in `29.26 ms` median on desktop Intel x86 CPU. On throttled `0.1 vCPU` free tiers (Render Free / Koyeb Free), initial model weight loading (`16–24s` locally) and multi-query inference latency degrade sharply and may exceed healthcheck windows.
- **Sensible Minimum RAM Target:** **`1.5 GB – 2.0 GB` RAM** for the backend container (`docker-compose.yml`'s `1,800 MB` limit leaves ~`59%` headroom above `730 MB` steady-state and absorbs the `870–1,194 MB` startup peak).

---

## 4. Docker & ARM64 Compatibility Assessment

Inspected Python dependencies (`.venv` `pip list`), Dockerfiles, and official Linux `aarch64` Python 3.13 wheel ecosystems:

| Dependency / Layer | ARM64 (`linux/arm64`) Classification | Evidence / Notes |
| :--- | :--- | :--- |
| **`python:3.13-slim` / `node:20-alpine` / `nginx:1.27-alpine`** | **Confirmed ARM64-compatible** | Official multi-architecture Docker Hub images (`amd64` and `arm64v8`). |
| **`torch==2.15.0` (CPU index `whl/cpu`)** | **Confirmed ARM64-compatible** (runtime throughput **Requires further testing**) | PyTorch officially ships `manylinux` `aarch64` CPU wheels for Python 3.13; `libgomp1` in `backend/Dockerfile` provides OpenMP support on ARM64 Debian. |
| **`chromadb==1.5.9`, `onnxruntime==1.31.1`, `pymupdf==2.0`, `numpy==2.5.4`, `scipy==1.18.1`, `scikit-learn==1.9.1`, `tokenizers==0.23.3`, `safetensors==0.8.0`** | **Confirmed ARM64-compatible** (Docker `arm64` build **Requires further testing**) | Official PyPI releases provide prebuilt `manylinux_*_aarch64` wheels for Python 3.13. (`hnswlib` / `mmh3` native wheel resolution inside `python:3.13-slim` `arm64` should be verified via `docker buildx`.) |
| **`bcrypt==5.0.0`, `cryptography==51.0.1`, `pydantic_core==2.50.2`, `psutil==7.2.2`, `httptools==0.9.0`** | **Confirmed ARM64-compatible** | Ship prebuilt `aarch64` wheels on PyPI (`build-essential` also present in builder stage if source fallback occurs). |
| **CPython `sqlite3` (WAL + `Connection.backup()`)** | **Confirmed ARM64-compatible** | Built-in CPython standard library + Debian `libsqlite3`. |
| **`fastapi`, `uvicorn`, `sentence-transformers`, `transformers`, `google-genai`, `pyjwt`, `networkx`, `pydantic`** | **Confirmed ARM64-compatible** | Pure-Python packages. |
| **Missing `python-multipart` in `requirements.txt`** | **Known Build Incompatibility (All Arches)** | Not an ARM64 bug, but blocks `backend/Dockerfile` container boot on both `x86_64` and `arm64` until added to `backend/requirements.txt`. |

---

## 5. Hosting Feasibility Comparison (Current Official Limits)

### A. Vercel (Frontend Only)
- **Plan Limits:** Hobby (`$0`, strictly **personal / non-commercial** projects; `100 GB` Fast Data Transfer, `10 GB` Fast Origin Transfer, `1M` CDN requests/mo, `100 MB` max file size).
- **Suitability:** Ideal for the React/Vite static bundle (`0.63 MB` in `frontend/dist`).
- **Requirements:** Set `VITE_API_BASE_URL` at build time to the backend's HTTPS URL (replacing Nginx's same-origin proxy) and configure backend `CORS_ALLOWED_ORIGINS` to include the `https://<app>.vercel.app` domain.

### B. Render Free (Backend)
- **Specs & Behavior:** **`512 MB` RAM**, **`0.1` CPU**, 750 free instance hrs/mo; spins down after **15 minutes** of inactivity (~`50–60s` cold start); HTTP/SSE streams allowed up to `100` minutes once awake (needs SSE heartbeat).
- **Storage:** **Ephemeral filesystem only** — persistent disks require paid plans. All writes to `workflows.db` (users, refresh tokens, workflows) and local `chroma_db` / `legal_kg.db` / `HF_HOME` vanish on spin-down/restart.
- **Verdict:** **Not viable without major architectural redesign** (OOM at `512 MB` RAM + total loss of stateful persistence + `0.1 CPU` cold-start bottlenecks).

### C. Railway Free (Backend)
- **Specs & Behavior:** Trial grants `$5` one-time credit (30 days, `1 GB` RAM, `2 vCPU`, `1 GB` ephemeral disk); ongoing Free tier (`$0`) caps at **`0.5 GB` (`512 MB`) RAM**, **`1 vCPU`**, **`0.5 GB` max volume storage**, `$1–$5/mo` usage credits, and sleeps after 5–10 minutes of inactivity.
- **Verdict:** **Not viable without major architectural redesign** (`512 MB` RAM OOMs on PyTorch `e5-small`; `0.5 GB` volume cannot accommodate both `470.44 MB` model cache and `68.42 MB` DBs + backups).

### D. Oracle Cloud Always Free (Backend / Full Stack)
- **Specs & Storage:** Up to **4 OCPUs & 24 GB RAM** on `VM.Standard.A1.Flex` (Ampere ARM64) + **2x `VM.Standard.E2.1.Micro`** (`1 GB` RAM x86) + **200 GB** total Block Volume (`47 GB` min boot volume per VM).
- **Docker Compose & SSE:** Runs the existing `docker-compose.yml` directly (Docker volumes persist `chroma_db`, `legal_kg.db`, `workflows.db`, and `model_cache`), with full `1.8 GB` RAM cap easily satisfied and long-lived SSE streams unaffected by serverless spin-down.
- **Constraints & Risks:**
  1. **"Out of host capacity"**: Common during initial Ampere A1 provisioning in popular regions (`Pay-As-You-Go` upgrade while staying strictly inside Always Free quotas often bypasses pool blocks, or retry scripts / smaller shapes like `2 OCPU / 12 GB` work).
  2. **7-Day Idle Compute Reclamation:** Always Free VMs with `< 20%` CPU, network, **and** (for A1) `< 20%` memory utilization at the 95th percentile over 7 consecutive days can be reclaimed. *(Sizing the A1 VM carefully — e.g. `1 OCPU / 6 GB` or `2 OCPU / 8 GB` so active backend RSS stays well above 20% memory utilization, or running an authenticated health/backup cron — avoids idle memory reclamation; verify utilization before leaving unattended.)*

### E. Alternative ₹0 Options Assessed (Option D)
| Option | Free Specs | Why Viable / Why Not |
| :--- | :--- | :--- |
| **Google Cloud Run (Always Free)** | `180,000 vCPU-sec` & `360,000 GiB-sec`/mo; flexible `2 GiB` container RAM; scales to zero | **Viable RAM (`2 GiB`)**, ₹0 for occasional academic demos, **but** requires a billing card, incurs ~`16–25s` cold start on every scale-from-zero wakeup, and has an **ephemeral filesystem** (must bake `chroma_db` + `legal_kg.db` + `model_cache` into a >`600 MB` image or sync from GCS, and `workflows.db` user logins/jobs reset on scale-to-zero unless moved to external DB). |
| **Hugging Face Spaces (`cpu-basic`)** | `2 vCPU`, `16 GB` RAM, `50 GB` ephemeral disk, sleeps after `48h` | Plenty of RAM (`16 GB`), **but** Docker Spaces persistence wipes on sleep/restart without HF Dataset sync, and interactive compute Space creation can face account/plan restrictions. |
| **Koyeb Free / Fly.io** | Koyeb: `512 MB` RAM / `0.1` vCPU; Fly: `256 MB` x3 machines | Insufficient RAM (`<= 512 MB` OOM). |
| **Local 8 GB Laptop + Cloudflare Tunnel** | Full `8 GB` RAM, `0 ms` setup changes, ₹0 | **Best zero-risk fallback** for live scheduled mentor/jury demos when 24/7 uptime is not required. |

---

## 6. Minimum Required Architectural Changes per Option

- **Option A (Vercel + Render Free) / Option B (Vercel + Railway Free):** Would require **major invasive changes**: (1) replace local PyTorch `intfloat/multilingual-e5-small` inference with an external embedding API or remote inference microservice (and re-verify identical 384-d vectors matching ChromaDB's `5,956` indexed chunks!), (2) replace local ChromaDB on Render (or move `workflows.db` + `legal_kg.db` to external managed Postgres/Turso/Qdrant free tiers, breaking ADR-015 single-host SQLite WAL + ChromaDB alignment), and (3) rewrite SSE / polling for spin-down cold starts.
- **Option C (Vercel Frontend + Oracle Cloud Always Free VM):** **Minimal changes required:**
  1. Add `python-multipart>=0.0.9` to `backend/requirements.txt` (needed for any Docker build).
  2. Expose FastAPI backend on Oracle VM over **HTTPS** (e.g., Nginx/Caddy reverse proxy with TLS termination + Let's Encrypt; never expose raw HTTP `8000` publicly).
  3. Set `VITE_API_BASE_URL=https://<backend-domain>` during Vercel build and restrict `CORS_ALLOWED_ORIGINS` to `https://<frontend>.vercel.app`.
  4. Transfer `data/chroma_db/`, `data/graph/legal_kg.db`, and `data/orchestration/workflows.db` (via `scripts/backup_databases.py` & `restore_databases.py`) into the VM's persistent Docker volumes.
  *(Even simpler: Oracle VM alone running existing `docker-compose.yml` + TLS reverse proxy needs **zero frontend/CORS split** if serving frontend via Nginx directly from the VM.)*

---

## 7. Security & Deployment Checklist (Verified Against Current Repo)

| Control | Required Action Before Public Deployment |
| :--- | :--- |
| **No committed `.env`** | Verified `.env` is in `.gitignore` and `.dockerignore` (never commit `.env`). |
| **Strong secrets via env** | Replace default `JWT_SECRET_KEY` (`JWT_IS_DEFAULT=True` locally) with `openssl rand -hex 32`. |
| **Disable demo accounts** | Set `ENABLE_DEMO_ACCOUNTS=False` and provision production admin/researcher accounts via `UserAccountService` inside the volume-mounted `workflows.db`. |
| **External AI / production flags** | Keep `LLM_PRODUCTION_ENABLED=False`, `HYBRID_PRODUCTION_ENABLED=False`, `SPEECH_EXTERNAL_ENABLED=False` unless explicitly authorized (note local `.env` currently has `LLM_ENABLED=True` from manual review). |
| **HTTPS & CORS** | Terminate TLS via Nginx/Caddy or Vercel/Cloudflare; set `ENFORCE_HTTPS=True` and `CORS_ALLOWED_ORIGINS` strictly to the frontend HTTPS origin (no `*`). |
| **No unnecessary public ports** | Keep FastAPI port `8000` closed in OS firewall / Security List; publish only `443` (and `80` -> `443` redirect) and restrict SSH (`22`) to admin IP. |
| **Persistent volumes & backups** | Schedule `scripts/backup_databases.py` (`sqlite3.Connection.backup()` + SHA-256 manifest) to off-VM storage or a second volume; never use raw `cp` while SQLite WAL mode is active. |

---

## 8. Unverified Assumptions & Risks

1. **Unverified ARM64 Runtime:** No `linux/arm64` Docker build or live inference benchmark has been executed on an Ampere A1 host (`chromadb` / `hnswlib` / `torch` wheel install and `e5-small` ARM64 latency require a one-time smoke test during VM setup).
2. **Oracle Account Provisioning Friction:** Free-tier `VM.Standard.A1.Flex` capacity in a chosen home region cannot be guaranteed immediately without `Pay-As-You-Go` upgrade or automated retry.
3. **7-Day Idle Reclamation Risk:** On Oracle Always Free A1, very low academic-demo traffic (`< 20%` CPU, network, and RAM over 7 days) can trigger reclamation unless sized appropriately and monitored.
4. **Vercel Non-Commercial Clause:** Vercel Hobby permits academic/research demos only while strictly non-commercial.
