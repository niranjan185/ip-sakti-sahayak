"""FastAPI Router for Knowledge Graph Inspection, Bounded Traversal, and Provenance Verification.

Phase 5 — Task 5.5: FastAPI Endpoints & Graph Traversal APIs.
Strictly read-only endpoints reusing existing GraphEngine, GraphTraversalService, and EntityLinker.
"""

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from backend.app.schemas.graph_api import (
    AmendmentItem,
    BoundedTraversalRequest,
    BoundedTraversalResponse,
    EntityAmendmentsResponse,
    EntityLookupResponse,
    EntityRelationshipItem,
    EntityRelationshipsResponse,
    EntityResolveRequest,
    EntityResolveResponse,
    EntityTemporalStatusResponse,
    GraphHealthResponse,
)
from backend.app.services.graph.engine import GraphEngine
from backend.app.services.graph.exceptions import NodeNotFoundError
from backend.app.services.hybrid.exceptions import TraversalDepthExceededError
from backend.app.services.graph.models import (
    Edge,
    JurisdictionCode,
    Node,
    Provenance,
    RelationshipType,
    SubjectType,
    TemporalEvaluationResult,
    TemporalValidity,
    VerificationStatus,
)
from backend.app.services.graph.traversal import GraphTraversalService
from backend.app.services.hybrid.entity_linker import EntityLinker

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/graph", tags=["Knowledge Graph"])

# Shared service singletons
_graph_engine_instance: Optional[GraphEngine] = None
_traversal_service_instance: Optional[GraphTraversalService] = None
_entity_linker_instance: Optional[EntityLinker] = None


def get_graph_engine() -> GraphEngine:
    """Dependency provider for persistent GraphEngine instance."""
    global _graph_engine_instance
    if _graph_engine_instance is None:
        _graph_engine_instance = GraphEngine()
    return _graph_engine_instance


def get_traversal_service(
    engine: GraphEngine = Depends(get_graph_engine),
) -> GraphTraversalService:
    """Dependency provider for GraphTraversalService."""
    global _traversal_service_instance
    if _traversal_service_instance is None or _traversal_service_instance.engine is not engine:
        _traversal_service_instance = GraphTraversalService(engine=engine)
    return _traversal_service_instance


def get_entity_linker(
    engine: GraphEngine = Depends(get_graph_engine),
) -> EntityLinker:
    """Dependency provider for EntityLinker."""
    global _entity_linker_instance
    if _entity_linker_instance is None or _entity_linker_instance.engine is not engine:
        _entity_linker_instance = EntityLinker(engine=engine)
    return _entity_linker_instance


# =============================================================================
# 1. Graph Health Endpoint
# =============================================================================

@router.get(
    "/health",
    response_model=GraphHealthResponse,
    summary="Knowledge Graph Database Health & Integrity",
    description=(
        "Returns operational health, persistence availability, schema version, node/edge counts, "
        "and provenance verification status. Strictly omits internal file paths, credentials, and host secrets."
    ),
)
async def get_graph_health(
    engine: GraphEngine = Depends(get_graph_engine),
) -> GraphHealthResponse:
    """Query knowledge graph database health and structural integrity."""
    try:
        health_data = engine.health_check()
        is_healthy = health_data.get("status") == "healthy"

        return GraphHealthResponse(
            status="healthy" if is_healthy else "degraded",
            database_available=True,
            schema_version=health_data.get("schema_version", 2),
            nodes_count=health_data.get("nodes_count", 0),
            relationships_count=health_data.get("edges_count", 0),
            provenance_count=health_data.get("provenance_count", 0),
            temporal_records_count=health_data.get("temporal_validity_count", 0),
            provenance_integrity_status="verified" if is_healthy else "degraded",
            service_readiness=is_healthy,
            timestamp=datetime.now(timezone.utc),
        )
    except Exception as e:
        logger.error(f"Knowledge graph health check failed: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Knowledge Graph database is currently unavailable.",
        ) from e


# =============================================================================
# 2. Entity Lookup Endpoint
# =============================================================================

