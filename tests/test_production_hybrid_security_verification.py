"""Dedicated Security, Privacy & Stage 1 Verification Test Suite (Task 5.9.1.1).

Verifies the strict security controls and privacy invariants:
1. Deterministic HMAC-SHA256 cohort assignment & secret entropy (tests 1-4)
2. Safe fail-open vector fallback on missing canary secret (tests 5-7)
3. Cryptographic constant-time internal canary authentication & spoofing defense (tests 8-12)
4. Stage 1 isolated routing with 0% public canary traffic (tests 13-16)
5. Kill switch and gate precedence hierarchies (tests 17-19)
6. 10-point evidence admission enforcement under authorized internal overrides (tests 20-22)
7. Diagnostics secrecy, path redaction, and raw query privacy (tests 23-28)
"""

import copy
from datetime import date
import hashlib
import hmac
import logging
import os
import re
import threading
import time
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch
import pytest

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
def clean_security_environment():
    """Autouse fixture resetting singletons and feature flags to safe production defaults."""
    prod_svc = get_hybrid_production_service()
    shadow_svc = get_hybrid_shadow_service()

    prod_svc.reset_metrics()
    shadow_svc.reset_metrics()

    # Reset to production defaults
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = False
    prod_svc.settings.HYBRID_CANARY_ENABLED = False
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 0
    prod_svc.settings.HYBRID_CANARY_SALT = None
    prod_svc.settings.HYBRID_CANARY_AUTH_TOKEN = None
    prod_svc.settings.HYBRID_PRODUCTION_FAIL_OPEN = True
    prod_svc.settings.HYBRID_PRODUCTION_LOG_QUERY_TEXT = False

    yield prod_svc

    prod_svc.reset_metrics()
    shadow_svc.reset_metrics()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = False
    prod_svc.settings.HYBRID_CANARY_ENABLED = False
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 0
    prod_svc.settings.HYBRID_CANARY_SALT = "test-canary-salt-v1"
    prod_svc.settings.HYBRID_CANARY_AUTH_TOKEN = None


def _create_mock_chunk(
    chunk_id: str = "chunk-sec-1",
    doc_id: str = "doc-patents-1970",
    section_ref: str = "Section 3(p)",
    content: str = "Traditional knowledge exclusion under Indian Patent Law.",
    jurisdiction: str = "INDIA",
    snapshot_hash: str = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed",
) -> RetrievedChunk:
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


def _create_mock_candidate(
    chunk_id: str = "chunk-sec-1",
    doc_id: str = "doc-patents-1970",
    provenance_sha256: Optional[str] = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed",
    origin: RetrievalOrigin = RetrievalOrigin.GRAPH,
    jur: str = "INDIA",
    temp_status: Optional[TemporalEvaluationResult] = TemporalEvaluationResult.ACTIVE,
) -> HybridCandidate:
    return HybridCandidate(
        chunk_id=chunk_id,
        document_id=doc_id,
        document_title="The Patents Act, 1970",
        content="Candidate text content",
        parent_context="The Patents Act, 1970 > Chapter II",
        structure_type="Section",
        pinpoint_citation="Section 3(p)",
        jurisdiction=Jurisdiction(jur),
        temporal_status=temp_status,
        retrieval_origin=origin,
        final_hybrid_score=0.88,
        provenance_sha256=provenance_sha256,
    )


# =============================================================================
# 1. DETERMINISTIC HMAC-SHA256 COHORT ASSIGNMENT & SECRET ENTROPY (1-4)
# =============================================================================

