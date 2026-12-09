"""Typed Pydantic request and response schemas for Knowledge Graph and Hybrid RAG APIs.

Phase 5 — Task 5.5: FastAPI Endpoints & Graph Traversal APIs.
Strictly read-only schemas with thorough validation, pagination boundaries,
traversal depth enforcement (max_depth <= 2), and zero internal database leaks.
"""

from datetime import datetime, timezone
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
    SubjectType,
    TemporalEvaluationResult,
    TemporalValidity,
    VerificationStatus,
)
from backend.app.services.hybrid.models import (
    AmbiguityType,
    AnalyzedQuery,
    EntityLinkingResult,
    HybridCandidate,
    HybridRetrievalRequest,
    HybridRetrievalResponse,
    LinkedEntity,
    MatchingMethod,
    ResolutionStatus,
    RetrievalOrigin,
)


# =============================================================================
# 1. Graph Health Schemas
# =============================================================================

class GraphHealthResponse(BaseModel):
    """Operational health and integrity metrics for the knowledge graph persistence layer.
    
    Strictly omits internal database file paths, connection credentials, or host secrets.
    """
    status: str = Field(..., description="Overall health status: 'healthy', 'degraded', or 'unavailable'")
    database_available: bool = Field(..., description="Whether the SQLite knowledge graph file is accessible and connected")
    schema_version: int = Field(..., description="Current database schema version (expected: 2)")
    nodes_count: int = Field(..., ge=0, description="Total canonical entities stored in kg_nodes")
    relationships_count: int = Field(..., ge=0, description="Total canonical relationships stored in kg_edges")
    provenance_count: int = Field(..., ge=0, description="Total documentary evidence records stored in kg_provenance")
    temporal_records_count: int = Field(..., ge=0, description="Total lifecycle records stored in kg_temporal_validity")
    provenance_integrity_status: str = Field(..., description="Integrity status of documentary provenance evidence ('verified' or 'degraded')")
    service_readiness: bool = Field(..., description="Whether the knowledge graph service is ready to handle API traffic")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Evaluation timestamp (UTC)")


# =============================================================================
# 2. Entity Lookup Schemas
# =============================================================================

class EntityLookupResponse(BaseModel):
    """Comprehensive representation of a canonical knowledge graph entity."""
    id: str = Field(..., description="Canonical entity ID (e.g. 'act:in-patents-1970', 'sec:in-patents-1970-s3')")
    node_type: NodeType = Field(..., description="Canonical entity type from ontology")
    canonical_name: str = Field(..., description="Normalized canonical identifier name")
    display_name: Optional[str] = Field(default=None, description="Human-readable title or statutory designation")
    jurisdiction: JurisdictionCode = Field(..., description="Sovereign jurisdiction code ('IN', 'INT', or 'COMP')")
    attributes: Dict[str, Any] = Field(default_factory=dict, description="Metadata dictionary (authority, short title, etc.)")
    provenance: List[Provenance] = Field(default_factory=list, description="Verified documentary evidence supporting entity existence")
    temporal_validity: Optional[TemporalValidity] = Field(default=None, description="Statutory temporal validity lifecycle record")
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


# =============================================================================
# 3. Entity Resolution Schemas
# =============================================================================

class EntityResolveRequest(BaseModel):
    """Request payload for resolving free-text entity mentions to canonical graph nodes."""
    query: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Text mention or query containing legal or botanical entities (e.g. 'Section 3(d)', 'Brahmi')"
    )
    context: Optional[str] = Field(
        default=None,
        max_length=2000,
        description="Optional statutory or parent context to assist provision disambiguation (e.g. 'Patents Act 1970')"
    )


class EntityResolveResponse(BaseModel):
    """Entity resolution report distinguishing exact matches, resolved provisions, and preserved ambiguities."""
    query: str = Field(..., description="Submitted query string")
    context: Optional[str] = Field(default=None, description="Context provided for disambiguation")
    resolved_entities: List[LinkedEntity] = Field(default_factory=list, description="Entities resolved with high confidence")
    ambiguous_entities: List[LinkedEntity] = Field(default_factory=list, description="Entities with preserved multi-candidate ambiguity")
    unresolved_mentions: List[str] = Field(default_factory=list, description="Mentions detected but not mapped to graph entities")
    has_ambiguity: bool = Field(default=False, description="True if one or more ambiguous entities were identified")
    total_found: int = Field(default=0, description="Total entities identified across all categories")


# =============================================================================
# 4. Relationship Lookup Schemas
# =============================================================================

class EntityRelationshipItem(BaseModel):
    """An individual relationship connected to a subject entity with verified documentary evidence."""
    relationship_id: str = Field(..., description="Unique edge identifier")
    predicate: RelationshipType = Field(..., description="Canonical predicate type from ontology")
    category: RelationshipCategory = Field(..., description="Taxonomic category of relationship")
    direction: str = Field(..., description="'outgoing' (subject -> other) or 'incoming' (other -> subject)")
    other_node: Node = Field(..., description="Connecting entity node at the other end of the relationship")
    verification_status: VerificationStatus = Field(..., description="Verification status (strictly VERIFIED for public responses)")
    provenance: List[Provenance] = Field(default_factory=list, description="Documentary evidence records for this relationship")


