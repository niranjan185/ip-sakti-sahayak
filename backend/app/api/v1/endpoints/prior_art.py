"""Prior-art evidentiary matching and research assistance endpoints.

Provides citation-grounded formulation matching, ingredient overlap scoring,
and 5-tier similarity classification against classical Ayurvedic monographs.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status

from backend.app.schemas.prior_art import (
    PriorArtCompareRequest,
    PriorArtCompareResponse,
    PriorArtMatchRequest,
    PriorArtMatchResponse,
    PriorArtOverviewResponse,
)
from backend.app.services.prior_art.prior_art_retrieval_service import PriorArtRetrievalService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/prior-art", tags=["Prior-Art Research Assistant"])

# Singleton service instance
_prior_art_service: Optional[PriorArtRetrievalService] = None


def get_prior_art_service() -> PriorArtRetrievalService:
    """Dependency provider for PriorArtRetrievalService."""
    global _prior_art_service
    if _prior_art_service is None:
        _prior_art_service = PriorArtRetrievalService()
    return _prior_art_service


@router.post("/match", response_model=PriorArtMatchResponse, status_code=status.HTTP_200_OK)
async def match_candidate_formulation(
    request: PriorArtMatchRequest,
    service: PriorArtRetrievalService = Depends(get_prior_art_service),
) -> PriorArtMatchResponse:
    """Match a proposed formulation against classical pharmacopoeial monographs.

    Evaluates prior-art relevance across 5 similarity tiers:
    - EXACT_FORMULATION_MATCH: Complete composition, plant parts, proportions, and modality match.
    - INGREDIENT_OVERLAP: Partial/complete ingredient overlap via S(A, B) = |I_A ∩ I_B| / |I_A|.
    - SIMILAR_FORMULATION_MODALITY: Documented similarity in classical dosage forms.
    - SIMILAR_THERAPEUTIC_INDICATION: Historical textual alignment in classical indications.
    - CONTEXTUAL_PRIOR_ART_RELEVANCE: Background prior-art context.

    Enforces mandatory non-adjudication disclaimer: Does NOT determine novelty or patentability.
    """
    try:
        return service.match_prior_art(request)
    except Exception as exc:
        logger.error("Prior-art matching failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prior-art matching encountered an internal error: {str(exc)}",
        )


@router.post("/compare", response_model=PriorArtCompareResponse, status_code=status.HTTP_200_OK)
async def compare_candidate_formulation(
    request: PriorArtCompareRequest,
    service: PriorArtRetrievalService = Depends(get_prior_art_service),
) -> PriorArtCompareResponse:
    """Attribute-by-attribute comparison of proposed formulation against specified monographs.

    Returns itemized common ingredients, plant parts, recorded proportions, and modality evidence.
    """
    try:
        return service.compare_prior_art(request)
    except Exception as exc:
        logger.error("Prior-art comparison failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prior-art comparison encountered an internal error: {str(exc)}",
        )


@router.get("/overview", response_model=PriorArtOverviewResponse, status_code=status.HTTP_200_OK)
async def get_prior_art_overview(
    service: PriorArtRetrievalService = Depends(get_prior_art_service),
) -> PriorArtOverviewResponse:
    """Get metadata regarding prior-art capabilities, authorities, tier definitions, and constraints."""
    try:
        return service.get_overview()
    except Exception as exc:
        logger.error("Prior-art overview failed: %s", exc, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch prior-art overview: {str(exc)}",
        )

