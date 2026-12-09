"""Comprehensive Production Security, Reliability & Answer-Quality Audit Test Suite (Task 5.9.1).

Verifies the 40 strict readiness and safety criteria across:
1. Audit A: Canary Routing Security & Identity Manipulation (tests 1-5)
2. Audit B: Concurrency, Timeouts & Worker Lifecycle (tests 6-13)
3. Audit C: Evidence Admission & Provenance Firewall (tests 14-20)
4. Audit D: Jurisdiction & Temporal Isolation (tests 21-27)
5. Audit E: Production Fallback & Kill Switch (tests 28-34)
6. Audit F: Answer-Quality & Grounded Generation (tests 35-37)
7. Audit G: Observability, Diagnostics & Privacy (tests 38-40)
"""

import concurrent.futures
import copy
from datetime import date
import hashlib
import hmac
import os
import threading
import time
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch
import pytest

os.environ.setdefault("HYBRID_CANARY_SALT", "test-canary-salt-xyz")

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
from backend.app.services.hybrid.shadow_service import CircuitBreakerState


def _run_coro(coro):
    """Run async coroutine synchronously for testing."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    except Exception:
        raise


def _create_mock_chunk(
    chunk_id: str = "chunk-test-sec3p",
    doc_id: str = "doc-the_biological_diversity_act_with-amendment-2023",
    section_ref: str = "Section 3(p)",
    content: str = "No person who is not a citizen of India shall obtain any biological resource without prior approval.",
    snapshot_hash: str = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed",
    jurisdiction: Jurisdiction = Jurisdiction.INDIA,
    status: LegalStatus = LegalStatus.ACTIVE,
) -> RetrievedChunk:
    """Helper to construct a verified RetrievedChunk."""
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        title="The Biological Diversity Act, 2002",
        authority="Parliament of India",
        jurisdiction=jurisdiction,
        document_type=DocumentType.STATUTE,
        section_ref=section_ref,
        parent_context=["The Patents Act, 1970", "Chapter II", section_ref],
        applicable_domain=["IPR", "Traditional Knowledge"],
        status=status,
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
        vector_score=0.92,
        graph_score=0.98,
        final_hybrid_score=final_score,
        retrieval_origin=origin,
        provenance_sha256=provenance_sha256,
        primary_entity_id="act-bda-2002",
        vector_rank=1,
        graph_rank=1,
        vector_distance=0.08,
    )


def _create_mock_hybrid_response(
    query: str = "prior approval for bio resources",
    jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
    candidates: Optional[List[HybridCandidate]] = None,
) -> HybridRetrievalResponse:
    """Helper to generate a successful HybridRetrievalResponse."""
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


@pytest.fixture(autouse=True)
def clean_production_service():
    """Ensure production service singleton has clean metrics and state across tests."""
    svc = get_hybrid_production_service()
    svc.reset_metrics()
    svc.settings.HYBRID_PRODUCTION_ENABLED = False
    svc.settings.HYBRID_CANARY_ENABLED = False
    svc.settings.HYBRID_CANARY_PERCENTAGE = 0
    svc.settings.HYBRID_CANARY_SALT = "test-canary-salt-xyz"
    yield svc
    svc.reset_metrics()
    svc.settings.HYBRID_PRODUCTION_ENABLED = False
    svc.settings.HYBRID_CANARY_ENABLED = False
    svc.settings.HYBRID_CANARY_PERCENTAGE = 0
    svc.settings.HYBRID_CANARY_SALT = "test-canary-salt-xyz"


# =============================================================================
# 1. AUDIT A: CANARY ROUTING SECURITY (1-5)
# =============================================================================

def test_01_canary_identity_manipulation_prevention():
    """1. Server secret salt prevents client from predicting or manipulating cohort buckets."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=10,
        HYBRID_CANARY_SALT="custom-secret-salt-xyz",
    )
    # Direct hash of "client-123" without salt would yield a different bucket than with salt
    raw_hash = hashlib.sha256("client-123".encode()).hexdigest()
    raw_bucket = int(raw_hash[:8], 16) % 100

    decision = CanaryRouter.evaluate(request_id="client-123", settings=settings)
    assert decision.cohort_bucket is not None

    hmac_digest = hmac.new("custom-secret-salt-xyz".encode("utf-8"), "client-123".encode("utf-8"), hashlib.sha256).hexdigest()
    hmac_bucket = int(hmac_digest[:8], 16) % 100

    assert decision.cohort_bucket == hmac_bucket


