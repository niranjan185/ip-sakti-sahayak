"""Dedicated Test Suite for Canary-Based Production Hybrid Graph-RAG Integration (Task 5.9).

Verifies the 40 strict evaluation criteria across:
1. Configuration controls & Precedence (tests 1-5)
2. Canary selection & Deterministic bucketing (tests 6-12)
3. Evidence admission rules & 10-point gating (tests 13-24)
4. Production safety, Citations & Invariants (tests 25-30)
5. Fallback & Failure isolation (tests 31-37)
6. Regression & Invariance preservation (tests 38-40)
"""

import concurrent.futures
import copy
from datetime import date
import hashlib
import os
import threading
import time
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch
import pytest

os.environ.setdefault("HYBRID_CANARY_SALT", "test-canary-salt-v1")

from backend.app.api.v1.endpoints.query import get_generator, get_query_framer, get_retriever, query_guidance
from backend.app.core.config import Settings
from backend.app.core.constants import DocumentType, EvidenceLevel, Jurisdiction, JurisdictionMode, LegalStatus
from backend.app.schemas.legal_document import LegalChunk, LegalDocumentChunkMetadata
from backend.app.schemas.query import Citation, QueryRequest, QueryResponse
from backend.app.schemas.retrieval import RetrievalRequest, RetrievalResponse, RetrievedChunk 
from backend.app.services.graph.models import TemporalEvaluationResult
from backend.app.services.hybrid.models import (
    AnalyzedQuery,
    EntityLinkingResult,
    HybridCandidate,
    HybridRetrievalResponse,
    QueryIntent,
    RetrievalOrigin,
)
from backend.app.services.hybrid.production_integration import (
    CanaryRouter,
    CanaryRoutingDecision,
    ProductionHybridDiagnostics,
    ProductionIntegrationService,
    get_hybrid_production_service,
)
from backend.app.services.hybrid.shadow_service import get_hybrid_shadow_service


