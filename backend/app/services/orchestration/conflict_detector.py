"""Cross-Source Conflict Detection Subsystem for Phase 6 Multi-Source Orchestration.

Identifies discrepancies, statutory version mismatches, temporal status conflicts, and specialist
finding contradictions across aggregated evidence without inventing artificial legal resolutions.
Preserves both sides of every detected conflict for auditable legal review in accordance with ADR-014.
"""

import logging
import re
from typing import Dict, List, Optional, Set, Tuple

from backend.app.schemas.evidence import (
    ConflictStatus,
    ConflictType,
    EvidenceConflictRecord,
    EvidenceRecord,
    EvidenceTemporalStatus,
    SpecialistFinding,
)

logger = logging.getLogger(__name__)


class ConflictDetector:
    """Detects and categorizes cross-source factual, version, temporal, and specialist discrepancies."""

    def detect_conflicts(
        self,
        evidence_records: List[EvidenceRecord],
        findings: List[SpecialistFinding],
    ) -> List[EvidenceConflictRecord]:
        """Detect all cross-source, version, temporal, and specialist conflicts.
        
        Strict Guard: Does not artificially resolve conflicts or silently drop the older source.
        Preserves both conflicting sides and marks them for downstream synthesis or human review.
        """
        conflicts: List[EvidenceConflictRecord] = []
        conflict_counter = 1

        # Index evidence by (source_document_id, legal_provision)
        by_doc: Dict[str, List[EvidenceRecord]] = {}
        for ev in evidence_records:
            doc_id = (ev.source_document_id or "").lower().strip()
            if doc_id:
                if doc_id not in by_doc:
                    by_doc[doc_id] = []
                by_doc[doc_id].append(ev)

        # ---------------------------------------------------------------------
        # 1. Document Version & Metadata Discrepancy Detection
        # ---------------------------------------------------------------------
        for doc_id, records in by_doc.items():
            if len(records) > 1:
                # Check version discrepancies
                for i in range(len(records)):
                    for j in range(i + 1, len(records)):
                        rec_a = records[i]
                        rec_b = records[j]

                        # Version mismatch
                        ver_a = rec_a.retrieval_metadata.get("version_id") or rec_a.source_title
                        ver_b = rec_b.retrieval_metadata.get("version_id") or rec_b.source_title
                        if ver_a and ver_b and ver_a != ver_b:
                            conflicts.append(
                                EvidenceConflictRecord(
                                    conflict_id=f"conflict-{conflict_counter:03d}",
                                    conflict_type=ConflictType.DOCUMENT_VERSION,
                                    status=ConflictStatus.POTENTIAL_CONFLICT,
                                    evidence_id_a=rec_a.evidence_id,
                                    evidence_id_b=rec_b.evidence_id,
                                    provision_ref=rec_a.legal_provision,
                                    description=f"Different amendment versions retrieved for document '{doc_id}'.",
                                    source_a_summary=f"Version '{ver_a}' retrieved by task '{rec_a.task_id}'.",
                                    source_b_summary=f"Version '{ver_b}' retrieved by task '{rec_b.task_id}'.",
                                    recommended_review="Verify applicable gazette amendment and commencement date.",
                                )
                            )
                            conflict_counter += 1

                        # Jurisdiction metadata discrepancy
                        if rec_a.jurisdiction != rec_b.jurisdiction:
                            conflicts.append(
                                EvidenceConflictRecord(
                                    conflict_id=f"conflict-{conflict_counter:03d}",
                                    conflict_type=ConflictType.METADATA_DISCREPANCY,
                                    status=ConflictStatus.MATERIAL_CONFLICT,
                                    evidence_id_a=rec_a.evidence_id,
                                    evidence_id_b=rec_b.evidence_id,
                                    provision_ref=rec_a.legal_provision,
                                    description=f"Contradictory jurisdiction metadata for document '{doc_id}'.",
                                    source_a_summary=f"Jurisdiction '{rec_a.jurisdiction.value}' (Task {rec_a.task_id}).",
                                    source_b_summary=f"Jurisdiction '{rec_b.jurisdiction.value}' (Task {rec_b.task_id}).",
                                    recommended_review="Audit document registration partition in corpus manifest.",
                                )
                            )
                            conflict_counter += 1

        # ---------------------------------------------------------------------
        # 2. Temporal Validity Conflicts
        # ---------------------------------------------------------------------
        for i in range(len(evidence_records)):
            for j in range(i + 1, len(evidence_records)):
                rec_a = evidence_records[i]
                rec_b = evidence_records[j]

                # If same document or provision, check temporal collision
                same_prov = (
                    rec_a.source_document_id
                    and rec_a.source_document_id == rec_b.source_document_id
                    and rec_a.legal_provision
                    and rec_a.legal_provision == rec_b.legal_provision
                )
                if same_prov:
                    # One ACTIVE, one INACTIVE
                    is_temporal_clash = (
                        (rec_a.temporal_status == EvidenceTemporalStatus.ACTIVE and rec_b.temporal_status == EvidenceTemporalStatus.INACTIVE)
                        or (rec_a.temporal_status == EvidenceTemporalStatus.INACTIVE and rec_b.temporal_status == EvidenceTemporalStatus.ACTIVE)
                    )
                    if is_temporal_clash:
                        conflicts.append(
                            EvidenceConflictRecord(
                                conflict_id=f"conflict-{conflict_counter:03d}",
                                conflict_type=ConflictType.TEMPORAL_VALIDITY,
                                status=ConflictStatus.MATERIAL_CONFLICT,
                                evidence_id_a=rec_a.evidence_id,
                                evidence_id_b=rec_b.evidence_id,
                                provision_ref=rec_a.legal_provision,
                                description=f"Contradictory temporal validity states for provision '{rec_a.legal_provision}'.",
                                source_a_summary=f"Status: {rec_a.temporal_status.value} (valid_from={rec_a.valid_from}, valid_to={rec_a.valid_to}).",
                                source_b_summary=f"Status: {rec_b.temporal_status.value} (valid_from={rec_b.valid_from}, valid_to={rec_b.valid_to}).",
                                recommended_review="Evaluate point-in-time applicability against repeal/amendment dates.",
                            )
                        )
                        conflict_counter += 1

        # ---------------------------------------------------------------------
        # 3. Specialist Finding Disagreements & Conditional Branch Asymmetry
        # ---------------------------------------------------------------------
        for i in range(len(findings)):
            for j in range(i + 1, len(findings)):
                f_a = findings[i]
                f_b = findings[j]

                # Check conditional branch asymmetry
                if f_a.is_conditional and f_b.is_conditional and f_a.branch_id and f_b.branch_id:
                    if f_a.branch_id != f_b.branch_id:
                        conflicts.append(
                            EvidenceConflictRecord(
                                conflict_id=f"conflict-{conflict_counter:03d}",
                                conflict_type=ConflictType.CONDITIONAL_BRANCH_ASYMMETRY,
                                status=ConflictStatus.POTENTIAL_CONFLICT,
                                evidence_id_a=f_a.evidence_ids[0] if f_a.evidence_ids else "n/a",
                                evidence_id_b=f_b.evidence_ids[0] if f_b.evidence_ids else "n/a",
                                provision_ref=f_a.branch_id,
                                description=f"Asymmetric regulatory pathways across conditional branches '{f_a.branch_id}' vs '{f_b.branch_id}'.",
                                source_a_summary=f"Branch '{f_a.branch_id}': {f_a.statement}",
                                source_b_summary=f"Branch '{f_b.branch_id}': {f_b.statement}",
                                recommended_review="Factual uncertainty: require user to confirm applicant citizenship or entity incorporation.",
                            )
                        )
                        conflict_counter += 1
                        continue

                # Check direct substantive contradiction
                stmt_a = f_a.statement.lower()
                stmt_b = f_b.statement.lower()

                # Antonyms on core legal predicates
                clashes = [
                    (r"\bapproval\s+required\s*=\s*true\b", r"\bapproval\s+required\s*=\s*false\b"),
                    (r"\bpatentable\b", r"\b(?:not\s+patentable|excluded\s+from\s+patentability)\b"),
                    (r"\bmandatory\s+prior\s+approval\b", r"\bno\s+prior\s+approval\s+required\b"),
                ]
                for pat_a, pat_b in clashes:
                    if (re.search(pat_a, stmt_a) and re.search(pat_b, stmt_b)) or (re.search(pat_b, stmt_a) and re.search(pat_a, stmt_b)):
                        conflicts.append(
                            EvidenceConflictRecord(
                                conflict_id=f"conflict-{conflict_counter:03d}",
                                conflict_type=ConflictType.SPECIALIST_FINDING_DISAGREEMENT,
                                status=ConflictStatus.MATERIAL_CONFLICT,
                                evidence_id_a=f_a.evidence_ids[0] if f_a.evidence_ids else "n/a",
                                evidence_id_b=f_b.evidence_ids[0] if f_b.evidence_ids else "n/a",
                                provision_ref=f"{f_a.task_type.value} vs {f_b.task_type.value}",
                                description="Direct contradiction between substantive specialist findings.",
                                source_a_summary=f"Task '{f_a.task_id}': {f_a.statement}",
                                source_b_summary=f"Task '{f_b.task_id}': {f_b.statement}",
                                recommended_review="Specialist findings conflict on regulatory mandate; verify statutory scope.",
                            )
                        )
                        conflict_counter += 1
                        break

        return conflicts