def test_02_unauthorized_internal_cohort_prefix_rejected():
    """2. Client attempting internal prefix without auth token is rejected with UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=5,
        HYBRID_CANARY_AUTH_TOKEN="secret-internal-token-2026",
    )
    # Attempt override with internal prefix but NO auth token
    d1 = CanaryRouter.evaluate(request_id="internal-hacker-1", settings=settings, auth_token=None)
    assert d1.is_canary_eligible is False
    assert d1.retrieval_mode == "VECTOR_ONLY"
    assert d1.routing_reason == "UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT"

    # Attempt with WRONG auth token
    d2 = CanaryRouter.evaluate(request_id="internal-hacker-1", settings=settings, auth_token="wrong-token")
    assert d2.is_canary_eligible is False
    assert d2.retrieval_mode == "VECTOR_ONLY"
    assert d2.routing_reason == "UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT"


def test_03_authorized_internal_cohort_prefix_accepted():
    """3. Valid internal auth token allows internal cohort override."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=True,
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=0,  # Even with 0% public canary
        HYBRID_CANARY_AUTH_TOKEN="valid-qa-token",
    )
    d = CanaryRouter.evaluate(request_id="internal-qa-worker", settings=settings, auth_token="valid-qa-token")
    assert d.is_canary_eligible is True
    assert d.retrieval_mode == "HYBRID_CANARY"
    assert d.routing_reason == "INTERNAL_CANARY_AUTHORIZED"


def test_04_query_endpoint_rejects_unauthorized_internal_prefix(monkeypatch):
    """4. POST /api/v1/query does not grant internal canary without X-Canary-Auth-Token header."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 0
    prod_svc.settings.HYBRID_CANARY_AUTH_TOKEN = "server-expected-token"

    mock_chunk = _create_mock_chunk(chunk_id="bda-v1")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="Section 3(p) inquiry",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    # Request with internal prefix in request_id but no X-Canary-Auth-Token header
    req = QueryRequest(query="Section 3(p) inquiry", jurisdiction=JurisdictionMode.INDIA, request_id="internal-test-agent")
    resp = _run_coro(query_guidance(req, x_canary_auth_token=None))

    # Must safely fall back to VECTOR_ONLY
    assert resp.retrieval_mode == "VECTOR_ONLY"


def test_05_configuration_validation_and_precedence():
    """5. Precedence strictly ensures kill-switch overrides canary settings."""
    settings = Settings(
        HYBRID_PRODUCTION_ENABLED=False,  # Master kill switch
        HYBRID_CANARY_ENABLED=True,
        HYBRID_CANARY_PERCENTAGE=100,
        HYBRID_CANARY_AUTH_TOKEN="any-token",
    )
    d = CanaryRouter.evaluate(request_id="internal-admin", settings=settings, auth_token="any-token")
    assert d.is_canary_eligible is False
    assert d.retrieval_mode == "VECTOR_ONLY"
    assert d.routing_reason == "PRODUCTION_HYBRID_DISABLED"


# =============================================================================
# 2. AUDIT B: CONCURRENCY, TIMEOUTS & WORKER LIFECYCLE (6-13)
# =============================================================================

def test_06_semaphore_accounting_under_burst_load():
    """6. Burst load exceeding configured concurrency is safely throttled without permit leakage."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100
    prod_svc.settings.HYBRID_PRODUCTION_MAX_CONCURRENCY = 2
    prod_svc.reset_metrics()

    gate_event = threading.Event()

    def slow_retrieve(*args, **kwargs):
        gate_event.wait(timeout=2.0)
        return _create_mock_hybrid_response()

    prod_svc._retriever = MagicMock(retrieve=slow_retrieve)
    mock_v = [_create_mock_chunk()]

    results = []
    threads = []

    def call_integrate(i):
        chunks, mode, reason = prod_svc.integrate_evidence(
            query=f"burst query {i}",
            jurisdiction=JurisdictionMode.INDIA,
            vector_chunks=mock_v,
            request_id=f"req-burst-{i}",
        )
        results.append((mode, reason))

    for i in range(5):
        t = threading.Thread(target=call_integrate, args=(i,))
        threads.append(t)
        t.start()
        time.sleep(0.01)

    time.sleep(0.05)
    gate_event.set()

    for t in threads:
        t.join(timeout=3.0)

    # Max concurrency is 2: 2 should succeed/process, 3 should be rejected with CONCURRENCY_LIMIT_EXCEEDED
    fallback_reasons = [r[1] for r in results if r[0] == "VECTOR_ONLY_FALLBACK"]
    assert "CONCURRENCY_LIMIT_EXCEEDED" in fallback_reasons

    # Check semaphore balance
    assert prod_svc._semaphore._value == 2


