"""Unit tests for Task 1.4: Query Framing, Authority Reranking, Citation Verification,
Claim-Evidence Alignment, and Safe Abstention.
"""

from datetime import date
import unittest

from backend.app.core.constants import DocumentType, EvidenceLevel, Jurisdiction, LegalStatus
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.query import QueryRequest, QueryResponse
from backend.app.schemas.retrieval import RetrievalRequest, RetrievedChunk
from backend.app.schemas.verification import AlignmentStatus, AtomicClaim
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.generation.llm_service import LLMService
from backend.app.services.retrieval.query_framing import QueryCategory, QueryFramer
from backend.app.services.retrieval.reranker import AuthorityAwareReranker
from backend.app.services.verification.abstention import SafeAbstentionService
from backend.app.services.verification.citation import CitationVerifier
from backend.app.services.verification.claim_alignment import ClaimAlignmentVerifier


def make_retrieved_chunk(
    chunk_id: str,
    content: str,
    section_ref: str,
    title: str = "The Patents Act, 1970",
    doc_id: str = "doc-patents-1970",
    doc_type: DocumentType = DocumentType.STATUTE,
    score: float = 0.85,
    distance: float = 0.15,
    parent_context: str = "",
    is_ambiguous: bool = False,
    structure_type: str = "Section",
) -> RetrievedChunk:
    """Helper to construct typed RetrievedChunk for testing."""
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        parent_version_id=None,
        title=title,
        authority="Indian Patent Office / Government of India",
        jurisdiction=Jurisdiction.INDIA,
        document_type=doc_type,
        section_ref=section_ref,
        effective_from=date(1972, 4, 20),
        effective_until=None,
        status=LegalStatus.ACTIVE,
        source_url=None,
        source_snapshot="snapshots/doc.pdf",
        snapshot_hash="hash123",
        retrieval_date=date(2026, 11, 1),
        applicable_domain=["IPR", "Traditional Knowledge"],
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context=parent_context or f"[{title} > {section_ref}]",
        structure_type=structure_type,
        page_start=1,
        page_end=1,
        is_ambiguous_structure=is_ambiguous,
        score=score,
        distance=distance,
        metadata=meta,
    )


class TestQueryFraming(unittest.TestCase):
    """Test deterministic query framing layer."""

    def setUp(self):
        self.framer = QueryFramer()

    def test_query_framing_categories(self):
        """Verify query framing accurately categorizes different legal inquiries."""
        # 1. Authority / Institution query
        f1 = self.framer.frame_query("Which authority is responsible for patent applications in India?")
        self.assertEqual(f1.primary_category, QueryCategory.AUTHORITY_INSTITUTION)

        # 2. Eligibility / Patentability Exclusion query
        f2 = self.framer.frame_query("Which patent provision excludes inventions that are effectively traditional knowledge?")
        self.assertEqual(f2.primary_category, QueryCategory.ELIGIBILITY_PATENTABILITY)

        # 3. Labelling / Regulatory query
        f3 = self.framer.frame_query("What are the rules for Ayurveda Aahara labelling and logo?")
        self.assertEqual(f3.primary_category, QueryCategory.LABELLING_REGULATORY)

        # 4. Traditional Knowledge / ASU query
        f4 = self.framer.frame_query("Which classical authoritative books are listed for Ayurveda in the First Schedule?")
        self.assertIn(QueryCategory.TRADITIONAL_KNOWLEDGE_ASU, f4.categories)

        # 5. Biodiversity ABS query
        f5 = self.framer.frame_query("What are the requirements for access and benefit sharing under the Biological Diversity Act?")
        self.assertIn(QueryCategory.BIODIVERSITY_ABS, f5.categories)

        # 6. Procedure query
        f6 = self.framer.frame_query("How to apply for patent registration and what is the fee?")
        self.assertIn(QueryCategory.PROCEDURE_APPLICATION, f6.categories)


