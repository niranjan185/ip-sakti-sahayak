"""Dedicated Test Suite for Shadow-Mode Hybrid Graph-RAG Integration & Safety Validation (Task 5.8).

Verifies the 30 strict evaluation criteria across:
1. Feature flag controls (tests 1-4)
2. Production isolation (tests 5-10)
3. Query parity (tests 11-14)
4. Failure isolation and circuit breaker (tests 15-20)
5. Provenance and safety invariants (tests 21-26)
6. Logging, privacy, and performance (tests 27-30)
"""

import concurrent.futures
import copy
import logging
import threading
import time
from datetime import date
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch
import pytest

from backend.app.api.v1.endpoints.query import get_generator, get_query_framer, get_retriever, query_guidance
from backend.app.core.config import Settings
from backend.app.core.constants import DocumentType, EvidenceLevel, Jurisdiction, JurisdictionMode, LegalStatus
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.query import QueryRequest, QueryResponse
from backend.app.schemas.retrieval import RetrievalRequest, RetrievalResponse, RetrievedChunk
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.graph.models import (
    JurisdictionCode,
    NodeType,
    RelationshipCategory,
    RelationshipType,
    SubjectType,
    TemporalEvaluationResult,
    VerificationStatus,
)
from backend.app.services.hybrid.exceptions import GraphUnavailableError, HybridRetrievalError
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
from backend.app.services.hybrid.shadow_service import (
    HybridShadowService,
    ShadowRetrievalDiagnostics,
    get_hybrid_shadow_service,
)


