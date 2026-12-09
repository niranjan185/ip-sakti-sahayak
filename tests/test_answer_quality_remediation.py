"""Tests for Task 5.9.1.2: Answer-Quality Regression Remediation & Trusted Identity Verification.

Verifies:
1. AQ-01: Section 3(p) pinpoint ranking priority over broad statutory ontology hubs.
2. AQ-21: Preservation of independently verified vector evidence floor, preventing false abstention.
3. AQ-23, AQ-24, AQ-25: Safe abstention preservation on out-of-corpus queries.
4. Trusted Request Identity: Decoupling client request ID from server routing ID;
   ensuring public requests use server-generated identities, and unauthenticated internal
   claims cannot manipulate canary routing.
"""

import copy
import hmac
import uuid
from typing import List
import pytest
from unittest.mock import MagicMock

from backend.app.core.config import Settings, get_settings
from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.query import QueryRequest, QueryResponse
from backend.app.schemas.retrieval import RetrievalRequest, RetrievedChunk
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.hybrid.hybrid_retriever import HybridRetriever
from backend.app.services.hybrid.models import (
    HybridCandidate,
    HybridRetrievalRequest,
    RetrievalOrigin,
)
from backend.app.services.hybrid.production_integration import (
    CanaryRouter,
    CanaryRoutingDecision,
    ProductionIntegrationService,
)
from backend.app.services.hybrid.ranking import HybridRanker
from backend.app.services.retrieval.query_framing import QueryFramer
from backend.app.services.retrieval.retriever import LegalRetriever


@pytest.fixture
def clean_settings():
    s = get_settings()
    orig_prod = s.HYBRID_PRODUCTION_ENABLED
    orig_canary = s.HYBRID_CANARY_ENABLED
    orig_pct = s.HYBRID_CANARY_PERCENTAGE
    orig_timeout = getattr(s, "HYBRID_PRODUCTION_TIMEOUT_SECONDS", 3.0)
    orig_salt = getattr(s, "HYBRID_CANARY_SALT", None)
    orig_token = getattr(s, "HYBRID_CANARY_AUTH_TOKEN", None)

    s.HYBRID_PRODUCTION_ENABLED = False
    s.HYBRID_CANARY_ENABLED = False
    s.HYBRID_CANARY_PERCENTAGE = 0
    s.HYBRID_PRODUCTION_TIMEOUT_SECONDS = 5.0
    s.HYBRID_CANARY_SALT = "test-remediation-salt-v1"
    s.HYBRID_CANARY_AUTH_TOKEN = "test-secret-token-12345"
    yield s

    s.HYBRID_PRODUCTION_ENABLED = orig_prod
    s.HYBRID_CANARY_ENABLED = orig_canary
    s.HYBRID_CANARY_PERCENTAGE = orig_pct
    s.HYBRID_PRODUCTION_TIMEOUT_SECONDS = orig_timeout
    s.HYBRID_CANARY_SALT = orig_salt
    s.HYBRID_CANARY_AUTH_TOKEN = orig_token


class TestAQ01PinpointPriorityRemediation:
    """Verifies that Section 3(p) pinpoint priority is restored over broad ontology hubs."""

    def test_aq01_section_3p_ranked_first(self):
        """AQ-01 query must rank Section 3(p) at #1 above Section 4 and Section 3."""
        h_ret = HybridRetriever()
        q = "Which provision of the Patents Act excludes traditional knowledge from patentability?"
        req = HybridRetrievalRequest(query=q, jurisdiction=JurisdictionMode.INDIA, top_k=5)
        resp = h_ret.retrieve(req)

        assert len(resp.candidates) > 0, "Hybrid retriever must return candidates"
        top_cand = resp.candidates[0]
        assert "sec-3-p" in top_cand.chunk_id, (
            f"Expected Section 3(p) at rank 1, but found: {top_cand.chunk_id} ({top_cand.pinpoint_citation})"
        )
        assert "3(p)" in top_cand.pinpoint_citation
        assert top_cand.score_breakdown.get("pinpoint_bonus", 0.0) > 0.0, (
            "Expected pinpoint bonus to be applied to Section 3(p)"
        )
        assert top_cand.score_breakdown.get("raw_entity_score") == 1.0, (
            "Expected hierarchical constituent match to give raw_entity_score 1.0"
        )

    def test_aq01_end_to_end_grounded_answer(self, clean_settings):
        """End-to-end AQ-01 generation cites Section 3(p) and does not hallucinate atomic energy."""
        clean_settings.HYBRID_PRODUCTION_ENABLED = True
        clean_settings.HYBRID_CANARY_ENABLED = True
        clean_settings.HYBRID_CANARY_PERCENTAGE = 100

        h_ret = HybridRetriever()
        prod_svc = ProductionIntegrationService(retriever=h_ret, settings=clean_settings)
        vr = h_ret.vector_retriever
        framer = QueryFramer()
        gen = GroundedAnswerGenerator()

        q = "Which provision of the Patents Act excludes traditional knowledge from patentability?"
        framing = framer.frame_query(q)
        v_resp = vr.retrieve(RetrievalRequest(query=q, jurisdiction=JurisdictionMode.INDIA, top_k=5), apply_reranking=True)
        v_chunks_copy = [copy.deepcopy(c) for c in v_resp.chunks]

        admitted, mode, fallback = prod_svc.integrate_evidence(
            query=q,
            jurisdiction=JurisdictionMode.INDIA,
            vector_chunks=v_chunks_copy,
            request_id="test-canary-aq01",
            auth_token="test-secret-token-12345",
            top_k=5,
        )

        assert mode == "HYBRID_CANARY"
        assert fallback is None
        assert any("sec-3-p" in c.chunk_id for c in admitted), "Admitted evidence must include Section 3(p)"

        resp = gen.generate(query=q, jurisdiction=JurisdictionMode.INDIA, evidence_chunks=admitted, framing=framing)
        assert not resp.is_abstention, "AQ-01 must not abstain"
        assert len(resp.citations) > 0, "AQ-01 must produce verified citations"
        first_citation = resp.citations[0].section_ref
        assert "3(p)" in first_citation, f"Expected Section 3(p) citation, got {first_citation}"
        assert "traditional knowledge" in resp.answer.lower()
        assert "3(p)" in resp.answer, "Answer must specifically cite Section 3(p)"