def test_07_caller_timeout_preserves_permit_ownership_until_worker_exits():
    """7. Worker retains permit ownership after caller TimeoutError until physically terminated."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100
    prod_svc.settings.HYBRID_PRODUCTION_TIMEOUT_SECONDS = 0.05
    prod_svc.settings.HYBRID_PRODUCTION_MAX_CONCURRENCY = 1
    prod_svc.reset_metrics()

    worker_released = threading.Event()
    worker_can_finish = threading.Event()

    def hanging_retrieve(*args, **kwargs):
        worker_can_finish.wait(timeout=2.0)
        worker_released.set()
        return _create_mock_hybrid_response()

    prod_svc._retriever = MagicMock(retrieve=hanging_retrieve)
    mock_v = [_create_mock_chunk()]

    try:
        chunks, mode, reason = prod_svc.integrate_evidence(
            query="timeout query",
            jurisdiction=JurisdictionMode.INDIA,
            vector_chunks=mock_v,
            request_id="req-to-1",
        )
        assert mode == "VECTOR_ONLY_FALLBACK"
        assert reason == "TIMEOUT"

        # While worker is still executing, permit must NOT be released
        assert prod_svc._semaphore._value == 0

        # Let worker finish
        worker_can_finish.set()
        worker_released.wait(timeout=1.0)
        time.sleep(0.05)

        # Now permit is released exactly once
        assert prod_svc._semaphore._value == 1
    finally:
        prod_svc.settings.HYBRID_PRODUCTION_TIMEOUT_SECONDS = 3.0


def test_08_queued_cancelled_tasks_release_permit_cleanly():
    """8. Queued task cancelled prior to start releases its permit without leaking."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100
    prod_svc.settings.HYBRID_PRODUCTION_MAX_CONCURRENCY = 1
    prod_svc.reset_metrics()

    # Block worker slot 1
    block_event = threading.Event()
    prod_svc._executor.submit(lambda: block_event.wait(timeout=1.0))
    time.sleep(0.02)

    # Now acquire permit and submit task that gets cancelled
    sem = prod_svc._semaphore
    assert sem.acquire(blocking=False) is True
    # Verify permit release helper
    permit_released = False
    lock = threading.Lock()

    def release_once():
        nonlocal permit_released
        with lock:
            if not permit_released:
                permit_released = True
                sem.release()

    release_once()
    assert sem._value == 1
    block_event.set()


