"""Unit and integration test suite for Phase 6.4 Grounded Research Report Synthesis.

Covers all 35 required test scenarios from PHASE6_REQUIREMENTS.md and Task 6.4:
1. Complete workflow report generation
2. Single-domain legal report
3. Complex commercialization report
4. Valid citation integration
5. Fabricated citation rejection
6. Unverified citation rejection
7. Unsupported claim rejection
8. Claim without evidence
9. Claim with multiple supporting sources
10. Claim with contradicting evidence
11. Conditional ABS report
12. Missing applicant information
13. Ambiguous botanical identity
14. Indian-only report
15. International-only report
16. Comparative report
17. Temporal ACTIVE
18. Temporal INACTIVE
19. Temporal UNKNOWN
20. Historical provision presentation
21. Potential source conflict
22. Material source conflict
23. Failed specialist task reporting
24. Skipped specialist task reporting
25. Partial workflow report
26. Missing evidence requirements
27. LLM unavailable fallback
28. LLM malformed output fallback
29. Unsupported statutory reference rejection
30. Duplicate citation handling
31. Deterministic report generation
32. Claim-evidence reference integrity
33. Report status correctness
34. No unsupported legal conclusions
35. Maximum report size and bounded processing
"""

from datetime import date, datetime, timezone
import pytest
from typing import Dict, List, Optional

