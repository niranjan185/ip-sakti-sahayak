"""Pydantic data models for the Legal Knowledge Graph Extraction Pipeline.

Defines schemas for:
- Extracted canonical entity records (nodes)
- Staged candidate relationships (edges)
- Staged temporal validity records
- Collision detection and resolution records
- Unresolved candidates
- Extraction validation summary
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field, field_validator
import re

from backend.app.services.graph.models import (
    ConfidenceTier,
    ExtractionMethod,
    JurisdictionCode,
    NodeType,
    RelationshipCategory,
    RelationshipType,
    SubjectType,
    TemporalEvaluationResult,
    VerificationStatus,
    validate_iso_date,
)


class ExtractionProvenance(BaseModel):
    """Detailed provenance metadata attached to extracted entities and relationships."""
    subject_id: str = Field(..., description="Canonical ID of the entity or candidate edge")
    subject_type: SubjectType = Field(..., description="Whether evidence attaches to a NODE or EDGE")
    corpus_document_id: str = Field(..., description="Document identifier from corpus manifest")
    document_sha256: str = Field(..., description="64-character lowercase hexadecimal SHA-256 hash")
    source_chunk_id: str = Field(..., description="Structural chunk ID where evidence was located")
    source_page_start: Optional[int] = Field(default=None, description="Starting page in document")
    source_page_end: Optional[int] = Field(default=None, description="Ending page in document")
    pinpoint_citation: str = Field(..., description="Specific statutory or pharmacopoeial pinpoint citation")
    supporting_text: str = Field(..., description="Verbatim textual evidence or excerpt")
    extraction_method: ExtractionMethod = Field(
        default=ExtractionMethod.DETERMINISTIC_PARSED,
        description="Method of discovery"
    )
    verification_status: VerificationStatus = Field(
        default=VerificationStatus.PROVISIONAL_STAGED,
        description="Audit status of evidence"
    )
    verified_by: str = Field(default="deterministic_extractor_v1", description="Auditor identity or extractor version")
    confidence_tier: ConfidenceTier = Field(
        default=ConfidenceTier.STATUTORY_CERTAINTY,
        description="Qualitative certainty category"
    )

    @field_validator("document_sha256")
    @classmethod
    def validate_sha256(cls, v: str) -> str:
        v = v.strip().lower()
        if not re.match(r"^[0-9a-f]{64}$", v):
            raise ValueError(f"document_sha256 must be a 64-character lowercase hex string, got: {v}")
        return v

    @field_validator("source_page_end")
    @classmethod
    def validate_pages(cls, v: Optional[int], info: Any) -> Optional[int]:
        if v is not None and "source_page_start" in info.data:
            start = info.data["source_page_start"]
            if start is not None and v < start:
                raise ValueError(f"source_page_end ({v}) cannot be less than source_page_start ({start})")
        return v


class ExtractedEntity(BaseModel):
    """Canonical legal or formulary entity extracted from source material."""
    canonical_id: str = Field(..., description="Unique canonical node ID (e.g. 'sec:in-patents-1970-s3')")
    node_type: NodeType = Field(..., description="Ontology node type")
    canonical_name: str = Field(..., description="Normalized unique entity name")
    display_name: str = Field(..., description="Human-readable title or label")
    jurisdiction: JurisdictionCode = Field(default=JurisdictionCode.IN, description="Territorial sovereign scope")
    attributes: Dict[str, Any] = Field(default_factory=dict, description="Arbitrary typed metadata attributes")
    source_chunk_ids: List[str] = Field(default_factory=list, description="IDs of all supporting chunks")
    document_ids: List[str] = Field(default_factory=list, description="IDs of documents where entity appears")
    provenance: List[ExtractionProvenance] = Field(default_factory=list, description="Attached provenance records")

    @field_validator("canonical_id", "canonical_name", "display_name")
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Field cannot be empty or whitespace")
        return v.strip()


class RelationshipCandidate(BaseModel):
    """Candidate directed relationship staged for review before graph ingestion."""
    candidate_id: str = Field(..., description="Stable deterministic candidate edge ID")
    source_id: str = Field(..., description="Canonical ID of source node")
    source_type: NodeType = Field(..., description="Ontology node type of source")
    target_id: str = Field(..., description="Canonical ID of target node")
    target_type: NodeType = Field(..., description="Ontology node type of target")
    relationship_type: RelationshipType = Field(..., description="Ontology relationship type")
    relationship_category: RelationshipCategory = Field(..., description="Categorical classification")
    is_directional: bool = Field(default=True, description="Always directed in ontology")
    confidence_tier: ConfidenceTier = Field(
        default=ConfidenceTier.STATUTORY_CERTAINTY,
        description="Confidence tier"
    )
    confidence_score: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence score")
    supporting_text: str = Field(..., description="Verbatim textual evidence or excerpt")
    pinpoint_citation: str = Field(..., description="Pinpoint citation where relationship was discovered")
    verification_status: VerificationStatus = Field(
        default=VerificationStatus.PROVISIONAL_STAGED,
        description="Audit status of candidate"
    )
    provenance: List[ExtractionProvenance] = Field(default_factory=list, description="Documentary provenance records")
    notes: Optional[str] = Field(default=None, description="Extractor notes or ambiguity details")

    @field_validator("candidate_id", "source_id", "target_id")
    @classmethod
    def validate_ids(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("ID cannot be empty")
        return v.strip()


class TemporalCandidate(BaseModel):
    """Candidate temporal validity record staged for review."""
    subject_id: str = Field(..., description="Canonical ID of node")
    subject_type: SubjectType = Field(default=SubjectType.NODE, description="Subject type")
    enactment_date: Optional[str] = Field(default=None, description="Enactment date (YYYY-MM-DD)")
    publication_date: Optional[str] = Field(default=None, description="Official Gazette publication date (YYYY-MM-DD)")
    commencement_date: Optional[str] = Field(default=None, description="Statutory commencement date (YYYY-MM-DD)")
    effective_from: Optional[str] = Field(default=None, description="In-force from date (YYYY-MM-DD)")
    effective_until: Optional[str] = Field(default=None, description="Superseded/repealed date (YYYY-MM-DD)")
    amendment_date: Optional[str] = Field(default=None, description="Latest amendment date (YYYY-MM-DD)")
    repeal_date: Optional[str] = Field(default=None, description="Express repeal date (YYYY-MM-DD)")
    supersession_date: Optional[str] = Field(default=None, description="Express supersession date (YYYY-MM-DD)")
    temporal_status: TemporalEvaluationResult = Field(
        default=TemporalEvaluationResult.UNKNOWN,
        description="Tri-state outcome: ACTIVE, INACTIVE, UNKNOWN"
    )
    version_id: Optional[str] = Field(default=None, description="Version identifier")
    parent_version_id: Optional[str] = Field(default=None, description="Parent version identifier")
    status_rationale: str = Field(..., description="Documentary rationale for assigned temporal status")
    source_chunk_id: Optional[str] = Field(default=None, description="Primary source chunk providing evidence")

    @field_validator(
        "enactment_date", "publication_date", "commencement_date",
        "effective_from", "effective_until", "amendment_date",
        "repeal_date", "supersession_date"
    )
    @classmethod
    def check_iso_dates(cls, v: Optional[str]) -> Optional[str]:
        return validate_iso_date(v)


class CollisionRecord(BaseModel):
    """Record of a detected collision, duplicate resolution, or cross-instrument disambiguation."""
    canonical_id: str = Field(..., description="Target canonical entity ID")
    node_type: NodeType = Field(..., description="Ontology node type")
    collision_type: str = Field(..., description="Classification (MERGE_SAME_PROVISION, CROSS_ACT_DISAMBIGUATION, METADATA_CONFLICT)")
    existing_entity_summary: Dict[str, Any] = Field(..., description="Summary of existing entity record")
    incoming_candidate_summary: Dict[str, Any] = Field(..., description="Summary of incoming candidate")
    resolution_action: str = Field(..., description="Action taken (MERGED_PROVENANCE, KEPT_DISTINCT, QUARANTINED)")


class UnresolvedCandidate(BaseModel):
    """Candidate reference or relationship that could not be deterministically resolved."""
    candidate_id: str = Field(..., description="Stable candidate identifier")
    candidate_type: str = Field(..., description="Type (RELATIONSHIP_UNRESOLVED, ENTITY_AMBIGUOUS, TARGET_NOT_FOUND)")
    source_id: Optional[str] = Field(default=None, description="Source entity ID if known")
    target_mention: str = Field(..., description="Raw target entity mention or citation in text")
    source_chunk_id: str = Field(..., description="Chunk ID where mention was found")
    failure_reason: str = Field(..., description="Why candidate could not be verified/resolved")
    raw_text: str = Field(..., description="Contextual excerpt containing candidate mention")


class ExtractionSummary(BaseModel):
    """Execution summary and metrics report for an extraction run."""
    extraction_timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat() + "Z")
    extractor_version: str = Field(default="5.2.0")
    total_chunks_processed: int = Field(default=0)
    total_monographs_processed: int = Field(default=0)
    total_botanicals_processed: int = Field(default=0)
    total_entities_extracted: int = Field(default=0)
    entities_by_node_type: Dict[str, int] = Field(default_factory=dict)
    total_relationship_candidates: int = Field(default=0)
    relationships_by_type: Dict[str, int] = Field(default_factory=dict)
    relationships_by_category: Dict[str, int] = Field(default_factory=dict)
    total_temporal_candidates: int = Field(default=0)
    temporal_by_status: Dict[str, int] = Field(default_factory=dict)
    total_collisions_handled: int = Field(default=0)
    total_unresolved_candidates: int = Field(default=0)
    ambiguous_botanicals_count: int = Field(default=0)
    missing_provenance_count: int = Field(default=0)
    invalid_references_count: int = Field(default=0)
    execution_time_seconds: float = Field(default=0.0)
    production_db_written: bool = Field(default=False, description="Strictly False in Task 5.2")
    manifest_documents_count: int = Field(default=0)
