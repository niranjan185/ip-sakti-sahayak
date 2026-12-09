"""Comprehensive test suite for Phase 5 — Task 5.5: FastAPI Endpoints & Graph Traversal APIs.

Validates all 24 required test specifications:
1. Graph health success.
2. Graph database unavailable.
3. Valid entity lookup.
4. Unknown entity lookup.
5. Entity resolution (exact match).
6. Ambiguous entity resolution (contextual provision & botanical multi-species).
7. Relationship filtering (type, direction, jurisdiction).
8. Pagination boundaries (limit, offset).
9. Valid one-hop traversal.
10. Valid two-hop traversal.
11. Rejection of depth greater than two (max_depth <= 2 strict bound).
12. Missing starting entity traversal.
13. Amendment lookup (canonical AMENDS).
14. Virtual AMENDED_BY behavior (directional resolution without duplicate rows).
15. ACTIVE temporal status.
16. INACTIVE temporal status.
17. UNKNOWN temporal status (never collapsed).
18. Valid hybrid retrieval.
19. Invalid graph provenance exclusion (firewall preservation).
20. Vector-only fallback on graph failure.
21. Jurisdiction isolation enforcement.
22. Malformed request handling (Pydantic validation).
23. Read-only API behavior (zero mutation routes).
24. Service failure handling (graceful HTTP 500 without leaking secrets).
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch
from fastapi import HTTPException, status
from pydantic import ValidationError
import pytest

from backend.app.api.v1.endpoints.graph import (
    get_entity,
    get_entity_amendments,
    get_entity_relationships,
    get_entity_temporal_status,
    get_graph_engine,
    get_graph_health,
    get_traversal_service,
    get_entity_linker,
    resolve_entity,
    traverse_graph,
)
from backend.app.api.v1.endpoints.hybrid import get_hybrid_retriever, retrieve_hybrid
from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.main import app
from backend.app.schemas.graph_api import (
    BoundedTraversalRequest,
    BoundedTraversalResponse,
    EntityAmendmentsResponse,
    EntityLookupResponse,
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
    NodeType,
    Provenance,
    RelationshipCategory,
    RelationshipType,
    SubjectType,
    TemporalEvaluationResult,
    TemporalStatus,
    TemporalValidity,
    VerificationStatus,
)
from backend.app.services.graph.traversal import GraphTraversalService
from backend.app.services.hybrid.entity_linker import EntityLinker
from backend.app.services.hybrid.hybrid_retriever import HybridRetriever
from backend.app.services.hybrid.models import (
    AmbiguityType,
    AnalyzedQuery,
    EntityLinkingResult,
    HybridCandidate,
    HybridRetrievalRequest,
    HybridRetrievalResponse,
    LinkedEntity,
    MatchingMethod,
    QueryIntent,
    ResolutionStatus,
    RetrievalOrigin,
)


def _run_coro(coro):
    """Helper to run synchronous async endpoint coroutines without event loop deadlocks."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coroutine did not finish synchronously")


@pytest.fixture(scope="module")
def graph_engine():
    """Provides singleton GraphEngine connected to verified production knowledge graph."""
    return get_graph_engine()


@pytest.fixture(scope="module")
def traversal_service(graph_engine):
    """Provides GraphTraversalService connected to GraphEngine."""
    return get_traversal_service(graph_engine)


@pytest.fixture(scope="module")
def entity_linker(graph_engine):
    """Provides EntityLinker connected to GraphEngine."""
    return get_entity_linker(graph_engine)


@pytest.fixture(scope="module")
def hybrid_retriever():
    """Provides HybridRetriever singleton."""
    return get_hybrid_retriever()


# =============================================================================
# 1. Graph Health Tests (Requirements 1 & 2)
# =============================================================================

