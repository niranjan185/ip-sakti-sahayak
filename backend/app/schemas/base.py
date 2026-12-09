"""Base schemas for standard application responses."""

from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import LEGAL_DISCLAIMER


class AppStatusResponse(BaseModel):
    """Root endpoint response representing application status."""
    title: str = Field(..., description="Application title")
    version: str = Field(..., description="Application version")
    status: str = Field(..., description="Current operational status")
    description: str = Field(..., description="Short system description")
    disclaimer: str = Field(default=LEGAL_DISCLAIMER, description="Statutory disclaimer")
    docs_url: str = Field(default="/docs", description="Interactive API documentation URL")


class HealthResponse(BaseModel):
    """Health check endpoint response."""
    status: str = Field(default="healthy", description="Service health state")
    version: str = Field(..., description="Application version")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of the health check"
    )
    environment: str = Field(..., description="Current deployment environment")


class LivenessResponse(BaseModel):
    """Liveness probe response indicating whether the application process is running."""
    status: str = Field(..., description="Liveness status ('alive' or 'shutting_down')")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of the liveness probe",
    )


class ReadinessResponse(BaseModel):
    """Readiness probe response indicating whether all critical dependencies are initialized."""
    status: str = Field(..., description="Readiness status ('ready' or 'not_ready')")
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="UTC timestamp of the readiness probe",
    )
    environment: str = Field(..., description="Deployment environment")
    components: dict[str, str] = Field(
        default_factory=dict,
        description="Status of critical sub-systems (e.g. database, embeddings, vector store)",
    )
