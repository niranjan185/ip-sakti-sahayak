"""Schemas for legal documents, structural chunks, and metadata provenance.

Adheres strictly to the metadata schema specification in ARCHITECTURE.md Section 3:
- Full document and amendment versioning (document_id, version_id, parent_version_id).
- Temporal validity boundaries (effective_from, effective_until).
- Enactment status and cryptographic snapshot hash.
- Hierarchical section references preserving statutory context.
"""

from datetime import date
from typing import List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import DocumentType, Jurisdiction, LegalStatus


class LegalDocumentChunkMetadata(BaseModel):
    """Structured metadata envelope attached to each processed legal chunk."""

    document_id: str = Field(
        ...,
        description="Canonical identifier across all amendments (e.g. 'act-patents-1970')"
    )
    version_id: str = Field(
        ...,
        description="Identifier for specific amendment/enactment state (e.g. 'patents-act-1970-v2024')"
    )
    parent_version_id: Optional[str] = Field(
        default=None,
        description="Immediate ancestor version identifier establishing statutory lineage"
    )
    title: str = Field(
        ...,
        description="Official title of the legal instrument"
    )
    authority: str = Field(
        ...,
        description="Issuing statutory authority or regulatory body"
    )
    jurisdiction: Optional[Jurisdiction] = Field(
        default=None,
        description="Strict geographic/regulatory jurisdiction (INDIA or INTERNATIONAL)"
    )
    document_type: DocumentType = Field(
        ...,
        description="Statutory classification (Statute, Rule, Regulation, etc.)"
    )
    section_ref: str = Field(
        ...,
        description="Specific structural legal reference (e.g. 'Section 3(p)', 'Rule 12B')"
    )
    effective_from: Optional[date] = Field(
        default=None,
        description="Date coming into statutory force; null if unverified/pending OCR"
    )
    effective_until: Optional[date] = Field(
        default=None,
        description="Date superseded or repealed; null if currently active"
    )
    status: LegalStatus = Field(
        default=LegalStatus.ACTIVE,
        description="Enactment or validity state"
    )
    source_url: Optional[str] = Field(
        default=None,
        description="Canonical official government publication or registry URI; null if unverified"
    )
    source_snapshot: Optional[str] = Field(
        default=None,
        description="Path to archived source PDF or gazette copy"
    )
    snapshot_hash: Optional[str] = Field(
        default=None,
        description="Cryptographic SHA-256 hash of archived source file"
    )
    retrieval_date: date = Field(
        ...,
        description="Date of ingestion / source archival"
    )
    applicable_domain: List[str] = Field(
        default_factory=list,
        description="Sub-domains covered (e.g. ['IPR', 'Traditional Knowledge', 'Patents'])"
    )


class LegalChunk(BaseModel):
    """A structural legal text chunk paired with its provenance metadata."""
    chunk_id: str = Field(..., description="Unique chunk identifier (e.g. 'doc-patents-1970-sec-3-p')")
    content: str = Field(..., description="Exact structural text content of legal provision")
    parent_context: str = Field(..., description="Inherited structural context (e.g. '[The Patents Act, 1970 > CHAPTER II > Section 3]')")
    structure_type: str = Field(..., description="'Section', 'Subsection', 'Clause', 'Proviso', 'Explanation', 'Rule', 'Sub-rule', 'Schedule', 'Form', or 'Narrative'")
    page_start: int = Field(..., description="1-indexed starting page number in source PDF")
    page_end: int = Field(..., description="1-indexed ending page number in source PDF")
    is_ambiguous_structure: bool = Field(default=False, description="Flagged for manual review if structure could not be verified with certainty")
    notes: Optional[str] = Field(default=None, description="Parser or review notes regarding structural anomalies or boundary issues")
    metadata: LegalDocumentChunkMetadata = Field(..., description="Exact 16-field provenance metadata envelope")


class ExtractedPage(BaseModel):
    """Page-level text extraction result preserving page index and text fidelity."""
    page_number: int = Field(..., description="1-indexed page number")
    char_count: int = Field(..., description="Total characters extracted from this page")
    word_count: int = Field(..., description="Total words extracted from this page")
    ocr_needed: bool = Field(default=False, description="Flagged if page has little or no extractable text")
    text: str = Field(..., description="Raw text extracted from this page")


class ExtractedDocument(BaseModel):
    """Complete document text extraction envelope with provenance and OCR flags."""
    document_id: str = Field(..., description="Stable document identifier")
    source_filename: str = Field(..., description="Original PDF filename")
    file_path: str = Field(..., description="Path to source PDF file")
    file_hash_sha256: str = Field(..., description="SHA-256 cryptographic hash of source PDF")
    total_pages: int = Field(..., description="Total page count")
    pages_extracted: int = Field(..., description="Number of successfully processed pages")
    pages_requiring_ocr: List[int] = Field(default_factory=list, description="1-indexed page numbers requiring OCR")
    ocr_needed: bool = Field(default=False, description="True if any pages require OCR")
    total_characters: int = Field(default=0, description="Total characters extracted across all pages")
    total_words: int = Field(default=0, description="Total words extracted across all pages")
    extraction_status: str = Field(
        ...,
        description="'extracted', 'partially_extracted_needs_ocr', 'ocr_required', or 'failed'"
    )
    error_message: Optional[str] = Field(default=None, description="Error message if extraction failed")
    pages: List[ExtractedPage] = Field(default_factory=list, description="Page-by-page extracted content")