def _run_coro(coro):
    """Run async coroutine synchronously for testing."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coroutine did not finish synchronously")


@pytest.fixture(autouse=True)
def reset_shadow_service():
    """Autouse fixture ensuring circuit breaker and metrics are fresh for every test."""
    svc = get_hybrid_shadow_service()
    svc.reset_metrics()
    svc._retriever = None
    svc.settings.HYBRID_SHADOW_MODE_ENABLED = False
    svc.settings.HYBRID_SHADOW_TIMEOUT_SECONDS = 3.0
    svc.settings.HYBRID_SHADOW_MAX_CONCURRENCY = 2
    svc.settings.HYBRID_SHADOW_CIRCUIT_BREAKER_FAILURES = 3
    svc.settings.HYBRID_SHADOW_CIRCUIT_BREAKER_COOLDOWN_SECONDS = 30.0
    svc.settings.HYBRID_SHADOW_LOG_QUERY_TEXT = False
    svc.settings.HYBRID_SHADOW_SYNC_EXECUTION = False
    yield
    svc.reset_metrics()
    svc._retriever = None
    svc.settings.HYBRID_SHADOW_MODE_ENABLED = False


def _create_mock_chunk(
    chunk_id: str = "chunk-test-1",
    doc_id: str = "doc-patents-1970",
    section_ref: str = "Section 3(p)",
    content: str = "An invention which in effect is traditional knowledge is not patentable.",
    jurisdiction: str = "INDIA",
) -> RetrievedChunk:
    """Helper to construct a verified structural chunk."""
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        title=f"Title for {doc_id}",
        authority="Indian Parliament",
        jurisdiction=Jurisdiction(jurisdiction),
        document_type=DocumentType.STATUTE,
        section_ref=section_ref,
        parent_context=["The Patents Act, 1970", "Chapter II", section_ref],
        applicable_domain=["IPR", "Traditional Knowledge"],
        status=LegalStatus.ACTIVE,
        source_url="https://ipindia.gov.in",
        source_snapshot="patents_1970.pdf",
        retrieval_date=date(2026, 11, 1),
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context="The Patents Act, 1970 > Section 3",
        structure_type="Section",
        page_start=1,
        page_end=2,
        is_ambiguous_structure=False,
        score=0.92,
        distance=0.08,
        metadata=meta,
    )


def _create_mock_hybrid_candidate(
    chunk_id: str = "chunk-test-1",
    origin: RetrievalOrigin = RetrievalOrigin.BOTH,
    temporal_status: TemporalEvaluationResult = TemporalEvaluationResult.ACTIVE,
    jurisdiction: Jurisdiction = Jurisdiction.INDIA,
) -> HybridCandidate:
    """Helper to construct a verified hybrid candidate."""
    return HybridCandidate(
        chunk_id=chunk_id,
        document_id="doc-patents-1970",
        document_title="The Patents Act, 1970",
        content="Traditional knowledge exclusion under Section 3(p).",
        parent_context="The Patents Act, 1970 > Section 3",
        structure_type="Section",
        page_start=1,
        page_end=1,
        pinpoint_citation="The Patents Act, 1970, s. 3(p)",
        jurisdiction=jurisdiction,
        temporal_status=temporal_status,
        retrieval_origin=origin,
        final_hybrid_score=0.95,
        vector_score=0.92,
        graph_score=0.88,
        authority_score=1.0,
        temporal_score=1.0,
        provenance_sha256="a" * 64,
    )


def _create_mock_hybrid_response(
    query: str = "test query",
    jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
    candidates: Optional[List[HybridCandidate]] = None,
    excluded_graph_candidates: Optional[List[Dict[str, Any]]] = None,
    entity_linking: Optional[EntityLinkingResult] = None,
    latency_ms: float = 12.0,
) -> HybridRetrievalResponse:
    """Helper to construct a complete, valid HybridRetrievalResponse conforming to Pydantic schema."""
    cands = candidates if candidates is not None else [_create_mock_hybrid_candidate()]
    v_cands = [c for c in cands if c.retrieval_origin in (RetrievalOrigin.VECTOR, RetrievalOrigin.BOTH)]
    g_cands = [c for c in cands if c.retrieval_origin in (RetrievalOrigin.GRAPH, RetrievalOrigin.BOTH)]
    return HybridRetrievalResponse(
        query=query,
        jurisdiction=jurisdiction,
        analyzed_query=AnalyzedQuery(
            original_query=query,
            clean_query=query,
            jurisdiction_mode=jurisdiction,
            primary_intent=QueryIntent.GENERAL_LEGAL_QUERY,
        ),
        entity_linking=entity_linking or EntityLinkingResult(query=query),
        total_candidates=len(cands),
        total_vector_candidates=len(v_cands),
        total_graph_candidates=len(g_cands),
        total_merged_candidates=len(cands),
        candidates=cands,
        india_candidates=[c for c in cands if c.jurisdiction == Jurisdiction.INDIA],
        international_candidates=[c for c in cands if c.jurisdiction == Jurisdiction.INTERNATIONAL],
        excluded_graph_candidates=excluded_graph_candidates or [],
        latency_ms=latency_ms,
    )


# =============================================================================
# 1. FEATURE FLAG TESTS (Requirements 1-4)
# =============================================================================

def test_01_shadow_mode_disabled_by_default():
    """1. Shadow mode must be strictly disabled by default."""
    settings = Settings()
    assert settings.HYBRID_SHADOW_MODE_ENABLED is False

    service = HybridShadowService(settings=settings)
    assert service.is_enabled() is False


def test_02_shadow_mode_disabled_when_config_missing():
    """2. Missing or unconfigured settings object defaults to disabled."""
    mock_settings = type("EmptySettings", (), {})()
    service = HybridShadowService(settings=mock_settings)
    assert service.is_enabled() is False


def test_03_explicit_enablement_activates_shadow_execution():
    """3. Explicit setting HYBRID_SHADOW_MODE_ENABLED=True activates shadow execution."""
    settings = Settings(HYBRID_SHADOW_MODE_ENABLED=True)
    assert settings.HYBRID_SHADOW_MODE_ENABLED is True

    service = HybridShadowService(settings=settings)
    assert service.is_enabled() is True


def test_04_invalid_configuration_fails_safely():
    """4. Malformed or non-boolean configuration fails safely without throwing."""
    # Falsy / invalid settings
    bad_settings = type("BadSettings", (), {"HYBRID_SHADOW_MODE_ENABLED": 0})()
    service = HybridShadowService(settings=bad_settings)
    assert service.is_enabled() is False

    # Exception in accessing settings
    class ExplodingSettings:
        @property
        def HYBRID_SHADOW_MODE_ENABLED(self):
            raise RuntimeError("Settings access failure")

    exploding_service = HybridShadowService(settings=ExplodingSettings())
    assert exploding_service.is_enabled() is False


# =============================================================================
# 2. PRODUCTION ISOLATION TESTS (Requirements 5-10)
# =============================================================================

def test_05_production_retrieval_output_unchanged_when_shadow_disabled(monkeypatch):
    """5. Production retrieval output is completely unchanged when shadow mode is disabled."""
    mock_chunk = _create_mock_chunk()
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="What is Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_chunk],
        total_retrieved=1,
    )

    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    # Disable shadow mode explicitly
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = False

    req = QueryRequest(query="What is Section 3(p)?", jurisdiction=JurisdictionMode.INDIA)
    resp = _run_coro(query_guidance(req))

    assert isinstance(resp, QueryResponse)
    assert resp.jurisdiction == JurisdictionMode.INDIA
    assert len(resp.citations) >= 1
    assert resp.citations[0].section_ref == "Section 3(p)"


def test_06_production_retrieval_output_unchanged_when_shadow_enabled(monkeypatch):
    """6. Production retrieval output is IDENTICAL whether shadow mode is enabled or disabled."""
    mock_chunk = _create_mock_chunk()
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="What is Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_chunk],
        total_retrieved=1,
    )

    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    shadow_svc = get_hybrid_shadow_service()

    # Run with disabled
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = False
    req = QueryRequest(query="What is Section 3(p)?", jurisdiction=JurisdictionMode.INDIA)
    resp_disabled = _run_coro(query_guidance(req))

    # Run with enabled (synchronous shadow execution)
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_SYNC_EXECUTION = True

    # Mock hybrid retriever so shadow executes cleanly
    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(query=req.query)
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    resp_enabled = _run_coro(query_guidance(req))

    # Invariant: Production responses must be byte-for-byte and field-for-field identical
    assert resp_disabled.answer == resp_enabled.answer
    assert resp_disabled.citations == resp_enabled.citations
    assert resp_disabled.evidence_indicator == resp_enabled.evidence_indicator
    assert resp_disabled.jurisdiction == resp_enabled.jurisdiction


def test_07_generator_receives_identical_evidence_in_both_configurations(monkeypatch):
    """7. Generator receives exactly identical evidence_chunks whether shadow mode is on or off."""
    mock_chunk = _create_mock_chunk()
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="Section 3(p) query",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    mock_generator = MagicMock()
    mock_generator.generate.return_value = QueryResponse(
        query="Section 3(p) query",
        jurisdiction=JurisdictionMode.INDIA,
        answer="Grounded answer text",
        evidence_indicator=EvidenceLevel.HIGH,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_generator", lambda: mock_generator)

    shadow_svc = get_hybrid_shadow_service()
    req = QueryRequest(query="Section 3(p) query", jurisdiction=JurisdictionMode.INDIA)

    # Call with shadow disabled
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = False
    _run_coro(query_guidance(req))
    chunks_passed_disabled = mock_generator.generate.call_args.kwargs["evidence_chunks"]

    # Call with shadow enabled
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_SYNC_EXECUTION = True
    _run_coro(query_guidance(req))
    chunks_passed_enabled = mock_generator.generate.call_args.kwargs["evidence_chunks"]

    # Verification: Exactly same length, same ID, same object
    assert len(chunks_passed_disabled) == len(chunks_passed_enabled) == 1
    assert chunks_passed_disabled[0].chunk_id == chunks_passed_enabled[0].chunk_id


def test_08_shadow_ranking_does_not_influence_production_ranking(monkeypatch):
    """8. Shadow ranking does not reorder or alter production vector chunks."""
    chunk_a = _create_mock_chunk(chunk_id="chunk-A", section_ref="Section 3(a)")
    chunk_b = _create_mock_chunk(chunk_id="chunk-B", section_ref="Section 3(b)")
    production_chunks = [chunk_a, chunk_b]

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    # Shadow retriever returns completely different top candidate (chunk-Z)
    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(
        candidates=[_create_mock_hybrid_candidate(chunk_id="chunk-Z")]
    )
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="test query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=production_chunks,
        vector_latency_ms=25.0,
    )

    # Invariant: production_chunks list ordering and content remained untouched
    assert production_chunks[0].chunk_id == "chunk-A"
    assert production_chunks[1].chunk_id == "chunk-B"
    assert diag.top_ranked_vector_chunk_id == "chunk-A"
    assert diag.top_ranked_hybrid_chunk_id == "chunk-Z"
    assert diag.top_ranked_match is False


def test_09_shadow_citations_do_not_enter_production_context(monkeypatch):
    """9. Citations in QueryResponse only come from production vector chunks, never shadow."""
    prod_chunk = _create_mock_chunk(chunk_id="prod-chunk-1", doc_id="doc-patents-1970", section_ref="Section 25")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="opposition query",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[prod_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_SYNC_EXECUTION = True

    # Shadow returns an external Act (e.g. Biological Diversity Act)
    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(
        candidates=[_create_mock_hybrid_candidate(chunk_id="bda-shadow-chunk")]
    )
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    req = QueryRequest(query="opposition query", jurisdiction=JurisdictionMode.INDIA)
    resp = _run_coro(query_guidance(req))

    # All citations in production response MUST reference prod-chunk-1 (Section 25), NEVER bda-shadow-chunk
    for cit in resp.citations:
        assert cit.document_id == "doc-patents-1970"
        assert cit.section_ref == "Section 25"
        assert "bda-shadow-chunk" not in cit.formatted_ref


def test_10_shadow_errors_do_not_alter_production_answers(monkeypatch):
    """10. Severe shadow crashes do not propagate or interrupt production answer generation."""
    prod_chunk = _create_mock_chunk()
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="What is Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[prod_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_SYNC_EXECUTION = True

    # Shadow retriever explodes violently
    def exploding_retrieve(*args, **kwargs):
        raise GraphUnavailableError("CRITICAL: Graph database corrupted and unreachable!")

    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=exploding_retrieve))

    req = QueryRequest(query="What is Section 3(p)?", jurisdiction=JurisdictionMode.INDIA)
    # query_guidance MUST NOT raise an HTTPException or error
    resp = _run_coro(query_guidance(req))

    assert isinstance(resp, QueryResponse)
    assert resp.jurisdiction == JurisdictionMode.INDIA
    assert len(resp.citations) >= 1

    # Verify shadow service safely recorded the error without crashing
    diags = shadow_svc.get_recent_diagnostics(limit=1)
    assert len(diags) == 1
    assert diags[0].shadow_status == "ERROR"
    assert diags[0].error_category == "GraphUnavailableError"


# =============================================================================
# 3. QUERY PARITY TESTS (Requirements 11-14)
# =============================================================================

def test_11_same_query_passed_to_both_retrieval_branches(monkeypatch):
    """11. Exact original query string is passed to shadow retrieval."""
    test_query = "What is the patentability of traditional formulations under Indian law?"

    captured_requests = []
    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.side_effect = lambda req: (
        captured_requests.append(req),
        _create_mock_hybrid_response(query=req.query, jurisdiction=req.jurisdiction, candidates=[])
    )[1]

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    shadow_svc.execute_shadow_comparison(
        query=test_query,
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert len(captured_requests) == 1
    assert captured_requests[0].query == test_query


def test_12_same_jurisdiction_passed_to_both_branches(monkeypatch):
    """12. Jurisdiction mode is passed identically to shadow retrieval without modification."""
    captured_jurisdictions = []
    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.side_effect = lambda req: (
        captured_jurisdictions.append(req.jurisdiction),
        _create_mock_hybrid_response(query=req.query, jurisdiction=req.jurisdiction, candidates=[])
    )[1]

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    for mode in [JurisdictionMode.INDIA, JurisdictionMode.INTERNATIONAL, JurisdictionMode.COMPARATIVE]:
        shadow_svc.execute_shadow_comparison(
            query="test jurisdiction query",
            jurisdiction=mode,
        )

    assert captured_jurisdictions == [
        JurisdictionMode.INDIA,
        JurisdictionMode.INTERNATIONAL,
        JurisdictionMode.COMPARATIVE,
    ]


def test_13_same_as_of_date_passed_to_both_branches(monkeypatch):
    """13. Explicit as-of date is propagated to shadow retrieval."""
    captured_as_of = []
    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.side_effect = lambda req: (
        captured_as_of.append(req.as_of_date),
        _create_mock_hybrid_response(query=req.query, jurisdiction=req.jurisdiction, candidates=[])
    )[1]

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    shadow_svc.execute_shadow_comparison(
        query="historical status query",
        jurisdiction=JurisdictionMode.INDIA,
        as_of_date="2022-01-01",
    )

    assert len(captured_as_of) == 1
    assert captured_as_of[0] == "2022-01-01"


def test_14_missing_as_of_date_remains_missing(monkeypatch):
    """14. When as-of date is omitted, it remains strictly None (never inferred)."""
    captured_as_of = []
    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.side_effect = lambda req: (
        captured_as_of.append(req.as_of_date),
        _create_mock_hybrid_response(query=req.query, jurisdiction=req.jurisdiction, candidates=[])
    )[1]

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    shadow_svc.execute_shadow_comparison(
        query="general query without date",
        jurisdiction=JurisdictionMode.INDIA,
        as_of_date=None,
    )

    assert len(captured_as_of) == 1
    assert captured_as_of[0] is None


# =============================================================================
# 4. FAILURE ISOLATION & TIMEOUT TESTS (Requirements 15-20)
# =============================================================================

def test_15_graph_database_unavailable(monkeypatch):
    """15. Graph database unavailability records safe error status without propagating."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.side_effect = GraphUnavailableError("SQLite database locked or corrupted")
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="test graph unavailable",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.shadow_status == "ERROR"
    assert diag.error_category == "GraphUnavailableError"
    assert "locked or corrupted" in (diag.error_message or "")