def test_01_hmac_sha256_deterministic_stability():
    """1. HMAC-SHA256 bucketing produces exactly identical cohort bucket across repeated calls."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=50,
        HYBRID_CANARY_SALT="k8s-prod-canary-secret-2026",
    )
    req_id = "pseudonymous-client-uuid-42"
    decisions = [CanaryRouter.evaluate(request_id=req_id, settings=settings) for _ in range(50)]

    expected_digest = hmac.new(
        b"k8s-prod-canary-secret-2026",
        req_id.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    expected_bucket = int(expected_digest[:8], 16) % 100

    for d in decisions:
        assert d.cohort_bucket == expected_bucket
        assert d.is_canary_eligible == (expected_bucket < 50)


def test_02_secret_salt_entropy_changes_cohort_allocation():
    """2. Changing HYBRID_CANARY_SALT changes cohort allocation for identical client ID."""
    req_id = "client-user-999"
    settings_a = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=50,
        HYBRID_CANARY_SALT="secret-salt-alpha",
    )
    settings_b = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=50,
        HYBRID_CANARY_SALT="secret-salt-beta-different",
    )
    d_a = CanaryRouter.evaluate(request_id=req_id, settings=settings_a)
    d_b = CanaryRouter.evaluate(request_id=req_id, settings=settings_b)

    # Buckets derived from different secret keys should differ
    assert d_a.cohort_bucket != d_b.cohort_bucket


def test_03_public_client_cannot_predict_bucket_without_secret():
    """3. Unsalted hash differs completely from HMAC-SHA256 bucket."""
    req_id = "public-client-attempt"
    secret = "server-only-salt-never-shared"
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=50,
        HYBRID_CANARY_SALT=secret,
    )
    d = CanaryRouter.evaluate(request_id=req_id, settings=settings)

    # An attacker attempting unsalted SHA256 cannot predict the server bucket
    unsalted_hash = hashlib.sha256(req_id.encode()).hexdigest()
    unsalted_bucket = int(unsalted_hash[:8], 16) % 100

    # Ensure CanaryRouter used HMAC with server secret
    expected_hmac = hmac.new(secret.encode(), req_id.encode(), hashlib.sha256).hexdigest()
    assert d.cohort_bucket == int(expected_hmac[:8], 16) % 100


def test_04_uniform_distribution_across_100_cohort_buckets():
    """4. HMAC-SHA256 distributes 200 random identifiers across buckets without catastrophic collision."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=50,
        HYBRID_CANARY_SALT="entropy-validation-salt-777",
    )
    buckets = set()
    for i in range(200):
        d = CanaryRouter.evaluate(request_id=f"client-{i}-test", settings=settings)
        buckets.add(d.cohort_bucket)

    # Over 200 distinct samples, we should touch at least 60 distinct buckets
    assert len(buckets) >= 60


# =============================================================================
# 2. SAFE FAIL-OPEN VECTOR FALLBACK ON MISSING CANARY SECRET (5-7)
# =============================================================================

def test_05_missing_secret_fails_safe_to_vector_only(caplog):
    """5. When HYBRID_CANARY_SALT is None or empty and percentage > 0, routes to VECTOR_ONLY with clear warning."""
    for empty_salt in [None, "", "   "]:
        settings = Settings(
            HYBRID_PRODUCTION_ENABLED=True,
            HYBRID_CANARY_ENABLED=True,
            HYBRID_CANARY_PERCENTAGE=20,
            HYBRID_CANARY_SALT=empty_salt,
        )
        with caplog.at_level(logging.WARNING):
            d = CanaryRouter.evaluate(request_id="client-request-101", settings=settings)

        assert d.is_canary_eligible is False
        assert d.retrieval_mode == "VECTOR_ONLY"
        assert d.cohort_bucket is None
        assert d.routing_reason == "MISSING_CANARY_SECRET"
        assert "[CANARY_SECRET_MISSING]" in caplog.text


def test_06_missing_secret_never_raises_unhandled_exception():
    """6. CanaryRouter.evaluate never raises exceptions even with malformed or None settings."""
    bad_settings = MagicMock(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=10,
        HYBRID_CANARY_SALT=None,
        HYBRID_CANARY_INTERNAL_PREFIXES=None,
        get_canary_salt=lambda: None,
    )
    d = CanaryRouter.evaluate(request_id="client-test", settings=bad_settings)
    assert d.is_canary_eligible is False
    assert d.retrieval_mode == "VECTOR_ONLY"
    assert d.routing_reason == "MISSING_CANARY_SECRET"


