"""Pydantic data models, enums, and constraint specifications for the Legal Knowledge Graph."""

from datetime import date, datetime
from enum import Enum
import json
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from pydantic import BaseModel, Field, field_validator


# -----------------------------------------------------------------------------
# 1. Ontology Enums
# -----------------------------------------------------------------------------

class NodeType(str, Enum):
    """The 17 approved canonical entity types in the Legal Knowledge Graph."""
    LEGAL_INSTRUMENT = "LEGAL_INSTRUMENT"
    ACT = "ACT"
    SECTION = "SECTION"
    SUBSECTION = "SUBSECTION"
    CLAUSE = "CLAUSE"
    RULE = "RULE"
    SUB_RULE = "SUB_RULE"
    SCHEDULE = "SCHEDULE"
    NOTIFICATION = "NOTIFICATION"
    GOVERNING_BODY = "GOVERNING_BODY"
    FORM = "FORM"
    CLASSICAL_TEXT = "CLASSICAL_TEXT"
    CLASSICAL_CHAPTER = "CLASSICAL_CHAPTER"
    CLASSICAL_VERSE_OR_REFERENCE = "CLASSICAL_VERSE_OR_REFERENCE"
    FORMULATION = "FORMULATION"
    BOTANICAL_ENTITY = "BOTANICAL_ENTITY"
    JURISDICTION = "JURISDICTION"


class RelationshipType(str, Enum):
    """The 18 canonical stored directional relationship types.
    
    Note:
    - EFFECTIVE_FROM is stored as attributes in kg_temporal_validity.
    - AMENDED_BY is queried as the inverse of canonical AMENDS edges.
    """
    HAS_SECTION = "HAS_SECTION"
    HAS_SUBSECTION = "HAS_SUBSECTION"
    HAS_CLAUSE = "HAS_CLAUSE"
    HAS_RULE = "HAS_RULE"
    HAS_SUB_RULE = "HAS_SUB_RULE"
    HAS_SCHEDULE = "HAS_SCHEDULE"
    AMENDS = "AMENDS"
    IMPLEMENTED_BY = "IMPLEMENTED_BY"
    ISSUED_BY = "ISSUED_BY"
    GOVERNED_BY = "GOVERNED_BY"
    ADMINISTERED_BY = "ADMINISTERED_BY"
    PRESCRIBES_FORM = "PRESCRIBES_FORM"
    REFERENCES = "REFERENCES"
    BELONGS_TO_TEXT = "BELONGS_TO_TEXT"
    CONTAINS_FORMULATION = "CONTAINS_FORMULATION"
    CONTAINS_BOTANICAL_ENTITY = "CONTAINS_BOTANICAL_ENTITY"
    APPLIES_IN_JURISDICTION = "APPLIES_IN_JURISDICTION"
    SUPERSEDES = "SUPERSEDES"


class RelationshipCategory(str, Enum):
    """Categorical classification of legal relationships."""
    STATUTORY = "STATUTORY"
    ADMINISTRATIVE = "ADMINISTRATIVE"
    DOCUMENTARY = "DOCUMENTARY"
    CONTEXTUAL = "CONTEXTUAL"


class VerificationStatus(str, Enum):
    """Evidence and review audit status."""
    VERIFIED = "VERIFIED"
    PROVISIONAL_STAGED = "PROVISIONAL_STAGED"
    UNVERIFIED = "UNVERIFIED"
    QUARANTINED = "QUARANTINED"


class TemporalStatus(str, Enum):
    """Lifecycle validity states for statutory provisions."""
    ENACTED = "ENACTED"
    COMMENCED = "COMMENCED"
    ACTIVE = "ACTIVE"
    AMENDED = "AMENDED"
    SUPERSEDED = "SUPERSEDED"
    REPEALED = "REPEALED"
    UNKNOWN = "UNKNOWN"


class TemporalEvaluationResult(str, Enum):
    """Tri-state point-in-time temporal evaluation outcome.
    
    Used by evaluate_temporal_status() to cleanly distinguish:
    - ACTIVE: Affirmative evidence confirms provision was commenced and legally in force.
    - INACTIVE: Affirmative evidence confirms provision was not in force (prior to known commencement, after repeal, after supersession, or after substitution).
    - UNKNOWN: Insufficient, missing, or conflicting evidence (e.g. unknown commencement date, conflicting dates, missing record).
    """
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    UNKNOWN = "UNKNOWN"


