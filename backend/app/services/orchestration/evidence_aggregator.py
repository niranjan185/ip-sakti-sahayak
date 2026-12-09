"""Domain Evidence Aggregation and Reconciliation Subsystem for Phase 6 Multi-Source Orchestration.

Coordinates evidence extraction, provenance verification, temporal tri-state validation, deterministic
deduplication, cross-source conflict detection, claim-to-evidence alignment, and jurisdiction partitioning.
Produces the canonical AggregatedEvidencePackage for downstream Task 6.4 synthesis.
"""

from datetime import datetime, timezone
import logging
import time
from typing import Any, Dict, List, Optional, Union

from backend.app.core.config import get_settings
from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.evidence import (
    AggregatedEvidencePackage,
    AggregationStatus,
    ConditionalBranchRecord,
    ConflictStatus,
    DeduplicationRecord,
    EvidenceClaimMapping,
    EvidenceConflictRecord,
    EvidenceRecord,
    EvidenceTemporalStatus,
    EvidenceVerificationStatus,
    JurisdictionPartition,
    SpecialistFinding,
)
from backend.app.schemas.orchestrator import TaskNode, TaskPlan, TaskStatus
from backend.app.services.orchestration.claim_aligner import EvidenceClaimAligner
from backend.app.services.orchestration.conflict_detector import ConflictDetector
from backend.app.services.orchestration.deduplicator import EvidenceDeduplicator
from backend.app.services.orchestration.evidence_extractor import EvidenceExtractor
from backend.app.services.orchestration.provenance_validator import ProvenanceValidator
from backend.app.services.orchestration.temporal_validator import TemporalValidator
from backend.app.services.orchestration.workflow_state import WorkflowState

logger = logging.getLogger(__name__)