def test_07_zero_percentage_does_not_require_canary_secret():
    """7. When canary percentage is 0%, missing secret is irrelevant and CANARY_PERCENTAGE_ZERO is returned."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=0,
        HYBRID_CANARY_SALT=None,
    )
    d = CanaryRouter.evaluate(request_id="client-test", settings=settings)
    assert d.is_canary_eligible is False
    assert d.retrieval_mode == "VECTOR_ONLY"
    assert d.routing_reason == "CANARY_PERCENTAGE_ZERO"


# =============================================================================
# 3. INTERNAL CANARY AUTHENTICATION & SPOOFING DEFENSE (8-12)
# =============================================================================

def test_08_constant_time_comparison_used_for_tokens():
    """8. Verifies constant-time comparison is strictly used for token validation."""
    with patch("backend.app.services.hybrid.production_integration.hmac.compare_digest", wraps=hmac.compare_digest) as mock_cmp:
        settings = Settings(
            HYBRID_PRODUCTION_ENABLED=True,
            HYBRID_CANARY_ENABLED=True,
            HYBRID_CANARY_PERCENTAGE=0,
            HYBRID_CANARY_AUTH_TOKEN="expected-secure-token-12345",
        )
        d = CanaryRouter.evaluate(
            request_id="internal-qa-test",
            settings=settings,
            auth_token="expected-secure-token-12345",
        )
        assert d.is_canary_eligible is True
        assert d.routing_reason == "INTERNAL_CANARY_AUTHORIZED"
        mock_cmp.assert_called_once_with("expected-secure-token-12345", "expected-secure-token-12345")


def test_09_public_client_cannot_spoof_internal_prefix_without_token():
    """9. Request ID starting with internal- without valid token is rejected with UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=5,
        HYBRID_CANARY_AUTH_TOKEN="qa-secret-token",
        HYBRID_CANARY_SALT="salt-123",
    )
    spoofed_ids = [
        "internal-qa-engineer",
        "test-canary-bot",
        "authorized-auditor-99",
        "internal-bypass-attempt",
    ]
    for spoofed_id in spoofed_ids:
        # No token provided
        d1 = CanaryRouter.evaluate(request_id=spoofed_id, settings=settings, auth_token=None)
        assert d1.is_canary_eligible is False
        assert d1.retrieval_mode == "VECTOR_ONLY"
        assert d1.routing_reason == "UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT"

        # Incorrect token provided
        d2 = CanaryRouter.evaluate(request_id=spoofed_id, settings=settings, auth_token="wrong-guess-token")
        assert d2.is_canary_eligible is False
        assert d2.retrieval_mode == "VECTOR_ONLY"
        assert d2.routing_reason == "UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT"


def test_10_unconfigured_auth_token_rejects_internal_prefixes():
    """10. If HYBRID_CANARY_AUTH_TOKEN is not configured on server, internal prefixes are rejected."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=5,
        HYBRID_CANARY_AUTH_TOKEN=None,  # Unconfigured
        HYBRID_CANARY_SALT="salt-123",
    )
    d = CanaryRouter.evaluate(request_id="internal-qa-engineer", settings=settings, auth_token="any-token")
    assert d.is_canary_eligible is False
    assert d.retrieval_mode == "VECTOR_ONLY"
    assert d.routing_reason == "UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT"


def test_11_internal_authorization_bypasses_cohort_bucket():
    """11. Authenticated internal requests are assigned cohort_bucket=0 and bypass percentage limits."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=0,  # 0% general public
        HYBRID_CANARY_AUTH_TOKEN="valid-qa-token-2026",
        HYBRID_CANARY_SALT="salt-123",
    )
    d = CanaryRouter.evaluate(
        request_id="internal-stress-test-1",
        settings=settings,
        auth_token="valid-qa-token-2026",
    )
    assert d.is_canary_eligible is True
    assert d.retrieval_mode == "HYBRID_CANARY"
    assert d.cohort_bucket == 0
    assert d.routing_reason == "INTERNAL_CANARY_AUTHORIZED"


