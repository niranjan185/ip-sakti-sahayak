"""Main entry point for IP-SAKTI Sahayak FastAPI application.

Provides:
- Application Title: IP-SAKTI Sahayak
- Version: 0.1.0
- GET /: Application status and statutory disclaimer
- GET /health: Operational health status
- API v1 Router inclusion
- Interactive documentation at /docs and /redoc
"""

from datetime import datetime, timezone
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.api.v1.router import api_v1_router
from backend.app.core.config import get_settings
from backend.app.core.constants import LEGAL_DISCLAIMER
from backend.app.schemas.base import AppStatusResponse, HealthResponse

settings = get_settings()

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
)

# CORS middleware for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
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
