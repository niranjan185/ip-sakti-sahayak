"""Uncertainty, conflict, and conditional branch handling for report synthesis.

Implements UncertaintyHandler, responsible for:
- Converting conditional ABS branches into transparent, bifurcated scenario reports.
- Formatting cross-source conflicts to present both sides objectively with verified citations.
- Formatting temporal uncertainty records for provisions with UNKNOWN or INACTIVE status.
- Collating missing information requirements and unresolved questions.
"""

from datetime import date
from typing import Any, Dict, List, Optional, Set
from backend.app.schemas.evidence import (
    AggregatedEvidencePackage,
    EvidenceConflictRecord,
    EvidenceRecord,
    EvidenceTemporalStatus,
)
from backend.app.schemas.report import (
    ConditionalScenarioReport,
    ConflictReportItem,
    TemporalUncertaintyItem,
)


class UncertaintyHandler:
    """Manages conditional scenarios, conflicts, and temporal uncertainty for synthesis."""

    def __init__(self):
        pass

    def build_conditional_scenarios(
        self,
        package: AggregatedEvidencePackage,
    ) -> List[ConditionalScenarioReport]:
        """Convert conditional branches into structured scenario reports."""
        scenarios: List[ConditionalScenarioReport] = []
        for branch in package.conditional_branches:
            # Collect applicable provisions from assumptions or evidence
            applicable_provisions: List[str] = []
            if "applicable_forms" in branch.assumptions:
                applicable_provisions.extend(branch.assumptions["applicable_forms"])
            if "relevant_sections" in branch.assumptions:
                applicable_provisions.extend(branch.assumptions["relevant_sections"])

            scenarios.append(
                ConditionalScenarioReport(
                    branch_id=branch.branch_id,
                    hypothesis=branch.hypothesis,
                    assumptions=branch.assumptions,
                    applicable_provisions=applicable_provisions,
                    findings=branch.findings,
                    evidence_ids=branch.evidence_ids,
                    needed_clarifications=branch.clarification_needed,
                )
            )
        return scenarios

    def build_conflict_reports(
        self,
        package: AggregatedEvidencePackage,
    ) -> List[ConflictReportItem]:
        """Convert cross-source conflict records into transparent report items."""
        conflicts: List[ConflictReportItem] = []
        ev_map: Dict[str, EvidenceRecord] = {
            ev.evidence_id: ev for ev in (package.verified_evidence + package.unresolved_evidence + package.rejected_evidence)
        }

        for rec in package.conflict_records:
            citations: List[str] = []
            ev_a = ev_map.get(rec.evidence_id_a)
            ev_b = ev_map.get(rec.evidence_id_b)

            if ev_a and ev_a.citation_text:
                citations.append(ev_a.citation_text)
            if ev_b and ev_b.citation_text:
                citations.append(ev_b.citation_text)

            conflicts.append(
                ConflictReportItem(
                    conflict_id=rec.conflict_id,
                    conflict_type=rec.conflict_type,
                    severity=rec.status,
                    provision_ref=rec.provision_ref,
                    description=rec.description,
                    source_a_summary=rec.source_a_summary,
                    source_b_summary=rec.source_b_summary,
                    citations=citations,
                    human_review_guidance=rec.recommended_review,
                )
            )
        return conflicts

    def build_temporal_uncertainties(
        self,
        package: AggregatedEvidencePackage,
        evaluation_date: date,
    ) -> List[TemporalUncertaintyItem]:
        """Extract all statutory provisions with UNKNOWN or INACTIVE status."""
        items: List[TemporalUncertaintyItem] = []
        seen_provisions: Set[str] = set()

        # 1. From package.temporal_uncertainty_records
        for tur in package.temporal_uncertainty_records:
            prov = tur.get("provision_ref") or tur.get("legal_provision") or "Unknown Provision"
            doc_id = tur.get("document_id") or "Unknown Document"
            key = f"{doc_id}:{prov}"
            if key in seen_provisions:
                continue
            seen_provisions.add(key)

            items.append(
                TemporalUncertaintyItem(
                    provision_ref=prov,
                    document_id=doc_id,
                    temporal_status=EvidenceTemporalStatus.UNKNOWN,
                    explanation=tur.get("reason", f"Temporal commencement/in-force status is UNKNOWN as of {evaluation_date}."),
                    valid_from=tur.get("valid_from"),
                    valid_to=tur.get("valid_to"),
                )
            )

        # 2. From verified and unresolved evidence records with INACTIVE or UNKNOWN status
        for ev in (package.verified_evidence + package.unresolved_evidence):
            if ev.temporal_status in (EvidenceTemporalStatus.UNKNOWN, EvidenceTemporalStatus.INACTIVE):
                prov = ev.legal_provision or ev.section or "General Provisions"
                doc_id = ev.source_document_id or "Unknown Document"
                key = f"{doc_id}:{prov}"
                if key in seen_provisions:
                    continue
                seen_provisions.add(key)

                status_label = "INACTIVE (Repealed/Superseded)" if ev.temporal_status == EvidenceTemporalStatus.INACTIVE else "UNKNOWN"
                expl = (
                    f"Provision is {status_label} as of evaluation date {evaluation_date}."
                    if ev.temporal_status == EvidenceTemporalStatus.INACTIVE
                    else f"Commencement / notification date is unindexed in corpus; temporal status is UNKNOWN as of {evaluation_date}."
                )

                items.append(
                    TemporalUncertaintyItem(
                        provision_ref=prov,
                        document_id=doc_id,
                        temporal_status=ev.temporal_status,
                        explanation=expl,
                        valid_from=ev.valid_from,
                        valid_to=ev.valid_to,
                    )
                )

        return items

    def collate_missing_information(
        self,
        package: AggregatedEvidencePackage,
    ) -> List[str]:
        """Collate missing information inputs required to resolve conditional findings."""
        missing = list(package.missing_evidence_requirements)
        for branch in package.conditional_branches:
            if branch.clarification_needed and branch.clarification_needed not in missing:
                missing.append(branch.clarification_needed)
        return missing

