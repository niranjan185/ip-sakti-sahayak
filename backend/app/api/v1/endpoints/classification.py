"""API endpoints for product classification taxonomy and diagnostic decision tree."""

from typing import List
from fastapi import APIRouter, HTTPException, status

from backend.app.schemas.product_classification import (
    DiagnosticQuestionsResponse,
    DiagnosticResponse,
    DiagnosticSubmissionRequest,
    ProductCategory,
    ProductTaxonomy,
)
from backend.app.services.classification.decision_tree import (
    DiagnosticDecisionTreeEngine,
    get_diagnostic_decision_tree_engine,
)
from backend.app.services.classification.taxonomy import (
    ProductTaxonomyService,
    get_product_taxonomy_service,
)

router = APIRouter(prefix="/classification", tags=["Product & Formulation Classification"])


@router.get(
    "/questions",
    response_model=DiagnosticQuestionsResponse,
    summary="Get Diagnostic Classification Questions",
    description="Retrieve the 4 non-technical diagnostic questions to guide preliminary formulation classification.",
)
async def get_diagnostic_questions() -> DiagnosticQuestionsResponse:
    """Return the ordered list of diagnostic formulation questions."""
    engine = get_diagnostic_decision_tree_engine()
    return engine.get_questions()


@router.post(
    "/diagnose",
    response_model=DiagnosticResponse,
    summary="Execute Diagnostic Product Classification",
    description="Submit user answers to the diagnostic questionnaire to receive a preliminary classification outcome.",
)
async def diagnose_product(submission: DiagnosticSubmissionRequest) -> DiagnosticResponse:
    """Execute deterministic decision tree logic on submitted answers."""
    engine = get_diagnostic_decision_tree_engine()
    try:
        return engine.diagnose(submission)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e),
        ) from e


@router.get(
    "/taxonomy",
    response_model=ProductTaxonomy,
    summary="Get Product Classification Taxonomy",
    description="Retrieve all grounded product categories with their statutory references and evidence statuses.",
)
async def get_taxonomy() -> ProductTaxonomy:
    """Return the complete product classification taxonomy."""
    service = get_product_taxonomy_service()
    return service.get_taxonomy()


@router.get(
    "/categories/{category_id}",
    response_model=ProductCategory,
    summary="Get Specific Product Category",
    description="Retrieve details for a single category by its stable identifier.",
)
async def get_category(category_id: str) -> ProductCategory:
    """Retrieve a single category by machine identifier."""
    service = get_product_taxonomy_service()
    cat = service.get_category(category_id)
    if not cat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category '{category_id}' not found in product taxonomy.",
        )
    return cat