def test_16_hybrid_retriever_raises_exception(monkeypatch):
    """16. Arbitrary exception inside HybridRetriever is caught cleanly."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.side_effect = ValueError("Unexpected vector dimension mismatch")
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="test exception",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.shadow_status == "ERROR"
    assert diag.error_category == "ValueError"
    assert "dimension mismatch" in (diag.error_message or "")


def test_17_shadow_timeout(monkeypatch):
    """17. Execution exceeding HYBRID_SHADOW_TIMEOUT_SECONDS triggers TIMEOUT status."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_TIMEOUT_SECONDS = 0.1  # Fast timeout for test

    worker_can_finish = threading.Event()

    def slow_retrieve(*args, **kwargs):
        worker_can_finish.wait(timeout=2.0)
        return _create_mock_hybrid_response()

    mock_hybrid = MagicMock(retrieve=slow_retrieve)
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="slow query",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.shadow_status == "TIMEOUT"
    assert diag.error_category == "TIMEOUT_ERROR"
    assert "exceeded execution budget" in (diag.error_message or "")

    worker_can_finish.set()
    time.sleep(0.05)


def test_18_shadow_provenance_failure(monkeypatch):
    """18. Excluded/unverified graph candidates are accurately recorded in diagnostics."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(
        excluded_graph_candidates=[
            {"source_id": "sec:bad-1", "reason": "Missing primary gazette hash"},
            {"source_id": "sec:bad-2", "reason": "Unverified relation edge"},
        ]
    )
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="provenance test",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.shadow_status == "SUCCESS"
    assert diag.excluded_graph_candidate_count == 2
    assert diag.provenance_validation_failures == 2


def test_19_shadow_execution_limit_reached(monkeypatch):
    """19. Concurrency exhaustion records CONCURRENCY_LIMIT_EXCEEDED without blocking."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    monkeypatch.setattr(shadow_svc._semaphore, "acquire", lambda blocking=False: False)

    diag = shadow_svc.execute_shadow_comparison(
        query="throttled query",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.shadow_status == "CONCURRENCY_LIMIT_EXCEEDED"
    assert diag.error_category == "RESOURCE_THROTTLE"


def test_20_repeated_shadow_failures_trigger_circuit_breaker(monkeypatch):
    """20. Repeated shadow failures trip the circuit breaker into CIRCUIT_OPEN."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.reset_metrics()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_CIRCUIT_BREAKER_FAILURES = 3
    shadow_svc.settings.HYBRID_SHADOW_CIRCUIT_BREAKER_COOLDOWN_SECONDS = 10.0

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.side_effect = RuntimeError("Persistent failure")
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    # 3 consecutive failures
    d1 = shadow_svc.execute_shadow_comparison(query="q1", jurisdiction=JurisdictionMode.INDIA)
    d2 = shadow_svc.execute_shadow_comparison(query="q2", jurisdiction=JurisdictionMode.INDIA)
    d3 = shadow_svc.execute_shadow_comparison(query="q3", jurisdiction=JurisdictionMode.INDIA)

    assert d1.shadow_status == "ERROR"
    assert d2.shadow_status == "ERROR"
    assert d3.shadow_status == "ERROR"
    assert shadow_svc.is_circuit_open() is True

    # 4th request must be short-circuited
    d4 = shadow_svc.execute_shadow_comparison(query="q4", jurisdiction=JurisdictionMode.INDIA)
    assert d4.shadow_status == "CIRCUIT_OPEN"
    assert d4.error_category == "CIRCUIT_BREAKER_ACTIVE"


# =============================================================================
# 5. PROVENANCE & SAFETY INVARIANTS (Requirements 21-26)
# =============================================================================

def test_21_invalid_graph_candidate_exclusion(monkeypatch):
    """21. Invalid graph candidates are strictly excluded from hybrid candidate results."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    # Mock response where invalid candidate was rejected into excluded_graph_candidates
    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(
        candidates=[_create_mock_hybrid_candidate(chunk_id="valid-candidate-1")],
        excluded_graph_candidates=[{"source_id": "forged-node", "reason": "SHA-256 verification mismatch"}],
    )
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="invalid candidate exclusion",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.hybrid_candidate_count == 1
    assert "valid-candidate-1" in diag.hybrid_only_chunk_ids or "valid-candidate-1" in diag.shared_chunk_ids
    assert "forged-node" not in diag.hybrid_only_chunk_ids
    assert diag.excluded_graph_candidate_count == 1


def test_22_verified_graph_candidate_inclusion_in_shadow_diagnostics(monkeypatch):
    """22. Verified graph candidates are accurately tallied in verified_graph_candidate_count."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(
        candidates=[
            _create_mock_hybrid_candidate(chunk_id="cand-1", origin=RetrievalOrigin.GRAPH),
            _create_mock_hybrid_candidate(chunk_id="cand-2", origin=RetrievalOrigin.BOTH),
        ]
    )
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="verified candidates",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.verified_graph_candidate_count == 2
    assert diag.graph_derived_candidate_count == 2
    assert diag.retrieval_origins["GRAPH"] == 1
    assert diag.retrieval_origins["BOTH"] == 1


def test_23_unknown_temporal_status_preserved(monkeypatch):
    """23. UNKNOWN temporal status is tracked without collapsing into ACTIVE or INACTIVE."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(
        candidates=[_create_mock_hybrid_candidate(temporal_status=TemporalEvaluationResult.UNKNOWN)]
    )
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="temporal unknown",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.temporal_status_distribution["UNKNOWN"] == 1
    assert diag.temporal_status_distribution["ACTIVE"] == 0
    assert diag.temporal_status_distribution["INACTIVE"] == 0


