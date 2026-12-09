"""Deterministic report composition and Markdown narrative synthesis.

Implements ReportComposer, responsible for:
- Deterministic, hallucination-free report narrative generation from verified claims and evidence.
- Operating as an authoritative standalone generator and a robust fallback if LLM synthesis is unavailable.
- Generating structured sections: Executive Summary, Product Classification, Regulatory Compliance,
  IPR & Section 3(p), Biological Diversity ABS, Classical Formulations, Prior Art, and International Treaties.
- Enforcing that omitted domains are represented as None rather than invented boilerplate.
- Accurately reporting failed workstreams and missing information.
"""

from datetime import date
from typing import Any, Dict, List, Optional
from backend.app.core.constants import JurisdictionMode, LEGAL_DISCLAIMER
from backend.app.schemas.evidence import (
    AggregatedEvidencePackage,
    EvidenceClaimAlignmentStatus,
    EvidenceRecord,
    SpecialistFinding,
)
from backend.app.schemas.orchestrator import TaskNode, TaskPlan, TaskStatus, TaskType, WorkflowStatus
from backend.app.schemas.query import Citation
from backend.app.schemas.report import (
    ConditionalScenarioReport,
    ConflictReportItem,
    FailedWorkstreamReport,
    GroundedClaim,
    GroundedResearchReport,
    TemporalUncertaintyItem,
)


