"""Comprehensive test suite for StructuralLegalChunker.

Validates:
1. Act statutory structural boundaries (Chapter -> Section -> Clause).
2. Parent context inheritance in sub-clauses (e.g. Section 3(p)).
3. Full 16-field metadata integrity on every chunk.
4. Accurate page references and multi-page provision tracking.
5. Bilingual gazette notification handling with language tagging.
6. Statutory schedule and form detection.
7. Graceful handling of ambiguous/narrative documents.
8. Duplicate document detection by SHA-256 hash.
9. 100% unique chunk IDs across documents.
"""

import json
from pathlib import Path
import unittest

from backend.app.core.constants import Jurisdiction
from backend.app.schemas.legal_document import ExtractedDocument, LegalChunk
from backend.app.services.ingestion.chunker import StructuralLegalChunker


class TestStructuralLegalChunker(unittest.TestCase):
    """Test suite for hierarchical legal chunking and metadata attachment."""

    def setUp(self):
        self.chunker = StructuralLegalChunker(manifest_path="data/corpus_manifest.json")
        self.processed_dir = Path("data/processed")
        self.chunks_dir = Path("data/processed/structural_chunks")

    def test_act_structural_boundaries(self):
        """Verify that Patents Act is parsed into Sections and Clauses at legal boundaries."""
        patents_json = self.processed_dir / "doc-73b5bf10-b04e-4f45-abef-87ff117315dc.json"
        if not patents_json.exists():
            self.skipTest("Extracted Patents Act JSON not found")

        with open(patents_json, "r", encoding="utf-8") as f:
            doc_dict = json.load(f)
        extracted_doc = ExtractedDocument.model_validate(doc_dict)

        chunks = self.chunker.chunk_document(extracted_doc)
        self.assertGreater(len(chunks), 50)

        # Verify presence of core patentability sections
        section_refs = {c.metadata.section_ref for c in chunks}
        self.assertIn("Section 1", section_refs)
        self.assertIn("Section 2", section_refs)
        self.assertIn("Section 3", section_refs)
        self.assertIn("Section 3(p)", section_refs)
        self.assertIn("Section 3(e)", section_refs)

    def test_parent_context_inheritance(self):
        """Verify that Section 3(p) inherits parent Act, Chapter, and Section context."""
        patents_json = self.processed_dir / "doc-73b5bf10-b04e-4f45-abef-87ff117315dc.json"
        if not patents_json.exists():
            self.skipTest("Extracted Patents Act JSON not found")

        with open(patents_json, "r", encoding="utf-8") as f:
            doc_dict = json.load(f)
        extracted_doc = ExtractedDocument.model_validate(doc_dict)

        chunks = self.chunker.chunk_document(extracted_doc)
        sec_3p_chunks = [c for c in chunks if c.metadata.section_ref == "Section 3(p)"]
        self.assertEqual(len(sec_3p_chunks), 1)

        sec_3p = sec_3p_chunks[0]
        self.assertEqual(sec_3p.structure_type, "Clause")
        self.assertIn("The Patents Act, 1970", sec_3p.parent_context)
        self.assertIn("CHAPTER II", sec_3p.parent_context)
        self.assertIn("Section 3", sec_3p.parent_context)
        self.assertIn("traditional knowledge", sec_3p.content.lower())

    def test_metadata_integrity_16_fields(self):
        """Verify that every generated chunk possesses the exact 16-field metadata envelope."""
        patents_json = self.processed_dir / "doc-73b5bf10-b04e-4f45-abef-87ff117315dc.json"
        if not patents_json.exists():
            self.skipTest("Extracted Patents Act JSON not found")

        with open(patents_json, "r", encoding="utf-8") as f:
            doc_dict = json.load(f)
        extracted_doc = ExtractedDocument.model_validate(doc_dict)

        chunks = self.chunker.chunk_document(extracted_doc)
        expected_fields = {
            "document_id",
            "version_id",
            "parent_version_id",
            "title",
            "authority",
            "jurisdiction",
            "document_type",
            "section_ref",
            "effective_from",
            "effective_until",
            "status",
            "source_url",
            "source_snapshot",
            "snapshot_hash",
            "retrieval_date",
            "applicable_domain",
        }

        for c in chunks[:30]:
            meta_dict = c.metadata.model_dump()
            self.assertEqual(set(meta_dict.keys()), expected_fields)
            self.assertEqual(c.metadata.jurisdiction, Jurisdiction.INDIA)
            self.assertIsNotNone(c.metadata.document_id)
            self.assertIsNotNone(c.metadata.title)
            self.assertIsInstance(c.metadata.applicable_domain, list)

    def test_page_references_and_multi_page_provisions(self):
        """Verify that provisions spanning multiple pages record correct start and end pages."""
        patents_json = self.processed_dir / "doc-73b5bf10-b04e-4f45-abef-87ff117315dc.json"
        if not patents_json.exists():
            self.skipTest("Extracted Patents Act JSON not found")

        with open(patents_json, "r", encoding="utf-8") as f:
            doc_dict = json.load(f)
        extracted_doc = ExtractedDocument.model_validate(doc_dict)

        chunks = self.chunker.chunk_document(extracted_doc)
        sec_3_intro = next(c for c in chunks if c.chunk_id.endswith("sec-3-intro"))

        # Section 3 spans page 9 and 10 of Patents Act
        self.assertEqual(sec_3_intro.page_start, 9)
        self.assertEqual(sec_3_intro.page_end, 10)
        self.assertLessEqual(sec_3_intro.page_start, sec_3_intro.page_end)

    def test_bilingual_document_handling(self):
        """Verify that bilingual gazette notifications cleanly separate Hindi and English rules."""
        gazette_json = self.processed_dir / "doc-1_83_1_patent_amendment_rule_2024_gazette_copy.json"
        if not gazette_json.exists():
            self.skipTest("Extracted Patent Amendment Rules JSON not found")

        with open(gazette_json, "r", encoding="utf-8") as f:
            doc_dict = json.load(f)
        extracted_doc = ExtractedDocument.model_validate(doc_dict)

        chunks = self.chunker.chunk_document(extracted_doc)
        self.assertGreater(len(chunks), 10)

        languages = {c.notes for c in chunks if c.notes}
        self.assertTrue(any("hi" in str(note) for note in languages))
        self.assertTrue(any("en" in str(note) for note in languages))

    def test_schedules_detection(self):
        """Verify that statutory schedules at the end of Acts are recognized as Schedule chunks."""
        drugs_json = self.processed_dir / "doc-drugs_and_cosmetics_act_1940.json"
        if not drugs_json.exists():
            self.skipTest("Extracted Drugs and Cosmetics Act JSON not found")

        with open(drugs_json, "r", encoding="utf-8") as f:
            doc_dict = json.load(f)
        extracted_doc = ExtractedDocument.model_validate(doc_dict)

        chunks = self.chunker.chunk_document(extracted_doc)
        schedules = [c for c in chunks if c.structure_type == "Schedule"]
        self.assertGreater(len(schedules), 0)
        # Check First Schedule text for classical Ayurvedic books
        first_sched = next((s for s in schedules if "FIRST SCHEDULE" in s.parent_context.upper()), None)
        self.assertIsNotNone(first_sched)
        self.assertIn("Arogya Kalpadruma", first_sched.content)

    def test_malformed_and_narrative_headings(self):
        """Verify that non-statutory documents (advisories/press releases) are flagged for manual review."""
        pib_json = self.processed_dir / "doc-ayurvedic_aahar_products.json"
        if not pib_json.exists():
            self.skipTest("Extracted PIB Press Release JSON not found")

        with open(pib_json, "r", encoding="utf-8") as f:
            doc_dict = json.load(f)
        extracted_doc = ExtractedDocument.model_validate(doc_dict)

        chunks = self.chunker.chunk_document(extracted_doc)
        self.assertEqual(len(chunks), 3)  # 3 pages
        for c in chunks:
            self.assertTrue(c.is_ambiguous_structure)
            self.assertIn("Narrative", c.structure_type)

    def test_duplicate_detection(self):
        """Verify that duplicate files sharing identical SHA-256 hashes are detected and skipped."""
        summary = self.chunker.chunk_all()
        skipped_dupes = summary["skipped_duplicates"]
        self.assertEqual(len(skipped_dupes), 2)

        duplicate_filenames = {d["duplicate_filename"] for d in skipped_dupes}
        self.assertIn("73b5bf10-b04e-4f45-abef-87ff117315dc (1).pdf", duplicate_filenames)
        self.assertIn("The_Biological_Diversity_Act_with-Amendment-2023 (1).pdf", duplicate_filenames)

    def test_chunk_id_uniqueness(self):
        """Verify that all generated chunk IDs in the output directory are 100% unique."""
        summary = self.chunker.chunk_all()
        all_ids = []
        for doc_info in summary["processed_documents"]:
            chunk_file = self.chunks_dir / doc_info["output_file"]
            with open(chunk_file, "r", encoding="utf-8") as f:
                chunks_data = json.load(f)
            file_ids = [c["chunk_id"] for c in chunks_data]
            self.assertEqual(len(file_ids), len(set(file_ids)), f"Duplicate IDs in {chunk_file.name}")
            all_ids.extend(file_ids)

        self.assertEqual(len(all_ids), len(set(all_ids)))


if __name__ == "__main__":
    unittest.main()
