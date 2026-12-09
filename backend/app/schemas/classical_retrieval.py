"""Schemas for Classical Formulation & Traditional Knowledge Retrieval Service.

Adheres strictly to ADR-011, PHASE4_REQUIREMENTS.md, and Task 4.3 specifications:
- Controlled retrieval of verified public classical Ayurvedic formulations and ingredients.
- Canonical botanical entity governance and multi-species ambiguity handling.
- Deterministic formulation comparison without clinical superiority inferences.
- Strict TKDL and confidential community-held knowledge exclusion.
- Comprehensive citation provenance and safe abstention reporting.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.schemas.classical_formulary import (
    BotanicalAmbiguityStatus,
    BotanicalCandidate,
    ClassicalFormulationRecord,
    FormulationIngredient,
    VerificationStatus,
)


class ClassicalQueryIntent(str, Enum):
    """Categorization of classical formulation and traditional knowledge retrieval intents."""
    FORMULATION_LOOKUP = "FORMULATION_LOOKUP"
    INGREDIENT_SEARCH = "INGREDIENT_SEARCH"
    COMPOSITION_RETRIEVAL = "COMPOSITION_RETRIEVAL"
    CLASSICAL_SOURCE_LOOKUP = "CLASSICAL_SOURCE_LOOKUP"
    FORMULATION_COMPARISON = "FORMULATION_COMPARISON"
    MEDICAL_ADVICE_REJECTED = "MEDICAL_ADVICE_REJECTED"
    TKDL_RESTRICTED_REJECTED = "TKDL_RESTRICTED_REJECTED"
    UNKNOWN_OR_OUT_OF_SCOPE = "UNKNOWN_OR_OUT_OF_SCOPE"


class ClassicalRetrievalFilter(BaseModel):
    """Optional search filters for classical formulation retrieval."""
    dosage_form: Optional[str] = Field(default=None, description="Filter by dosage form (e.g. 'Churna', 'Ghrita')")
    treatise: Optional[str] = Field(default=None, description="Filter by classical First Schedule treatise")
    min_ingredients: Optional[int] = Field(default=None, description="Minimum number of ingredients")
    max_ingredients: Optional[int] = Field(default=None, description="Maximum number of ingredients")
    volume: Optional[str] = Field(default=None, description="Pharmacopoeial volume filter")


class ClassicalRetrievalRequest(BaseModel):
    """Request payload for classical formulation retrieval."""
    query: str = Field(..., description="Natural language search inquiry")
    formulation_name: Optional[str] = Field(default=None, description="Specific classical formulation name if known")
    ingredient_names: List[str] = Field(default_factory=list, description="Ingredient names or synonyms to search for")
    botanical_identifiers: List[str] = Field(default_factory=list, description="Botanical binomials or entity IDs")
    filters: Optional[ClassicalRetrievalFilter] = Field(default=None, description="Optional search filters")


class RetrievedFormulationEvidence(BaseModel):
    """Evidence card for a retrieved classical formulation."""
    monograph_id: str = Field(..., description="Canonical monograph ID (e.g. 'form-trikatu-churna')")
    formulation_name_sanskrit: str = Field(..., description="Sanskrit name in Devanagari and IAST")
    formulation_name_english: str = Field(..., description="English transliterated formulation name")
    dosage_form: str = Field(..., description="Classical dosage form (e.g. 'Churna')")
    classical_source_treatise: str = Field(..., description="First Schedule classical treatise citation")
    pharmacopoeia_monograph_ref: str = Field(..., description="Official pharmacopoeial monograph reference")
    reference_page: int = Field(..., description="Page number in reference volume")
    volume: str = Field(..., description="Pharmacopoeial volume and part")
    edition_year: int = Field(..., description="Edition year")
    ingredients: List[FormulationIngredient] = Field(default_factory=list, description="Ingredient bill of materials")
    preparation_method: str = Field(..., description="Source-recorded preparation method")
    therapeutic_indications: List[str] = Field(default_factory=list, description="Classical indications (Roga Rogadhikara)")
    quality_review_status: str = Field(..., description="Staging review status")
    similarity_score: Optional[float] = Field(default=None, description="Retrieval similarity score (0.0 to 1.0)")


class IngredientEvidence(BaseModel):
    """Evidence record for an ingredient across classical formulations."""
    ingredient_id: str = Field(..., description="Unique ingredient identifier")
    sanskrit_name: str = Field(..., description="Classical Sanskrit name")
    accepted_binomial: Optional[str] = Field(default=None, description="Accepted botanical binomial")
    botanical_entity_id: Optional[str] = Field(default=None, description="Canonical botanical entity ID")
    plant_part: str = Field(..., description="Plant part used")
    quantity_prescribed: str = Field(..., description="Proportion or prescribed quantity")
    ratio: Optional[float] = Field(default=None, description="Proportional ratio in recipe")
    is_optional: bool = Field(default=False, description="Whether ingredient is an optional adjunct")
    notes: Optional[str] = Field(default=None, description="Source notes or Bhavana instructions")
    matched_formulation_id: str = Field(..., description="Formulation monograph ID")
    matched_formulation_name: str = Field(..., description="Formulation English name")


class ClassicalCitation(BaseModel):
    """Citation record for classical formulation evidence."""
    source_title: str = Field(..., description="Official title of the reference source")
    document_id: str = Field(..., description="Source document or monograph identifier")
    monograph_id: str = Field(..., description="Canonical formulation monograph ID")
    section_ref: str = Field(..., description="Monograph or chapter reference")
    reference_page: Optional[int] = Field(default=None, description="Page number in volume")
    volume: Optional[str] = Field(default=None, description="Volume and part")
    edition_year: Optional[int] = Field(default=None, description="Edition year")
    authority: str = Field(default="PCIM&H, Ministry of Ayush", description="Issuing authority")
    formatted_ref: str = Field(..., description="Canonical formatted citation tag")
    verification_status: str = Field(default="VERIFIED", description="Provenance verification status")


class AmbiguousBotanicalEntityInfo(BaseModel):
    """Disambiguation details for a multi-species ambiguous botanical term."""
    term: str = Field(..., description="User query term")
    sanskrit_name: str = Field(..., description="Classical Sanskrit name")
    vernacular_name: str = Field(..., description="Common vernacular name")
    candidate_species: List[BotanicalCandidate] = Field(default_factory=list, description="Candidate botanical species")
    clarification_prompt: str = Field(..., description="Suggested clarification question for the user")
    message: str = Field(..., description="Taxonomic disambiguation explanation")


class ClassicalRetrievalResponse(BaseModel):
    """Structured response for classical formulation and traditional knowledge retrieval."""
    query: str = Field(..., description="Original user query")
    intent: ClassicalQueryIntent = Field(..., description="Classified query intent")
    formulations: List[RetrievedFormulationEvidence] = Field(default_factory=list, description="Matching formulation records")
    ingredients: List[IngredientEvidence] = Field(default_factory=list, description="Matching ingredient records")
    citations: List[ClassicalCitation] = Field(default_factory=list, description="Supporting classical citations")
    citation_verification_passed: bool = Field(default=True, description="Whether all emitted citations are verified")
    clarification_required: bool = Field(default=False, description="Whether botanical ambiguity requires clarification")
    clarification_prompt: Optional[str] = Field(default=None, description="Clarification prompt for ambiguous botanicals")
    ambiguous_entities: List[AmbiguousBotanicalEntityInfo] = Field(default_factory=list, description="Ambiguous entities detected")
    should_abstain: bool = Field(default=False, description="Whether the service safely abstained from answering")
    abstention_reason: Optional[str] = Field(default=None, description="Reason for safe abstention")
    summary: str = Field(..., description="Grounded, evidence-backed narrative summary")
    non_exhaustive_notice: str = Field(
        default="Notice: The classical formulary corpus currently contains 7 verified reference formulations and is not an exhaustive repository of classical Ayurvedic literature.",
        description="Mandatory non-exhaustiveness disclosure"
    )
    disclaimer: str = Field(
        default="Informational Disclaimer: This retrieval service provides historical and pharmacopoeial textual evidence from authoritative classical literature and public pharmacopoeias. It does NOT provide medical advice, diagnosis, or clinical efficacy proof. Consult qualified Ayurvedic medical practitioners for clinical advice and registered patent attorneys for patentability evaluation.",
        description="Mandatory informational and safety disclaimer"
    )


class FormulationComparisonRequest(BaseModel):
    """Request payload to compare two or more classical formulations."""
    formulation_identifiers: List[str] = Field(
        ...,
        min_length=2,
        description="List of two or more formulation monograph IDs or formulation names (e.g. ['form-trikatu-churna', 'form-triphala-churna'])"
    )


class IngredientComparisonItem(BaseModel):
    """Comparison item for an ingredient across compared formulations."""
    sanskrit_name: str = Field(..., description="Classical Sanskrit name")
    accepted_binomial: Optional[str] = Field(default=None, description="Accepted botanical binomial")
    botanical_entity_id: Optional[str] = Field(default=None, description="Botanical entity ID")
    plant_parts: Dict[str, str] = Field(default_factory=dict, description="Plant parts used per formulation")
    proportions: Dict[str, str] = Field(default_factory=dict, description="Prescribed quantity/proportion per formulation")
    ratios: Dict[str, Optional[float]] = Field(default_factory=dict, description="Proportional ratio per formulation")
    is_common: bool = Field(..., description="Whether ingredient appears in all compared formulations")
    present_in: List[str] = Field(default_factory=list, description="Formulations containing this ingredient")
    absent_from: List[str] = Field(default_factory=list, description="Formulations lacking this ingredient")
    is_ambiguous: bool = Field(default=False, description="Whether botanical identity has multi-species ambiguity")
    ambiguity_notes: Optional[str] = Field(default=None, description="Ambiguity explanation if applicable")


class FormulationComparisonResponse(BaseModel):
    """Structured response comparing two or more classical formulations."""
    compared_formulations: List[RetrievedFormulationEvidence] = Field(..., description="Summaries of compared formulations")
    common_ingredients: List[IngredientComparisonItem] = Field(default_factory=list, description="Ingredients shared across all compared formulations")
    different_ingredients: List[IngredientComparisonItem] = Field(default_factory=list, description="Ingredients present in some but not all formulations")
    botanical_differences: List[str] = Field(default_factory=list, description="Identified differences in botanical taxa or plant parts")
    composition_differences: List[str] = Field(default_factory=list, description="Differences in ratios or proportions")
    missing_evidence: List[str] = Field(default_factory=list, description="Source data gaps or unrecorded parameters")
    citations: List[ClassicalCitation] = Field(default_factory=list, description="Supporting classical citations")
    summary: str = Field(..., description="Evidence-grounded comparison synthesis")
    informational_disclaimer: str = Field(
        default="Comparison Disclaimer: Formulation comparisons are based strictly on textual ingredient composition and pharmacopoeial records. This analysis does NOT infer therapeutic equivalence, clinical superiority, or biological interchangeable efficacy.",
        description="Mandatory non-equivalence disclaimer"
    )


class ClassicalOverviewResponse(BaseModel):
    """Overview of available classical formulations, sources, and capabilities."""
    total_verified_formulations: int = Field(..., description="Number of approved classical formulation monographs")
    formulations: List[Dict[str, Any]] = Field(..., description="List of available formulation summaries")
    supported_capabilities: List[str] = Field(..., description="List of supported retrieval capabilities")
    source_authorities: List[str] = Field(..., description="Governing pharmacopoeial and botanical authorities")
    knowledge_limitations: List[str] = Field(..., description="Cataloged limitations and excluded knowledge repositories")
    non_exhaustive_notice: str = Field(..., description="Non-exhaustive collection notice")

