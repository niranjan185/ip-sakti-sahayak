"""Schemas for retrieval requests, responses, and indexing operations.

Maintains strict adherence to the 16-field metadata schema and ensures
transparent traceability across retrieved structural chunks.
"""

from typing import List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import Jurisdiction, JurisdictionMode, LEGAL_DISCLAIMER
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata


class RetrievedChunk(BaseModel):
    """A retrieved structural chunk paired with relevance score and provenance."""
    chunk_id: str = Field(..., description="Unique deterministic chunk identifier")
    content: str = Field(..., description="Exact structural text content")
    parent_context: str = Field(..., description="Inherited structural hierarchy breadcrumbs")
    structure_type: str = Field(..., description="Structural unit (Section, Rule, Clause, Schedule, Narrative)")
    page_start: int = Field(..., description="Starting page in source document")
    page_end: int = Field(..., description="Ending page in source document")
    is_ambiguous_structure: bool = Field(default=False, description="Flag for ambiguous layout")
    score: float = Field(..., description="Normalized similarity score (0.0 to 1.0, higher is more relevant)")
    distance: float = Field(..., description="Raw vector distance from vector index")
    metadata: LegalDocumentChunkMetadata = Field(..., description="Exact 16-field legal metadata envelope")


class RetrievalRequest(BaseModel):
    """Incoming retrieval request payload."""
    query: str = Field(..., min_length=3, description="Search query in natural language or legal terms")
    jurisdiction: JurisdictionMode = Field(
        default=JurisdictionMode.INDIA,
        description="Target legal jurisdiction for partitioned search ('INDIA', 'INTERNATIONAL', or 'COMPARATIVE')"
    )
    top_k: int = Field(default=5, ge=1, le=50, description="Maximum number of relevant chunks to retrieve")
    document_id_filter: Optional[str] = Field(default=None, description="Optional filter by canonical document_id")
    structure_type_filter: Optional[str] = Field(default=None, description="Optional filter by structure_type")
    product_category: Optional[str] = Field(
        default=None,
        description="Optional preliminary product category for category-conditioned soft retrieval routing"
    )
    query_language: Optional[str] = Field(
        default=None,
        description="Optional ISO-639-1 language code or 'auto' for cross-lingual retrieval"
    )
    retrieval_strategy: Optional[str] = Field(
        default=None,
        description="Optional cross-lingual retrieval strategy override ('original_only', 'projected_only', 'dual_pool_merged', 'dual_pool_reranked')"
    )


class RetrievalResponse(BaseModel):
    """Structured response containing ranked retrieved chunks and statutory disclaimer."""
    query: str = Field(..., description="Original search query")
    jurisdiction: JurisdictionMode = Field(..., description="Jurisdiction partition applied")
    total_retrieved: int = Field(..., description="Number of chunks retrieved")
    chunks: List[RetrievedChunk] = Field(default_factory=list, description="Ranked retrieved chunks")
    india_chunks: List[RetrievedChunk] = Field(default_factory=list, description="Retrieved Indian chunks in comparative mode")
    international_chunks: List[RetrievedChunk] = Field(default_factory=list, description="Retrieved International chunks in comparative mode")
    disclaimer: str = Field(default=LEGAL_DISCLAIMER, description="Mandatory non-legal-advice disclaimer")
    bilingual_projection: Optional[dict] = Field(
        default=None,
        description="Optional diagnostic summary of cross-lingual projection anchors and detected language"
    )


class IndexingRequest(BaseModel):
    """Parameters for corpus indexing operation."""
    batch_size: int = Field(default=32, ge=1, le=256, description="Batch size for embedding and vector upserts")
    force_reindex: bool = Field(default=False, description="If True, drop existing collection and re-index from scratch")


class IndexingResponse(BaseModel):
    """Summary report produced following corpus indexing."""
    status: str = Field(..., description="Status message (e.g. 'completed', 'already_up_to_date')")
    total_files_evaluated: int = Field(..., description="Total chunk JSON files inspected")
    total_chunks_read: int = Field(..., description="Total chunks parsed from disk")
    total_chunks_indexed: int = Field(..., description="Total chunks newly embedded and indexed")
    total_chunks_skipped: int = Field(..., description="Total chunks skipped (duplicates, malformed, or existing)")
    failed_chunks: int = Field(..., description="Total chunks that failed validation or indexing")
    collection_total_count: int = Field(..., description="Total active chunks in the vector collection")
    skipped_duplicate_documents: List[str] = Field(
        default_factory=list,
        description="Filenames of duplicate source documents skipped during indexing"
    )


class CollectionStatusResponse(BaseModel):
    """Operational status and statistics of the vector index."""
    collection_name: str = Field(..., description="ChromaDB collection name")
    total_chunks: int = Field(..., description="Current count of indexed chunks in collection")
    persist_directory: str = Field(..., description="Path to persistent ChromaDB storage")
    embedding_model: str = Field(..., description="Configured embedding model identifier")