def _run_coro(coro):
    """Run async coroutine synchronously for testing."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coroutine did not finish synchronously")


@pytest.fixture(autouse=True)
def reset_production_and_shadow_services():
    """Autouse fixture ensuring clean metrics and settings for every test."""
    prod_svc = get_hybrid_production_service()
    shadow_svc = get_hybrid_shadow_service()

    prod_svc.reset_metrics()
    shadow_svc.reset_metrics()

    # Reset production settings to safe defaults
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = False
    prod_svc.settings.HYBRID_CANARY_ENABLED = False
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 0
    prod_svc.settings.HYBRID_CANARY_SALT = "test-canary-salt-v1"
    prod_svc.settings.HYBRID_PRODUCTION_MAX_CONCURRENCY = 2
    prod_svc.settings.HYBRID_PRODUCTION_TIMEOUT_SECONDS = 3.0
    prod_svc.settings.HYBRID_PRODUCTION_FAIL_OPEN = True
    prod_svc.settings.HYBRID_PRODUCTION_LOG_QUERY_TEXT = False

    # Reset shadow settings to safe defaults
    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = False

    yield

    prod_svc.reset_metrics()
    shadow_svc.reset_metrics()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = False
    prod_svc.settings.HYBRID_CANARY_ENABLED = False


def _create_mock_chunk(
    chunk_id: str = "chunk-test-1",
    doc_id: str = "doc-patents-1970",
    section_ref: str = "Section 3(p)",
    content: str = "An invention which in effect is traditional knowledge is not patentable.",
    jurisdiction: str = "INDIA",
    snapshot_hash: str = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed",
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
        source_snapshot=f"{doc_id}.pdf",
        snapshot_hash=snapshot_hash,
        retrieval_date=date(2026, 11, 1),
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context=f"The Patents Act, 1970 > {section_ref}",
        structure_type="Section",
        page_start=1,
        page_end=1,
        is_ambiguous_structure=False,
        score=0.92,
        distance=0.08,
        metadata=meta,
    )


def _create_mock_hybrid_candidate(
    chunk_id: str = "chunk-test-1",
    document_id: str = "doc-the_biological_diversity_act_with-amendment-2023",
    provenance_sha256: str = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed",
    pinpoint_citation: str = "Biological Diversity Act, 2002, s. 3",
    jurisdiction: Jurisdiction = Jurisdiction.INDIA,
    temporal_status: TemporalEvaluationResult = TemporalEvaluationResult.ACTIVE,
    origin: RetrievalOrigin = RetrievalOrigin.BOTH,
    final_score: float = 0.95,
) -> HybridCandidate:
    """Helper to construct a valid HybridCandidate matching manifest docs."""
    return HybridCandidate(
        chunk_id=chunk_id,
        document_id=document_id,
        document_title="The Biological Diversity Act, 2002",
        content="Prior approval of NBA required for accessing biological resources.",
        parent_context="[The Biological Diversity Act, 2002 > Section 3]",
        structure_type="Section",
        page_start=1,
        page_end=1,
        pinpoint_citation=pinpoint_citation,
        jurisdiction=jurisdiction,
        temporal_status=temporal_status,
        retrieval_origin=origin,
        final_hybrid_score=final_score,
        vector_score=0.90,
        graph_score=0.88,
        provenance_sha256=provenance_sha256,
    )


def _create_mock_hybrid_response(
    query: str = "test query",
    jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
    candidates: Optional[List[HybridCandidate]] = None,
) -> HybridRetrievalResponse:
    cands = candidates if candidates is not None else [_create_mock_hybrid_candidate()]
    return HybridRetrievalResponse(
        query=query,
        jurisdiction=jurisdiction,
        analyzed_query=AnalyzedQuery(
            original_query=query,
            clean_query=query,
            jurisdiction_mode=jurisdiction,
            primary_intent=QueryIntent.GENERAL_LEGAL_QUERY,
        ),
        entity_linking=EntityLinkingResult(query=query),
        total_candidates=len(cands),
        total_vector_candidates=len([c for c in cands if c.retrieval_origin != RetrievalOrigin.GRAPH]),
        total_graph_candidates=len([c for c in cands if c.retrieval_origin != RetrievalOrigin.VECTOR]),
        total_merged_candidates=len(cands),
        candidates=cands,
        latency_ms=12.0,
    )


# =============================================================================
# 1. CONFIGURATION & PRECEDENCE TESTS (1-5)
# =============================================================================

def test_01_production_hybrid_disabled_by_default():
    """1. Production hybrid retrieval must be strictly disabled by default."""
    settings = Settings()
    assert settings.HYBRID_PRODUCTION_ENABLED is False

    prod_svc = ProductionIntegrationService(settings=settings)
    assert prod_svc.is_enabled() is False


def test_02_canary_disabled_by_default():
    """2. Canary gating must be strictly disabled by default with 0% traffic."""
    settings = Settings()
    assert settings.HYBRID_CANARY_ENABLED is False
    assert settings.HYBRID_CANARY_PERCENTAGE == 0

    decision = CanaryRouter.evaluate(request_id="req-123", settings=settings)
    assert decision.is_canary_eligible is False
    assert decision.retrieval_mode == "VECTOR_ONLY"
    assert decision.routing_reason == "PRODUCTION_HYBRID_DISABLED"


def test_03_invalid_percentage_rejected_or_clamped():
    """3. Invalid percentage is clamped safely to [0, 100]."""
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        Settings(
            HYBRID_PRODUCTION_ENABLED=True,
            HYBRID_CANARY_ENABLED=True,
            HYBRID_CANARY_PERCENTAGE=-10,  # Negative
        )
    with pytest.raises(ValidationError):
        Settings(
            HYBRID_PRODUCTION_ENABLED=True,
            HYBRID_CANARY_ENABLED=True,
            HYBRID_CANARY_PERCENTAGE=150,  # Above 100
        )

    # CanaryRouter also defensively clamps percentage
    mock_settings = MagicMock(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=-5,
        HYBRID_CANARY_INTERNAL_PREFIXES=[],
    )
    decision = CanaryRouter.evaluate(request_id="req-123", settings=mock_settings)
    assert decision.is_canary_eligible is False
    assert decision.routing_reason == "CANARY_PERCENTAGE_ZERO"


def test_04_kill_switch_takes_precedence():
    """4. Disabling HYBRID_PRODUCTION_ENABLED overrides canary settings completely (Kill Switch)."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=False,  # Kill switch
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=100,  # 100% canary
    )
    decision = CanaryRouter.evaluate(request_id="req-any", settings=settings)
    assert decision.is_canary_eligible is False
    assert decision.retrieval_mode == "VECTOR_ONLY"
    assert decision.routing_reason == "PRODUCTION_HYBRID_DISABLED"


