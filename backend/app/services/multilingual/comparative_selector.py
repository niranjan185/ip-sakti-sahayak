"""Comparative Evidence Selection & Jurisdiction Balancing Subsystem.

Implements jurisdiction-aware evidence selection for cross-lingual retrieval and synthesis:
- Balanced domestic + international allocation (default 2 domestic + 2 international + 1 next-best)
- Sparse / single-sided fallback handling
- Deterministic explainability for selection / exclusion decisions
- Strict fail-closed isolation for non-comparative modes (INDIA, INTERNATIONAL)
- Deduplication by chunk_id preserving rank and provenance
"""

from dataclasses import dataclass
from typing import List, Optional, Set

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.retrieval import RetrievedChunk


@dataclass
class EvidenceSelectionDecision:
    """Explicit explainability record for an evidence chunk selection decision."""
    chunk_id: str
    jurisdiction: str
    selected: bool
    allocation_slot: str  # DOMESTIC_CORE, INTERNATIONAL_CORE, BALANCED_FIFTH_SLOT, DOMESTIC_FALLBACK, INTERNATIONAL_FALLBACK, EXCLUDED_BUDGET, EXCLUDED_JURISDICTION_ISOLATION, EXCLUDED_DUPLICATE, EXCLUDED_BELOW_THRESHOLD
    original_rank: int
    score: float
    reason: str


@dataclass
class ComparativeEvidenceSelectionResult:
    """Structured result containing balanced chunks, partition sets, and explainability records."""
    selected_chunks: List[RetrievedChunk]
    domestic_chunks: List[RetrievedChunk]
    international_chunks: List[RetrievedChunk]
    decisions: List[EvidenceSelectionDecision]
    domestic_count: int
    international_count: int
    has_domestic: bool
    has_international: bool
    is_balanced: bool
    evidentiary_gap: Optional[str] = None


