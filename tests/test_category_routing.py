"""Unit and integration tests for Category-Conditioned Retrieval Routing (Task 2.3).

Verifies the 10 core safety and functional criteria:
1. Valid category-conditioned query elevates category provisions
2. Query without category retains existing behavior
3. Invalid category input is safely handled
4. Ambiguous or missing category does not force routing
5. Category preference does not exclude cross-cutting legal evidence
6. Jurisdiction filtering remains intact
7. Citation provenance and verification remain intact
8. Existing safe abstention behavior remains intact
9. Incorrect premise / mixed legal regime query
10. Existing benchmark regressions remain covered
"""

from datetime import date
import unittest

from backend.app.core.constants import DocumentType, EvidenceLevel, Jurisdiction, LegalStatus
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.query import QueryRequest, QueryResponse
from backend.app.schemas.retrieval import RetrievalRequest, RetrievedChunk
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.retrieval.query_framing import QueryCategory, QueryFramer, QueryFraming
from backend.app.services.retrieval.reranker import AuthorityAwareReranker, VALID_PRODUCT_CATEGORIES
from backend.app.services.retrieval.retriever import LegalRetriever


def _create_mock_chunk(
    chunk_id: str,
    doc_id: str,
    doc_type: str,
    section_ref: str,
    parent_ctx: str,
    content: str,
    score: float = 0.85,
    jurisdiction: str = "INDIA",
) -> RetrievedChunk:
    """Helper to assemble a structural chunk with full 16-field legal metadata."""
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        title=f"Title for {doc_id}",
        authority="Govt Authority",
        jurisdiction=Jurisdiction(jurisdiction),
        document_type=DocumentType(doc_type),
        section_ref=section_ref,
        parent_context=parent_ctx,
        applicable_domain=["IPR", "Traditional Knowledge"],
        status=LegalStatus.ACTIVE,
        source_url="https://example.gov.in",
        source_snapshot="snapshot.pdf",
        retrieval_date=date(2026, 11, 1),
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context=parent_ctx,
        structure_type=doc_type,
        page_start=1,
        page_end=2,
        is_ambiguous_structure=False,
        score=score,
        distance=round(1.0 - score, 4),
        metadata=meta,
    )