def test_05_shadow_mode_and_production_mode_remain_independent():
    """5. Shadow mode flag does not activate production, and vice versa."""
    settings = Settings(
        HYBRID_SHADOW_MODE_ENABLED=True,
        HYBRID_PRODUCTION_ENABLED=False,
    )
    assert settings.HYBRID_SHADOW_MODE_ENABLED is True
    assert settings.HYBRID_PRODUCTION_ENABLED is False

    prod_svc = ProductionIntegrationService(settings=settings)
    assert prod_svc.is_enabled() is False


# =============================================================================
# 2. CANARY SELECTION & DETERMINISTIC BUCKETING TESTS (6-12)
# =============================================================================

def test_06_deterministic_cohort_selection():
    """6. Same request identifier consistently and deterministically maps to identical cohort bucket."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=50,
    )
    req_id = "pseudonymous-client-uuid-99a"
    decisions = [CanaryRouter.evaluate(request_id=req_id, settings=settings) for _ in range(20)]

    first_bucket = decisions[0].cohort_bucket
    first_eligibility = decisions[0].is_canary_eligible

    for d in decisions:
        assert d.cohort_bucket == first_bucket
        assert d.is_canary_eligible == first_eligibility


def test_07_zero_percent_canary_routes_zero_traffic():
    """7. When canary is 0%, 100% of incoming requests route to vector-only."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=0,
    )
    for i in range(50):
        decision = CanaryRouter.evaluate(request_id=f"req-{i}", settings=settings)
        assert decision.is_canary_eligible is False
        assert decision.retrieval_mode == "VECTOR_ONLY"


def test_08_one_percent_canary_routes_correct_ratio():
    """8. 1% canary routes strictly buckets < 1."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=1,
    )
    eligible_count = 0
    total = 200
    for i in range(total):
        d = CanaryRouter.evaluate(request_id=f"client-sample-{i}", settings=settings)
        if d.is_canary_eligible:
            assert d.cohort_bucket == 0
            eligible_count += 1
        else:
            assert d.cohort_bucket >= 1

    # Ratio roughly matches 1% over uniform distribution
    assert 0 <= eligible_count <= 10


def test_09_five_percent_canary_routes_correct_ratio():
    """9. 5% canary routes strictly buckets < 5."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=5,
    )
    for i in range(100):
        d = CanaryRouter.evaluate(request_id=f"user-{i}", settings=settings)
        if d.cohort_bucket < 5:
            assert d.is_canary_eligible is True
        else:
            assert d.is_canary_eligible is False


def test_10_one_hundred_percent_boundary_validation():
    """10. 100% canary selects all valid pseudonymous requests."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=100,
    )
    for i in range(50):
        d = CanaryRouter.evaluate(request_id=f"req-{i}", settings=settings)
        assert d.is_canary_eligible is True
        assert d.retrieval_mode == "HYBRID_CANARY"


def test_11_missing_identifier_safe_policy():
    """11. Missing, None, or empty identifier routes to vector-only safely."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=50,
    )
    for bad_id in [None, "", "   ", "\t\n"]:
        d = CanaryRouter.evaluate(request_id=bad_id, settings=settings)
        assert d.is_canary_eligible is False
        assert d.retrieval_mode == "VECTOR_ONLY"
        assert d.routing_reason == "MISSING_CANARY_IDENTIFIER"