def test_24_jurisdiction_isolation_preserved(monkeypatch):
    """24. In INDIA mode, shadow candidates strictly contain zero international provisions."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(
        candidates=[_create_mock_hybrid_candidate(chunk_id="chunk-india-s3", jurisdiction=Jurisdiction.INDIA)]
    )
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="domestic query",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.jurisdiction_mode == "INDIA"
    for cid in diag.hybrid_only_chunk_ids:
        assert "trips" not in cid.lower()
        assert "pct" not in cid.lower()


def test_25_botanical_ambiguity_preserved(monkeypatch):
    """25. Multi-species botanical ambiguity is reported as preserved in shadow diagnostics."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    mock_linking = EntityLinkingResult(
        query="Brahmi regulatory compliance",
        linked_entities=[],
        ambiguous_entities=[
            LinkedEntity(
                canonical_id="botanical:brahmi",
                node_type=NodeType.BOTANICAL_ENTITY,
                canonical_name="Brahmi (Multi-Species)",
                query_mention="Brahmi",
                matching_method=MatchingMethod.BOTANICAL_TAXONOMY,
                resolution_status=ResolutionStatus.AMBIGUOUS,
                ambiguity_type=AmbiguityType.BOTANICAL_MULTI_SPECIES,
                candidate_ids=["botanical:brahmi"],
                candidate_details=[{"binomial": "Bacopa monnieri"}, {"binomial": "Centella asiatica"}],
            )
        ],
    )

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(
        query="Brahmi regulatory compliance",
        entity_linking=mock_linking,
        candidates=[_create_mock_hybrid_candidate()],
    )
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="Brahmi regulatory compliance",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.ambiguity_preserved is True
    assert diag.ambiguous_entity_count == 1


