"""Product and formulation classification schemas for Phase 2.

Defines the taxonomy, legal source references, and evidence statuses
for software-assisted preliminary product classification.
Classification is purely informational and does not constitute legal advice
or definitive statutory determination.
"""

from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import LEGAL_DISCLAIMER


class EvidenceStatus(str, Enum):
    """Corpus evidence availability status for a classification category."""
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    NOT_YET_SUPPORTED = "not_yet_supported"


class LegalSourceReference(BaseModel):
    """Specific statutory provision or document reference grounding a category."""
    document_id: Optional[str] = Field(
        default=None,
        description="Canonical corpus document ID if present in the indexed knowledge base"
    )
    document_title: str = Field(
        ...,
        description="Canonical or identifiable title of the legal instrument"
    )
    provision_ref: str = Field(
        ...,
        description="Exact section, rule, schedule, or clause reference"
    )
    is_verified_in_corpus: bool = Field(
        ...,
        description="True if the provision text is extracted and verified in the current corpus"
    )
    notes: Optional[str] = Field(
        default=None,
        description="Clarification on provision status, amendment lineage, or extraction gaps"
    )


class RegulatoryContext(BaseModel):
    """Regulatory framework, licensing body, and statutory provisions governing the category."""
    governing_act: str = Field(
        ...,
        description="Primary legislative enactment (e.g., The Drugs and Cosmetics Act, 1940)"
    )
    licensing_authority: str = Field(
        ...,
        description="Statutory authority granting manufacturing or commercial licenses"
    )
    statutory_provisions: List[str] = Field(
        default_factory=list,
        description="Key governing sections or rules"
    )
    ipr_considerations: List[str] = Field(
        default_factory=list,
        description="Key intellectual property and traditional knowledge considerations"
    )


class ProductCategory(BaseModel):
    """A distinct product or formulation category within the Ayurveda regulatory taxonomy."""
    category_id: str = Field(
        ...,
        description="Unique, stable machine identifier for the category"
    )
    display_name: str = Field(
        ...,
        description="Human-readable display title for the product category"
    )
    short_description: str = Field(
        ...,
        description="Concise description of the formulation nature and characteristics"
    )
    regulatory_context: RegulatoryContext = Field(
        ...,
        description="Statutory framework and regulatory licensing context"
    )
    corpus_references: List[LegalSourceReference] = Field(
        default_factory=list,
        description="Verified or tracked legal references grounding this category"
    )
    evidence_status: EvidenceStatus = Field(
        ...,
        description="Whether current corpus provides full, partial, or absent statutory backing"
    )
    classification_notes: str = Field(
        ...,
        description="Preliminary classification guidance and criteria"
    )
    known_limitations: List[str] = Field(
        default_factory=list,
        description="Documented gaps, missing gazettes, or pending OCR requirements"
    )


class ProductTaxonomy(BaseModel):
    """Structured collection of initial product and formulation categories."""
    version: str = Field(
        default="1.0.0",
        description="Taxonomy version"
    )
    description: str = Field(
        ...,
        description="Overview of the product classification taxonomy"
    )
    disclaimer: str = Field(
        default=LEGAL_DISCLAIMER,
        description="Mandatory non-legal-advice disclaimer"
    )
    categories: List[ProductCategory] = Field(
        default_factory=list,
        description="List of product categories represented in the taxonomy"
    )


class ClassificationConfidence(str, Enum):
    """Qualitative confidence score for preliminary diagnostic classification."""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    NONE = "none"


class DiagnosticStatus(str, Enum):
    """Outcome status of the diagnostic classification decision tree."""
    CLASSIFIED = "classified"
    AMBIGUOUS = "ambiguous"
    CONTRADICTORY = "contradictory"
    NEEDS_CLARIFICATION = "needs_clarification"
    INSUFFICIENT_INFORMATION = "insufficient_information"


class DiagnosticQuestionOption(BaseModel):
    """An explicit selectable answer option for a diagnostic question."""
    option_id: str = Field(..., description="Unique machine identifier for this choice")
    label: str = Field(..., description="User-facing concise label")
    description: Optional[str] = Field(default=None, description="Detailed explanatory text or examples")


class DiagnosticQuestion(BaseModel):
    """A diagnostic question in the formulation classification sequence."""
    question_id: str = Field(..., description="Unique identifier for the question")
    prompt: str = Field(..., description="User-facing question prompt")
    help_text: Optional[str] = Field(default=None, description="Non-technical guidance or context")
    options: List[DiagnosticQuestionOption] = Field(..., description="Explicit selectable choices")


class DiagnosticQuestionsResponse(BaseModel):
    """Response payload providing the sequence of diagnostic questions."""
    questions: List[DiagnosticQuestion] = Field(..., description="Ordered list of diagnostic questions")
    total_questions: int = Field(..., description="Number of questions in the sequence")
    disclaimer: str = Field(default=LEGAL_DISCLAIMER, description="Statutory disclaimer")


class DiagnosticSubmissionRequest(BaseModel):
    """Incoming user answers to the diagnostic questionnaire."""
    answers: dict[str, str] = Field(
        ...,
        description="Map of question_id to selected option_id (e.g. {'q_primary_purpose': 'therapeutic_cure'})"
    )


class DiagnosticResultCategory(BaseModel):
    """Category summary returned in diagnostic outcomes."""
    category_id: str = Field(..., description="Taxonomy category identifier")
    display_name: str = Field(..., description="Human-readable category name")
    evidence_status: EvidenceStatus = Field(..., description="Corpus support level (supported vs partially_supported)")
    governing_act: str = Field(..., description="Governing statute or regulations")
    licensing_authority: str = Field(..., description="Statutory authority granting licenses")
    short_description: str = Field(..., description="Brief summary of category scope")


class DiagnosticResponse(BaseModel):
    """Structured result of preliminary diagnostic classification."""
    status: DiagnosticStatus = Field(..., description="Decision tree outcome status")
    primary_category: Optional[DiagnosticResultCategory] = Field(
        default=None,
        description="The primary identified category if determinable"
    )
    possible_categories: List[DiagnosticResultCategory] = Field(
        default_factory=list,
        description="Candidate categories in ambiguous, multi-path, or clarifying scenarios"
    )
    confidence: ClassificationConfidence = Field(
        ...,
        description="Confidence level of the preliminary assessment"
    )
    explanation: str = Field(
        ...,
        description="Reasoning explaining why this status or category was suggested"
    )
    unanswered_questions: List[str] = Field(
        default_factory=list,
        description="List of questions that were omitted or answered as unsure"
    )
    disclaimer: str = Field(
        default=LEGAL_DISCLAIMER,
        description="Mandatory non-legal-advice disclaimer"
    )