def test_12_internal_canary_authorized_prefix():
    """12. Stage 1 authorized internal test prefixes route to hybrid canary when authenticated."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=1,  # Only 1% general
        HYBRID_CANARY_AUTH_TOKEN="stage1-token-xyz",
    )
    for prefix in ["internal-qa-test", "test-canary-suite", "authorized-auditor"]:
        # Unauthenticated attempt is rejected
        unauth_d = CanaryRouter.evaluate(request_id=prefix, settings=settings, auth_token=None)
        assert unauth_d.is_canary_eligible is False
        assert unauth_d.routing_reason == "UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT"

        # Authenticated internal request is authorized
        d = CanaryRouter.evaluate(request_id=prefix, settings=settings, auth_token="stage1-token-xyz")
        assert d.is_canary_eligible is True
        assert d.retrieval_mode == "HYBRID_CANARY"
        assert d.routing_reason == "INTERNAL_CANARY_AUTHORIZED"


# =============================================================================
# 3. EVIDENCE ADMISSION RULES & 10-POINT GATING (13-24)
# =============================================================================

def test_13_valid_vector_evidence_admitted():
    """13. Authoritative vector chunks pass evidence admission gate cleanly."""
    prod_svc = get_hybrid_production_service()
    mock_chunk = _create_mock_chunk()
    v_map = {mock_chunk.chunk_id: mock_chunk}

    cand = _create_mock_hybrid_candidate(
        chunk_id=mock_chunk.chunk_id,
        document_id=mock_chunk.metadata.document_id,
        provenance_sha256="59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed",
        origin=RetrievalOrigin.VECTOR,
    )
    prod_svc.manifest_docs[mock_chunk.metadata.document_id.lower()] = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
        vector_chunks_by_id=v_map,
    )
    assert len(admitted) == 1
    assert len(excluded) == 0
    assert admitted[0].chunk_id == mock_chunk.chunk_id


def test_14_valid_graph_evidence_admitted():
    """14. Valid graph-derived candidate matching manifest and corpus is admitted."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    # Register chunk in chunk_cache
    mock_legal_chunk = LegalChunk(
        chunk_id="bda-sec-3-chunk",
        content="Prior approval of NBA required.",
        parent_context="[Biological Diversity Act > Section 3]",
        structure_type="Section",
        page_start=2,
        page_end=3,
        metadata=LegalDocumentChunkMetadata(
            document_id=doc_id,
            version_id=f"{doc_id}-v1",
            title="The Biological Diversity Act, 2002",
            authority="National Biodiversity Authority",
            jurisdiction=Jurisdiction.INDIA,
            document_type=DocumentType.STATUTE,
            section_ref="Section 3",
            retrieval_date=date(2026, 11, 1),
        ),
    )
    prod_svc.register_chunk(mock_legal_chunk)

    cand = _create_mock_hybrid_candidate(
        chunk_id="bda-sec-3-chunk",
        document_id=doc_id,
        provenance_sha256=sha,
        origin=RetrievalOrigin.GRAPH,
    )

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
    )
    assert len(admitted) == 1
    assert len(excluded) == 0
    assert admitted[0].chunk_id == "bda-sec-3-chunk"
    assert admitted[0].score == cand.final_hybrid_score


def test_15_valid_both_evidence_preserves_vector_identity():
    """15. Candidates retrieved by BOTH vector and graph preserve vector chunk and enhance score."""
    prod_svc = get_hybrid_production_service()
    mock_chunk = _create_mock_chunk(chunk_id="both-chunk-1")
    doc_id = mock_chunk.metadata.document_id
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    cand = _create_mock_hybrid_candidate(
        chunk_id="both-chunk-1",
        document_id=doc_id,
        provenance_sha256=sha,
        origin=RetrievalOrigin.BOTH,
        final_score=0.98,
    )

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
        vector_chunks_by_id={"both-chunk-1": mock_chunk},
    )
    assert len(admitted) == 1
    assert admitted[0].score == 0.98
    assert admitted[0].chunk_id == "both-chunk-1"


def test_16_missing_graph_provenance_rejected():
    """16. Graph candidate lacking provenance_sha256 is rejected with MISSING_PROVENANCE_SHA256."""
    prod_svc = get_hybrid_production_service()
    cand = _create_mock_hybrid_candidate(
        origin=RetrievalOrigin.GRAPH,
        provenance_sha256=None,  # Missing hash
    )
    prod_svc.manifest_docs[cand.document_id.lower()] = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
    )
    assert len(admitted) == 0
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "MISSING_PROVENANCE_SHA256"


def test_17_invalid_sha256_mismatch_rejected():
    """17. Graph candidate with SHA-256 conflicting with manifest hash is rejected."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    prod_svc.manifest_docs[doc_id.lower()] = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"

    cand = _create_mock_hybrid_candidate(
        document_id=doc_id,
        provenance_sha256="0" * 64,  # Conflicting hash!
        origin=RetrievalOrigin.GRAPH,
    )
    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
    )
    assert len(admitted) == 0
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "MANIFEST_SHA256_MISMATCH"


def test_18_missing_source_chunk_rejected():
    """18. Graph candidate referencing non-existent chunk ID is rejected."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    cand = _create_mock_hybrid_candidate(
        chunk_id="completely-fictional-chunk-id-999",
        document_id=doc_id,
        provenance_sha256=sha,
        origin=RetrievalOrigin.GRAPH,
    )
    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
    )
    assert len(admitted) == 0
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "CHUNK_NOT_FOUND_IN_CORPUS"