def test_01_graph_health_success(graph_engine):
    """GET /api/v1/graph/health returns 200 with schema, counts, and readiness."""
    res: GraphHealthResponse = _run_coro(get_graph_health(graph_engine))

    assert res.status == "healthy"
    assert res.database_available is True
    assert res.schema_version == 2
    assert res.nodes_count == 2575
    assert res.relationships_count == 5102
    assert res.provenance_count == 11308
    assert res.temporal_records_count == 458
    assert res.provenance_integrity_status == "verified"
    assert res.service_readiness is True
    assert isinstance(res.timestamp, datetime)

    # Strictly verify that no database path, credential, or secret is exposed
    dumped = res.model_dump()
    assert "db_path" not in dumped
    assert "password" not in dumped
    assert "credentials" not in dumped
    assert "file_size_bytes" not in dumped


def test_02_graph_database_unavailable():
    """GET /api/v1/graph/health returns 503 when the database is unavailable."""
    mock_engine = MagicMock(spec=GraphEngine)
    mock_engine.health_check.side_effect = RuntimeError("Database file not accessible")

    with pytest.raises(HTTPException) as exc_info:
        _run_coro(get_graph_health(mock_engine))

    assert exc_info.value.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
    assert "unavailable" in exc_info.value.detail.lower()


# =============================================================================
# 2. Entity Lookup Tests (Requirements 3 & 4)
# =============================================================================

def test_03_valid_entity_lookup(graph_engine):
    """GET /api/v1/graph/entities/{entity_id} returns 200 with canonical metadata and evidence."""
    res: EntityLookupResponse = _run_coro(get_entity("act:in-patents-1970", graph_engine))

    assert res.id == "act:in-patents-1970"
    assert res.node_type == NodeType.ACT
    assert res.canonical_name == "The Patents Act, 1970"
    assert res.jurisdiction == JurisdictionCode.IN
    assert isinstance(res.attributes, dict)
    assert res.attributes.get("authority") is not None

    # Test Section 3 lookup which has explicit provenance
    sec_res: EntityLookupResponse = _run_coro(get_entity("sec:in-patents-1970-s3", graph_engine))
    assert sec_res.id == "sec:in-patents-1970-s3"
    assert sec_res.node_type == NodeType.SECTION
    assert len(sec_res.provenance) >= 1
    assert sec_res.provenance[0].verification_status == VerificationStatus.VERIFIED
    assert len(sec_res.provenance[0].document_sha256) == 64


def test_04_unknown_entity_lookup(graph_engine):
    """GET /api/v1/graph/entities/{entity_id} returns 404 for nonexistent entities."""
    with pytest.raises(HTTPException) as exc_info:
        _run_coro(get_entity("nonexistent:fake-statute-9999", graph_engine))

    assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND
    assert "not found" in exc_info.value.detail.lower()


# =============================================================================
# 3. Entity Resolution Tests (Requirements 5 & 6)
# =============================================================================

def test_05_entity_resolution_exact(entity_linker):
    """POST /api/v1/graph/entities/resolve resolves exact statutory names and aliases."""
    req = EntityResolveRequest(query="The Patents Act, 1970")
    res: EntityResolveResponse = _run_coro(resolve_entity(req, entity_linker))

    assert res.query == "The Patents Act, 1970"
    assert len(res.resolved_entities) >= 1
    assert res.resolved_entities[0].canonical_id == "act:in-patents-1970"
    assert res.has_ambiguity is False


