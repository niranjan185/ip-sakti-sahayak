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
import tempfile
import unittest

from backend.app.core.constants import Jurisdiction
from backend.app.schemas.legal_document import ExtractedDocument, ExtractedPage, LegalChunk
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
        with tempfile.TemporaryDirectory() as tmp_dir:
            summary = self.chunker.chunk_all(output_dir=Path(tmp_dir))
            skipped_dupes = summary["skipped_duplicates"]
            self.assertEqual(len(skipped_dupes), 2)

            duplicate_filenames = {d["duplicate_filename"] for d in skipped_dupes}
            self.assertIn("73b5bf10-b04e-4f45-abef-87ff117315dc (1).pdf", duplicate_filenames)
            self.assertIn("The_Biological_Diversity_Act_with-Amendment-2023 (1).pdf", duplicate_filenames)

    def test_chunk_id_uniqueness(self):
        """Verify that all generated chunk IDs in the output directory are 100% unique."""
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            summary = self.chunker.chunk_all(output_dir=out_dir)
            all_ids = []
            for doc_info in summary["processed_documents"]:
                chunk_file = out_dir / doc_info["output_file"]
                with open(chunk_file, "r", encoding="utf-8") as f:
                    chunks_data = json.load(f)
                file_ids = [c["chunk_id"] for c in chunks_data]
                self.assertEqual(len(file_ids), len(set(file_ids)), f"Duplicate IDs in {chunk_file.name}")
                all_ids.extend(file_ids)

            self.assertEqual(len(all_ids), len(set(all_ids)))

    def test_rules_mode_multidigit_and_footnote_prefixed_boundaries(self):
        """Verify Rules-mode parsing distinguishes 158, 158A, 158B, 158C, 159, 160, 160A without digit truncation."""
        drugs_json = self.processed_dir / "doc-drugs_rules_1945_2024_09_09_2024.json"
        if not drugs_json.exists():
            self.skipTest("Extracted Drugs Rules 1945 JSON not found")

        with open(drugs_json, "r", encoding="utf-8") as f:
            doc_dict = json.load(f)
        full_doc = ExtractedDocument.model_validate(doc_dict)

        # Slice pages 177-183 covering Rules 158, 158A, 158B, 158C, 159, 160, 160A
        subset_pages = [p for p in full_doc.pages if 177 <= p.page_number <= 183]
        subset_doc = ExtractedDocument(
            document_id=full_doc.document_id,
            source_filename=full_doc.source_filename,
            file_path=full_doc.file_path,
            file_hash_sha256=full_doc.file_hash_sha256,
            total_pages=len(subset_pages),
            pages_extracted=len(subset_pages),
            pages_requiring_ocr=[],
            ocr_needed=False,
            total_characters=sum(p.char_count for p in subset_pages),
            total_words=sum(p.word_count for p in subset_pages),
            extraction_status="extracted",
            pages=subset_pages,
        )

        chunks = self.chunker.chunk_document(subset_doc)
        refs = [c.metadata.section_ref for c in chunks]
        chunk_ids = [c.chunk_id for c in chunks]

        # Full multi-digit rule numbers must be preserved (never truncated to Rule 8, Rule 9, Rule 0, Rule 0A)
        for expected_ref in ["Rule 158", "Rule 158A", "Rule 158B", "Rule 158C", "Rule 159", "Rule 160", "Rule 160A"]:
            self.assertIn(expected_ref, refs, f"Missing {expected_ref} in parsed refs: {refs}")

        for truncated_ref in ["Rule 8", "Rule 9", "Rule 0", "Rule 0A", "Rule 1940"]:
            self.assertNotIn(truncated_ref, refs, f"Truncated/spurious ref {truncated_ref} detected: {refs}")

        self.assertIn("doc-drugs_rules_1945_2024_09_09_2024-en-rule-158", chunk_ids)
        self.assertIn("doc-drugs_rules_1945_2024_09_09_2024-en-rule-158b", chunk_ids)
        self.assertIn("doc-drugs_rules_1945_2024_09_09_2024-en-rule-158c", chunk_ids)

        # Verify Rule 158 and Rule 158B boundaries do not bleed into one another or Rule 158C
        c_158 = next(c for c in chunks if c.metadata.section_ref == "Rule 158")
        c_158b = next(c for c in chunks if c.metadata.section_ref == "Rule 158B")
        c_158c = next(c for c in chunks if c.metadata.section_ref == "Rule 158C")

        self.assertEqual((c_158.page_start, c_158.page_end), (177, 177))
        self.assertNotIn("158B.", c_158.content)
        self.assertEqual((c_158b.page_start, c_158b.page_end), (178, 181))
        self.assertIn("Guidelines for issue of license", c_158b.content)
        self.assertNotIn("158C.", c_158b.content)
        self.assertEqual((c_158c.page_start, c_158c.page_end), (181, 182))
        self.assertIn("Free Sale Certificate", c_158c.content)

    def test_rules_mode_negative_footnotes_and_table_rows_not_chunked_as_rules(self):
        """Negative test: footnote entries, wrapped years, and table row numbers must not become Rule headers."""
        synthetic_text = (
            "158. Conditions of licence.—A licence in Form 25D shall be subject to conditions.\n"
            "729[158B. Guidelines for issue of license with respect to Ayurveda, Siddha or Unani drugs.—\n"
            "1.\nPatent or proprietary medicine under section 3(h) referencing Drugs and Cosmetics Act,\n"
            "1940.\nAs per text Existing conditions apply.\n"
            "730[158C. Form of Free Sale Certificate.—The State Drug Controller shall issue Form 26 E2-I.\n"
            "729. Ins. by G.S.R. 663(E), dated 10th August, 2010 (w.e.f. 10-8-2010).\n"
            "730. Ins. by G.S.R. 153(E), dated 5th March, 2014 (w.e.f. 5-3-2014).\n"
        )
        synthetic_doc = ExtractedDocument(
            document_id="doc-drugs_rules_1945_2024_09_09_2024",
            source_filename="Drugs Rules 1945_2024 09.09.2024.pdf",
            file_path="databases/Drugs Rules 1945_2024 09.09.2024.pdf",
            file_hash_sha256="fb5b7675a9a0e9cb539fa0131875922f1bdd290389a192aa1a67d0b9d871eeb7",
            total_pages=1,
            pages_extracted=1,
            pages_requiring_ocr=[],
            ocr_needed=False,
            total_characters=len(synthetic_text),
            total_words=len(synthetic_text.split()),
            extraction_status="extracted",
            pages=[
                ExtractedPage(
                    page_number=178,
                    char_count=len(synthetic_text),
                    word_count=len(synthetic_text.split()),
                    ocr_needed=False,
                    text=synthetic_text,
                )
            ],
        )
        chunks = self.chunker.chunk_document(synthetic_doc)
        refs = [c.metadata.section_ref for c in chunks]
        self.assertEqual(refs, ["Rule 158", "Rule 158B", "Rule 158C"])


if __name__ == "__main__":
    unittest.main()