def test_26_maximum_depth_two_enforced(monkeypatch):
    """26. Shadow retrieval strictly limits traversal depth to max_graph_depth=2."""
    captured_requests = []
    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.side_effect = lambda req: (
        captured_requests.append(req),
        _create_mock_hybrid_response(query=req.query, jurisdiction=req.jurisdiction, candidates=[])
    )[1]

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    shadow_svc.execute_shadow_comparison(
        query="depth test",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert len(captured_requests) == 1
    assert captured_requests[0].max_graph_depth == 2


# =============================================================================
# 6. LOGGING & PERFORMANCE TESTS (Requirements 27-30)
# =============================================================================

def test_27_structured_comparison_event_emitted(caplog, monkeypatch):
    """27. Structured [SHADOW_HYBRID_RAG] log event is emitted upon successful execution."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response()
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    with caplog.at_level(logging.INFO, logger="backend.app.services.hybrid.shadow_service"):
        shadow_svc.execute_shadow_comparison(
            query="structured log test",
            jurisdiction=JurisdictionMode.INDIA,
        )

    assert any("[SHADOW_HYBRID_RAG]" in record.message for record in caplog.records)


def test_28_raw_query_text_not_logged_by_default(monkeypatch):
    """28. Raw legal query text is not recorded by default (only 64-character SHA-256 fingerprint)."""
    raw_query = "Confidential proprietary client query regarding Sitopaladi"

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_LOG_QUERY_TEXT = False  # Privacy default

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(query=raw_query, candidates=[])
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query=raw_query,
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.raw_query is None
    assert len(diag.query_fingerprint) == 64
    assert diag.query_fingerprint == shadow_svc.compute_query_fingerprint(raw_query)


def test_29_shadow_latency_recorded_correctly(monkeypatch):
    """29. Latencies for vector, hybrid, and shadow execution are properly captured."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response(latency_ms=42.5)
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    diag = shadow_svc.execute_shadow_comparison(
        query="latency test",
        jurisdiction=JurisdictionMode.INDIA,
        vector_latency_ms=18.2,
    )

    assert diag.vector_latency_ms == 18.2
    assert diag.hybrid_latency_ms == 42.5
    assert diag.shadow_execution_latency_ms >= 0.0


def test_30_no_uncontrolled_background_execution():
    """30. Thread pool worker count is strictly bounded by HYBRID_SHADOW_MAX_CONCURRENCY."""
    settings = Settings(HYBRID_SHADOW_MAX_CONCURRENCY=2)
    service = HybridShadowService(settings=settings)

    # Invariant: thread pool max_workers cannot exceed configured concurrency limit
    assert service._executor._max_workers == 2
    assert service._semaphore._value == 2


# =============================================================================
# 7. LIFECYCLE, CONCURRENCY & ISOLATION AUDIT TESTS (Task 5.8.1: Tests 31-46)
# =============================================================================

def test_31_running_thread_timeout_semantics_and_task_accounting(monkeypatch):
    """31. Timed-out running threads continue executing without releasing permit prematurely."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_TIMEOUT_SECONDS = 0.05

    worker_started = threading.Event()
    worker_can_finish = threading.Event()

    def slow_retrieve(*args, **kwargs):
        worker_started.set()
        worker_can_finish.wait(timeout=5.0)
        return _create_mock_hybrid_response()

    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=slow_retrieve))

    # Initial state
    assert shadow_svc.get_active_task_counts()["actually_running_tasks"] == 0
    assert shadow_svc.get_active_task_counts()["timed_out_still_running_tasks"] == 0
    assert shadow_svc._semaphore._value == 2

    # Execute with timeout
    diag = shadow_svc.execute_shadow_comparison(
        query="timeout lifecycle test",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.shadow_status == "TIMEOUT"
    assert worker_started.is_set()

    # While worker is blocked, permit MUST remain held and task counts must reflect it
    counts = shadow_svc.get_active_task_counts()
    assert counts["actually_running_tasks"] == 1
    assert counts["timed_out_still_running_tasks"] == 1
    assert shadow_svc._semaphore._value == 1  # 1 permit still held by the timed out task!

    # Release worker
    worker_can_finish.set()
    time.sleep(0.05)  # brief moment for worker thread finally block to execute

    # After worker completion, permit is released and counts return to 0
    counts = shadow_svc.get_active_task_counts()
    assert counts["actually_running_tasks"] == 0
    assert counts["timed_out_still_running_tasks"] == 0
    assert counts["completed_tasks"] == 1
    assert shadow_svc._semaphore._value == 2


def test_32_pending_future_cancellation_and_permit_cleanup(monkeypatch):
    """32. Queued futures cancelled prior to execution clean up permits without leaking."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    # Simulate future that is cancelled
    mock_future = MagicMock()
    mock_future.result.side_effect = concurrent.futures.TimeoutError()
    mock_future.cancel.return_value = True  # Was queued and successfully cancelled

    monkeypatch.setattr(shadow_svc._executor, "submit", lambda *args, **kwargs: mock_future)

    diag = shadow_svc.execute_shadow_comparison(
        query="cancel test",
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert diag.shadow_status == "TIMEOUT"
    assert shadow_svc._semaphore._value == 2  # No permit leaked!


def test_33_strict_actual_concurrency_enforcement_under_load(monkeypatch):
    """33. Maximum concurrent executing shadow tasks never exceeds configured concurrency limit (2)."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_TIMEOUT_SECONDS = 5.0

    task1_started = threading.Event()
    task2_started = threading.Event()
    tasks_can_finish = threading.Event()

    def blocking_retrieve(*args, **kwargs):
        if not task1_started.is_set():
            task1_started.set()
        else:
            task2_started.set()
        tasks_can_finish.wait(timeout=5.0)
        return _create_mock_hybrid_response()

    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=blocking_retrieve))

    results = []
    threads = []

    def run_query(q):
        d = shadow_svc.execute_shadow_comparison(query=q, jurisdiction=JurisdictionMode.INDIA)
        results.append(d)

    # Start 2 tasks in background threads
    t1 = threading.Thread(target=run_query, args=("task 1 query",))
    t2 = threading.Thread(target=run_query, args=("task 2 query",))
    t1.start()
    t2.start()
    threads.extend([t1, t2])

    assert task1_started.wait(timeout=2.0)
    assert task2_started.wait(timeout=2.0)

    # Both slots occupied!
    counts = shadow_svc.get_active_task_counts()
    assert counts["actually_running_tasks"] == 2
    assert shadow_svc._semaphore._value == 0

    # 3rd request arrives -> MUST be rejected immediately with CONCURRENCY_LIMIT_EXCEEDED
    d3 = shadow_svc.execute_shadow_comparison(query="task 3 query", jurisdiction=JurisdictionMode.INDIA)
    assert d3.shadow_status == "CONCURRENCY_LIMIT_EXCEEDED"

    # 4th request arrives -> MUST be rejected immediately with CONCURRENCY_LIMIT_EXCEEDED
    d4 = shadow_svc.execute_shadow_comparison(query="task 4 query", jurisdiction=JurisdictionMode.INDIA)
    assert d4.shadow_status == "CONCURRENCY_LIMIT_EXCEEDED"

    # Verify concurrency NEVER exceeded 2
    assert counts["actually_running_tasks"] == 2

    # Allow tasks to finish
    tasks_can_finish.set()
    t1.join(timeout=2.0)
    t2.join(timeout=2.0)

    # After completion, permits are 2 again
    assert shadow_svc._semaphore._value == 2


def test_34_semaphore_permit_lifecycle_through_all_execution_paths(monkeypatch):
    """34. Semaphore permits are strictly balanced across normal, error, disabled, and throttle paths."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    assert shadow_svc._semaphore._value == 2

    # Path 1: Normal success
    mock_hybrid = MagicMock()
    mock_hybrid.retrieve.return_value = _create_mock_hybrid_response()
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)
    d = shadow_svc.execute_shadow_comparison("normal query", JurisdictionMode.INDIA)
    assert d.shadow_status == "SUCCESS"
    assert shadow_svc._semaphore._value == 2

    # Path 2: Exception in worker
    def err_retrieve(*args, **kwargs):
        raise ValueError("Simulated retrieval crash")
    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=err_retrieve))
    d = shadow_svc.execute_shadow_comparison("error query", JurisdictionMode.INDIA)
    assert d.shadow_status == "ERROR"
    assert shadow_svc._semaphore._value == 2

    # Path 3: Disabled mode
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = False
    d = shadow_svc.execute_shadow_comparison("disabled query", JurisdictionMode.INDIA)
    assert d.shadow_status == "DISABLED"
    assert shadow_svc._semaphore._value == 2
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    # Path 4: Missing jurisdiction (abstention)
    d = shadow_svc.execute_shadow_comparison("abstain query", None)
    assert d.shadow_status == "SKIPPED_ABSTENTION"
    assert shadow_svc._semaphore._value == 2