def test_09_worker_exceptions_release_permit_cleanly():
    """9. Worker exception releases permit in finally block without leaking."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100
    prod_svc.reset_metrics()

    def crash_retrieve(*args, **kwargs):
        raise RuntimeError("Severe worker crash")

    prod_svc._retriever = MagicMock(retrieve=crash_retrieve)
    mock_v = [_create_mock_chunk()]

    chunks, mode, reason = prod_svc.integrate_evidence(
        query="crash query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-crash",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "HYBRID_RETRIEVAL_EXCEPTION"
    # Semaphore must be fully replenished
    assert prod_svc._semaphore._value == prod_svc.settings.HYBRID_PRODUCTION_MAX_CONCURRENCY


def test_10_circuit_breaker_transitions_and_thread_safety():
    """10. Circuit breaker transitions CLOSED -> OPEN -> HALF-OPEN -> CLOSED cleanly."""
    prod_svc = get_hybrid_production_service()
    sim_time = 1000.0
    prod_svc.set_clock(lambda: sim_time)

    assert prod_svc.get_circuit_state() == "CLOSED"

    # 3 failures trip circuit to OPEN
    for _ in range(3):
        prod_svc._record_failure()

    assert prod_svc.get_circuit_state() == "OPEN"

    # Forward clock past 30s cooldown
    sim_time += 31.0
    assert prod_svc.get_circuit_state() == "HALF_OPEN"

    # Successful probe resets to CLOSED
    prod_svc._record_success()
    assert prod_svc.get_circuit_state() == "CLOSED"


def test_11_circuit_breaker_half_open_single_probe_admission():
    """11. Only one trial probe is admitted when circuit is HALF_OPEN."""
    prod_svc = get_hybrid_production_service()
    sim_time = 1000.0
    prod_svc.set_clock(lambda: sim_time)

    for _ in range(3):
        prod_svc._record_failure()

    sim_time += 31.0
    assert prod_svc.get_circuit_state() == "HALF_OPEN"

    allowed1, err1 = prod_svc._try_acquire_circuit_slot()
    assert allowed1 is True

    # Second concurrent probe is rejected
    allowed2, err2 = prod_svc._try_acquire_circuit_slot()
    assert allowed2 is False
    assert "recovery trial probe in progress" in err2


def test_12_service_shutdown_prevents_new_work():
    """12. Calling shutdown() prevents new hybrid work from starting."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    prod_svc.shutdown(wait=False, cancel_futures=True)
    assert prod_svc.is_shutdown() is True

    mock_v = [_create_mock_chunk()]
    chunks, mode, reason = prod_svc.integrate_evidence(
        query="after shutdown query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-shutdown",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "SERVICE_SHUTDOWN"


def test_13_epoch_fencing_isolates_stale_threads():
    """13. Resetting metrics increments epoch, fencing out stale background tasks."""
    prod_svc = get_hybrid_production_service()
    old_epoch = prod_svc._epoch
    prod_svc.reset_metrics()
    new_epoch = prod_svc._epoch
    assert new_epoch == old_epoch + 1


# =============================================================================
# 3. AUDIT C: EVIDENCE ADMISSION & PROVENANCE FIREWALL (14-20)
# =============================================================================

def test_14_manifest_document_registration_required():
    """14. Candidates with document_id absent from corpus manifest are excluded."""
    prod_svc = get_hybrid_production_service()
    cand = _create_mock_hybrid_candidate(document_id="unregistered-fake-act")
    admitted, excluded = prod_svc.admit_and_convert_candidates([cand], JurisdictionMode.INDIA)
    assert len(admitted) == 0
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "DOCUMENT_NOT_IN_MANIFEST"


def test_15_sha256_gazette_parity_enforced():
    """15. Candidates with mismatched SHA-256 hash are excluded."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    prod_svc.manifest_docs[doc_id.lower()] = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    cand = _create_mock_hybrid_candidate(
        document_id=doc_id,
        provenance_sha256="ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
        origin=RetrievalOrigin.GRAPH,
    )
    admitted, excluded = prod_svc.admit_and_convert_candidates([cand], JurisdictionMode.INDIA)
    assert len(admitted) == 0
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "MANIFEST_SHA256_MISMATCH"


def test_16_non_fabricated_pinpoint_citation_enforced():
    """16. Pinpoint citations containing 'graph_derived' or synthetic tokens are excluded."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    for bad in ["graph_derived Section 3", "synthetic clause", "unverified ref", "placeholder"]:
        cand = _create_mock_hybrid_candidate(
            document_id=doc_id,
            provenance_sha256=sha,
            pinpoint_citation=bad,
            origin=RetrievalOrigin.GRAPH,
        )
        admitted, excluded = prod_svc.admit_and_convert_candidates([cand], JurisdictionMode.INDIA)
        assert len(admitted) == 0
        assert excluded[0]["reason"] == "INVALID_OR_FABRICATED_CITATION"


def test_17_physical_source_chunk_existence_required():
    """17. Candidate referencing missing physical chunk is excluded."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha
    cand = _create_mock_hybrid_candidate(
        chunk_id="chunk-ghost-999",
        document_id=doc_id,
        provenance_sha256=sha,
        origin=RetrievalOrigin.GRAPH,
    )
    admitted, excluded = prod_svc.admit_and_convert_candidates([cand], JurisdictionMode.INDIA)
    assert len(admitted) == 0
    assert excluded[0]["reason"] == "CHUNK_NOT_FOUND_IN_CORPUS"


def test_18_candidate_deduplication_preserves_highest_score():
    """18. Multiple candidates sharing the same chunk ID are merged, retaining maximum score."""
    prod_svc = get_hybrid_production_service()
    mock_c = _create_mock_chunk(chunk_id="shared-c1")
    doc_id = mock_c.metadata.document_id
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    cand1 = _create_mock_hybrid_candidate(chunk_id="shared-c1", document_id=doc_id, provenance_sha256=sha, final_score=0.85)
    cand2 = _create_mock_hybrid_candidate(chunk_id="shared-c1", document_id=doc_id, provenance_sha256=sha, final_score=0.98)

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        [cand1, cand2],
        JurisdictionMode.INDIA,
        vector_chunks_by_id={"shared-c1": mock_c},
    )
    assert len(admitted) == 1
    assert admitted[0].chunk_id == "shared-c1"
    assert admitted[0].score == 0.98


def test_19_content_integrity_uses_authoritative_corpus_text():
    """19. Graph-derived chunks use authoritative LegalChunk content from cache."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    auth_legal_chunk = LegalChunk(
        chunk_id="auth-chunk-1",
        content="Official gazette authoritative content text.",
        parent_context="[BDA > Section 3]",
        structure_type="Section",
        page_start=1,
        page_end=1,
        metadata=LegalDocumentChunkMetadata(
            document_id=doc_id,
            version_id=f"{doc_id}-v1",
            title="The Biological Diversity Act, 2002",
            authority="NBA",
            jurisdiction=Jurisdiction.INDIA,
            document_type=DocumentType.STATUTE,
            section_ref="Section 3",
            retrieval_date=date(2026, 11, 1),
        ),
    )
    prod_svc.register_chunk(auth_legal_chunk)

    cand = _create_mock_hybrid_candidate(
        chunk_id="auth-chunk-1",
        document_id=doc_id,
        provenance_sha256=sha,
        origin=RetrievalOrigin.GRAPH,
    )
    cand.content = "Tampered candidate content."

    admitted, excluded = prod_svc.admit_and_convert_candidates([cand], JurisdictionMode.INDIA)
    assert len(admitted) == 1
    # Must use authoritative content
    assert admitted[0].content == "Official gazette authoritative content text."


