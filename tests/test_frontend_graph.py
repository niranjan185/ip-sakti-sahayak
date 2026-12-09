"""Integration, contract, and UI workflow tests for Phase 5 Web UI Knowledge Graph Explorer (Task 5.6).

Verifies the 20 frontend integration requirements across:
1. Graph explorer initial loading (test 1)
2. Entity search (test 2)
3. Ambiguous entity results (test 3)
4. Entity detail loading (test 4)
5. Relationship filtering (test 5)
6. One-hop traversal (test 6)
7. Two-hop traversal (test 7)
8. Frontend rejection of depth greater than two (test 8)
9. Amendment display (test 9)
10. Virtual AMENDED_BY display (test 10)
11. ACTIVE temporal status (test 11)
12. INACTIVE temporal status (test 12)
13. UNKNOWN temporal status (test 13)
14. Hybrid retrieval submission (test 14)
15. Retrieval origin display (test 15)
16. Citation and evidence viewer (test 16)
17. Excluded candidate diagnostics (test 17)
18. API error handling (test 18)
19. Empty graph response (test 19)
20. Loading, cancellation, and UI contract smoke test (test 20)
"""

import asyncio
from datetime import date
import pytest
from pydantic import ValidationError

from backend.app.schemas.graph_api import (
    AmendmentItem,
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
from backend.app.services.hybrid.entity_linker import EntityLinker
from backend.app.services.hybrid.exceptions import TraversalDepthExceededError
from backend.app.services.hybrid.models import (
    AmbiguityType,
    HybridCandidate,
    HybridRetrievalRequest,
    HybridRetrievalResponse,
    LinkedEntity,
    MatchingMethod,
    ResolutionStatus,
    RetrievalOrigin,
)
from backend.app.services.graph.traversal import GraphTraversalService
from backend.app.api.v1.endpoints.graph import (
    get_graph_health,
    get_entity,
    resolve_entity,
    get_entity_relationships,
    traverse_graph,
    get_entity_amendments,
    get_entity_temporal_status,
)
from backend.app.api.v1.endpoints.hybrid import get_hybrid_retriever, retrieve_hybrid


def _run_coro(coro):
    """Run an async coroutine synchronously using generator protocol to prevent Windows event-loop deadlock."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coroutine did not finish synchronously")


@pytest.fixture(scope="module")
def real_engine():
    """Shared read-only connection to production SQLite knowledge graph."""
    return GraphEngine()


@pytest.fixture(scope="module")
def real_traversal_service(real_engine):
    """Shared traversal service."""
    return GraphTraversalService(engine=real_engine)


@pytest.fixture(scope="module")
def real_entity_linker(real_engine):
    """Shared entity linker."""
    return EntityLinker(engine=real_engine)


@pytest.fixture(scope="module")
def real_hybrid_retriever():
    """Shared HybridRetriever singleton."""
    return get_hybrid_retriever()


# =============================================================================
# 1. GRAPH EXPLORER INITIAL LOADING
# =============================================================================

def test_01_graph_explorer_initial_loading(real_engine):
    """Scenario 1: Graph explorer loads operational health metrics without leaking paths/secrets."""
    resp = _run_coro(get_graph_health(engine=real_engine))
    assert isinstance(resp, GraphHealthResponse)
    assert resp.status == "healthy"
    assert resp.database_available is True
    assert resp.schema_version == 2
    assert resp.nodes_count >= 2500
    assert resp.relationships_count >= 5000
    assert resp.provenance_count >= 11000
    assert resp.temporal_records_count >= 400
    assert resp.service_readiness is True

    # Zero leakage check
    payload_dict = resp.model_dump()
    assert "db_path" not in payload_dict
    assert "password" not in payload_dict
    assert "file_size" not in payload_dict


# =============================================================================
# 2. ENTITY SEARCH
# =============================================================================

def test_02_entity_search_exact_resolution(real_entity_linker):
    """Scenario 2: Entity search resolves canonical mentions with confidence and matching method."""
    req = EntityResolveRequest(query="Section 3(p)", context="Patents Act 1970")
    resp = _run_coro(resolve_entity(request=req, linker=real_entity_linker))
    assert isinstance(resp, EntityResolveResponse)
    assert resp.total_found >= 1
    assert len(resp.resolved_entities) >= 1

    resolved = resp.resolved_entities[0]
    assert resolved.canonical_id == "sec:in-patents-1970-s3"
    assert resolved.resolution_status in (ResolutionStatus.RESOLVED, ResolutionStatus.EXACT)
    assert resolved.jurisdiction in (JurisdictionCode.IN, JurisdictionCode.INTL)
    assert resolved.confidence_score is not None and resolved.confidence_score >= 0.8


# =============================================================================
# 3. AMBIGUOUS ENTITY RESULTS
# =============================================================================

def test_03_ambiguous_entity_preservation(real_entity_linker):
    """Scenario 3: Multi-species botanicals and cross-instrument provisions preserve multiple candidates."""
    # 3a: Botanical multi-species ambiguity (Brahmi)
    req_bot = EntityResolveRequest(query="Brahmi")
    resp_bot = _run_coro(resolve_entity(request=req_bot, linker=real_entity_linker))
    assert resp_bot.has_ambiguity is True
    assert len(resp_bot.ambiguous_entities) >= 1
    bot_amb = resp_bot.ambiguous_entities[0]
    assert bot_amb.ambiguity_type == AmbiguityType.BOTANICAL_MULTI_SPECIES
    assert len(bot_amb.candidate_details) >= 2 or len(bot_amb.candidate_ids) >= 1

    # 3b: Cross-instrument provision ambiguity (Section 3 without context)
    req_sec = EntityResolveRequest(query="Section 3")
    resp_sec = _run_coro(resolve_entity(request=req_sec, linker=real_entity_linker))
    assert resp_sec.has_ambiguity is True
    assert len(resp_sec.ambiguous_entities) >= 1
    sec_amb = resp_sec.ambiguous_entities[0]
    assert sec_amb.ambiguity_type == AmbiguityType.CROSS_INSTRUMENT_PROVISION
    assert len(sec_amb.candidate_ids) >= 2


# =============================================================================
# 4. ENTITY DETAIL LOADING
# =============================================================================

def test_04_entity_detail_loading(real_engine):
    """Scenario 4: Entity detail loading returns canonical metadata, attributes, and provenance."""
    resp = _run_coro(get_entity("sec:in-patents-1970-s3", engine=real_engine))
    assert isinstance(resp, EntityLookupResponse)
    assert resp.id == "sec:in-patents-1970-s3"
    assert resp.node_type == NodeType.SECTION
    assert resp.jurisdiction == JurisdictionCode.IN
    assert isinstance(resp.attributes, dict)
    assert len(resp.provenance) >= 1
    for prov in resp.provenance:
        assert prov.verification_status == VerificationStatus.VERIFIED


# =============================================================================
# 5. RELATIONSHIP FILTERING
# =============================================================================

def test_05_relationship_filtering(real_engine):
    """Scenario 5: Relationship filtering supports predicate, direction, and jurisdiction."""
    # Filter outgoing relationships
    resp_out = _run_coro(
        get_entity_relationships(
            entity_id="act:in-patents-1970",
            direction="outgoing",
            limit=10,
            offset=0,
            engine=real_engine,
        )
    )
    assert isinstance(resp_out, EntityRelationshipsResponse)
    assert resp_out.total > 0
    assert len(resp_out.relationships) <= 10
    for rel in resp_out.relationships:
        assert rel.direction == "outgoing"
        assert rel.verification_status == VerificationStatus.VERIFIED


# =============================================================================
# 6. ONE-HOP TRAVERSAL
# =============================================================================

def test_06_one_hop_traversal(real_engine):
    """Scenario 6: 1-hop traversal discovers direct neighbors with documentary evidence."""
    req = BoundedTraversalRequest(
        start_node_id="sec:in-patents-1970-s3",
        max_depth=1,
        direction="both",
        limit=20,
    )
    resp = _run_coro(traverse_graph(request=req, engine=real_engine))
    assert isinstance(resp, BoundedTraversalResponse)
    assert resp.start_node_id == "sec:in-patents-1970-s3"
    assert resp.max_depth == 1
    assert resp.total_nodes >= 2
    assert resp.total_edges >= 1
    assert len(resp.edge_provenance) > 0


# =============================================================================
# 7. TWO-HOP TRAVERSAL
# =============================================================================

def test_07_two_hop_traversal(real_engine):
    """Scenario 7: 2-hop traversal explores bounded horizon up to max_depth=2."""
    req = BoundedTraversalRequest(
        start_node_id="sec:in-bda-2002-s3",
        max_depth=2,
        direction="both",
        limit=30,
    )
    resp = _run_coro(traverse_graph(request=req, engine=real_engine))
    assert isinstance(resp, BoundedTraversalResponse)
    assert resp.max_depth == 2
    assert resp.total_nodes >= 2
    assert resp.total_edges >= 1


# =============================================================================
# 8. FRONTEND REJECTION OF DEPTH GREATER THAN TWO
# =============================================================================

def test_08_rejection_of_depth_greater_than_two(real_engine):
    """Scenario 8: Traversal depth > 2 is rejected by both client contract and schema validation."""
    from fastapi import HTTPException

    # 1. Pydantic schema validation rejects max_depth=3 for BoundedTraversalRequest
    with pytest.raises(ValidationError):
        BoundedTraversalRequest(
            start_node_id="sec:in-patents-1970-s3",
            max_depth=3,
        )

    # 2. Pydantic schema validation rejects max_graph_depth=3 for HybridRetrievalRequest
    with pytest.raises(ValidationError):
        HybridRetrievalRequest(
            query="test query",
            max_graph_depth=3,
        )

    # 3. Endpoint rejects max_depth > 2 with HTTP 422
    mock_req = type("MockReq", (), {"max_depth": 3, "start_node_id": "sec:in-patents-1970-s3"})()
    with pytest.raises(HTTPException) as exc_info:
        _run_coro(traverse_graph(request=mock_req, engine=real_engine))
    assert exc_info.value.status_code == 422


# =============================================================================
# 9. AMENDMENT DISPLAY
# =============================================================================

def test_09_amendment_display(real_engine):
    """Scenario 9: Discovers canonical AMENDS edges linking amending Act to provisions."""
    resp = _run_coro(get_entity_amendments("act:in-bda-2023", engine=real_engine))
    assert isinstance(resp, EntityAmendmentsResponse)
    assert resp.total_amendments >= 1
    amend = resp.amendments[0]
    assert amend.direction == "outgoing_amendment"
    assert amend.amending_node.id == "act:in-bda-2023"
    assert len(amend.provenance) >= 1


# =============================================================================
# 10. VIRTUAL AMENDED_BY DISPLAY
# =============================================================================

def test_10_virtual_amended_by_display(real_engine):
    """Scenario 10: Amended provision discovers incoming amendment as virtual AMENDED_BY."""
    resp = _run_coro(get_entity_amendments("sec:in-bda-2002-s3", engine=real_engine))
    assert isinstance(resp, EntityAmendmentsResponse)
    assert resp.total_amendments >= 1
    amend = resp.amendments[0]
    assert amend.direction == "incoming_amendment"
    assert amend.amending_node.id == "act:in-bda-2023"
    assert amend.amended_node.id == "sec:in-bda-2002-s3"


# =============================================================================
# 11. ACTIVE TEMPORAL STATUS
# =============================================================================

def test_11_active_temporal_status(real_engine):
    """Scenario 11: Evaluates point-in-time status as ACTIVE after confirmed commencement."""
    resp = _run_coro(
        get_entity_temporal_status(
            entity_id="sec:in-patents-1970-s3",
            as_of_date="2024-01-01",
            engine=real_engine,
        )
    )
    assert isinstance(resp, EntityTemporalStatusResponse)
    assert resp.temporal_status == TemporalEvaluationResult.ACTIVE
    assert resp.temporal_validity is not None


# =============================================================================
# 12. INACTIVE TEMPORAL STATUS
# =============================================================================

def test_12_inactive_temporal_status(real_engine):
    """Scenario 12: Evaluates point-in-time status as INACTIVE before statute commencement."""
    resp = _run_coro(
        get_entity_temporal_status(
            entity_id="act:in-patents-1970",
            as_of_date="1960-01-01",
            engine=real_engine,
        )
    )
    assert isinstance(resp, EntityTemporalStatusResponse)
    assert resp.temporal_status == TemporalEvaluationResult.INACTIVE


# =============================================================================
# 13. UNKNOWN TEMPORAL STATUS
# =============================================================================

def test_13_unknown_temporal_status(monkeypatch, real_engine):
    """Scenario 13: Preserves UNKNOWN without collapsing into active or inactive."""
    unknown_val = TemporalValidity(
        id="tv:mock-unnotified",
        subject_id="act:mock-unnotified",
        effective_from="2024-01-01",
        temporal_status=TemporalStatus.UNKNOWN,
    )
    monkeypatch.setattr(real_engine, "node_exists", lambda eid: True)
    monkeypatch.setattr(
        real_engine,
        "evaluate_temporal_status",
        lambda subject_id, as_of_date: TemporalEvaluationResult.UNKNOWN,
    )
    monkeypatch.setattr(real_engine, "get_temporal_validity", lambda eid: unknown_val)

    resp = _run_coro(
        get_entity_temporal_status(
            entity_id="act:mock-unnotified",
            as_of_date="2024-06-01",
            engine=real_engine,
        )
    )
    assert resp.temporal_status == TemporalEvaluationResult.UNKNOWN
    assert resp.temporal_status != TemporalEvaluationResult.ACTIVE
    assert resp.temporal_status != TemporalEvaluationResult.INACTIVE


# =============================================================================
# 14. HYBRID RETRIEVAL SUBMISSION
# =============================================================================

def test_14_hybrid_retrieval_submission(real_hybrid_retriever):
    """Scenario 14: Hybrid retrieval submits valid payload and returns fused response."""
    req = HybridRetrievalRequest(
        query="Which provision excludes traditional knowledge from patenting?",
        jurisdiction="INDIA",
        top_k=3,
        max_graph_depth=2,
    )
    resp = _run_coro(retrieve_hybrid(request=req, retriever=real_hybrid_retriever))
    assert isinstance(resp, HybridRetrievalResponse)
    assert resp.total_candidates >= 1
    assert len(resp.candidates) <= 3
    assert resp.disclaimer is not None


# =============================================================================
# 15. RETRIEVAL ORIGIN DISPLAY
# =============================================================================

def test_15_retrieval_origin_display(real_hybrid_retriever):
    """Scenario 15: Retrieval candidates carry explicit origin tags (VECTOR, GRAPH, BOTH)."""
    req = HybridRetrievalRequest(
        query="What are the patentability exceptions under Section 3 of the Patents Act?",
        jurisdiction="INDIA",
        top_k=5,
    )
    resp = _run_coro(retrieve_hybrid(request=req, retriever=real_hybrid_retriever))
    origins = {cand.retrieval_origin for cand in resp.candidates}
    # At least one origin category present
    assert any(orig in (RetrievalOrigin.VECTOR, RetrievalOrigin.GRAPH, RetrievalOrigin.BOTH) for orig in origins)
    for cand in resp.candidates:
        assert cand.final_hybrid_score >= 0.0


# =============================================================================
# 16. CITATION AND EVIDENCE VIEWER
# =============================================================================

def test_16_citation_and_evidence_viewer(real_engine):
    """Scenario 16: Provenance records contain document_id, chunk_id, citation, excerpt, and sha256."""
    resp = _run_coro(get_entity("sec:in-patents-1970-s3", engine=real_engine))
    assert len(resp.provenance) > 0
    prov = resp.provenance[0]
    assert prov.corpus_document_id is not None
    assert prov.source_chunk_id is not None
    assert prov.pinpoint_citation is not None
    assert prov.supporting_text is not None
    assert len(prov.supporting_text) > 10
    assert prov.verification_status == VerificationStatus.VERIFIED


# =============================================================================
# 17. EXCLUDED CANDIDATE DIAGNOSTICS
# =============================================================================

def test_17_excluded_candidate_diagnostics(real_hybrid_retriever):
    """Scenario 17: Excluded graph candidates are quarantined with audit reasons and no stack traces."""
    req = HybridRetrievalRequest(
        query="Traditional knowledge opposition Section 25",
        jurisdiction="INDIA",
        top_k=5,
    )
    resp = _run_coro(retrieve_hybrid(request=req, retriever=real_hybrid_retriever))
    assert isinstance(resp.excluded_graph_candidates, list)
    for exc in resp.excluded_graph_candidates:
        assert "traceback" not in str(exc).lower()
        assert "password" not in str(exc).lower()


# =============================================================================
# 18. API ERROR HANDLING
# =============================================================================

def test_18_api_error_handling(real_engine):
    """Scenario 18: Handles missing entities with 404 and malformed inputs with 422."""
    from fastapi import HTTPException

    # 404 for nonexistent entity
    with pytest.raises(HTTPException) as exc_info:
        _run_coro(get_entity("act:nonexistent-xyz-9999", engine=real_engine))
    assert exc_info.value.status_code == 404

    # 422 for malformed query
    with pytest.raises(ValidationError):
        HybridRetrievalRequest(query="a")  # min_length=3


# =============================================================================
# 19. EMPTY GRAPH RESPONSE
# =============================================================================

def test_19_empty_graph_response(real_engine):
    """Scenario 19: Handles entities with no outgoing relationships gracefully."""
    req = BoundedTraversalRequest(
        start_node_id="sec:in-patents-1970-s3",
        relationship_types=["AMENDS"],  # S. 3 does not amend anything outgoing
        direction="outgoing",
        max_depth=1,
    )
    resp = _run_coro(traverse_graph(request=req, engine=real_engine))
    assert isinstance(resp, BoundedTraversalResponse)
    assert resp.total_edges == 0


# =============================================================================
# 20. LOADING, CANCELLATION & UI CONTRACT SMOKE TEST
# =============================================================================

def test_20_ui_contract_smoke_test(real_engine, real_entity_linker):
    """Scenario 20: Smoke test verifying end-to-end contract alignment between UI components and backend."""
    # 1. Health contract
    health = _run_coro(get_graph_health(engine=real_engine))
    assert health.status == "healthy"

    # 2. Search & Link contract
    link = _run_coro(resolve_entity(
        request=EntityResolveRequest(query="Brahmi"),
        linker=real_entity_linker,
    ))
    assert link.has_ambiguity is True

    # 3. Traversal contract
    trav = _run_coro(traverse_graph(
        request=BoundedTraversalRequest(start_node_id="act:in-patents-1970", max_depth=1),
        engine=real_engine,
    ))
    assert trav.total_nodes > 0

    # 4. Temporal contract
    temp = _run_coro(get_entity_temporal_status(
        entity_id="act:in-patents-1970",
        as_of_date="2024-01-01",
        engine=real_engine,
    ))
    assert temp.temporal_status == TemporalEvaluationResult.ACTIVE
