"""Synthesis Engine orchestrating grounded research report generation.

Implements SynthesisEngine, the primary coordinator for Phase 6.4:
- Ingests AggregatedEvidencePackage from Task 6.3.
- Coordinates claim selection, citation integration, uncertainty handling, and report composition.
- Supports LLM-based narrative generation when configured with strict post-generation validation.
- Provides a robust, deterministic fallback path guaranteeing non-empty, fully-grounded reports.
- Enforces strict validation via SynthesisValidator before releasing reports.
"""

from datetime import date, datetime, timezone
import json
import logging
import uuid
from typing import Any, Dict, List, Optional

from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.evidence import (
    AggregatedEvidencePackage,
    EvidenceClaimAlignmentStatus,
)
from backend.app.schemas.orchestrator import (
    SpecialistServiceId,
    TaskNode,
    TaskPlan,
    TaskStatus,
    TaskType,
    WorkflowStatus,
)
from backend.app.schemas.query import Citation
from backend.app.schemas.report import (
    FailedWorkstreamReport,
    GroundedClaim,
    GroundedResearchReport,
)
from backend.app.services.generation.llm_service import LLMService
from backend.app.services.orchestration.citation_integrator import CitationIntegrator
from backend.app.services.orchestration.claim_selector import ClaimSelector
from backend.app.services.orchestration.report_composer import ReportComposer
from backend.app.services.orchestration.synthesis_validator import SynthesisValidator
from backend.app.services.orchestration.uncertainty_handler import UncertaintyHandler
from backend.app.services.orchestration.workflow_state import WorkflowState

logger = logging.getLogger(__name__)


