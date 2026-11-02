"""Document ingestion module: parsing and structural chunking."""

from backend.app.services.ingestion.parser import LegalDocumentParser
from backend.app.services.ingestion.chunker import StructuralLegalChunker

__all__ = ["LegalDocumentParser", "StructuralLegalChunker"]