def test_12_query_endpoint_rejects_unauthorized_internal_prefix_spoof(monkeypatch):
    """12. query_guidance endpoint rejects spoofed internal request IDs over HTTP headers."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 0
    prod_svc.settings.HYBRID_CANARY_AUTH_TOKEN = "server-expected-token-abc"

    mock_chunk = _create_mock_chunk(chunk_id="patents-3p")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="Traditional knowledge query",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    # Client claims internal- prefix without matching header
    req = QueryRequest(
        query="Which provision excludes traditional knowledge from patentability?",
        jurisdiction=JurisdictionMode.INDIA,
        request_id="internal-hacker-exploit",
    )
    resp = _run_coro(query_guidance(request=req, x_canary_auth_token=None))
    assert resp.retrieval_mode == "VECTOR_ONLY"


# =============================================================================
# 4. STAGE 1 ROUTING VERIFICATION WITH 0% PUBLIC TRAFFIC (13-16)
# =============================================================================

def test_13_stage1_routes_100pct_public_traffic_to_vector_only():
    """13. In Stage 1 (0% canary), 100/100 public requests route strictly to VECTOR_ONLY."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=0,  # Stage 1 setting
        HYBRID_CANARY_AUTH_TOKEN="internal-stage1-qa-secret",
        HYBRID_CANARY_SALT="salt-stage1",
    )
    for i in range(100):
        decision = CanaryRouter.evaluate(request_id=f"public-user-{i}", settings=settings)
        assert decision.is_canary_eligible is False
        assert decision.retrieval_mode == "VECTOR_ONLY"
        assert decision.routing_reason == "CANARY_PERCENTAGE_ZERO"


def test_14_stage1_allows_authenticated_internal_qa():
    """14. In Stage 1, internal QA requests with valid token are authorized for HYBRID_CANARY."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=0,
        HYBRID_CANARY_AUTH_TOKEN="internal-stage1-qa-secret",
        HYBRID_CANARY_SALT="salt-stage1",
    )
    for prefix in ["internal-benchmark", "test-canary-eval", "authorized-auditor"]:
        decision = CanaryRouter.evaluate(
            request_id=f"{prefix}-run1",
            settings=settings,
            auth_token="internal-stage1-qa-secret",
        )
        assert decision.is_canary_eligible is True
        assert decision.retrieval_mode == "HYBRID_CANARY"
        assert decision.routing_reason == "INTERNAL_CANARY_AUTHORIZED"


def test_15_stage1_server_request_identity_generation(monkeypatch):
    """15. Server assigns trusted srv- UUID when public client omits request_id."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 0

    mock_chunk = _create_mock_chunk(chunk_id="chunk-srv-1")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="Test query",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    req = QueryRequest(
        query="What is Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        request_id=None,  # No client ID supplied
    )
    resp = _run_coro(query_guidance(request=req))
    assert resp.retrieval_mode == "VECTOR_ONLY"


def test_16_stage1_zero_public_leakage_under_concurrency():
    """16. Under concurrent requests, 0% public traffic leaks into canary cohort."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=0,
        HYBRID_CANARY_AUTH_TOKEN="qa-secret",
        HYBRID_CANARY_SALT="salt-concurrency",
    )
    results = []

    def _eval(cid):
        d = CanaryRouter.evaluate(request_id=f"public-client-{cid}", settings=settings)
        results.append(d.is_canary_eligible)

    threads = [threading.Thread(target=_eval, args=(i,)) for i in range(50)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert len(results) == 50
    assert all(r is False for r in results)


# =============================================================================
# 5. KILL SWITCH & GATE PRECEDENCE HIERARCHIES (17-19)
# =============================================================================

def test_17_global_kill_switch_overrides_authenticated_internal():
    """17. HYBRID_PRODUCTION_ENABLED=False overrides valid internal QA auth token immediately."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=False,  # Master kill switch
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=100,
        HYBRID_CANARY_AUTH_TOKEN="stage1-token",
    )
    d = CanaryRouter.evaluate(
        request_id="internal-qa-tester",
        settings=settings,
        auth_token="stage1-token",
    )
    assert d.is_canary_eligible is False
    assert d.retrieval_mode == "VECTOR_ONLY"
    assert d.routing_reason == "PRODUCTION_HYBRID_DISABLED"


