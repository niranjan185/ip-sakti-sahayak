"""Orchestration Engine for Hybrid Graph-RAG Retrieval.

Fuses ChromaDB dense semantic retrieval with SQLite property knowledge graph relationships,
applying entity linking, candidate deduplication, transparent multi-factor ranking,
temporal tri-state evaluation, and strict jurisdictional firewalls.
"""

import logging
import time
from typing import Any, Dict, List, Optional, Set, Tuple

from backend.app.core.constants import Jurisdiction, JurisdictionMode, LEGAL_DISCLAIMER
from backend.app.schemas.retrieval import RetrievalRequest, RetrievedChunk
from backend.app.services.hybrid.entity_linker import EntityLinker
from backend.app.services.hybrid.graph_retriever import GraphRetriever
from backend.app.services.hybrid.models import (
    AnalyzedQuery,
    EntityLinkingResult,
    HybridCandidate,
    HybridRetrievalRequest,
    HybridRetrievalResponse,
    LinkedEntity,
    RetrievalOrigin,
)
from backend.app.services.hybrid.query_analyzer import QueryAnalyzer
from backend.app.services.hybrid.ranking import HybridRanker
from backend.app.services.retrieval.retriever import LegalRetriever

logger = logging.getLogger(__name__)


class HybridRetriever:
    """Orchestrates query analysis, entity linking, vector search, graph expansion, fusion, and ranking."""

    def __init__(
        self,
        vector_retriever: Optional[LegalRetriever] = None,
        entity_linker: Optional[EntityLinker] = None,
        query_analyzer: Optional[QueryAnalyzer] = None,
        graph_retriever: Optional[GraphRetriever] = None,
        ranker: Optional[HybridRanker] = None,
    ):
        self.vector_retriever = vector_retriever or LegalRetriever()
        self.entity_linker = entity_linker or EntityLinker()
        self.query_analyzer = query_analyzer or QueryAnalyzer()
        self.graph_retriever = graph_retriever or GraphRetriever()
        self.ranker = ranker or HybridRanker()

    def retrieve(self, request: HybridRetrievalRequest) -> HybridRetrievalResponse:
        """Execute end-to-end hybrid retrieval workflow."""
        start_time = time.time()
        clean_query = request.query.strip()

        # Step 1: Query Analysis (Intent, Jurisdiction, Temporal Constraints)
        analyzed_query = self.query_analyzer.analyze(query=clean_query, request=request)

        # Step 2: Canonical Entity Linking
        entity_linking_result = self.entity_linker.link_query(query=clean_query)

        # Step 3: Dense Vector Retrieval (via existing LegalRetriever)
        vector_candidates: List[HybridCandidate] = []
        if request.enable_vector_search:
            vector_candidates = self._retrieve_vector_candidates(
                query=clean_query,
                analyzed_query=analyzed_query,
                request=request,
            )

        # Step 4: Evidence-Backed Graph Retrieval (Neighborhood Expansion)
        graph_candidates: List[HybridCandidate] = []
        excluded_graph_candidates: List[Dict[str, Any]] = []
        if request.enable_graph_expansion:
            graph_candidates, excluded_graph_candidates = self._retrieve_graph_candidates(
                analyzed_query=analyzed_query,
                linked_entities=entity_linking_result.linked_entities,
                max_depth=request.max_graph_depth,
            )

        # Step 5: Candidate Fusion & Deduplication
        merged_candidates = self._fuse_and_deduplicate(
            vector_candidates=vector_candidates,
            graph_candidates=graph_candidates,
        )

        # Step 6: Partitioned Ranking & Gating
        final_candidates, india_cands, intl_cands = self._rank_and_partition(
            candidates=merged_candidates,
            analyzed_query=analyzed_query,
            linked_entities=entity_linking_result.linked_entities,
            top_k=request.top_k,
        )

        elapsed_ms = round((time.time() - start_time) * 1000, 2)

        return HybridRetrievalResponse(
            query=clean_query,
            jurisdiction=analyzed_query.jurisdiction_mode,
            analyzed_query=analyzed_query,
            entity_linking=entity_linking_result,
            total_candidates=len(final_candidates),
            total_vector_candidates=len(vector_candidates),
            total_graph_candidates=len(graph_candidates),
            total_merged_candidates=len(merged_candidates),
            candidates=final_candidates,
            india_candidates=india_cands,
            international_candidates=intl_cands,
            excluded_graph_candidates=excluded_graph_candidates,
            disclaimer=LEGAL_DISCLAIMER,
            latency_ms=elapsed_ms,
        )

    # -------------------------------------------------------------------------
    # Internal Step Implementations
    # -------------------------------------------------------------------------

    def _retrieve_vector_candidates(
        self,
        query: str,
        analyzed_query: AnalyzedQuery,
        request: HybridRetrievalRequest,
    ) -> List[HybridCandidate]:
        """Call existing vector retrieval service and map vector chunks to hybrid candidates."""
        retrieval_req = RetrievalRequest(
            query=query,
            jurisdiction=analyzed_query.jurisdiction_mode,
            top_k=max(request.top_k * 2, 10),
            document_id_filter=request.document_id_filter,
            structure_type_filter=request.structure_type_filter,
            product_category=request.product_category,
        )

        vector_resp = self.vector_retriever.retrieve(retrieval_req, apply_reranking=True)
        candidates: List[HybridCandidate] = []

        for chunk in vector_resp.chunks:
            # Map chunk to graph entities via kg_provenance lookup
            linked_entities = self.entity_linker.link_vector_chunk(chunk)
            entity_ids = [e.canonical_id for e in linked_entities if e.canonical_id]

            # Evaluate temporal status if as_of_date is specified
            temporal_status = None
            if analyzed_query.as_of_date and entity_ids:
                temporal_status = self.graph_retriever.engine.evaluate_temporal_status(
                    entity_ids[0], analyzed_query.as_of_date
                )

            # Determine citation from chunk metadata
            citation = f"{getattr(chunk.metadata, 'section_ref', '')}, {getattr(chunk.metadata, 'title', '')}".strip(", ")

            # Resolve authentic SHA-256 and pinpoint citation from kg_provenance if metadata hash is missing
            sha256_hash = getattr(chunk.metadata, "snapshot_hash", None)
            if not sha256_hash or not sha256_hash.strip():
                prov_tuple = self.entity_linker.get_chunk_provenance(chunk.chunk_id)
                if prov_tuple:
                    sha256_hash, prov_citation = prov_tuple
                    if not citation:
                        citation = prov_citation
            if not citation:
                citation = chunk.chunk_id

            cand = HybridCandidate(
                chunk_id=chunk.chunk_id,
                document_id=getattr(chunk.metadata, "document_id", "corpus_doc"),
                document_title=getattr(chunk.metadata, "title", "Corpus Document"),
                content=chunk.content,
                parent_context=chunk.parent_context,
                structure_type=chunk.structure_type,
                page_start=chunk.page_start,
                page_end=chunk.page_end,
                pinpoint_citation=citation,
                jurisdiction=getattr(chunk.metadata, "jurisdiction", Jurisdiction.INDIA),
                temporal_status=temporal_status,
                retrieval_origin=RetrievalOrigin.VECTOR,
                vector_score=chunk.score,
                vector_distance=chunk.distance,
                graph_depth=None,
                graph_relationship_type=None,
                graph_path=None,
                linked_entity_ids=entity_ids,
                provenance_sha256=sha256_hash if sha256_hash and sha256_hash.strip() else None,
                final_hybrid_score=0.0,
                score_breakdown={},
            )
            candidates.append(cand)

        return candidates

    def _retrieve_graph_candidates(
        self,
        analyzed_query: AnalyzedQuery,
        linked_entities: List[LinkedEntity],
        max_depth: int,
    ) -> Tuple[List[HybridCandidate], List[Dict[str, Any]]]:
        """Execute evidence-backed graph expansion with fallback error protection and provenance diagnostics."""
        if not linked_entities:
            return [], []

        try:
            relationships = self.graph_retriever.retrieve_subgraph(
                linked_entities=linked_entities,
                analyzed_query=analyzed_query,
                max_depth=min(max_depth, 2),
            )
            candidates = self.graph_retriever.convert_relationships_to_candidates(relationships)
            return candidates, list(self.graph_retriever.last_excluded_candidates)
        except Exception as e:
            logger.warning(f"Graph retrieval encountered an issue; falling back gracefully to vector-only results: {e}")
            return [], [{"reason": f"GRAPH_RETRIEVAL_EXCEPTION: {e}"}]

    def _fuse_and_deduplicate(
        self,
        vector_candidates: List[HybridCandidate],
        graph_candidates: List[HybridCandidate],
    ) -> List[HybridCandidate]:
        """Fuse vector and graph candidates using stable chunk_id identity."""
        merged_map: Dict[str, HybridCandidate] = {}

        # 1. Ingest vector candidates
        for v_cand in vector_candidates:
            merged_map[v_cand.chunk_id] = v_cand

        # 2. Merge graph candidates
        for g_cand in graph_candidates:
            cid = g_cand.chunk_id
            if cid in merged_map:
                # Chunk retrieved by BOTH vector and graph!
                existing = merged_map[cid]
                existing.retrieval_origin = RetrievalOrigin.BOTH
                existing.graph_depth = g_cand.graph_depth
                existing.graph_relationship_type = g_cand.graph_relationship_type
                existing.graph_path = g_cand.graph_path

                # Merge linked entity IDs without duplicates
                combined_entities = list(set(existing.linked_entity_ids + g_cand.linked_entity_ids))
                existing.linked_entity_ids = sorted(combined_entities)

                # Use more detailed citation or provenance hash if available
                if not existing.provenance_sha256 and g_cand.provenance_sha256:
                    existing.provenance_sha256 = g_cand.provenance_sha256
                if not existing.temporal_status and g_cand.temporal_status:
                    existing.temporal_status = g_cand.temporal_status
            else:
                merged_map[cid] = g_cand

        return list(merged_map.values())

    def _rank_and_partition(
        self,
        candidates: List[HybridCandidate],
        analyzed_query: AnalyzedQuery,
        linked_entities: List[LinkedEntity],
        top_k: int,
    ) -> Tuple[List[HybridCandidate], List[HybridCandidate], List[HybridCandidate]]:
        """Rank candidates while preserving jurisdictional segregation."""
        mode = analyzed_query.jurisdiction_mode

        if mode == JurisdictionMode.COMPARATIVE:
            india_pool = [c for c in candidates if c.jurisdiction == Jurisdiction.INDIA]
            intl_pool = [c for c in candidates if c.jurisdiction == Jurisdiction.INTERNATIONAL]

            ranked_india = self.ranker.rank(india_pool, analyzed_query, linked_entities, top_k=top_k)
            ranked_intl = self.ranker.rank(intl_pool, analyzed_query, linked_entities, top_k=top_k)

            # Combined list without cross-jurisdiction displacement
            combined = ranked_india + ranked_intl
            return combined, ranked_india, ranked_intl

        elif mode == JurisdictionMode.INDIA:
            india_pool = [c for c in candidates if c.jurisdiction == Jurisdiction.INDIA]
            ranked = self.ranker.rank(india_pool, analyzed_query, linked_entities, top_k=top_k)
            return ranked, ranked, []

        elif mode == JurisdictionMode.INTERNATIONAL:
            intl_pool = [c for c in candidates if c.jurisdiction == Jurisdiction.INTERNATIONAL]
            ranked = self.ranker.rank(intl_pool, analyzed_query, linked_entities, top_k=top_k)
            return ranked, [], ranked

        ranked_all = self.ranker.rank(candidates, analyzed_query, linked_entities, top_k=top_k)
        return ranked_all, [], []