class EvidenceAggregator:
    """Consumes completed TaskExecutionRecords from a WorkflowState and produces an AggregatedEvidencePackage."""

    def __init__(
        self,
        extractor: Optional[EvidenceExtractor] = None,
        provenance_validator: Optional[ProvenanceValidator] = None,
        temporal_validator: Optional[TemporalValidator] = None,
        deduplicator: Optional[EvidenceDeduplicator] = None,
        conflict_detector: Optional[ConflictDetector] = None,
        claim_aligner: Optional[EvidenceClaimAligner] = None,
    ) -> None:
        self.settings = get_settings()
        self.extractor = extractor or EvidenceExtractor()
        self.provenance_validator = provenance_validator or ProvenanceValidator()
        self.temporal_validator = temporal_validator or TemporalValidator()
        self.deduplicator = deduplicator or EvidenceDeduplicator()
        self.conflict_detector = conflict_detector or ConflictDetector()
        self.claim_aligner = claim_aligner or EvidenceClaimAligner()

        self.max_evidence_per_task = getattr(self.settings, "ORCHESTRATOR_MAX_EVIDENCE_PER_TASK", 5)
        self.max_total_evidence = getattr(self.settings, "ORCHESTRATOR_MAX_TOTAL_EVIDENCE", 20)

    def aggregate_workflow(
        self,
        workflow: WorkflowState,
        as_of_date: Optional[Union[datetime, str]] = None,
    ) -> AggregatedEvidencePackage:
        """Aggregate, validate, deduplicate, and reconcile all evidence from a workflow execution.
        
        Strict Governance:
        1. Only includes outputs from completed tasks; failed/skipped tasks yield no successful evidence.
        2. Preserves NEEDS_CLARIFICATION as unresolved information.
        3. Enforces 5 evidence items per task and 20 total evidence items.
        4. Validates provenance, hashes, and pinpoints; rejects fabricated citations.
        5. Preserves sovereign jurisdiction partitions (INDIA vs INTERNATIONAL).
        6. Preserves temporal UNKNOWN without false inference.
        7. Deduplicates identical records while tracking all referencing task IDs.
        8. Retains both sides of detected conflicts without artificial resolution.
        """
        start_time = time.perf_counter()
        plan = workflow.plan
        workflow_id = workflow.workflow_id

        all_extracted_evidence: List[EvidenceRecord] = []
        all_findings: List[SpecialistFinding] = []
        source_task_ids: List[str] = []
        missing_evidence_requirements: List[str] = []

        # ---------------------------------------------------------------------
        # Step 1: Deterministic Evidence & Finding Extraction
        # ---------------------------------------------------------------------
        for task in plan.tasks:
            rec = workflow.task_states.get(task.task_id)
            if not rec:
                continue

            # Skip failed or skipped tasks
            if rec.status in [TaskStatus.FAILED, TaskStatus.SKIPPED]:
                missing_evidence_requirements.append(
                    f"Task '{task.task_id}' ({task.task_type.value}) terminated in state '{rec.status.value}': {rec.failure_reason or 'No output'}."
                )
                continue

            task_evidence, task_findings = self.extractor.extract_from_task(
                workflow_id=workflow_id,
                task=task,
                record=rec,
            )

            all_extracted_evidence.extend(task_evidence)
            all_findings.extend(task_findings)
            source_task_ids.append(task.task_id)

        # ---------------------------------------------------------------------
        # Step 2: Global Evidence Cap (Max 20 items)
        # ---------------------------------------------------------------------
        truncated_count = 0
        if len(all_extracted_evidence) > self.max_total_evidence:
            truncated_count = len(all_extracted_evidence) - self.max_total_evidence
            all_extracted_evidence = all_extracted_evidence[:self.max_total_evidence]

        # ---------------------------------------------------------------------
        # Step 3: Provenance, Hash & Pinpoint Validation
        # ---------------------------------------------------------------------
        validated_candidates: List[EvidenceRecord] = []
        rejected_evidence: List[EvidenceRecord] = []

        for ev in all_extracted_evidence:
            validated_rec = self.provenance_validator.validate_record(ev)
            if validated_rec.verification_status == EvidenceVerificationStatus.INVALID:
                rejected_evidence.append(validated_rec)
            else:
                validated_candidates.append(validated_rec)

        # ---------------------------------------------------------------------
        # Step 4: Temporal Validity Evaluation (Tri-State)
        # ---------------------------------------------------------------------
        temporal_uncertainty_records: List[Dict[str, Any]] = []
        for ev in validated_candidates:
            self.temporal_validator.validate_temporal(ev, as_of_date=as_of_date)
            if ev.temporal_status == EvidenceTemporalStatus.UNKNOWN:
                temporal_uncertainty_records.append({
                    "evidence_id": ev.evidence_id,
                    "document_id": ev.source_document_id,
                    "legal_provision": ev.legal_provision,
                    "temporal_status": "UNKNOWN",
                    "reason": "Missing or unverified commencement/repeal dates in authoritative corpus.",
                })

        # ---------------------------------------------------------------------
        # Step 5: Deterministic Evidence Deduplication
        # ---------------------------------------------------------------------
        surviving_evidence, dedup_records = self.deduplicator.deduplicate(validated_candidates)

        # Separate verified vs unresolved
        verified_evidence: List[EvidenceRecord] = [
            e for e in surviving_evidence if e.verification_status == EvidenceVerificationStatus.VERIFIED
        ]
        unresolved_evidence: List[EvidenceRecord] = [
            e for e in surviving_evidence if e.verification_status != EvidenceVerificationStatus.VERIFIED
        ]

        # ---------------------------------------------------------------------
        # Step 6: Sovereign Jurisdiction Isolation & Partitioning
        # ---------------------------------------------------------------------
        india_ids: List[str] = []
        intl_ids: List[str] = []

        for e in surviving_evidence:
            if e.jurisdiction == Jurisdiction.INDIA:
                india_ids.append(e.evidence_id)
            elif e.jurisdiction == Jurisdiction.INTERNATIONAL:
                intl_ids.append(e.evidence_id)

        # Invariant check: Fail closed if unexpected jurisdiction contamination occurred
        if plan.jurisdiction == JurisdictionMode.INDIA and intl_ids:
            logger.warning("Jurisdiction contamination in INDIA workflow: %d international items found.", len(intl_ids))
            for iid in list(intl_ids):
                # Move contaminated items to rejected
                contam_item = next((x for x in surviving_evidence if x.evidence_id == iid), None)
                if contam_item:
                    contam_item.verification_status = EvidenceVerificationStatus.INVALID
                    contam_item.rejection_reason = "Cross-jurisdiction contamination: international evidence in domestic Indian workflow."
                    rejected_evidence.append(contam_item)
                    intl_ids.remove(iid)
                    if contam_item in verified_evidence:
                        verified_evidence.remove(contam_item)
                    if contam_item in unresolved_evidence:
                        unresolved_evidence.remove(contam_item)

        elif plan.jurisdiction == JurisdictionMode.INTERNATIONAL and india_ids:
            logger.warning("Jurisdiction contamination in INTERNATIONAL workflow: %d Indian items found.", len(india_ids))
            for iid in list(india_ids):
                contam_item = next((x for x in surviving_evidence if x.evidence_id == iid), None)
                if contam_item:
                    contam_item.verification_status = EvidenceVerificationStatus.INVALID
                    contam_item.rejection_reason = "Cross-jurisdiction contamination: Indian evidence in international workflow."
                    rejected_evidence.append(contam_item)
                    india_ids.remove(iid)
                    if contam_item in verified_evidence:
                        verified_evidence.remove(contam_item)
                    if contam_item in unresolved_evidence:
                        unresolved_evidence.remove(contam_item)

        jurisdiction_partitions = {
            "INDIA": JurisdictionPartition(
                jurisdiction=JurisdictionMode.INDIA,
                evidence_count=len(india_ids),
                evidence_ids=india_ids,
                findings_count=len([f for f in all_findings if f.jurisdiction == JurisdictionMode.INDIA]),
            ),
            "INTERNATIONAL": JurisdictionPartition(
                jurisdiction=JurisdictionMode.INTERNATIONAL,
                evidence_count=len(intl_ids),
                evidence_ids=intl_ids,
                findings_count=len([f for f in all_findings if f.jurisdiction == JurisdictionMode.INTERNATIONAL]),
            ),
        }

        # ---------------------------------------------------------------------
        # Step 7: Cross-Source Conflict Detection
        # ---------------------------------------------------------------------
        conflict_records = self.conflict_detector.detect_conflicts(surviving_evidence, all_findings)

        # ---------------------------------------------------------------------
        # Step 8: Claim-to-Evidence Alignment Mapping
        # ---------------------------------------------------------------------
        claim_mappings = self.claim_aligner.align_claims(all_findings, surviving_evidence)

        # ---------------------------------------------------------------------
        # Step 9: Conditional ABS Branch Segregation
        # ---------------------------------------------------------------------
        conditional_branches: List[ConditionalBranchRecord] = []
        cond_findings_by_branch: Dict[str, List[SpecialistFinding]] = {}
        for f in all_findings:
            if f.is_conditional and f.branch_id:
                if f.branch_id not in cond_findings_by_branch:
                    cond_findings_by_branch[f.branch_id] = []
                cond_findings_by_branch[f.branch_id].append(f)

        for b_id, branch_findings in cond_findings_by_branch.items():
            b_ev_ids = [e.evidence_id for e in surviving_evidence if e.conditional_status == b_id]
            hyp = branch_findings[0].assumptions.get("applicant_status_assumed", b_id)
            clarification = branch_findings[0].clarification_prompt
            conditional_branches.append(
                ConditionalBranchRecord(
                    branch_id=b_id,
                    hypothesis=hyp,
                    assumptions=branch_findings[0].assumptions,
                    evidence_ids=b_ev_ids,
                    findings=[f.statement for f in branch_findings],
                    clarification_needed=clarification,
                )
            )

        # ---------------------------------------------------------------------
        # Step 10: Overall Aggregation Status Evaluation
        # ---------------------------------------------------------------------
        duration_ms = (time.perf_counter() - start_time) * 1000.0
        
        has_verified = len(verified_evidence) > 0
        has_unresolved = len(unresolved_evidence) > 0 or len(conditional_branches) > 0
        has_rejected = len(rejected_evidence) > 0
        has_material_conflict = any(c.status == ConflictStatus.MATERIAL_CONFLICT for c in conflict_records)

        if not has_verified and not has_unresolved:
            agg_status = AggregationStatus.FAILED if has_rejected else AggregationStatus.INSUFFICIENT
        elif has_verified and not has_unresolved and not has_material_conflict and not missing_evidence_requirements:
            agg_status = AggregationStatus.COMPLETE
        elif has_verified:
            agg_status = AggregationStatus.PARTIAL
        else:
            agg_status = AggregationStatus.INSUFFICIENT

        diagnostics = {
            "aggregation_duration_ms": duration_ms,
            "total_extracted": len(all_extracted_evidence) + truncated_count,
            "total_retained": len(surviving_evidence),
            "total_verified": len(verified_evidence),
            "total_unresolved": len(unresolved_evidence),
            "total_rejected": len(rejected_evidence),
            "total_deduplicated": len(dedup_records),
            "total_conflicts": len(conflict_records),
            "total_claims_aligned": len(claim_mappings),
            "truncated_count": truncated_count,
        }

        return AggregatedEvidencePackage(
            workflow_id=workflow_id,
            status=agg_status,
            source_task_ids=source_task_ids,
            verified_evidence=verified_evidence,
            unresolved_evidence=unresolved_evidence,
            rejected_evidence=rejected_evidence,
            findings=all_findings,
            deduplication_records=dedup_records,
            conflict_records=conflict_records,
            claim_mappings=claim_mappings,
            jurisdiction_partitions=jurisdiction_partitions,
            temporal_uncertainty_records=temporal_uncertainty_records,
            conditional_branches=conditional_branches,
            missing_evidence_requirements=missing_evidence_requirements,
            diagnostics=diagnostics,
            created_at=datetime.now(timezone.utc),
        )
