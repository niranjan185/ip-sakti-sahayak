"""API v1 router aggregating all modular endpoints."""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import (
    abs,
    auth,
    classical,
    classification,
    graph,
    health,
    hybrid,
    orchestrator,
    prior_art,
    query,
    retrieval,
    speech,
)

api_v1_router = APIRouter(prefix="/api/v1")

# Include modular endpoints
api_v1_router.include_router(auth.router)
api_v1_router.include_router(health.router)
api_v1_router.include_router(retrieval.router)
api_v1_router.include_router(query.router)
api_v1_router.include_router(classification.router)
api_v1_router.include_router(abs.router)
api_v1_router.include_router(classical.router)
api_v1_router.include_router(prior_art.router)
api_v1_router.include_router(graph.router)
api_v1_router.include_router(hybrid.router)
api_v1_router.include_router(orchestrator.router)
api_v1_router.include_router(speech.router)


