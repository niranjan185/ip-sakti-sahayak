"""Corpus indexing service for IP-SAKTI Sahayak.

Reads structural legal chunks, validates schemas, generates passage embeddings,
and indexes records into persistent ChromaDB storage in batches.
Guarantees idempotence through deterministic chunk IDs and protects against
re-indexing duplicate source documents.
"""

import json
from pathlib import Path
from typing import Dict, List, Optional, Set
import pydantic

from backend.app.core.config import get_settings
from backend.app.schemas.legal_document import LegalChunk
from backend.app.schemas.retrieval import IndexingResponse
from backend.app.services.retrieval.embeddings import EmbeddingService
from backend.app.services.retrieval.vector_store import VectorStoreService


class CorpusIndexer:
    """Manages batch embedding and vector store ingestion of structural legal chunks."""

    def __init__(
        self,
        chunks_directory: Optional[str] = None,
        embedding_service: Optional[EmbeddingService] = None,
        vector_store: Optional[VectorStoreService] = None,
    ):
        settings = get_settings()
        self.chunks_directory = Path(chunks_directory or settings.STRUCTURAL_CHUNKS_DIRECTORY)
        self.embedding_service = embedding_service or EmbeddingService()
        self.vector_store = vector_store or VectorStoreService()

    def load_summary(self) -> Optional[Dict]:
        """Load chunks_summary.json if present in the chunks directory."""
        summary_path = self.chunks_directory / "chunks_summary.json"
        if summary_path.exists():
            try:
                with open(summary_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return None
        return None

    def index_corpus(
        self,
        batch_size: int = 32,
        force_reindex: bool = False,
        file_patterns: Optional[List[str]] = None,
    ) -> IndexingResponse:
        """Embed and index valid structural chunks from the chunks directory.

        Args:
            batch_size: Number of chunks per embedding and upsert batch.
            force_reindex: If True, resets the Chroma collection before indexing.
            file_patterns: Optional list of filename substrings to selectively index.
        """
        if not self.chunks_directory.exists():
            return IndexingResponse(
                status="failed",
                total_files_evaluated=0,
                total_chunks_read=0,
                total_chunks_indexed=0,
                total_chunks_skipped=0,
                failed_chunks=0,
                collection_total_count=0,
                skipped_duplicate_documents=[],
            )

        if force_reindex:
            self.vector_store.reset_collection()

        summary = self.load_summary()
        skipped_dupes: List[str] = []
        if summary and "skipped_duplicates" in summary:
            for item in summary["skipped_duplicates"]:
                skipped_dupes.append(item.get("duplicate_filename", ""))

        all_chunk_files = sorted(list(self.chunks_directory.glob("doc-*_chunks.json")))
        if file_patterns:
            chunk_files = [
                f for f in all_chunk_files
                if any(p in f.name for p in file_patterns)
            ]
        else:
            chunk_files = all_chunk_files

        total_files = len(chunk_files)
        total_read = 0
        total_indexed = 0
        total_skipped = 0
        failed_count = 0

        current_batch: List[LegalChunk] = []

        for chunk_file in chunk_files:
            try:
                with open(chunk_file, "r", encoding="utf-8") as f:
                    raw_chunks = json.load(f)
            except Exception:
                failed_count += 1
                continue

            if not isinstance(raw_chunks, list):
                failed_count += 1
                continue

            for raw_chunk in raw_chunks:
                total_read += 1
                try:
                    chunk = LegalChunk.model_validate(raw_chunk)
                except pydantic.ValidationError:
                    failed_count += 1
                    continue

                # Skip empty text chunks
                if not chunk.content or not chunk.content.strip():
                    total_skipped += 1
                    continue

                current_batch.append(chunk)

                if len(current_batch) >= batch_size:
                    # Embed and upsert batch
                    passages = [c.content for c in current_batch]
                    embeddings = self.embedding_service.embed_passages(passages)
                    self.vector_store.upsert_chunks(current_batch, embeddings)
                    total_indexed += len(current_batch)
                    current_batch = []

        # Flush remaining batch
        if current_batch:
            passages = [c.content for c in current_batch]
            embeddings = self.embedding_service.embed_passages(passages)
            self.vector_store.upsert_chunks(current_batch, embeddings)
            total_indexed += len(current_batch)
            current_batch = []

        collection_total = self.vector_store.count()

        return IndexingResponse(
            status="completed",
            total_files_evaluated=total_files,
            total_chunks_read=total_read,
            total_chunks_indexed=total_indexed,
            total_chunks_skipped=total_skipped,
            failed_chunks=failed_count,
            collection_total_count=collection_total,
            skipped_duplicate_documents=skipped_dupes,
        )
