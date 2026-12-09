"""API endpoints for Access & Benefit-Sharing (ABS) Decision Engine."""

from typing import List
from fastapi import APIRouter, HTTPException, status

from backend.app.schemas.abs import (
    ABSAssessmentRequest,
    ABSAssessmentResponse,
    StatutoryPathwayResult,
)
from backend.app.services.abs.decision_engine import get_abs_decision_engine

router = APIRouter(prefix="/abs", tags=["Access & Benefit-Sharing (ABS)"])


@router.post(
    "/assess",
    response_model=ABSAssessmentResponse,
    summary="Assess ABS Statutory Pathways",
    description=(
        "Execute deterministic, evidence-grounded statutory pathway guidance under the Biological Diversity Act, 2002. "
        "Evaluates applicant legal status (Section 3(2) vs Section 7), biological resource provenance, botanical identity "
        "and ambiguity, NBA Forms I–IV applicability, and statutory exemptions. "
        "Informational guidance only — strictly does not calculate monetary benefit-sharing amounts."
    ),
)
async def assess_abs_pathway(request: ABSAssessmentRequest) -> ABSAssessmentResponse:
    """Execute deterministic ABS decision engine logic on submitted applicant and activity parameters."""
    engine = get_abs_decision_engine()
    try:
        return engine.assess(request)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to assess ABS statutory pathway: {str(e)}",
        ) from e


@router.get(
    "/overview",
    summary="Get ABS Statutory Pathways Reference Overview",
    description="Retrieve canonical statutory descriptions of NBA Forms I, II, III, IV, and SBB Section 7 prior intimation.",
)
async def get_abs_pathways_overview() -> List[dict]:
    """Return a reference overview of all supported statutory pathways."""
    return [
        {
            "form": "Form I (Form 1)",
            "statutory_basis": "The Biological Diversity Act, 2002: Section 3(1), Section 19(1); Biological Diversity Rules, 2024: Rule 13",
            "authority": "National Biodiversity Authority (NBA)",
            "applicability": "Access to biological resources and associated traditional knowledge by Section 3(2) foreign nationals, NRIs, foreign entities, or foreign-controlled Indian entities.",
            "timing": "Mandatory prior approval before access/procurement.",
        },
        {
            "form": "Form II (Form 2)",
            "statutory_basis": "The Biological Diversity Act, 2002: Section 4; Biological Diversity Rules, 2024: Rule 15",
            "authority": "National Biodiversity Authority (NBA)",
            "applicability": "Transfer of research results relating to Indian biological resources to Section 3(2) foreign entities or individuals.",
            "timing": "Mandatory prior approval before transferring results.",
        },
        {
            "form": "Form 7 (Form III)",
            "statutory_basis": "The Biological Diversity Act, 2002: Section 6(1); Biological Diversity Rules, 2024: Rule 16(1)",
            "authority": "National Biodiversity Authority (NBA)",
            "applicability": "Applying for intellectual property rights (patents) inside or outside India by Section 3(2) foreign entities or foreign-controlled Indian companies.",
            "timing": "Mandatory prior approval before the grant of intellectual property rights.",
        },
        {
            "form": "Form 8 (Section 6(1A) Registration)",
            "statutory_basis": "The Biological Diversity Act, 2002: Section 6(1A); Biological Diversity Rules, 2024: Rule 16(2)",
            "authority": "National Biodiversity Authority (NBA)",
            "applicability": "Applying for intellectual property rights (patents) inside or outside India by Section 7 domestic Indian citizens or entities.",
            "timing": "Mandatory registration before the grant of intellectual property rights (prior approval not required at pre-grant stage).",
        },
        {
            "form": "Form 9 (Section 6(1B) Commercialisation Approval)",
            "statutory_basis": "The Biological Diversity Act, 2002: Section 6(1B); Biological Diversity Rules, 2024: Rule 16(3)",
            "authority": "National Biodiversity Authority (NBA)",
            "applicability": "Commercialisation of patented inventions based on Indian biological resources by Section 7 domestic Indian entities.",
            "timing": "Mandatory prior approval at the time of commercialisation.",
        },
        {
            "form": "Form IV (Form 4)",
            "statutory_basis": "The Biological Diversity Act, 2002: Section 20(2); Biological Diversity Rules, 2024: Rule 18",
            "authority": "National Biodiversity Authority (NBA)",
            "applicability": "Third-party transfer of accessed biological resources or traditional knowledge by previously approved applicants.",
            "timing": "Mandatory prior approval before third-party transfer.",
        },
        {
            "form": "Section 7 SBB Prior Intimation",
            "statutory_basis": "The Biological Diversity Act, 2002: Section 7 & Section 24",
            "authority": "State Biodiversity Board (SBB)",
            "applicability": "Commercial utilization of biological resources by Indian resident citizens or domestic Indian entities.",
            "timing": "Prior intimation before obtaining resources for commercial utilization.",
        },
    ]

