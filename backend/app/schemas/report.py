"""Canonical Pydantic Schemas for Phase 6 Grounded Research Report Synthesis.

Defines the structured research report, claim-evidence linkage models, conditional scenarios,
conflict reports, temporal uncertainty records, and failed workstream representations produced
by Task 6.4 in strict accordance with ADR-014, PHASE6_REQUIREMENTS.md, and PHASE6_API_CONTRACTS.md.
"""

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import Jurisdiction, JurisdictionMode, LEGAL_DISCLAIMER
from backend.app.schemas.evidence import (
    ConflictStatus,
    ConflictType,
    EvidenceClaimAlignmentStatus,
    EvidenceTemporalStatus,
    EvidenceVerificationStatus,
)
from backend.app.schemas.orchestrator import SpecialistServiceId, TaskType, WorkflowStatus
from backend.app.schemas.query import Citation


# =============================================================================
# Claim Governance & Traceability Models
# =============================================================================

class GroundedClaim(BaseModel):
    """Substantive proposition asserted in the report, strictly mapped to supporting evidence."""
    claim_id: str = Field(..., description="Unique deterministic claim identifier (e.g. 'claim-01')")
    statement: str = Field(..., description="Propositional assertion statement")
    domain: str = Field(default="GENERAL", description="Domain category (e.g. 'CLASSIFICATION', 'PATENTABILITY', 'ABS', 'PRIOR_ART')")
    finding_id: Optional[str] = Field(default=None, description="Originating specialist finding ID if applicable")
    support_level: EvidenceClaimAlignmentStatus = Field(
        default=EvidenceClaimAlignmentStatus.SUPPORTED,
        description="Evidentiary entailment status (SUPPORTED, PARTIALLY_SUPPORTED, UNSUPPORTED, CONTRADICTED, CONDITIONAL, INSUFFICIENT_EVIDENCE)"
    )
    supporting_evidence_ids: List[str] = Field(default_factory=list, description="IDs of verified evidence records confirming this claim")
    contradicting_evidence_ids: List[str] = Field(default_factory=list, description="IDs of verified evidence records refuting this claim")
    citations: List[str] = Field(default_factory=list, description="Formatted citation reference strings linked to this claim")
    jurisdiction: JurisdictionMode = Field(default=JurisdictionMode.INDIA, description="Sovereign jurisdiction partition")
    temporal_status: EvidenceTemporalStatus = Field(default=EvidenceTemporalStatus.UNKNOWN, description="Temporal validity state of supporting evidence")
    is_conditional: bool = Field(default=False, description="True if proposition relies on unconfirmed factual assumptions")
    conditional_assumptions: Dict[str, Any] = Field(default_factory=dict, description="Assumptions made if conditional")
    is_recommendation: bool = Field(default=False, description="True if research suggestion rather than statutory fact")


# =============================================================================
# Uncertainty, Conflict & Branching Models
# =============================================================================

class ConditionalScenarioReport(BaseModel):
    """Structured presentation of a bifurcated or conditional pathway under factual uncertainty."""
    branch_id: str = Field(..., description="Branch identifier (e.g. 'DOMESTIC_INDIAN', 'FOREIGN_ENTITY')")
    hypothesis: str = Field(..., description="Factual condition governing this scenario")
    assumptions: Dict[str, Any] = Field(default_factory=dict, description="Explicit assumptions made for this branch")
    applicable_provisions: List[str] = Field(default_factory=list, description="Statutory sections or forms applicable under this branch")
    findings: List[str] = Field(default_factory=list, description="Substantive findings contingent on this scenario")
    evidence_ids: List[str] = Field(default_factory=list, description="Evidence items supporting this scenario")
    needed_clarifications: Optional[str] = Field(default=None, description="Specific factual clarification required to confirm this pathway")


class ConflictReportItem(BaseModel):
    """Transparent presentation of an unresolved cross-source contradiction or divergence."""
    conflict_id: str = Field(..., description="Unique conflict identifier")
    conflict_type: ConflictType = Field(..., description="Category of detected divergence")
    severity: ConflictStatus = Field(default=ConflictStatus.UNRESOLVED_CONFLICT, description="Conflict severity status")
    provision_ref: Optional[str] = Field(default=None, description="Contested statutory provision or subject matter")
    description: str = Field(..., description="Objective explanation of the divergence")
    source_a_summary: str = Field(..., description="Position or text asserted by Source A")
    source_b_summary: str = Field(..., description="Position or text asserted by Source B")
    citations: List[str] = Field(default_factory=list, description="Authoritative citations for both sides")
    human_review_guidance: str = Field(..., description="Recommendation for human or legal practitioner review")


