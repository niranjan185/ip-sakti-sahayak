"""Data models and enums for Hybrid Graph-RAG Retrieval and Entity Linking."""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import Jurisdiction, JurisdictionMode, LEGAL_DISCLAIMER
from backend.app.services.graph.models import (
    Edge,
    JurisdictionCode,
    Node,
    NodeType,
    Provenance,
    RelationshipCategory,
    RelationshipType,
    TemporalEvaluationResult,
    VerificationStatus,
)


class ResolutionStatus(str, Enum):
    """Status of entity resolution for a query or chunk mention."""
    EXACT = "EXACT"          # Direct canonical ID or official name match
    RESOLVED = "RESOLVED"    # Disambiguated via alias or parent instrument context
    AMBIGUOUS = "AMBIGUOUS"  # Multiple viable candidates (provision without context or multi-species)
    UNRESOLVED = "UNRESOLVED"# Mention detected but could not be mapped to canonical graph entity


class MatchingMethod(str, Enum):
    """Method utilized to identify and resolve an entity."""
    CANONICAL_ID = "CANONICAL_ID"
    OFFICIAL_NAME = "OFFICIAL_NAME"
    REGISTERED_ALIAS = "REGISTERED_ALIAS"
    STRUCTURED_PROVISION = "STRUCTURED_PROVISION"
    BOTANICAL_TAXONOMY = "BOTANICAL_TAXONOMY"
    PROVENANCE_LOOKUP = "PROVENANCE_LOOKUP"
    NORMALIZED_TEXT = "NORMALIZED_TEXT"


class AmbiguityType(str, Enum):
    """Classification of ambiguity when an entity cannot be uniquely resolved."""
    CROSS_INSTRUMENT_PROVISION = "CROSS_INSTRUMENT_PROVISION"  # e.g., 'Section 3' in Patents vs BDA vs DCA
    BOTANICAL_MULTI_SPECIES = "BOTANICAL_MULTI_SPECIES"        # e.g., Brahmi -> Bacopa monnieri vs Centella asiatica
    NONE = "NONE"


class LinkedEntity(BaseModel):
    """A legal or scientific entity identified in a query or chunk."""
    canonical_id: Optional[str] = Field(default=None, description="Resolved canonical graph node ID")
    node_type: Optional[NodeType] = Field(default=None, description="Ontology node type")
    canonical_name: Optional[str] = Field(default=None, description="Canonical normalized name")
    display_name: Optional[str] = Field(default=None, description="Human-readable title or label")
    query_mention: str = Field(..., description="Original raw text mention")
    matching_method: MatchingMethod = Field(..., description="Method used to resolve entity")
    resolution_status: ResolutionStatus = Field(..., description="Resolution outcome")
    ambiguity_type: AmbiguityType = Field(default=AmbiguityType.NONE, description="Type of ambiguity if any")
    candidate_ids: List[str] = Field(default_factory=list, description="Candidate canonical IDs when ambiguous")
    candidate_details: List[Dict[str, Any]] = Field(default_factory=list, description="Candidate details when ambiguous")
    confidence_score: Optional[float] = Field(default=None, description="Scoring confidence (0.0 to 1.0)")
    supporting_evidence: Optional[str] = Field(default=None, description="Verbatim textual evidence for match")
    jurisdiction: Optional[JurisdictionCode] = Field(default=None, description="Entity jurisdiction code")


class EntityLinkingResult(BaseModel):
    """Full entity linking report for a query or document."""
    query: str
    linked_entities: List[LinkedEntity] = Field(default_factory=list)
    ambiguous_entities: List[LinkedEntity] = Field(default_factory=list)
    unresolved_mentions: List[str] = Field(default_factory=list)


class QueryIntent(str, Enum):
    """Categorized intent of the user's legal inquiry."""
    GENERAL_LEGAL_QUERY = "GENERAL_LEGAL_QUERY"
    AMENDMENT_INQUIRY = "AMENDMENT_INQUIRY"
    ADMINISTRATIVE_GOVERNANCE = "ADMINISTRATIVE_GOVERNANCE"
    FORMULATION_LINEAGE = "FORMULATION_LINEAGE"
    BOTANICAL_REGULATORY = "BOTANICAL_REGULATORY"
    CROSS_JURISDICTION_COMPARISON = "CROSS_JURISDICTION_COMPARISON"
    HISTORICAL_STATUS = "HISTORICAL_STATUS"


