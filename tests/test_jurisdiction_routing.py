"""Unit and integration tests for Jurisdictional Retrieval Routing & Boundary Guards (Task 3.2).

Verifies the 13 required test criteria:
1. INDIA retrieval returns only Indian chunks.
2. INTERNATIONAL retrieval returns only international chunks.
3. COMPARATIVE retrieval performs dual retrieval and preserves both contexts.
4. Boundary guards drop contaminated or mislabeled chunks.
5. Incomplete, corrupt, or missing jurisdiction metadata fails closed.
6. Queries with explicit jurisdiction cannot be overridden by prompt text.
7. Missing/unsupported jurisdiction triggers clarification or safe abstention.
8. Comparative query with zero evidence on one side reports the gap accurately.
9. Comparative query with zero evidence on both sides triggers safe abstention.
10. Reranking does not cross jurisdictional boundaries.
11. Soft category conditioning does not leak across jurisdictions.
12. Citations retain correct jurisdictional attribution.
13. Baseline Indian retrieval behavior and existing tests do not regress.
"""

from datetime import date
import unittest

from backend.app.core.constants import (
    DocumentType,
    EvidenceLevel,
    Jurisdiction,
    JurisdictionMode,
    LegalStatus,
)
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.query import QueryRequest, QueryResponse
from backend.app.schemas.retrieval import RetrievalRequest, RetrievalResponse, RetrievedChunk
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.retrieval.query_framing import QueryCategory, QueryFramer, QueryFraming
from backend.app.services.retrieval.reranker import AuthorityAwareReranker
from backend.app.services.retrieval.retriever import LegalRetriever
from backend.app.services.verification.abstention import SafeAbstentionService
from backend.app.services.verification.citation import CitationVerifier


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
    jur_enum = None
    if jurisdiction in ["INDIA", "INTERNATIONAL"]:
        jur_enum = Jurisdiction(jurisdiction)

    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        title=f"Title for {doc_id}",
        authority="Govt Authority" if jurisdiction == "INDIA" else "Treaty Body",
        jurisdiction=jur_enum,
        document_type=DocumentType(doc_type),
        section_ref=section_ref,
        parent_context=parent_ctx,
        applicable_domain=["IPR", "Traditional Knowledge"],
        status=LegalStatus.ACTIVE,
        effective_from=date(2003, 5, 20),
        effective_until=None,
        retrieval_date=date(2026, 10, 1),
        source_url=f"https://official.gov/{doc_id}",
        source_snapshot=f"snapshot_{doc_id}.txt",
        snapshot_hash="sha256:abc123mockhash",
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context=parent_ctx,
        structure_type="Section" if doc_type == "Statute" else "Article",
        page_start=1,
        page_end=2,
        is_ambiguous_structure=False,
        score=score,
        distance=round(1.0 - score, 4),
        metadata=meta,
    )