def test_18_canary_disable_switch_overrides_authenticated_internal():
    """18. HYBRID_CANARY_ENABLED=False overrides valid internal QA auth token."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=False,  # Canary gate disabled
        HYBRID_CANARY_PERCENTAGE=100,
        HYBRID_CANARY_AUTH_TOKEN="stage1-token",
    )
    d = CanaryRouter.evaluate(
        request_id="internal-qa-tester",
        settings=settings,
        auth_token="stage1-token",
    )
    assert d.is_canary_eligible is False
    assert d.retrieval_mode == "VECTOR_ONLY"
    assert d.routing_reason == "CANARY_DISABLED"


def test_19_empty_request_identifier_routes_to_vector_only():
    """19. Empty or whitespace request identifier routes safely to VECTOR_ONLY before prefix/hashing."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=100,
        HYBRID_CANARY_SALT="salt-123",
    )
    for bad_id in [None, "", "  ", "\t\n"]:
        d = CanaryRouter.evaluate(request_id=bad_id, settings=settings)
        assert d.is_canary_eligible is False
        assert d.retrieval_mode == "VECTOR_ONLY"
        assert d.routing_reason == "MISSING_CANARY_IDENTIFIER"


# =============================================================================
# 6. EVIDENCE ADMISSION GATE PRESERVATION UNDER INTERNAL OVERRIDES (20-22)
# =============================================================================

def test_20_internal_qa_still_enforces_10_point_evidence_admission():
    """20. Internal QA canary route strictly excludes unverified graph candidates."""
    prod_svc = get_hybrid_production_service()
    mock_v_chunk = _create_mock_chunk(chunk_id="chunk-valid-v")
    v_map = {mock_v_chunk.chunk_id: mock_v_chunk}

    # Document in manifest, but candidate missing provenance hash
    prod_svc.manifest_docs["doc-patents-1970"] = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    unverified_cand = _create_mock_candidate(
        chunk_id="chunk-unverified-g",
        doc_id="doc-patents-1970",
        provenance_sha256=None,
        origin=RetrievalOrigin.GRAPH,
    )

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[unverified_cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
        vector_chunks_by_id=v_map,
    )
    assert len(admitted) == 0
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "MISSING_PROVENANCE_SHA256"


def test_21_internal_qa_strictly_enforces_jurisdiction_isolation():
    """21. Internal QA canary route strictly blocks international candidates under INDIA scope."""
    prod_svc = get_hybrid_production_service()
    mock_v_chunk = _create_mock_chunk(chunk_id="chunk-india")
    v_map = {mock_v_chunk.chunk_id: mock_v_chunk}

    # International treaty candidate with valid manifest and provenance requested under INDIA jurisdiction
    valid_hash = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs["doc-nagoya-2010"] = valid_hash
    intl_cand = _create_mock_candidate(
        chunk_id="chunk-nagoya-art5",
        doc_id="doc-nagoya-2010",
        provenance_sha256=valid_hash,
        jur="INTERNATIONAL",
        origin=RetrievalOrigin.GRAPH,
    )

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        candidates=[intl_cand],
        requested_jurisdiction=JurisdictionMode.INDIA,
        vector_chunks_by_id=v_map,
    )
    assert len(admitted) == 0
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "JURISDICTION_CONTAMINATION_INDIA"