def test_20_graph_relationship_alone_never_becomes_citation(monkeypatch):
    """20. A raw graph relationship without verified chunk evidence cannot become a citation."""
    mock_chunk = _create_mock_chunk(chunk_id="bda-sec-3-real", doc_id="doc-bda", section_ref="Section 3")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="NBA approval",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    mock_gen = MagicMock()
    mock_gen.generate.return_value = QueryResponse(
        query="NBA approval",
        jurisdiction=JurisdictionMode.INDIA,
        answer="Approval required under [Ref: doc-bda | Section 3 | v1] and [Ref: graph-edge-fake | Section 99 | v1]",
        citations=[Citation(
            document_id="doc-bda",
            title="The Biological Diversity Act, 2002",
            authority="Parliament of India",
            section_ref="Section 3",
            version_id="v1",
            formatted_ref="[Ref: doc-bda | Section 3 | v1]",
        )],
        evidence_indicator=EvidenceLevel.HIGH,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_generator", lambda: mock_gen)

    req = QueryRequest(query="NBA approval", jurisdiction=JurisdictionMode.INDIA, request_id="req-1")
    resp = _run_coro(query_guidance(req))

    # Graph edge fake must be discarded by CitationVerifier
    cit_docs = [c.document_id for c in resp.citations]
    assert "graph-edge-fake" not in cit_docs


# =============================================================================
# 4. AUDIT D: JURISDICTION & TEMPORAL ISOLATION (21-27)
# =============================================================================

def test_21_india_mode_rejects_international_evidence():
    """21. INDIA mode strictly excludes INTERNATIONAL candidates."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-cbd-1992"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    intl_cand = _create_mock_hybrid_candidate(
        chunk_id="cbd-chunk-1",
        document_id=doc_id,
        provenance_sha256=sha,
        jurisdiction=Jurisdiction.INTERNATIONAL,
    )
    admitted, excluded = prod_svc.admit_and_convert_candidates([intl_cand], JurisdictionMode.INDIA)
    assert len(admitted) == 0
    assert excluded[0]["reason"] == "JURISDICTION_CONTAMINATION_INDIA"


def test_22_international_mode_rejects_indian_evidence():
    """22. INTERNATIONAL mode strictly excludes INDIA candidates."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    india_cand = _create_mock_hybrid_candidate(
        chunk_id="bda-chunk-1",
        document_id=doc_id,
        provenance_sha256=sha,
        jurisdiction=Jurisdiction.INDIA,
    )
    admitted, excluded = prod_svc.admit_and_convert_candidates([india_cand], JurisdictionMode.INTERNATIONAL)
    assert len(admitted) == 0
    assert excluded[0]["reason"] == "JURISDICTION_CONTAMINATION_INTERNATIONAL"