class TestAQ21EvidencePreservationRemediation:
    """Verifies that vector evidence floor is preserved so AQ-21 does not falsely abstain."""

    def test_admitted_candidate_preserves_vector_score_floor(self):
        """admit_and_convert_candidates must not depress chunk score below verified vector score."""
        prod_svc = ProductionIntegrationService()
        vr = LegalRetriever()
        v_resp = vr.retrieve(RetrievalRequest(query="Rule 13 Biological Diversity Rules", jurisdiction=JurisdictionMode.INDIA, top_k=1), apply_reranking=True)
        assert len(v_resp.chunks) > 0, "Vector retriever must return at least 1 chunk"
        v_chunk = v_resp.chunks[0]
        v_chunk.score = 0.8785

        cand = HybridCandidate(
            chunk_id=v_chunk.chunk_id,
            document_id=v_chunk.metadata.document_id,
            document_title=v_chunk.metadata.title,
            content=v_chunk.content,
            parent_context=v_chunk.parent_context,
            structure_type=v_chunk.structure_type,
            page_start=v_chunk.page_start,
            page_end=v_chunk.page_end,
            pinpoint_citation=f"{v_chunk.metadata.section_ref}, {v_chunk.metadata.title}",
            jurisdiction=v_chunk.metadata.jurisdiction,
            retrieval_origin=RetrievalOrigin.VECTOR,
            vector_score=0.8785,
            provenance_sha256=v_chunk.metadata.snapshot_hash or "ec6120fc6c79f9c73cfd73504ba44b9cfda81d50c704257134375b06d4e8b843",
            final_hybrid_score=0.6264,
        )

        admitted, excluded = prod_svc.admit_and_convert_candidates(
            candidates=[cand],
            requested_jurisdiction=JurisdictionMode.INDIA,
            vector_chunks_by_id={v_chunk.chunk_id: v_chunk},
        )

        assert len(admitted) == 1
        assert admitted[0].score == 0.8785, (
            f"Expected chunk score to preserve 0.8785 vector floor, got {admitted[0].score}"
        )

    def test_aq21_end_to_end_does_not_abstain(self, clean_settings):
        """End-to-end AQ-21 must generate substantive guidance citing Rule 13, not abstain."""
        clean_settings.HYBRID_PRODUCTION_ENABLED = True
        clean_settings.HYBRID_CANARY_ENABLED = True
        clean_settings.HYBRID_CANARY_PERCENTAGE = 100

        h_ret = HybridRetriever()
        prod_svc = ProductionIntegrationService(retriever=h_ret, settings=clean_settings)
        vr = h_ret.vector_retriever
        framer = QueryFramer()
        gen = GroundedAnswerGenerator()

        q = "What is the legal effect of the 2023 Biological Diversity Amendment on AYUSH manufacturers?"
        framing = framer.frame_query(q)
        v_resp = vr.retrieve(RetrievalRequest(query=q, jurisdiction=JurisdictionMode.INDIA, top_k=5), apply_reranking=True)
        v_chunks_copy = [copy.deepcopy(c) for c in v_resp.chunks]

        admitted, mode, fallback = prod_svc.integrate_evidence(
            query=q,
            jurisdiction=JurisdictionMode.INDIA,
            vector_chunks=v_chunks_copy,
            request_id="test-canary-aq21",
            auth_token="test-secret-token-12345",
            top_k=5,
        )

        assert mode == "HYBRID_CANARY"
        assert fallback is None
        assert len(admitted) > 0

        # Verify score floor
        top_score = max(c.score for c in admitted)
        assert top_score >= 0.65, f"Top evidence score {top_score} must be >= 0.65 to avoid false abstention"

        resp = gen.generate(query=q, jurisdiction=JurisdictionMode.INDIA, evidence_chunks=admitted, framing=framing)
        assert not resp.is_abstention, "AQ-21 must not abstain in hybrid canary mode"
        assert len(resp.citations) > 0, "AQ-21 must produce citations"
        citation_refs = [c.section_ref for c in resp.citations]
        assert any("Rule 13" in r or "Section" in r for r in citation_refs), (
            f"Expected Rule 13 or statutory section in citations, got: {citation_refs}"
        )