class ReportComposer:
    """Composes structured, citation-integrated research reports deterministically."""

    def __init__(self):
        pass

    def compose_report(
        self,
        report_id: str,
        workflow_id: str,
        user_objective: str,
        evaluation_date: date,
        package: AggregatedEvidencePackage,
        claims: List[GroundedClaim],
        citations: List[Citation],
        conditional_scenarios: List[ConditionalScenarioReport],
        evidence_conflicts: List[ConflictReportItem],
        temporal_uncertainties: List[TemporalUncertaintyItem],
        missing_information: List[str],
        failed_workstreams: List[FailedWorkstreamReport],
        plan: Optional[TaskPlan] = None,
        workflow_status: Optional[WorkflowStatus] = None,
    ) -> GroundedResearchReport:
        """Deterministically compose the full GroundedResearchReport."""
        jurisdiction = plan.jurisdiction if plan else JurisdictionMode.INDIA
        overall_status = workflow_status or self._derive_overall_status(package, failed_workstreams)

        # Group claims by domain
        domain_claims: Dict[str, List[GroundedClaim]] = {}
        for c in claims:
            domain_claims.setdefault(c.domain, []).append(c)

        # 1. Executive Summary
        executive_summary = self._compose_executive_summary(
            user_objective=user_objective,
            jurisdiction=jurisdiction,
            overall_status=overall_status,
            claims=claims,
            citations=citations,
            conditional_scenarios=conditional_scenarios,
            failed_workstreams=failed_workstreams,
        )

        # 2. Scope & Assumptions
        scope_and_assumptions = self._compose_scope_and_assumptions(
            jurisdiction=jurisdiction,
            conditional_scenarios=conditional_scenarios,
            plan=plan,
        )

        # 3. Domain Specific Sections (None if not relevant to workflow)
        product_classification = self._extract_classification_data(package, domain_claims.get("CLASSIFICATION", []))
        regulatory_findings = self._compose_regulatory_section(domain_claims.get("CLASSIFICATION", []))
        ip_findings = self._compose_ip_section(domain_claims.get("STATUTORY_LEGAL", []))
        abs_findings = self._compose_abs_section(domain_claims.get("BIODIVERSITY_ABS", []), conditional_scenarios)
        classical_findings = self._compose_classical_section(domain_claims.get("CLASSICAL_FORMULATION", []))
        prior_art_findings = self._compose_prior_art_section(domain_claims.get("PRIOR_ART", []))
        international_context = self._compose_international_section(
            domain_claims.get("INTERNATIONAL_TREATY", []) + domain_claims.get("COMPARATIVE_LAW", []),
            jurisdiction,
        )

        # 4. Unsupported Questions
        unsupported_questions = self._extract_unsupported_questions(claims, package)

        # 5. Recommendations
        recommended_research_steps = self._compose_recommendations(
            claims=claims,
            product_classification=product_classification,
            conditional_scenarios=conditional_scenarios,
            failed_workstreams=failed_workstreams,
        )

        # 6. Limitations
        limitations = [
            "Research-assistance output only; does not constitute formal legal counsel or regulatory certification.",
            "Prior-art similarity indicators reflect curated corpus comparisons and are not exhaustive patent clearance searches.",
            "Temporal validity evaluated as of specified evaluation date; subsequent gazette notifications may alter applicability.",
        ]
        if failed_workstreams:
            limitations.append(f"{len(failed_workstreams)} specialist workstream(s) did not complete, resulting in partial domain coverage.")

        return GroundedResearchReport(
            report_id=report_id,
            workflow_id=workflow_id,
            evaluation_date=evaluation_date,
            user_objective=user_objective,
            overall_status=overall_status,
            jurisdiction=jurisdiction,
            executive_summary=executive_summary,
            scope_and_assumptions=scope_and_assumptions,
            product_classification=product_classification,
            regulatory_findings=regulatory_findings,
            intellectual_property_findings=ip_findings,
            abs_findings=abs_findings,
            classical_formulation_findings=classical_findings,
            prior_art_findings=prior_art_findings,
            international_context=international_context,
            conditional_scenarios=conditional_scenarios,
            evidence_conflicts=evidence_conflicts,
            temporal_uncertainties=temporal_uncertainties,
            unsupported_questions=unsupported_questions,
            missing_information=missing_information,
            failed_workstreams=failed_workstreams,
            recommended_research_steps=recommended_research_steps,
            claim_evidence_index=claims,
            citations=citations,
            limitations=limitations,
            legal_disclaimer=LEGAL_DISCLAIMER,
        )

    # -------------------------------------------------------------------------
    # Internal Section Composers
    # -------------------------------------------------------------------------

    def _derive_overall_status(
        self,
        package: AggregatedEvidencePackage,
        failed_workstreams: List[FailedWorkstreamReport],
    ) -> WorkflowStatus:
        if failed_workstreams:
            if package.verified_evidence:
                return WorkflowStatus.PARTIALLY_COMPLETED
            return WorkflowStatus.FAILED
        if package.status.value == "COMPLETE":
            return WorkflowStatus.COMPLETED
        if package.status.value == "PARTIAL":
            return WorkflowStatus.PARTIALLY_COMPLETED
        return WorkflowStatus.COMPLETED

    def _compose_executive_summary(
        self,
        user_objective: str,
        jurisdiction: JurisdictionMode,
        overall_status: WorkflowStatus,
        claims: List[GroundedClaim],
        citations: List[Citation],
        conditional_scenarios: List[ConditionalScenarioReport],
        failed_workstreams: List[FailedWorkstreamReport],
    ) -> str:
        lines = [
            f"### Research Synthesis: {user_objective}",
            f"**Jurisdiction Mode:** {jurisdiction.value} | **Execution Status:** {overall_status.value}",
            "",
        ]

        # Key findings summary
        supported_claims = [c for c in claims if c.support_level == EvidenceClaimAlignmentStatus.SUPPORTED and not c.is_recommendation]
        if supported_claims:
            lines.append("**Key Grounded Findings:**")
            for c in supported_claims[:4]:
                cite_str = f" {' '.join(c.citations)}" if c.citations else ""
                lines.append(f"- {c.statement}{cite_str}")
            lines.append("")
        elif overall_status in (WorkflowStatus.PARTIALLY_COMPLETED, WorkflowStatus.FAILED):
            lines.append("**Execution Notice:** Multi-source research was partially completed with missing or inconclusive statutory evidence.")
            lines.append("")

        # Conditional notice
        if conditional_scenarios:
            lines.append("**Conditional Evaluation Notice:** Assessment contains bifurcated pathways contingent on unconfirmed applicant facts.")
            lines.append("")

        # Failed workstream notice
        if failed_workstreams:
            lines.append(f"**Workstream Alert:** {len(failed_workstreams)} workstream(s) encountered execution interruptions and could not be verified.")
            lines.append("")

        return "\n".join(lines).strip()

    def _compose_scope_and_assumptions(
        self,
        jurisdiction: JurisdictionMode,
        conditional_scenarios: List[ConditionalScenarioReport],
        plan: Optional[TaskPlan] = None,
    ) -> List[str]:
        items = [
            f"Inquiry governed strictly under sovereign jurisdiction: {jurisdiction.value}.",
            "All statutory analyses evaluated against enacted provisions in the authoritative curated corpus.",
        ]
        if conditional_scenarios:
            items.append("Applicant legal status and nationality are unconfirmed by user; conditional branching applied.")
        if plan and getattr(plan, "assumed_facts", None):
            for k, v in plan.assumed_facts.items():
                items.append(f"Assumed parameter: {k} = {v}")
        return items

    def _extract_classification_data(
        self,
        package: AggregatedEvidencePackage,
        claims: List[GroundedClaim],
    ) -> Optional[Dict[str, Any]]:
        # Look for classification finding
        for f in package.findings:
            if f.task_type == TaskType.PRODUCT_CLASSIFICATION:
                category = f.assumptions.get("category", "proprietary_ayurvedic_medicine")
                return {
                    "primary_category": category,
                    "statutory_basis": "Drugs and Cosmetics Act, 1940 & Rules 1945",
                    "statement": f.statement,
                }
        if claims:
            return {
                "primary_category": "evaluated_formulation",
                "statement": claims[0].statement,
            }
        return None

    def _compose_regulatory_section(self, claims: List[GroundedClaim]) -> Optional[str]:
        if not claims:
            return None
        lines = ["#### Regulatory & Manufacturing Compliance Guidance"]
        for c in claims:
            cite_str = f" {' '.join(c.citations)}" if c.citations else ""
            lines.append(f"- {c.statement}{cite_str}")
        return "\n".join(lines)

    def _compose_ip_section(self, claims: List[GroundedClaim]) -> Optional[str]:
        if not claims:
            return None
        lines = ["#### Intellectual Property & Patentability Analysis"]
        for c in claims:
            cite_str = f" {' '.join(c.citations)}" if c.citations else ""
            lines.append(f"- {c.statement}{cite_str}")
        return "\n".join(lines)

    def _compose_abs_section(
        self,
        claims: List[GroundedClaim],
        conditional_scenarios: List[ConditionalScenarioReport],
    ) -> Optional[str]:
        if not claims and not conditional_scenarios:
            return None
        lines = ["#### Biological Diversity Access & Benefit Sharing (ABS) Assessment"]
        for c in claims:
            cite_str = f" {' '.join(c.citations)}" if c.citations else ""
            lines.append(f"- {c.statement}{cite_str}")

        if conditional_scenarios:
            lines.append("")
            lines.append("##### Conditional ABS Pathways:")
            for s in conditional_scenarios:
                lines.append(f"- **Pathway '{s.branch_id}'** ({s.hypothesis}):")
                for f in s.findings:
                    lines.append(f"  * {f}")
                if s.needed_clarifications:
                    lines.append(f"  * *Action required:* {s.needed_clarifications}")
        return "\n".join(lines)

    def _compose_classical_section(self, claims: List[GroundedClaim]) -> Optional[str]:
        if not claims:
            return None
        lines = ["#### Classical Ayurvedic Formulation Research"]
        for c in claims:
            cite_str = f" {' '.join(c.citations)}" if c.citations else ""
            lines.append(f"- {c.statement}{cite_str}")
        return "\n".join(lines)

    def _compose_prior_art_section(self, claims: List[GroundedClaim]) -> Optional[str]:
        if not claims:
            return None
        lines = ["#### Patent Prior Art & Novelty Guidance"]
        for c in claims:
            cite_str = f" {' '.join(c.citations)}" if c.citations else ""
            lines.append(f"- {c.statement}{cite_str}")
        lines.append("")
        lines.append("*Notice: Prior art similarity leads are indicators based on curated corpus records and do not constitute an exhaustive novelty search.*")
        return "\n".join(lines)

    def _compose_international_section(
        self,
        claims: List[GroundedClaim],
        jurisdiction: JurisdictionMode,
    ) -> Optional[str]:
        if not claims and jurisdiction != JurisdictionMode.COMPARATIVE:
            return None
        lines = ["#### International Treaty Frameworks & Cross-Jurisdictional Context"]
        if claims:
            for c in claims:
                cite_str = f" {' '.join(c.citations)}" if c.citations else ""
                lines.append(f"- {c.statement}{cite_str}")
        else:
            lines.append("No international treaty evidence retrieved for this inquiry.")

        if jurisdiction == JurisdictionMode.COMPARATIVE:
            lines.append("")
            lines.append("##### Jurisdictional Boundary Separation:")
            lines.append("- Indian domestic statutory compliance (e.g. NBA approvals, CGPDTM patent prosecution) is governed by national legislation.")
            lines.append("- International treaties (CBD, Nagoya Protocol, TRIPS, WIPO GRATK) provide multilateral standards and cross-border principles.")
        return "\n".join(lines)

    def _extract_unsupported_questions(
        self,
        claims: List[GroundedClaim],
        package: AggregatedEvidencePackage,
    ) -> List[str]:
        unsupported = []
        for c in claims:
            if c.support_level in (EvidenceClaimAlignmentStatus.INSUFFICIENT_EVIDENCE, EvidenceClaimAlignmentStatus.UNSUPPORTED):
                unsupported.append(c.statement)
        for missing in package.missing_evidence_requirements:
            if missing not in unsupported:
                unsupported.append(missing)
        return unsupported

    def _compose_recommendations(
        self,
        claims: List[GroundedClaim],
        product_classification: Optional[Dict[str, Any]],
        conditional_scenarios: List[ConditionalScenarioReport],
        failed_workstreams: List[FailedWorkstreamReport],
    ) -> List[str]:
        recs = []
        for c in claims:
            if c.is_recommendation:
                recs.append(c.statement)

        if product_classification:
            recs.append("Verify manufacturing license categories and schedule compliance with State Licensing Authority (SLA).")

        if conditional_scenarios:
            recs.append("Confirm applicant corporate nationality and raw material sourcing location to definitively determine NBA Form I vs Form II obligations.")

        if failed_workstreams:
            for fw in failed_workstreams:
                recs.append(f"Re-run or manually verify specialist workstream for {fw.task_type.value}: {fw.impact_on_report}")

        if not recs:
            recs.append("Consult qualified legal counsel and accredited patent agents before filing commercial applications.")
        return recs
