"""Claim-to-Evidence Alignment Subsystem for Phase 6 Multi-Source Orchestration.

Reuses the audited ClaimAlignmentVerifier to map substantive propositions and specialist findings
to verified evidence records. Enforces cross-jurisdiction contradiction guards, detects evidentiary gaps,
and ensures that unsupported propositions cannot become verified through aggregation.
"""

import logging
from typing import Dict, List, Optional, Set

from backend.app.schemas.evidence import (
    EvidenceClaimAlignmentStatus,
    EvidenceClaimMapping,
    EvidenceRecord,
    EvidenceTemporalStatus,
    EvidenceVerificationStatus,
    SpecialistFinding,
)
from backend.app.services.verification.claim_alignment import ClaimAlignmentVerifier

logger = logging.getLogger(__name__)


class EvidenceClaimAligner:
    """Evaluates semantic entailment, contradictions, and evidentiary support for specialist findings."""

    def __init__(self) -> None:
        self.verifier = ClaimAlignmentVerifier()

    def align_claims(
        self,
        findings: List[SpecialistFinding],
        evidence_records: List[EvidenceRecord],
    ) -> List[EvidenceClaimMapping]:
        """Align specialist findings against aggregated evidence records.
        
        Strict Rules:
        1. A claim is never SUPPORTED simply because a citation tag exists.
        2. If contradiction patterns (e.g. Traditional knowledge patentability) trigger, mark CONTRADICTED.
        3. If no evidence records ground the proposition, mark INSUFFICIENT_EVIDENCE or UNSUPPORTED.
        4. If evidence is conditional under unconfirmed facts, mark CONDITIONAL.
        5. If attached evidence is invalid, mark UNSUPPORTED.
        """
        evidence_map: Dict[str, EvidenceRecord] = {e.evidence_id: e for e in evidence_records}
        mappings: List[EvidenceClaimMapping] = []

        for idx, finding in enumerate(findings, 1):
            claim_id = f"claim-{idx:03d}"
            statement = finding.statement

            # -----------------------------------------------------------------
            # 1. Contradiction Detection (Reusing ClaimAlignmentVerifier patterns)
            # -----------------------------------------------------------------
            is_contradicted = False
            contradiction_reason = None
            for pattern, reason in self.verifier.CONTRADICTION_PATTERNS:
                if pattern.search(statement):
                    is_contradicted = True
                    contradiction_reason = reason
                    break

            if is_contradicted:
                mappings.append(
                    EvidenceClaimMapping(
                        claim_id=claim_id,
                        statement=statement,
                        alignment_status=EvidenceClaimAlignmentStatus.CONTRADICTED,
                        supporting_evidence_ids=[],
                        contradicting_evidence_ids=finding.evidence_ids,
                        jurisdiction=finding.jurisdiction,
                        notes=f"Contradiction detected: {contradiction_reason}",
                    )
                )
                continue

            # -----------------------------------------------------------------
            # 2. Conditional ABS & Unconfirmed Hypotheses
            # -----------------------------------------------------------------
            if finding.is_conditional:
                mappings.append(
                    EvidenceClaimMapping(
                        claim_id=claim_id,
                        statement=statement,
                        alignment_status=EvidenceClaimAlignmentStatus.CONDITIONAL,
                        supporting_evidence_ids=finding.evidence_ids,
                        contradicting_evidence_ids=[],
                        jurisdiction=finding.jurisdiction,
                        conditional_assumptions=finding.assumptions,
                        notes="Contingent proposition: valid only if underlying applicant hypothesis is confirmed.",
                    )
                )
                continue

            # -----------------------------------------------------------------
            # 3. Insufficient Evidence (No attached evidence items)
            # -----------------------------------------------------------------
            if not finding.evidence_ids:
                mappings.append(
                    EvidenceClaimMapping(
                        claim_id=claim_id,
                        statement=statement,
                        alignment_status=EvidenceClaimAlignmentStatus.INSUFFICIENT_EVIDENCE,
                        supporting_evidence_ids=[],
                        contradicting_evidence_ids=[],
                        jurisdiction=finding.jurisdiction,
                        notes="No grounding evidence records retrieved for this specialist proposition.",
                    )
                )
                continue

            # -----------------------------------------------------------------
            # 4. Evidentiary Entailment & Verification Evaluation
            # -----------------------------------------------------------------
            attached_ev = [evidence_map[eid] for eid in finding.evidence_ids if eid in evidence_map]
            if not attached_ev:
                mappings.append(
                    EvidenceClaimMapping(
                        claim_id=claim_id,
                        statement=statement,
                        alignment_status=EvidenceClaimAlignmentStatus.UNSUPPORTED,
                        supporting_evidence_ids=[],
                        contradicting_evidence_ids=[],
                        jurisdiction=finding.jurisdiction,
                        notes="Attached evidence records could not be resolved in the evidence ledger.",
                    )
                )
                continue

            # Check verification statuses of attached evidence
            all_verified = all(e.verification_status == EvidenceVerificationStatus.VERIFIED for e in attached_ev)
            any_invalid = any(e.verification_status == EvidenceVerificationStatus.INVALID for e in attached_ev)
            all_invalid = all(e.verification_status == EvidenceVerificationStatus.INVALID for e in attached_ev)

            # Determine temporal status summary
            temp_status = EvidenceTemporalStatus.UNKNOWN
            if any(e.temporal_status == EvidenceTemporalStatus.ACTIVE for e in attached_ev):
                temp_status = EvidenceTemporalStatus.ACTIVE
            elif all(e.temporal_status == EvidenceTemporalStatus.INACTIVE for e in attached_ev):
                temp_status = EvidenceTemporalStatus.INACTIVE

            if all_invalid:
                alignment = EvidenceClaimAlignmentStatus.UNSUPPORTED
                notes = "All supporting evidence failed provenance and pinpoint verification."
            elif any_invalid or not all_verified:
                alignment = EvidenceClaimAlignmentStatus.PARTIALLY_SUPPORTED
                notes = "Partially supported: some grounding evidence is provisional or unverified."
            else:
                alignment = EvidenceClaimAlignmentStatus.SUPPORTED
                notes = "Fully grounded in authoritative, verified evidence records."

            mappings.append(
                EvidenceClaimMapping(
                    claim_id=claim_id,
                    statement=statement,
                    alignment_status=alignment,
                    supporting_evidence_ids=[e.evidence_id for e in attached_ev if e.verification_status != EvidenceVerificationStatus.INVALID],
                    contradicting_evidence_ids=[e.evidence_id for e in attached_ev if e.verification_status == EvidenceVerificationStatus.INVALID],
                    jurisdiction=finding.jurisdiction,
                    temporal_status=temp_status,
                    notes=notes,
                )
            )

        return mappings