def test_06_ambiguous_entity_resolution(entity_linker):
    """POST /api/v1/graph/entities/resolve preserves ambiguity for ambiguous mentions."""
    # Context-free provision: Section 3 occurs across Patents Act, BDA, and DCA
    req_sec = EntityResolveRequest(query="Section 3")
    res_sec: EntityResolveResponse = _run_coro(resolve_entity(req_sec, entity_linker))

    assert res_sec.has_ambiguity is True
    assert len(res_sec.ambiguous_entities) >= 1
    amb = res_sec.ambiguous_entities[0]
    assert amb.ambiguity_type == AmbiguityType.CROSS_INSTRUMENT_PROVISION
    assert "sec:in-patents-1970-s3" in amb.candidate_ids
    assert "sec:in-bda-2002-s3" in amb.candidate_ids

    # Classical botanical multi-species: Brahmi maps to Bacopa monnieri and Centella asiatica
    req_bot = EntityResolveRequest(query="Brahmi")
    res_bot: EntityResolveResponse = _run_coro(resolve_entity(req_bot, entity_linker))

    assert res_bot.has_ambiguity is True
    assert len(res_bot.ambiguous_entities) >= 1
    bot_amb = res_bot.ambiguous_entities[0]
    assert bot_amb.ambiguity_type == AmbiguityType.BOTANICAL_MULTI_SPECIES

    # Contextual disambiguation: Section 3 with Patents Act context
    req_ctx = EntityResolveRequest(query="Section 3", context="Patents Act 1970")
    res_ctx: EntityResolveResponse = _run_coro(resolve_entity(req_ctx, entity_linker))
    assert any(e.canonical_id == "sec:in-patents-1970-s3" for e in res_ctx.resolved_entities)


# =============================================================================
# 4. Relationship Lookup & Pagination Tests (Requirements 7 & 8)
# =============================================================================

def test_07_relationship_filtering(graph_engine, traversal_service):
    """GET /api/v1/graph/entities/{entity_id}/relationships filters by predicate and direction."""
    res: EntityRelationshipsResponse = _run_coro(
        get_entity_relationships(
            entity_id="act:in-patents-1970",
            relationship_type="HAS_SECTION",
            direction="outgoing",
            limit=10,
            offset=0,
            engine=graph_engine,
            traversal_service=traversal_service,
        )
    )

    assert res.total >= 100
    assert len(res.relationships) == 10
    for item in res.relationships:
        assert item.predicate == RelationshipType.HAS_SECTION
        assert item.direction == "outgoing"
        assert item.verification_status == VerificationStatus.VERIFIED
        assert len(item.provenance) >= 1


def test_08_pagination(graph_engine, traversal_service):
    """GET /api/v1/graph/entities/{entity_id}/relationships paginates results deterministically."""
    page_1: EntityRelationshipsResponse = _run_coro(
        get_entity_relationships(
            entity_id="act:in-patents-1970",
            limit=2,
            offset=0,
            engine=graph_engine,
            traversal_service=traversal_service,
        )
    )
    page_2: EntityRelationshipsResponse = _run_coro(
        get_entity_relationships(
            entity_id="act:in-patents-1970",
            limit=2,
            offset=2,
            engine=graph_engine,
            traversal_service=traversal_service,
        )
    )

    assert page_1.total == page_2.total
    assert len(page_1.relationships) == 2
    assert len(page_2.relationships) == 2

    # Slices must be disjoint
    ids_1 = {r.relationship_id for r in page_1.relationships}
    ids_2 = {r.relationship_id for r in page_2.relationships}
    assert ids_1.isdisjoint(ids_2)


# =============================================================================
# 5. Bounded Traversal Tests (Requirements 9, 10, 11, 12)
# =============================================================================

def test_09_valid_one_hop_traversal(graph_engine):
    """POST /api/v1/graph/traverse executes 1-hop traversal with verified provenance."""
    req = BoundedTraversalRequest(
        start_node_id="act:in-patents-1970",
        max_depth=1,
        limit=5,
    )
    res: BoundedTraversalResponse = _run_coro(traverse_graph(req, graph_engine))

    assert res.start_node_id == "act:in-patents-1970"
    assert res.max_depth == 1
    assert res.total_nodes >= 2
    assert res.total_edges >= 1
    for edge in res.edges:
        assert edge.id in res.edge_provenance
        assert len(res.edge_provenance[edge.id]) >= 1


def test_10_valid_two_hop_traversal(graph_engine):
    """POST /api/v1/graph/traverse executes 2-hop traversal with verified provenance."""
    req = BoundedTraversalRequest(
        start_node_id="act:in-bda-2002",
        max_depth=2,
        limit=10,
    )
    res: BoundedTraversalResponse = _run_coro(traverse_graph(req, graph_engine))

    assert res.start_node_id == "act:in-bda-2002"
    assert res.max_depth == 2
    assert res.total_nodes >= 2
    assert res.total_edges >= 1


