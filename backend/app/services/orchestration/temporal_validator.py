"""Temporal Evidence Validation Subsystem for Phase 6 Multi-Source Orchestration.

Enforces strict tri-state statutory temporal evaluation (ACTIVE, INACTIVE, UNKNOWN) across
aggregated evidence items. Integrates with the SQLite Knowledge Graph temporal engine, distinguishes
historical provisions from active statutory law, and preserves UNKNOWN without false inference.
"""

from datetime import date, datetime
import logging
from typing import Any, Dict, Optional, Union

from backend.app.schemas.evidence import EvidenceRecord, EvidenceTemporalStatus

logger = logging.getLogger(__name__)


class TemporalValidator:
    """Validates the point-in-time statutory applicability and temporal validity of evidence records."""

    def __init__(self, graph_engine: Optional[Any] = None) -> None:
        self._graph_engine = graph_engine

    def _get_graph_engine(self) -> Optional[Any]:
        """Lazily initialize SQLite GraphEngine singleton if available."""
        if self._graph_engine is None:
            try:
                from backend.app.services.graph.engine import GraphEngine
                self._graph_engine = GraphEngine()
            except Exception as ex:
                logger.debug("GraphEngine not available for temporal validation: %s", ex)
                self._graph_engine = False
        return self._graph_engine if self._graph_engine is not False else None

    def validate_temporal(
        self,
        record: EvidenceRecord,
        as_of_date: Optional[Union[date, str]] = None,
    ) -> EvidenceRecord:
        """Evaluate point-in-time temporal status against statutory dates and Knowledge Graph validity records.
        
        Strict Rules:
        1. Preserve UNKNOWN: Never infer ACTIVE or INACTIVE from missing dates.
        2. Detect conflicting dates (e.g. valid_to < valid_from) as UNKNOWN.
        3. Distinguish historical provisions (valid_to in past, or evaluated prior to valid_from).
        4. Mutates record.temporal_status in-place and returns the record.
        """
        # Parse evaluation date
        eval_date = date.today()
        if as_of_date:
            if isinstance(as_of_date, date):
                eval_date = as_of_date
            elif isinstance(as_of_date, str):
                try:
                    eval_date = datetime.strptime(as_of_date.strip(), "%Y-%m-%d").date()
                except ValueError:
                    try:
                        eval_date = datetime.fromisoformat(as_of_date).date()
                    except ValueError:
                        eval_date = date.today()

        # ---------------------------------------------------------------------
        # 1. Check Date Range Conflicts (Conflicting bounds -> UNKNOWN)
        # ---------------------------------------------------------------------
        if record.valid_from and record.valid_to:
            if record.valid_to < record.valid_from:
                record.temporal_status = EvidenceTemporalStatus.UNKNOWN
                return record

        # ---------------------------------------------------------------------
        # 2. Check Missing Dates (Missing all dates -> Preserve UNKNOWN)
        # ---------------------------------------------------------------------
        if record.valid_from is None and record.valid_to is None:
            # If the record came in as UNKNOWN, it MUST stay UNKNOWN!
            if record.temporal_status == EvidenceTemporalStatus.UNKNOWN:
                return record

        # ---------------------------------------------------------------------
        # 3. Knowledge Graph Authoritative Temporal Query
        # ---------------------------------------------------------------------
        engine = self._get_graph_engine()
        if engine and record.source_document_id and record.legal_provision:
            # Construct candidate subject IDs
            sec_clean = record.legal_provision.lower().replace(" ", "-").replace("(", "").replace(")", "")
            cand_subject_ids = [
                f"{record.source_document_id}-{sec_clean}",
                f"sec-{sec_clean}",
                record.source_document_id,
            ]
            for subj_id in cand_subject_ids:
                try:
                    tv_record = engine.get_temporal_validity(subj_id)
                    if tv_record is not None:
                        tv_status = engine.evaluate_temporal_status(subj_id, eval_date)
                        val_str = tv_status.value if hasattr(tv_status, "value") else str(tv_status)
                        if val_str == "ACTIVE":
                            record.temporal_status = EvidenceTemporalStatus.ACTIVE
                            return record
                        elif val_str == "INACTIVE":
                            record.temporal_status = EvidenceTemporalStatus.INACTIVE
                            return record
                        elif val_str == "UNKNOWN":
                            record.temporal_status = EvidenceTemporalStatus.UNKNOWN
                            return record
                except Exception:
                    continue

        # ---------------------------------------------------------------------
        # 4. Point-in-Time Date Evaluation
        # ---------------------------------------------------------------------
        # Evaluated prior to commencement -> INACTIVE
        if record.valid_from and eval_date < record.valid_from:
            record.temporal_status = EvidenceTemporalStatus.INACTIVE
            return record

        # Evaluated after repeal or supersession -> INACTIVE
        if record.valid_to and eval_date > record.valid_to:
            record.temporal_status = EvidenceTemporalStatus.INACTIVE
            return record

        # Commenced and not yet repealed/superseded -> ACTIVE
        if record.valid_from and eval_date >= record.valid_from:
            if record.valid_to is None or eval_date <= record.valid_to:
                record.temporal_status = EvidenceTemporalStatus.ACTIVE
                return record

        # Default fallback: preserve existing record status
        return record
