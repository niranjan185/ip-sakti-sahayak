"""Deterministic Evidence Deduplication Subsystem for Phase 6 Multi-Source Orchestration.

Deduplicates identical evidence retrieved across multiple subtasks using authoritative identity fields
(document ID, chunk ID, structural provision, and cryptographic hash) while preserving all referencing task IDs
and strictly preventing distinct statutory sources with similar text from being improperly merged.
"""

from datetime import datetime, timezone
import logging
from typing import Dict, List, Optional, Set, Tuple

from backend.app.schemas.evidence import DeduplicationRecord, EvidenceRecord

logger = logging.getLogger(__name__)


class EvidenceDeduplicator:
    """Performs deterministic, authoritative deduplication of evidence records across tasks."""

    @staticmethod
    def _compute_identity_key(record: EvidenceRecord) -> Tuple[str, ...]:
        """Compute an authoritative identity tuple for an evidence item.
        
        Strict Guard: Two distinct documents with identical or similar text MUST NEVER be merged.
        Identity is strictly grounded in document provenance and structural identifiers.
        """
        doc_id = (record.source_document_id or "unknown-doc").lower().strip()
        
        # 1. Exact Chunk ID Parity within document
        if record.chunk_id:
            return ("chunk", doc_id, record.chunk_id.lower().strip())

        # 2. Document and Structural Provision Parity
        if record.legal_provision:
            clean_prov = record.legal_provision.lower().replace(" ", "").strip()
            return ("provision", doc_id, clean_prov)

        # 3. Document and Cryptographic Hash Parity
        if record.source_hash:
            return ("hash", doc_id, record.source_hash.lower().strip())

        # 4. Fallback to unique evidence identifier
        return ("evidence_id", doc_id, record.evidence_id)

    def deduplicate(
        self,
        records: List[EvidenceRecord],
    ) -> Tuple[List[EvidenceRecord], List[DeduplicationRecord]]:
        """Deduplicate a list of evidence records deterministically.
        
        Returns:
            Tuple of (deduplicated_records: List[EvidenceRecord], deduplication_records: List[DeduplicationRecord])
        """
        seen_keys: Dict[Tuple[str, ...], EvidenceRecord] = {}
        dedup_records: List[DeduplicationRecord] = []
        surviving_items: List[EvidenceRecord] = []

        for rec in records:
            key = self._compute_identity_key(rec)
            
            if key in seen_keys:
                surviving = seen_keys[key]
                # Combine task references
                new_tasks = list(dict.fromkeys(surviving.referencing_task_ids + rec.referencing_task_ids + [rec.task_id]))
                surviving.referencing_task_ids = new_tasks

                # Record deduplication audit trail
                criteria = f"{key[0]}_match: {key[1]} | {key[2] if len(key) > 2 else ''}"
                dedup_rec = DeduplicationRecord(
                    surviving_evidence_id=surviving.evidence_id,
                    duplicate_evidence_id=rec.evidence_id,
                    match_criteria=criteria,
                    referencing_tasks=new_tasks,
                    timestamp=datetime.now(timezone.utc),
                )
                dedup_records.append(dedup_rec)
                logger.debug(
                    "Deduplicated evidence '%s' into surviving record '%s' (criteria: %s)",
                    rec.evidence_id, surviving.evidence_id, criteria
                )
            else:
                # First time seeing this authoritative identity
                if rec.task_id not in rec.referencing_task_ids:
                    rec.referencing_task_ids.append(rec.task_id)
                seen_keys[key] = rec
                surviving_items.append(rec)

        return surviving_items, dedup_records
