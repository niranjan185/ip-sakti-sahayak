"""Typed Pydantic schemas for Indic Language Understanding, Normalization, and Protected Glossaries.

Phase 7 — Task 7.1: Multilingual Indic Subsystem Contract.
Adheres to ADR-011 (Ambiguity Preservation), ADR-009 (Citation Integrity), and ADR-015.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import JurisdictionMode, LEGAL_DISCLAIMER
from backend.app.schemas.query import Citation


class LanguageCode(str, Enum):
    """Supported ISO-639-1 language codes and fallback indicators."""
    ENGLISH = "en"
    HINDI = "hi"
    TELUGU = "te"
    TAMIL = "ta"
    KANNADA = "kn"
    MALAYALAM = "ml"
    UNKNOWN = "unknown"
    UNSUPPORTED = "unsupported"


class ScriptType(str, Enum):
    """Recognized Indic and auxiliary Unicode script blocks."""
    LATIN = "Latin"
    DEVANAGARI = "Devanagari"
    TELUGU = "Telugu"
    TAMIL = "Tamil"
    KANNADA = "Kannada"
    MALAYALAM = "Malayalam"
    OTHER = "Other"


class GlossaryCategory(str, Enum):
    """10 Canonical categories of protected terms specified in Phase 7.1."""
    STATUTORY_TERMINOLOGY = "statutory_terminology"
    LEGAL_REFERENCES = "legal_references"
    INDIAN_ACTS_RULES = "indian_acts_rules"
    INTERNATIONAL_TREATIES = "international_treaties"
    AYURVEDA_TERMINOLOGY = "ayurveda_terminology"
    CLASSICAL_FORMULATIONS = "classical_formulations"
    BOTANICAL_COMMON_NAMES = "botanical_common_names"
    BOTANICAL_SCIENTIFIC_NAMES = "botanical_scientific_names"
    SANSKRIT_IAST_TERMINOLOGY = "sanskrit_iast_terminology"
    TRANSLITERATIONS_VARIANTS = "transliterations_variants"


class LegalProvisionKind(str, Enum):
    """Structural statutory classification of legal references."""
    SECTION = "section"
    SUBSECTION = "subsection"
    CLAUSE = "clause"
    RULE = "rule"
    SUB_RULE = "sub_rule"
    ARTICLE = "article"
    CHAPTER = "chapter"
    SCHEDULE = "schedule"
    OTHER = "other"


class LegalReferenceCandidate(BaseModel):
    """Extracted structural legal reference candidate."""
    surface_text: str = Field(..., description="Exact raw text span extracted from user query")
    canonical_reference: str = Field(..., description="Standardized English statutory pinpoint (e.g. 'Section 3(p)', 'Rule 158B')")
    provision_kind: LegalProvisionKind = Field(..., description="Classification of the legal provision")
    primary_number: str = Field(..., description="Primary section/rule/article number (e.g. '3', '158', '27')")
    sub_pinpoint: Optional[str] = Field(default=None, description="Sub-clause or paragraph bracket (e.g. 'p', '1', '2A')")
    instrument_hint: Optional[str] = Field(default=None, description="Inferred statutory instrument if evidence exists in query")
    is_verified_format: bool = Field(default=True, description="Whether format adheres to canonical statutory citation structure")
    is_ambiguous: bool = Field(default=False, description="Flagged if reference lacks number or is structurally incomplete")
    notes: Optional[str] = Field(default=None, description="Audit rationale or ambiguity warning")


class BotanicalCandidateInfo(BaseModel):
    """Candidate species metadata for multi-species ambiguous botanical taxa."""
    binomial: str = Field(..., description="Accepted scientific binomial (e.g. 'Bacopa monnieri')")
    authority: Optional[str] = Field(default=None, description="Botanical taxonomy authority")
    family: Optional[str] = Field(default=None, description="Plant family")
    vernacular_names: List[str] = Field(default_factory=list, description="Regional common names")


class BotanicalEntityMatch(BaseModel):
    """Botanical entity recognized in query, adhering to ADR-011 multi-species ambiguity."""
    surface_term: str = Field(..., description="Exact term appearing in the user query")
    entity_id: str = Field(..., description="Canonical taxonomy ID (e.g. 'bot-brahmi', 'bot-ashwagandha')")
    sanskrit_name: str = Field(..., description="Canonical Sanskrit name")
    vernacular_name: str = Field(..., description="Standard pharmacopoeial English/common name")
    accepted_binomial: Optional[str] = Field(default=None, description="Singular accepted binomial; null if multi-species ambiguous")
    is_ambiguous: bool = Field(default=False, description="True if classical taxon maps to multiple distinct species")
    ambiguity_status: str = Field(..., description="UNAMBIGUOUS, MULTI_SPECIES_AMBIGUOUS, or UNRESOLVED")
    candidate_species: List[BotanicalCandidateInfo] = Field(default_factory=list, description="Candidate taxa if ambiguous")
    clarification_prompt: Optional[str] = Field(default=None, description="Clarification message prompted when ambiguous")


class ProtectedTermMatch(BaseModel):
    """Protected legal or Ayurvedic term identified from the immutable glossary."""
    surface_term: str = Field(..., description="Exact term matched in the user query")
    canonical_term: str = Field(..., description="Standardized canonical equivalent")
    category: GlossaryCategory = Field(..., description="Glossary category (A through J)")
    language: LanguageCode = Field(..., description="Language in which the term was recognized")
    jurisdiction: Optional[str] = Field(default=None, description="Applicable jurisdiction (INDIA or INTERNATIONAL)")
    source_reference: Optional[str] = Field(default=None, description="Authoritative statutory or pharmacopoeial citation")


class LanguageUnderstandingResult(BaseModel):
    """Typed master result returned by the Indic Language Understanding Subsystem."""
    original_query: str = Field(..., description="Unaltered raw user input string preserving audit provenance")
    normalized_query: str = Field(..., description="Safely normalized query string (Unicode NFC, whitespace, safe punctuation)")
    normalized_retrieval_query: Optional[str] = Field(default=None, description="Decomposed normalized Indic query representation for retrieval without mutating original_query")
    detected_language: LanguageCode = Field(..., description="Identified primary language code")
    language_confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score of language identification")
    language_override: Optional[LanguageCode] = Field(default=None, description="User-specified language override if provided")
    detected_scripts: List[str] = Field(default_factory=list, description="All script blocks identified in the query")
    primary_script: str = Field(..., description="Dominant script detected")
    mixed_language: bool = Field(default=False, description="True if query contains multiple scripts or code-mixing")
    legal_references: List[LegalReferenceCandidate] = Field(default_factory=list, description="Extracted statutory/treaty references")
    botanical_entities: List[BotanicalEntityMatch] = Field(default_factory=list, description="Recognized botanical taxa")
    protected_terms: List[ProtectedTermMatch] = Field(default_factory=list, description="Matched protected glossary terms")
    unresolved_terms: List[str] = Field(default_factory=list, description="Ambiguous or incomplete terms requiring review")
    normalization_warnings: List[str] = Field(default_factory=list, description="Safety warnings encountered during processing")
    glossary_version: str = Field(default="1.0.0", description="Active version of the protected legal glossary")


class ProjectedAnchorKind(str, Enum):
    """Classification of cross-lingual retrieval anchors appended by BilingualQueryProjector."""
    STATUTORY_SECTION = "statutory_section"
    STATUTORY_RULE = "statutory_rule"
    INTERNATIONAL_ARTICLE = "international_article"
    SCHEDULE = "schedule"
    STATUTORY_ACT = "statutory_act"
    INTERNATIONAL_TREATY = "international_treaty"
    BOTANICAL_BINOMIAL = "botanical_binomial"
    PROTECTED_LEGAL_TERM = "protected_legal_term"
    OTHER = "other"


class ProjectedAnchor(BaseModel):
    """Canonical English anchor term derived from verified glossary or reference extraction."""
    anchor_text: str = Field(..., description="Canonical English text anchor (e.g. 'Section 3(p)', 'The Patents Act, 1970')")
    kind: ProjectedAnchorKind = Field(..., description="Classification of the projected anchor")
    source_surface: str = Field(..., description="Original surface token from query that prompted this anchor")
    provenance: str = Field(..., description="Source glossary category, statutory extractor, or botanical taxonomy rule")
    is_ambiguous: bool = Field(default=False, description="Whether the underlying mapping had multi-species or statutory ambiguity")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence of anchor projection")


class BilingualProjectionResult(BaseModel):
    """Dual-representation query projection produced by BilingualQueryProjector."""
    original_query: str = Field(..., description="Exact unaltered raw user query preserving provenance")
    normalized_query: str = Field(..., description="Safely normalized query string")
    normalized_retrieval_query: Optional[str] = Field(default=None, description="Decomposed normalized Indic query representation for retrieval without mutating original_query")
    projected_query: str = Field(..., description="Bilingual query incorporating verified canonical English anchors")
    source_language: LanguageCode = Field(..., description="Detected or overridden query language")
    target_retrieval_language: LanguageCode = Field(default=LanguageCode.ENGLISH, description="Corpus language (English)")
    anchors: List[ProjectedAnchor] = Field(default_factory=list, description="All verified anchors included in projection")
    contributing_glossary_ids: List[str] = Field(default_factory=list, description="Identifiers of glossary entries utilized")
    warnings: List[str] = Field(default_factory=list, description="Ambiguity warnings and safety diagnostics")
    has_projection: bool = Field(default=False, description="True if any canonical anchors were appended")
    projection_notes: Optional[str] = Field(default=None, description="Diagnostic notes detailing projection logic")


class CrossLingualRetrievalStrategy(str, Enum):
    """Retrieval strategies evaluated for cross-lingual Indic legal search."""
    ORIGINAL_ONLY = "original_only"          # Strategy A: Baseline using only original query embedding
    PROJECTED_ONLY = "projected_only"        # Strategy B: Using only projected query embedding
    DUAL_POOL_MERGED = "dual_pool_merged"    # Strategy C: Merged candidates from original and projected pools
    DUAL_POOL_RERANKED = "dual_pool_reranked"  # Strategy D: Dual-pool merged + Authority-Aware Reranker (Production)


class RetrievalStrategyComparison(BaseModel):
    """Performance evaluation record comparing retrieval strategies."""
    strategy: CrossLingualRetrievalStrategy
    query_id: str
    query_language: LanguageCode
    recall_at_1: float
    recall_at_5: float
    mrr: float
    statutory_target_found: bool
    top_1_chunk_id: Optional[str] = None
    retrieval_latency_ms: float
    notes: Optional[str] = None


# =========================================================================
# Phase 7 — Task 7.3: Multilingual Synthesis, Claims & Contradiction Schemas
# =========================================================================

class MultilingualClaimVerificationStatus(str, Enum):
    """Rigorous structured verification status for multilingual legal claims."""
    SUPPORTED = "supported"                     # Fully entailed by retrieved evidence & verified citation
    PARTIALLY_SUPPORTED = "partially_supported" # Supported in principle, but condition or exception omitted
    UNSUPPORTED = "unsupported"                 # Lacks positive evidentiary grounding in retrieved chunks
    CONTRADICTED = "contradicted"               # Directly conflicts with statutory text or established exclusions
    AMBIGUOUS = "ambiguous"                     # Lacks statutory pinpoint or involves unclarified botanical ambiguity
    TEMPORALLY_UNCERTAIN = "temporally_uncertain" # Relies on amended or unverified temporal provision status


class ContradictionCategory(str, Enum):
    """Classification of cross-lingual legal contradictions."""
    DIRECT_CONTRADICTION = "direct_contradiction"          # Directly opposing legal assertions (e.g. TK is/isn't patentable)
    JURISDICTION_MISMATCH = "jurisdiction_mismatch"        # Applying international treaty as self-executing domestic law
    TEMPORAL_CONFLICT = "temporal_conflict"                # Presenting pre-amendment text as currently in-force
    CONDITIONAL_MISMATCH = "conditional_mismatch"          # Omitting mandatory prerequisite (e.g. NBA prior approval)
    BOTANICAL_CONFLICT = "botanical_conflict"              # Taxon collapse violating ADR-011 multi-species ambiguity
    ABS_APPLICABILITY_CONFLICT = "abs_applicability_conflict" # Misattributing commercial utilization / research exemption
    AUTHORITY_MISALLOCATION = "authority_misallocation"    # Confusing Controller General vs NBA institutional powers


class MultilingualClaim(BaseModel):
    """Structured atomic legal claim extracted from multilingual draft or synthesized response."""
    claim_id: str = Field(..., description="Unique deterministic identifier for the extracted claim")
    original_text: str = Field(..., description="Exact unaltered surface statement in the source language")
    normalized_claim: str = Field(..., description="Standardized English representation of the proposition")
    source_language: LanguageCode = Field(..., description="Language in which the claim was asserted")
    canonical_legal_concepts: List[str] = Field(default_factory=list, description="Canonical identifiers of concepts (e.g. 'traditional_knowledge_exclusion')")
    jurisdiction: JurisdictionMode = Field(default=JurisdictionMode.INDIA, description="Active jurisdictional regime")
    legal_instrument: Optional[str] = Field(default=None, description="Inferred or cited statutory instrument")
    legal_reference: Optional[str] = Field(default=None, description="Statutory pinpoint (e.g. 'Section 3(p)')")
    conditions: List[str] = Field(default_factory=list, description="Applicable statutory conditions or qualifications")
    exceptions: List[str] = Field(default_factory=list, description="Applicable exceptions, exemptions or carve-outs")
    temporal_scope: Optional[str] = Field(default="ACTIVE", description="ACTIVE, INACTIVE, or UNKNOWN")
    evidence_ids: List[str] = Field(default_factory=list, description="Referenced chunk IDs or citation tags")
    verification_status: MultilingualClaimVerificationStatus = Field(default=MultilingualClaimVerificationStatus.UNSUPPORTED)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Verification confidence score")
    uncertainty_reasons: List[str] = Field(default_factory=list, description="Reasons for partial support, ambiguity, or abstention")


class MultilingualContradiction(BaseModel):
    """Record of a detected contradiction across claims, evidence, or languages."""
    contradiction_id: str = Field(..., description="Unique contradiction identifier")
    claim_a_id: str = Field(..., description="Identifier of the first conflicting claim")
    claim_b_id: str = Field(..., description="Identifier of the second conflicting claim")
    claim_a_text: str = Field(..., description="Surface text of claim A")
    claim_b_text: str = Field(..., description="Surface text of claim B")
    canonical_concept: str = Field(..., description="Underlying shared legal concept where conflict occurs")
    category: ContradictionCategory = Field(..., description="Typology of contradiction")
    evidence_involved: List[str] = Field(default_factory=list, description="Chunk IDs related to the dispute")
    explanation: str = Field(..., description="Transparent audit explanation of why assertions conflict")
    is_direct_conflict: bool = Field(default=True, description="True if mutual logical contradiction exists")
    resolution_status: str = Field(default="UNRESOLVED", description="UNRESOLVED, RESOLVED_VIA_AUTHORITY, or DIFFERENTIATED")
    resolution_rationale: Optional[str] = Field(default=None, description="Hierarchy rationale if resolved")


class ClaimVerificationSummary(BaseModel):
    """Aggregate audit summary of claim verification results for an answer."""
    total_claims: int = Field(default=0)
    supported_claims: int = Field(default=0)
    partially_supported_claims: int = Field(default=0)
    unsupported_claims: int = Field(default=0)
    contradicted_claims: int = Field(default=0)
    ambiguous_claims: int = Field(default=0)
    temporally_uncertain_claims: int = Field(default=0)
    is_admissible: bool = Field(default=True, description="False if contradicted or predominantly unsupported")
    notes: Optional[str] = Field(default=None)


class MultilingualSynthesisMode(str, Enum):
    """Operating mode employed to produce the multilingual legal synthesis."""
    DETERMINISTIC = "deterministic"   # Verified deterministic language-specific legal template (Default)
    LLM_ENHANCED = "llm_enhanced"     # Validated LLM generation through strict claim verification gate
    FALLBACK = "fallback"             # Safe statutory fallback with explicit limitation disclosure


class MultilingualSynthesisResult(BaseModel):
    """Master structured result returned by MultilingualAnswerSynthesisService."""
    answer_text: str = Field(..., description="Final grounded multilingual response text")
    original_query: str = Field(..., description="Original user query text")
    query_language: LanguageCode = Field(..., description="Language detected or provided for query")
    response_language: LanguageCode = Field(..., description="Target language of synthesized explanation")
    source_language: LanguageCode = Field(default=LanguageCode.ENGLISH, description="Language of primary legal sources (English)")
    explanation_language: LanguageCode = Field(..., description="Language of explanatory synthesis")
    synthesis_mode: MultilingualSynthesisMode = Field(default=MultilingualSynthesisMode.DETERMINISTIC)
    claims: List[MultilingualClaim] = Field(default_factory=list, description="Discrete extracted legal claims")
    claim_verification_summary: ClaimVerificationSummary = Field(default_factory=ClaimVerificationSummary)
    contradictions: List[MultilingualContradiction] = Field(default_factory=list, description="Any detected contradictions")
    citations: List[Citation] = Field(default_factory=list, description="Verified statutory citations")
    temporal_status: Optional[str] = Field(default=None, description="Temporal validity summary (ACTIVE / INACTIVE / UNKNOWN)")
    botanical_ambiguity_present: bool = Field(default=False, description="True if ADR-011 multi-species botanical taxon present")
    botanical_candidate_taxa: List[str] = Field(default_factory=list, description="Candidate botanical species preserving ambiguity")
    is_abstention: bool = Field(default=False, description="True if system safely abstained")
    abstention_reason: Optional[str] = Field(default=None, description="Explanatory justification if abstained")
    disclaimer: str = Field(default=LEGAL_DISCLAIMER, description="Mandatory statutory disclaimer in target language or canonical English")
    glossary_version: str = Field(default="1.0.0", description="Protected glossary version applied")