# Semantic alias
TemporalEvaluationOutcome = TemporalEvaluationResult


class ConfidenceTier(str, Enum):
    """Qualitative evidence and certainty classification."""
    STATUTORY_CERTAINTY = "STATUTORY_CERTAINTY"
    ADMINISTRATIVE_CERTAINTY = "ADMINISTRATIVE_CERTAINTY"
    DOCUMENTARY_INFERRED = "DOCUMENTARY_INFERRED"


class SubjectType(str, Enum):
    """Subject type for polymorphic provenance records."""
    NODE = "NODE"
    EDGE = "EDGE"


class ExtractionMethod(str, Enum):
    """Provenance origin classification."""
    DETERMINISTIC_PARSED = "DETERMINISTIC_PARSED"
    EXPLICIT_CROSS_REFERENCE = "EXPLICIT_CROSS_REFERENCE"
    HUMAN_AUDITED = "HUMAN_AUDITED"


class JurisdictionCode(str, Enum):
    """Recognized territorial jurisdiction codes."""
    IN = "IN"
    INTL = "INTL"
    WIPO = "WIPO"
    COMPARATIVE = "COMPARATIVE"
    UNKNOWN = "UNKNOWN"


class TraversalDirection(str, Enum):
    """Direction for graph neighborhood queries."""
    OUTGOING = "outgoing"
    INCOMING = "incoming"
    BOTH = "both"


# Virtual inverse query aliases that map to canonical stored relationships
QUERY_RELATIONSHIP_INVERSES: Dict[str, Tuple[RelationshipType, str]] = {
    "AMENDED_BY": (RelationshipType.AMENDS, "incoming"),
    "SECTION_OF": (RelationshipType.HAS_SECTION, "incoming"),
    "RULE_OF": (RelationshipType.HAS_RULE, "incoming"),
    "SUBSECTION_OF": (RelationshipType.HAS_SUBSECTION, "incoming"),
    "CLAUSE_OF": (RelationshipType.HAS_CLAUSE, "incoming"),
    "SUB_RULE_OF": (RelationshipType.HAS_SUB_RULE, "incoming"),
    "SUPERSEDED_BY": (RelationshipType.SUPERSEDES, "incoming"),
    "IMPLEMENTS": (RelationshipType.IMPLEMENTED_BY, "incoming"),
}


# -----------------------------------------------------------------------------
# 2. Domain, Range, and Hierarchical Constraints
# -----------------------------------------------------------------------------

# Hierarchical relationship types that must be strictly acyclic (DAGs)
HIERARCHICAL_RELATIONSHIPS: Set[RelationshipType] = {
    RelationshipType.HAS_SECTION,
    RelationshipType.HAS_SUBSECTION,
    RelationshipType.HAS_CLAUSE,
    RelationshipType.HAS_RULE,
    RelationshipType.HAS_SUB_RULE,
    RelationshipType.HAS_SCHEDULE,
    RelationshipType.BELONGS_TO_TEXT,
    RelationshipType.CONTAINS_FORMULATION,
    RelationshipType.SUPERSEDES,
}