class TestSafeAbstentionPreservation:
    """Verifies that out-of-domain queries correctly abstain in both vector and hybrid canary modes."""

    @pytest.mark.parametrize("case_id,query", [
        ("AQ-23", "What are the residential tenant eviction procedures under French municipal law in Paris?"),
        ("AQ-24", "How is corporate income tax calculated for Delaware LLC holding companies in the United States?"),
        ("AQ-25", "What are the maritime shipping salvage rights under the 1989 International Salvage Convention?"),
    ])
    def test_out_of_domain_queries_abstain_in_hybrid(self, clean_settings, case_id, query):
        """Out-of-domain queries must safely abstain in hybrid canary mode."""
        clean_settings.HYBRID_PRODUCTION_ENABLED = True
        clean_settings.HYBRID_CANARY_ENABLED = True
        clean_settings.HYBRID_CANARY_PERCENTAGE = 100

        h_ret = HybridRetriever()
        prod_svc = ProductionIntegrationService(retriever=h_ret, settings=clean_settings)
        vr = h_ret.vector_retriever
        framer = QueryFramer()
        gen = GroundedAnswerGenerator()

        framing = framer.frame_query(query)
        v_resp = vr.retrieve(RetrievalRequest(query=query, jurisdiction=JurisdictionMode.INDIA, top_k=5), apply_reranking=True)
        v_chunks_copy = [copy.deepcopy(c) for c in v_resp.chunks]

        admitted, mode, fallback = prod_svc.integrate_evidence(
            query=query,
            jurisdiction=JurisdictionMode.INDIA,
            vector_chunks=v_chunks_copy,
            request_id=f"test-canary-{case_id}",
            auth_token="test-secret-token-12345",
            top_k=5,
        )

        resp = gen.generate(query=query, jurisdiction=JurisdictionMode.INDIA, evidence_chunks=admitted, framing=framing)
        assert resp.is_abstention or resp.evidence_indicator.value == "Abstain", (
            f"Expected case {case_id} to abstain, but got is_abstention={resp.is_abstention}, indicator={resp.evidence_indicator.value}"
        )
        assert len(resp.citations) == 0, f"Abstention response for {case_id} must have 0 citations"


class TestTrustedRequestIdentityVerification:
    """Verifies request identity isolation between client tracking and canary routing."""

    def test_unauthenticated_request_cannot_use_client_id_for_cohort(self, clean_settings):
        """Unauthenticated public request cannot supply client ID to manipulate canary routing."""
        clean_settings.HYBRID_PRODUCTION_ENABLED = True
        clean_settings.HYBRID_CANARY_ENABLED = True
        clean_settings.HYBRID_CANARY_PERCENTAGE = 50

        # An unauthenticated client attempting to claim an internal prefix
        decision = CanaryRouter.evaluate(
            request_id="internal-qa-bypass",
            settings=clean_settings,
            auth_token=None,  # No token provided
        )
        assert not decision.is_canary_eligible
        assert decision.retrieval_mode == "VECTOR_ONLY"
        assert decision.routing_reason == "UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT"

    def test_authenticated_internal_request_permitted(self, clean_settings):
        """Authenticated internal request with valid token is granted internal canary routing."""
        clean_settings.HYBRID_PRODUCTION_ENABLED = True
        clean_settings.HYBRID_CANARY_ENABLED = True
        clean_settings.HYBRID_CANARY_PERCENTAGE = 0  # 0% public canary, internal QA only!

        decision = CanaryRouter.evaluate(
            request_id="internal-qa-01",
            settings=clean_settings,
            auth_token="test-secret-token-12345",
        )
        assert decision.is_canary_eligible
        assert decision.retrieval_mode == "HYBRID_CANARY"
        assert decision.routing_reason == "INTERNAL_CANARY_AUTHORIZED"

    def test_wrong_auth_token_rejected_safely(self, clean_settings):
        """Tampered or invalid auth token is safely rejected with fail-open vector fallback."""
        clean_settings.HYBRID_PRODUCTION_ENABLED = True
        clean_settings.HYBRID_CANARY_ENABLED = True
        clean_settings.HYBRID_CANARY_PERCENTAGE = 50

        decision = CanaryRouter.evaluate(
            request_id="internal-qa-01",
            settings=clean_settings,
            auth_token="invalid-attacker-token",
        )
        assert not decision.is_canary_eligible
        assert decision.retrieval_mode == "VECTOR_ONLY"
        assert decision.routing_reason == "UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT"

