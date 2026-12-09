"""Unit and integration tests for International Citation Verification & Comparative Claim Alignment (Task 3.3).

Verifies the 13 required test criteria:
1. Valid international treaty article citation
2. Invalid article pinpoint
3. Citation document identity mismatch
4. Citation jurisdiction mismatch
5. Missing or malformed international metadata
6. Supported international claim
7. Unsupported cross-jurisdiction claim
8. Domestic law incorrectly generalized internationally
9. International treaty incorrectly represented as domestic law
10. Comparative claims with evidence from both contexts
11. Comparative claims with evidence from only one context
12. Safe abstention for unverifiable citations
13. No regressions in existing India-only citation verification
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
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.schemas.verification import AlignmentStatus, AtomicClaim
from backend.app.services.verification.abstention import SafeAbstentionService
from backend.app.services.verification.citation import CitationVerifier
from backend.app.services.verification.claim_alignment import ClaimAlignmentVerifier


def _create_mock_chunk(
    chunk_id: str,
    doc_id: str,
    doc_type: str,
    section_ref: str,
    parent_ctx: str,
    content: str,
    score: float = 0.85,
    jurisdiction: str = "INTERNATIONAL",
) -> RetrievedChunk:
    """Helper to assemble a structural chunk with full 16-field legal metadata."""
    jur_enum = None
    if jurisdiction in ["INDIA", "INTERNATIONAL"]:
        jur_enum = Jurisdiction(jurisdiction)

    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        title=f"Official Title for {doc_id}",
        authority="WTO / International Treaty Body" if jurisdiction == "INTERNATIONAL" else "Govt of India",
        jurisdiction=jur_enum,
        document_type=DocumentType(doc_type),
        section_ref=section_ref,
        parent_context=parent_ctx,
        applicable_domain=["International Law", "IPR", "TRIPS", "Traditional Knowledge"],
        status=LegalStatus.ACTIVE,
        effective_from=date(1995, 1, 1),
        effective_until=None,
        retrieval_date=date(2026, 11, 3),
        source_url=f"https://official.treaty.org/{doc_id}",
        source_snapshot=f"snapshot_{doc_id}.pdf",
        snapshot_hash="sha256:fedcba9876543210mockhash",
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context=parent_ctx,
        structure_type="Article" if doc_type == "Treaty" else "Section",
        page_start=1,
        page_end=3,
        is_ambiguous_structure=False,
        score=score,
        distance=round(1.0 - score, 4),
        metadata=meta,
    )


class TestInternationalVerification(unittest.TestCase):
    """Test suite for international citation verification and cross-jurisdictional claim alignment."""

    @classmethod
    def setUpClass(cls):
        cls.citation_verifier = CitationVerifier()
        cls.claim_verifier = ClaimAlignmentVerifier()
        cls.abstention = SafeAbstentionService()

        # Reusable international mock chunks
        cls.trips_art27 = _create_mock_chunk(
            chunk_id="doc-trips-1994-art-27",
            doc_id="doc-trips-1994",
            doc_type="Treaty",
            section_ref="Article 27",
            parent_ctx="[TRIPS Agreement > Part II Section 5 > Article 27]",
            content=(
                "Article 27\nPatentable Subject Matter\n"
                "1. Subject to the provisions of paragraphs 2 and 3, patents shall be available for any "
                "inventions, whether products or processes, in all fields of technology, provided that they "
                "are new, involve an inventive step and are capable of industrial application.\n"
                "2. Members may exclude from patentability inventions, the prevention within their territory "
                "of the commercial exploitation of which is necessary to protect ordre public or morality...\n"
                "3. Members may also exclude from patentability: (a) diagnostic, therapeutic and surgical methods "
                "for the treatment of humans or animals; (b) plants and animals other than micro-organisms..."
            ),
            score=0.92,
            jurisdiction="INTERNATIONAL",
        )

        cls.cbd_art15 = _create_mock_chunk(
            chunk_id="doc-cbd-1992-art-15",
            doc_id="doc-cbd-1992",
            doc_type="Treaty",
            section_ref="Article 15",
            parent_ctx="[Convention on Biological Diversity > Article 15]",
            content=(
                "Article 15\nAccess to Genetic Resources\n"
                "1. Recognizing the sovereign rights of States over their natural resources, the authority to "
                "determine access to genetic resources rests with the national governments and is subject to national legislation.\n"
                "5. Access to genetic resources shall be subject to prior informed consent of the Contracting Party "
                "providing such resources, unless otherwise determined by that Party.\n"
                "7. Each Contracting Party shall take legislative, administrative or policy measures with the aim of "
                "sharing in a fair and equitable way the results of research and development and the benefits arising from commercial utilization."
            ),
            score=0.90,
            jurisdiction="INTERNATIONAL",
        )

        # Reusable Indian mock chunk
        cls.india_sec3p = _create_mock_chunk(
            chunk_id="act-patents-1970-sec-3p",
            doc_id="act-patents-1970",
            doc_type="Statute",
            section_ref="Section 3(p)",
            parent_ctx="[Patents Act, 1970 > Chapter II > Section 3(p)]",
            content=(
                "Section 3. Inventions not patentable.\n"
                "The following are not inventions within the meaning of this Act,—\n"
                "(p) an invention which in effect, is traditional knowledge or which is an aggregation or "
                "duplication of known properties of traditionally known component or components."
            ),
            score=0.95,
            jurisdiction="INDIA",
        )

    def test_01_valid_international_treaty_citation(self):
        """1. Valid international treaty article citation verifies cleanly with provenance."""
        draft_text = (
            "Under Article 27 of the TRIPS Agreement, patents must be available for any inventions "
            "[Ref: doc-trips-1994 | Article 27 | doc-trips-1994-v1]. "
            "Additionally, access to genetic resources requires prior informed consent under CBD "
            "[Ref: doc-cbd-1992 | Article 15 | doc-cbd-1992-v1]."
        )
        res = self.citation_verifier.verify_citations(draft_text, [self.trips_art27, self.cbd_art15])

        self.assertTrue(res.is_valid)
        self.assertEqual(res.total_citations, 2)
        self.assertEqual(res.verified_citations, 2)
        self.assertEqual(len(res.unbacked_citations), 0)

        cits = {c.document_id: c for c in res.citations}
        self.assertEqual(cits["doc-trips-1994"].jurisdiction, Jurisdiction.INTERNATIONAL)
        self.assertEqual(cits["doc-trips-1994"].section_ref, "Article 27")
        self.assertIn("Multilateral Treaty", cits["doc-trips-1994"].legal_context)

        self.assertEqual(cits["doc-cbd-1992"].jurisdiction, Jurisdiction.INTERNATIONAL)
        self.assertEqual(cits["doc-cbd-1992"].section_ref, "Article 15")

    def test_02_invalid_article_pinpoint(self):
        """2. Citation citing an invalid or non-existent article pinpoint fails verification."""
        # Non-existent Article 99 in TRIPS
        draft_text = "Under TRIPS [Ref: doc-trips-1994 | Article 99 | doc-trips-1994-v1], rules apply."
        res = self.citation_verifier.verify_citations(draft_text, [self.trips_art27])

        self.assertFalse(res.is_valid)
        self.assertEqual(len(res.unbacked_citations), 1)
        self.assertEqual(res.mismatches[0]["reason"], "pinpoint_mismatch")

        # Non-existent paragraph 9 in Article 27 (only 1, 2, 3 exist)
        draft_text_p9 = "Under TRIPS [Ref: doc-trips-1994 | Article 27(9) | doc-trips-1994-v1], rules apply."
        res_p9 = self.citation_verifier.verify_citations(draft_text_p9, [self.trips_art27])
        self.assertFalse(res_p9.is_valid)
        self.assertEqual(res_p9.mismatches[0]["reason"], "pinpoint_mismatch")

        # Substring collision prevention: Article 2 must NOT match Article 27
        draft_text_art2 = "Under TRIPS [Ref: doc-trips-1994 | Article 2 | doc-trips-1994-v1], provisions exist."
        res_art2 = self.citation_verifier.verify_citations(draft_text_art2, [self.trips_art27])
        self.assertFalse(res_art2.is_valid)
        self.assertEqual(res_art2.mismatches[0]["reason"], "pinpoint_mismatch")

    def test_03_citation_document_identity_mismatch(self):
        """3. Tag with mismatched document ID fails identity verification."""
        # Citing Patents Act section under TRIPS doc_id
        draft_text = "Under Section 3(p) [Ref: doc-trips-1994 | Section 3(p) | doc-trips-1994-v1]."
        res = self.citation_verifier.verify_citations(draft_text, [self.trips_art27])

        self.assertFalse(res.is_valid)
        self.assertEqual(len(res.unbacked_citations), 1)

        # Citing a completely unknown/unretrieved document ID
        draft_text_unknown = "Under WIPO [Ref: doc-unretrieved-treaty | Article 1 | v1]."
        res_unk = self.citation_verifier.verify_citations(draft_text_unknown, [self.trips_art27])
        self.assertFalse(res_unk.is_valid)
        self.assertEqual(res_unk.mismatches[0]["reason"], "document_identity_mismatch")

    def test_04_citation_jurisdiction_mismatch(self):
        """4. Tag claiming a contradictory jurisdiction fails verification."""
        # 4-part tag claiming INTERNATIONAL for Indian Patents Act
        draft_text_in = "Patents Act [Ref: act-patents-1970 | Section 3(p) | act-patents-1970-v1 | INTERNATIONAL]."
        res_in = self.citation_verifier.verify_citations(draft_text_in, [self.india_sec3p])
        self.assertFalse(res_in.is_valid)
        self.assertEqual(res_in.mismatches[0]["reason"], "jurisdiction_mismatch")

        # 4-part tag claiming INDIA for WTO TRIPS
        draft_text_intl = "TRIPS [Ref: doc-trips-1994 | Article 27 | doc-trips-1994-v1 | INDIA]."
        res_intl = self.citation_verifier.verify_citations(draft_text_intl, [self.trips_art27])
        self.assertFalse(res_intl.is_valid)
        self.assertEqual(res_intl.mismatches[0]["reason"], "jurisdiction_mismatch")

    def test_05_missing_or_malformed_international_metadata(self):
        """5. Chunks with missing or null jurisdiction metadata fail verification."""
        corrupt_chunk = _create_mock_chunk(
            chunk_id="corrupt-trips",
            doc_id="doc-trips-1994",
            doc_type="Treaty",
            section_ref="Article 27",
            parent_ctx="Context",
            content="TRIPS content",
            jurisdiction="UNKNOWN",
        )
        corrupt_chunk.metadata.jurisdiction = None

        draft_text = "Under TRIPS [Ref: doc-trips-1994 | Article 27 | doc-trips-1994-v1]."
        res = self.citation_verifier.verify_citations(draft_text, [corrupt_chunk])
        self.assertFalse(res.is_valid)
        self.assertEqual(res.mismatches[0]["reason"], "malformed_metadata")

    def test_06_supported_international_claim(self):
        """6. Substantive international treaty claim entails from retrieved international evidence."""
        claim = AtomicClaim(
            claim_id="c-1",
            statement="Under TRIPS Article 27, patents must be available for products and processes in all fields of technology.",
        )
        verified_claims = self.claim_verifier.verify_alignment(
            claims=[claim],
            evidence_chunks=[self.trips_art27],
            jurisdiction=JurisdictionMode.INTERNATIONAL,
        )

        self.assertEqual(verified_claims[0].alignment_status, AlignmentStatus.SUPPORTED)
        self.assertTrue(verified_claims[0].is_supported)
        self.assertIn("doc-trips-1994-art-27", verified_claims[0].supporting_chunk_ids)

    def test_07_unsupported_cross_jurisdiction_claim(self):
        """7. Claim asserting Indian domestic requirements is unsupported when only international evidence is provided."""
        # Claim about domestic Indian approval steps
        claim = AtomicClaim(
            claim_id="c-cross",
            statement="Foreign applicants must obtain mandatory prior approval from the National Biodiversity Authority of India under the Patents Act.",
        )
        # Provided with ONLY TRIPS evidence (which does not contain Indian NBA provisions)
        verified_claims = self.claim_verifier.verify_alignment(
            claims=[claim],
            evidence_chunks=[self.trips_art27],
            jurisdiction=JurisdictionMode.INTERNATIONAL,
        )

        self.assertEqual(verified_claims[0].alignment_status, AlignmentStatus.UNSUPPORTED)
        self.assertFalse(verified_claims[0].is_supported)

    def test_08_domestic_law_incorrectly_generalized_internationally(self):
        """8. Claim asserting Indian Section 3(p) binds foreign patent offices is flagged as contradicted."""
        claim = AtomicClaim(
            claim_id="c-territorial",
            statement="Section 3(p) of the Indian Patents Act applies to foreign patent offices and binds the USPTO from granting patents on traditional knowledge.",
        )
        verified = self.claim_verifier.verify_alignment(
            claims=[claim],
            evidence_chunks=[self.india_sec3p, self.trips_art27],
            jurisdiction=JurisdictionMode.COMPARATIVE,
        )

        self.assertEqual(verified[0].alignment_status, AlignmentStatus.CONTRADICTED)
        self.assertFalse(verified[0].is_supported)
        self.assertTrue(verified[0].context_mismatch)
        self.assertIn("territoriality", verified[0].missing_evidence.lower())

    def test_09_international_treaty_incorrectly_represented_as_domestic_law(self):
        """9. Claim asserting TRIPS directly grants an Indian patent is flagged as contradicted."""
        claim = AtomicClaim(
            claim_id="c-treaty-grant",
            statement="TRIPS directly grants an Indian patent to inventors without requiring an examination by the Indian Patent Office.",
        )
        verified = self.claim_verifier.verify_alignment(
            claims=[claim],
            evidence_chunks=[self.india_sec3p, self.trips_art27],
            jurisdiction=JurisdictionMode.COMPARATIVE,
        )

        self.assertEqual(verified[0].alignment_status, AlignmentStatus.CONTRADICTED)
        self.assertFalse(verified[0].is_supported)
        self.assertTrue(verified[0].context_mismatch)
        self.assertIn("jurisdictional authority", verified[0].missing_evidence.lower())

    def test_10_comparative_claims_with_both_contexts(self):
        """10. Comparative alignment preserves independent evaluation across domestic and international partitions."""
        c_dom = AtomicClaim(
            claim_id="c-dom",
            statement="Under Indian patent law, Section 3(p) explicitly excludes traditional knowledge from patentability.",
        )
        c_intl = AtomicClaim(
            claim_id="c-intl",
            statement="Under TRIPS Article 27, member states may exclude diagnostic, therapeutic, and surgical methods from patentability.",
        )

        verified = self.claim_verifier.verify_alignment(
            claims=[c_dom, c_intl],
            evidence_chunks=[self.india_sec3p, self.trips_art27],
            jurisdiction=JurisdictionMode.COMPARATIVE,
        )

        # Domestic claim verified against India chunk
        self.assertEqual(verified[0].alignment_status, AlignmentStatus.SUPPORTED)
        self.assertTrue(verified[0].is_supported)
        self.assertEqual(verified[0].claim_jurisdiction, JurisdictionMode.INDIA)
        self.assertIn("act-patents-1970-sec-3p", verified[0].supporting_chunk_ids)
        self.assertNotIn("doc-trips-1994-art-27", verified[0].supporting_chunk_ids)

        # International claim verified against TRIPS chunk
        self.assertEqual(verified[1].alignment_status, AlignmentStatus.SUPPORTED)
        self.assertTrue(verified[1].is_supported)
        self.assertEqual(verified[1].claim_jurisdiction, JurisdictionMode.INTERNATIONAL)
        self.assertIn("doc-trips-1994-art-27", verified[1].supporting_chunk_ids)
        self.assertNotIn("act-patents-1970-sec-3p", verified[1].supporting_chunk_ids)

    def test_11_comparative_claims_with_one_context_missing(self):
        """11. Comparative synthesis with one missing side flags incomplete comparative evidence."""
        # Comparative claim spanning both regimes, but ONLY Indian evidence is supplied
        c_comp = AtomicClaim(
            claim_id="c-comp",
            statement="In comparison, while Indian law excludes traditional knowledge, international treaties differ in standard.",
        )
        c_intl = AtomicClaim(
            claim_id="c-intl",
            statement="TRIPS Article 27 requires member states to provide patent protection for pharmaceutical products.",
        )

        verified = self.claim_verifier.verify_alignment(
            claims=[c_comp, c_intl],
            evidence_chunks=[self.india_sec3p],  # Only Indian evidence; international missing
            jurisdiction=JurisdictionMode.COMPARATIVE,
        )

        # Comparative claim is partially supported due to missing international side
        self.assertEqual(verified[0].alignment_status, AlignmentStatus.PARTIALLY_SUPPORTED)
        self.assertFalse(verified[0].is_supported)
        self.assertIn("international treaty evidence is missing", verified[0].missing_evidence)

        # International claim has 0 international evidence
        self.assertEqual(verified[1].alignment_status, AlignmentStatus.UNSUPPORTED)
        self.assertFalse(verified[1].is_supported)
        self.assertTrue(verified[1].context_mismatch)

    def test_12_safe_abstention_for_unverifiable_citations(self):
        """12. Safe abstention triggers when emitted citations fail verification."""
        draft_text = "Article 99 mandates this [Ref: doc-trips-1994 | Article 99 | doc-trips-1994-v1]."
        cit_result = self.citation_verifier.verify_citations(draft_text, [self.trips_art27])

        self.assertFalse(cit_result.is_valid)

        decision = self.abstention.evaluate_abstention(
            query="What are TRIPS patent rules?",
            retrieved_chunks=[self.trips_art27],
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            claims=[],
            citation_result=cit_result,
        )

        self.assertTrue(decision.should_abstain)
        self.assertEqual(decision.evidence_indicator, EvidenceLevel.ABSTAIN)
        self.assertIn("failed verification", decision.reason.lower())

    def test_13_no_regressions_in_india_only_verification(self):
        """13. Existing Indian citation verification and claim alignment retain exact baseline behavior."""
        # 1. Valid Indian citation
        draft_text = "Under Indian law, Section 3(p) excludes traditional knowledge [Ref: act-patents-1970 | Section 3(p) | act-patents-1970-v1]."
        res = self.citation_verifier.verify_citations(draft_text, [self.india_sec3p])
        self.assertTrue(res.is_valid)
        self.assertEqual(len(res.citations), 1)
        self.assertEqual(res.citations[0].jurisdiction, Jurisdiction.INDIA)
        self.assertEqual(res.citations[0].section_ref, "Section 3(p)")

        # 2. Indian contradiction (TK is patentable)
        claim_bad = AtomicClaim(
            claim_id="c-bad",
            statement="Traditional knowledge is patentable under the Patents Act, 1970.",
        )
        verified_bad = self.claim_verifier.verify_alignment(
            claims=[claim_bad],
            evidence_chunks=[self.india_sec3p],
            jurisdiction=JurisdictionMode.INDIA,
        )
        self.assertEqual(verified_bad[0].alignment_status, AlignmentStatus.CONTRADICTED)

        # 3. Indian supported claim
        claim_good = AtomicClaim(
            claim_id="c-good",
            statement="Section 3(p) provides that an invention which in effect is traditional knowledge is not patentable.",
        )
        verified_good = self.claim_verifier.verify_alignment(
            claims=[claim_good],
            evidence_chunks=[self.india_sec3p],
            jurisdiction=JurisdictionMode.INDIA,
        )
        self.assertEqual(verified_good[0].alignment_status, AlignmentStatus.SUPPORTED)
        self.assertTrue(verified_good[0].is_supported)


if __name__ == "__main__":
    unittest.main()

