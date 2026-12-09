"""Embedding service interface utilizing SentenceTransformers.

Provides dense vector representations for legal query terms and structural chunks.
Specifically configured for multilingual models like `intfloat/multilingual-e5-small`
which require asymmetric query/passage prefixes ("query: " and "passage: ") for
optimal retrieval quality across English, Hindi, and Ayurvedic terminology.

Models are lazily loaded on first invocation to maintain fast application startup.
"""

import os
import threading
from typing import Any, Dict, List, Optional
import numpy as np

# Ensure offline cache lookup without external network latency
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

from backend.app.core.config import get_settings

_SHARED_MODELS: Dict[str, Any] = {}
_MODEL_LOCK = threading.Lock()


class EmbeddingService:
    """Manages dense embedding models for the legal knowledge corpus."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        query_prefix: Optional[str] = None,
        passage_prefix: Optional[str] = None,
        batch_size: Optional[int] = None,
    ):
        settings = get_settings()
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self.query_prefix = query_prefix if query_prefix is not None else settings.EMBEDDING_QUERY_PREFIX
        self.passage_prefix = passage_prefix if passage_prefix is not None else settings.EMBEDDING_PASSAGE_PREFIX
        self.batch_size = batch_size or settings.EMBEDDING_BATCH_SIZE
        self._model = None
        self._dimension: Optional[int] = None

    @property
    def model(self):
        """Lazy loader for SentenceTransformer model with shared memory caching."""
        if self._model is None:
            with _MODEL_LOCK:
                if self.model_name not in _SHARED_MODELS:
                    from sentence_transformers import SentenceTransformer
                    _SHARED_MODELS[self.model_name] = SentenceTransformer(self.model_name)
                self._model = _SHARED_MODELS[self.model_name]
        return self._model

    @property
    def dimension(self) -> int:
        """Return the vector dimensionality of the embedding model."""
        if self._dimension is None:
            # multilingual-e5-small produces 384 dimensions
            sample = self.embed_text("sample")
            self._dimension = len(sample)
        return self._dimension

    def format_query(self, query: str) -> str:
        """Format a user search query with the model-specific prefix."""
        cleaned = query.strip()
        if self.query_prefix and not cleaned.startswith(self.query_prefix):
            return f"{self.query_prefix}{cleaned}"
        return cleaned

    def format_passage(self, passage: str) -> str:
        """Format a document chunk passage with the model-specific prefix."""
        cleaned = passage.strip()
        if self.passage_prefix and not cleaned.startswith(self.passage_prefix):
            return f"{self.passage_prefix}{cleaned}"
        return cleaned

    def embed_query(self, query: str) -> List[float]:
        """Generate normalized embedding vector for a user query."""
        formatted = self.format_query(query)
        embedding = self.model.encode(
            formatted,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return embedding.tolist()

    def embed_passage(self, passage: str) -> List[float]:
        """Generate normalized embedding vector for a single document passage."""
        formatted = self.format_passage(passage)
        embedding = self.model.encode(
            formatted,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return embedding.tolist()

    def embed_passages(
        self,
        passages: List[str],
        batch_size: Optional[int] = None,
    ) -> List[List[float]]:
        """Generate normalized embedding vectors for a batch of passages."""
        if not passages:
            return []
        formatted_passages = [self.format_passage(p) for p in passages]
        bs = batch_size or self.batch_size
        embeddings = self.model.encode(
            formatted_passages,
            batch_size=bs,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return embeddings.tolist()

    def embed_text(self, text: str) -> List[float]:
        """Generate normalized embedding vector for raw text without prefix."""
        embedding = self.model.encode(
            text,
            convert_to_numpy=True,
            normalize_embeddings=True,
        )
        return embedding.tolist()

    def embed_batch(
        self,
        texts: List[str],
        batch_size: Optional[int] = None,
    ) -> List[List[float]]:
        """Generate normalized embedding vectors for a batch of raw texts."""
        if not texts:
            return []
        bs = batch_size or self.batch_size
        embeddings = self.model.encode(
            texts,
            batch_size=bs,
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return embeddings.tolist()