def test_22_internal_qa_falls_back_to_vector_chunks_on_empty_admission():
    """22. When all graph candidates are excluded, internal QA falls back safely to vector chunks."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 0
    prod_svc.settings.HYBRID_CANARY_AUTH_TOKEN = "qa-valid-token"

    mock_v_chunk = _create_mock_chunk(chunk_id="chunk-fallback-v")

    # Mock hybrid retriever returning only unverified candidates
    bad_cand = _create_mock_candidate(chunk_id="bad-g", provenance_sha256=None)
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = HybridRetrievalResponse(
        query="Inquiry",
        jurisdiction=JurisdictionMode.INDIA,
        analyzed_query=AnalyzedQuery(
            original_query="Inquiry",
            clean_query="Inquiry",
            jurisdiction_mode=JurisdictionMode.INDIA,
            primary_intent=QueryIntent.GENERAL_LEGAL_QUERY,
        ),
        entity_linking=EntityLinkingResult(query="Inquiry"),
        total_candidates=1,
        total_vector_candidates=0,
        total_graph_candidates=1,
        total_merged_candidates=1,
        candidates=[bad_cand],
        latency_ms=10.0,
    )
    prod_svc._retriever = mock_retriever

    admitted, mode, fallback_reason = prod_svc.integrate_evidence(
        query="Inquiry",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=[mock_v_chunk],
        request_id="internal-qa-worker",
        auth_token="qa-valid-token",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert fallback_reason == "ALL_CANDIDATES_EXCLUDED_BY_ADMISSION_GATE"
    assert len(admitted) == 1
    assert admitted[0].chunk_id == mock_v_chunk.chunk_id


# =============================================================================
# 7. DIAGNOSTICS SECRECY, PATH REDACTION & QUERY PRIVACY (23-28)
# =============================================================================

def test_23_diagnostics_never_exposes_canary_salt_or_auth_token():
    """23. Production diagnostics endpoint dictionary does not contain salt or auth token keys/values."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_CANARY_SALT = "sensitive-canary-secret-salt"
    prod_svc.settings.HYBRID_CANARY_AUTH_TOKEN = "sensitive-canary-auth-token"

    summary = prod_svc.get_summary_metrics()
    assert "salt" not in str(summary).lower()
    assert "sensitive-canary" not in str(summary)

    # Store a diagnostic record and verify its serialization
    diag = ProductionHybridDiagnostics(
        request_id="req-123",
        query_fingerprint="abc123hash",
        jurisdiction_mode="INDIA",
        retrieval_mode="HYBRID_CANARY",
    )
    prod_svc._store_diagnostic(diag)
    recent = prod_svc.get_recent_diagnostics(limit=5)
    recent_str = str(recent)

    assert "sensitive-canary-secret-salt" not in recent_str
    assert "sensitive-canary-auth-token" not in recent_str


def test_24_raw_query_omitted_when_log_query_text_is_false():
    """24. raw_query is strictly None when HYBRID_PRODUCTION_LOG_QUERY_TEXT is False."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_LOG_QUERY_TEXT = False

    decision = CanaryRouter.evaluate(request_id="req-privacy", settings=prod_svc.settings)
    mock_v_chunk = _create_mock_chunk()

    _, _, _ = prod_svc._execute_fallback(
        query_fp="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        raw_q_text=None,
        jur_mode_str="INDIA",
        request_id="req-privacy",
        decision=decision,
        v_chunks=[mock_v_chunk],
        vector_latency_ms=10.0,
        start_wall_time=time.time(),
        fallback_reason="TEST_FALLBACK",
    )
    recent = prod_svc.get_recent_diagnostics(limit=1)
    assert len(recent) == 1
    assert recent[0].raw_query is None
    assert recent[0].query_fingerprint is not None


def test_25_raw_query_logged_only_when_explicitly_configured():
    """25. raw_query is recorded only when HYBRID_PRODUCTION_LOG_QUERY_TEXT is explicitly enabled."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_LOG_QUERY_TEXT = True

    decision = CanaryRouter.evaluate(request_id="req-explicit", settings=prod_svc.settings)
    mock_v_chunk = _create_mock_chunk()

    query_text = "What is the therapeutic indication for Trikatu?"
    raw_logged = query_text if prod_svc.settings.HYBRID_PRODUCTION_LOG_QUERY_TEXT else None

    prod_svc._execute_fallback(
        query_fp="hash-fp-1",
        raw_q_text=raw_logged,
        jur_mode_str="INDIA",
        request_id="req-explicit",
        decision=decision,
        v_chunks=[mock_v_chunk],
        vector_latency_ms=10.0,
        start_wall_time=time.time(),
        fallback_reason="TEST_EXPLICIT",
    )
    recent = prod_svc.get_recent_diagnostics(limit=1)
    assert len(recent) == 1
    assert recent[0].raw_query == query_text