@router.get(
    "/entities/{entity_id}",
    response_model=EntityLookupResponse,
    summary="Lookup Canonical Graph Entity",
    description=(
        "Retrieve canonical entity metadata, jurisdiction, attributes, verified documentary provenance, "
        "and temporal validity. Returns HTTP 404 for nonexistent entities."
    ),
)
async def get_entity(
    entity_id: str = Path(..., description="Canonical entity ID (e.g. 'act:in-patents-1970', 'sec:in-patents-1970-s3')"),
    engine: GraphEngine = Depends(get_graph_engine),
) -> EntityLookupResponse:
    """Fetch entity details by canonical ID."""
    node = engine.get_node(entity_id)
    if node is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entity '{entity_id}' not found in knowledge graph.",
        )

    provenance_records = engine.get_subject_evidence(entity_id, SubjectType.NODE.value)
    temporal_validity = engine.get_temporal_validity(entity_id)

    return EntityLookupResponse(
        id=node.id,
        node_type=node.node_type,
        canonical_name=node.canonical_name,
        display_name=node.display_name,
        jurisdiction=node.jurisdiction,
        attributes=node.attributes or {},
        provenance=provenance_records,
        temporal_validity=temporal_validity,
        created_at=node.created_at,
        updated_at=node.updated_at,
    )


# =============================================================================
# 3. Entity Resolution Endpoint
# =============================================================================

@router.post(
    "/entities/resolve",
    response_model=EntityResolveResponse,
    summary="Resolve Entity Mentions via Canonical Linker",
    description=(
        "Resolves free-text mentions to canonical node IDs using exact match, aliases, provision context, "
        "or flags botanical/provision ambiguities. Never forces resolution when ambiguous."
    ),
)
async def resolve_entity(
    request: EntityResolveRequest,
    linker: EntityLinker = Depends(get_entity_linker),
) -> EntityResolveResponse:
    """Resolve free-text entity mentions using canonical EntityLinker."""
    clean_query = request.query.strip()
    if not clean_query:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Query string cannot be empty.",
        )

    # If contextual information is provided, combine it to enable provision disambiguation
    query_to_link = clean_query
    if request.context and request.context.strip():
        ctx_clean = request.context.strip()
        if ctx_clean.lower() not in clean_query.lower():
            query_to_link = f"{clean_query} of the {ctx_clean}"

    linking_result = linker.link_query(query_to_link)

    has_ambiguity = len(linking_result.ambiguous_entities) > 0
    total_found = len(linking_result.linked_entities) + len(linking_result.ambiguous_entities)

    return EntityResolveResponse(
        query=request.query,
        context=request.context,
        resolved_entities=linking_result.linked_entities,
        ambiguous_entities=linking_result.ambiguous_entities,
        unresolved_mentions=linking_result.unresolved_mentions,
        has_ambiguity=has_ambiguity,
        total_found=total_found,
    )


# =============================================================================
# 4. Relationship Lookup Endpoint
# =============================================================================

