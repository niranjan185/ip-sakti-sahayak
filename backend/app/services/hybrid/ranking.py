"""Transparent Multi-Factor Hybrid Ranking Engine.

Combines vector dense semantic similarity, exact entity grounding, graph relational proximity,
documentary evidence completeness, and point-in-time temporal validity into an auditable
composite relevance score.
"""

import logging
from typing import Dict, List, Optional, Set

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.services.graph.models import TemporalEvaluationResult
from backend.app.services.hybrid.models import (
    AnalyzedQuery,
    HybridCandidate,
    LinkedEntity,
    RetrievalOrigin,
)

logger = logging.getLogger(__name__)


class HybridRanker:
    """Computes transparent, multi-factor relevance scores for hybrid candidates."""

    def __init__(
        self,
        weight_vector: float = 0.40,
        weight_entity: float = 0.25,
        weight_graph: float = 0.15,
        weight_provenance: float = 0.10,
        weight_temporal: float = 0.10,
        both_origin_bonus: float = 0.05,
    ):
        self.w_vector = weight_vector
        self.w_entity = weight_entity
        self.w_graph = weight_graph
        self.w_provenance = weight_provenance
        self.w_temporal = weight_temporal
        self.both_origin_bonus = both_origin_bonus

    def rank(
        self,
        candidates: List[HybridCandidate],
        analyzed_query: AnalyzedQuery,
        linked_entities: List[LinkedEntity],
        top_k: int = 5,
    ) -> List[HybridCandidate]:
        """Score, filter, and rank hybrid candidates."""
        if not candidates:
            return []

        active_entity_ids: Set[str] = {
            e.canonical_id for e in linked_entities if e.canonical_id
        }

        scored_candidates: List[HybridCandidate] = []

        for cand in candidates:
            # 1. Jurisdiction Safety Firewall (Hard Constraint)
            if not self._is_jurisdiction_valid(cand.jurisdiction, analyzed_query.jurisdiction_mode):
                continue

            # 2. Vector Relevance Component
            s_vector = self._compute_vector_score(cand)

            # 3. Entity Match Component
            s_entity = self._compute_entity_score(cand, active_entity_ids)

            # 4. Graph Proximity Component
            s_graph = self._compute_graph_score(cand)

            # 5. Provenance & Evidence Completeness Component
            s_prov = self._compute_provenance_score(cand)

            # 6. Temporal Validity Component
            s_temporal = self._compute_temporal_score(cand, analyzed_query.as_of_date is not None)

            # Composite weighted calculation
            final_score = (
                self.w_vector * s_vector
                + self.w_entity * s_entity
                + self.w_graph * s_graph
                + self.w_provenance * s_prov
                + self.w_temporal * s_temporal
            )

            # Multi-method synergy bonus (when confirmed by both vector and graph)
            if cand.retrieval_origin == RetrievalOrigin.BOTH:
                final_score += self.both_origin_bonus

            breakdown = {
                "vector_component": round(s_vector * self.w_vector, 4),
                "entity_component": round(s_entity * self.w_entity, 4),
                "graph_component": round(s_graph * self.w_graph, 4),
                "provenance_component": round(s_prov * self.w_provenance, 4),
                "temporal_component": round(s_temporal * self.w_temporal, 4),
                "origin_bonus": self.both_origin_bonus if cand.retrieval_origin == RetrievalOrigin.BOTH else 0.0,
                "raw_vector_score": round(s_vector, 4),
                "raw_entity_score": round(s_entity, 4),
                "raw_graph_score": round(s_graph, 4),
            }

            # Pinpoint specificity bonus: prioritize exact statutory/regulatory provisions
            # over broad parent containers when dense vector semantic relevance is strong.
            cit_lower = cand.pinpoint_citation.lower() if cand.pinpoint_citation else ""
            is_pinpoint = any(p in cit_lower for p in ["section", "rule", "clause", "article", "sec.", "sub-section", "sub-rule"])
            if is_pinpoint and s_vector >= 0.85:
                pinpoint_bonus = 0.05
                final_score += pinpoint_bonus
                breakdown["pinpoint_bonus"] = pinpoint_bonus

            cand.final_hybrid_score = round(final_score, 4)
            cand.score_breakdown = breakdown
            scored_candidates.append(cand)

        # Sort descending by final hybrid score
        scored_candidates.sort(key=lambda x: x.final_hybrid_score, reverse=True)

        return scored_candidates[:top_k]

    def _is_jurisdiction_valid(self, cand_jur: Jurisdiction, query_mode: JurisdictionMode) -> bool:
        """Enforce strict jurisdictional boundary."""
        if query_mode == JurisdictionMode.COMPARATIVE:
            return True
        if query_mode == JurisdictionMode.INDIA:
            return cand_jur == Jurisdiction.INDIA
        if query_mode == JurisdictionMode.INTERNATIONAL:
            return cand_jur == Jurisdiction.INTERNATIONAL
        return True

    def _compute_vector_score(self, cand: HybridCandidate) -> float:
        """Normalize vector score to [0.0, 1.0]."""
        if cand.vector_score is not None:
            # Vector score is typically cosine similarity or normalized score in [0, 1]
            return max(0.0, min(cand.vector_score, 1.0))
        # If candidate originated purely from graph expansion, assign neutral baseline
        return 0.50

    def _compute_entity_score(self, cand: HybridCandidate, active_entity_ids: Set[str]) -> float:
        """Score based on canonical entity alignment and hierarchical constituent relationships."""
        if not active_entity_ids:
            return 0.30

        cand_entities = set(cand.linked_entity_ids)
        overlap = active_entity_ids.intersection(cand_entities)
        if overlap:
            return 1.00

        # Check hierarchical constituent match (e.g. sec:in-patents-1970-s3 is child of act:in-patents-1970)
        title_lower = cand.document_title.lower() if cand.document_title else ""
        context_lower = cand.parent_context.lower() if cand.parent_context else ""

        for eid in active_entity_ids:
            inst_code = eid.split(":")[-1]  # e.g. "in-patents-1970", "in-bda-2002"

            # 1. Any candidate linked entity belongs to the active instrument
            for c_eid in cand_entities:
                if inst_code in c_eid:
                    return 1.00

            # 2. Match document title / parent context tokens
            inst_tokens = [t for t in inst_code.replace("-", " ").split() if t not in ("in", "act", "rules", "inst")]
            if inst_tokens and all(t in title_lower or t in context_lower for t in inst_tokens):
                return 1.00

            if inst_code in context_lower or inst_code in title_lower:
                return 0.70

        return 0.20

    def _compute_graph_score(self, cand: HybridCandidate) -> float:
        """Score based on graph topological proximity."""
        if cand.graph_depth == 1:
            return 1.00
        elif cand.retrieval_origin == RetrievalOrigin.BOTH:
            # Verified by both dense vector and graph expansion
            return 0.85 if cand.graph_depth == 2 else 0.80
        elif cand.graph_depth == 2:
            return 0.60
        # Pure vector candidate with authentic citation
        if cand.pinpoint_citation and len(cand.pinpoint_citation) > 5:
            return 0.50
        return 0.30

    def _compute_provenance_score(self, cand: HybridCandidate) -> float:
        """Score documentary evidence and citation completeness."""
        score = 0.50
        if cand.pinpoint_citation and len(cand.pinpoint_citation) > 5:
            score += 0.25
        if cand.provenance_sha256 and len(cand.provenance_sha256) == 64:
            score += 0.25
        return min(score, 1.00)

    def _compute_temporal_score(self, cand: HybridCandidate, has_temporal_query: bool) -> float:
        """Score point-in-time temporal alignment."""
        if not has_temporal_query:
            return 0.80

        if cand.temporal_status == TemporalEvaluationResult.ACTIVE:
            return 1.00
        elif cand.temporal_status == TemporalEvaluationResult.UNKNOWN or cand.temporal_status is None:
            return 0.60
        elif cand.temporal_status == TemporalEvaluationResult.INACTIVE:
            return 0.10

        return 0.50