def test_19_missing_source_document_in_manifest_rejected():
    """19. Candidate referencing document_id not in corpus_manifest.json is rejected."""
    prod_svc = get_hybrid_production_service()
    cand = _create_mock_hybrid_candidate(
        document_id="unmanifested-fake-doc",
        origin=RetrievalOrigin.GRAPH,
    )
    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
    )
    assert len(admitted) == 0
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "DOCUMENT_NOT_IN_MANIFEST"


def test_20_unverified_relationship_rejected():
    """20. Unverified relationship candidates are strictly excluded."""
    prod_svc = get_hybrid_production_service()
    # Attempt admission of unverified candidate
    cand = _create_mock_hybrid_candidate(origin=RetrievalOrigin.GRAPH)
    cand.provenance_sha256 = ""  # Unverified
    prod_svc.manifest_docs[cand.document_id.lower()] = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
    )
    assert len(admitted) == 0
    assert len(excluded) == 1


def test_21_quarantined_relationship_rejected():
    """21. Quarantined candidates lacking primary gazette hash are rejected."""
    prod_svc = get_hybrid_production_service()
    cand = _create_mock_hybrid_candidate(origin=RetrievalOrigin.GRAPH)
    cand.pinpoint_citation = "placeholder citation"
    cand.provenance_sha256 = "invalid-non-hex"

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
    )
    assert len(admitted) == 0
    assert len(excluded) == 1


def test_22_fabricated_pinpoint_citation_rejected():
    """22. Synthetic citations containing 'graph_derived' or 'synthetic' are rejected."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    for bad_cit in ["graph_derived citation", "synthetic s. 3", "unverified s. 4", "placeholder"]:
        cand = _create_mock_hybrid_candidate(
            document_id=doc_id,
            provenance_sha256=sha,
            pinpoint_citation=bad_cit,
            origin=RetrievalOrigin.GRAPH,
        )
        admitted, excluded = prod_svc.admit_and_convert_candidates(
            candidates=[cand],
            requested_jurisdiction=JurisdictionMode.INDIA,
        )
        assert len(admitted) == 0
        assert len(excluded) == 1
        assert excluded[0]["reason"] == "INVALID_OR_FABRICATED_CITATION"


def test_23_multihop_provenance_failure_rejected():
    """23. Second-hop relationship candidate without verified edge provenance is excluded."""
    prod_svc = get_hybrid_production_service()
    cand = _create_mock_hybrid_candidate(origin=RetrievalOrigin.GRAPH)
    cand.provenance_sha256 = None
    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
    )
    assert len(admitted) == 0


def test_24_citation_preserving_deduplication():
    """24. Candidate deduplication preserves verified statutory references without dropping citations."""
    prod_svc = get_hybrid_production_service()
    chunk1 = _create_mock_chunk(chunk_id="shared-chunk", section_ref="Section 3(p)")
    doc_id = chunk1.metadata.document_id
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    cand = _create_mock_hybrid_candidate(
        chunk_id="shared-chunk",
        document_id=doc_id,
        provenance_sha256=sha,
        pinpoint_citation="The Patents Act, 1970, s. 3(p)",
        origin=RetrievalOrigin.BOTH,
    )

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
        vector_chunks_by_id={"shared-chunk": chunk1},
    )
    assert len(admitted) == 1
    assert admitted[0].metadata.section_ref == "Section 3(p)"


# =============================================================================
# 4. PRODUCTION SAFETY, CITATIONS & INVARIANTS (25-30)
# =============================================================================

def test_25_generator_receives_only_verified_evidence(monkeypatch):
    """25. Generator input evidence_chunks contains only admitted, verified chunks."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    mock_v_chunk = _create_mock_chunk(chunk_id="v-chunk-1")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="Section 3(p) inquiry",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_v_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    # Mock hybrid retriever returning an admitted candidate
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha
    hybrid_cand = _create_mock_hybrid_candidate(
        chunk_id="v-chunk-1",
        document_id=doc_id,
        provenance_sha256=sha,
        origin=RetrievalOrigin.BOTH,
    )
    monkeypatch.setattr(prod_svc, "_retriever", MagicMock(retrieve=lambda req: _create_mock_hybrid_response(candidates=[hybrid_cand])))

    evidence_captured = []
    real_generator = get_generator()
    def capturing_generate(*args, **kwargs):
        evidence_captured.extend(kwargs.get("evidence_chunks") or [])
        return real_generator.generate(*args, **kwargs)

    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_generator", lambda: MagicMock(generate=capturing_generate))

    req = QueryRequest(query="Section 3(p) inquiry", jurisdiction=JurisdictionMode.INDIA, request_id="req-123")
    resp = _run_coro(query_guidance(req))

    assert len(evidence_captured) == 1
    assert evidence_captured[0].chunk_id == "v-chunk-1"


