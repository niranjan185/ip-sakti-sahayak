"""Statutory and regulatory legal retrieval service.

Executes semantic search over indexed legal chunks strictly enforcing
jurisdictional context boundaries (INDIA vs INTERNATIONAL).
Preserves parent hierarchical breadcrumbs, exact text fidelity, and 16-field
provenance metadata. Supports authority-aware reranking based on query framing.
"""

from typing import List, Optional
from backend.app.core.constants import Jurisdiction, LEGAL_DISCLAIMER
from backend.app.schemas.retrieval import (
    RetrievalRequest,
    RetrievalResponse,
    RetrievedChunk,
)
from backend.app.services.retrieval.embeddings import EmbeddingService
from backend.app.services.retrieval.query_framing import QueryFramer
from backend.app.services.retrieval.reranker import AuthorityAwareReranker
from backend.app.services.retrieval.vector_store import VectorStoreService


class LegalRetriever:
    """Orchestrates query embedding, jurisdictional partitioning, and chunk retrieval."""

    def __init__(
        self,
        embedding_service: Optional[EmbeddingService] = None,
        vector_store: Optional[VectorStoreService] = None,
        query_framer: Optional[QueryFramer] = None,
        reranker: Optional[AuthorityAwareReranker] = None,
    ):
        self.embedding_service = embedding_service or EmbeddingService()
        self.vector_store = vector_store or VectorStoreService()
        self.query_framer = query_framer or QueryFramer()
        self.reranker = reranker or AuthorityAwareReranker(query_framer=self.query_framer)

    def retrieve(
        self,
        request: RetrievalRequest,
        apply_reranking: bool = True,
    ) -> RetrievalResponse:
        """Retrieve relevant legal chunks matching the query and jurisdiction."""
        clean_query = request.query.strip()
        if not clean_query:
            return RetrievalResponse(
                query=request.query,
                jurisdiction=request.jurisdiction,
                total_retrieved=0,
                chunks=[],
                disclaimer=LEGAL_DISCLAIMER,
            )

        # Generate query vector with model prefix ("query: ")
        query_vector = self.embedding_service.embed_query(clean_query)

        # Assemble optional filters
        additional_filters = {}
        if request.document_id_filter:
            additional_filters["document_id"] = request.document_id_filter
        if request.structure_type_filter:
            additional_filters["structure_type"] = request.structure_type_filter

        # If reranking is enabled, retrieve candidate pool and rerank
        if apply_reranking:
            candidate_k = max(request.top_k * 40, 200)
            candidates: List[RetrievedChunk] = self.vector_store.query(
                query_embedding=query_vector,
                jurisdiction=request.jurisdiction,
                n_results=candidate_k,
                additional_filters=additional_filters if additional_filters else None,
            )
            framing = self.query_framer.frame_query(clean_query)
            retrieved_chunks = self.reranker.rerank(
                query=clean_query,
                chunks=candidates,
                top_k=request.top_k,
                framing=framing,
                product_category=request.product_category,
            )
        else:
            retrieved_chunks = self.vector_store.query(
                query_embedding=query_vector,
                jurisdiction=request.jurisdiction,
                n_results=request.top_k,
                additional_filters=additional_filters if additional_filters else None,
            )

        return RetrievalResponse(
            query=clean_query,
            jurisdiction=request.jurisdiction,
            total_retrieved=len(retrieved_chunks),
            chunks=retrieved_chunks,
            disclaimer=LEGAL_DISCLAIMER,
        )