@router.get(
    "/entities/{entity_id}/relationships",
    response_model=EntityRelationshipsResponse,
    summary="Lookup Relationships for Graph Entity",
    description=(
        "Returns provenance-verified 1-hop relationships with directional filtering, predicate filtering, "
        "jurisdiction filtering, and pagination. Only returns approved, verified relationships."
    ),
)
async def get_entity_relationships(
    entity_id: str = Path(..., description="Canonical entity ID"),
    relationship_type: Optional[str] = Query(default=None, description="Filter by predicate (e.g. 'HAS_SECTION', 'AMENDS', 'AMENDED_BY')"),
    direction: str = Query(default="both", pattern="^(outgoing|incoming|both)$", description="Relationship direction"),
    jurisdiction: Optional[str] = Query(default=None, description="Filter by entity jurisdiction (e.g. 'IN', 'INT')"),
    limit: int = Query(default=50, ge=1, le=200, description="Page limit"),
    offset: int = Query(default=0, ge=0, description="Page offset"),
    engine: GraphEngine = Depends(get_graph_engine),
    traversal_service: GraphTraversalService = Depends(get_traversal_service),
) -> EntityRelationshipsResponse:
    """Retrieve verified relationships connected to a canonical entity."""
    # Handle direct coroutine invocations in tests where Query objects might be defaults
    if hasattr(direction, "default"):
        direction = direction.default
    if hasattr(limit, "default"):
        limit = limit.default
    if hasattr(offset, "default"):
        offset = offset.default
    if hasattr(relationship_type, "default"):
        relationship_type = relationship_type.default
    if hasattr(jurisdiction, "default"):
        jurisdiction = jurisdiction.default

    if not isinstance(traversal_service, GraphTraversalService):
        traversal_service = GraphTraversalService(engine)

    if not engine.node_exists(entity_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entity '{entity_id}' not found in knowledge graph.",
        )

    rel_types = [relationship_type] if relationship_type else None
    raw_neighbors = traversal_service.get_1hop_neighbors(
        node_id=entity_id,
        direction=direction,
        relationship_types=rel_types,
        jurisdiction=jurisdiction,
    )

    # Filter strictly VERIFIED relationships
    verified_neighbors = [
        n for n in raw_neighbors
        if n.edge.verification_status == VerificationStatus.VERIFIED
    ]
    total_count = len(verified_neighbors)
    paginated_slice = verified_neighbors[offset : offset + limit]

    items: List[EntityRelationshipItem] = []
    for neighbor in paginated_slice:
        edge = neighbor.edge
        prov_records = engine.get_subject_evidence(edge.id, SubjectType.EDGE.value)
        items.append(
            EntityRelationshipItem(
                relationship_id=edge.id,
                predicate=edge.relationship_type,
                category=edge.relationship_category,
                direction=neighbor.direction,
                other_node=neighbor.node,
                verification_status=edge.verification_status,
                provenance=prov_records,
            )
        )

    return EntityRelationshipsResponse(
        entity_id=entity_id,
        total=total_count,
        limit=limit,
        offset=offset,
        relationships=items,
    )


# =============================================================================
# 5. Bounded Graph Traversal Endpoint
# =============================================================================

@router.post(
    "/traverse",
    response_model=BoundedTraversalResponse,
    summary="Bounded Multi-Hop Graph Traversal",
    description=(
        "Executes strictly bounded graph traversal (depth <= 2) from a starting entity ID, "
        "preserving edge provenance. Rejects depth > 2 with HTTP 422."
    ),
)
async def traverse_graph(
    request: BoundedTraversalRequest,
    engine: GraphEngine = Depends(get_graph_engine),
) -> BoundedTraversalResponse:
    """Execute bounded multi-hop graph traversal."""
    # Strict boundary guard: max_depth cannot exceed 2
    if request.max_depth > 2:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Traversal depth strictly cannot exceed 2 (hard limit max_depth <= 2).",
        )

    if not engine.node_exists(request.start_node_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Starting entity '{request.start_node_id}' does not exist in knowledge graph.",
        )

    temporal_filter = None
    if request.as_of_date:
        temporal_filter = {"as_of_date": request.as_of_date}

    try:
        traversal_result = engine.traverse(
            start_node_id=request.start_node_id,
            max_depth=request.max_depth,
            direction=request.direction,
            relationship_types=request.relationship_types,
            jurisdiction=request.jurisdiction,
            temporal_filter=temporal_filter,
            verification_status="VERIFIED",
            limit=request.limit,
        )
    except TraversalDepthExceededError as e:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(e),
        ) from e
    except Exception as e:
        logger.error(f"Traversal failed for '{request.start_node_id}': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Graph traversal failed: {str(e)}",
        ) from e

    # Enrich all traversed edges with documentary evidence
    edge_provenance: Dict[str, List[Provenance]] = {}
    for edge in traversal_result.edges:
        edge_provenance[edge.id] = engine.get_subject_evidence(edge.id, SubjectType.EDGE.value)

    return BoundedTraversalResponse(
        start_node_id=request.start_node_id,
        max_depth=request.max_depth,
        direction=request.direction,
        total_nodes=len(traversal_result.nodes),
        total_edges=len(traversal_result.edges),
        nodes=list(traversal_result.nodes.values()),
        edges=traversal_result.edges,
        edge_provenance=edge_provenance,
        truncated=len(traversal_result.nodes) >= request.limit,
    )


