"""Main entry point for IP-SAKTI Sahayak FastAPI application.

Provides:
- Application Title: IP-SAKTI Sahayak
- Version: 0.1.0
- GET /: Application status and statutory disclaimer
- GET /health: Operational health status
- API v1 Router inclusion
- Defensive Security Headers, Body Size Limits, Rate Limiting & Safe CORS
- Interactive documentation at /docs and /redoc
"""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
import logging
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.app.api.v1.router import api_v1_router
from backend.app.core.config import get_settings
from backend.app.core.constants import LEGAL_DISCLAIMER
from backend.app.core.lifecycle import (
    ApplicationStateManager,
    run_shutdown_sequence,
    run_startup_sequence,
)
from backend.app.middleware.rate_limit import RateLimitingMiddleware
from backend.app.middleware.request_size import RequestSizeLimitMiddleware
from backend.app.middleware.security_headers import SecurityHeadersMiddleware
from backend.app.schemas.base import (
    AppStatusResponse,
    HealthResponse,
    LivenessResponse,
    ReadinessResponse,
)

logger = logging.getLogger("backend.app.main")
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager handling orderly startup and shutdown."""
    # Centralized Startup Sequence
    run_startup_sequence(app)

    yield

    # Centralized Graceful Shutdown Sequence
    run_shutdown_sequence(app)


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "A Multilingual Retrieval-Augmented AI Assistant for Intellectual Property, "
        "Traditional Knowledge, Access and Benefit Sharing, and Regulatory Guidance for Ayurveda.\n\n"
        f"**IMPORTANT DISCLAIMER:** {LEGAL_DISCLAIMER}"
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# 1. Rate Limiting Middleware (innermost security layer)
app.add_middleware(RateLimitingMiddleware)

# 2. Request-Body Size & Input Limit Middleware
app.add_middleware(
    RequestSizeLimitMiddleware,
    max_body_size=settings.MAX_REQUEST_BODY_SIZE_BYTES,
    max_json_depth=settings.MAX_JSON_DEPTH,
)

# 3. Defensive Security Headers Middleware
app.add_middleware(SecurityHeadersMiddleware)

# 4. Safe CORS Middleware (outermost layer)
cors_origins = list(settings.CORS_ALLOWED_ORIGINS)
if settings.CORS_ALLOW_CREDENTIALS and "*" in cors_origins:
    logger.warning("Disallowing wildcard '*' in CORS_ALLOWED_ORIGINS when CORS_ALLOW_CREDENTIALS is True")
    cors_origins = [o for o in cors_origins if o != "*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=settings.CORS_ALLOWED_METHODS,
    allow_headers=settings.CORS_ALLOWED_HEADERS,
    expose_headers=settings.CORS_EXPOSE_HEADERS,
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Sanitized global exception handler to prevent leaking stack traces or internal paths."""
    if isinstance(exc, StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail},
            headers=exc.headers,
        )
    logger.exception("Unhandled exception during request processing: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


# Include API v1 router
app.include_router(api_v1_router)


@app.get(
    "/",
    response_model=AppStatusResponse,
    tags=["Root"],
    summary="Application Status",
)
async def root() -> AppStatusResponse:
    """Return top-level application status, version, and statutory disclaimer."""
    return AppStatusResponse(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        status="online",
        description=(
            "A Multilingual Retrieval-Augmented AI Assistant for Intellectual Property, "
            "Traditional Knowledge, Access and Benefit Sharing, and Regulatory Guidance for Ayurveda."
        ),
        disclaimer=LEGAL_DISCLAIMER,
        docs_url="/docs",
    )


@app.get(
    "/health/live",
    response_model=LivenessResponse,
    tags=["Health"],
    summary="Liveness Probe",
)
async def liveness() -> JSONResponse:
    """Fast probe indicating if the process is alive without expensive model or DB checks."""
    app_state = ApplicationStateManager.get_instance()
    is_alive, payload = app_state.check_liveness()
    status_code = 200 if is_alive else 503
    return JSONResponse(status_code=status_code, content=payload)


@app.get(
    "/health/ready",
    response_model=ReadinessResponse,
    tags=["Health"],
    summary="Readiness Probe",
)
async def readiness() -> JSONResponse:
    """Readiness probe indicating if all critical dependencies are initialized and available."""
    app_state = ApplicationStateManager.get_instance()
    is_ready, payload = app_state.check_readiness()
    status_code = 200 if is_ready else 503
    return JSONResponse(status_code=status_code, content=payload)


@app.get(
    "/health",
    response_model=HealthResponse,
    tags=["Health"],
    summary="Health Status",
)
async def health() -> HealthResponse:
    """Return operational health status, timestamp, and active environment."""
    return HealthResponse(
        status="healthy",
        version=settings.VERSION,
        timestamp=datetime.now(timezone.utc),
        environment=settings.ENVIRONMENT,
    )
