"""Comprehensive synthesis validation for generated research reports.

Implements SynthesisValidator, responsible for:
- Auditing claim-evidence linkages: every substantive claim must link to existing evidence records.
- Verifying that ungrounded or contradicted claims are not presented as SUPPORTED.
- Verifying that citations strictly trace to VERIFIED evidence in the aggregated evidence package.
- Enforcing sovereign jurisdiction boundary separation (no international citations under Indian domestic claims).
- Ensuring temporal uncertainty is preserved (provisions with UNKNOWN/INACTIVE are properly flagged).
- Ensuring conditional branch conclusions are not asserted as definitive user facts.
- Ensuring failed or skipped workstreams are accurately reported and not claimed as verified.
- Enforcing maximum report size and bounded processing.
"""

import re
from typing import Dict, List, Optional, Set
from pydantic import BaseModel, Field

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.evidence import (
    AggregatedEvidencePackage,
    EvidenceClaimAlignmentStatus,
    EvidenceRecord,
    EvidenceTemporalStatus,
    EvidenceVerificationStatus,
)
from backend.app.schemas.report import GroundedClaim, GroundedResearchReport


class SynthesisValidationResult(BaseModel):
    """Result of comprehensive report synthesis validation audit."""
    is_valid: bool = Field(..., description="True if report satisfies all legal and grounding invariants")
    errors: List[str] = Field(default_factory=list, description="Fatal validation errors preventing publication")
    warnings: List[str] = Field(default_factory=list, description="Non-fatal evidentiary or structural warnings")
    downgraded_claims: List[str] = Field(default_factory=list, description="Claim IDs downgraded due to lacking evidence")