class ComparativeEvidenceSelector:
    """Selects and balances evidence chunks across domestic and international legal contexts."""

    def select_comparative_evidence(
        self,
        chunks: List[RetrievedChunk],
        budget: int = 5,
        min_relevance_threshold: float = 0.0,
    ) -> ComparativeEvidenceSelectionResult:
        """Select a balanced set of domestic and international evidence chunks.

        Allocation Policy:
        - When both jurisdictions have >= 2 chunks: 2 domestic + 2 international + 1 next-best eligible chunk.
        - When domestic has < 2: all domestic + remaining budget filled from international.
        - When international has < 2: all international + remaining budget filled from domestic.
        - Deduplication preserves highest-ranking instance.
        - Preserves original retrieval ranks and metadata provenance.
        - When min_relevance_threshold > 0, candidates below threshold are excluded from quota filling.
        """
        decisions: List[EvidenceSelectionDecision] = []
        seen_chunk_ids = set()
        unique_chunks: List[RetrievedChunk] = []

        for rank, c in enumerate(chunks, 1):
            if c.chunk_id in seen_chunk_ids:
                decisions.append(
                    EvidenceSelectionDecision(
                        chunk_id=c.chunk_id,
                        jurisdiction=str(c.metadata.jurisdiction),
                        selected=False,
                        allocation_slot="EXCLUDED_DUPLICATE",
                        original_rank=rank,
                        score=c.score,
                        reason="Duplicate chunk_id eliminated to preserve evidence diversity",
                    )
                )
                continue
            seen_chunk_ids.add(c.chunk_id)
            unique_chunks.append(c)

        # Partition into domestic and international, filtering by relevance threshold
        domestic_pool: List[RetrievedChunk] = []
        international_pool: List[RetrievedChunk] = []
        below_threshold_ids: Set[str] = set()

        for c in unique_chunks:
            jur_val = c.metadata.jurisdiction.value if hasattr(c.metadata.jurisdiction, "value") else str(c.metadata.jurisdiction)
            if min_relevance_threshold > 0.0 and c.score < min_relevance_threshold:
                below_threshold_ids.add(c.chunk_id)
                continue
            if jur_val.upper() == "INDIA":
                domestic_pool.append(c)
            elif jur_val.upper() == "INTERNATIONAL":
                international_pool.append(c)

        selected_domestic: List[RetrievedChunk] = []
        selected_international: List[RetrievedChunk] = []
        selected_extra: List[RetrievedChunk] = []

        n_dom = len(domestic_pool)
        n_intl = len(international_pool)

        evidentiary_gap = None
        if n_dom == 0 and n_intl == 0:
            if below_threshold_ids:
                evidentiary_gap = "Evidentiary Gap: Zero domestic and zero international provisions met the minimum relevance threshold."
            else:
                evidentiary_gap = "Zero domestic and zero international provisions retrieved."
        elif n_dom == 0:
            if below_threshold_ids:
                evidentiary_gap = "Evidentiary Gap: No domestic statutory provisions met the minimum relevance threshold for comparative analysis."
            else:
                evidentiary_gap = "Evidentiary Gap: No domestic statutory provisions retrieved for comparative analysis."
        elif n_intl == 0:
            if below_threshold_ids:
                evidentiary_gap = "Evidentiary Gap: No international treaty or instrument provisions met the minimum relevance threshold for comparative analysis."
            else:
                evidentiary_gap = "Evidentiary Gap: No international treaty or instrument provisions retrieved for comparative analysis."

        if n_dom >= 2 and n_intl >= 2:
            # Balanced 2 + 2 core allocation
            selected_domestic = domestic_pool[:2]
            selected_international = international_pool[:2]

            # Remaining slot for next-best
            remaining_dom = domestic_pool[2:]
            remaining_intl = international_pool[2:]
            remaining_pool = remaining_dom + remaining_intl
            remaining_pool.sort(key=lambda x: (x.score, -x.distance), reverse=True)
            needed = budget - (len(selected_domestic) + len(selected_international))
            if needed > 0 and remaining_pool:
                selected_extra = remaining_pool[:needed]

        elif n_dom < 2 and n_intl >= 2:
            selected_domestic = list(domestic_pool)
            intl_budget = budget - len(selected_domestic)
            selected_international = international_pool[:intl_budget]

        elif n_intl < 2 and n_dom >= 2:
            selected_international = list(international_pool)
            dom_budget = budget - len(selected_international)
            selected_domestic = domestic_pool[:dom_budget]

        else:
            selected_domestic = list(domestic_pool)
            selected_international = list(international_pool)

        # Ordered result: domestic core, international core, and balanced extra
        final_selected = selected_domestic + selected_international + selected_extra
        selected_ids = {c.chunk_id for c in final_selected}

        # Build explainability decisions
        for rank, c in enumerate(unique_chunks, 1):
            jur_val = c.metadata.jurisdiction.value if hasattr(c.metadata.jurisdiction, "value") else str(c.metadata.jurisdiction)
            if c.chunk_id in below_threshold_ids:
                decisions.append(
                    EvidenceSelectionDecision(
                        chunk_id=c.chunk_id,
                        jurisdiction=jur_val,
                        selected=False,
                        allocation_slot="EXCLUDED_BELOW_THRESHOLD",
                        original_rank=rank,
                        score=c.score,
                        reason=f"Candidate score {c.score:.4f} below relevance threshold ({min_relevance_threshold:.4f})",
                    )
                )
                continue

            is_sel = c.chunk_id in selected_ids
            slot = "EXCLUDED_BUDGET"
            reason = f"Rank {rank} candidate outside evidence budget ({budget} chunks limit)"

            if is_sel:
                if c in selected_domestic:
                    slot = "DOMESTIC_CORE" if n_dom >= 2 else "DOMESTIC_FALLBACK"
                    reason = f"Selected domestic evidence (score={c.score:.4f}, original rank={rank})"
                elif c in selected_international:
                    slot = "INTERNATIONAL_CORE" if n_intl >= 2 else "INTERNATIONAL_FALLBACK"
                    reason = f"Selected international evidence (score={c.score:.4f}, original rank={rank})"
                else:
                    slot = "BALANCED_FIFTH_SLOT"
                    reason = f"Selected as next-best candidate to complete balanced evidence budget (score={c.score:.4f})"

            decisions.append(
                EvidenceSelectionDecision(
                    chunk_id=c.chunk_id,
                    jurisdiction=jur_val,
                    selected=is_sel,
                    allocation_slot=slot,
                    original_rank=rank,
                    score=c.score,
                    reason=reason,
                )
            )

        return ComparativeEvidenceSelectionResult(
            selected_chunks=final_selected,
            domestic_chunks=selected_domestic,
            international_chunks=selected_international,
            decisions=decisions,
            domestic_count=len(selected_domestic),
            international_count=len(selected_international),
            has_domestic=len(selected_domestic) > 0,
            has_international=len(selected_international) > 0,
            is_balanced=(len(selected_domestic) >= 2 and len(selected_international) >= 2),
            evidentiary_gap=evidentiary_gap,
        )

    def filter_isolated_jurisdiction(
        self,
        chunks: List[RetrievedChunk],
        target_jurisdiction: Jurisdiction,
        budget: int = 5,
    ) -> List[RetrievedChunk]:
        """Strict fail-closed isolation filter for single-jurisdiction modes (INDIA, INTERNATIONAL)."""
        target_val = target_jurisdiction.value.upper()
        isolated = []
        for c in chunks:
            jur_val = c.metadata.jurisdiction.value if hasattr(c.metadata.jurisdiction, "value") else str(c.metadata.jurisdiction)
            if jur_val.upper() == target_val:
                isolated.append(c)
        return isolated[:budget]