# Domain (source) and Range (target) constraints for each stored relationship type
RELATIONSHIP_DOMAIN_RANGE: Dict[RelationshipType, Dict[str, Set[NodeType]]] = {
    RelationshipType.HAS_SECTION: {
        "sources": {NodeType.ACT, NodeType.LEGAL_INSTRUMENT},
        "targets": {NodeType.SECTION},
    },
    RelationshipType.HAS_SUBSECTION: {
        "sources": {NodeType.SECTION},
        "targets": {NodeType.SUBSECTION},
    },
    RelationshipType.HAS_CLAUSE: {
        "sources": {NodeType.SECTION, NodeType.SUBSECTION},
        "targets": {NodeType.CLAUSE},
    },
    RelationshipType.HAS_RULE: {
        "sources": {NodeType.LEGAL_INSTRUMENT, NodeType.ACT},
        "targets": {NodeType.RULE},
    },
    RelationshipType.HAS_SUB_RULE: {
        "sources": {NodeType.RULE},
        "targets": {NodeType.SUB_RULE},
    },
    RelationshipType.HAS_SCHEDULE: {
        "sources": {NodeType.ACT, NodeType.RULE, NodeType.LEGAL_INSTRUMENT},
        "targets": {NodeType.SCHEDULE},
    },
    RelationshipType.AMENDS: {
        "sources": {NodeType.NOTIFICATION, NodeType.ACT, NodeType.RULE, NodeType.LEGAL_INSTRUMENT},
        "targets": {
            NodeType.SECTION, NodeType.ACT, NodeType.RULE, NodeType.SUBSECTION,
            NodeType.CLAUSE, NodeType.SCHEDULE, NodeType.LEGAL_INSTRUMENT
        },
    },
    RelationshipType.IMPLEMENTED_BY: {
        "sources": {NodeType.ACT, NodeType.SECTION, NodeType.LEGAL_INSTRUMENT},
        "targets": {NodeType.RULE, NodeType.FORM, NodeType.GOVERNING_BODY},
    },
    RelationshipType.ISSUED_BY: {
        "sources": {NodeType.NOTIFICATION, NodeType.FORM, NodeType.RULE, NodeType.LEGAL_INSTRUMENT},
        "targets": {NodeType.GOVERNING_BODY},
    },
    RelationshipType.GOVERNED_BY: {
        "sources": {NodeType.BOTANICAL_ENTITY, NodeType.FORMULATION},
        "targets": {NodeType.ACT, NodeType.RULE, NodeType.SECTION, NodeType.LEGAL_INSTRUMENT},
    },
    RelationshipType.ADMINISTERED_BY: {
        "sources": {NodeType.ACT, NodeType.RULE, NodeType.FORM, NodeType.SECTION, NodeType.LEGAL_INSTRUMENT},
        "targets": {NodeType.GOVERNING_BODY},
    },
    RelationshipType.PRESCRIBES_FORM: {
        "sources": {NodeType.SECTION, NodeType.RULE, NodeType.ACT, NodeType.LEGAL_INSTRUMENT},
        "targets": {NodeType.FORM},
    },
    RelationshipType.REFERENCES: {
        "sources": set(NodeType),
        "targets": set(NodeType),
    },
    RelationshipType.BELONGS_TO_TEXT: {
        "sources": {NodeType.CLASSICAL_CHAPTER, NodeType.CLASSICAL_VERSE_OR_REFERENCE, NodeType.FORMULATION},
        "targets": {NodeType.CLASSICAL_TEXT},
    },
    RelationshipType.CONTAINS_FORMULATION: {
        "sources": {NodeType.CLASSICAL_TEXT, NodeType.CLASSICAL_CHAPTER},
        "targets": {NodeType.FORMULATION},
    },
    RelationshipType.CONTAINS_BOTANICAL_ENTITY: {
        "sources": {NodeType.FORMULATION},
        "targets": {NodeType.BOTANICAL_ENTITY},
    },
    RelationshipType.APPLIES_IN_JURISDICTION: {
        "sources": set(NodeType),
        "targets": {NodeType.JURISDICTION},
    },
    RelationshipType.SUPERSEDES: {
        "sources": {NodeType.RULE, NodeType.NOTIFICATION, NodeType.SECTION, NodeType.ACT, NodeType.LEGAL_INSTRUMENT},
        "targets": {NodeType.RULE, NodeType.NOTIFICATION, NodeType.SECTION, NodeType.ACT, NodeType.LEGAL_INSTRUMENT},
    },
}

DEFAULT_RELATIONSHIP_CATEGORIES: Dict[RelationshipType, RelationshipCategory] = {
    RelationshipType.HAS_SECTION: RelationshipCategory.STATUTORY,
    RelationshipType.HAS_SUBSECTION: RelationshipCategory.STATUTORY,
    RelationshipType.HAS_CLAUSE: RelationshipCategory.STATUTORY,
    RelationshipType.HAS_RULE: RelationshipCategory.STATUTORY,
    RelationshipType.HAS_SUB_RULE: RelationshipCategory.STATUTORY,
    RelationshipType.HAS_SCHEDULE: RelationshipCategory.STATUTORY,
    RelationshipType.AMENDS: RelationshipCategory.STATUTORY,
    RelationshipType.IMPLEMENTED_BY: RelationshipCategory.STATUTORY,
    RelationshipType.ISSUED_BY: RelationshipCategory.ADMINISTRATIVE,
    RelationshipType.GOVERNED_BY: RelationshipCategory.STATUTORY,
    RelationshipType.ADMINISTERED_BY: RelationshipCategory.ADMINISTRATIVE,
    RelationshipType.PRESCRIBES_FORM: RelationshipCategory.STATUTORY,
    RelationshipType.REFERENCES: RelationshipCategory.DOCUMENTARY,
    RelationshipType.BELONGS_TO_TEXT: RelationshipCategory.CONTEXTUAL,
    RelationshipType.CONTAINS_FORMULATION: RelationshipCategory.CONTEXTUAL,
    RelationshipType.CONTAINS_BOTANICAL_ENTITY: RelationshipCategory.CONTEXTUAL,
    RelationshipType.APPLIES_IN_JURISDICTION: RelationshipCategory.STATUTORY,
    RelationshipType.SUPERSEDES: RelationshipCategory.STATUTORY,
}


