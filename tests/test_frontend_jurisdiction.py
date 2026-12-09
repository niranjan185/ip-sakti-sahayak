"""Integration and contract tests for Multi-Jurisdiction Web UI & Switcher (Task 3.4).

Verifies the full end-to-end frontend-backend contracts:
1. JurisdictionMode values ('INDIA', 'INTERNATIONAL', 'COMPARATIVE') serialize and deserialize properly.
2. QueryRequest accepting jurisdiction returns typed QueryResponse matching frontend expectations.
3. Comparative guidance produces delineated 3-part sections recognizable by MessageItem parser.
4. Comparative breakdown dictionary supplies exact integer counts and gap flags.
5. Evidentiary gap disclosure is rendered without throwing or breaking response schema.
6. Citation models contain jurisdiction origin, legal_context, and canonical source_url.
7. Category-conditioning context works seamlessly alongside multi-jurisdiction modes.
8. Safe abstention responses preserve jurisdiction tag for clear frontend user feedback.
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
from backend.app.schemas.query import QueryRequest
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.services.generation.generator import GroundedAnswerGenerator


def _create_mock_chunk(
    chunk_id: str,
    doc_id: str,
    doc_type: DocumentType,
    section_ref: str,
    content: str,
    jurisdiction: str = "INDIA",
    source_url: str = "https://official.gov/source",
    legal_context: str = "Indian Domestic Statutory Law",
    score: float = 0.92,
) -> RetrievedChunk:
    """Helper to assemble a test chunk with legal metadata."""
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        title=f"Official Title for {doc_id}",
        authority="Parliament of India" if jurisdiction == "INDIA" else "WTO / Treaty Body",
        jurisdiction=Jurisdiction(jurisdiction),
        document_type=doc_type,
        section_ref=section_ref,
        parent_context="Chapter I",
        applicable_domain=["IPR", "Traditional Knowledge"],
        status=LegalStatus.ACTIVE,
        effective_from=date(2005, 1, 1),
        retrieval_date=date(2026, 10, 1),
        source_url=source_url,
        source_snapshot=f"snapshot_{doc_id}.txt",
        content_hash="abc123hash",
        legal_context=legal_context,
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context="Chapter I",
        structure_type="Section" if doc_type == DocumentType.STATUTE else "Article",
        page_start=1,
        page_end=2,
        is_ambiguous_structure=False,
        score=score,
        distance=round(1.0 - score, 4),
        metadata=meta,
    )


class TestFrontendJurisdictionContract(unittest.TestCase):
    """Test frontend-backend contract integration for Task 3.4."""

    def setUp(self):
        self.generator = GroundedAnswerGenerator()

    def test_01_query_request_jurisdiction_modes(self):
        """QueryRequest accepts INDIA, INTERNATIONAL, and COMPARATIVE."""
        for mode in [JurisdictionMode.INDIA, JurisdictionMode.INTERNATIONAL, JurisdictionMode.COMPARATIVE]:
            req = QueryRequest(query="Test legal query?", jurisdiction=mode)
            self.assertEqual(req.jurisdiction, mode)

        # String enum conversion
        req_str = QueryRequest(query="Test query", jurisdiction="COMPARATIVE")
        self.assertEqual(req_str.jurisdiction, JurisdictionMode.COMPARATIVE)

    def test_02_comparative_response_structure_and_breakdown(self):
        """Comparative query response includes comparative_breakdown with chunk counts and gap flags."""
        india_chunk = _create_mock_chunk(
            "chunk-in-1",
            "IN-ACT-1970-039",
            DocumentType.STATUTE,
            "Section 3(p)",
            (
                "Traditional knowledge is excluded from patentability under Section 3(p) as an invention. "
                "National Biodiversity Authority and Controller General of Patents oversee compliance under Indian legislation."
            ),
            jurisdiction="INDIA",
            legal_context="Indian Domestic Statutory Law",
        )
        intl_chunk = _create_mock_chunk(
            "chunk-intl-1",
            "INT-TRT-1994-TRIPS",
            DocumentType.TREATY,
            "Article 27",
            (
                "Patentable subject matter requirements establish that patents shall be available for any inventions. "
                "International treaties establish overarching multilateral frameworks, sovereign rights, "
                "prior informed consent (PIC), and patent minimum standards across contracting parties."
            ),
            jurisdiction="INTERNATIONAL",
            source_url="https://www.wto.org/trips",
            legal_context="Multilateral Treaty",
        )

        resp = self.generator.generate(
            query="Compare Indian Section 3(p) traditional knowledge with TRIPS Article 27 patentable subject matter",
            jurisdiction=JurisdictionMode.COMPARATIVE,
            evidence_chunks=[india_chunk, intl_chunk],
        )

        self.assertFalse(resp.is_abstention)
        self.assertEqual(resp.jurisdiction, JurisdictionMode.COMPARATIVE)
        self.assertIsNotNone(resp.comparative_breakdown)
        self.assertEqual(resp.comparative_breakdown["india_chunks_retrieved"], 1)
        self.assertEqual(resp.comparative_breakdown["international_chunks_retrieved"], 1)
        self.assertFalse(resp.comparative_breakdown["india_gap_detected"])
        self.assertFalse(resp.comparative_breakdown["international_gap_detected"])

        # Check partitioned section headers expected by MessageItem parser
        self.assertIn("1. Indian Domestic Statutory Position:", resp.answer)
        self.assertIn("2. International Legal Frameworks & Treaties:", resp.answer)
        self.assertIn("3. Comparative Observations & Jurisdictional Boundaries:", resp.answer)

    def test_03_comparative_evidentiary_gap_reported(self):
        """When one jurisdiction has zero evidence, deterministic comparative synthesis discloses gap."""
        intl_chunk = _create_mock_chunk(
            "chunk-intl-1",
            "INT-TRT-1994-TRIPS",
            DocumentType.TREATY,
            "Article 27",
            "Patents shall be available for any inventions across WTO member countries.",
            jurisdiction="INTERNATIONAL",
        )

        synthesis = self.generator.generate_deterministic_synthesis(
            query="Compare Indian law with TRIPS Article 27 patentable subject matter",
            jurisdiction=JurisdictionMode.COMPARATIVE,
            evidence_chunks=[intl_chunk],
        )

        self.assertIn("1. Indian Domestic Statutory Position:", synthesis)
        self.assertIn("Evidentiary Gap: No Indian domestic statutory or regulatory provisions were retrieved", synthesis)
        self.assertIn("2. International Legal Frameworks & Treaties:", synthesis)
        self.assertIn("3. Comparative Observations & Jurisdictional Boundaries:", synthesis)

    def test_04_citation_provenance_contains_jurisdiction_and_source_url(self):
        """Verified citations contain jurisdiction, legal_context, and source_url."""
        intl_chunk = _create_mock_chunk(
            "chunk-cbd-1",
            "INT-TRT-1992-CBD",
            DocumentType.TREATY,
            "Article 15",
            (
                "Article 15. Access to Genetic Resources.\n"
                "1. Recognizing the sovereign rights of States over their natural resources, the authority to "
                "determine access to genetic resources rests with the national governments and is subject to national legislation.\n"
                "5. Access to genetic resources shall be subject to prior informed consent of the Contracting Party."
            ),
            jurisdiction="INTERNATIONAL",
            source_url="https://www.cbd.int/convention/articles/?a=cbd-15",
            legal_context="Multilateral Environmental Agreement",
        )

        resp = self.generator.generate(
            query="CBD Article 15 sovereign rights and prior informed consent for genetic resources",
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            evidence_chunks=[intl_chunk],
        )

        self.assertFalse(resp.is_abstention)
        self.assertGreater(len(resp.citations), 0)
        cit = resp.citations[0]
        self.assertEqual(cit.jurisdiction, Jurisdiction.INTERNATIONAL)
        self.assertEqual(cit.source_url, "https://www.cbd.int/convention/articles/?a=cbd-15")
        self.assertEqual(cit.legal_context, "International Legal Instrument / Multilateral Treaty")
        self.assertEqual(cit.section_ref, "Article 15")

    def test_05_category_context_coexists_with_jurisdiction(self):
        """Product category context is correctly preserved in response alongside jurisdiction."""
        chunk = _create_mock_chunk(
            "chunk-c1",
            "IN-ACT-1940-023",
            DocumentType.STATUTE,
            "Section 3(a)",
            (
                "Section 3(a). Ayurvedic, Siddha or Unani drug includes all medicines intended for internal or external "
                "use for or in the diagnosis, treatment, mitigation or prevention of disease or disorder in human beings "
                "or animals, and manufactured exclusively in accordance with the formulae described in the authoritative books "
                "specified in the First Schedule."
            ),
            jurisdiction="INDIA",
        )

        resp = self.generator.generate(
            query="Classical Ayurvedic, Siddha or Unani drug definitions under Section 3(a)",
            jurisdiction=JurisdictionMode.INDIA,
            evidence_chunks=[chunk],
            product_category="classical_generic_asu",
        )

        self.assertFalse(resp.is_abstention)
        self.assertEqual(resp.applied_category, "classical_generic_asu")
        self.assertEqual(resp.jurisdiction, JurisdictionMode.INDIA)

    def test_06_safe_abstention_preserves_jurisdiction(self):
        """When system abstains, response maintains the active jurisdiction for UI continuity."""
        resp = self.generator.generate(
            query="Real estate law in France",
            jurisdiction=JurisdictionMode.INDIA,
            evidence_chunks=[],
        )

        self.assertTrue(resp.is_abstention)
        self.assertEqual(resp.evidence_indicator, EvidenceLevel.ABSTAIN)
        self.assertEqual(resp.jurisdiction, JurisdictionMode.INDIA)
        self.assertTrue(
            "Safe Abstention" in resp.answer or "Unable to provide substantive guidance" in resp.answer
        )


if __name__ == "__main__":
    unittest.main()