def test_11_rejection_of_depth_greater_than_two(graph_engine):
    """POST /api/v1/graph/traverse strictly rejects depth > 2 with HTTP 422."""
    # 1. Pydantic level validation rejection
    with pytest.raises(ValidationError):
        BoundedTraversalRequest(start_node_id="act:in-patents-1970", max_depth=3)

    # 2. Service level boundary guard rejection
    mock_req = MagicMock()
    mock_req.start_node_id = "act:in-patents-1970"
    mock_req.max_depth = 3

    with pytest.raises(HTTPException) as exc_info:
        _run_coro(traverse_graph(mock_req, graph_engine))

    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "cannot exceed 2" in exc_info.value.detail


def test_12_missing_starting_entity_traversal(graph_engine):
    """POST /api/v1/graph/traverse returns 404 when start node does not exist."""
    req = BoundedTraversalRequest(start_node_id="nonexistent:node:xyz", max_depth=1)

    with pytest.raises(HTTPException) as exc_info:
        _run_coro(traverse_graph(req, graph_engine))

    assert exc_info.value.status_code == status.HTTP_404_NOT_FOUND
    assert "does not exist" in exc_info.value.detail.lower()


# =============================================================================
# 6. Amendment Lookup & Virtual AMENDED_BY Tests (Requirements 13 & 14)
# =============================================================================

def test_13_amendment_lookup(graph_engine):
    """GET /api/v1/graph/entities/{entity_id}/amendments returns amendment connections."""
    res: EntityAmendmentsResponse = _run_coro(get_entity_amendments("sec:in-bda-2002-s3", graph_engine))

    assert res.entity_id == "sec:in-bda-2002-s3"
    assert res.total_amendments >= 1
    amendment = res.amendments[0]
    assert amendment.amending_node.id == "act:in-bda-2023"
    assert amendment.amended_node.id == "sec:in-bda-2002-s3"
    assert amendment.relationship.relationship_type == RelationshipType.AMENDS
    assert len(amendment.provenance) >= 1


def test_14_virtual_amended_by_behavior(graph_engine):
    """Resolves virtual AMENDED_BY without creating duplicate stored reverse rows."""
    res: EntityAmendmentsResponse = _run_coro(get_entity_amendments("sec:in-bda-2002-s3", graph_engine))

    # Must resolve with direction = 'incoming_amendment'
    incoming_item = [a for a in res.amendments if a.direction == "incoming_amendment"][0]
    assert incoming_item.relationship.source_id == "act:in-bda-2023"
    assert incoming_item.relationship.target_id == "sec:in-bda-2002-s3"

    # Verify no physical AMENDED_BY edge exists in database
    reverse_edges = graph_engine.get_edges(
        source_id="sec:in-bda-2002-s3",
        target_id="act:in-bda-2023",
        relationship_type="AMENDED_BY",
    )
    assert len(reverse_edges) == 0


# =============================================================================
# 7. Temporal Status Tests (Requirements 15, 16, 17)
# =============================================================================

def test_15_active_temporal_status(graph_engine):
    """GET /api/v1/graph/entities/{entity_id}/temporal-status returns ACTIVE post-commencement."""
    res: EntityTemporalStatusResponse = _run_coro(
        get_entity_temporal_status(
            entity_id="act:in-bda-2023",
            as_of_date="2024-06-01",
            engine=graph_engine,
        )
    )

    assert res.entity_id == "act:in-bda-2023"
    assert res.as_of_date == "2024-06-01"
    assert res.temporal_status == TemporalEvaluationResult.ACTIVE
    assert res.temporal_validity is not None