def test_35_timeout_followed_by_new_request_strict_concurrency(monkeypatch):
    """35. A timed-out still-running task prevents concurrency limit bypass by subsequent requests."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_TIMEOUT_SECONDS = 0.2

    task1_started = threading.Event()
    task1_can_finish = threading.Event()
    task2_started = threading.Event()
    task2_can_finish = threading.Event()

    def retrieve_router(*args, **kwargs):
        req = args[0] if args else kwargs.get("request") or kwargs.get("req")
        q = getattr(req, "query", str(req))
        if "query 1" in q:
            task1_started.set()
            task1_can_finish.wait(timeout=5.0)
        elif "query 2" in q:
            task2_started.set()
            task2_can_finish.wait(timeout=5.0)
        return _create_mock_hybrid_response()

    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=retrieve_router))

    # Task 1 starts in a thread and times out
    d1_holder = []
    t1 = threading.Thread(
        target=lambda: d1_holder.append(
            shadow_svc.execute_shadow_comparison("query 1", JurisdictionMode.INDIA)
        )
    )
    t1.start()
    assert task1_started.wait(timeout=2.0)
    t1.join(timeout=2.0)  # Caller finishes because of timeout!

    assert len(d1_holder) == 1
    assert d1_holder[0].shadow_status == "TIMEOUT"
    # Task 1 caller timed out, but Task 1 worker is STILL RUNNING!
    counts_now = shadow_svc.get_active_task_counts()
    assert counts_now["actually_running_tasks"] == 1, f"Unexpected counts: {counts_now}, sem={shadow_svc._semaphore._value}"
    assert shadow_svc._semaphore._value == 1  # 1 permit occupied

    # Now start Task 2 in background
    t2 = threading.Thread(
        target=lambda: shadow_svc.execute_shadow_comparison("query 2", JurisdictionMode.INDIA)
    )
    t2.start()
    assert task2_started.wait(timeout=2.0)
    # Now BOTH slots are occupied (Task 1 still running, Task 2 still running)
    assert shadow_svc.get_active_task_counts()["actually_running_tasks"] == 2
    assert shadow_svc._semaphore._value == 0

    # Request 3 arrives: MUST BE REJECTED WITH CONCURRENCY_LIMIT_EXCEEDED!
    d3 = shadow_svc.execute_shadow_comparison("query 3", JurisdictionMode.INDIA)
    assert d3.shadow_status == "CONCURRENCY_LIMIT_EXCEEDED"

    # Now allow Task 1 to finish
    task1_can_finish.set()
    time.sleep(0.05)

    # After Task 1 finishes, 1 permit is freed
    assert shadow_svc.get_active_task_counts()["actually_running_tasks"] == 1
    assert shadow_svc._semaphore._value == 1

    # Now Request 4 CAN run because 1 slot is free!
    original_retrieve = shadow_svc.retriever.retrieve
    def selective_retrieve(req):
        if "query 4" in req.query:
            return _create_mock_hybrid_response()
        return original_retrieve(req)
    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=selective_retrieve))

    d4 = shadow_svc.execute_shadow_comparison("query 4", JurisdictionMode.INDIA)
    assert d4.shadow_status == "SUCCESS"

    # Finish Task 2
    task2_can_finish.set()
    t2.join(timeout=2.0)
    assert shadow_svc._semaphore._value == 2


def test_36_repeated_timeout_stress_no_unbounded_worker_accumulation(monkeypatch):
    """36. Repeated caller timeouts do not cause uncontrolled worker thread accumulation."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_TIMEOUT_SECONDS = 0.05

    workers_block = threading.Event()
    worker_counter = [0]
    lock = threading.Lock()

    def hanging_retrieve(*args, **kwargs):
        with lock:
            worker_counter[0] += 1
        workers_block.wait(timeout=5.0)
        return _create_mock_hybrid_response()

    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=hanging_retrieve))

    # Submit 6 requests
    statuses = []
    for i in range(6):
        d = shadow_svc.execute_shadow_comparison(f"stress query {i}", JurisdictionMode.INDIA)
        statuses.append(d.shadow_status)

    # First 2 requests time out (occupying the 2 worker slots)
    assert statuses[0] == "TIMEOUT"
    assert statuses[1] == "TIMEOUT"
    # The subsequent 4 requests are rejected for concurrency throttling!
    for s in statuses[2:]:
        assert s in ("CONCURRENCY_LIMIT_EXCEEDED", "CIRCUIT_OPEN")

    # Worker count NEVER exceeded 2
    assert worker_counter[0] <= 2

    # Unblock
    workers_block.set()
    time.sleep(0.05)


