"""API endpoints for Classical Formulation & Traditional Knowledge Retrieval Service."""

import logging
from typing import Optional
from fastapi import APIRouter, HTTPException, status

from backend.app.schemas.classical_retrieval import (
    ClassicalOverviewResponse,
    ClassicalRetrievalRequest,
    ClassicalRetrievalResponse,
    FormulationComparisonRequest,
    FormulationComparisonResponse,
)
from backend.app.services.classical_retrieval.classical_retrieval_service import ClassicalRetrievalService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/classical", tags=["Classical Formulation & Traditional Knowledge"])

_service_instance: Optional[ClassicalRetrievalService] = None


def get_classical_retrieval_service() -> ClassicalRetrievalService:
    """Dependency / singleton provider for ClassicalRetrievalService."""
    global _service_instance
    if _service_instance is None:
        _service_instance = ClassicalRetrievalService()
    return _service_instance


@router.post(
    "/retrieve",
    response_model=ClassicalRetrievalResponse,
    summary="Retrieve Classical Ayurvedic Formulations & Ingredients",
    description=(
        "Execute citation-grounded retrieval against the classical formulary corpus partition. "
        "Supports formulation name queries, ingredient-based searches, composition retrieval, and First Schedule "
        "classical treatise lookup. Enforces canonical botanical entity governance and multi-species ambiguity handling. "
        "Strictly excludes TKDL and confidential community-held knowledge. Abstains from clinical medical treatment advice."
    ),
)
async def retrieve_classical_evidence(request: ClassicalRetrievalRequest) -> ClassicalRetrievalResponse:
    """Execute controlled classical formulation retrieval pipeline."""
    service = get_classical_retrieval_service()
    try:
        return service.retrieve(request)
    except Exception as e:
        logger.error("Classical formulation retrieval error: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Classical formulation retrieval failed: {str(e)}",
        ) from e


@router.post(
    "/compare",
    response_model=FormulationComparisonResponse,
    summary="Compare Classical Formulations",
    description=(
        "Compare two or more classical formulations on textual ingredient composition, plant parts, botanical identities, "
        "and recorded proportions. Discloses botanical ambiguity and does NOT infer clinical equivalence or superiority."
    ),
)
async def compare_classical_formulations(request: FormulationComparisonRequest) -> FormulationComparisonResponse:
    """Execute evidence-grounded comparison between two or more classical formulations."""
    service = get_classical_retrieval_service()
    try:
        return service.compare(request)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error("Classical formulation comparison error: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Formulation comparison failed: {str(e)}",
        ) from e


@router.get(
    "/overview",
    response_model=ClassicalOverviewResponse,
    summary="Classical Formulary Overview & Knowledge Boundaries",
    description=(
        "Retrieve an overview of cataloged classical formulations, supported retrieval capabilities, source authorities, "
        "and knowledge limitations (including strict TKDL exclusion)."
    ),
)
async def get_classical_overview() -> ClassicalOverviewResponse:
    """Return overview metadata of cataloged classical formulations and knowledge boundaries."""
    service = get_classical_retrieval_service()
    try:
        return service.get_overview()
    except Exception as e:
        logger.error("Failed to fetch classical overview: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to fetch classical formulary overview: {str(e)}",
        ) from e

