"""Cross-Lingual Legal Retrieval Engine for Multilingual Indic Inquiries.

Coordinates bilingual query projection, dual-pool candidate retrieval,
strict identity-based deduplication, and authority-aware reranking across
English, Hindi, Telugu, Tamil, Kannada, and Malayalam queries.

Adheres strictly to:
- ADR-015: Single-host, zero-external-daemon architecture.
- ADR-011: Botanical entity ambiguity preservation.
- ADR-009: Citation provenance, boundary guards, and safe abstention.
"""

import copy
import logging
import time
from typing import Dict, List, Optional, Tuple

from backend.app.core.constants import (
    Jurisdiction,
    JurisdictionMode,
    LEGAL_DISCLAIMER,
)
from backend.app.schemas.multilingual import (
    BilingualProjectionResult,
    CrossLingualRetrievalStrategy,
    LanguageCode,
    ProjectedAnchorKind,
    RetrievalStrategyComparison,
)
from backend.app.schemas.retrieval import (
    RetrievalRequest,
    RetrievalResponse,
    RetrievedChunk,
)
from backend.app.services.multilingual.comparative_selector import ComparativeEvidenceSelector
from backend.app.services.multilingual.facade import IndicLanguageUnderstandingSubsystem
from backend.app.services.multilingual.projector import BilingualQueryProjector
from backend.app.services.retrieval.embeddings import EmbeddingService
from backend.app.services.retrieval.query_framing import QueryFramer
from backend.app.services.retrieval.reranker import AuthorityAwareReranker
from backend.app.services.retrieval.retriever import LegalRetriever
from backend.app.services.retrieval.vector_store import VectorStoreService

logger = logging.getLogger(__name__)


