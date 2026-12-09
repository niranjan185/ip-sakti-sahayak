"""Schemas for classical formulary monographs, botanical entity governance, and staging lifecycle.

Adheres strictly to ADR-011 and PHASE4_SOURCE_GOVERNANCE.md:
- PCIM&H primary pharmacopoeial authority and BSI primary botanical taxonomy authority.
- Multi-species ambiguity handling for classical Ayurvedic taxa (e.g. Brahmi, Shankhapushpi).
- Explicit 9-stage staging lifecycle (DISCOVERED -> INDEXED or QUARANTINED/REJECTED).
- Controlled quality audit structures for OCR, tabular parsing, and ingredient composition.
- 5-tier inspectable prior-art similarity taxonomy.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class BotanicalAmbiguityStatus(str, Enum):
    """Classification of botanical identity ambiguity in classical Ayurvedic sources."""
    UNAMBIGUOUS = "UNAMBIGUOUS"
    MULTI_SPECIES_AMBIGUOUS = "MULTI_SPECIES_AMBIGUOUS"
    UNRESOLVED = "UNRESOLVED"


class VerificationStatus(str, Enum):
    """Institutional verification state for botanical and formulary entities."""
    UNVERIFIED = "UNVERIFIED"
    PROVISIONAL = "PROVISIONAL"
    VERIFIED_PCIMH = "VERIFIED_PCIMH"
    VERIFIED_BSI = "VERIFIED_BSI"
    VERIFIED_DUAL = "VERIFIED_DUAL"


class StagingLifecycleStatus(str, Enum):
    """9-stage lifecycle status for pharmacopoeial and classical evidence ingestion."""
    DISCOVERED = "DISCOVERED"
    VERIFIED = "VERIFIED"
    ACQUIRED = "ACQUIRED"
    EXTRACTED = "EXTRACTED"
    QUALITY_REVIEW = "QUALITY_REVIEW"
    APPROVED = "APPROVED"
    INDEXED = "INDEXED"
    QUARANTINED = "QUARANTINED"
    REJECTED = "REJECTED"


class PriorArtSimilarityLevel(str, Enum):
    """5-tier inspectable similarity taxonomy for classical formulation prior-art matching."""
    EXACT_FORMULATION_MATCH = "EXACT_FORMULATION_MATCH"
    INGREDIENT_OVERLAP = "INGREDIENT_OVERLAP"
    SIMILAR_FORMULATION_MODALITY = "SIMILAR_FORMULATION_MODALITY"
    SIMILAR_THERAPEUTIC_INDICATION = "SIMILAR_THERAPEUTIC_INDICATION"
    CONTEXTUAL_PRIOR_ART_RELEVANCE = "CONTEXTUAL_PRIOR_ART_RELEVANCE"


class BotanicalCandidate(BaseModel):
    """A candidate botanical species associated with an ambiguous classical plant name."""
    binomial: str = Field(..., description="Accepted scientific binomial (e.g., 'Bacopa monnieri')")
    authority: Optional[str] = Field(default=None, description="Botanical author citation (e.g., '(L.) Wettst.')")
    family: str = Field(..., description="Botanical family (e.g., 'Plantaginaceae')")
    vernacular_names: List[str] = Field(default_factory=list, description="Common or regional trade names")
    accepted_sources: List[str] = Field(default_factory=list, description="Authoritative reference sources (e.g., ['PCIM&H API Part-I Vol II', 'BSI'])")
    regional_trade_names: Dict[str, str] = Field(default_factory=dict, description="Region-specific identification (e.g., {'Bengal': 'Brahmi', 'Kerala': 'Mandukaparni'})")
    notes: Optional[str] = Field(default=None, description="Taxonomic or pharmacopoeial distinction notes")


class BotanicalEntity(BaseModel):
    """Canonical botanical entity record governing classical Sanskrit to botanical binomial mappings."""
    entity_id: str = Field(..., description="Unique canonical identifier (e.g., 'bot-brahmi')")
    sanskrit_name: str = Field(..., description="Primary classical Sanskrit name (e.g., 'Brahmi')")
    vernacular_name: str = Field(..., description="Common Indian trade or vernacular name (e.g., 'Water Hyssop / Jalbrahmi')")
    accepted_botanical_binomial: Optional[str] = Field(
        default=None,
        description="Accepted scientific binomial if unambiguous; None or primary candidate if multi-species ambiguous"
    )
    botanical_family: Optional[str] = Field(default=None, description="Botanical family name")
    recognized_synonyms: List[str] = Field(default_factory=list, description="Classical Sanskrit synonyms and alternate spellings")
    plant_part: List[str] = Field(default_factory=list, description="Officially recognized plant parts (e.g., ['Panchanga (Whole Plant)'])")
    pcimh_source_ref: Optional[str] = Field(default=None, description="PCIM&H Ayurvedic Pharmacopoeia of India volume and monograph reference")
    bsi_source_ref: Optional[str] = Field(default=None, description="Botanical Survey of India publication or checklist reference")
    confidence_status: str = Field(default="High", description="Taxonomic confidence grade ('High', 'Medium', 'Provisional')")
    ambiguity_status: BotanicalAmbiguityStatus = Field(
        default=BotanicalAmbiguityStatus.UNAMBIGUOUS,
        description="Flag indicating whether this classical name maps to multiple distinct botanical taxa"
    )
    candidate_species: List[BotanicalCandidate] = Field(
        default_factory=list,
        description="List of candidate species when ambiguity_status is MULTI_SPECIES_AMBIGUOUS"
    )
    verification_status: VerificationStatus = Field(
        default=VerificationStatus.VERIFIED_PCIMH,
        description="Institutional verification provenance"
    )
    notes: Optional[str] = Field(default=None, description="Reviewer or taxonomic distinction notes")


class FormulationIngredient(BaseModel):
    """A single ingredient specification within a classical Ayurvedic formulation."""
    ingredient_id: str = Field(..., description="Unique ingredient identifier")
    sanskrit_name: str = Field(..., description="Classical Sanskrit name of the ingredient")
    botanical_entity_id: Optional[str] = Field(default=None, description="Foreign key linking to BotanicalEntity")
    accepted_binomial: Optional[str] = Field(default=None, description="Accepted scientific binomial")
    plant_part: str = Field(..., description="Plant part, mineral state, or animal product used (e.g., 'Phala (Fruit pericarp)', 'Twak (Bark)')")
    quantity_prescribed: str = Field(..., description="Official formulation proportion or metric quantity (e.g., '1 Part', '10 g')")
    quantity_unit: Optional[str] = Field(default=None, description="Unit of measurement (e.g., 'Part', 'g', 'ml', 'Pala', 'Tola')")
    ratio: Optional[float] = Field(default=None, description="Normalized proportional ratio in total recipe (e.g., 0.333 for 1 part of 3)")
    is_optional: bool = Field(default=False, description="Whether ingredient is an optional adjunct (Prakshepa Dravya)")
    notes: Optional[str] = Field(default=None, description="Processing instructions, Bhavana, or substitution notes")


class ClassicalFormulationRecord(BaseModel):
    """Structured record for an authoritative classical Ayurvedic formulation monograph."""
    monograph_id: str = Field(..., description="Canonical monograph identifier (e.g., 'form-trikatu-churna')")
    formulation_name_sanskrit: str = Field(..., description="Primary Sanskrit formulation title (e.g., 'Trikatu Curna')")
    formulation_name_english: str = Field(..., description="English transliteration / trade name (e.g., 'Trikatu Churna')")
    dosage_form: str = Field(..., description="Classical pharmaceutical dosage form (e.g., 'Churna', 'Vati', 'Asava', 'Taila', 'Ghrita')")
    classical_source_treatise: str = Field(
        ...,
        description="Classical First Schedule treatise citation (e.g., 'Sarangadhara Samhita, Madhyamakhanda, Adhyaya 6; First Schedule DCA 1940')"
    )
    pharmacopoeia_monograph_ref: str = Field(
        ...,
        description="Official pharmacopoeial publication reference (e.g., 'API Part-II, Vol. I, Monograph 12; AFI Part-I, 7:1')"
    )
    ingredients: List[FormulationIngredient] = Field(..., description="Complete ingredient bill of materials")
    preparation_method: str = Field(..., description="Official classical preparation and pulverization / decoction method")
    therapeutic_indications: List[str] = Field(default_factory=list, description="Classical indications (Roga Rogadhikara, e.g. ['Agnimandya', 'Kasa'])")
    reference_page: int = Field(..., description="Page number in the reference volume")
    volume: str = Field(..., description="Volume and part (e.g., 'API Part-II, Vol. I')")
    edition_year: int = Field(..., description="Official publication edition year")
    provenance_metadata: Dict[str, Any] = Field(default_factory=dict, description="Document checksums, gazette numbers, and archive paths")
    quality_review_status: StagingLifecycleStatus = Field(
        default=StagingLifecycleStatus.APPROVED,
        description="Staging approval status"
    )
    extraction_date: Optional[str] = Field(default=None, description="Date of digital extraction")
    verifier_notes: Optional[str] = Field(default=None, description="Expert verifier notes or gazette amendment cross-references")


class QualityAuditResult(BaseModel):
    """Quality review audit result for a scanned or extracted pharmacopoeial page/record."""
    document_id: str = Field(..., description="Source document identifier")
    page_number: int = Field(..., description="1-indexed source page number")
    character_confidence: float = Field(..., description="Aggregate OCR or digital character confidence (0.0 to 1.0)")
    table_alignment_passed: bool = Field(..., description="Whether tabular recipe columns and rows align without transposition")
    ingredient_quantities_verified: bool = Field(..., description="Whether all ingredients have verifiable proportions/units")
    classical_citation_verified: bool = Field(..., description="Whether source citation matches First Schedule of Drugs & Cosmetics Act")
    passed_quality_gates: bool = Field(..., description="Overall gate pass decision")
    quarantined: bool = Field(..., description="Whether record is isolated to prevent accidental production indexing")
    quarantine_reasons: List[str] = Field(default_factory=list, description="Detailed failure causes if quarantined")
    auditor: str = Field(default="Automated Quality Gate", description="Auditing component or expert persona")
    audit_timestamp: str = Field(default="", description="ISO timestamp of audit completion")

