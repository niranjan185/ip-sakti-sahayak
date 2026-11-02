"""API v1 router aggregating all modular endpoints."""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import classification, health, query, retrieval

api_v1_router = APIRouter(prefix="/api/v1")

# Include modular endpoints
api_v1_router.include_router(health.router)
api_v1_router.include_router(retrieval.router)
api_v1_router.include_router(query.router)
api_v1_router.include_router(classification.router)