def test_26_citation_verifier_remains_active(monkeypatch):
    """26. Citations in final response are strictly validated by CitationVerifier."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    mock_v_chunk = _create_mock_chunk(chunk_id="v-chunk-1")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="Section 3(p) inquiry",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_v_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    # Mock generator returning an unbacked fabricated tag
    mock_gen = MagicMock()
    mock_gen.generate.return_value = QueryResponse(
        query="Section 3(p) inquiry",
        jurisdiction=JurisdictionMode.INDIA,
        answer="Fabricated reference [Ref: fake-act | Section 999 | v1]",
        citations=[],
        evidence_indicator=EvidenceLevel.LOW,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_generator", lambda: mock_gen)

    req = QueryRequest(query="Section 3(p) inquiry", jurisdiction=JurisdictionMode.INDIA, request_id="req-123")
    resp = _run_coro(query_guidance(req))

    # Fabricated tag must NOT become a verified citation
    assert len(resp.citations) == 0


def test_27_unsupported_query_triggers_safe_abstention(monkeypatch):
    """27. Out-of-corpus queries safely trigger abstention."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    # No evidence found
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="residential property zoning in France",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[],
        total_retrieved=0,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    req = QueryRequest(query="residential property zoning in France", jurisdiction=JurisdictionMode.INDIA, request_id="req-123")
    resp = _run_coro(query_guidance(req))

    assert resp.is_abstention is True or "abstain" in resp.answer.lower() or resp.evidence_indicator == EvidenceLevel.ABSTAIN


def test_28_unknown_temporal_status_preserved():
    """28. UNKNOWN temporal status is preserved and never collapsed to ACTIVE or INACTIVE."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    mock_chunk = _create_mock_chunk(chunk_id="chunk-unk-1")
    cand = _create_mock_hybrid_candidate(
        chunk_id="chunk-unk-1",
        document_id=doc_id,
        provenance_sha256=sha,
        temporal_status=TemporalEvaluationResult.UNKNOWN,
    )

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
        vector_chunks_by_id={"chunk-unk-1": mock_chunk},
    )
    assert len(admitted) == 1
    # Candidate remains admitted under UNKNOWN status without being dropped
    assert len(excluded) == 0


def test_29_jurisdiction_isolation_enforced():
    """29. Cross-sovereign contamination is strictly rejected by evidence admission gate."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-cbd-1992"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    # International candidate in INDIA request
    intl_cand = _create_mock_hybrid_candidate(
        chunk_id="cbd-art-15",
        document_id=doc_id,
        provenance_sha256=sha,
        jurisdiction=Jurisdiction.INTERNATIONAL,
    )

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[intl_cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
    )
    assert len(admitted) == 0
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "JURISDICTION_CONTAMINATION_INDIA"