# -----------------------------------------------------------------------------
# 3. Helper Functions
# -----------------------------------------------------------------------------

ISO_DATE_PATTERN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def validate_iso_date(date_str: Optional[str]) -> Optional[str]:
    """Validate that a string conforms to ISO 8601 YYYY-MM-DD date format."""
    if date_str is None or date_str == "":
        return None
    if not ISO_DATE_PATTERN.match(date_str):
        raise ValueError(f"Date '{date_str}' must be in YYYY-MM-DD ISO format")
    try:
        # Strict calendar date check (catches invalid days e.g. Feb 31)
        datetime.strptime(date_str, "%Y-%m-%d")
    except ValueError as e:
        raise ValueError(f"Date '{date_str}' is not a valid calendar date: {e}")
    return date_str


# -----------------------------------------------------------------------------
# 4. Pydantic Models
# -----------------------------------------------------------------------------

class NodeCreate(BaseModel):
    """Schema for creating a new canonical node in the knowledge graph."""
    id: str = Field(..., description="Unique canonical node ID (e.g. 'sec:in-bda-2002-s3')")
    node_type: NodeType = Field(..., description="Ontology node type")
    canonical_name: str = Field(..., description="Normalized unique entity name")
    display_name: str = Field(..., description="Human-readable title or label")
    jurisdiction: JurisdictionCode = Field(default=JurisdictionCode.IN, description="Territorial sovereign scope")
    attributes: Dict[str, Any] = Field(default_factory=dict, description="Arbitrary typed metadata attributes")

    @field_validator("id", "canonical_name", "display_name")
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Field cannot be empty or whitespace")
        return v.strip()


class NodeUpdate(BaseModel):
    """Schema for updating node properties."""
    canonical_name: Optional[str] = None
    display_name: Optional[str] = None
    jurisdiction: Optional[JurisdictionCode] = None
    attributes: Optional[Dict[str, Any]] = None


class Node(BaseModel):
    """Complete node representation returned from the graph engine."""
    id: str
    node_type: NodeType
    canonical_name: str
    display_name: str
    jurisdiction: JurisdictionCode
    attributes: Dict[str, Any]
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class EdgeCreate(BaseModel):
    """Schema for creating a directed edge between two canonical nodes."""
    id: Optional[str] = Field(default=None, description="Optional stable edge identifier; auto-generated if omitted")
    source_id: str = Field(..., description="Canonical ID of source node")
    target_id: str = Field(..., description="Canonical ID of target node")
    relationship_type: RelationshipType = Field(..., description="Ontology relationship type")
    relationship_category: Optional[RelationshipCategory] = Field(
        default=None,
        description="Category classification; defaults to ontology default if omitted"
    )
    verification_status: VerificationStatus = Field(
        default=VerificationStatus.UNVERIFIED,
        description="Verification audit state"
    )

    @field_validator("source_id", "target_id")
    @classmethod
    def validate_ids(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("Source/Target ID cannot be empty")
        return v.strip()


class EdgeUpdate(BaseModel):
    """Schema for updating edge status or category."""
    relationship_category: Optional[RelationshipCategory] = None
    verification_status: Optional[VerificationStatus] = None


class Edge(BaseModel):
    """Complete edge representation returned from the graph engine."""
    id: str
    source_id: str
    target_id: str
    relationship_type: RelationshipType
    relationship_category: RelationshipCategory
    verification_status: VerificationStatus
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class ProvenanceCreate(BaseModel):
    """Schema for recording documentary provenance evidence."""
    id: Optional[str] = Field(default=None, description="Unique provenance ID; auto-generated if omitted")
    subject_id: str = Field(..., description="Canonical ID of the node or edge being evidenced")
    subject_type: SubjectType = Field(..., description="Whether evidence attaches to a NODE or EDGE")
    corpus_document_id: str = Field(..., description="Document identifier from corpus manifest")
    document_sha256: str = Field(..., description="64-character hex SHA-256 hash of parent document")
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
        default=VerificationStatus.UNVERIFIED,
        description="Audit status of evidence"
    )
    verified_by: str = Field(..., description="Auditor identity or automated parser version")
    confidence_tier: ConfidenceTier = Field(
        default=ConfidenceTier.STATUTORY_CERTAINTY,
        description="Qualitative certainty category"
    )

    @field_validator("document_sha256")
    @classmethod
    def validate_sha256(cls, v: str) -> str:
        v = v.strip().lower()
        if not re.match(r"^[0-9a-f]{64}$", v):
            raise ValueError("document_sha256 must be a 64-character lowercase hexadecimal string")
        return v

    @field_validator("source_page_end")
    @classmethod
    def validate_pages(cls, v: Optional[int], info: Any) -> Optional[int]:
        if v is not None and "source_page_start" in info.data:
            start = info.data["source_page_start"]
            if start is not None and v < start:
                raise ValueError(f"source_page_end ({v}) cannot be less than source_page_start ({start})")
        return v