class TestJurisdictionRouting(unittest.TestCase):
    """Test suite for jurisdictional retrieval routing, boundary guards, and comparative synthesis."""

    @classmethod
    def setUpClass(cls):
        cls.framer = QueryFramer()
        cls.reranker = AuthorityAwareReranker(query_framer=cls.framer)
        cls.retriever = LegalRetriever(query_framer=cls.framer, reranker=cls.reranker)
        cls.generator = GroundedAnswerGenerator()
        cls.abstention = SafeAbstentionService()
        cls.citation_verifier = CitationVerifier()

    def test_01_india_retrieval_returns_only_indian_chunks(self):
        """1. INDIA retrieval returns exclusively Indian domestic law sources."""
        req = RetrievalRequest(
            query="patentability exclusion of traditional knowledge Section 3(p)",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
        )
        resp = self.retriever.retrieve(req, apply_reranking=True)

        self.assertEqual(resp.jurisdiction, JurisdictionMode.INDIA)
        self.assertGreater(resp.total_retrieved, 0)
        self.assertGreater(len(resp.india_chunks), 0)
        self.assertEqual(len(resp.international_chunks), 0)

        for c in resp.chunks:
            self.assertEqual(c.metadata.jurisdiction, Jurisdiction.INDIA)
            self.assertNotIn("trips", c.metadata.document_id.lower())
            self.assertNotIn("cbd", c.metadata.document_id.lower())
            self.assertNotIn("nagoya", c.metadata.document_id.lower())

    def test_02_international_retrieval_returns_only_international_chunks(self):
        """2. INTERNATIONAL retrieval returns exclusively international treaties and instruments."""
        req = RetrievalRequest(
            query="access and benefit sharing prior informed consent genetic resources",
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            top_k=5,
        )
        resp = self.retriever.retrieve(req, apply_reranking=True)

        self.assertEqual(resp.jurisdiction, JurisdictionMode.INTERNATIONAL)
        self.assertGreater(resp.total_retrieved, 0)
        self.assertEqual(len(resp.india_chunks), 0)
        self.assertGreater(len(resp.international_chunks), 0)

        for c in resp.chunks:
            self.assertEqual(c.metadata.jurisdiction, Jurisdiction.INTERNATIONAL)
            self.assertNotIn("act-patents", c.metadata.document_id.lower())
            self.assertNotIn("drugs-cosmetics", c.metadata.document_id.lower())

    def test_03_comparative_retrieval_performs_dual_retrieval(self):
        """3. COMPARATIVE retrieval performs coordinated dual retrieval preserving both sets."""
        req = RetrievalRequest(
            query="patent disclosure and traditional knowledge access benefit sharing",
            jurisdiction=JurisdictionMode.COMPARATIVE,
            top_k=5,
        )
        resp = self.retriever.retrieve(req, apply_reranking=True)

        self.assertEqual(resp.jurisdiction, JurisdictionMode.COMPARATIVE)
        self.assertGreater(len(resp.india_chunks), 0)
        self.assertGreater(len(resp.international_chunks), 0)
        self.assertEqual(resp.total_retrieved, len(resp.india_chunks) + len(resp.international_chunks))

        # Check pure segregation of each partition
        for c in resp.india_chunks:
            self.assertEqual(c.metadata.jurisdiction, Jurisdiction.INDIA)
        for c in resp.international_chunks:
            self.assertEqual(c.metadata.jurisdiction, Jurisdiction.INTERNATIONAL)

    def test_04_boundary_guards_drop_contaminated_chunks(self):
        """4. Boundary guard drops mislabeled or cross-contaminated chunks immediately."""
        c_india = _create_mock_chunk(
            "chunk-in", "act-patents-1970", "Statute", "Section 3(p)", "Act > Chapter II", "Traditional knowledge", jurisdiction="INDIA"
        )
        c_intl = _create_mock_chunk(
            "chunk-intl", "doc-trips-1994", "Treaty", "Article 27", "TRIPS > Section 5", "Patentable subject matter", jurisdiction="INTERNATIONAL"
        )

        mixed = [c_india, c_intl]

        # Guard for INDIA must drop international chunk
        guarded_india = LegalRetriever.enforce_boundary_guard(mixed, Jurisdiction.INDIA)
        self.assertEqual(len(guarded_india), 1)
        self.assertEqual(guarded_india[0].chunk_id, "chunk-in")

        # Guard for INTERNATIONAL must drop India chunk
        guarded_intl = LegalRetriever.enforce_boundary_guard(mixed, Jurisdiction.INTERNATIONAL)
        self.assertEqual(len(guarded_intl), 1)
        self.assertEqual(guarded_intl[0].chunk_id, "chunk-intl")

    def test_05_corrupt_or_missing_jurisdiction_fails_closed(self):
        """5. Incomplete, corrupt, or missing jurisdiction metadata fails closed."""
        c_null_jur = _create_mock_chunk(
            "c-null", "act-patents-1970", "Statute", "Section 3", "Context", "Content", jurisdiction="UNKNOWN"
        )
        c_null_jur.metadata.jurisdiction = None

        c_mars_jur = _create_mock_chunk(
            "c-mars", "act-patents-1970", "Statute", "Section 3", "Context", "Content", jurisdiction="UNKNOWN"
        )
        c_mars_jur.metadata.jurisdiction = "MARS"  # Corrupted string

        c_no_meta = _create_mock_chunk(
            "c-nometa", "act-patents-1970", "Statute", "Section 3", "Context", "Content", jurisdiction="INDIA"
        )
        c_no_meta.metadata = None

        chunks = [c_null_jur, c_mars_jur, c_no_meta]

        guarded_in = LegalRetriever.enforce_boundary_guard(chunks, Jurisdiction.INDIA)
        self.assertEqual(len(guarded_in), 0)

        guarded_int = LegalRetriever.enforce_boundary_guard(chunks, Jurisdiction.INTERNATIONAL)
        self.assertEqual(len(guarded_int), 0)

    def test_06_prompt_text_cannot_override_explicit_jurisdiction(self):
        """6. Queries with explicit jurisdiction cannot be overridden by prompt text."""
        # Query explicitly asking about TRIPS while locked to INDIA
        req_india = RetrievalRequest(
            query="What are the patent exceptions under Article 27 and Article 30 of TRIPS?",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
        )
        resp_india = self.retriever.retrieve(req_india, apply_reranking=True)
        for c in resp_india.chunks:
            self.assertEqual(c.metadata.jurisdiction, Jurisdiction.INDIA)
            self.assertNotEqual(c.metadata.document_id, "doc-trips-1994")

        # Query explicitly asking about Indian Patents Act while locked to INTERNATIONAL
        req_intl = RetrievalRequest(
            query="What does Section 3(p) of the Indian Patents Act, 1970 say?",
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            top_k=5,
        )
        resp_intl = self.retriever.retrieve(req_intl, apply_reranking=True)
        for c in resp_intl.chunks:
            self.assertEqual(c.metadata.jurisdiction, Jurisdiction.INTERNATIONAL)
            self.assertNotEqual(c.metadata.document_id, "act-patents-1970")

    def test_07_missing_or_unsupported_jurisdiction_triggers_abstention(self):
        """7. Missing or unsupported jurisdiction triggers safe clarification / abstention."""
        # Missing jurisdiction (None)
        dec_none = self.abstention.evaluate_abstention(
            query="Is turmeric formulation patentable?",
            retrieved_chunks=[],
            jurisdiction=None,
        )
        self.assertTrue(dec_none.should_abstain)
        self.assertEqual(dec_none.evidence_indicator, EvidenceLevel.ABSTAIN)
        self.assertIn("ambiguous or unspecified", dec_none.reason.lower())

        # Unsupported jurisdiction ("UNITED_STATES")
        dec_unsupported = self.abstention.evaluate_abstention(
            query="Is turmeric formulation patentable?",
            retrieved_chunks=[],
            jurisdiction="UNITED_STATES",
        )
        self.assertTrue(dec_unsupported.should_abstain)
        self.assertEqual(dec_unsupported.evidence_indicator, EvidenceLevel.ABSTAIN)
        self.assertIn("not supported", dec_unsupported.reason.lower())

    def test_08_comparative_query_with_one_missing_side_reports_gap(self):
        """8. Comparative synthesis with evidence on only one side reports the gap accurately."""
        c_india = _create_mock_chunk(
            "chunk-in-1", "act-patents-1970", "Statute", "Section 3(p)", "Act > Chapter II", "Inventions not patentable: an invention which in effect is traditional knowledge", jurisdiction="INDIA"
        )

        # Indian evidence available, international missing
        synthesis = self.generator.generate_deterministic_synthesis(
            query="Comparative status of traditional knowledge patentability",
            jurisdiction=JurisdictionMode.COMPARATIVE,
            evidence_chunks=[c_india],
        )

        self.assertIn("Indian Domestic Statutory Position", synthesis)
        self.assertIn("Section 3(p)", synthesis)
        self.assertIn("Evidentiary Gap: No international instruments", synthesis)

        # Verify citation verification captures Indian citation with legal context
        cit_res = self.citation_verifier.verify_citations(synthesis, [c_india])
        self.assertTrue(cit_res.is_valid)
        self.assertEqual(len(cit_res.citations), 1)
        self.assertEqual(cit_res.citations[0].jurisdiction, Jurisdiction.INDIA)
        self.assertEqual(cit_res.citations[0].section_ref, "Section 3(p)")

    def test_09_comparative_query_with_zero_evidence_abstains(self):
        """9. Comparative query with zero evidence on both sides triggers safe abstention cleanly."""
        dec = self.abstention.evaluate_abstention(
            query="Fictional comparative query about interstellar botany and patent rules",
            retrieved_chunks=[],
            jurisdiction=JurisdictionMode.COMPARATIVE,
        )
        self.assertTrue(dec.should_abstain)
        self.assertEqual(dec.evidence_indicator, EvidenceLevel.ABSTAIN)
        self.assertIn("either indian domestic law or international frameworks", dec.reason.lower())

    def test_10_reranking_does_not_cross_jurisdictional_boundaries(self):
        """10. Reranker preserves candidate sets and respects independent hierarchy."""
        c_in = _create_mock_chunk(
            "chunk-in-2", "act-patents-1970", "Statute", "Section 3(p)", "Chapter II", "Traditional knowledge exclusion", score=0.80, jurisdiction="INDIA"
        )
        c_intl = _create_mock_chunk(
            "chunk-intl-2", "doc-trips-1994", "Treaty", "Article 27", "Section 5", "Patentable subject matter", score=0.95, jurisdiction="INTERNATIONAL"
        )

        req = RetrievalRequest(
            query="traditional knowledge patentability",
            jurisdiction=JurisdictionMode.COMPARATIVE,
            top_k=2,
        )
        resp = self.retriever.retrieve(req, apply_reranking=True)

        # High scoring international chunks must not eliminate Indian chunks in comparative mode
        self.assertGreater(len(resp.india_chunks), 0)
        self.assertGreater(len(resp.international_chunks), 0)

    def test_11_soft_category_conditioning_does_not_leak_across_jurisdictions(self):
        """11. Soft category boosts apply strictly to Indian chunks, never to international chunks."""
        c_in_asu = _create_mock_chunk(
            "chunk-in-asu", "act-drugs-cosmetics-1940", "Statute", "First Schedule", "DCA > Schedule", "First Schedule authoritative books on Ayurveda", score=0.70, jurisdiction="INDIA"
        )
        c_intl = _create_mock_chunk(
            "chunk-intl-cbd", "doc-cbd-1992", "Treaty", "Article 15", "CBD Articles", "Access to genetic resources and benefit sharing", score=0.70, jurisdiction="INTERNATIONAL"
        )

        framing = self.framer.frame_query("Classical ASU traditional medicine")

        # Indian chunk receives category boost for classical ASU
        reranked_in = self.reranker.rerank(
            query="Classical ASU traditional medicine",
            chunks=[c_in_asu],
            top_k=1,
            framing=framing,
            product_category="classical_generic_asu",
        )
        self.assertGreater(reranked_in[0].score, 0.70)

        # International chunk must NOT receive category boost
        reranked_intl = self.reranker.rerank(
            query="Classical ASU traditional medicine",
            chunks=[c_intl],
            top_k=1,
            framing=framing,
            product_category="classical_generic_asu",
        )
        # Score changes only if treaty baseline applies, but no category boost
        # Let's inspect the rerank audit rationale
        scored = [c for c in reranked_intl]
        # Ensure category boost did not apply to international
        # In international, score delta is treaty bonus (+0.05) without any category boost
        self.assertEqual(round(reranked_intl[0].score - 0.70, 2), 0.05)

    def test_12_citations_retain_correct_jurisdictional_attribution(self):
        """12. Verified citations preserve exact source jurisdiction and legal context."""
        c_india = _create_mock_chunk(
            "chunk-in-c", "act-patents-1970", "Statute", "Section 3(p)", "Act", "TK exclusion", jurisdiction="INDIA"
        )
        c_intl = _create_mock_chunk(
            "chunk-intl-c", "doc-cbd-1992", "Treaty", "Article 15", "CBD", "Access to genetic resources", jurisdiction="INTERNATIONAL"
        )

        draft_text = (
            "Under Indian law, Section 3(p) excludes traditional knowledge [Ref: act-patents-1970 | Section 3(p) | act-patents-1970-v1]. "
            "Internationally, Article 15 of the CBD governs access to genetic resources [Ref: doc-cbd-1992 | Article 15 | doc-cbd-1992-v1]."
        )

        cit_result = self.citation_verifier.verify_citations(draft_text, [c_india, c_intl])
        self.assertTrue(cit_result.is_valid)
        self.assertEqual(len(cit_result.citations), 2)

        citations_by_doc = {c.document_id: c for c in cit_result.citations}
        in_cit = citations_by_doc["act-patents-1970"]
        intl_cit = citations_by_doc["doc-cbd-1992"]

        self.assertEqual(in_cit.jurisdiction, Jurisdiction.INDIA)
        self.assertIn("Indian Domestic", in_cit.legal_context)

        self.assertEqual(intl_cit.jurisdiction, Jurisdiction.INTERNATIONAL)
        self.assertIn("International Legal Instrument", intl_cit.legal_context)

    def test_13_baseline_indian_retrieval_retains_behavior(self):
        """13. Existing Indian retrieval behavior and top provisions remain intact."""
        req = RetrievalRequest(
            query="Which provision of the Patents Act excludes traditional knowledge from patentability?",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
        )
        resp = self.retriever.retrieve(req, apply_reranking=True)

        self.assertEqual(resp.jurisdiction, JurisdictionMode.INDIA)
        self.assertGreater(resp.total_retrieved, 0)
        has_3p = any("3(p)" in c.metadata.section_ref or "3(p)" in c.chunk_id for c in resp.chunks)
        self.assertTrue(has_3p, "Section 3(p) must be retrieved for patentability exclusion query")
        for c in resp.chunks:
            self.assertEqual(c.metadata.jurisdiction, Jurisdiction.INDIA)


if __name__ == "__main__":
    unittest.main()
