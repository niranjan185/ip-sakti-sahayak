# =============================================================================
# IP-SAKTI Sahayak — Backend Dockerfile (Phase 8.5)
# Multi-stage build for lightweight, secure single-host FastAPI deployment.
# =============================================================================

# -----------------------------------------------------------------------------
# Stage 1: Build & Dependency Resolution Stage
# -----------------------------------------------------------------------------
FROM python:3.13-slim AS builder

WORKDIR /build

# Install minimal build tools required for compiling C-extensions (bcrypt, etc.)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment for clean dependency isolation
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Upgrade pip and wheel in the venv
RUN pip install --no-cache-dir --upgrade pip setuptools wheel

# Install CPU-only PyTorch first to avoid massive CUDA wheel downloads (~2GB saved)
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

# Install application dependencies
COPY backend/requirements.txt /build/requirements.txt
RUN pip install --no-cache-dir -r /build/requirements.txt


# -----------------------------------------------------------------------------
# Stage 2: Hardened Minimal Runtime Stage
# -----------------------------------------------------------------------------
FROM python:3.13-slim AS runtime

# Security: OCI standard labels
LABEL org.opencontainers.image.title="IP-SAKTI Sahayak Backend" \
      org.opencontainers.image.description="FastAPI Legal & IP Research Assistant Backend" \
      org.opencontainers.image.version="0.1.0" \
      org.opencontainers.image.licenses="Apache-2.0"

# Set runtime environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH="/app" \
    HF_HOME="/app/data/model_cache" \
    TORCH_HOME="/app/data/model_cache" \
    ENVIRONMENT="production" \
    HOST="0.0.0.0" \
    PORT=8000

# Install runtime libgomp for OpenMP multi-threading in PyTorch and curl for diagnostics
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Security: Create non-root system user and group (UID/GID 10001)
RUN groupadd -g 10001 appgroup && \
    useradd -u 10001 -g appgroup -s /bin/bash -m appuser

WORKDIR /app

# Copy virtual environment from builder stage
COPY --from=builder /opt/venv /opt/venv

# Prepare writable persistent data directories with non-root ownership
RUN mkdir -p /app/data/orchestration \
             /app/data/graph \
             /app/data/chroma_db \
             /app/data/model_cache \
             /app/data/processed \
             /tmp && \
    chown -R appuser:appgroup /app/data /tmp

# Copy backend application source code
COPY --chown=appuser:appgroup backend /app/backend

# Switch to unprivileged non-root user
USER appuser

# Expose internal application port (not published to host directly)
EXPOSE 8000

# Health Check: verify liveness using Python standard library without curl overhead
HEALTHCHECK --interval=15s --timeout=5s --start-period=35s --retries=3 \
    CMD python -c "import urllib.request, sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health/live').getcode() == 200 else 1)"

# Single-worker Uvicorn startup (Strict ADR-015 compliance: shared model singleton & in-process rate limits)
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--timeout-graceful-shutdown", "5"]

