"""FastAPI Router for Hybrid Graph-RAG Retrieval Service.

Phase 5 — Task 5.5: FastAPI Endpoints & Graph Traversal APIs.
Strictly read-only endpoints orchestrating dense vector retrieval with knowledge graph relationships,
transparent multi-factor ranking, and strict provenance verification.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.services.hybrid.hybrid_retriever import HybridRetriever
from backend.app.services.hybrid.models import (
    HybridRetrievalRequest,
    HybridRetrievalResponse,
)
from backend.app.services.hybrid.production_integration import get_hybrid_production_service
from backend.app.services.hybrid.shadow_service import get_hybrid_shadow_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/hybrid", tags=["Hybrid Graph-RAG"])

# Shared service singleton
_hybrid_retriever_instance: Optional[HybridRetriever] = None


def get_hybrid_retriever() -> HybridRetriever:
    """Dependency provider for HybridRetriever singleton."""
    global _hybrid_retriever_instance
    if _hybrid_retriever_instance is None:
        _hybrid_retriever_instance = HybridRetriever()
    return _hybrid_retriever_instance


@router.post(
    "/retrieve",
    response_model=HybridRetrievalResponse,
    summary="Execute Hybrid Graph-RAG Retrieval",
    description=(
        "Fuses ChromaDB dense semantic retrieval with SQLite property knowledge graph relationships. "
        "Applies canonical entity linking, query semantic analysis, depth-bounded graph traversal (d <= 2), "
        "transparent multi-factor ranking, and 10-point strict provenance verification. "
        "Unverified graph candidates are strictly excluded and recorded in diagnostic logs. "
        "Gracefully falls back to vector-only retrieval if graph traversal encounters an issue."
    ),
)
async def retrieve_hybrid(
    request: HybridRetrievalRequest,
    retriever: HybridRetriever = Depends(get_hybrid_retriever),
) -> HybridRetrievalResponse:
    """Execute end-to-end hybrid graph-RAG retrieval pipeline."""
    try:
        return retriever.retrieve(request)
    except Exception as e:
        logger.error(f"Hybrid retrieval failed for query '{request.query}': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Hybrid retrieval failed: {str(e)}",
        ) from e


@router.get(
    "/shadow/diagnostics",
    summary="Inspect Shadow-Mode Hybrid Retrieval Diagnostics",
    description="Returns recent structured shadow comparison diagnostics and aggregate metrics (read-only).",
)
async def get_shadow_diagnostics(limit: int = 20):
    """Retrieve recent shadow retrieval comparisons and aggregate observability statistics."""
    service = get_hybrid_shadow_service()
    return {
        "shadow_mode_enabled": service.is_enabled(),
        "circuit_breaker_open": service.is_circuit_open(),
        "circuit_breaker_state": service.get_circuit_state(),
        "task_counts": service.get_active_task_counts(),
        "summary_metrics": service.get_summary_metrics(),
        "recent_diagnostics": service.get_recent_diagnostics(limit=limit),
    }


@router.get(
    "/production/diagnostics",
    summary="Inspect Production Hybrid & Canary Retrieval Diagnostics",
    description="Returns recent production hybrid integration metrics, canary cohort allocations, and fallback events (read-only).",
)
async def get_production_diagnostics(limit: int = 20):
    """Retrieve recent production hybrid integration diagnostics and aggregate observability statistics."""
    service = get_hybrid_production_service()
    return {
        "production_hybrid_enabled": service.is_enabled(),
        "canary_enabled": service.is_canary_enabled(),
        "canary_percentage": getattr(service.settings, "HYBRID_CANARY_PERCENTAGE", 0),
        "circuit_breaker_open": service.is_circuit_open(),
        "circuit_breaker_state": service.get_circuit_state(),
        "task_counts": service.get_active_task_counts(),
        "summary_metrics": service.get_summary_metrics(),
        "recent_diagnostics": service.get_recent_diagnostics(limit=limit),
    }