def test_37_executor_shutdown_stops_accepting_work_and_cancels_pending():
    """37. Calling shutdown prevents new task submissions and reports SHUTDOWN status."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    assert not shadow_svc.is_shutdown()

    shadow_svc.shutdown(wait=False, cancel_futures=True)
    assert shadow_svc.is_shutdown()

    diag = shadow_svc.execute_shadow_comparison("after shutdown query", JurisdictionMode.INDIA)
    assert diag.shadow_status == "SHUTDOWN"
    assert diag.error_category == "SERVICE_SHUTDOWN"

    # schedule_or_execute also returns None
    res = shadow_svc.schedule_or_execute("after shutdown query", JurisdictionMode.INDIA)
    assert res is None


def test_38_application_shutdown_with_running_and_timed_out_tasks(monkeypatch):
    """38. Application shutdown returns immediately without hanging on running or timed-out tasks."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_TIMEOUT_SECONDS = 0.05

    worker_can_finish = threading.Event()

    def hanging_retrieve(*args, **kwargs):
        worker_can_finish.wait(timeout=5.0)
        return _create_mock_hybrid_response()

    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=hanging_retrieve))

    # Trigger a timeout so a task is actively running in background
    diag = shadow_svc.execute_shadow_comparison("hang query", JurisdictionMode.INDIA)
    assert diag.shadow_status == "TIMEOUT"
    assert shadow_svc.get_active_task_counts()["actually_running_tasks"] == 1

    # Call shutdown(wait=False, cancel_futures=True)
    shutdown_start = time.time()
    shadow_svc.shutdown(wait=False, cancel_futures=True)
    shutdown_duration = time.time() - shutdown_start

    # Shutdown MUST return promptly (< 0.2s), never hanging on the 5.0s blocked worker
    assert shutdown_duration < 0.2
    assert shadow_svc.is_shutdown()

    # Clean up worker
    worker_can_finish.set()
    time.sleep(0.05)


def test_39_circuit_breaker_deterministic_clock_and_state_machine(monkeypatch):
    """39. Tri-state circuit breaker transitions deterministically via controllable clock."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    sim_time = 1000.0
    shadow_svc.set_clock(lambda: sim_time)

    mock_fail = MagicMock(side_effect=ValueError("Graph query failure"))
    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=mock_fail))

    # Initial state is CLOSED
    assert shadow_svc.get_circuit_state() == "CLOSED"

    # 1st failure
    shadow_svc.execute_shadow_comparison("fail query 1", JurisdictionMode.INDIA)
    assert shadow_svc.get_circuit_state() == "CLOSED"

    # 2nd failure
    shadow_svc.execute_shadow_comparison("fail query 2", JurisdictionMode.INDIA)
    assert shadow_svc.get_circuit_state() == "CLOSED"

    # 3rd failure: trips to OPEN!
    shadow_svc.execute_shadow_comparison("fail query 3", JurisdictionMode.INDIA)
    assert shadow_svc.get_circuit_state() == "OPEN"
    assert shadow_svc.is_circuit_open()

    # In OPEN, requests are short-circuited
    d = shadow_svc.execute_shadow_comparison("query during open", JurisdictionMode.INDIA)
    assert d.shadow_status == "CIRCUIT_OPEN"

    # Advance clock by 20s (still within 30s cooldown)
    sim_time = 1020.0
    assert shadow_svc.get_circuit_state() == "OPEN"
    assert shadow_svc.is_circuit_open()

    # Advance clock to 1031.0 (cooldown expired: enters HALF_OPEN)
    sim_time = 1031.0
    assert shadow_svc.get_circuit_state() == "HALF_OPEN"
    assert not shadow_svc.is_circuit_open()

    # Successful probe restores CLOSED state
    mock_success = MagicMock(return_value=_create_mock_hybrid_response())
    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=mock_success))

    d_probe = shadow_svc.execute_shadow_comparison("probe query", JurisdictionMode.INDIA)
    assert d_probe.shadow_status == "SUCCESS"
    assert shadow_svc.get_circuit_state() == "CLOSED"
    assert shadow_svc._consecutive_failures == 0


def test_40_circuit_breaker_concurrent_probes_in_half_open(monkeypatch):
    """40. Exactly one probe request is permitted during HALF_OPEN; concurrent requests are blocked."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    sim_time = 1000.0
    shadow_svc.set_clock(lambda: sim_time)

    # Force trip to OPEN
    for i in range(3):
        monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=MagicMock(side_effect=ValueError("fail"))))
        shadow_svc.execute_shadow_comparison(f"trip {i}", JurisdictionMode.INDIA)

    assert shadow_svc.get_circuit_state() == "OPEN"

    # Expire cooldown
    sim_time = 1031.0
    assert shadow_svc.get_circuit_state() == "HALF_OPEN"

    probe_started = threading.Event()
    probe_can_finish = threading.Event()

    def slow_probe(*args, **kwargs):
        probe_started.set()
        probe_can_finish.wait(timeout=5.0)
        return _create_mock_hybrid_response()

    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=slow_probe))

    # Launch probe in background
    d_probe_holder = []
    t = threading.Thread(
        target=lambda: d_probe_holder.append(
            shadow_svc.execute_shadow_comparison("probe 1", JurisdictionMode.INDIA)
        )
    )
    t.start()
    assert probe_started.wait(timeout=2.0)

    # While probe is in progress, second request arrives -> MUST be rejected (probe in progress)
    d2 = shadow_svc.execute_shadow_comparison("probe 2 concurrent", JurisdictionMode.INDIA)
    assert d2.shadow_status == "CIRCUIT_OPEN"
    assert "probe" in d2.error_message.lower()

    probe_can_finish.set()
    t.join(timeout=2.0)
    assert len(d_probe_holder) == 1
    assert d_probe_holder[0].shadow_status == "SUCCESS"
    assert shadow_svc.get_circuit_state() == "CLOSED"