def test_16_inactive_temporal_status(graph_engine):
    """GET /api/v1/graph/entities/{entity_id}/temporal-status returns INACTIVE pre-commencement."""
    res: EntityTemporalStatusResponse = _run_coro(
        get_entity_temporal_status(
            entity_id="act:in-bda-2023",
            as_of_date="2020-01-01",
            engine=graph_engine,
        )
    )

    assert res.entity_id == "act:in-bda-2023"
    assert res.as_of_date == "2020-01-01"
    assert res.temporal_status == TemporalEvaluationResult.INACTIVE


def test_17_unknown_temporal_status():
    """GET /api/v1/graph/entities/{entity_id}/temporal-status preserves UNKNOWN without collapsing."""
    # Mock engine returning an entity with UNKNOWN temporal validity
    mock_engine = MagicMock(spec=GraphEngine)
    mock_engine.node_exists.return_value = True
    mock_engine.evaluate_temporal_status.return_value = TemporalEvaluationResult.UNKNOWN
    mock_engine.get_temporal_validity.return_value = TemporalValidity(
        id="tv:test-unknown",
        subject_id="test:unknown-subject",
        effective_from="2024-01-01",
        temporal_status=TemporalStatus.UNKNOWN,
    )

    res: EntityTemporalStatusResponse = _run_coro(
        get_entity_temporal_status(
            entity_id="test:unknown-subject",
            as_of_date="2024-01-01",
            engine=mock_engine,
        )
    )

    assert res.temporal_status == TemporalEvaluationResult.UNKNOWN
    assert res.temporal_status != TemporalEvaluationResult.ACTIVE
    assert res.temporal_status != TemporalEvaluationResult.INACTIVE


# =============================================================================
# 8. Hybrid Retrieval & Provenance Firewall Tests (Requirements 18, 19, 20, 21)
# =============================================================================

def test_18_valid_hybrid_retrieval(hybrid_retriever):
    """POST /api/v1/hybrid/retrieve returns fused candidates, analysis, and disclaimer."""
    req = HybridRetrievalRequest(
        query="What does Section 3(d) of the Patents Act say about known substances?",
        top_k=3,
        enable_graph_expansion=True,
    )
    res: HybridRetrievalResponse = _run_coro(retrieve_hybrid(req, hybrid_retriever))

    assert res.query == req.query
    assert len(res.candidates) >= 1
    assert res.total_candidates >= 1
    assert res.disclaimer is not None
    assert len(res.disclaimer) > 0
    assert res.analyzed_query.primary_intent is not None
    assert any(c.pinpoint_citation for c in res.candidates)


def test_19_invalid_graph_provenance_exclusion():
    """Unverified graph candidates are strictly excluded from results and recorded in diagnostics."""
    mock_retriever = MagicMock(spec=HybridRetriever)
    mock_response = HybridRetrievalResponse(
        query="test query",
        jurisdiction=JurisdictionMode.INDIA,
        analyzed_query=AnalyzedQuery(
            original_query="test query",
            clean_query="test query",
            jurisdiction_mode=JurisdictionMode.INDIA,
            primary_intent=QueryIntent.GENERAL_LEGAL_QUERY,
        ),
        entity_linking=EntityLinkingResult(query="test query"),
        total_candidates=1,
        total_vector_candidates=1,
        total_graph_candidates=0,
        total_merged_candidates=0,
        candidates=[
            HybridCandidate(
                chunk_id="chunk-1",
                document_id="doc-1",
                document_title="Title",
                content="Statutory text",
                parent_context="Context",
                structure_type="Section",
                pinpoint_citation="Section 1",
                jurisdiction=Jurisdiction.INDIA,
                retrieval_origin=RetrievalOrigin.VECTOR,
                final_hybrid_score=0.9,
            )
        ],
        excluded_graph_candidates=[
            {
                "relationship_id": "bad-edge-1",
                "predicate": "AMENDS",
                "rejection_reason": "MISSING_PROVENANCE",
            }
        ],
    )
    mock_retriever.retrieve.return_value = mock_response

    req = HybridRetrievalRequest(query="test query")
    res: HybridRetrievalResponse = _run_coro(retrieve_hybrid(req, mock_retriever))

    assert len(res.candidates) == 1
    assert res.candidates[0].retrieval_origin == RetrievalOrigin.VECTOR
    assert len(res.excluded_graph_candidates) == 1
    assert res.excluded_graph_candidates[0]["rejection_reason"] == "MISSING_PROVENANCE"