class Provenance(BaseModel):
    """Complete provenance evidence record."""
    id: str
    subject_id: str
    subject_type: SubjectType
    corpus_document_id: str
    document_sha256: str
    source_chunk_id: str
    source_page_start: Optional[int] = None
    source_page_end: Optional[int] = None
    pinpoint_citation: str
    supporting_text: str
    extraction_method: ExtractionMethod
    verification_status: VerificationStatus
    verified_by: str
    last_verified_at: Optional[datetime] = None
    confidence_tier: ConfidenceTier


class TemporalValidityCreate(BaseModel):
    """Schema for recording temporal validity and lifecycle metadata."""
    id: Optional[str] = Field(default=None, description="Unique record ID; auto-generated if omitted")
    subject_id: str = Field(..., description="Canonical node ID")
    publication_date: Optional[str] = Field(default=None, description="Official Gazette publication date (YYYY-MM-DD)")
    enactment_date: Optional[str] = Field(default=None, description="Legislative passage/assent date (YYYY-MM-DD)")
    commencement_date: Optional[str] = Field(default=None, description="Statutory commencement date (YYYY-MM-DD)")
    effective_from: str = Field(..., description="Mandatory start date for legal validity (YYYY-MM-DD)")
    effective_until: Optional[str] = Field(default=None, description="Date superseded or repealed (YYYY-MM-DD)")
    amendment_date: Optional[str] = Field(default=None, description="Date modified by amendment (YYYY-MM-DD)")
    supersession_date: Optional[str] = Field(default=None, description="Date replaced by successor provision (YYYY-MM-DD)")
    repeal_date: Optional[str] = Field(default=None, description="Date formally repealed (YYYY-MM-DD)")
    temporal_status: TemporalStatus = Field(
        default=TemporalStatus.ACTIVE,
        description="Current legal status"
    )
    version_id: Optional[str] = Field(default=None, description="Version identifier")
    parent_version_id: Optional[str] = Field(default=None, description="Parent version identifier")

    @field_validator(
        "publication_date", "enactment_date", "commencement_date",
        "effective_from", "effective_until", "amendment_date",
        "supersession_date", "repeal_date"
    )
    @classmethod
    def check_iso_dates(cls, v: Optional[str]) -> Optional[str]:
        return validate_iso_date(v)


class TemporalValidity(BaseModel):
    """Complete temporal validity record."""
    id: str
    subject_id: str
    publication_date: Optional[str] = None
    enactment_date: Optional[str] = None
    commencement_date: Optional[str] = None
    effective_from: str
    effective_until: Optional[str] = None
    amendment_date: Optional[str] = None
    supersession_date: Optional[str] = None
    repeal_date: Optional[str] = None
    temporal_status: TemporalStatus
    version_id: Optional[str] = None
    parent_version_id: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class NeighborResult(BaseModel):
    """Result of 1-hop neighbor expansion."""
    node: Node
    edge: Edge
    direction: str  # 'outgoing' or 'incoming'


class PathStep(BaseModel):
    """Individual step in a discovered path."""
    depth: int
    node: Node
    edge: Optional[Edge] = None


class TraversalResult(BaseModel):
    """Comprehensive multi-hop traversal result."""
    start_node_id: str
    max_depth: int
    nodes: Dict[str, Node]
    edges: List[Edge]
    paths: List[List[str]]
