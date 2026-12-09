"""Schemas for Prior-Art Evidentiary Matcher & Novelty Research Assistant.

Adheres strictly to ADR-011 and Phase 4 Task 4.4 specifications:
- Five-tier similarity classification (EXACT_FORMULATION_MATCH, INGREDIENT_OVERLAP,
  SIMILAR_FORMULATION_MODALITY, SIMILAR_THERAPEUTIC_INDICATION, CONTEXTUAL_PRIOR_ART_RELEVANCE).
- Directional ingredient overlap scoring S(A, B) = |I_A ∩ I_B| / |I_A|.
- Multi-species botanical ambiguity flagging via BotanicalEntityGovernanceService.
- Mandatory non-adjudication disclaimer and corpus scope limitations.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.schemas.classical_retrieval import AmbiguousBotanicalEntityInfo, ClassicalCitation


class SimilarityTier(str, Enum):
    """The five distinct similarity tiers for prior-art evidentiary matching."""

    EXACT_FORMULATION_MATCH = "EXACT_FORMULATION_MATCH"
    INGREDIENT_OVERLAP = "INGREDIENT_OVERLAP"
    SIMILAR_FORMULATION_MODALITY = "SIMILAR_FORMULATION_MODALITY"
    SIMILAR_THERAPEUTIC_INDICATION = "SIMILAR_THERAPEUTIC_INDICATION"
    CONTEXTUAL_PRIOR_ART_RELEVANCE = "CONTEXTUAL_PRIOR_ART_RELEVANCE"


class ProposedIngredientInput(BaseModel):
    """Structured input for a single ingredient in a proposed formulation."""

    name: str = Field(..., description="Ingredient name (Sanskrit, vernacular, trade, or botanical).")
    sanskrit_name: Optional[str] = Field(None, description="Classical Sanskrit name if known.")
    botanical_name: Optional[str] = Field(None, description="Botanical binomial if known.")
    plant_part: Optional[str] = Field(None, description="Plant part used (e.g., fruit, rhizome, pericarp).")
    quantity_or_proportion: Optional[str] = Field(None, description="Quantity or proportion (e.g., '1 Part', '33%').")
    ratio: Optional[float] = Field(None, description="Normalized decimal proportion/ratio if known.")
    is_optional: bool = Field(False, description="Whether this ingredient is optional.")
    notes: Optional[str] = Field(None, description="Additional ingredient notes.")


class ProposedFormulationInput(BaseModel):
    """Input payload representing a candidate/proposed formulation under prior-art research."""

    formulation_name: Optional[str] = Field(None, description="Proposed formulation title or trade name.")
    ingredients: List[ProposedIngredientInput] = Field(
        default_factory=list,
        description="List of constituent ingredients (at least one recommended for composition matching).",
    )
    modality: Optional[str] = Field(None, description="Dosage form or preparation modality (e.g., Churna, Ghrita, Tablet, Extract).")
    claimed_indication: Optional[str] = Field(None, description="Target therapeutic pathology or claimed traditional indication.")
    research_context: Optional[str] = Field(None, description="Optional textual context, description, or background research notes.")


class PriorArtMatchRequest(BaseModel):
    """Request payload for prior-art matching against classical formulary records."""

    proposed_formulation: ProposedFormulationInput = Field(..., description="Proposed formulation details to evaluate.")
    max_candidates: int = Field(5, ge=1, le=20, description="Maximum number of candidate records to return.")
    min_overlap_threshold: float = Field(0.0, ge=0.0, le=1.0, description="Minimum directional ingredient overlap score threshold.")


class PriorArtCompareRequest(BaseModel):
    """Request payload for comparing a proposed formulation against specific reference monographs."""

    proposed_formulation: ProposedFormulationInput = Field(..., description="Proposed formulation details.")
    target_monograph_ids: List[str] = Field(..., min_length=1, description="List of canonical classical monograph IDs to compare against.")


class IngredientMatchItem(BaseModel):
    """Itemized match details for an ingredient comparison."""

    candidate_ingredient_name: str = Field(..., description="Name supplied in proposed formulation.")
    canonical_sanskrit: Optional[str] = Field(None, description="Resolved canonical Sanskrit name.")
    accepted_binomial: Optional[str] = Field(None, description="Resolved botanical binomial.")
    botanical_entity_id: Optional[str] = Field(None, description="Canonical botanical entity ID.")
    candidate_plant_part: Optional[str] = Field(None, description="Plant part in candidate.")
    reference_plant_part: Optional[str] = Field(None, description="Plant part in reference monograph.")
    plant_part_matched: bool = Field(False, description="Whether plant parts match or are consistent.")
    candidate_proportion: Optional[str] = Field(None, description="Proportion in candidate.")
    reference_proportion: Optional[str] = Field(None, description="Proportion in reference monograph.")
    proportion_matched: bool = Field(False, description="Whether proportions match.")
    is_matched: bool = Field(False, description="Whether this ingredient is matched in the reference formulation.")
    is_ambiguous: bool = Field(False, description="Whether this ingredient exhibits multi-species ambiguity.")
    ambiguity_notes: Optional[str] = Field(None, description="Disambiguation guidance if ambiguous.")


class IngredientOverlapDetail(BaseModel):
    """Quantitative ingredient overlap analysis following S(A, B) = |I_A ∩ I_B| / |I_A|."""

    overlap_score: float = Field(..., description="Directional ingredient overlap score S(A, B) in [0.0, 1.0].")
    reverse_overlap_score: float = Field(..., description="Reference coverage score |I_A ∩ I_B| / |I_B| in [0.0, 1.0].")
    total_candidate_ingredients: int = Field(..., description="Count of distinct confirmed candidate ingredients |I_A|.")
    total_reference_ingredients: int = Field(..., description="Count of distinct confirmed reference ingredients |I_B|.")
    common_ingredient_count: int = Field(..., description="Count of common matched ingredients |I_A ∩ I_B|.")
    common_ingredients: List[IngredientMatchItem] = Field(default_factory=list, description="List of confirmed common ingredients.")
    candidate_only_ingredients: List[str] = Field(default_factory=list, description="Ingredients present in candidate only.")
    reference_only_ingredients: List[str] = Field(default_factory=list, description="Ingredients present in reference only.")
    unresolved_ingredients: List[str] = Field(default_factory=list, description="Ingredients that could not be resolved in botanical taxonomy.")
    ambiguous_ingredients: List[str] = Field(default_factory=list, description="Ingredients with multi-species ambiguity.")
    is_provisional: bool = Field(False, description="Whether overlap score is provisional due to ambiguous/unresolved ingredients.")
    provisional_reason: Optional[str] = Field(None, description="Explanation if score is provisional.")


class CandidatePriorArtRecord(BaseModel):
    """A retrieved classical formulation candidate with similarity evaluation and evidence."""

    monograph_id: str = Field(..., description="Canonical monograph identifier.")
    formulation_name_sanskrit: str = Field(..., description="Sanskrit / Devanagari formulation name.")
    formulation_name_english: str = Field(..., description="English transliterated formulation name.")
    dosage_form: str = Field(..., description="Documented classical dosage form.")
    classical_source_treatise: str = Field(..., description="First Schedule DCA 1940 parent treatise reference.")
    pharmacopoeia_monograph_ref: str = Field(..., description="Official PCIM&H pharmacopoeial monograph reference.")
    reference_page: int = Field(..., description="Verified monograph page in pharmacopoeial edition.")
    volume: str = Field(..., description="Pharmacopoeial volume.")
    edition_year: int = Field(..., description="Official publication edition year.")
    primary_similarity_tier: SimilarityTier = Field(..., description="Highest applicable similarity tier.")
    applicable_tiers: List[SimilarityTier] = Field(default_factory=list, description="All applicable similarity tiers.")
    tier_explanations: Dict[str, str] = Field(default_factory=dict, description="Evidentiary rationale for each tier.")
    ingredient_overlap: IngredientOverlapDetail = Field(..., description="Quantitative ingredient overlap analysis.")
    modality_match_evidence: Optional[str] = Field(None, description="Modality comparison evidence.")
    indication_match_evidence: Optional[str] = Field(None, description="Indication comparison evidence.")
    citation: ClassicalCitation = Field(..., description="Canonical pharmacopoeial citation.")
    statutory_context: List[str] = Field(default_factory=list, description="Applicable statutory patent context notes (e.g., Section 3(p), 3(e)).")
    relevance_rank: int = Field(1, description="Deterministic rank among returned candidates.")


class PriorArtMatchResponse(BaseModel):
    """Response payload for prior-art matching."""

    query_status: str = Field(..., description="Status: SUCCESS, SAFE_ABSTENTION, REFUSED_VERDICT_REQUEST, INSUFFICIENT_EVIDENCE.")
    explanation: Optional[str] = Field(None, description="Explanatory message or abstention rationale.")
    candidates: List[CandidatePriorArtRecord] = Field(default_factory=list, description="Retrieved prior-art candidate records.")
    total_candidates_found: int = Field(0, description="Total candidates identified.")
    botanical_ambiguity_warnings: List[AmbiguousBotanicalEntityInfo] = Field(
        default_factory=list,
        description="Botanical ambiguity warnings requiring species clarification.",
    )
    statutory_context_summary: List[str] = Field(
        default_factory=list,
        description="Statutory context provisions (Section 3(p), 3(e), 3(d), IPO Guidelines).",
    )
    evidentiary_limitations: List[str] = Field(
        default_factory=list,
        description="Explicit limitations regarding corpus coverage and unindexed sources.",
    )
    disclaimer: str = Field(..., description="Mandatory non-adjudication and non-patentability legal disclaimer.")
    corpus_limitation_notice: str = Field(..., description="Notice of current classical corpus coverage.")


class PriorArtCompareResponse(BaseModel):
    """Response payload for direct attribute-by-attribute comparison against specified monographs."""

    query_status: str = Field(..., description="Status: SUCCESS, SAFE_ABSTENTION, INSUFFICIENT_EVIDENCE.")
    explanation: Optional[str] = Field(None, description="Explanatory notes.")
    comparisons: List[CandidatePriorArtRecord] = Field(default_factory=list, description="Detailed comparison for each target monograph.")
    botanical_ambiguity_warnings: List[AmbiguousBotanicalEntityInfo] = Field(default_factory=list, description="Ambiguity warnings.")
    evidentiary_limitations: List[str] = Field(default_factory=list, description="Corpus limitations.")
    disclaimer: str = Field(..., description="Mandatory non-adjudication legal disclaimer.")


class PriorArtOverviewResponse(BaseModel):
    """Response payload describing prior-art capability, sources, tiers, and legal boundaries."""

    service_name: str = Field(..., description="Service title.")
    description: str = Field(..., description="High-level description of prior-art research assistant.")
    authority_hierarchy: List[str] = Field(default_factory=list, description="Source authorities (PCIM&H, DCA 1940 First Schedule, BSI).")
    verified_formulation_count: int = Field(..., description="Number of verified formulation monographs currently indexed.")
    supported_comparison_attributes: List[str] = Field(default_factory=list, description="Attributes evaluated during comparison.")
    similarity_tier_definitions: Dict[str, str] = Field(default_factory=dict, description="Formal definitions of the 5 similarity tiers.")
    corpus_limitations: List[str] = Field(default_factory=list, description="Explicit statement of unindexed domains and volumes.")
    statutory_patent_context: Dict[str, str] = Field(default_factory=dict, description="Summary of Section 3(p), 3(e), 3(d) criteria.")
    disclaimer: str = Field(..., description="Mandatory non-adjudication and research-only disclaimer.")