class CrossLingualRetriever:
    """Executes cross-lingual retrieval leveraging BilingualQueryProjector and multi-strategy evaluation."""

    def __init__(
        self,
        embedding_service: Optional[EmbeddingService] = None,
        vector_store: Optional[VectorStoreService] = None,
        query_framer: Optional[QueryFramer] = None,
        reranker: Optional[AuthorityAwareReranker] = None,
        projector: Optional[BilingualQueryProjector] = None,
        nlu_subsystem: Optional[IndicLanguageUnderstandingSubsystem] = None,
    ):
        self.embedding_service = embedding_service or EmbeddingService()
        self.vector_store = vector_store or VectorStoreService()
        self.query_framer = query_framer or QueryFramer()
        self.reranker = reranker or AuthorityAwareReranker(query_framer=self.query_framer)
        self.nlu_subsystem = nlu_subsystem or IndicLanguageUnderstandingSubsystem()
        self.projector = projector or BilingualQueryProjector(nlu_subsystem=self.nlu_subsystem)
        self.base_retriever = LegalRetriever(
            embedding_service=self.embedding_service,
            vector_store=self.vector_store,
            query_framer=self.query_framer,
            reranker=self.reranker,
        )

    @staticmethod
    def merge_candidate_pools(
        pool_a: List[RetrievedChunk],
        pool_b: List[RetrievedChunk],
    ) -> List[RetrievedChunk]:
        """Merge candidate pools deduplicating by chunk_id, preserving minimum distance without inflation."""
        merged: Dict[str, RetrievedChunk] = {}
        # First ingest pool_a
        for c in pool_a:
            merged[c.chunk_id] = copy.deepcopy(c)

        # Ingest pool_b, keeping tighter (lower) distance for overlapping chunks
        for c in pool_b:
            if c.chunk_id in merged:
                existing = merged[c.chunk_id]
                if c.distance < existing.distance:
                    existing.distance = c.distance
                    existing.score = c.score
            else:
                merged[c.chunk_id] = copy.deepcopy(c)

        # Deterministic sorting: higher raw score first, stable on chunk_id
        candidates = list(merged.values())
        candidates.sort(key=lambda x: (x.score, x.chunk_id), reverse=True)
        return candidates

    def retrieve(
        self,
        request: RetrievalRequest,
        strategy: CrossLingualRetrievalStrategy = CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED,
        apply_reranking: bool = True,
    ) -> Tuple[RetrievalResponse, BilingualProjectionResult]:
        """Execute cross-lingual retrieval under the designated retrieval strategy."""
        clean_query = request.query.strip()
        if not clean_query:
            empty_proj = self.projector.project_query("")
            return (
                RetrievalResponse(
                    query="",
                    jurisdiction=request.jurisdiction,
                    total_retrieved=0,
                    chunks=[],
                    india_chunks=[],
                    international_chunks=[],
                    disclaimer=LEGAL_DISCLAIMER,
                    bilingual_projection=empty_proj.model_dump(),
                ),
                empty_proj,
            )

        # Step 1: Language Understanding & Bilingual Projection
        override_lang = None
        if request.query_language and request.query_language.lower() != "auto":
            try:
                override_lang = LanguageCode(request.query_language.lower())
            except ValueError:
                override_lang = None

        nlu_result = self.nlu_subsystem.analyze_query(
            query=clean_query,
            language_override=override_lang,
        )

        projection = self.projector.project_query(
            query=clean_query,
            language_result=nlu_result,
            jurisdiction=request.jurisdiction,
            product_category=request.product_category,
        )

        # If user explicitly requested strategy in request payload, honor it
        active_strategy = strategy
        if request.retrieval_strategy:
            try:
                active_strategy = CrossLingualRetrievalStrategy(request.retrieval_strategy)
            except ValueError:
                active_strategy = strategy

        # Normalize jurisdiction mode
        raw_mode = (
            request.jurisdiction.value
            if hasattr(request.jurisdiction, "value")
            else str(request.jurisdiction)
        )
        valid_modes = {m.value for m in JurisdictionMode}
        if raw_mode not in valid_modes:
            return (
                RetrievalResponse(
                    query=clean_query,
                    jurisdiction=JurisdictionMode.INDIA,
                    total_retrieved=0,
                    chunks=[],
                    india_chunks=[],
                    international_chunks=[],
                    disclaimer=LEGAL_DISCLAIMER,
                    bilingual_projection=projection.model_dump(),
                ),
                projection,
            )
        active_mode = JurisdictionMode(raw_mode)

        # For pure English queries without projection targeting a single jurisdiction
        # (INDIA or INTERNATIONAL), fast-path via base retriever to preserve minimal latency (<100ms).
        # Comparative queries MUST always proceed to coordinated dual-retrieval and
        # balanced ComparativeEvidenceSelector regardless of query language.
        if (
            projection.source_language == LanguageCode.ENGLISH
            and not projection.has_projection
            and active_mode != JurisdictionMode.COMPARATIVE
        ):
            base_resp = self.base_retriever.retrieve(request, apply_reranking=apply_reranking)
            base_resp.bilingual_projection = projection.model_dump()
            return base_resp, projection

        candidate_k = max(request.top_k * 40, 200) if apply_reranking else request.top_k
        additional_filters = {}
        if request.document_id_filter:
            additional_filters["document_id"] = request.document_id_filter
        if request.structure_type_filter:
            additional_filters["structure_type"] = request.structure_type_filter

        # Helper to retrieve candidates from vector store
        def _fetch_candidates(search_text: str, jur: Jurisdiction, k: int) -> List[RetrievedChunk]:
            q_vec = self.embedding_service.embed_query(search_text)
            raw = self.vector_store.query(
                query_embedding=q_vec,
                jurisdiction=jur,
                n_results=k,
                additional_filters=additional_filters if additional_filters else None,
            )
            return self.base_retriever.enforce_boundary_guard(raw, jur)

        # Step 2: Execute Retrieval Partition based on Strategy
        def _retrieve_for_jurisdiction(jur: Jurisdiction) -> List[RetrievedChunk]:
            # Partition anchors to prevent botanical dilution of statutory dense embeddings
            statutory_anchors = [
                a.anchor_text for a in projection.anchors
                if a.anchor_text and a.kind in (
                    ProjectedAnchorKind.STATUTORY_SECTION,
                    ProjectedAnchorKind.STATUTORY_RULE,
                    ProjectedAnchorKind.INTERNATIONAL_ARTICLE,
                    ProjectedAnchorKind.SCHEDULE,
                    ProjectedAnchorKind.STATUTORY_ACT,
                    ProjectedAnchorKind.INTERNATIONAL_TREATY,
                    ProjectedAnchorKind.PROTECTED_LEGAL_TERM,
                )
            ]
            botanical_anchors = [
                a.anchor_text for a in projection.anchors
                if a.anchor_text and a.kind == ProjectedAnchorKind.BOTANICAL_BINOMIAL
            ]

            statutory_query = " ".join(statutory_anchors) if statutory_anchors else None
            botanical_query = " ".join(botanical_anchors) if botanical_anchors else None

            if active_strategy == CrossLingualRetrievalStrategy.ORIGINAL_ONLY:
                # Strategy A: Baseline using only original query
                candidates = _fetch_candidates(projection.original_query, jur, candidate_k)
                if apply_reranking:
                    framing = self.query_framer.frame_query(projection.original_query)
                    return self.reranker.rerank(
                        query=projection.original_query,
                        chunks=candidates,
                        top_k=request.top_k,
                        framing=framing,
                        product_category=request.product_category if jur == Jurisdiction.INDIA else None,
                    )
                return candidates[: request.top_k]

            elif active_strategy == CrossLingualRetrievalStrategy.PROJECTED_ONLY:
                # Strategy B: Using only projected query
                candidates = _fetch_candidates(projection.projected_query, jur, candidate_k)
                if apply_reranking:
                    framing = self.query_framer.frame_query(
                        projection.projected_query,
                        projection=projection,
                    )
                    return self.reranker.rerank(
                        query=projection.projected_query,
                        chunks=candidates,
                        top_k=request.top_k,
                        framing=framing,
                        product_category=request.product_category if jur == Jurisdiction.INDIA else None,
                        original_query=projection.original_query,
                    )
                return candidates[: request.top_k]

            elif active_strategy == CrossLingualRetrievalStrategy.DUAL_POOL_MERGED:
                # Strategy C: Merged candidates from original and projected pools without reranker
                k_half = max(request.top_k * 20, 100)
                pool_orig = _fetch_candidates(projection.original_query, jur, k_half)
                search_text = statutory_query if statutory_query else projection.projected_query
                pool_proj = _fetch_candidates(search_text, jur, k_half)
                merged = self.merge_candidate_pools(pool_proj, pool_orig)
                return merged[: request.top_k]

            else:
                # Strategy D (Default Production): Dual-pool merged + Authority-Aware Reranking
                k_leg = max(request.top_k * 20, 100)
                pools: List[List[RetrievedChunk]] = []

                if statutory_query:
                    pools.append(_fetch_candidates(statutory_query, jur, candidate_k))
                if botanical_query:
                    pools.append(_fetch_candidates(botanical_query, jur, k_leg))

                # Always include original native query and full projected query
                pools.append(_fetch_candidates(projection.projected_query, jur, k_leg))
                pools.append(_fetch_candidates(projection.original_query, jur, k_leg))
                if (
                    getattr(projection, "normalized_retrieval_query", None)
                    and projection.normalized_retrieval_query != projection.original_query
                    and projection.normalized_retrieval_query != projection.projected_query
                ):
                    pools.append(_fetch_candidates(projection.normalized_retrieval_query, jur, k_leg))

                # Merge all candidate pools deduplicating by chunk_id
                merged = pools[0]
                for p in pools[1:]:
                    merged = self.merge_candidate_pools(merged, p)

                rerank_query = projection.projected_query if botanical_query else (statutory_query if statutory_query else projection.projected_query)

                if apply_reranking:
                    framing = self.query_framer.frame_query(
                        rerank_query,
                        projection=projection,
                    )
                    reranked = self.reranker.rerank(
                        query=rerank_query,
                        chunks=merged,
                        top_k=request.top_k,
                        framing=framing,
                        product_category=request.product_category if jur == Jurisdiction.INDIA else None,
                        original_query=projection.original_query,
                    )
                    return self.base_retriever.enforce_boundary_guard(reranked, jur)
                return merged[: request.top_k]

        # Step 3: Dispatch across Jurisdiction Modes
        if active_mode == JurisdictionMode.INDIA:
            final_india = _retrieve_for_jurisdiction(Jurisdiction.INDIA)
            return (
                RetrievalResponse(
                    query=clean_query,
                    jurisdiction=JurisdictionMode.INDIA,
                    total_retrieved=len(final_india),
                    chunks=final_india,
                    india_chunks=final_india,
                    international_chunks=[],
                    disclaimer=LEGAL_DISCLAIMER,
                    bilingual_projection=projection.model_dump(),
                ),
                projection,
            )

        if active_mode == JurisdictionMode.INTERNATIONAL:
            final_intl = _retrieve_for_jurisdiction(Jurisdiction.INTERNATIONAL)
            return (
                RetrievalResponse(
                    query=clean_query,
                    jurisdiction=JurisdictionMode.INTERNATIONAL,
                    total_retrieved=len(final_intl),
                    chunks=final_intl,
                    india_chunks=[],
                    international_chunks=final_intl,
                    disclaimer=LEGAL_DISCLAIMER,
                    bilingual_projection=projection.model_dump(),
                ),
                projection,
            )

        # COMPARATIVE Mode: Coordinated Dual-Retrieval
        final_india = _retrieve_for_jurisdiction(Jurisdiction.INDIA)
        final_intl = _retrieve_for_jurisdiction(Jurisdiction.INTERNATIONAL)
        
        # Apply balanced comparative selection (2 domestic + 2 international + 1 balance)
        selector = ComparativeEvidenceSelector()
        sel_result = selector.select_comparative_evidence(final_india + final_intl, budget=request.top_k)
        remaining = [c for c in (final_india + final_intl) if c.chunk_id not in {s.chunk_id for s in sel_result.selected_chunks}]
        ordered_chunks = sel_result.selected_chunks + remaining

        return (
            RetrievalResponse(
                query=clean_query,
                jurisdiction=JurisdictionMode.COMPARATIVE,
                total_retrieved=len(final_india) + len(final_intl),
                chunks=ordered_chunks,
                india_chunks=final_india,
                international_chunks=final_intl,
                disclaimer=LEGAL_DISCLAIMER,
                bilingual_projection=projection.model_dump(),
            ),
            projection,
        )

    def compare_strategies(
        self,
        query: str,
        target_chunk_id: str,
        jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
        product_category: Optional[str] = None,
        query_id: str = "eval-q",
    ) -> List[RetrievalStrategyComparison]:
        """Benchmark all 4 retrieval strategies (A, B, C, D) independently for a test query."""
        results: List[RetrievalStrategyComparison] = []
        clean_q = query.strip()
        nlu = self.nlu_subsystem.analyze_query(clean_q)

        strategies = [
            CrossLingualRetrievalStrategy.ORIGINAL_ONLY,
            CrossLingualRetrievalStrategy.PROJECTED_ONLY,
            CrossLingualRetrievalStrategy.DUAL_POOL_MERGED,
            CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED,
        ]

        req = RetrievalRequest(
            query=clean_q,
            jurisdiction=jurisdiction,
            top_k=5,
            product_category=product_category,
        )

        for strat in strategies:
            t0 = time.time()
            resp, _ = self.retrieve(req, strategy=strat, apply_reranking=True)
            latency = (time.time() - t0) * 1000

            chunk_ids = [c.chunk_id for c in resp.chunks]
            top_1 = chunk_ids[0] if chunk_ids else None

            # Calculate Recall@1, Recall@5, MRR against target_chunk_id
            rec_1 = 1.0 if (chunk_ids and chunk_ids[0] == target_chunk_id) else 0.0
            rec_5 = 1.0 if (target_chunk_id in chunk_ids[:5]) else 0.0

            mrr = 0.0
            if target_chunk_id in chunk_ids:
                rank = chunk_ids.index(target_chunk_id) + 1
                mrr = 1.0 / rank

            found = target_chunk_id in chunk_ids[:5]

            results.append(
                RetrievalStrategyComparison(
                    strategy=strat,
                    query_id=query_id,
                    query_language=nlu.detected_language,
                    recall_at_1=rec_1,
                    recall_at_5=rec_5,
                    mrr=mrr,
                    statutory_target_found=found,
                    top_1_chunk_id=top_1,
                    retrieval_latency_ms=round(latency, 2),
                    notes=f"Retrieved {len(chunk_ids)} chunks under {strat.value}",
                )
            )

        return results

