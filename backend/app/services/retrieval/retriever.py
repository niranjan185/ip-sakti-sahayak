"""Statutory and regulatory legal retrieval service.

Executes semantic search over indexed legal chunks strictly enforcing
jurisdictional context boundaries (INDIA vs INTERNATIONAL).
Preserves parent hierarchical breadcrumbs, exact text fidelity, and 16-field
provenance metadata. Supports authority-aware reranking and coordinated
dual-retrieval for COMPARATIVE mode while strictly preventing cross-jurisdiction
evidence contamination.
"""

import re
from typing import Any, List, Optional
from backend.app.core.constants import Jurisdiction, JurisdictionMode, LEGAL_DISCLAIMER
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
        self._cross_lingual_retriever = None

    INDIC_SCRIPT_REGEX = re.compile(r"[\u0900-\u097F\u0C00-\u0C7F\u0B80-\u0BFF\u0C80-\u0CFF\u0D00-\u0D7F]")

    def _is_cross_lingual_candidate(self, query: str, query_language: Optional[str] = None) -> bool:
        """Determine if query requires cross-lingual projection and retrieval."""
        if query_language and query_language.lower() not in ("en", "english", "auto"):
            return True
        return bool(self.INDIC_SCRIPT_REGEX.search(query))

    @staticmethod
    def enforce_boundary_guard(
        chunks: List[RetrievedChunk],
        expected_jurisdiction: Jurisdiction,
    ) -> List[RetrievedChunk]:
        """Fail-closed boundary guard: drops any chunk with missing, invalid, or contrary jurisdiction."""
        guarded: List[RetrievedChunk] = []
        for c in chunks:
            if not hasattr(c, "metadata") or c.metadata is None:
                continue
            jur = getattr(c.metadata, "jurisdiction", None)
            if jur is None:
                continue
            jur_val = jur.value if hasattr(jur, "value") else str(jur)
            if jur_val == expected_jurisdiction.value:
                guarded.append(c)
        return guarded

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
                india_chunks=[],
                international_chunks=[],
                disclaimer=LEGAL_DISCLAIMER,
            )

        # Cross-lingual check: delegate Indic or explicitly requested non-English queries
        if self._is_cross_lingual_candidate(clean_query, request.query_language):
            from backend.app.services.multilingual.retrieval import CrossLingualRetriever
            if self._cross_lingual_retriever is None:
                self._cross_lingual_retriever = CrossLingualRetriever(
                    embedding_service=self.embedding_service,
                    vector_store=self.vector_store,
                    query_framer=self.query_framer,
                    reranker=self.reranker,
                )
            resp, _ = self._cross_lingual_retriever.retrieve(request, apply_reranking=apply_reranking)
            return resp

        # Normalize jurisdiction mode
        raw_mode = request.jurisdiction.value if hasattr(request.jurisdiction, "value") else str(request.jurisdiction)
        valid_modes = {m.value for m in JurisdictionMode}
        if raw_mode not in valid_modes:
            # Unsupported jurisdiction mode -> fail closed
            return RetrievalResponse(
                query=clean_query,
                jurisdiction=JurisdictionMode.INDIA,
                total_retrieved=0,
                chunks=[],
                india_chunks=[],
                international_chunks=[],
                disclaimer=LEGAL_DISCLAIMER,
            )
        active_mode = JurisdictionMode(raw_mode)

        # Generate query vector with model prefix ("query: ")
        query_vector = self.embedding_service.embed_query(clean_query)

        # Assemble optional filters
        additional_filters = {}
        if request.document_id_filter:
            additional_filters["document_id"] = request.document_id_filter
        if request.structure_type_filter:
            additional_filters["structure_type"] = request.structure_type_filter

        candidate_k = max(request.top_k * 40, 200) if apply_reranking else request.top_k

        # Case A: Domestic Indian law only
        if active_mode == JurisdictionMode.INDIA:
            raw_candidates = self.vector_store.query(
                query_embedding=query_vector,
                jurisdiction=Jurisdiction.INDIA,
                n_results=candidate_k,
                additional_filters=additional_filters if additional_filters else None,
            )
            guarded_candidates = self.enforce_boundary_guard(raw_candidates, Jurisdiction.INDIA)

            if apply_reranking:
                framing = self.query_framer.frame_query(clean_query)
                reranked = self.reranker.rerank(
                    query=clean_query,
                    chunks=guarded_candidates,
                    top_k=request.top_k,
                    framing=framing,
                    product_category=request.product_category,
                )
                final_chunks = self.enforce_boundary_guard(reranked, Jurisdiction.INDIA)
            else:
                final_chunks = guarded_candidates[:request.top_k]

            return RetrievalResponse(
                query=clean_query,
                jurisdiction=JurisdictionMode.INDIA,
                total_retrieved=len(final_chunks),
                chunks=final_chunks,
                india_chunks=final_chunks,
                international_chunks=[],
                disclaimer=LEGAL_DISCLAIMER,
            )

        # Case B: International instruments and foreign guidance only
        if active_mode == JurisdictionMode.INTERNATIONAL:
            raw_candidates = self.vector_store.query(
                query_embedding=query_vector,
                jurisdiction=Jurisdiction.INTERNATIONAL,
                n_results=candidate_k,
                additional_filters=additional_filters if additional_filters else None,
            )
            guarded_candidates = self.enforce_boundary_guard(raw_candidates, Jurisdiction.INTERNATIONAL)

            if apply_reranking:
                framing = self.query_framer.frame_query(clean_query)
                # International retrieval strictly does not apply Indian product category soft boosts
                reranked = self.reranker.rerank(
                    query=clean_query,
                    chunks=guarded_candidates,
                    top_k=request.top_k,
                    framing=framing,
                    product_category=None,
                )
                final_chunks = self.enforce_boundary_guard(reranked, Jurisdiction.INTERNATIONAL)
            else:
                final_chunks = guarded_candidates[:request.top_k]

            return RetrievalResponse(
                query=clean_query,
                jurisdiction=JurisdictionMode.INTERNATIONAL,
                total_retrieved=len(final_chunks),
                chunks=final_chunks,
                india_chunks=[],
                international_chunks=final_chunks,
                disclaimer=LEGAL_DISCLAIMER,
            )

        # Case C: Coordinated Dual-Retrieval for COMPARATIVE mode
        # 1. Independent India retrieval leg
        raw_india = self.vector_store.query(
            query_embedding=query_vector,
            jurisdiction=Jurisdiction.INDIA,
            n_results=candidate_k,
            additional_filters=additional_filters if additional_filters else None,
        )
        guarded_india = self.enforce_boundary_guard(raw_india, Jurisdiction.INDIA)

        # 2. Independent International retrieval leg
        raw_intl = self.vector_store.query(
            query_embedding=query_vector,
            jurisdiction=Jurisdiction.INTERNATIONAL,
            n_results=candidate_k,
            additional_filters=additional_filters if additional_filters else None,
        )
        guarded_intl = self.enforce_boundary_guard(raw_intl, Jurisdiction.INTERNATIONAL)

        framing = self.query_framer.frame_query(clean_query) if apply_reranking else None

        if apply_reranking and framing:
            # Independent reranking for India with Indian product category conditioning
            reranked_india = self.reranker.rerank(
                query=clean_query,
                chunks=guarded_india,
                top_k=request.top_k,
                framing=framing,
                product_category=request.product_category,
            )
            final_india = self.enforce_boundary_guard(reranked_india, Jurisdiction.INDIA)

            # Independent reranking for International without Indian product category conditioning
            reranked_intl = self.reranker.rerank(
                query=clean_query,
                chunks=guarded_intl,
                top_k=request.top_k,
                framing=framing,
                product_category=None,
            )
            final_intl = self.enforce_boundary_guard(reranked_intl, Jurisdiction.INTERNATIONAL)
        else:
            final_india = guarded_india[:request.top_k]
            final_intl = guarded_intl[:request.top_k]

        # Combine partitioned sets without interleaving or displacing either jurisdiction
        combined_chunks = final_india + final_intl

        return RetrievalResponse(
            query=clean_query,
            jurisdiction=JurisdictionMode.COMPARATIVE,
            total_retrieved=len(combined_chunks),
            chunks=combined_chunks,
            india_chunks=final_india,
            international_chunks=final_intl,
            disclaimer=LEGAL_DISCLAIMER,
        )