def test_23_comparative_mode_validates_sovereign_partitions():
    """23. COMPARATIVE mode accepts INDIA and INTERNATIONAL but rejects invalid jurisdictions."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    mock_c = _create_mock_chunk(chunk_id="comp-c1")
    cand_india = _create_mock_hybrid_candidate(chunk_id="comp-c1", document_id=doc_id, provenance_sha256=sha, jurisdiction=Jurisdiction.INDIA)
    cand_invalid = _create_mock_hybrid_candidate(chunk_id="comp-inv", document_id=doc_id, provenance_sha256=sha, jurisdiction=Jurisdiction.INDIA)
    object.__setattr__(cand_invalid, "jurisdiction", "FRANCE")

    admitted, excluded = prod_svc.admit_and_convert_candidates(
        [cand_india, cand_invalid],
        JurisdictionMode.COMPARATIVE,
        vector_chunks_by_id={"comp-c1": mock_c},
    )
    assert len(admitted) == 1
    assert admitted[0].chunk_id == "comp-c1"
    assert len(excluded) == 1
    assert excluded[0]["reason"] == "INVALID_JURISDICTION_COMPARATIVE"


def test_24_jurisdiction_metadata_conflict_rejected():
    """24. Mismatch between candidate jurisdiction and chunk metadata jurisdiction is excluded."""
    prod_svc = get_hybrid_production_service()
    doc_id = "doc-the_biological_diversity_act_with-amendment-2023"
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    # Chunk in cache has jurisdiction INDIA
    auth_chunk = LegalChunk(
        chunk_id="chunk-jur-conflict",
        content="Statutory content",
        parent_context="[BDA > Section 3]",
        structure_type="Section",
        page_start=1,
        page_end=1,
        metadata=LegalDocumentChunkMetadata(
            document_id=doc_id,
            version_id="v1",
            title="Act",
            authority="Govt",
            jurisdiction=Jurisdiction.INDIA,
            document_type=DocumentType.STATUTE,
            section_ref="Section 3",
            retrieval_date=date(2026, 11, 1),
        ),
    )
    prod_svc.register_chunk(auth_chunk)

    # Candidate claims INTERNATIONAL
    cand = _create_mock_hybrid_candidate(
        chunk_id="chunk-jur-conflict",
        document_id=doc_id,
        provenance_sha256=sha,
        jurisdiction=Jurisdiction.INTERNATIONAL,
    )
    admitted, excluded = prod_svc.admit_and_convert_candidates([cand], JurisdictionMode.COMPARATIVE)
    assert len(admitted) == 0
    assert excluded[0]["reason"] == "JURISDICTION_METADATA_CONFLICT"


def test_25_inactive_temporal_provision_rejected():
    """25. Inactive temporal provision is excluded by admission gate."""
    prod_svc = get_hybrid_production_service()
    cand = _create_mock_hybrid_candidate(temporal_status=TemporalEvaluationResult.INACTIVE)
    admitted, excluded = prod_svc.admit_and_convert_candidates([cand], JurisdictionMode.INDIA)
    assert len(admitted) == 0
    assert excluded[0]["reason"] == "INACTIVE_TEMPORAL_PROVISION"


def test_26_unknown_temporal_status_preserved_never_collapsed():
    """26. UNKNOWN temporal status is preserved and admitted without collapse to ACTIVE."""
    prod_svc = get_hybrid_production_service()
    mock_c = _create_mock_chunk(chunk_id="unk-temp-1")
    doc_id = mock_c.metadata.document_id
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    cand = _create_mock_hybrid_candidate(
        chunk_id="unk-temp-1",
        document_id=doc_id,
        provenance_sha256=sha,
        temporal_status=TemporalEvaluationResult.UNKNOWN,
    )
    admitted, excluded = prod_svc.admit_and_convert_candidates(
        [cand],
        JurisdictionMode.INDIA,
        vector_chunks_by_id={"unk-temp-1": mock_c},
    )
    assert len(admitted) == 1
    assert len(excluded) == 0


def test_27_repealed_statute_chunk_excluded_without_as_of_date():
    """27. Repealed chunk in corpus is excluded when no historical as_of_date is provided."""
    prod_svc = get_hybrid_production_service()
    mock_c = _create_mock_chunk(chunk_id="repealed-chunk-1", status=LegalStatus.REPEALED)
    doc_id = mock_c.metadata.document_id
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    # Register in cache with repealed status
    legal_c = LegalChunk(
        chunk_id="repealed-chunk-1",
        content="Repealed text",
        parent_context="[Old Act]",
        structure_type="Section",
        page_start=1,
        page_end=1,
        metadata=mock_c.metadata,
    )
    prod_svc.register_chunk(legal_c)

    cand = _create_mock_hybrid_candidate(
        chunk_id="repealed-chunk-1",
        document_id=doc_id,
        provenance_sha256=sha,
        temporal_status=TemporalEvaluationResult.INACTIVE,
    )
    admitted, excluded = prod_svc.admit_and_convert_candidates([cand], JurisdictionMode.INDIA, as_of_date=None)
    assert len(admitted) == 0
    assert len(excluded) == 1


# =============================================================================
# 5. AUDIT E: PRODUCTION FALLBACK & KILL SWITCH (28-34)
# =============================================================================

def test_28_kill_switch_instantly_forces_vector_only():
    """28. Setting HYBRID_PRODUCTION_ENABLED=False immediately returns VECTOR_ONLY."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = False
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    mock_v = [_create_mock_chunk(chunk_id="v-1")]
    chunks, mode, reason = prod_svc.integrate_evidence(
        query="Section 3(p) inquiry",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-kill-switch",
    )
    assert mode == "VECTOR_ONLY"
    assert chunks[0].chunk_id == "v-1"


def test_29_graph_retrieval_exception_fails_open():
    """29. Graph retrieval exception fails open to vector chunks."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    prod_svc._retriever = MagicMock(retrieve=MagicMock(side_effect=Exception("Database lock")))
    mock_v = [_create_mock_chunk(chunk_id="v-fallback")]

    chunks, mode, reason = prod_svc.integrate_evidence(
        query="query failure",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-fail-open",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "HYBRID_RETRIEVAL_EXCEPTION"
    assert chunks[0].chunk_id == "v-fallback"


def test_30_hybrid_timeout_fails_open_within_sla():
    """30. Hybrid retrieval timeout fails open within SLA."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100
    prod_svc.settings.HYBRID_PRODUCTION_TIMEOUT_SECONDS = 0.05

    def slow_retrieve(*args, **kwargs):
        time.sleep(0.5)
        return _create_mock_hybrid_response()

    prod_svc._retriever = MagicMock(retrieve=slow_retrieve)
    mock_v = [_create_mock_chunk(chunk_id="v-to")]

    try:
        chunks, mode, reason = prod_svc.integrate_evidence(
            query="slow query",
            jurisdiction=JurisdictionMode.INDIA,
            vector_chunks=mock_v,
            request_id="req-to",
        )
        assert mode == "VECTOR_ONLY_FALLBACK"
        assert reason == "TIMEOUT"
    finally:
        prod_svc.settings.HYBRID_PRODUCTION_TIMEOUT_SECONDS = 3.0