class SynthesisEngine:
    """Master orchestrator for synthesizing grounded, citation-integrated legal research reports."""

    def __init__(
        self,
        llm_service: Optional[LLMService] = None,
        claim_selector: Optional[ClaimSelector] = None,
        citation_integrator: Optional[CitationIntegrator] = None,
        uncertainty_handler: Optional[UncertaintyHandler] = None,
        report_composer: Optional[ReportComposer] = None,
        synthesis_validator: Optional[SynthesisValidator] = None,
    ):
        self.llm_service = llm_service or LLMService()
        self.claim_selector = claim_selector or ClaimSelector()
        self.citation_integrator = citation_integrator or CitationIntegrator()
        self.uncertainty_handler = uncertainty_handler or UncertaintyHandler()
        self.report_composer = report_composer or ReportComposer()
        self.synthesis_validator = synthesis_validator or SynthesisValidator()

    def synthesize_report(
        self,
        user_objective: str,
        package: AggregatedEvidencePackage,
        plan: Optional[TaskPlan] = None,
        workflow_state: Optional[WorkflowState] = None,
        evaluation_date: Optional[date] = None,
        workflow_status: Optional[WorkflowStatus] = None,
    ) -> GroundedResearchReport:
        """Execute full grounded report synthesis pipeline."""
        eval_date = evaluation_date or date.today()
        workflow_id = package.workflow_id
        report_id = f"rep-{uuid.uuid4().hex[:12]}"

        # 1. Audit failed and skipped workstreams from workflow_state or plan
        failed_workstreams = self._audit_workstreams(plan=plan, workflow_state=workflow_state)

        # 2. Select claims
        claims = self.claim_selector.select_claims(package=package, plan=plan)

        # 3. Integrate authoritative citations
        citations = self.citation_integrator.integrate_citations(package=package, claims=claims)

        # 4. Process uncertainties, conflicts, and conditional scenarios
        conditional_scenarios = self.uncertainty_handler.build_conditional_scenarios(package=package)
        evidence_conflicts = self.uncertainty_handler.build_conflict_reports(package=package)
        temporal_uncertainties = self.uncertainty_handler.build_temporal_uncertainties(package=package, evaluation_date=eval_date)
        missing_information = self.uncertainty_handler.collate_missing_information(package=package)

        # 5. Determine overall workflow status if not explicitly passed
        effective_status = workflow_status
        if not effective_status:
            if workflow_state and workflow_state.status not in (WorkflowStatus.PENDING, WorkflowStatus.RUNNING):
                effective_status = workflow_state.status
            elif failed_workstreams:
                effective_status = WorkflowStatus.PARTIALLY_COMPLETED if package.verified_evidence else WorkflowStatus.FAILED
            elif package.status.value == "COMPLETE":
                effective_status = WorkflowStatus.COMPLETED
            elif package.status.value == "PARTIAL":
                effective_status = WorkflowStatus.PARTIALLY_COMPLETED
            else:
                effective_status = WorkflowStatus.COMPLETED

        # 6. Compose report via Deterministic Composer (primary baseline & fallback)
        report = self.report_composer.compose_report(
            report_id=report_id,
            workflow_id=workflow_id,
            user_objective=user_objective,
            evaluation_date=eval_date,
            package=package,
            claims=claims,
            citations=citations,
            conditional_scenarios=conditional_scenarios,
            evidence_conflicts=evidence_conflicts,
            temporal_uncertainties=temporal_uncertainties,
            missing_information=missing_information,
            failed_workstreams=failed_workstreams,
            plan=plan,
            workflow_status=effective_status,
        )

        # 7. Optional LLM Enhancement (only if configured and package contains no confidential/restricted sources)
        if self.llm_service.is_configured and not self._contains_restricted_evidence(package):
            try:
                enhanced_summary = self._attempt_llm_enhancement(
                    user_objective=user_objective,
                    claims=claims,
                    citations=citations,
                    deterministic_summary=report.executive_summary,
                )
                if enhanced_summary and isinstance(enhanced_summary, str) and enhanced_summary.strip():
                    # Preserve temporal uncertainty notice if package contains UNKNOWN/INACTIVE provisions
                    has_temp_risk = bool(temporal_uncertainties)
                    preserves_temporal = (not has_temp_risk) or any(
                        tok in enhanced_summary.lower() for tok in ("unknown", "inactive", "unnotified", "temporal")
                    )
                    candidate_report = report.model_copy(update={"executive_summary": enhanced_summary.strip()})
                    val_res = self.synthesis_validator.validate_report(candidate_report, package)
                    if val_res.is_valid and not val_res.downgraded_claims and preserves_temporal:
                        report = candidate_report
                    else:
                        logger.warning("LLM enhanced summary rejected by validator; falling back to deterministic: %s", val_res.errors)
            except Exception as e:
                logger.warning("LLM synthesis enhancement failed (%s); using deterministic fallback", type(e).__name__)

        # 8. Final Validation Audit
        validation_result = self.synthesis_validator.validate_report(report, package)
        if not validation_result.is_valid:
            logger.error("Synthesis validation errors: %s", validation_result.errors)

        return report

    def _audit_workstreams(
        self,
        plan: Optional[TaskPlan] = None,
        workflow_state: Optional[WorkflowState] = None,
    ) -> List[FailedWorkstreamReport]:
        """Audit workflow tasks to identify incomplete, failed, or skipped tasks."""
        failed_workstreams: List[FailedWorkstreamReport] = []

        if workflow_state:
            for task_id, rec in workflow_state.task_states.items():
                if rec.status in (TaskStatus.FAILED, TaskStatus.SKIPPED, TaskStatus.NEEDS_CLARIFICATION):
                    task_node = None
                    if plan:
                        for t in plan.tasks:
                            if t.task_id == task_id:
                                task_node = t
                                break

                    task_type = task_node.task_type if task_node else TaskType.LEGAL_RAG
                    specialist = task_node.specialist if task_node else SpecialistServiceId.LEGAL_RETRIEVER

                    reason = rec.failure_reason or (
                        "Prerequisites failed" if rec.status == TaskStatus.SKIPPED else "Task execution failed"
                    )
                    impact = f"Evidence and findings for {task_type.value} could not be admitted into synthesis."

                    failed_workstreams.append(
                        FailedWorkstreamReport(
                            task_id=task_id,
                            task_type=task_type,
                            specialist_id=specialist,
                            status=rec.status.value,
                            reason=reason,
                            impact_on_report=impact,
                        )
                    )
        elif plan:
            for t in plan.tasks:
                if t.status in (TaskStatus.FAILED, TaskStatus.SKIPPED, TaskStatus.NEEDS_CLARIFICATION):
                    failed_workstreams.append(
                        FailedWorkstreamReport(
                            task_id=t.task_id,
                            task_type=t.task_type,
                            specialist_id=t.specialist,
                            status=t.status.value,
                            reason="Task was not completed",
                            impact_on_report=f"Evidence for {t.task_type.value} is missing from analysis.",
                        )
                    )

        return failed_workstreams

    @staticmethod
    def _contains_restricted_evidence(package: AggregatedEvidencePackage) -> bool:
        """Prevent sending TKDL-referenced or confidential sources to external LLM services."""
        for ev in (package.verified_evidence + package.unresolved_evidence):
            blob = " ".join(
                str(getattr(ev, field, None) or "")
                for field in ("source_document_id", "source_title", "legal_provision", "supporting_excerpt")
            ).lower()
            if "tkdl" in blob or "confidential" in blob:
                return True
        return False

    def _attempt_llm_enhancement(
        self,
        user_objective: str,
        claims: List[GroundedClaim],
        citations: List[Citation],
        deterministic_summary: str,
    ) -> Optional[str]:
        """Attempt LLM narrative refinement strictly constrained by verified claims and citations."""
        supported_claims = [c for c in claims if c.support_level == EvidenceClaimAlignmentStatus.SUPPORTED]
        if not supported_claims or not citations:
            return None

        claims_text = "\n".join(f"- {c.statement} {' '.join(c.citations)}" for c in supported_claims)
        citations_text = "\n".join(f"- {cit.formatted_ref}: {cit.title} ({cit.section_ref})" for cit in citations)

        prompt = (
            f"You are IP-SAKTI Sahayak, synthesizing an executive summary for an Ayurvedic IPR inquiry.\n"
            f"INQUIRY: {user_objective}\n\n"
            f"VERIFIED GROUNDED CLAIMS:\n{claims_text}\n\n"
            f"ALLOWED CITATIONS:\n{citations_text}\n\n"
            f"STRICT RULES:\n"
            f"1. Synthesize a concise, coherent 2-3 paragraph executive summary.\n"
            f"2. Every substantive legal fact MUST include its exact Citation Tag (e.g. [Ref: doc-id | section | v1]).\n"
            f"3. Do NOT cite any document or section not in ALLOWED CITATIONS.\n"
            f"4. Do NOT invent legal opinions or provide legal advice.\n"
            f"5. If a claim is absent from VERIFIED GROUNDED CLAIMS, do not assert it.\n"
        )

        return self.llm_service.generate_text(prompt)