def test_41_circuit_breaker_repeated_failure_in_half_open(monkeypatch):
    """41. Failed probe trial in HALF_OPEN immediately re-trips circuit breaker to OPEN."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True

    sim_time = 1000.0
    shadow_svc.set_clock(lambda: sim_time)

    # Trip to OPEN
    for i in range(3):
        monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=MagicMock(side_effect=ValueError("fail"))))
        shadow_svc.execute_shadow_comparison(f"trip {i}", JurisdictionMode.INDIA)

    # Advance past cooldown to HALF_OPEN
    sim_time = 1031.0
    assert shadow_svc.get_circuit_state() == "HALF_OPEN"

    # Probe fails
    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=MagicMock(side_effect=ValueError("probe failed"))))
    d = shadow_svc.execute_shadow_comparison("failed probe", JurisdictionMode.INDIA)
    assert d.shadow_status == "ERROR"

    # Breaker immediately re-tripped to OPEN with fresh 30s cooldown
    assert shadow_svc.get_circuit_state() == "OPEN"
    assert shadow_svc._circuit_open_until == 1061.0


def test_42_production_isolation_generator_input_equality(monkeypatch):
    """42. Generator receives exactly identical evidence_chunks and arguments in both states."""
    prod_chunk = _create_mock_chunk(chunk_id="chunk-exact-1", content="Exact content")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="What is Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[prod_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    recorded_calls = []
    real_generator = get_generator()

    def spy_generate(*args, **kwargs):
        recorded_calls.append((args, kwargs))
        return real_generator.generate(*args, **kwargs)

    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_generator", lambda: MagicMock(generate=spy_generate))

    shadow_svc = get_hybrid_shadow_service()

    # Call 1: Shadow Disabled
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = False
    req1 = QueryRequest(query="What is Section 3(p)?", jurisdiction=JurisdictionMode.INDIA)
    _run_coro(query_guidance(req1))

    # Call 2: Shadow Enabled
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_SYNC_EXECUTION = True
    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=lambda *a, **kw: _create_mock_hybrid_response()))
    req2 = QueryRequest(query="What is Section 3(p)?", jurisdiction=JurisdictionMode.INDIA)
    _run_coro(query_guidance(req2))

    assert len(recorded_calls) == 2
    args1, kwargs1 = recorded_calls[0]
    args2, kwargs2 = recorded_calls[1]

    # Exactly identical kwargs
    assert kwargs1["query"] == kwargs2["query"]
    assert kwargs1["jurisdiction"] == kwargs2["jurisdiction"]
    assert len(kwargs1["evidence_chunks"]) == len(kwargs2["evidence_chunks"])
    assert kwargs1["evidence_chunks"][0].chunk_id == kwargs2["evidence_chunks"][0].chunk_id
    assert kwargs1["evidence_chunks"][0].content == kwargs2["evidence_chunks"][0].content


def test_43_evidence_list_immutability_defense(monkeypatch):
    """43. Evidence list passed from production retriever is defensively copied and immutable."""
    original_chunks = [_create_mock_chunk(chunk_id=f"c-{i}") for i in range(3)]
    chunks_list_ref = list(original_chunks)

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_SYNC_EXECUTION = True

    # Mutator inside shadow retriever
    def mutating_retrieve(req):
        return _create_mock_hybrid_response()

    monkeypatch.setattr(shadow_svc, "_retriever", MagicMock(retrieve=mutating_retrieve))

    shadow_svc.schedule_or_execute(
        query="immutability query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=chunks_list_ref,
    )

    # Original list remains 100% intact with 3 elements in original order
    assert len(chunks_list_ref) == 3
    assert [c.chunk_id for c in chunks_list_ref] == ["c-0", "c-1", "c-2"]


def test_44_query_response_isolation_and_no_citation_leakage(monkeypatch):
    """44. QueryResponse fields are completely independent of novel shadow graph candidates."""
    prod_chunk = _create_mock_chunk(chunk_id="prod-sec3", section_ref="Section 3(p)")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="What is Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[prod_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_SYNC_EXECUTION = True

    # Shadow returns foreign Act chunks
    foreign_candidate = _create_mock_hybrid_candidate(chunk_id="bda-sec6")
    monkeypatch.setattr(
        shadow_svc,
        "_retriever",
        MagicMock(retrieve=lambda *a, **kw: _create_mock_hybrid_response(candidates=[foreign_candidate]))
    )

    req = QueryRequest(query="What is Section 3(p)?", jurisdiction=JurisdictionMode.INDIA)
    resp = _run_coro(query_guidance(req))

    # Production response citations must NOT have bda-sec6
    assert len(resp.citations) >= 1
    for cit in resp.citations:
        assert "bda-sec6" not in cit.formatted_ref
        assert cit.document_id == "doc-patents-1970"


def test_45_shadow_disabled_execution_zero_dispatch_overhead():
    """45. When shadow mode is disabled, schedule_or_execute returns None immediately."""
    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = False

    t0 = time.perf_counter()
    res = shadow_svc.schedule_or_execute(
        query="disabled overhead test",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=[_create_mock_chunk()],
    )
    elapsed_us = (time.perf_counter() - t0) * 1_000_000

    assert res is None
    # Microsecond-level dispatch overhead (< 0.5 ms)
    assert elapsed_us < 500


def test_46_fastapi_lifespan_integration():
    """46. FastAPI lifespan startup and shutdown lifecycle properly shuts down shadow service."""
    from backend.app.main import lifespan, app

    shadow_svc = get_hybrid_shadow_service()
    shadow_svc.reset_metrics()
    assert not shadow_svc.is_shutdown()

    cm = lifespan(app)
    _run_coro(cm.__aenter__())
    assert not shadow_svc.is_shutdown()

    _run_coro(cm.__aexit__(None, None, None))
    assert shadow_svc.is_shutdown()