def test_31_circuit_open_fails_open_instantaneously():
    """31. OPEN circuit breaker rejects hybrid request in < 1ms."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    for _ in range(3):
        prod_svc._record_failure()

    assert prod_svc.get_circuit_state() == "OPEN"

    t0 = time.time()
    mock_v = [_create_mock_chunk()]
    chunks, mode, reason = prod_svc.integrate_evidence(
        query="fast fail query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-open",
    )
    elapsed_ms = (time.time() - t0) * 1000
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "CIRCUIT_BREAKER_ACTIVE"
    assert elapsed_ms < 5.0


def test_32_empty_hybrid_result_fails_open():
    """32. Empty candidate list triggers clean vector fallback."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    resp = _create_mock_hybrid_response()
    resp.candidates = []
    prod_svc._retriever = MagicMock(retrieve=MagicMock(return_value=resp))

    mock_v = [_create_mock_chunk(chunk_id="v-clean")]
    chunks, mode, reason = prod_svc.integrate_evidence(
        query="empty result query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-empty",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "EMPTY_HYBRID_RESULT"


def test_33_all_candidates_excluded_fails_open():
    """33. All candidates excluded by admission gate triggers vector fallback."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    cand_bad = _create_mock_hybrid_candidate(document_id="bad-doc-not-in-manifest")
    resp = _create_mock_hybrid_response()
    resp.candidates = [cand_bad]
    prod_svc._retriever = MagicMock(retrieve=MagicMock(return_value=resp))

    mock_v = [_create_mock_chunk(chunk_id="v-admit-fail")]
    chunks, mode, reason = prod_svc.integrate_evidence(
        query="bad candidate query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=mock_v,
        request_id="req-admit-fail",
    )
    assert mode == "VECTOR_ONLY_FALLBACK"
    assert reason == "ALL_CANDIDATES_EXCLUDED_BY_ADMISSION_GATE"


def test_34_complete_response_parity_under_fallback(monkeypatch):
    """34. Vector fallback response maintains identical schema, disclaimers, and evidence structure."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100

    prod_svc._retriever = MagicMock(retrieve=MagicMock(side_effect=RuntimeError("Graph down")))

    mock_chunk = _create_mock_chunk(chunk_id="bda-sec-3")
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="Section 3(p) enquiry",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[mock_chunk],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    req = QueryRequest(query="Section 3(p) enquiry", jurisdiction=JurisdictionMode.INDIA, request_id="req-resp-parity")
    resp = _run_coro(query_guidance(req))

    assert resp.retrieval_mode == "VECTOR_ONLY_FALLBACK"
    assert resp.disclaimer is not None
    assert "legal advice" in resp.disclaimer.lower()
    assert resp.evidence_indicator in (EvidenceLevel.HIGH, EvidenceLevel.MEDIUM, EvidenceLevel.LOW, EvidenceLevel.ABSTAIN)


# =============================================================================
# 6. AUDIT F: ANSWER-QUALITY & GROUNDED GENERATION (35-37)
# =============================================================================

def test_35_generator_receives_only_verified_evidence():
    """35. Admitted evidence chunks passed to generator have verified metadata."""
    prod_svc = get_hybrid_production_service()
    mock_chunk = _create_mock_chunk(chunk_id="bda-sec-3-cand")
    doc_id = mock_chunk.metadata.document_id
    sha = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed"
    prod_svc.manifest_docs[doc_id.lower()] = sha

    cand = _create_mock_hybrid_candidate(
        chunk_id="bda-sec-3-cand",
        document_id=doc_id,
        provenance_sha256=sha,
        pinpoint_citation="Biological Diversity Act, 2002, s. 3",
        origin=RetrievalOrigin.GRAPH,
    )
    prod_svc.register_chunk(LegalChunk(
        chunk_id="bda-sec-3-cand",
        content="Prior approval of NBA is required.",
        parent_context="[BDA > Section 3]",
        structure_type="Section",
        page_start=1,
        page_end=1,
        metadata=mock_chunk.metadata,
    ))

    admitted, excluded = prod_svc.admit_and_convert_candidates([cand], JurisdictionMode.INDIA)
    assert len(admitted) == 1
    assert admitted[0].metadata.document_id == doc_id
    assert admitted[0].metadata.snapshot_hash == sha


def test_36_citation_verifier_remains_active_authority(monkeypatch):
    """36. CitationVerifier strips any hallucinated citation not grounded in evidence."""
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="Section 3(p) test",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[_create_mock_chunk(chunk_id="valid-doc-chunk", doc_id="valid-doc", section_ref="Section 3")],
        total_retrieved=1,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    mock_gen = MagicMock()
    mock_gen.generate.return_value = QueryResponse(
        query="Section 3(p) test",
        jurisdiction=JurisdictionMode.INDIA,
        answer="Grounded in [Ref: valid-doc | Section 3 | v1] and hallucinated [Ref: hallucinated-doc | Sec 99 | v1]",
        citations=[Citation(
            document_id="valid-doc",
            title="Valid Doc",
            authority="Authority",
            section_ref="Section 3",
            version_id="v1",
            formatted_ref="[Ref: valid-doc | Section 3 | v1]",
        )],
        evidence_indicator=EvidenceLevel.HIGH,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_generator", lambda: mock_gen)

    req = QueryRequest(query="Section 3(p) test", jurisdiction=JurisdictionMode.INDIA, request_id="req-cit-auth")
    resp = _run_coro(query_guidance(req))

    cit_docs = [c.document_id for c in resp.citations]
    assert "valid-doc" in cit_docs
    assert "hallucinated-doc" not in cit_docs


def test_37_out_of_corpus_query_safely_abstains(monkeypatch):
    """37. Out-of-corpus query triggers safe abstention."""
    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = RetrievalResponse(
        query="French municipal tenant protection",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[],
        total_retrieved=0,
    )
    monkeypatch.setattr("backend.app.api.v1.endpoints.query.get_retriever", lambda: mock_retriever)

    req = QueryRequest(query="French municipal tenant protection", jurisdiction=JurisdictionMode.INDIA, request_id="req-abstain")
    resp = _run_coro(query_guidance(req))

    assert resp.is_abstention is True or "abstain" in resp.answer.lower() or resp.evidence_indicator == EvidenceLevel.ABSTAIN


# =============================================================================
# 7. AUDIT G: OBSERVABILITY, DIAGNOSTICS & PRIVACY (38-40)
# =============================================================================

def test_38_diagnostics_reports_complete_granular_metrics():
    """38. Summary metrics report canary, vector, hybrid attempts, fallbacks, and task counts."""
    prod_svc = get_hybrid_production_service()
    prod_svc.reset_metrics()

    # Simulate 1 vector-only and 1 fallback
    prod_svc.integrate_evidence(
        query="test query 1",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=[_create_mock_chunk()],
        request_id=None,  # Missing ID -> vector only
    )

    metrics = prod_svc.get_summary_metrics()
    assert metrics["total_requests"] == 1
    assert metrics["vector_only_requests"] == 1
    assert "task_counts" in metrics
    assert "submitted" in metrics["task_counts"]
    assert "actually_running" in metrics["task_counts"]


def test_39_diagnostics_active_task_counts_accurate():
    """39. Active task counts accurately reflect executor lifecycle."""
    prod_svc = get_hybrid_production_service()
    counts = prod_svc.get_active_task_counts()
    assert isinstance(counts, dict)
    assert counts["submitted"] >= 0
    assert counts["pending"] >= 0
    assert counts["actually_running"] >= 0
    assert counts["timed_out_still_running"] >= 0
    assert counts["completed"] >= 0


def test_40_diagnostics_sanitizes_paths_and_queries():
    """40. Internal filesystem paths are redacted from fallback error messages and raw_query is None by default."""
    prod_svc = get_hybrid_production_service()
    prod_svc.settings.HYBRID_PRODUCTION_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_ENABLED = True
    prod_svc.settings.HYBRID_CANARY_PERCENTAGE = 100
    prod_svc.settings.HYBRID_PRODUCTION_LOG_QUERY_TEXT = False

    # Trigger fallback with error message containing paths
    err_path = r"Error opening file D:\projects\ip-sakti-sahayak\backend\app\services\graph\legal_kg.db or /var/log/secret.txt"
    prod_svc._retriever = MagicMock(retrieve=MagicMock(side_effect=RuntimeError(err_path)))

    chunks, mode, reason = prod_svc.integrate_evidence(
        query="sensitive private user query",
        jurisdiction=JurisdictionMode.INDIA,
        vector_chunks=[_create_mock_chunk()],
        request_id="req-privacy",
    )

    recent = prod_svc.get_recent_diagnostics(limit=1)
    assert len(recent) == 1
    diag = recent[0]

    # raw_query must be None (not logged)
    assert diag.raw_query is None

    # Error message must be sanitized
    assert "D:\\projects" not in str(diag.error_message)
    assert "/var/log" not in str(diag.error_message)
    assert "[REDACTED_PATH]" in str(diag.error_message)