class TemporalUncertaintyItem(BaseModel):
    """Transparent disclosure of provisions with unknown or historical temporal validity."""
    provision_ref: str = Field(..., description="Legal provision reference (e.g. 'Section 3(p)', 'Rule 12')")
    document_id: str = Field(..., description="Authoritative document ID")
    temporal_status: EvidenceTemporalStatus = Field(..., description="Temporal validity status (ACTIVE, INACTIVE, UNKNOWN)")
    explanation: str = Field(..., description="Explanation of temporal status as of evaluation date")
    valid_from: Optional[date] = Field(default=None, description="Commencement date if known")
    valid_to: Optional[date] = Field(default=None, description="Repeal / amendment date if known")


class FailedWorkstreamReport(BaseModel):
    """Accurate reporting of an incomplete, failed, or skipped specialist workstream."""
    task_id: str = Field(..., description="Task ID that failed or was skipped")
    task_type: TaskType = Field(..., description="Specialist task type")
    specialist_id: SpecialistServiceId = Field(..., description="Specialist service that failed or was skipped")
    status: str = Field(..., description="Terminal task state ('FAILED', 'SKIPPED', 'NEEDS_CLARIFICATION')")
    reason: str = Field(..., description="Failure reason, skip prerequisite cause, or clarification needed")
    impact_on_report: str = Field(..., description="Explanation of what evidentiary analysis is missing as a result")


# =============================================================================
# Canonical Grounded Research Report Schema
# =============================================================================

class GroundedResearchReport(BaseModel):
    """Canonical 13-section grounded research report produced by Task 6.4 synthesis."""
    # 1. Report Metadata & Status
    report_id: str = Field(..., description="Unique report identifier")
    workflow_id: str = Field(..., description="Parent workflow execution ID")
    generated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Timestamp report was synthesized")
    evaluation_date: date = Field(..., description="Point-in-time evaluation date for temporal statutory checks")
    user_objective: str = Field(..., description="Original user inquiry or research objective")
    overall_status: WorkflowStatus = Field(..., description="Execution and synthesis outcome status")
    jurisdiction: JurisdictionMode = Field(default=JurisdictionMode.INDIA, description="Active jurisdiction boundary")

    # 2. Executive Narrative Sections
    executive_summary: str = Field(..., description="High-level synthesized executive summary with inline citations")
    scope_and_assumptions: List[str] = Field(default_factory=list, description="Boundaries of inquiry and explicit assumptions made")

    # 3. Domain-Specific Substantive Findings
    product_classification: Optional[Dict[str, Any]] = Field(default=None, description="Diagnostic classification, category, governing rules")
    regulatory_findings: Optional[str] = Field(default=None, description="Drug, cosmetic, licensing, and manufacturing compliance findings")
    intellectual_property_findings: Optional[str] = Field(default=None, description="Patentability, Section 3(p)/3(e) exclusions, prior-art risks")
    abs_findings: Optional[str] = Field(default=None, description="Biological diversity approval requirements, Form I/III obligations")
    classical_formulation_findings: Optional[str] = Field(default=None, description="Classical monograph references, ingredients, classical texts")
    prior_art_findings: Optional[str] = Field(default=None, description="Patent prior art similarities, non-exhaustive search findings")
    international_context: Optional[str] = Field(default=None, description="International treaties (CBD, Nagoya, TRIPS, GRATK) context")

    # 4. Uncertainty, Divergence & Failure Ledgers
    conditional_scenarios: List[ConditionalScenarioReport] = Field(default_factory=list, description="Bifurcated pathways under factual uncertainty")
    evidence_conflicts: List[ConflictReportItem] = Field(default_factory=list, description="Cross-source contradictions presented transparently")
    temporal_uncertainties: List[TemporalUncertaintyItem] = Field(default_factory=list, description="Provisions with UNKNOWN or INACTIVE status")
    unsupported_questions: List[str] = Field(default_factory=list, description="Sub-questions where evidence was absent or inconclusive")
    missing_information: List[str] = Field(default_factory=list, description="Factual inputs from user required for definitive assessment")
    failed_workstreams: List[FailedWorkstreamReport] = Field(default_factory=list, description="Specialist tasks that failed or were skipped")

    # 5. Recommendations & Grounded Audit Index
    recommended_research_steps: List[str] = Field(default_factory=list, description="Actionable next research steps (clearly labeled as research leads)")
    claim_evidence_index: List[GroundedClaim] = Field(default_factory=list, description="Complete claim-to-evidence audit matrix")
    citations: List[Citation] = Field(default_factory=list, description="Deduplicated list of authoritative verified citations")
    limitations: List[str] = Field(default_factory=list, description="Corpus gaps, non-exhaustive scope, and computational constraints")
    legal_disclaimer: str = Field(default=LEGAL_DISCLAIMER, description="Mandatory statutory legal & medical informational disclaimer")