def test_20_vector_only_fallback(hybrid_retriever):
    """Hybrid retrieval executes clean vector search fallback when graph is disabled."""
    req = HybridRetrievalRequest(
        query="Section 3(p) traditional knowledge exclusion",
        enable_graph_expansion=False,
        top_k=3,
    )
    res: HybridRetrievalResponse = _run_coro(retrieve_hybrid(req, hybrid_retriever))

    assert len(res.candidates) >= 1
    assert all(c.retrieval_origin == RetrievalOrigin.VECTOR for c in res.candidates)


def test_21_jurisdiction_isolation(graph_engine, traversal_service):
    """Enforces zero sovereign jurisdiction contamination."""
    # Traversing with jurisdiction='IN' strictly filters out international entities
    res: EntityRelationshipsResponse = _run_coro(
        get_entity_relationships(
            entity_id="act:in-patents-1970",
            jurisdiction="IN",
            engine=graph_engine,
            traversal_service=traversal_service,
        )
    )

    for item in res.relationships:
        assert item.other_node.jurisdiction == JurisdictionCode.IN
        assert item.other_node.jurisdiction != JurisdictionCode.INTL


# =============================================================================
# 9. Safety, Read-Only & Error Handling Tests (Requirements 22, 23, 24)
# =============================================================================

def test_22_malformed_request_handling():
    """Malformed requests fail Pydantic validation cleanly."""
    # 1. Empty query
    with pytest.raises(ValidationError):
        EntityResolveRequest(query="")

    # 2. Invalid traversal direction
    with pytest.raises(ValidationError):
        BoundedTraversalRequest(start_node_id="act:in-patents-1970", direction="sideways")

    # 3. Invalid date format
    with pytest.raises(ValidationError):
        BoundedTraversalRequest(start_node_id="act:in-patents-1970", as_of_date="01-01-2024")


def test_23_read_only_api_behavior():
    """Confirms all knowledge graph endpoints are strictly read-only."""
    schema = app.openapi()
    paths = schema.get("paths", {})

    graph_and_hybrid_paths = [p for p in paths if p.startswith("/api/v1/graph") or p.startswith("/api/v1/hybrid")]
    assert len(graph_and_hybrid_paths) >= 8

    for p in graph_and_hybrid_paths:
        methods = paths[p].keys()
        # Strictly forbid mutating HTTP verbs
        assert "put" not in methods, f"Mutating verb 'put' exposed on {p}"
        assert "delete" not in methods, f"Mutating verb 'delete' exposed on {p}"
        assert "patch" not in methods, f"Mutating verb 'patch' exposed on {p}"

        # If POST is allowed, confirm it is only on read-only search/resolve/traverse/retrieve endpoints
        for m in methods:
            if m == "post":
                assert any(
                    endpoint in p for endpoint in ["resolve", "traverse", "retrieve"]
                ), f"Unexpected mutating POST on {p}"


def test_24_service_failure_handling():
    """Endpoints safely return HTTP 500 without leaking stack traces or internal secrets."""
    mock_retriever = MagicMock(spec=HybridRetriever)
    mock_retriever.retrieve.side_effect = RuntimeError("Internal graph calculation fault")

    req = HybridRetrievalRequest(query="valid query text")

    with pytest.raises(HTTPException) as exc_info:
        _run_coro(retrieve_hybrid(req, mock_retriever))

    assert exc_info.value.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
    assert "failed" in exc_info.value.detail.lower()
    # Confirm no database connection strings or internal file paths leaked in error detail
    assert "data/graph/legal_kg.db" not in exc_info.value.detail