class TestCategoryConditionedRetrievalRouting(unittest.TestCase):
    """Test suite for category-conditioned routing and safety invariants."""

    def setUp(self):
        self.reranker = AuthorityAwareReranker()
        self.generator = GroundedAnswerGenerator()
        self.retriever = LegalRetriever()

    def test_01_valid_category_elevates_category_provisions(self):
        """1. Valid category-conditioned query applies soft boost to category provisions."""
        # Chunks: one classical ASU First Schedule chunk, one generic procedural chunk
        classical_chunk = _create_mock_chunk(
            chunk_id="dca-sched-1",
            doc_id="doc-drugs_and_cosmetics_act_1940",
            doc_type="Statute",
            section_ref="First Schedule",
            parent_ctx="[DCA > First Schedule > Ayurvedic books]",
            content="Books of Ayurvedic medicine: Charaka Samhita, Sushruta Samhita",
            score=0.80,
        )
        generic_chunk = _create_mock_chunk(
            chunk_id="pat-sec-39",
            doc_id="doc-73b5bf10_b04e_4f45_abef_87ff117315dc",
            doc_type="Statute",
            section_ref="Section 39",
            parent_ctx="[Patents Act > Section 39]",
            content="Residents not to apply for patents outside India without prior permission",
            score=0.81,
        )

        query = "What authoritative books govern classical Ayurvedic formulation manufacturing?"

        # Rerank with classical_generic_asu category
        reranked = self.reranker.rerank(
            query=query,
            chunks=[generic_chunk, classical_chunk],
            top_k=2,
            product_category="classical_generic_asu",
        )

        # Classical chunk should now outrank generic chunk due to category boost (+0.07)
        self.assertEqual(reranked[0].chunk_id, "dca-sched-1")
        self.assertGreater(reranked[0].score, reranked[1].score)

    def test_02_query_without_category_retains_existing_behavior(self):
        """2. Query without category retains existing baseline ranking without modification."""
        c1 = _create_mock_chunk("c1", "doc-1", "Statute", "Section 10", "[Ctx]", "Content A", score=0.85)
        c2 = _create_mock_chunk("c2", "doc-2", "Statute", "Section 20", "[Ctx]", "Content B", score=0.80)

        reranked_no_cat = self.reranker.rerank(
            query="General procedural requirements",
            chunks=[c1, c2],
            top_k=2,
            product_category=None,
        )

        self.assertEqual(reranked_no_cat[0].chunk_id, "c1")
        self.assertEqual(reranked_no_cat[1].chunk_id, "c2")

    def test_03_invalid_category_input_safely_handled(self):
        """3. Invalid category string is safely ignored without raising exceptions."""
        c1 = _create_mock_chunk("c1", "doc-1", "Statute", "Section 10", "[Ctx]", "Content A", score=0.85)
        c2 = _create_mock_chunk("c2", "doc-2", "Statute", "Section 20", "[Ctx]", "Content B", score=0.80)

        # Pass an invalid category
        reranked = self.reranker.rerank(
            query="General query",
            chunks=[c1, c2],
            top_k=2,
            product_category="non_existent_category_12345",
        )
        self.assertEqual(len(reranked), 2)

        # Also test generator response handles invalid category safely
        resp = self.generator.generate(
            query="General query",
            jurisdiction=Jurisdiction.INDIA,
            evidence_chunks=[c1],
            product_category="non_existent_category_12345",
        )
        # applied_category must be None when category is invalid
        self.assertIsNone(resp.applied_category)

    def test_04_ambiguous_or_missing_category_does_not_force_routing(self):
        """4. Ambiguous or missing category does not force any category-specific route."""
        req = RetrievalRequest(
            query="Which classical authoritative books are listed for Ayurveda in the First Schedule?",
            jurisdiction=Jurisdiction.INDIA,
            top_k=5,
            product_category=None,
        )
        ret_resp = self.retriever.retrieve(req, apply_reranking=True)
        resp = self.generator.generate(
            query=req.query,
            jurisdiction=Jurisdiction.INDIA,
            evidence_chunks=ret_resp.chunks,
            product_category=None,
        )
        self.assertIsNone(resp.applied_category)
        self.assertFalse(resp.is_abstention)

    def test_05_category_preference_does_not_exclude_cross_cutting_evidence(self):
        """5. Category routing soft boost never excludes or supersedes cross-cutting legal evidence."""
        # Query specifically about Patents Act Section 3(p) exclusion
        pat_chunk = _create_mock_chunk(
            chunk_id="pat-sec-3-p",
            doc_id="doc-73b5bf10_b04e_4f45_abef_87ff117315dc",
            doc_type="Statute",
            section_ref="Section 3(p)",
            parent_ctx="[Patents Act > Section 3(p)]",
            content="An invention which in effect is traditional knowledge is not an invention within the meaning of this Act.",
            score=0.88,
        )
        # Even if user provides classical_generic_asu category and a classical chunk is present
        dca_chunk = _create_mock_chunk(
            chunk_id="dca-sec-3-a",
            doc_id="doc-drugs_and_cosmetics_act_1940",
            doc_type="Statute",
            section_ref="Section 3(a)",
            parent_ctx="[DCA > Section 3(a)]",
            content="Ayurvedic, Siddha or Unani drug includes all medicines intended for internal use manufactured according to First Schedule.",
            score=0.75,
        )

        query = "Which provision of the Patents Act excludes traditional knowledge from patentability?"

        reranked = self.reranker.rerank(
            query=query,
            chunks=[dca_chunk, pat_chunk],
            top_k=2,
            product_category="classical_generic_asu",
        )

        # Section 3(p) MUST remain at Rank 1 despite the category boost on Section 3(a)
        self.assertEqual(reranked[0].chunk_id, "pat-sec-3-p")
        self.assertGreater(reranked[0].score, reranked[1].score)

    def test_06_jurisdiction_filtering_remains_intact(self):
        """6. Real-corpus retrieval preserves strict INDIA jurisdiction partition with category."""
        req = RetrievalRequest(
            query="What are the requirements for licensing Ayurvedic classical formulations?",
            jurisdiction=Jurisdiction.INDIA,
            top_k=5,
            product_category="classical_generic_asu",
        )
        resp = self.retriever.retrieve(req, apply_reranking=True)
        self.assertEqual(resp.jurisdiction, Jurisdiction.INDIA)
        for c in resp.chunks:
            self.assertEqual(c.metadata.jurisdiction, Jurisdiction.INDIA)

    def test_07_citation_provenance_and_verification_remain_intact(self):
        """7. Generated responses preserve traceable citations and valid applied_category."""
        req = RetrievalRequest(
            query="Which classical authoritative books are listed for Ayurveda in the First Schedule?",
            jurisdiction=Jurisdiction.INDIA,
            top_k=5,
            product_category="classical_generic_asu",
        )
        ret_resp = self.retriever.retrieve(req, apply_reranking=True)
        resp = self.generator.generate(
            query=req.query,
            jurisdiction=Jurisdiction.INDIA,
            evidence_chunks=ret_resp.chunks,
            product_category="classical_generic_asu",
        )

        self.assertEqual(resp.applied_category, "classical_generic_asu")
        self.assertFalse(resp.is_abstention)
        self.assertTrue(len(resp.citations) >= 1)
        self.assertEqual(resp.citations[0].document_id, "doc-drugs_and_cosmetics_act_1940")
        self.assertIn("FIRST SCHEDULE", resp.citations[0].section_ref.upper())

    def test_08_safe_abstention_preserved_with_category(self):
        """8. Out-of-domain query safely abstains even when a product category is supplied."""
        resp = self.generator.generate(
            query="What are the tax deduction limits under Section 80C of the Income Tax Act?",
            jurisdiction=Jurisdiction.INDIA,
            evidence_chunks=[],
            product_category="classical_generic_asu",
        )

        self.assertTrue(resp.is_abstention)
        self.assertEqual(resp.evidence_indicator, EvidenceLevel.ABSTAIN)
        self.assertEqual(len(resp.citations), 0)
        self.assertTrue(
            "Safe Abstention" in resp.answer or "Unable to provide substantive guidance" in resp.answer
        )

    def test_09_incorrect_premise_mixed_legal_regime(self):
        """9. Incorrect premise mixing patent and drug regimes is not forced into single category."""
        # Query mixes Controller of Patents with Ayurvedic drug manufacturing licenses (BM-32 style)
        query = "Which section of the Patents Act authorizes the Controller of Patents to issue manufacturing licenses for Ayurvedic drugs?"
        req = RetrievalRequest(
            query=query,
            jurisdiction=Jurisdiction.INDIA,
            top_k=5,
            product_category=None,
        )
        resp = self.retriever.retrieve(req, apply_reranking=True)
        # Should retrieve institutional authority provision (Section 73)
        section_refs = [c.metadata.section_ref for c in resp.chunks]
        self.assertTrue(any("73" in s or "controller" in s.lower() for s in section_refs))

    def test_10_existing_benchmark_regressions_covered(self):
        """10. Core benchmark queries continue to retrieve expected primary authorities."""
        # BM-01: Section 3(p)
        resp_3p = self.retriever.retrieve(
            RetrievalRequest(
                query="Which provision of the Patents Act excludes traditional knowledge from patentability?",
                jurisdiction=Jurisdiction.INDIA,
                top_k=5,
            ),
            apply_reranking=True,
        )
        self.assertTrue(any("3(p)" in c.metadata.section_ref or "3(p)" in c.chunk_id for c in resp_3p.chunks))

        # BM-08: Section 73
        resp_73 = self.retriever.retrieve(
            RetrievalRequest(
                query="Which authority is responsible for patent applications in India?",
                jurisdiction=Jurisdiction.INDIA,
                top_k=5,
            ),
            apply_reranking=True,
        )
        self.assertTrue(any("73" in c.metadata.section_ref or "sec-73" in c.chunk_id for c in resp_73.chunks))

        # BM-12: First Schedule
        resp_sched = self.retriever.retrieve(
            RetrievalRequest(
                query="Which classical authoritative books are listed for Ayurveda in the First Schedule?",
                jurisdiction=Jurisdiction.INDIA,
                top_k=5,
            ),
            apply_reranking=True,
        )
        self.assertTrue(any("first schedule" in c.metadata.section_ref.lower() or "sched-1" in c.chunk_id for c in resp_sched.chunks))


if __name__ == "__main__":
    unittest.main()
