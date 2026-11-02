"""Tests for LegalDocumentParser using standard library unittest.

Validates:
1. Successful text extraction from valid PDFs.
2. 1-indexed sequential page numbering.
3. Proper detection and flagging of scanned/empty pages requiring OCR.
4. Graceful error handling for invalid/corrupted files and missing paths.
5. Preservation of source filename, document identity, and SHA-256 hash.
6. Serialization and round-trip deserialization of ExtractedDocument.
"""

from pathlib import Path
import tempfile
import unittest

from backend.app.services.ingestion.parser import LegalDocumentParser
from backend.app.schemas.legal_document import ExtractedDocument


class TestLegalDocumentParser(unittest.TestCase):
    """Test suite for PDF extraction, page indexing, and OCR detection."""

    def setUp(self):
        self.parser = LegalDocumentParser(raw_data_dir="./databases", min_chars_threshold=50)

    def test_successful_text_extraction(self):
        """Verify that a valid text-based PDF is parsed with full text and metrics."""
        test_pdf = Path("./databases/Ayurvedic Aahar Products.pdf")
        if not test_pdf.exists():
            self.skipTest("Test database PDF not found")

        result = self.parser.extract_document(test_pdf)

        self.assertIsInstance(result, ExtractedDocument)
        self.assertEqual(result.source_filename, "Ayurvedic Aahar Products.pdf")
        self.assertEqual(result.total_pages, 3)
        self.assertEqual(result.pages_extracted, 3)
        self.assertGreater(result.total_characters, 5000)
        self.assertGreater(result.total_words, 500)
        self.assertEqual(result.extraction_status, "extracted")
        self.assertFalse(result.ocr_needed)
        self.assertEqual(len(result.pages_requiring_ocr), 0)
        self.assertIn("Ayurveda Aahara", result.pages[0].text)

    def test_correct_page_numbering(self):
        """Verify that extracted pages are strictly 1-indexed and sequentially ordered."""
        test_pdf = Path("./databases/2023-10.pdf")
        if not test_pdf.exists():
            self.skipTest("Test database PDF not found")

        result = self.parser.extract_document(test_pdf)

        self.assertEqual(result.total_pages, 15)
        page_numbers = [p.page_number for p in result.pages]
        expected_numbers = list(range(1, 16))
        self.assertEqual(page_numbers, expected_numbers)

    def test_scanned_pdf_pages_flagged_for_ocr(self):
        """Verify that full-page scanned raster image PDFs are flagged for OCR."""
        test_pdf = Path("./databases/APIpart1.pdf")
        if not test_pdf.exists():
            self.skipTest("Test database PDF not found")

        result = self.parser.extract_document(test_pdf)

        self.assertEqual(result.total_pages, 4)
        self.assertEqual(result.total_characters, 0)
        self.assertTrue(result.ocr_needed)
        self.assertEqual(result.extraction_status, "ocr_required")
        self.assertEqual(result.pages_requiring_ocr, [1, 2, 3, 4])
        for page in result.pages:
            self.assertTrue(page.ocr_needed)
            self.assertEqual(page.char_count, 0)

    def test_partially_scanned_pdf_detection(self):
        """Verify that PDFs with some low-text/cover pages are flagged as partial."""
        test_pdf = Path("./databases/The_Biological_Diversity_Act_with-Amendment-2023.pdf")
        if not test_pdf.exists():
            self.skipTest("Test database PDF not found")

        result = self.parser.extract_document(test_pdf)

        self.assertEqual(result.total_pages, 75)
        self.assertGreater(result.total_characters, 200000)
        self.assertTrue(result.ocr_needed)
        self.assertEqual(result.extraction_status, "partially_extracted_needs_ocr")
        self.assertGreater(len(result.pages_requiring_ocr), 0)
        # Page 1 is a graphical cover with < 50 chars
        self.assertIn(1, result.pages_requiring_ocr)

    def test_invalid_pdf_handling(self):
        """Verify graceful handling of corrupted/non-PDF files without raising crashes."""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(b"NOT_A_VALID_PDF_HEADER_DATA_12345")
            tmp_path = Path(tmp.name)

        try:
            result = self.parser.extract_document(tmp_path)
            self.assertEqual(result.extraction_status, "failed")
            self.assertEqual(result.total_pages, 0)
            self.assertTrue(result.ocr_needed)
            self.assertIsNotNone(result.error_message)
            self.assertIn("Unable to open PDF", result.error_message)
        finally:
            tmp_path.unlink()

    def test_missing_file_raises_not_found(self):
        """Verify that non-existent paths raise FileNotFoundError."""
        missing_path = Path("./databases/non_existent_file_99999.pdf")
        with self.assertRaises(FileNotFoundError):
            self.parser.extract_document(missing_path)

    def test_preservation_of_source_filename_and_document_identity(self):
        """Verify preservation of filename, deterministic ID, and SHA-256 hash."""
        test_pdf = Path("./databases/Ayurvedic Aahar Products.pdf")
        if not test_pdf.exists():
            self.skipTest("Test database PDF not found")

        result = self.parser.extract_document(test_pdf)

        self.assertEqual(result.source_filename, "Ayurvedic Aahar Products.pdf")
        self.assertEqual(result.document_id, "doc-ayurvedic_aahar_products")
        self.assertEqual(len(result.file_hash_sha256), 64)  # SHA-256 hex string length
        self.assertTrue(result.file_hash_sha256.isalnum())

    def test_save_and_roundtrip_json(self):
        """Verify saving ExtractedDocument to JSON and verifying round-trip fidelity."""
        test_pdf = Path("./databases/Ayurvedic Aahar Products.pdf")
        if not test_pdf.exists():
            self.skipTest("Test database PDF not found")

        with tempfile.TemporaryDirectory() as tmp_dir:
            output_dir = Path(tmp_dir)
            doc = self.parser.extract_document(test_pdf)
            saved_file = self.parser.save_extracted_document(doc, output_dir=output_dir)

            self.assertTrue(saved_file.exists())
            with open(saved_file, "r", encoding="utf-8") as f:
                raw_json = f.read()

            loaded_doc = ExtractedDocument.model_validate_json(raw_json)
            self.assertEqual(loaded_doc.document_id, doc.document_id)
            self.assertEqual(loaded_doc.total_pages, doc.total_pages)
            self.assertEqual(loaded_doc.total_characters, doc.total_characters)
            self.assertEqual(len(loaded_doc.pages), len(doc.pages))


if __name__ == "__main__":
    unittest.main()