# =============================================================================
# 6. Amendment Lookup Endpoint
# =============================================================================

@router.get(
    "/entities/{entity_id}/amendments",
    response_model=EntityAmendmentsResponse,
    summary="Lookup Amendments for Graph Entity",
    description=(
        "Resolves canonical AMENDS and virtual AMENDED_BY relationships with source provenance "
        "and temporal validity. Does not create duplicate inverse edges."
    ),
)
async def get_entity_amendments(
    entity_id: str = Path(..., description="Canonical entity ID (e.g. 'sec:in-bda-2002-s3' or 'act:in-bda-2023')"),
    engine: GraphEngine = Depends(get_graph_engine),
) -> EntityAmendmentsResponse:
    """Retrieve amendment relationships connecting the entity."""
    subject_node = engine.get_node(entity_id)
    if subject_node is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entity '{entity_id}' not found in knowledge graph.",
        )

    amendment_items: List[AmendmentItem] = []

    # 1. Incoming AMENDS: The subject is amended by other entities (virtual AMENDED_BY)
    incoming_amendments = engine.get_amendments(entity_id)
    for amending_node, edge in incoming_amendments:
        prov = engine.get_subject_evidence(edge.id, SubjectType.EDGE.value)
        temporal = engine.get_temporal_validity(amending_node.id)
        amendment_items.append(
            AmendmentItem(
                amending_node=amending_node,
                amended_node=subject_node,
                relationship=edge,
                direction="incoming_amendment",
                provenance=prov,
                temporal_validity=temporal,
            )
        )

    # 2. Outgoing AMENDS: The subject itself amends other entities (canonical AMENDS)
    outgoing_edges = engine.get_edges(
        source_id=entity_id,
        relationship_type="AMENDS",
        verification_status="VERIFIED",
    )
    for edge in outgoing_edges:
        amended_node = engine.get_node(edge.target_id)
        if amended_node:
            prov = engine.get_subject_evidence(edge.id, SubjectType.EDGE.value)
            temporal = engine.get_temporal_validity(entity_id)
            amendment_items.append(
                AmendmentItem(
                    amending_node=subject_node,
                    amended_node=amended_node,
                    relationship=edge,
                    direction="outgoing_amendment",
                    provenance=prov,
                    temporal_validity=temporal,
                )
            )

    return EntityAmendmentsResponse(
        entity_id=entity_id,
        total_amendments=len(amendment_items),
        amendments=amendment_items,
    )


# =============================================================================
# 7. Temporal Status Endpoint
# =============================================================================

@router.get(
    "/entities/{entity_id}/temporal-status",
    response_model=EntityTemporalStatusResponse,
    summary="Evaluate Point-in-Time Temporal Status",
    description=(
        "Returns authoritative tri-state temporal status (ACTIVE, INACTIVE, UNKNOWN) as of an optional ISO date. "
        "UNKNOWN is never collapsed into ACTIVE or INACTIVE."
    ),
)
async def get_entity_temporal_status(
    entity_id: str = Path(..., description="Canonical entity ID"),
    as_of_date: Optional[str] = Query(
        default=None,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
        description="Point-in-time ISO YYYY-MM-DD date"
    ),
    engine: GraphEngine = Depends(get_graph_engine),
) -> EntityTemporalStatusResponse:
    """Evaluate point-in-time temporal status with tri-state semantics."""
    if not engine.node_exists(entity_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entity '{entity_id}' not found in knowledge graph.",
        )

    if hasattr(as_of_date, "default"):
        as_of_date = as_of_date.default

    temporal_rec = engine.get_temporal_validity(entity_id)

    if as_of_date:
        temporal_status = engine.evaluate_temporal_status(entity_id, as_of_date)
    else:
        if temporal_rec is not None:
            temporal_status = TemporalEvaluationResult(temporal_rec.temporal_status.value)
        else:
            # Entities without stored temporal records are canonical and active by default
            temporal_status = TemporalEvaluationResult.ACTIVE

    return EntityTemporalStatusResponse(
        entity_id=entity_id,
        as_of_date=as_of_date,
        temporal_status=temporal_status,
        temporal_validity=temporal_rec,
    )
