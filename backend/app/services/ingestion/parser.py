"""Legal document PDF parsing service using PyMuPDF.

Extracts text page-by-page while preserving page numbers, original text fidelity,
and document identity. Flags empty or low-text pages for OCR without silently
skipping unreadable or malformed files.
"""

import hashlib
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional
import pymupdf

from backend.app.schemas.legal_document import ExtractedDocument, ExtractedPage

logger = logging.getLogger(__name__)


class LegalDocumentParser:
    """Extracts raw text page-by-page from legal PDFs and identifies OCR requirements."""

    def __init__(
        self,
        raw_data_dir: Optional[str] = None,
        min_chars_threshold: int = 50,
    ):
        """Initialize parser.

        Args:
            raw_data_dir: Path to directory containing raw legal PDFs (default: ./databases).
            min_chars_threshold: Character count below which a page is flagged as requiring OCR.
        """
        self.raw_data_dir = Path(raw_data_dir) if raw_data_dir else Path("./databases")
        self.min_chars_threshold = min_chars_threshold

    @staticmethod
    def calculate_sha256(file_path: Path) -> str:
        """Calculate SHA-256 hash of a file for cryptographic provenance."""
        hasher = hashlib.sha256()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(65536), b""):
                hasher.update(chunk)
        return hasher.hexdigest()

    @staticmethod
    def generate_document_id(file_path: Path) -> str:
        """Generate a deterministic, stable identifier from the filename."""
        stem = file_path.stem.lower()
        # Clean special chars into underscores
        clean_stem = re.sub(r"[^\w\-_]+", "_", stem).strip("_")
        return f"doc-{clean_stem}"

    def inspect_pdf(self, file_path: Path) -> Dict[str, Any]:
        """Extract basic structural metadata from a legal PDF file."""
        if not file_path.exists():
            raise FileNotFoundError(f"Source document not found: {file_path}")

        try:
            doc = pymupdf.open(file_path)
            toc = doc.get_toc()
            metadata = doc.metadata or {}
            page_count = len(doc)
            doc.close()

            return {
                "file_name": file_path.name,
                "file_path": str(file_path.resolve()),
                "page_count": page_count,
                "pdf_metadata": metadata,
                "toc_entries_count": len(toc),
                "is_readable": True,
            }
        except Exception as e:
            logger.error(f"Failed to inspect PDF {file_path}: {e}")
            return {
                "file_name": file_path.name,
                "file_path": str(file_path.resolve()),
                "page_count": 0,
                "pdf_metadata": {},
                "toc_entries_count": 0,
                "is_readable": False,
                "error": str(e),
            }

    def list_available_documents(self) -> List[Path]:
        """List all raw legal PDFs in the configured database directory."""
        if not self.raw_data_dir.exists():
            return []
        return sorted(list(self.raw_data_dir.glob("*.pdf")))

    def extract_document(
        self,
        file_path: Path,
        doc_id: Optional[str] = None,
    ) -> ExtractedDocument:
        """Extract text from a single PDF page by page.

        Args:
            file_path: Path to the target PDF.
            doc_id: Optional explicit document identifier.

        Returns:
            ExtractedDocument containing page list, metrics, and OCR flags.
        """
        if not file_path.exists():
            raise FileNotFoundError(f"Source document not found: {file_path}")

        stable_id = doc_id or self.generate_document_id(file_path)
        file_hash = self.calculate_sha256(file_path)

        try:
            doc = pymupdf.open(file_path)
        except Exception as e:
            logger.error(f"Failed to open PDF {file_path}: {e}")
            return ExtractedDocument(
                document_id=stable_id,
                source_filename=file_path.name,
                file_path=str(file_path.resolve()),
                file_hash_sha256=file_hash,
                total_pages=0,
                pages_extracted=0,
                pages_requiring_ocr=[],
                ocr_needed=True,
                total_characters=0,
                total_words=0,
                extraction_status="failed",
                error_message=f"Unable to open PDF: {str(e)}",
                pages=[],
            )

        total_pages = len(doc)
        pages: List[ExtractedPage] = []
        pages_requiring_ocr: List[int] = []
        total_chars = 0
        total_words = 0

        for page_idx in range(total_pages):
            page_num = page_idx + 1  # 1-indexed page number
            try:
                page = doc[page_idx]
                raw_text = page.get_text() or ""
                stripped_text = raw_text.strip()
                char_count = len(stripped_text)
                words = stripped_text.split()
                word_count = len(words)

                is_ocr_needed = char_count < self.min_chars_threshold
                if is_ocr_needed:
                    pages_requiring_ocr.append(page_num)

                total_chars += char_count
                total_words += word_count

                pages.append(
                    ExtractedPage(
                        page_number=page_num,
                        char_count=char_count,
                        word_count=word_count,
                        ocr_needed=is_ocr_needed,
                        text=raw_text,
                    )
                )
            except Exception as e:
                logger.error(f"Error extracting page {page_num} in {file_path.name}: {e}")
                pages_requiring_ocr.append(page_num)
                pages.append(
                    ExtractedPage(
                        page_number=page_num,
                        char_count=0,
                        word_count=0,
                        ocr_needed=True,
                        text="",
                    )
                )

        doc.close()

        # Determine aggregate status
        if total_pages == 0:
            status = "failed"
            ocr_needed = True
        elif len(pages_requiring_ocr) == total_pages:
            status = "ocr_required"
            ocr_needed = True
        elif len(pages_requiring_ocr) > 0:
            status = "partially_extracted_needs_ocr"
            ocr_needed = True
        else:
            status = "extracted"
            ocr_needed = False

        return ExtractedDocument(
            document_id=stable_id,
            source_filename=file_path.name,
            file_path=str(file_path.resolve()),
            file_hash_sha256=file_hash,
            total_pages=total_pages,
            pages_extracted=len(pages),
            pages_requiring_ocr=pages_requiring_ocr,
            ocr_needed=ocr_needed,
            total_characters=total_chars,
            total_words=total_words,
            extraction_status=status,
            error_message=None,
            pages=pages,
        )

    def save_extracted_document(
        self,
        doc_data: ExtractedDocument,
        output_dir: Optional[Path] = None,
    ) -> Path:
        """Serialize extracted document to JSON in data/processed/.

        Args:
            doc_data: ExtractedDocument object.
            output_dir: Directory where JSON file will be written.

        Returns:
            Path to written JSON file.
        """
        dest_dir = output_dir if output_dir else Path("./data/processed")
        dest_dir.mkdir(parents=True, exist_ok=True)

        target_file = dest_dir / f"{doc_data.document_id}.json"
        with open(target_file, "w", encoding="utf-8") as f:
            f.write(doc_data.model_dump_json(indent=2))

        return target_file

    def extract_all(
        self,
        output_dir: Optional[Path] = None,
    ) -> List[ExtractedDocument]:
        """Extract all PDFs in the database directory and persist to JSON."""
        dest_dir = output_dir if output_dir else Path("./data/processed")
        dest_dir.mkdir(parents=True, exist_ok=True)

        pdf_files = self.list_available_documents()
        results: List[ExtractedDocument] = []

        for pdf_path in pdf_files:
            logger.info(f"Extracting: {pdf_path.name}...")
            extracted = self.extract_document(pdf_path)
            self.save_extracted_document(extracted, dest_dir)
            results.append(extracted)

        return results