class TestAuthorityReranker(unittest.TestCase):
    """Test authority-aware reranking and regression cases."""

    def setUp(self):
        self.reranker = AuthorityAwareReranker()

    def test_section_73_patent_authority_regression(self):
        """Regression Test: Verify Section 73 (Controller General) is surfaced over casual procedural rules."""
        # Candidate 1: Casual procedural rule mentioning fee for application (higher base similarity)
        chunk_rule = make_retrieved_chunk(
            chunk_id="doc-rules-2024-rule-41",
            content="41. On application for permission for applying patent outside India under section 39 and rule 71(1).",
            section_ref="Rule 41",
            title="Patents (Amendment) Rules, 2024",
            doc_id="doc-rules-2024",
            doc_type=DocumentType.RULE,
            score=0.8358,
            parent_context="[Patents (Amendment) Rules, 2024 > General Rules > Rule 41 (On application for)]",
        )

        # Candidate 2: Institutional Section 73 establishing Controller of Patents (lower base similarity)
        chunk_sec73 = make_retrieved_chunk(
            chunk_id="doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-73",
            content="73. Controller and other officers.—(1) The Controller General of Patents, Designs and Trade Marks appointed under sub-section (1) of section 3 of the Trade Marks Act, 1999 shall be the Controller of Patents for the purposes of this Act.",
            section_ref="Section 73",
            title="The Patents Act, 1970 (Act 39 of 1970)",
            doc_id="doc-patents-1970",
            doc_type=DocumentType.STATUTE,
            score=0.8094,
            parent_context="[The Patents Act, 1970 > CHAPTER XIV: PATENT OFFICE AND ITS ESTABLISHMENT > Section 73 (Controller and other officers)]",
        )

        query = "Which authority is responsible for patent applications in India?"
        candidates = [chunk_rule, chunk_sec73]

        reranked = self.reranker.rerank(query, candidates, top_k=2)

        # Section 73 must be elevated to Rank 1 over the casual fee schedule rule
        self.assertEqual(len(reranked), 2)
        self.assertEqual(reranked[0].chunk_id, chunk_sec73.chunk_id)
        self.assertGreater(reranked[0].score, reranked[1].score)
        self.assertGreater(reranked[0].score, 0.90)

    def test_press_release_deprioritization_for_formal_queries(self):
        """Verify narrative press release chunks are deprioritized when formal statutes are present."""
        statutory_sec = make_retrieved_chunk(
            chunk_id="doc-patents-sec-3-p",
            content="3(p) an invention which in effect is traditional knowledge is not patentable.",
            section_ref="Section 3(p)",
            doc_type=DocumentType.STATUTE,
            score=0.84,
            is_ambiguous=False,
        )
        press_release = make_retrieved_chunk(
            chunk_id="doc-pib-release-p1",
            content="Press Information Bureau press release discussing traditional knowledge and Ayurvedic wellness.",
            section_ref="Page 1",
            title="PIB Delhi Press Release",
            doc_id="doc-pib",
            doc_type=DocumentType.STATUTE,
            score=0.85,  # Higher raw similarity
            is_ambiguous=True,
            structure_type="Narrative / Advisory",
        )

        query = "Which patent provision excludes inventions that are effectively traditional knowledge?"
        reranked = self.reranker.rerank(query, [press_release, statutory_sec], top_k=2)

        # Primary statutory section must outrank the narrative press release
        self.assertEqual(reranked[0].chunk_id, statutory_sec.chunk_id)


class TestCitationVerifier(unittest.TestCase):
    """Test citation parity and provenance cross-referencing."""

    def setUp(self):
        self.verifier = CitationVerifier()
        self.evidence = [
            make_retrieved_chunk("chunk-1", "Text", "Section 3(p)", "The Patents Act, 1970", "doc-patents-1970"),
            make_retrieved_chunk("chunk-2", "Text", "Section 73", "The Patents Act, 1970", "doc-patents-1970"),
        ]

    def test_valid_and_unbacked_citations(self):
        """Verify that genuine citations pass and unbacked citations are caught."""
        # Text with 1 valid and 1 fabricated citation
        text = (
            "Section 3(p) excludes traditional knowledge [Ref: doc-patents-1970 | Section 3(p) | doc-patents-1970-v1]. "
            "However, Section 999 allows secret remedies [Ref: doc-fabricated-act | Section 999 | v1]."
        )

        result = self.verifier.verify_citations(text, self.evidence)
        self.assertEqual(result.total_citations, 2)
        self.assertEqual(result.verified_citations, 1)
        self.assertEqual(len(result.unbacked_citations), 1)
        self.assertIn("doc-fabricated-act", result.unbacked_citations[0])
        self.assertFalse(result.is_valid)
        self.assertEqual(len(result.citations), 1)
        self.assertEqual(result.citations[0].section_ref, "Section 3(p)")


class TestClaimAlignmentVerifier(unittest.TestCase):
    """Test atomic claim extraction and claim-evidence alignment."""

    def setUp(self):
        self.verifier = ClaimAlignmentVerifier()
        self.evidence = [
            make_retrieved_chunk(
                "chunk-1",
                "3. What are not inventions.—The following are not inventions within the meaning of this Act,—"
                "(p) an invention which, in effect, is traditional knowledge or which is an aggregation or duplication of known properties.",
                "Section 3(p)",
                "The Patents Act, 1970",
                "doc-patents-1970",
            )
        ]

    def test_supported_claim(self):
        """Verify supported factual assertion is flagged as SUPPORTED."""
        text = "Under the Patents Act, an invention that is effectively traditional knowledge is not patentable [Ref: doc-patents-1970 | Section 3(p) | doc-patents-1970-v1]."
        claims = self.verifier.extract_atomic_claims(text)
        self.assertEqual(len(claims), 1)

        aligned = self.verifier.verify_alignment(claims, self.evidence)
        self.assertEqual(aligned[0].alignment_status, AlignmentStatus.SUPPORTED)
        self.assertTrue(aligned[0].is_supported)
        self.assertIn("chunk-1", aligned[0].supporting_chunk_ids)

    def test_unsupported_claim(self):
        """Verify unbacked assertion is flagged as UNSUPPORTED."""
        text = "Patent applicants can bypass traditional knowledge checks by paying an expedited fast-track fee of ten thousand rupees."
        claims = self.verifier.extract_atomic_claims(text)
        aligned = self.verifier.verify_alignment(claims, self.evidence)
        self.assertEqual(aligned[0].alignment_status, AlignmentStatus.UNSUPPORTED)
        self.assertFalse(aligned[0].is_supported)
        self.assertIsNotNone(aligned[0].missing_evidence)

    def test_contradicted_claim(self):
        """Verify statement contradicting explicit statutory rule is flagged as CONTRADICTED."""
        text = "Inventions based on traditional knowledge are patentable under Indian law."
        claims = self.verifier.extract_atomic_claims(text)
        aligned = self.verifier.verify_alignment(claims, self.evidence)
        self.assertEqual(aligned[0].alignment_status, AlignmentStatus.CONTRADICTED)
        self.assertFalse(aligned[0].is_supported)


