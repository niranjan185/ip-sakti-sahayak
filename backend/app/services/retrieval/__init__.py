"""Retrieval module: embeddings and ChromaDB vector store."""

from backend.app.services.retrieval.embeddings import EmbeddingService
from backend.app.services.retrieval.indexer import CorpusIndexer
from backend.app.services.retrieval.query_framing import QueryCategory, QueryFramer, QueryFraming
from backend.app.services.retrieval.reranker import AuthorityAwareReranker, RerankedChunk
from backend.app.services.retrieval.retriever import LegalRetriever
from backend.app.services.retrieval.vector_store import VectorStoreService

__all__ = [
    "EmbeddingService",
    "VectorStoreService",
    "CorpusIndexer",
    "LegalRetriever",
    "QueryFramer",
    "QueryCategory",
    "QueryFraming",
    "AuthorityAwareReranker",
    "RerankedChunk",
]