class EntityRelationshipsResponse(BaseModel):
    """Paginated relationships connected to a canonical graph entity."""
    entity_id: str = Field(..., description="Subject canonical entity ID")
    total: int = Field(..., ge=0, description="Total matching relationships found")
    limit: int = Field(..., ge=1, description="Page limit applied")
    offset: int = Field(..., ge=0, description="Page offset applied")
    relationships: List[EntityRelationshipItem] = Field(default_factory=list, description="List of relationship items for current page")


# =============================================================================
# 5. Bounded Graph Traversal Schemas
# =============================================================================

class BoundedTraversalRequest(BaseModel):
    """Request payload for bounded multi-hop graph traversal.
    
    Enforces a strict upper bound of max_depth <= 2 to prevent unbounded recursion or denial of service.
    """
    start_node_id: str = Field(
        ...,
        min_length=1,
        max_length=250,
        description="Starting canonical entity ID (e.g. 'act:in-bda-2002', 'sec:in-patents-1970-s3')"
    )
    relationship_types: Optional[List[str]] = Field(
        default=None,
        description="Optional list of relationship types to traverse (e.g. ['HAS_SECTION', 'AMENDS', 'AMENDED_BY'])"
    )
    direction: str = Field(
        default="outgoing",
        pattern="^(outgoing|incoming|both)$",
        description="Traversal direction: 'outgoing', 'incoming', or 'both'"
    )
    max_depth: int = Field(
        default=2,
        ge=1,
        le=2,
        description="Maximum traversal depth (strictly <= 2; requests exceeding 2 are rejected with HTTP 422)"
    )
    jurisdiction: Optional[str] = Field(
        default=None,
        description="Optional sovereign jurisdiction code filter ('IN' or 'INT')"
    )
    as_of_date: Optional[str] = Field(
        default=None,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
        description="Optional point-in-time ISO YYYY-MM-DD date for temporal active status filtering"
    )
    limit: int = Field(
        default=50,
        ge=1,
        le=100,
        description="Maximum number of traversed nodes to return"
    )


class BoundedTraversalResponse(BaseModel):
    """Response containing traversed entities, edges, and per-edge documentary evidence."""
    start_node_id: str = Field(..., description="Starting canonical entity ID")
    max_depth: int = Field(..., description="Traversal depth evaluated (strictly <= 2)")
    direction: str = Field(..., description="Traversal direction applied")
    total_nodes: int = Field(..., ge=0, description="Number of distinct nodes discovered")
    total_edges: int = Field(..., ge=0, description="Number of traversed edges")
    nodes: List[Node] = Field(default_factory=list, description="Discovered graph nodes")
    edges: List[Edge] = Field(default_factory=list, description="Traversed connecting edges")
    edge_provenance: Dict[str, List[Provenance]] = Field(
        default_factory=dict,
        description="Map from edge ID to its documentary evidence records"
    )
    truncated: bool = Field(default=False, description="True if results were capped by request limit")


# =============================================================================
# 6. Amendment Schemas
# =============================================================================

class AmendmentItem(BaseModel):
    """An amendment record linking an amending instrument to an amended provision or act."""
    amending_node: Node = Field(..., description="Entity enacting the amendment (e.g. BDA Amendment Act 2023)")
    amended_node: Node = Field(..., description="Entity receiving the amendment (e.g. BDA 2002 Section 3)")
    relationship: Edge = Field(..., description="Canonical AMENDS edge")
    direction: str = Field(
        ...,
        description="'incoming_amendment' (virtual AMENDED_BY) or 'outgoing_amendment' (canonical AMENDS)"
    )
    provenance: List[Provenance] = Field(default_factory=list, description="Verbatim statutory evidence supporting amendment")
    temporal_validity: Optional[TemporalValidity] = Field(
        default=None,
        description="Temporal validity lifecycle record of the amending entity"
    )


class EntityAmendmentsResponse(BaseModel):
    """Amendment relationships for a subject entity."""
    entity_id: str = Field(..., description="Subject canonical entity ID")
    total_amendments: int = Field(..., ge=0, description="Total amendment connections identified")
    amendments: List[AmendmentItem] = Field(default_factory=list, description="List of amendment items")


# =============================================================================
# 7. Temporal Status Schemas
# =============================================================================

class EntityTemporalStatusResponse(BaseModel):
    """Point-in-time statutory temporal status evaluation for a canonical entity."""
    entity_id: str = Field(..., description="Subject canonical entity ID")
    as_of_date: Optional[str] = Field(default=None, description="Evaluation point-in-time ISO YYYY-MM-DD date")
    temporal_status: TemporalEvaluationResult = Field(
        ...,
        description="Authoritative tri-state status: ACTIVE, INACTIVE, or UNKNOWN (UNKNOWN is never collapsed)"
    )
    temporal_validity: Optional[TemporalValidity] = Field(
        default=None,
        description="Complete lifecycle temporal validity record from knowledge graph"
    )