class TestSafeAbstention(unittest.TestCase):
    """Test multi-factor safe abstention policy."""

    def setUp(self):
        self.abstention_service = SafeAbstentionService()
        self.evidence = [
            make_retrieved_chunk("chunk-1", "Valid text", "Section 3(p)", score=0.88),
        ]

    def test_abstain_on_unspecified_jurisdiction(self):
        """Verify abstention when jurisdiction is None."""
        decision = self.abstention_service.evaluate_abstention(
            query="What are the patent rules?",
            retrieved_chunks=self.evidence,
            jurisdiction=None,
        )
        self.assertTrue(decision.should_abstain)
        self.assertEqual(decision.evidence_indicator, EvidenceLevel.ABSTAIN)
        self.assertIn("Jurisdiction is ambiguous", decision.reason)

    def test_abstain_on_out_of_domain_query(self):
        """Verify abstention on inquiries outside curated legal domain."""
        decision = self.abstention_service.evaluate_abstention(
            query="How do I file my income tax return for stock market crypto gains?",
            retrieved_chunks=self.evidence,
            jurisdiction=Jurisdiction.INDIA,
        )
        self.assertTrue(decision.should_abstain)
        self.assertIn("outside the curated domain", decision.reason)

    def test_abstain_on_empty_retrieval(self):
        """Verify abstention when no evidence is retrieved."""
        decision = self.abstention_service.evaluate_abstention(
            query="Some query with no matching chunks",
            retrieved_chunks=[],
            jurisdiction=Jurisdiction.INDIA,
        )
        self.assertTrue(decision.should_abstain)
        self.assertIn("No authoritative legal or regulatory sources", decision.reason)

    def test_abstain_on_contradicted_claim(self):
        """Verify abstention when a claim contradicts statutory evidence."""
        claim = AtomicClaim(
            claim_id="c-1",
            statement="Traditional knowledge is patentable.",
            alignment_status=AlignmentStatus.CONTRADICTED,
            is_supported=False,
            missing_evidence="Contradicts Section 3(p).",
        )
        decision = self.abstention_service.evaluate_abstention(
            query="Can I patent traditional knowledge?",
            retrieved_chunks=self.evidence,
            jurisdiction=Jurisdiction.INDIA,
            claims=[claim],
        )
        self.assertTrue(decision.should_abstain)
        self.assertIn("contradict statutory provisions", decision.reason)


class TestGroundedAnswerGenerator(unittest.TestCase):
    """Test full post-generation orchestration with fallback."""

    def setUp(self):
        # Generator with unconfigured LLM (offline / deterministic synthesis)
        self.generator = GroundedAnswerGenerator(
            llm_service=LLMService(api_key=None),
        )
        self.evidence = [
            make_retrieved_chunk(
                "chunk-1",
                "3. What are not inventions.—(p) an invention which in effect is traditional knowledge is not patentable.",
                "Section 3(p)",
                "The Patents Act, 1970",
                "doc-patents-1970",
                score=0.88,
            )
        ]

    def test_deterministic_synthesis_and_verification(self):
        """Verify generator provides grounded synthesis with citations without crashing when LLM is unconfigured."""
        query = "Which patent provision excludes traditional knowledge?"
        resp = self.generator.generate(
            query=query,
            jurisdiction=Jurisdiction.INDIA,
            evidence_chunks=self.evidence,
        )

        self.assertIsInstance(resp, QueryResponse)
        self.assertFalse(resp.is_abstention)
        self.assertEqual(resp.jurisdiction, Jurisdiction.INDIA)
        self.assertIn("Section 3(p)", resp.answer)
        self.assertGreater(len(resp.citations), 0)
        self.assertEqual(resp.citations[0].section_ref, "Section 3(p)")
        self.assertIn("not legal advice", resp.disclaimer.lower())


if __name__ == "__main__":
    unittest.main()
