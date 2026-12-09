"""Claim selection and evidentiary entailment mapping for report synthesis.

Implements ClaimSelector, responsible for:
- Transforming specialist findings and claim mappings into typed GroundedClaim records.
- Enforcing that substantive legal/regulatory propositions must link to verified evidence.
- Preserving conditional assumptions, jurisdictions, and tri-state temporal statuses.
- Distinguishing verified statutory claims from procedural research recommendations.
"""

from typing import Dict, List, Optional, Set
from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.evidence import (
    AggregatedEvidencePackage,
    EvidenceClaimAlignmentStatus,
    EvidenceRecord,
    EvidenceTemporalStatus,
    EvidenceVerificationStatus,
    SpecialistFinding,
)
from backend.app.schemas.orchestrator import TaskPlan, TaskType
from backend.app.schemas.report import GroundedClaim


class ClaimSelector:
    """Selects, classifies, and maps substantive propositions to supporting/refuting evidence."""

    DOMAIN_MAP = {
        TaskType.PRODUCT_CLASSIFICATION: "CLASSIFICATION",
        TaskType.LEGAL_RAG: "STATUTORY_LEGAL",
        TaskType.ABS_ASSESSMENT: "BIODIVERSITY_ABS",
        TaskType.CLASSICAL_FORMULATION: "CLASSICAL_FORMULATION",
        TaskType.PRIOR_ART: "PRIOR_ART",
        TaskType.INTERNATIONAL_LEGAL_RESEARCH: "INTERNATIONAL_TREATY",
        TaskType.COMPARATIVE_RESEARCH: "COMPARATIVE_LAW",
        TaskType.BOTANICAL_DISAMBIGUATION: "BOTANICAL_TAXONOMY",
    }

    def __init__(self):
        pass

    def select_claims(
        self,
        package: AggregatedEvidencePackage,
        plan: Optional[TaskPlan] = None,
    ) -> List[GroundedClaim]:
        """Extract and validate all candidate claims from the aggregated evidence package."""
        claims: List[GroundedClaim] = []
        verified_evidence_map: Dict[str, EvidenceRecord] = {
            ev.evidence_id: ev for ev in package.verified_evidence
        }
        all_evidence_map: Dict[str, EvidenceRecord] = {
            ev.evidence_id: ev for ev in (package.verified_evidence + package.unresolved_evidence + package.rejected_evidence)
        }

        # Index existing claim mappings from Task 6.3 aligner if available
        mapping_by_statement: Dict[str, Any] = {
            m.statement.strip().lower(): m for m in package.claim_mappings
        }

        claim_counter = 1

        for finding in package.findings:
            claim_id = f"claim-{claim_counter:02d}"
            claim_counter += 1

            stmt_norm = finding.statement.strip().lower()
            mapping = mapping_by_statement.get(stmt_norm)

            # Determine supporting verified evidence
            valid_supporting_ids: List[str] = []
            citations: List[str] = []
            temporal_status = EvidenceTemporalStatus.UNKNOWN
            supporting_jurisdiction = finding.jurisdiction

            # Check evidence IDs attached to finding or mapping
            candidate_ev_ids = list(finding.evidence_ids)
            if mapping:
                for eid in mapping.supporting_evidence_ids:
                    if eid not in candidate_ev_ids:
                        candidate_ev_ids.append(eid)

            for eid in candidate_ev_ids:
                if eid in verified_evidence_map:
                    ev = verified_evidence_map[eid]
                    valid_supporting_ids.append(eid)
                    if ev.citation_text and ev.citation_text not in citations:
                        citations.append(ev.citation_text)
                    temporal_status = ev.temporal_status
                    if hasattr(ev.jurisdiction, "value"):
                        supporting_jurisdiction = JurisdictionMode(ev.jurisdiction.value)

            # Contradicting evidence
            contradicting_ids: List[str] = []
            if mapping:
                for eid in mapping.contradicting_evidence_ids:
                    if eid in all_evidence_map:
                        contradicting_ids.append(eid)

            # Evaluate alignment status
            support_level = EvidenceClaimAlignmentStatus.SUPPORTED
            if finding.is_conditional:
                support_level = EvidenceClaimAlignmentStatus.CONDITIONAL
            elif mapping and mapping.alignment_status == EvidenceClaimAlignmentStatus.CONTRADICTED:
                support_level = EvidenceClaimAlignmentStatus.CONTRADICTED
            elif mapping and mapping.alignment_status == EvidenceClaimAlignmentStatus.CONDITIONAL:
                support_level = EvidenceClaimAlignmentStatus.CONDITIONAL
            elif not valid_supporting_ids:
                support_level = EvidenceClaimAlignmentStatus.INSUFFICIENT_EVIDENCE
            elif contradicting_ids:
                support_level = EvidenceClaimAlignmentStatus.CONTRADICTED

            domain = self.DOMAIN_MAP.get(finding.task_type, "GENERAL")

            grounded_claim = GroundedClaim(
                claim_id=claim_id,
                statement=finding.statement,
                domain=domain,
                finding_id=finding.finding_id,
                support_level=support_level,
                supporting_evidence_ids=valid_supporting_ids,
                contradicting_evidence_ids=contradicting_ids,
                citations=citations,
                jurisdiction=supporting_jurisdiction,
                temporal_status=temporal_status,
                is_conditional=finding.is_conditional,
                conditional_assumptions=finding.assumptions,
                is_recommendation=False,
            )
            claims.append(grounded_claim)

        return claims

    def create_recommendation_claim(
        self,
        statement: str,
        domain: str = "RECOMMENDED_RESEARCH",
        claim_id: Optional[str] = None,
        jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
    ) -> GroundedClaim:
        """Create a procedural research recommendation claim (not asserted as a statutory fact)."""
        return GroundedClaim(
            claim_id=claim_id or "claim-rec",
            statement=statement,
            domain=domain,
            finding_id=None,
            support_level=EvidenceClaimAlignmentStatus.SUPPORTED,
            supporting_evidence_ids=[],
            contradicting_evidence_ids=[],
            citations=[],
            jurisdiction=jurisdiction,
            temporal_status=EvidenceTemporalStatus.ACTIVE,
            is_conditional=False,
            conditional_assumptions={},
            is_recommendation=True,
        )