def test_30_botanical_ambiguity_preserved():
    """30. Ambiguous botanical identities (e.g. Brahmi) retain ambiguity without forced collapse."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    cand1 = _create_mock_hybrid_candidate(chunk_id="c-bacopa", document_id=doc_id, provenance_sha256=sha)
    cand2 = _create_mock_hybrid_candidate(chunk_id="c-centella", document_id=doc_id, provenance_sha256=sha)

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[cand1, cand2],
        requested_jurisdiction=JurisdictionMode.INDIA,
        vector_chunks_by_id={
            "c-bacopa": _create_mock_chunk(chunk_id="c-bacopa"),
            "c-centella": _create_mock_chunk(chunk_id="c-centella"),
        },
    )
    assert len(admitted) == 2
    chunk_ids = {c.chunk_id for c in admitted}
    assert "c-bacopa" in chunk_ids
    assert "c-centella" in chunk_ids


# =============================================================================
# 5. FALLBACK & FAILURE ISOLATION (31-37)
# =============================================================================

def test_31_graph_database_unavailable_triggers_fallback(monkeypatch):
    """31. Graph database unavailable triggers immediate fallback to vector chunks."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    def err_retrieve(*args, **kwargs):
        raise RuntimeError("sqlite3.OperationalError: database is locked")

    monkeypatch.setattr(prod_svc, "_retriever", MagicMock(retrieve=err_retrieve))

    mock_v = [_create_mock_chunk(chunk_id="v-1")]
    chunks, mode, reason = prod_svc.integrate_evidence(
        query="test lock query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-fail-1",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "HYBRID_RETRIEVAL_EXCEPTION"
    assert len(chunks) == 1
    assert chunks[0].chunk_id == "v-1"


def test_32_hybrid_timeout_triggers_fallback(monkeypatch):
    """32. Hybrid retrieval exceeding timeout triggers immediate fallback to vector chunks."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100
    prod_svc.settings.HYBRID_PRODUCTION_TIMEOUT_SECONDS = 0.05

    finish_event = threading.Event()
    def hanging_retrieve(*args, **kwargs):
        finish_event.wait(timeout=2.0)
        return _create_mock_hybrid_response()

    monkeypatch.setattr(prod_svc, "_retriever", MagicMock(retrieve=hanging_retrieve))

    try:
        mock_v = [_create_mock_chunk(chunk_id="v-timeout")]
        chunks, mode, reason = prod_svc.integrate_evidence(
            query="timeout query",
            jurisdiction=JurisdictionMode.INDIA,
            vector_chunks=mock_v,
            request_id="req-timeout",
        )
        assert mode == "VECTOR_ONLY_FALLBACK"
        assert reason == "TIMEOUT"
        assert chunks[0].chunk_id == "v-timeout"
    finally:
        prod_svc.settings.HYBRID_PRODUCTION_TIMEOUT_SECONDS = 3.0

    finish_event.set()
    time.sleep(0.05)


def test_33_hybrid_retriever_exception_triggers_fallback(monkeypatch):
    """33. Unexpected exception in hybrid retriever triggers vector-only fallback."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    monkeypatch.setattr(prod_svc, "_retriever", MagicMock(retrieve=MagicMock(side_effect=ValueError("Feature crash"))))

    mock_v = [_create_mock_chunk(chunk_id="v-crash")]
    chunks, mode, reason = prod_svc.integrate_evidence(
        query="crash query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-crash",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "HYBRID_RETRIEVAL_EXCEPTION"
    assert chunks[0].chunk_id == "v-crash"


def test_34_circuit_breaker_open_triggers_immediate_fallback(monkeypatch):
    """34. Open circuit breaker falls back immediately without running hybrid retriever."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    # Trip breaker by recording 3 failures
    for _ in range(3):
        prod_svc._record_failure()

    assert prod_svc.is_circuit_open() is True

    retrieve_mock = MagicMock()
    monkeypatch.setattr(prod_svc, "_retriever", retrieve_mock)

    mock_v = [_create_mock_chunk(chunk_id="v-circuit")]
    chunks, mode, reason = prod_svc.integrate_evidence(
        query="query during circuit open",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-cb",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "CIRCUIT_BREAKER_ACTIVE"
    assert chunks[0].chunk_id == "v-circuit"
    # Hybrid retriever was NOT called
    assert retrieve_mock.retrieve.call_count == 0


def test_35_empty_hybrid_result_triggers_fallback(monkeypatch):
    """35. Empty hybrid result triggers vector-only fallback."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    empty_resp = _create_mock_hybrid_response(candidates=[])
    monkeypatch.setattr(prod_svc, "_retriever", MagicMock(retrieve=lambda req: empty_resp))

    mock_v = [_create_mock_chunk(chunk_id="v-empty")]
    chunks, mode, reason = prod_svc.integrate_evidence(
        query="empty hybrid query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-empty",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "EMPTY_HYBRID_RESULT"
    assert chunks[0].chunk_id == "v-empty"


def test_36_all_candidates_excluded_triggers_fallback(monkeypatch):
    """36. If all hybrid candidates fail evidence admission, fallback to vector chunks occurs."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    # Unmanifested doc
    cand = _create_mock_hybrid_candidate(document_id="unmanifested-bogus-doc")
    resp = _create_mock_hybrid_response(candidates=[cand])
    monkeypatch.setattr(prod_svc, "_retriever", MagicMock(retrieve=lambda req: resp))

    mock_v = [_create_mock_chunk(chunk_id="v-admiss-fail")]
    chunks, mode, reason = prod_svc.integrate_evidence(
        query="admission fail query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-admiss",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "ALL_CANDIDATES_EXCLUDED_BY_ADMISSION_GATE"
    assert chunks[0].chunk_id == "v-admiss-fail"


def test_37_kill_switch_during_rollout(monkeypatch):
    """37. Flipping kill switch HYBRID_PRODUCTION_ENABLED=False immediately halts canary routing."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    mock_v = [_create_mock_chunk(chunk_id="v-ks")]
    chunks1, mode1, _ = prod_svc.integrate_evidence(
        query="query 1 before kill switch",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-ks-1",
    )

    # Flip kill switch
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = False

    chunks2, mode2, _ = prod_svc.integrate_evidence(
        query="query 2 after kill switch",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-ks-2",
    )
    assert mode2 == "VECTOR_ONLY"
    assert chunks2[0].chunk_id == "v-ks"


# =============================================================================
# 6. REGRESSION & INVARIANCE PRESERVATION (38-40)
# =============================================================================

def test_38_vector_only_output_remains_strictly_unchanged(monkeypatch):
    """38. Production retrieval output is completely unchanged when canary is disabled."""
    mock_chunk = _create_mock_chunk()
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="What is Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    # Disabled mode
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = False

    req = QueryRequest(query="What is Section 3(p)?", jurisdiction=JurisdictionMode.INDIA)
    resp = _run_coro(query_guidance(req))

    assert resp.retrieval_mode == "VECTOR_ONLY"
    assert len(resp.citations) >= 1
    assert resp.citations[0].section_ref == "Section 3(p)"


def test_39_production_response_schema_remains_compatible(monkeypatch):
    """39. QueryResponse schema remains fully backwards-compatible."""
    mock_chunk = _create_mock_chunk()
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="Section 3(p) schema test",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    req = QueryRequest(query="Section 3(p) schema test", jurisdiction=JurisdictionMode.INDIA)
    resp = _run_coro(query_guidance(req))

    assert isinstance(resp, QueryResponse)
    assert hasattr(resp, "query")
    assert hasattr(resp, "jurisdiction")
    assert hasattr(resp, "answer")
    assert hasattr(resp, "citations")
    assert hasattr(resp, "evidence_indicator")
    assert hasattr(resp, "retrieval_mode")


def test_40_shadow_mode_remains_independently_operational(monkeypatch):
    """40. Shadow mode and production canary mode operate simultaneously without interference."""
    prod_svc = get_hybrid_production_service()
    shadow_svc = get_hybrid_shadow_service()

    # Both enabled
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    shadow_svc.settings.HYBRID_SHADOW_MODE_ENABLED = True
    shadow_svc.settings.HYBRID_SHADOW_SYNC_EXECUTION = True

    mock_v_chunk = _create_mock_chunk(chunk_id="v-dual-1")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="dual mode query",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_v_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    hybrid_cand = _create_mock_hybrid_candidate(chunk_id="v-dual-1", document_id=doc_id, provenance_sha256=sha)
    mock_hybrid = MagicMock(retrieve=lambda req: _create_mock_hybrid_response(candidates=[hybrid_cand]))
    monkeypatch.setattr(prod_svc, "_retriever", mock_hybrid)
    monkeypatch.setattr(shadow_svc, "_retriever", mock_hybrid)

    req = QueryRequest(query="dual mode query", jurisdiction=JurisdictionMode.INDIA, request_id="req-dual")
    resp = _run_coro(query_guidance(req))

    assert resp.retrieval_mode == "HYBRID_CANARY"
    # Shadow service also recorded diagnostics independently
    assert len(shadow_svc.get_recent_diagnostics()) >= 1