class AnalyzedQuery(BaseModel):
    """Analysis of query semantics, intent, constraints, and scope."""
    original_query: str
    clean_query: str
    jurisdiction_mode: JurisdictionMode
    primary_intent: QueryIntent
    as_of_date: Optional[str] = Field(default=None, description="Extracted ISO YYYY-MM-DD date if temporal query")
    has_explicit_temporal_constraint: bool = False
    temporal_expressions: List[str] = Field(default_factory=list)
    instrument_mentions: List[str] = Field(default_factory=list)
    provision_mentions: List[str] = Field(default_factory=list)
    botanical_mentions: List[str] = Field(default_factory=list)
    formulation_mentions: List[str] = Field(default_factory=list)


class RetrievalOrigin(str, Enum):
    """Origin of a retrieved evidence candidate."""
    VECTOR = "VECTOR"
    GRAPH = "GRAPH"
    BOTH = "BOTH"


class GraphRetrievedRelationship(BaseModel):
    """A structured relationship retrieved from the knowledge graph."""
    source_id: str
    target_id: str
    relationship_type: RelationshipType
    relationship_category: RelationshipCategory
    depth: int = Field(..., ge=1, le=2, description="Traversal hop depth (strictly 1 or 2)")
    path: List[str] = Field(default_factory=list, description="Ordered canonical node IDs along path")
    source_node: Node
    target_node: Node
    document_id: Optional[str] = None
    source_chunk_id: Optional[str] = None
    document_sha256: Optional[str] = None
    pinpoint_citation: Optional[str] = None
    supporting_text: Optional[str] = None
    jurisdiction: JurisdictionCode
    temporal_status: Optional[TemporalEvaluationResult] = None
    verification_status: VerificationStatus


class HybridCandidate(BaseModel):
    """Unified evidence candidate fusing dense semantic chunks and structured graph paths."""
    chunk_id: str = Field(..., description="Unique source chunk ID")
    document_id: str = Field(..., description="Parent corpus document ID")
    document_title: str = Field(..., description="Human-readable document title")
    content: str = Field(..., description="Exact textual excerpt")
    parent_context: str = Field(..., description="Hierarchical context breadcrumbs")
    structure_type: str = Field(..., description="Structural unit (Section, Rule, Clause, etc.)")
    page_start: int = 1
    page_end: int = 1
    pinpoint_citation: str = Field(..., description="Verifiable legal citation")
    jurisdiction: Jurisdiction = Field(..., description="Territorial sovereign scope")
    temporal_status: Optional[TemporalEvaluationResult] = None
    retrieval_origin: RetrievalOrigin = Field(..., description="VECTOR, GRAPH, or BOTH")
    vector_score: Optional[float] = None
    vector_distance: Optional[float] = None
    graph_depth: Optional[int] = None
    graph_relationship_type: Optional[RelationshipType] = None
    graph_path: Optional[List[str]] = None
    linked_entity_ids: List[str] = Field(default_factory=list)
    provenance_sha256: Optional[str] = None
    final_hybrid_score: float = 0.0
    score_breakdown: Dict[str, float] = Field(default_factory=dict)


class HybridRetrievalRequest(BaseModel):
    """Request payload for hybrid graph-RAG retrieval."""
    query: str = Field(..., min_length=3, description="User legal query")
    jurisdiction: Optional[JurisdictionMode] = Field(
        default=None,
        description="Optional jurisdiction override; if omitted, analyzed automatically from query"
    )
    as_of_date: Optional[str] = Field(
        default=None,
        description="Optional point-in-time ISO YYYY-MM-DD date for temporal evaluation"
    )
    top_k: int = Field(default=5, ge=1, le=50, description="Maximum final candidates to return")
    max_graph_depth: int = Field(default=2, ge=1, le=2, description="Maximum graph traversal depth (strictly <= 2)")
    enable_graph_expansion: bool = Field(default=True, description="Whether to perform graph retrieval")
    enable_vector_search: bool = Field(default=True, description="Whether to perform dense vector search")
    product_category: Optional[str] = Field(default=None, description="Optional formulation category")
    document_id_filter: Optional[str] = Field(default=None, description="Optional document ID filter")
    structure_type_filter: Optional[str] = Field(default=None, description="Optional structure type filter")


class HybridRetrievalResponse(BaseModel):
    """Structured response containing fused vector and graph candidates."""
    query: str
    jurisdiction: JurisdictionMode
    analyzed_query: AnalyzedQuery
    entity_linking: EntityLinkingResult
    total_candidates: int
    total_vector_candidates: int
    total_graph_candidates: int
    total_merged_candidates: int
    candidates: List[HybridCandidate] = Field(default_factory=list)
    india_candidates: List[HybridCandidate] = Field(default_factory=list)
    international_candidates: List[HybridCandidate] = Field(default_factory=list)
    excluded_graph_candidates: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Structured diagnostics for graph candidates excluded due to provenance or firewall checks"
    )
    disclaimer: str = Field(default=LEGAL_DISCLAIMER, description="Mandatory legal disclaimer")
    latency_ms: float = 0.0