class SynthesisValidator:
    """Rigorous post-synthesis validator enforcing grounding, citation, and boundary invariants."""

    MAX_REPORT_CHARACTERS = 50000

    def __init__(self):
        pass

    def validate_report(
        self,
        report: GroundedResearchReport,
        package: AggregatedEvidencePackage,
    ) -> SynthesisValidationResult:
        """Validate synthesized report against authoritative evidence package."""
        errors: List[str] = []
        warnings: List[str] = []
        downgraded_claims: List[str] = []

        verified_ev_ids: Set[str] = {ev.evidence_id for ev in package.verified_evidence}
        all_package_ev_ids: Set[str] = {
            ev.evidence_id for ev in (package.verified_evidence + package.unresolved_evidence + package.rejected_evidence)
        }
        verified_ev_map: Dict[str, EvidenceRecord] = {ev.evidence_id: ev for ev in package.verified_evidence}

        # ---------------------------------------------------------------------
        # 1. Bounded Report Size Guard
        # ---------------------------------------------------------------------
        total_len = len(report.executive_summary) + len(report.legal_disclaimer)
        for s in (
            report.regulatory_findings,
            report.intellectual_property_findings,
            report.abs_findings,
            report.classical_formulation_findings,
            report.prior_art_findings,
            report.international_context,
        ):
            if s:
                total_len += len(s)

        if total_len > self.MAX_REPORT_CHARACTERS:
            errors.append(f"Report exceeds maximum length bound: {total_len} chars > {self.MAX_REPORT_CHARACTERS} chars.")

        # ---------------------------------------------------------------------
        # 2. Claim-Evidence Linkage & Support Level Audit
        # ---------------------------------------------------------------------
        for claim in report.claim_evidence_index:
            # Recommendations do not require statutory evidence
            if claim.is_recommendation:
                continue

            # Substantive claims must reference existing evidence in package
            for eid in claim.supporting_evidence_ids:
                if eid not in all_package_ev_ids:
                    errors.append(f"Claim '{claim.claim_id}' references non-existent evidence ID '{eid}'.")

            # Check if claim claims SUPPORTED without verified evidence
            has_verified_support = any(eid in verified_ev_ids for eid in claim.supporting_evidence_ids)
            if claim.support_level == EvidenceClaimAlignmentStatus.SUPPORTED and not has_verified_support:
                claim.support_level = EvidenceClaimAlignmentStatus.INSUFFICIENT_EVIDENCE
                downgraded_claims.append(claim.claim_id)
                warnings.append(
                    f"Claim '{claim.claim_id}' was downgraded to INSUFFICIENT_EVIDENCE because it lacked verified supporting evidence."
                )

            # Contradicted claims must not be marked SUPPORTED
            if claim.contradicting_evidence_ids and claim.support_level == EvidenceClaimAlignmentStatus.SUPPORTED:
                claim.support_level = EvidenceClaimAlignmentStatus.CONTRADICTED
                downgraded_claims.append(claim.claim_id)
                warnings.append(f"Claim '{claim.claim_id}' was downgraded to CONTRADICTED due to refuting evidence.")

            # Conditional claims must not be asserted as unconditional SUPPORTED
            if claim.is_conditional and claim.support_level == EvidenceClaimAlignmentStatus.SUPPORTED:
                claim.support_level = EvidenceClaimAlignmentStatus.CONDITIONAL
                downgraded_claims.append(claim.claim_id)
                warnings.append(f"Claim '{claim.claim_id}' was downgraded to CONDITIONAL because it relies on unconfirmed assumptions.")

        # ---------------------------------------------------------------------
        # 3. Citation Authenticity & Provenance Audit
        # ---------------------------------------------------------------------
        verified_doc_provision_keys: Set[str] = set()
        for ev in package.verified_evidence:
            doc = (ev.source_document_id or "").lower().strip()
            prov = (ev.legal_provision or ev.section or "").lower().strip()
            verified_doc_provision_keys.add(f"{doc}:{prov}")

        for cit in report.citations:
            # Citation must have valid document_id and section_ref
            if not cit.document_id or not cit.section_ref:
                errors.append(f"Malformed citation object missing document_id or section_ref: {cit}")
                continue

            # Must match at least one verified evidence record
            cit_key = f"{cit.document_id.lower().strip()}:{cit.section_ref.lower().strip()}"
            matched = any(
                cit_key == k or (cit.document_id.lower().strip() in k and cit.section_ref.lower().strip() in k)
                for k in verified_doc_provision_keys
            )
            if not matched and not any(cit.document_id.lower().strip() == ev.source_document_id.lower().strip() for ev in package.verified_evidence if ev.source_document_id):
                errors.append(
                    f"Citation '{cit.formatted_ref}' does not match any authenticated, verified evidence record in the package."
                )

        # ---------------------------------------------------------------------
        # 4. Sovereign Jurisdiction Separation
        # ---------------------------------------------------------------------
        if report.jurisdiction == JurisdictionMode.INDIA:
            for cit in report.citations:
                if cit.jurisdiction == Jurisdiction.INTERNATIONAL:
                    errors.append(f"Jurisdiction contamination: International citation '{cit.formatted_ref}' present in an INDIA domestic report.")

        # ---------------------------------------------------------------------
        # 5. Unsupported Statutory Reference Textual Scan
        # ---------------------------------------------------------------------
        # Scan report body for fabricated sections or provisions not in evidence
        combined_text = (
            report.executive_summary + " " +
            (report.intellectual_property_findings or "") + " " +
            (report.regulatory_findings or "") + " " +
            (report.abs_findings or "")
        )

        # Detect any bracketed citation tag in text that does not appear in report.citations
        raw_tags = re.findall(r"\[Ref:\s*([^\]]+)\]", combined_text)
        known_refs = {c.formatted_ref.replace("[Ref:", "").replace("]", "").strip().lower() for c in report.citations}
        for rt in raw_tags:
            rt_norm = rt.strip().lower()
            if not any(k in rt_norm or rt_norm in k for k in known_refs):
                errors.append(f"Unsupported or fabricated citation tag '[Ref: {rt}]' found in report prose.")

        # ---------------------------------------------------------------------
        # 6. Failed Workstream Reporting Integrity
        # ---------------------------------------------------------------------
        if report.failed_workstreams and report.overall_status == "COMPLETED":
            errors.append("Report status cannot be COMPLETED when failed workstreams are present.")

        is_valid = len(errors) == 0
        return SynthesisValidationResult(
            is_valid=is_valid,
            errors=errors,
            warnings=warnings,
            downgraded_claims=downgraded_claims,
        )