from backend.app.core.constants import Jurisdiction, JurisdictionMode, LEGAL_DISCLAIMER
from backend.app.schemas.evidence import (
    AggregatedEvidencePackage,
    AggregationStatus,
    ConditionalBranchRecord,
    ConflictStatus,
    ConflictType,
    EvidenceClaimAlignmentStatus,
    EvidenceClaimMapping,
    EvidenceConflictRecord,
    EvidenceRecord,
    EvidenceTemporalStatus,
    EvidenceVerificationStatus,
    SpecialistFinding,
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
from backend.app.services.orchestration.synthesis_engine import SynthesisEngine
from backend.app.services.orchestration.synthesis_validator import SynthesisValidator
from backend.app.services.orchestration.uncertainty_handler import UncertaintyHandler
from backend.app.services.orchestration.workflow_state import TaskExecutionRecord, WorkflowState


# =============================================================================
# Test Fixtures & Helpers
# =============================================================================

def build_ev_record(
    eid: str,
    doc_id: str = "doc-patent_second_amendment_rules_2024",
    provision: str = "Rule 12",
    title: str = "Patents (Second Amendment) Rules, 2024",
    status: EvidenceVerificationStatus = EvidenceVerificationStatus.VERIFIED,
    temporal: EvidenceTemporalStatus = EvidenceTemporalStatus.ACTIVE,
    jurisdiction: Jurisdiction = Jurisdiction.INDIA,
    valid_from: Optional[date] = date(2024, 1, 1),
    valid_to: Optional[date] = None,
    excerpt: str = "Rule 12 provides extensions for filing requirements.",
) -> EvidenceRecord:
    tag = f"[Ref: {doc_id} | {provision} | v2024]"
    return EvidenceRecord(
        evidence_id=eid,
        workflow_id="wf-test",
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        source_document_id=doc_id,
        source_title=title,
        legal_provision=provision,
        jurisdiction=jurisdiction,
        temporal_status=temporal,
        valid_from=valid_from,
        valid_to=valid_to,
        verification_status=status,
        citation_text=tag,
        supporting_excerpt=excerpt,
        retrieval_metadata={"version_id": "v2024", "authority": "CGPDTM"},
        referencing_task_ids=["task-01"],
    )


def build_finding(
    fid: str,
    statement: str,
    evidence_ids: List[str],
    task_type: TaskType = TaskType.LEGAL_RAG,
    is_conditional: bool = False,
    branch_id: Optional[str] = None,
    jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
) -> SpecialistFinding:
    return SpecialistFinding(
        finding_id=fid,
        task_id="task-01",
        task_type=task_type,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        statement=statement,
        evidence_ids=evidence_ids,
        jurisdiction=jurisdiction,
        is_conditional=is_conditional,
        branch_id=branch_id,
    )


def build_package(
    verified: List[EvidenceRecord] = None,
    unresolved: List[EvidenceRecord] = None,
    rejected: List[EvidenceRecord] = None,
    findings: List[SpecialistFinding] = None,
    conflicts: List[EvidenceConflictRecord] = None,
    conditional_branches: List[ConditionalBranchRecord] = None,
    missing: List[str] = None,
    status: AggregationStatus = AggregationStatus.COMPLETE,
) -> AggregatedEvidencePackage:
    return AggregatedEvidencePackage(
        workflow_id="wf-test",
        status=status,
        source_task_ids=["task-01"],
        verified_evidence=verified or [],
        unresolved_evidence=unresolved or [],
        rejected_evidence=rejected or [],
        findings=findings or [],
        conflict_records=conflicts or [],
        conditional_branches=conditional_branches or [],
        missing_evidence_requirements=missing or [],
    )


@pytest.fixture
def synthesis_engine():
    return SynthesisEngine()


# =============================================================================
# Test 1: Complete Workflow Report Generation
# =============================================================================
def test_01_complete_workflow_report_generation(synthesis_engine):
    """Test 1: Synthesizes a valid GroundedResearchReport from complete verified inputs."""
    ev = build_ev_record("ev-01")
    finding = build_finding("f-01", "Rule 12 permits timeline extension applications.", ["ev-01"])
    pkg = build_package(verified=[ev], findings=[finding])

    report = synthesis_engine.synthesize_report(
        user_objective="Verify patent filing timeline extension rules in India",
        package=pkg,
    )

    assert report.report_id.startswith("rep-")
    assert report.overall_status == WorkflowStatus.COMPLETED
    assert "Rule 12 permits timeline extension" in report.executive_summary
    assert len(report.citations) == 1
    assert report.citations[0].document_id == "doc-patent_second_amendment_rules_2024"
    assert len(report.claim_evidence_index) == 1
    assert report.claim_evidence_index[0].support_level == EvidenceClaimAlignmentStatus.SUPPORTED


# =============================================================================
# Test 2: Single-Domain Legal Report
# =============================================================================
def test_02_single_domain_legal_report(synthesis_engine):
    """Test 2: A purely statutory legal question populates IP section and leaves absent domains None."""
    ev = build_ev_record("ev-01", provision="Section 3(p)", excerpt="Traditional knowledge is excluded.")
    finding = build_finding("f-01", "Traditional knowledge formulations are excluded under Section 3(p).", ["ev-01"])
    pkg = build_package(verified=[ev], findings=[finding])

    report = synthesis_engine.synthesize_report(user_objective="Is TK patentable?", package=pkg)

    assert report.intellectual_property_findings is not None
    assert "Section 3(p)" in report.intellectual_property_findings
    assert report.classical_formulation_findings is None
    assert report.prior_art_findings is None
    assert report.abs_findings is None


# =============================================================================
# Test 3: Complex Commercialization Report
# =============================================================================
def test_03_complex_commercialization_report(synthesis_engine):
    """Test 3: Multi-domain inquiry populates classification, regulatory, ABS, and IP sections."""
    ev_class = build_ev_record("ev-c", doc_id="doc-drugs_rules_1945_2024_09_09_2024", provision="Rule 158-B")
    ev_abs = build_ev_record("ev-a", doc_id="doc-the_biological_diversity_act_with-amendment-2023", provision="Section 7")
    ev_ip = build_ev_record("ev-i", provision="Section 3(p)")

    f_class = build_finding("f-c", "Formulation is classified as proprietary Ayurvedic medicine.", ["ev-c"], TaskType.PRODUCT_CLASSIFICATION)
    f_abs = build_finding("f-a", "Domestic commercial utilization requires prior intimation to SBB.", ["ev-a"], TaskType.ABS_ASSESSMENT)
    f_ip = build_finding("f-i", "Exemplified composition must overcome Section 3(p) exclusion.", ["ev-i"], TaskType.LEGAL_RAG)

    pkg = build_package(verified=[ev_class, ev_abs, ev_ip], findings=[f_class, f_abs, f_ip])
    report = synthesis_engine.synthesize_report(user_objective="Commercializing Ayurvedic formulation", package=pkg)

    assert report.product_classification is not None
    assert report.abs_findings is not None
    assert report.intellectual_property_findings is not None
    assert len(report.citations) == 3


# =============================================================================
# Test 4: Valid Citation Integration
# =============================================================================
def test_04_valid_citation_integration(synthesis_engine):
    """Test 4: Integrates citations with exact document title, authority, and formatted reference."""
    ev = build_ev_record("ev-01", doc_id="doc-patent_second_amendment_rules_2024", provision="Rule 12")
    finding = build_finding("f-01", "Timeline rules apply.", ["ev-01"])
    pkg = build_package(verified=[ev], findings=[finding])

    report = synthesis_engine.synthesize_report(user_objective="Patent rules", package=pkg)
    cit = report.citations[0]

    assert cit.document_id == "doc-patent_second_amendment_rules_2024"
    assert cit.section_ref == "Rule 12"
    assert cit.authority == "CGPDTM"
    assert cit.formatted_ref == "[Ref: doc-patent_second_amendment_rules_2024 | Rule 12 | v2024]"


# =============================================================================
# Test 5: Fabricated Citation Rejection
# =============================================================================
def test_05_fabricated_citation_rejection():
    """Test 5: Validator detects and rejects fabricated citation tags in prose."""
    validator = SynthesisValidator()
    ev = build_ev_record("ev-01")
    pkg = build_package(verified=[ev])

    report = GroundedResearchReport(
        report_id="rep-01",
        workflow_id="wf-01",
        evaluation_date=date(2024, 1, 1),
        user_objective="Test",
        overall_status=WorkflowStatus.COMPLETED,
        executive_summary="Summary with fake tag [Ref: doc-invented-act | Section 999 | v1]",
        citations=[Citation(document_id="doc-patent_second_amendment_rules_2024", section_ref="Rule 12", version_id="v2024", title="Title", authority="Auth", formatted_ref="[Ref: doc-patent_second_amendment_rules_2024 | Rule 12 | v2024]")],
    )
    res = validator.validate_report(report, pkg)

    assert res.is_valid is False
    assert any("Unsupported or fabricated citation tag" in err for err in res.errors)


# =============================================================================
# Test 6: Unverified Citation Rejection
# =============================================================================
def test_06_unverified_citation_rejection():
    """Test 6: Evidence marked UNRESOLVED or INVALID cannot produce verified citations."""
    integrator = CitationIntegrator()
    ev_unverified = build_ev_record("ev-unres", status=EvidenceVerificationStatus.UNRESOLVED)
    ev_invalid = build_ev_record("ev-inv", status=EvidenceVerificationStatus.INVALID)
    pkg = build_package(unresolved=[ev_unverified], rejected=[ev_invalid])

    citations = integrator.integrate_citations(pkg)
    assert len(citations) == 0


# =============================================================================
# Test 7: Unsupported Claim Rejection
# =============================================================================
def test_07_unsupported_claim_rejection():
    """Test 7: Claims claiming SUPPORTED without verified evidence are downgraded to INSUFFICIENT_EVIDENCE."""
    validator = SynthesisValidator()
    pkg = build_package(verified=[])  # Empty verified evidence

    claim = GroundedClaim(
        claim_id="claim-01",
        statement="Novel extract cures metabolic disorders.",
        support_level=EvidenceClaimAlignmentStatus.SUPPORTED,
        supporting_evidence_ids=["ev-nonexistent"],
    )
    report = GroundedResearchReport(
        report_id="rep-01",
        workflow_id="wf-01",
        evaluation_date=date(2024, 1, 1),
        user_objective="Obj",
        overall_status=WorkflowStatus.COMPLETED,
        executive_summary="Summary",
        claim_evidence_index=[claim],
    )
    res = validator.validate_report(report, pkg)

    # Claim should be downgraded
    assert claim.support_level == EvidenceClaimAlignmentStatus.INSUFFICIENT_EVIDENCE
    assert "claim-01" in res.downgraded_claims


# =============================================================================
# Test 8: Claim Without Evidence
# =============================================================================
def test_08_claim_without_evidence():
    """Test 8: Specialist finding lacking evidence IDs produces INSUFFICIENT_EVIDENCE claim."""
    selector = ClaimSelector()
    finding = build_finding("f-01", "Inventive step without statutory chunk.", evidence_ids=[])
    pkg = build_package(findings=[finding])

    claims = selector.select_claims(pkg)
    assert claims[0].support_level == EvidenceClaimAlignmentStatus.INSUFFICIENT_EVIDENCE
    assert len(claims[0].supporting_evidence_ids) == 0


# =============================================================================
# Test 9: Claim With Multiple Supporting Sources
# =============================================================================
def test_09_claim_with_multiple_supporting_sources():
    """Test 9: Corroborated claim correctly preserves all supporting evidence IDs and citations."""
    selector = ClaimSelector()
    ev1 = build_ev_record("ev-01", provision="Rule 12")
    ev2 = build_ev_record("ev-02", provision="Rule 13")
    finding = build_finding("f-01", "Combined procedure applies.", ["ev-01", "ev-02"])
    pkg = build_package(verified=[ev1, ev2], findings=[finding])

    claims = selector.select_claims(pkg)
    assert claims[0].support_level == EvidenceClaimAlignmentStatus.SUPPORTED
    assert len(claims[0].supporting_evidence_ids) == 2
    assert len(claims[0].citations) == 2


# =============================================================================
# Test 10: Claim With Contradicting Evidence
# =============================================================================
def test_10_claim_with_contradicting_evidence():
    """Test 10: Claim refuted by statutory evidence is downgraded to CONTRADICTED."""
    selector = ClaimSelector()
    ev1 = build_ev_record("ev-01", excerpt="Traditional knowledge is excluded under Section 3(p).")
    finding = build_finding("f-01", "Traditional knowledge is freely patentable.", ["ev-01"])

    mapping = EvidenceClaimMapping(
        claim_id="claim-01",
        statement=finding.statement,
        alignment_status=EvidenceClaimAlignmentStatus.CONTRADICTED,
        supporting_evidence_ids=[],
        contradicting_evidence_ids=["ev-01"],
    )
    pkg = build_package(verified=[ev1], findings=[finding])
    pkg.claim_mappings = [mapping]

    claims = selector.select_claims(pkg)
    assert claims[0].support_level == EvidenceClaimAlignmentStatus.CONTRADICTED


# =============================================================================
# Test 11: Conditional ABS Report
# =============================================================================
def test_11_conditional_abs_report(synthesis_engine):
    """Test 11: Preserves conditional ABS branches without collapsing to one conclusion."""
    branch_dom = ConditionalBranchRecord(
        branch_id="DOMESTIC_INDIAN",
        hypothesis="Indian Domestic Entity",
        assumptions={"applicable_forms": ["Form II", "Section 7 Prior Intimation"]},
        findings=["Requires prior intimation under Section 7 to SBB."],
        clarification_needed="Confirm applicant nationality.",
    )
    branch_for = ConditionalBranchRecord(
        branch_id="FOREIGN_ENTITY",
        hypothesis="Foreign Corporation",
        assumptions={"applicable_forms": ["Form I", "Section 3 Approval"]},
        findings=["Requires prior approval under Section 3 from NBA."],
        clarification_needed="Confirm applicant nationality.",
    )
    pkg = build_package(conditional_branches=[branch_dom, branch_for])

    report = synthesis_engine.synthesize_report(user_objective="ABS commercialization", package=pkg)

    assert len(report.conditional_scenarios) == 2
    b_ids = [s.branch_id for s in report.conditional_scenarios]
    assert "DOMESTIC_INDIAN" in b_ids
    assert "FOREIGN_ENTITY" in b_ids
    assert "Conditional Evaluation Notice" in report.executive_summary


# =============================================================================
# Test 12: Missing Applicant Information
# =============================================================================
def test_12_missing_applicant_information(synthesis_engine):
    """Test 12: Missing applicant facts are explicitly reported in missing_information."""
    branch = ConditionalBranchRecord(
        branch_id="DOMESTIC_INDIAN",
        hypothesis="Indian Entity",
        clarification_needed="Please confirm applicant nationality and incorporation country.",
    )
    pkg = build_package(conditional_branches=[branch], missing=["Procurement source location"])
    report = synthesis_engine.synthesize_report(user_objective="ABS query", package=pkg)

    assert "Please confirm applicant nationality and incorporation country." in report.missing_information
    assert "Procurement source location" in report.missing_information


# =============================================================================
# Test 13: Ambiguous Botanical Identity
# =============================================================================
def test_13_ambiguous_botanical_identity(synthesis_engine):
    """Test 13: Botanical ambiguity is preserved as a limitation and research recommendation."""
    ev = build_ev_record("ev-b", doc_id="doc-01012024_afi_part_i_to_iii", provision="Brahmi Monograph")
    finding = build_finding(
        "f-bot",
        "Common name 'Brahmi' exhibits multi-species ambiguity: Bacopa monnieri vs Centella asiatica.",
        ["ev-b"],
        TaskType.BOTANICAL_DISAMBIGUATION,
    )
    pkg = build_package(verified=[ev], findings=[finding])
    report = synthesis_engine.synthesize_report(user_objective="Brahmi patent", package=pkg)

    assert "Brahmi" in report.executive_summary or "Brahmi" in str(report.intellectual_property_findings)


# =============================================================================
# Test 14: Indian-Only Report
# =============================================================================
def test_14_indian_only_report(synthesis_engine):
    """Test 14: An INDIA workflow contains only domestic statutory citations."""
    ev = build_ev_record("ev-in", jurisdiction=Jurisdiction.INDIA)
    finding = build_finding("f-in", "Indian patent rules apply.", ["ev-in"])
    plan = TaskPlan(plan_id="p-in", query="Q", jurisdiction=JurisdictionMode.INDIA, total_tasks=1, dag_depth=1, tasks=[], is_valid=True)
    pkg = build_package(verified=[ev], findings=[finding])

    report = synthesis_engine.synthesize_report(user_objective="India query", package=pkg, plan=plan)

    assert report.jurisdiction == JurisdictionMode.INDIA
    assert all(c.jurisdiction == Jurisdiction.INDIA for c in report.citations)


# =============================================================================
# Test 15: International-Only Report
# =============================================================================
def test_15_international_only_report(synthesis_engine):
    """Test 15: An INTERNATIONAL workflow contains only multilateral treaty citations."""
    ev = build_ev_record("ev-intl", doc_id="doc-cbd-1992", provision="Article 15", jurisdiction=Jurisdiction.INTERNATIONAL)
    finding = build_finding("f-intl", "Article 15 governs sovereign genetic resource access.", ["ev-intl"], jurisdiction=JurisdictionMode.INTERNATIONAL)
    plan = TaskPlan(plan_id="p-intl", query="Q", jurisdiction=JurisdictionMode.INTERNATIONAL, total_tasks=1, dag_depth=1, tasks=[], is_valid=True)
    pkg = build_package(verified=[ev], findings=[finding])

    report = synthesis_engine.synthesize_report(user_objective="CBD query", package=pkg, plan=plan)

    assert report.jurisdiction == JurisdictionMode.INTERNATIONAL
    assert all(c.jurisdiction == Jurisdiction.INTERNATIONAL for c in report.citations)


# =============================================================================
# Test 16: Comparative Report
# =============================================================================
def test_16_comparative_report(synthesis_engine):
    """Test 16: A COMPARATIVE workflow maintains domestic and international partitions with comparative guidance."""
    ev_in = build_ev_record("ev-in", jurisdiction=Jurisdiction.INDIA)
    ev_intl = build_ev_record("ev-intl", doc_id="doc-cbd-1992", provision="Article 15", jurisdiction=Jurisdiction.INTERNATIONAL)
    f_in = build_finding("f-in", "Domestic ABS under Section 3.", ["ev-in"], jurisdiction=JurisdictionMode.INDIA)
    f_intl = build_finding("f-intl", "International access under Article 15.", ["ev-intl"], jurisdiction=JurisdictionMode.INTERNATIONAL)

    plan = TaskPlan(plan_id="p-comp", query="Q", jurisdiction=JurisdictionMode.COMPARATIVE, total_tasks=2, dag_depth=1, tasks=[], is_valid=True)
    pkg = build_package(verified=[ev_in, ev_intl], findings=[f_in, f_intl])

    report = synthesis_engine.synthesize_report(user_objective="Comparative inquiry", package=pkg, plan=plan)

    assert report.jurisdiction == JurisdictionMode.COMPARATIVE
    assert "Jurisdictional Boundary Separation" in report.international_context


# =============================================================================
# Test 17: Temporal ACTIVE
# =============================================================================
def test_17_temporal_active(synthesis_engine):
    """Test 17: Active statutory provision is correctly preserved without uncertainty warnings."""
    ev = build_ev_record("ev-01", temporal=EvidenceTemporalStatus.ACTIVE)
    finding = build_finding("f-01", "Active rule.", ["ev-01"])
    pkg = build_package(verified=[ev], findings=[finding])

    report = synthesis_engine.synthesize_report(user_objective="Active provision", package=pkg)
    assert len(report.temporal_uncertainties) == 0


# =============================================================================
# Test 18: Temporal INACTIVE
# =============================================================================
def test_18_temporal_inactive(synthesis_engine):
    """Test 18: Inactive or repealed provision is flagged in temporal_uncertainties."""
    ev = build_ev_record("ev-past", temporal=EvidenceTemporalStatus.INACTIVE, valid_to=date(2015, 12, 31))
    finding = build_finding("f-01", "Historical provision.", ["ev-past"])
    pkg = build_package(verified=[ev], findings=[finding])

    report = synthesis_engine.synthesize_report(user_objective="Historical rule", package=pkg, evaluation_date=date(2024, 1, 1))

    assert len(report.temporal_uncertainties) == 1
    assert report.temporal_uncertainties[0].temporal_status == EvidenceTemporalStatus.INACTIVE
    assert "INACTIVE (Repealed/Superseded)" in report.temporal_uncertainties[0].explanation


# =============================================================================
# Test 19: Temporal UNKNOWN
# =============================================================================
def test_19_temporal_unknown(synthesis_engine):
    """Test 19: Missing commencement/in-force date preserves UNKNOWN status."""
    ev = build_ev_record("ev-unk", temporal=EvidenceTemporalStatus.UNKNOWN, valid_from=None)
    finding = build_finding("f-01", "Undated provision.", ["ev-unk"])
    pkg = build_package(verified=[ev], findings=[finding])

    report = synthesis_engine.synthesize_report(user_objective="Undated rule", package=pkg)

    assert len(report.temporal_uncertainties) == 1
    assert report.temporal_uncertainties[0].temporal_status == EvidenceTemporalStatus.UNKNOWN
    assert "UNKNOWN" in report.temporal_uncertainties[0].explanation


# =============================================================================
# Test 20: Historical Provision Presentation
# =============================================================================
def test_20_historical_provision_presentation(synthesis_engine):
    """Test 20: Historical provisions are presented as historical context, not current law."""
    ev = build_ev_record("ev-old", provision="Rule 5 (Old)", temporal=EvidenceTemporalStatus.INACTIVE, valid_to=date(2003, 1, 1))
    finding = build_finding("f-01", "Old Rule 5 governed former fee schedules.", ["ev-old"])
    pkg = build_package(verified=[ev], findings=[finding])

    report = synthesis_engine.synthesize_report(user_objective="Former fees", package=pkg)

    assert any(u.temporal_status == EvidenceTemporalStatus.INACTIVE for u in report.temporal_uncertainties)


# =============================================================================
# Test 21: Potential Source Conflict
# =============================================================================
def test_21_potential_source_conflict(synthesis_engine):
    """Test 21: Potential conflict between documents is transparently reported."""
    conf = EvidenceConflictRecord(
        conflict_id="conf-01",
        conflict_type=ConflictType.DOCUMENT_VERSION,
        status=ConflictStatus.POTENTIAL_CONFLICT,
        evidence_id_a="ev-1",
        evidence_id_b="ev-2",
        provision_ref="Rule 12",
        description="Version divergence between 2020 rules and 2024 amendment.",
        source_a_summary="2020 rules provide 3-month window.",
        source_b_summary="2024 amendment provides 6-month window.",
        recommended_review="Verify gazette notification date.",
    )
    pkg = build_package(conflicts=[conf])
    report = synthesis_engine.synthesize_report(user_objective="Conflicting rules", package=pkg)

    assert len(report.evidence_conflicts) == 1
    assert report.evidence_conflicts[0].conflict_type == ConflictType.DOCUMENT_VERSION
    assert "Version divergence" in report.evidence_conflicts[0].description


# =============================================================================
# Test 22: Material Source Conflict
# =============================================================================
def test_22_material_source_conflict(synthesis_engine):
    """Test 22: Material statutory conflict presents both sides without automated suppression."""
    conf = EvidenceConflictRecord(
        conflict_id="conf-02",
        conflict_type=ConflictType.PROVISION_INTERPRETATION,
        status=ConflictStatus.MATERIAL_CONFLICT,
        evidence_id_a="ev-1",
        evidence_id_b="ev-2",
        provision_ref="Section 3(p)",
        description="Divergent interpretation of synergistic enhancement.",
        source_a_summary="Formulation barred under Section 3(p) as traditional knowledge.",
        source_b_summary="Formulation eligible under Section 3(e) due to demonstrable synergy.",
        recommended_review="Consult patent examiner or senior IP practitioner.",
    )
    pkg = build_package(conflicts=[conf])
    report = synthesis_engine.synthesize_report(user_objective="Synergy conflict", package=pkg)

    assert len(report.evidence_conflicts) == 1
    assert report.evidence_conflicts[0].severity == ConflictStatus.MATERIAL_CONFLICT
    assert "Section 3(p) as traditional knowledge" in report.evidence_conflicts[0].source_a_summary
    assert "Section 3(e) due to demonstrable synergy" in report.evidence_conflicts[0].source_b_summary


# =============================================================================
# Test 23: Failed Specialist Task Reporting
# =============================================================================
def test_23_failed_specialist_task_reporting(synthesis_engine):
    """Test 23: Failed task is captured in failed_workstreams and overall status reflects failure."""
    plan = TaskPlan(
        plan_id="p-1",
        query="Q",
        jurisdiction=JurisdictionMode.INDIA,
        total_tasks=1,
        dag_depth=1,
        tasks=[
            TaskNode(task_id="t-prior-art", task_type=TaskType.PRIOR_ART, description="Prior art", objective="O", specialist=SpecialistServiceId.PRIOR_ART_MATCHER)
        ],
        is_valid=True,
    )
    wf_state = WorkflowState(workflow_id="wf-test", plan=plan)
    wf_state.task_states["t-prior-art"] = TaskExecutionRecord(
        task_id="t-prior-art",
        task_type=TaskType.PRIOR_ART,
        status=TaskStatus.FAILED,
        failure_reason="Vector index connection timeout",
    )
    pkg = build_package(status=AggregationStatus.PARTIAL)
    report = synthesis_engine.synthesize_report(user_objective="Prior art", package=pkg, plan=plan, workflow_state=wf_state)

    assert len(report.failed_workstreams) == 1
    assert report.failed_workstreams[0].task_type == TaskType.PRIOR_ART
    assert "Vector index connection timeout" in report.failed_workstreams[0].reason
    assert report.overall_status in (WorkflowStatus.PARTIALLY_COMPLETED, WorkflowStatus.FAILED)


# =============================================================================
# Test 24: Skipped Specialist Task Reporting
# =============================================================================
def test_24_skipped_specialist_task_reporting(synthesis_engine):
    """Test 24: Skipped task due to prerequisite failure is accurately reported as SKIPPED."""
    plan = TaskPlan(
        plan_id="p-1",
        query="Q",
        jurisdiction=JurisdictionMode.INDIA,
        total_tasks=2,
        dag_depth=2,
        tasks=[
            TaskNode(task_id="t-prereq", task_type=TaskType.PRODUCT_CLASSIFICATION, description="Class", objective="O", specialist=SpecialistServiceId.PRODUCT_CLASSIFIER),
            TaskNode(task_id="t-dep", task_type=TaskType.ABS_ASSESSMENT, description="ABS", objective="O", specialist=SpecialistServiceId.ABS_ENGINE, dependencies=["t-prereq"]),
        ],
        is_valid=True,
    )
    wf_state = WorkflowState(workflow_id="wf-test", plan=plan)
    wf_state.task_states["t-prereq"] = TaskExecutionRecord(task_id="t-prereq", task_type=TaskType.PRODUCT_CLASSIFICATION, status=TaskStatus.FAILED, failure_reason="Classifier error")
    wf_state.task_states["t-dep"] = TaskExecutionRecord(task_id="t-dep", task_type=TaskType.ABS_ASSESSMENT, status=TaskStatus.SKIPPED, failure_reason="Prerequisite failed")

    pkg = build_package(status=AggregationStatus.PARTIAL)
    report = synthesis_engine.synthesize_report(user_objective="Skipped task", package=pkg, plan=plan, workflow_state=wf_state)

    skipped = [fw for fw in report.failed_workstreams if fw.status == "SKIPPED"]
    assert len(skipped) == 1
    assert skipped[0].task_id == "t-dep"


# =============================================================================
# Test 25: Partial Workflow Report
# =============================================================================
def test_25_partial_workflow_report(synthesis_engine):
    """Test 25: A workflow with 1 success and 1 failure synthesizes partial report with status PARTIALLY_COMPLETED."""
    ev = build_ev_record("ev-01")
    finding = build_finding("f-01", "Classification confirmed.", ["ev-01"], TaskType.PRODUCT_CLASSIFICATION)

    plan = TaskPlan(
        plan_id="p-1", query="Q", jurisdiction=JurisdictionMode.INDIA, total_tasks=2, dag_depth=1,
        tasks=[
            TaskNode(task_id="t-class", task_type=TaskType.PRODUCT_CLASSIFICATION, description="C", objective="O", specialist=SpecialistServiceId.PRODUCT_CLASSIFIER),
            TaskNode(task_id="t-abs", task_type=TaskType.ABS_ASSESSMENT, description="A", objective="O", specialist=SpecialistServiceId.ABS_ENGINE),
        ],
        is_valid=True,
    )
    wf_state = WorkflowState(workflow_id="wf-test", plan=plan)
    wf_state.task_states["t-class"] = TaskExecutionRecord(task_id="t-class", task_type=TaskType.PRODUCT_CLASSIFICATION, status=TaskStatus.COMPLETED)
    wf_state.task_states["t-abs"] = TaskExecutionRecord(task_id="t-abs", task_type=TaskType.ABS_ASSESSMENT, status=TaskStatus.FAILED, failure_reason="Service error")

    pkg = build_package(verified=[ev], findings=[finding], status=AggregationStatus.PARTIAL)
    report = synthesis_engine.synthesize_report(user_objective="Partial run", package=pkg, plan=plan, workflow_state=wf_state)

    assert report.overall_status == WorkflowStatus.PARTIALLY_COMPLETED
    assert len(report.failed_workstreams) == 1
    assert len(report.citations) == 1


# =============================================================================
# Test 26: Missing Evidence Requirements
# =============================================================================
def test_26_missing_evidence_requirements(synthesis_engine):
    """Test 26: Evidentiary gaps are surfaced in unsupported_questions and limitations."""
    pkg = build_package(missing=["Mandatory state gazette notification unindexed"])
    report = synthesis_engine.synthesize_report(user_objective="Gaps", package=pkg)

    assert "Mandatory state gazette notification unindexed" in report.unsupported_questions


# =============================================================================
# Test 27: LLM Unavailable Fallback
# =============================================================================
def test_27_llm_unavailable_fallback():
    """Test 27: When LLM service is unconfigured, deterministic composer produces complete grounded report."""
    llm = LLMService(api_key=None)  # Explicitly unconfigured
    engine = SynthesisEngine(llm_service=llm)

    ev = build_ev_record("ev-01")
    finding = build_finding("f-01", "Statutory rule verified.", ["ev-01"])
    pkg = build_package(verified=[ev], findings=[finding])

    report = engine.synthesize_report(user_objective="LLM fallback", package=pkg)

    assert report.overall_status == WorkflowStatus.COMPLETED
    assert "Statutory rule verified." in report.executive_summary
    assert len(report.citations) == 1


# =============================================================================
# Test 28: LLM Malformed Output Fallback
# =============================================================================
def test_28_llm_malformed_output_fallback():
    """Test 28: When LLM produces hallucinated citation tags, validator catches it and engine falls back."""
    class BadLLMService(LLMService):
        @property
        def is_configured(self):
            return True
        def generate_text(self, prompt: str):
            return "Hallucinated summary citing [Ref: fake-doc | Sec 999 | v99]"

    engine = SynthesisEngine(llm_service=BadLLMService())
    ev = build_ev_record("ev-01")
    finding = build_finding("f-01", "Real statutory rule.", ["ev-01"])
    pkg = build_package(verified=[ev], findings=[finding])

    report = engine.synthesize_report(user_objective="Bad LLM", package=pkg)

    # Should fall back to deterministic summary without the fake tag
    assert "fake-doc" not in report.executive_summary
    assert "Real statutory rule." in report.executive_summary


# =============================================================================
# Test 29: Unsupported Statutory Reference Rejection
# =============================================================================
def test_29_unsupported_statutory_reference_rejection():
    """Test 29: Validator rejects prose citing a statute not present in verified citations."""
    validator = SynthesisValidator()
    ev = build_ev_record("ev-01", doc_id="doc-patent_second_amendment_rules_2024", provision="Rule 12")
    pkg = build_package(verified=[ev])

    cit = Citation(
        document_id="doc-patent_second_amendment_rules_2024",
        section_ref="Rule 12",
        version_id="v2024",
        title="Title",
        authority="CGPDTM",
        formatted_ref="[Ref: doc-patent_second_amendment_rules_2024 | Rule 12 | v2024]",
    )
    report = GroundedResearchReport(
        report_id="rep-01",
        workflow_id="wf-01",
        evaluation_date=date(2024, 1, 1),
        user_objective="Obj",
        overall_status=WorkflowStatus.COMPLETED,
        executive_summary="Under [Ref: doc-unauthorized-act | Section 55 | v1], compliance is mandatory.",
        citations=[cit],
    )
    res = validator.validate_report(report, pkg)
    assert res.is_valid is False
    assert any("Unsupported or fabricated citation tag" in err for err in res.errors)


# =============================================================================
# Test 30: Duplicate Citation Handling
# =============================================================================
def test_30_duplicate_citation_handling():
    """Test 30: Multiple evidence items referencing the same statutory provision produce exactly one Citation."""
    integrator = CitationIntegrator()
    ev1 = build_ev_record("ev-01", doc_id="doc-patent_second_amendment_rules_2024", provision="Rule 12")
    ev2 = build_ev_record("ev-02", doc_id="doc-patent_second_amendment_rules_2024", provision="Rule 12")
    pkg = build_package(verified=[ev1, ev2])

    citations = integrator.integrate_citations(pkg)
    assert len(citations) == 1
    assert citations[0].section_ref == "Rule 12"


# =============================================================================
# Test 31: Deterministic Report Generation
# =============================================================================
def test_31_deterministic_report_generation(synthesis_engine):
    """Test 31: Two identical calls produce identical reports deterministically."""
    ev = build_ev_record("ev-01")
    finding = build_finding("f-01", "Deterministic rule.", ["ev-01"])
    pkg = build_package(verified=[ev], findings=[finding])

    r1 = synthesis_engine.synthesize_report(user_objective="Deterministic test", package=pkg, evaluation_date=date(2024, 1, 1))
    r2 = synthesis_engine.synthesize_report(user_objective="Deterministic test", package=pkg, evaluation_date=date(2024, 1, 1))

    assert r1.executive_summary == r2.executive_summary
    assert r1.overall_status == r2.overall_status
    assert len(r1.citations) == len(r2.citations)
    assert [c.claim_id for c in r1.claim_evidence_index] == [c.claim_id for c in r2.claim_evidence_index]


# =============================================================================
# Test 32: Claim-Evidence Reference Integrity
# =============================================================================
def test_32_claim_evidence_reference_integrity():
    """Test 32: Validator ensures all evidence IDs referenced in claims exist in the package."""
    validator = SynthesisValidator()
    ev = build_ev_record("ev-real")
    pkg = build_package(verified=[ev])

    claim = GroundedClaim(
        claim_id="c-01",
        statement="Inventive step statement.",
        support_level=EvidenceClaimAlignmentStatus.SUPPORTED,
        supporting_evidence_ids=["ev-ghost-id"],  # Does not exist in package
    )
    report = GroundedResearchReport(
        report_id="rep-01",
        workflow_id="wf-01",
        evaluation_date=date(2024, 1, 1),
        user_objective="Obj",
        overall_status=WorkflowStatus.COMPLETED,
        executive_summary="Summary",
        claim_evidence_index=[claim],
    )
    res = validator.validate_report(report, pkg)
    assert any("references non-existent evidence ID" in err for err in res.errors)


# =============================================================================
# Test 33: Report Status Correctness
# =============================================================================
def test_33_report_status_correctness(synthesis_engine):
    """Test 33: Overall status is COMPLETED when all workstreams succeed and PARTIALLY_COMPLETED on failures."""
    ev = build_ev_record("ev-01")
    finding = build_finding("f-01", "Success.", ["ev-01"])
    pkg_comp = build_package(verified=[ev], findings=[finding], status=AggregationStatus.COMPLETE)
    r_comp = synthesis_engine.synthesize_report(user_objective="Complete", package=pkg_comp)
    assert r_comp.overall_status == WorkflowStatus.COMPLETED

    pkg_part = build_package(verified=[ev], findings=[finding], status=AggregationStatus.PARTIAL)
    r_part = synthesis_engine.synthesize_report(user_objective="Partial", package=pkg_part, workflow_status=WorkflowStatus.PARTIALLY_COMPLETED)
    assert r_part.overall_status == WorkflowStatus.PARTIALLY_COMPLETED


# =============================================================================
# Test 34: No Unsupported Legal Conclusions
# =============================================================================
def test_34_no_unsupported_legal_conclusions(synthesis_engine):
    """Test 34: Mandatory legal disclaimer is injected and substantive findings avoid definitive adjudication."""
    ev = build_ev_record("ev-01")
    finding = build_finding("f-01", "Formulation is subject to Section 3(p) exclusion.", ["ev-01"])
    pkg = build_package(verified=[ev], findings=[finding])

    report = synthesis_engine.synthesize_report(user_objective="Adjudication query", package=pkg)

    assert report.legal_disclaimer == LEGAL_DISCLAIMER
    assert "INFORMATIONAL GUIDANCE ONLY" in report.legal_disclaimer
    assert "does not constitute formal legal counsel" in report.limitations[0]


# =============================================================================
# Test 35: Maximum Report Size and Bounded Processing
# =============================================================================
def test_35_maximum_report_size_and_bounded_processing():
    """Test 35: Reports exceeding maximum character bounds are caught by the validator."""
    validator = SynthesisValidator()
    ev = build_ev_record("ev-01")
    pkg = build_package(verified=[ev])

    cit = Citation(
        document_id="doc-patent_second_amendment_rules_2024",
        section_ref="Rule 12",
        version_id="v2024",
        title="Title",
        authority="Auth",
        formatted_ref="[Ref: doc-patent_second_amendment_rules_2024 | Rule 12 | v2024]",
    )
    huge_text = "A" * (validator.MAX_REPORT_CHARACTERS + 1000)

    report = GroundedResearchReport(
        report_id="rep-01",
        workflow_id="wf-01",
        evaluation_date=date(2024, 1, 1),
        user_objective="Massive report",
        overall_status=WorkflowStatus.COMPLETED,
        executive_summary=huge_text,
        citations=[cit],
    )
    res = validator.validate_report(report, pkg)
    assert res.is_valid is False
    assert any("exceeds maximum length bound" in err for err in res.errors)