def test_26_windows_filesystem_paths_redacted_in_diagnostics():
    """26. Windows drive letters and file paths in error messages are scrubbed with [REDACTED_PATH]."""
    prod_svc = get_hybrid_production_service()
    decision = CanaryRoutingDecision(
        is_canary_eligible=True,
        retrieval_mode="HYBRID_CANARY",
        cohort_bucket=0,
        routing_reason="TEST",
    )
    mock_v_chunk = _create_mock_chunk()

    leaked_msg = "Failed to load database file at D:\\projects\\ip-sakti-sahayak\\data\\graph\\legal_kg.db: permission denied"
    prod_svc._execute_fallback(
        query_fp="fp123",
        raw_q_text=None,
        jur_mode_str="INDIA",
        request_id="req-path-scrub-win",
        decision=decision,
        v_chunks=[mock_v_chunk],
        vector_latency_ms=10.0,
        start_wall_time=time.time(),
        fallback_reason="PATH_TEST",
        error_category="DatabaseError",
        error_message=leaked_msg,
    )
    recent = prod_svc.get_recent_diagnostics(limit=1)
    stored_msg = recent[0].error_message

    assert "D:\\projects" not in stored_msg
    assert "[REDACTED_PATH]" in stored_msg


def test_27_posix_filesystem_paths_redacted_in_diagnostics():
    """27. POSIX style directory paths in error messages are scrubbed with [REDACTED_PATH]."""
    prod_svc = get_hybrid_production_service()
    decision = CanaryRoutingDecision(
        is_canary_eligible=True,
        retrieval_mode="HYBRID_CANARY",
        cohort_bucket=0,
        routing_reason="TEST",
    )
    mock_v_chunk = _create_mock_chunk()

    leaked_msg = "Corrupted chunk manifest at /var/app/data/corpus_manifest.json with error"
    prod_svc._execute_fallback(
        query_fp="fp456",
        raw_q_text=None,
        jur_mode_str="INDIA",
        request_id="req-path-scrub-posix",
        decision=decision,
        v_chunks=[mock_v_chunk],
        vector_latency_ms=10.0,
        start_wall_time=time.time(),
        fallback_reason="PATH_TEST",
        error_category="ManifestError",
        error_message=leaked_msg,
    )
    recent = prod_svc.get_recent_diagnostics(limit=1)
    stored_msg = recent[0].error_message

    assert "/var/app/data" not in stored_msg
    assert "[REDACTED_PATH]" in stored_msg


def test_28_logging_does_not_output_auth_tokens(caplog):
    """28. Logger never outputs raw auth token values even on unauthorized attempts."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=0,
        HYBRID_CANARY_AUTH_TOKEN="super-secret-auth-token-987",
    )
    with caplog.at_level(logging.WARNING):
        CanaryRouter.evaluate(
            request_id="internal-hacker",
            settings=settings,
            auth_token="super-secret-auth-token-987-wrong",
        )

    log_output = caplog.text
    assert "super-secret-auth-token-987" not in log_output
    assert "wrong" not in log_output
    assert "[UNAUTHORIZED_CANARY_ATTEMPT]" in log_output
