"""Comprehensive Unit and Integration Tests for Phase 6.3: Domain Evidence Aggregator & Cross-Source Reconciliation.

Covers all 30 required verification, reconciliation, and governance scenarios:
1. Valid evidence collection
2. Missing source document
3. Invalid source hash
4. Invalid chunk identity
5. Invalid structural pinpoint
6. Fabricated citation rejection
7. Jurisdiction mismatch
8. Indian/international partition preservation
9. Comparative evidence partitioning
10. Temporal ACTIVE preservation
11. Temporal INACTIVE preservation
12. Temporal UNKNOWN preservation
13. Missing temporal dates
14. Duplicate evidence detection
15. Similar text from distinct documents is not incorrectly deduplicated
16. Same evidence retrieved by multiple tasks preserves task references
17. Conflicting source versions
18. Conflicting specialist findings
19. Conditional ABS branch isolation
20. Conditional assumptions cannot become confirmed facts
21. Unsupported claims remain unsupported
22. Partial evidence collection
23. Failed task output exclusion
24. Skipped task output exclusion
25. Clarification-required task handling
26. Per-task evidence limit (max 5)
27. Global evidence limit (max 20)
28. Deterministic aggregation ordering
29. Empty evidence package
30. Aggregation failure handling
"""

from datetime import date, datetime
from typing import Any, Dict, List, Optional
import pytest

from backend.app.core.constants import DocumentType, Jurisdiction, JurisdictionMode, LegalStatus
from backend.app.schemas.evidence import (
    AggregatedEvidencePackage,
    AggregationStatus,
    ConflictStatus,
    ConflictType,
    EvidenceClaimAlignmentStatus,
    EvidenceRecord,
    EvidenceTemporalStatus,
    EvidenceVerificationStatus,
    SpecialistFinding,
)
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.orchestrator import (
    SpecialistServiceId,
    TaskNode,
    TaskPlan,
    TaskStatus,
    TaskType,
)
from backend.app.schemas.retrieval import RetrievalResponse, RetrievedChunk
from backend.app.schemas.abs import ABSDecisionState
from backend.app.services.orchestration.claim_aligner import EvidenceClaimAligner
from backend.app.services.orchestration.conflict_detector import ConflictDetector
from backend.app.services.orchestration.deduplicator import EvidenceDeduplicator
from backend.app.services.orchestration.evidence_aggregator import EvidenceAggregator
from backend.app.services.orchestration.evidence_extractor import EvidenceExtractor
from backend.app.services.orchestration.provenance_validator import ProvenanceValidator
from backend.app.services.orchestration.temporal_validator import TemporalValidator
from backend.app.services.orchestration.workflow_state import TaskExecutionRecord, WorkflowState


# =============================================================================
# Helper Fixtures & Test Data Builders
# =============================================================================

def build_chunk(
    chunk_id: str,
    doc_id: str,
    section_ref: str,
    title: str = "Patents Amendment Rules, 2024",
    content: Optional[str] = None,
    jurisdiction: Jurisdiction = Jurisdiction.INDIA,
    doc_type: DocumentType = DocumentType.RULE,
    snapshot_hash: Optional[str] = None,
    status: LegalStatus = LegalStatus.ACTIVE,
    effective_from: Optional[date] = date(2024, 3, 15),
    effective_until: Optional[date] = None,
    version_id: str = "v2024",
) -> RetrievedChunk:
    """Helper to build a valid RetrievedChunk with 16-field metadata."""
    actual_content = content if content is not None else f"This statutory provision sets forth requirements and procedures under {section_ref}."
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=version_id,
        title=title,
        authority="Ministry of Commerce and Industry",
        jurisdiction=jurisdiction,
        document_type=doc_type,
        section_ref=section_ref,
        effective_from=effective_from,
        effective_until=effective_until,
        status=status,
        snapshot_hash=snapshot_hash,
        retrieval_date=date(2024, 4, 1),
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=actual_content,
        parent_context=f"[{title} > {section_ref}]",
        structure_type="Section",
        page_start=1,
        page_end=2,
        score=0.92,
        distance=0.08,
        metadata=meta,
    )


def make_workflow(
    tasks: List[TaskNode],
    task_records: Dict[str, TaskExecutionRecord],
    plan_id: str = "test-plan",
    jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
) -> WorkflowState:
    """Helper to assemble a WorkflowState with given tasks and execution records."""
    plan = TaskPlan(
        plan_id=plan_id,
        query="Test query",
        jurisdiction=jurisdiction,
        total_tasks=len(tasks),
        dag_depth=1,
        tasks=tasks,
        is_valid=True,
    )
    wf = WorkflowState(workflow_id=f"wf-{plan_id}", plan=plan)
    for t in tasks:
        if t.task_id in task_records:
            wf.task_states[t.task_id] = task_records[t.task_id]
        else:
            wf.task_states[t.task_id] = TaskExecutionRecord(
                task_id=t.task_id,
                task_type=t.task_type,
                status=TaskStatus.COMPLETED,
            )
    return wf


@pytest.fixture
def aggregator():
    """Provides a fresh EvidenceAggregator instance."""
    return EvidenceAggregator()


# =============================================================================
# Test 1: Valid Evidence Collection
# =============================================================================
def test_01_valid_evidence_collection(aggregator):
    """Test 1: Valid task results from authoritative corpus produce VERIFIED evidence."""
    t1 = TaskNode(
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        description="Legal RAG",
        objective="Find patent rules",
        specialist=SpecialistServiceId.LEGAL_RETRIEVER,
        jurisdiction=JurisdictionMode.INDIA,
    )
    chunk = build_chunk(
        chunk_id="doc-patent_second_amendment_rules_2024_chunks-1",
        doc_id="doc-patent_second_amendment_rules_2024",
        section_ref="Rule 12",
        title="Patents (Second Amendment) Rules, 2024",
        content="Rule 12 provides timeline extensions for patent submissions.",
    )
    resp = RetrievalResponse(
        query="patents rules",
        jurisdiction=JurisdictionMode.INDIA,
        total_retrieved=1,
        chunks=[chunk],
    )
    rec1 = TaskExecutionRecord(
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        status=TaskStatus.COMPLETED,
        result_data=resp,
    )
    wf = make_workflow([t1], {"task-01": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert pkg.status == AggregationStatus.COMPLETE
    assert len(pkg.verified_evidence) == 1
    assert pkg.verified_evidence[0].verification_status == EvidenceVerificationStatus.VERIFIED
    assert pkg.verified_evidence[0].source_document_id == "doc-patent_second_amendment_rules_2024"
    assert len(pkg.rejected_evidence) == 0


# =============================================================================
# Test 2: Missing Source Document
# =============================================================================
def test_02_missing_source_document(aggregator):
    """Test 2: Evidence citing non-existent document in manifest is marked INVALID."""
    t1 = TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="Fake", objective="Obj", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    chunk = build_chunk(
        chunk_id="fake-chunk-1",
        doc_id="doc-fabricated-act-9999",
        section_ref="Section 1",
    )
    resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=1, chunks=[chunk])
    rec1 = TaskExecutionRecord(task_id="task-01", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=resp)
    wf = make_workflow([t1], {"task-01": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert len(pkg.rejected_evidence) == 1
    assert pkg.rejected_evidence[0].verification_status == EvidenceVerificationStatus.INVALID
    assert "not found in authoritative corpus manifest" in pkg.rejected_evidence[0].rejection_reason


# =============================================================================
# Test 3: Invalid Source Hash
# =============================================================================
def test_03_invalid_source_hash(aggregator):
    """Test 3: Evidence citing authoritative document with mismatched SHA-256 hash is rejected."""
    t1 = TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="Hash mismatch", objective="Obj", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    chunk = build_chunk(
        chunk_id="doc-01012024_afi_part_i_to_iii-chunk-1",
        doc_id="doc-01012024_afi_part_i_to_iii",
        section_ref="Amendment List 1",
        snapshot_hash="ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",  # Corrupted hash
    )
    resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=1, chunks=[chunk])
    rec1 = TaskExecutionRecord(task_id="task-01", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=resp)
    wf = make_workflow([t1], {"task-01": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert len(pkg.rejected_evidence) == 1
    assert "Cryptographic hash mismatch" in pkg.rejected_evidence[0].rejection_reason


# =============================================================================
# Test 4: Invalid Chunk Identity
# =============================================================================
def test_04_invalid_chunk_identity(aggregator):
    """Test 4: Chunk ID claiming one document but belonging to another is marked INVALID."""
    t1 = TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="Wrong chunk", objective="Obj", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    chunk = build_chunk(
        chunk_id="doc-cbd-1992-art-1",  # International chunk ID
        doc_id="doc-patent_second_amendment_rules_2024",  # Indian domestic document ID
        section_ref="Rule 12",
    )
    resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=1, chunks=[chunk])
    rec1 = TaskExecutionRecord(task_id="task-01", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=resp)
    wf = make_workflow([t1], {"task-01": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert len(pkg.rejected_evidence) == 1
    assert "does not belong to authoritative document" in pkg.rejected_evidence[0].rejection_reason


# =============================================================================
# Test 5: Invalid Structural Pinpoint
# =============================================================================
def test_05_invalid_structural_pinpoint(aggregator):
    """Test 5: Pinpoint reference not textually or structurally grounded is rejected."""
    t1 = TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="Pinpoint fail", objective="Obj", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    chunk = build_chunk(
        chunk_id="doc-patent_second_amendment_rules_2024_chunks-1",
        doc_id="doc-patent_second_amendment_rules_2024",
        section_ref="Section 3(p)",  # Chunk text doesn't contain this subclause
        content="General procedural rules regarding forms and fees without any statutory exclusion.",
    )
    resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=1, chunks=[chunk])
    rec1 = TaskExecutionRecord(task_id="task-01", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=resp)
    wf = make_workflow([t1], {"task-01": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert len(pkg.rejected_evidence) == 1
    assert "not textually or structurally supported" in pkg.rejected_evidence[0].rejection_reason


# =============================================================================
# Test 6: Fabricated Citation Rejection
# =============================================================================
def test_06_fabricated_citation_rejection(aggregator):
    """Test 6: Fabricated citation tag with incompatible jurisdiction tag is rejected."""
    ev = EvidenceRecord(
        evidence_id="ev-fab-1",
        workflow_id="wf-test",
        task_id="task-01",
        task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        source_document_id="doc-patent_second_amendment_rules_2024",
        citation_text="[Ref: doc-patent_second_amendment_rules_2024 | Rule 12 | v2024 | INTERNATIONAL]",  # Fabricated INTERNATIONAL claim
        jurisdiction=Jurisdiction.INDIA,
        legal_provision="Rule 12",
    )
    prov_val = ProvenanceValidator()
    validated = prov_val.validate_record(ev)
    assert validated.verification_status == EvidenceVerificationStatus.INVALID
    assert "Fabricated citation tag claims jurisdiction" in validated.rejection_reason


# =============================================================================
# Test 7: Jurisdiction Mismatch
# =============================================================================
def test_07_jurisdiction_mismatch(aggregator):
    """Test 7: Evidence record claiming INDIA for an INTERNATIONAL document is marked INVALID."""
    ev = EvidenceRecord(
        evidence_id="ev-jur-mismatch",
        workflow_id="wf-test",
        task_id="task-01",
        task_type=TaskType.INTERNATIONAL_LEGAL_RESEARCH,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        source_document_id="doc-cbd-1992",  # Registered as INTERNATIONAL in corpus manifest
        jurisdiction=Jurisdiction.INDIA,     # Contaminated claim
        legal_provision="Article 15",
    )
    prov_val = ProvenanceValidator()
    validated = prov_val.validate_record(ev)
    assert validated.verification_status == EvidenceVerificationStatus.INVALID
    assert "Jurisdiction mismatch" in validated.rejection_reason


# =============================================================================
# Test 8: Indian / International Partition Preservation
# =============================================================================
def test_08_indian_international_partition_preservation(aggregator):
    """Test 8: In an INDIA workflow, international evidence is quarantined and not merged into domestic partitions."""
    t1 = TaskNode(task_id="task-01", task_type=TaskType.LEGAL_RAG, description="India task", objective="Obj", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    
    # Valid India chunk
    c_india = build_chunk(
        chunk_id="doc-patent_second_amendment_rules_2024_chunks-1",
        doc_id="doc-patent_second_amendment_rules_2024",
        section_ref="Rule 12",
        jurisdiction=Jurisdiction.INDIA,
    )
    # Contaminating International chunk
    c_intl = build_chunk(
        chunk_id="doc-cbd-1992_chunks-1",
        doc_id="doc-cbd-1992",
        section_ref="Article 15",
        title="Convention on Biological Diversity, 1992",
        content="Article 15 governs access to genetic resources.",
        jurisdiction=Jurisdiction.INTERNATIONAL,
        doc_type=DocumentType.TREATY,
    )
    resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=2, chunks=[c_india, c_intl])
    rec1 = TaskExecutionRecord(task_id="task-01", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=resp)
    wf = make_workflow([t1], {"task-01": rec1}, jurisdiction=JurisdictionMode.INDIA)
    pkg = aggregator.aggregate_workflow(wf)

    # India partition has domestic items only
    assert pkg.jurisdiction_partitions["INDIA"].evidence_count == 1
    assert pkg.jurisdiction_partitions["INTERNATIONAL"].evidence_count == 0
    # Contaminated item quarantined in rejected
    assert any("Cross-jurisdiction contamination" in r.rejection_reason for r in pkg.rejected_evidence)


# =============================================================================
# Test 9: Comparative Evidence Partitioning
# =============================================================================
def test_09_comparative_evidence_partitioning(aggregator):
    """Test 9: In a COMPARATIVE workflow, both INDIA and INTERNATIONAL partitions are populated and segregated."""
    t1 = TaskNode(task_id="task-01", task_type=TaskType.COMPARATIVE_RESEARCH, description="Comp", objective="Obj", specialist=SpecialistServiceId.LEGAL_RETRIEVER, jurisdiction=JurisdictionMode.COMPARATIVE)
    
    c_india = build_chunk("doc-patent_second_amendment_rules_2024_chunks-1", "doc-patent_second_amendment_rules_2024", "Rule 12", jurisdiction=Jurisdiction.INDIA)
    c_intl = build_chunk("doc-cbd-1992_chunks-1", "doc-cbd-1992", "Article 15", title="CBD", content="Article 15 genetic resources", jurisdiction=Jurisdiction.INTERNATIONAL, doc_type=DocumentType.TREATY)

    resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.COMPARATIVE, total_retrieved=2, chunks=[c_india, c_intl])
    rec1 = TaskExecutionRecord(task_id="task-01", task_type=TaskType.COMPARATIVE_RESEARCH, status=TaskStatus.COMPLETED, result_data=resp)
    wf = make_workflow([t1], {"task-01": rec1}, jurisdiction=JurisdictionMode.COMPARATIVE)
    pkg = aggregator.aggregate_workflow(wf)

    assert pkg.jurisdiction_partitions["INDIA"].evidence_count == 1
    assert pkg.jurisdiction_partitions["INTERNATIONAL"].evidence_count == 1
    assert len(pkg.verified_evidence) == 2


# =============================================================================
# Test 10: Temporal ACTIVE Preservation
# =============================================================================
def test_10_temporal_active_preservation():
    """Test 10: In-force statutory provisions are verified as ACTIVE."""
    rec = EvidenceRecord(
        evidence_id="ev-temp-1",
        workflow_id="wf-1",
        task_id="t-1",
        task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        source_document_id="doc-patent_second_amendment_rules_2024",
        legal_provision="Rule 12",
        valid_from=date(2024, 1, 1),
        valid_to=None,
        temporal_status=EvidenceTemporalStatus.ACTIVE,
    )
    val = TemporalValidator()
    res = val.validate_temporal(rec, as_of_date=date(2024, 6, 1))
    assert res.temporal_status == EvidenceTemporalStatus.ACTIVE


# =============================================================================
# Test 11: Temporal INACTIVE Preservation
# =============================================================================
def test_11_temporal_inactive_preservation():
    """Test 11: Repealed, superseded, or not-yet-commenced provisions are verified as INACTIVE."""
    # Historical provision with past valid_to
    rec_past = EvidenceRecord(
        evidence_id="ev-past",
        workflow_id="wf-1",
        task_id="t-1",
        task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        source_document_id="doc-old-rules",
        legal_provision="Rule 5",
        valid_from=date(2003, 1, 1),
        valid_to=date(2015, 12, 31),
    )
    val = TemporalValidator()
    res_past = val.validate_temporal(rec_past, as_of_date=date(2024, 1, 1))
    assert res_past.temporal_status == EvidenceTemporalStatus.INACTIVE

    # Future provision not yet commenced
    rec_future = EvidenceRecord(
        evidence_id="ev-future",
        workflow_id="wf-1",
        task_id="t-1",
        task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        source_document_id="doc-future-rules",
        legal_provision="Rule 1",
        valid_from=date(2030, 1, 1),
    )
    res_future = val.validate_temporal(rec_future, as_of_date=date(2024, 1, 1))
    assert res_future.temporal_status == EvidenceTemporalStatus.INACTIVE


# =============================================================================
# Test 12: Temporal UNKNOWN Preservation
# =============================================================================
def test_12_temporal_unknown_preservation():
    """Test 12: Provisions with conflicting dates or uncertain validity preserve UNKNOWN."""
    rec = EvidenceRecord(
        evidence_id="ev-conflict-dates",
        workflow_id="wf-1",
        task_id="t-1",
        task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        source_document_id="doc-test",
        legal_provision="Section 10",
        valid_from=date(2025, 1, 1),
        valid_to=date(2020, 1, 1),  # Conflicting: valid_to < valid_from
    )
    val = TemporalValidator()
    res = val.validate_temporal(rec)
    assert res.temporal_status == EvidenceTemporalStatus.UNKNOWN


# =============================================================================
# Test 13: Missing Temporal Dates
# =============================================================================
def test_13_missing_temporal_dates():
    """Test 13: When valid_from and valid_to are missing, UNKNOWN is preserved and never inferred as ACTIVE."""
    rec = EvidenceRecord(
        evidence_id="ev-no-dates",
        workflow_id="wf-1",
        task_id="t-1",
        task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        source_document_id="doc-test",
        legal_provision="Section 1",
        valid_from=None,
        valid_to=None,
        temporal_status=EvidenceTemporalStatus.UNKNOWN,
    )
    val = TemporalValidator()
    res = val.validate_temporal(rec)
    assert res.temporal_status == EvidenceTemporalStatus.UNKNOWN  # Not inferred as ACTIVE


# =============================================================================
# Test 14: Duplicate Evidence Detection
# =============================================================================
def test_14_duplicate_evidence_detection():
    """Test 14: Multiple identical evidence chunks are deduplicated into one surviving record."""
    r1 = EvidenceRecord(
        evidence_id="ev-1", workflow_id="wf", task_id="t1", task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER, source_document_id="doc-patents",
        chunk_id="chunk-01", legal_provision="Section 3(p)"
    )
    r2 = EvidenceRecord(
        evidence_id="ev-2", workflow_id="wf", task_id="t2", task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER, source_document_id="doc-patents",
        chunk_id="chunk-01", legal_provision="Section 3(p)"
    )
    dedup = EvidenceDeduplicator()
    surviving, records = dedup.deduplicate([r1, r2])

    assert len(surviving) == 1
    assert len(records) == 1
    assert records[0].surviving_evidence_id == "ev-1"
    assert records[0].duplicate_evidence_id == "ev-2"
    assert surviving[0].referencing_task_ids == ["t1", "t2"]


# =============================================================================
# Test 15: Distinct Documents with Similar Text Not Deduplicated
# =============================================================================
def test_15_distinct_documents_similar_text_not_deduplicated():
    """Test 15: Two distinct documents with similar text are strictly NOT deduplicated."""
    r1 = EvidenceRecord(
        evidence_id="ev-patent", workflow_id="wf", task_id="t1", task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER, source_document_id="doc-patents-1970",
        chunk_id="chunk-p-1", legal_provision="Section 3(p)", supporting_excerpt="Traditional knowledge is excluded."
    )
    r2 = EvidenceRecord(
        evidence_id="ev-bd", workflow_id="wf", task_id="t2", task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER, source_document_id="doc-bd-act-2002",
        chunk_id="chunk-bd-1", legal_provision="Section 2(a)", supporting_excerpt="Traditional knowledge is excluded."
    )
    dedup = EvidenceDeduplicator()
    surviving, records = dedup.deduplicate([r1, r2])

    assert len(surviving) == 2
    assert len(records) == 0


# =============================================================================
# Test 16: Same Evidence Multiple Tasks Preserves Task References
# =============================================================================
def test_16_same_evidence_multiple_tasks_preserves_task_references():
    """Test 16: Deduplicating across 3 tasks preserves all 3 referencing task IDs."""
    r1 = EvidenceRecord(evidence_id="ev-1", workflow_id="wf", task_id="t1", task_type=TaskType.LEGAL_RAG, specialist_id=SpecialistServiceId.LEGAL_RETRIEVER, source_document_id="d1", chunk_id="c1")
    r2 = EvidenceRecord(evidence_id="ev-2", workflow_id="wf", task_id="t2", task_type=TaskType.LEGAL_RAG, specialist_id=SpecialistServiceId.LEGAL_RETRIEVER, source_document_id="d1", chunk_id="c1")
    r3 = EvidenceRecord(evidence_id="ev-3", workflow_id="wf", task_id="t3", task_type=TaskType.LEGAL_RAG, specialist_id=SpecialistServiceId.LEGAL_RETRIEVER, source_document_id="d1", chunk_id="c1")

    dedup = EvidenceDeduplicator()
    surviving, records = dedup.deduplicate([r1, r2, r3])

    assert len(surviving) == 1
    assert set(surviving[0].referencing_task_ids) == {"t1", "t2", "t3"}
    assert len(records) == 2


# =============================================================================
# Test 17: Conflicting Source Versions
# =============================================================================
def test_17_conflicting_source_versions():
    """Test 17: Retrieval of differing amendment versions produces a DOCUMENT_VERSION conflict record."""
    r1 = EvidenceRecord(
        evidence_id="ev-v1", workflow_id="wf", task_id="t1", task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER, source_document_id="doc-patents",
        source_title="Patents Act (Pre-amendment)", retrieval_metadata={"version_id": "v2020"}
    )
    r2 = EvidenceRecord(
        evidence_id="ev-v2", workflow_id="wf", task_id="t2", task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER, source_document_id="doc-patents",
        source_title="Patents (Amendment) Rules, 2024", retrieval_metadata={"version_id": "v2024-amendment"}
    )
    detector = ConflictDetector()
    conflicts = detector.detect_conflicts([r1, r2], [])

    assert any(c.conflict_type == ConflictType.DOCUMENT_VERSION for c in conflicts)


# =============================================================================
# Test 18: Conflicting Specialist Findings
# =============================================================================
def test_18_conflicting_specialist_findings():
    """Test 18: Contradictory specialist assertions produce a SPECIALIST_FINDING_DISAGREEMENT conflict."""
    f1 = SpecialistFinding(
        finding_id="f1", task_id="t1", task_type=TaskType.LEGAL_RAG, specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        statement="Formulation is patentable under the Patents Act."
    )
    f2 = SpecialistFinding(
        finding_id="f2", task_id="t2", task_type=TaskType.LEGAL_RAG, specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        statement="Formulation is excluded from patentability under Section 3(p)."
    )
    detector = ConflictDetector()
    conflicts = detector.detect_conflicts([], [f1, f2])

    assert any(c.conflict_type == ConflictType.SPECIALIST_FINDING_DISAGREEMENT for c in conflicts)
    assert any(c.status == ConflictStatus.MATERIAL_CONFLICT for c in conflicts)


# =============================================================================
# Test 19: Conditional ABS Branch Isolation
# =============================================================================
def test_19_conditional_abs_branch_isolation(aggregator):
    """Test 19: Conditional ABS evaluation generates isolated branch records without merging pathways."""
    cond = {
        "applicant_legal_status_known": False,
        "branches": [
            {"branch_id": "DOMESTIC_INDIAN", "hypothesis": "Indian Domestic Entity"},
            {"branch_id": "FOREIGN_ENTITY", "hypothesis": "Foreign Corporation"},
        ],
        "clarification_prompt": "Please confirm applicant nationality.",
    }
    t1 = TaskNode(
        task_id="task-abs",
        task_type=TaskType.ABS_ASSESSMENT,
        description="ABS conditional",
        objective="Obj",
        specialist=SpecialistServiceId.ABS_ENGINE,
        conditional_context=cond,
    )
    abs_resp = {
        "decision_state": ABSDecisionState.POTENTIAL_FORM_I,
        "approval_required": True,
        "applicable_forms": [],
        "determinations": [],
    }
    rec1 = TaskExecutionRecord(task_id="task-abs", task_type=TaskType.ABS_ASSESSMENT, status=TaskStatus.COMPLETED, result_data=abs_resp)
    wf = make_workflow([t1], {"task-abs": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert len(pkg.conditional_branches) == 2
    branch_ids = [b.branch_id for b in pkg.conditional_branches]
    assert "DOMESTIC_INDIAN" in branch_ids
    assert "FOREIGN_ENTITY" in branch_ids
    assert pkg.conditional_branches[0].clarification_needed == "Please confirm applicant nationality."


# =============================================================================
# Test 20: Conditional Assumptions Cannot Become Confirmed Facts
# =============================================================================
def test_20_conditional_assumptions_cannot_become_confirmed_facts(aggregator):
    """Test 20: Branch hypotheses remain strictly conditional and are not marked as confirmed user facts."""
    cond = {
        "applicant_legal_status_known": False,
        "branches": [{"branch_id": "FOREIGN_ENTITY", "hypothesis": "Foreign Corporation"}],
    }
    t1 = TaskNode(task_id="task-abs", task_type=TaskType.ABS_ASSESSMENT, description="ABS", objective="Obj", specialist=SpecialistServiceId.ABS_ENGINE, conditional_context=cond)
    abs_resp = {"decision_state": ABSDecisionState.POTENTIAL_FORM_I, "approval_required": True}
    rec1 = TaskExecutionRecord(task_id="task-abs", task_type=TaskType.ABS_ASSESSMENT, status=TaskStatus.COMPLETED, result_data=abs_resp)
    wf = make_workflow([t1], {"task-abs": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    for mapping in pkg.claim_mappings:
        if mapping.alignment_status == EvidenceClaimAlignmentStatus.CONDITIONAL:
            assert "applicant_status_assumed" in mapping.conditional_assumptions


# =============================================================================
# Test 21: Unsupported Claims Remain Unsupported
# =============================================================================
def test_21_unsupported_claims_remain_unsupported():
    """Test 21: A specialist finding lacking grounding evidence remains UNSUPPORTED."""
    f1 = SpecialistFinding(
        finding_id="f-unsupported",
        task_id="t1",
        task_type=TaskType.LEGAL_RAG,
        specialist_id=SpecialistServiceId.LEGAL_RETRIEVER,
        statement="Novel composition creates inventive synergy without any statutory chunk.",
        evidence_ids=[],  # No evidence
    )
    aligner = EvidenceClaimAligner()
    mappings = aligner.align_claims([f1], [])

    assert mappings[0].alignment_status == EvidenceClaimAlignmentStatus.INSUFFICIENT_EVIDENCE
    assert len(mappings[0].supporting_evidence_ids) == 0


# =============================================================================
# Test 22: Partial Evidence Collection
# =============================================================================
def test_22_partial_evidence_collection(aggregator):
    """Test 22: When some tasks succeed and others fail, workflow status is PARTIAL."""
    t1 = TaskNode(task_id="t1", task_type=TaskType.LEGAL_RAG, description="T1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    t2 = TaskNode(task_id="t2", task_type=TaskType.CLASSICAL_FORMULATION, description="T2", objective="O2", specialist=SpecialistServiceId.CLASSICAL_RETRIEVER)

    chunk = build_chunk("c1", "doc-patent_second_amendment_rules_2024", "Rule 12")
    resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=1, chunks=[chunk])

    rec1 = TaskExecutionRecord(task_id="t1", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=resp)
    rec2 = TaskExecutionRecord(task_id="t2", task_type=TaskType.CLASSICAL_FORMULATION, status=TaskStatus.FAILED, failure_reason="Service error")

    wf = make_workflow([t1, t2], {"t1": rec1, "t2": rec2})
    pkg = aggregator.aggregate_workflow(wf)

    assert pkg.status == AggregationStatus.PARTIAL
    assert len(pkg.missing_evidence_requirements) == 1
    assert "terminated in state 'FAILED'" in pkg.missing_evidence_requirements[0]


# =============================================================================
# Test 23: Failed Task Output Exclusion
# =============================================================================
def test_23_failed_task_output_exclusion(aggregator):
    """Test 23: Outputs from failed tasks are completely excluded from verified findings and evidence."""
    t1 = TaskNode(task_id="t1", task_type=TaskType.LEGAL_RAG, description="T1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    chunk = build_chunk("c1", "doc-patent_second_amendment_rules_2024", "Rule 12")
    resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=1, chunks=[chunk])
    
    rec1 = TaskExecutionRecord(task_id="t1", task_type=TaskType.LEGAL_RAG, status=TaskStatus.FAILED, result_data=resp, failure_reason="Execution failure")
    wf = make_workflow([t1], {"t1": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert len(pkg.verified_evidence) == 0
    assert len(pkg.findings) == 0


# =============================================================================
# Test 24: Skipped Task Output Exclusion
# =============================================================================
def test_24_skipped_task_output_exclusion(aggregator):
    """Test 24: Outputs from skipped tasks are completely excluded from verified findings and evidence."""
    t1 = TaskNode(task_id="t1", task_type=TaskType.LEGAL_RAG, description="T1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    rec1 = TaskExecutionRecord(task_id="t1", task_type=TaskType.LEGAL_RAG, status=TaskStatus.SKIPPED, failure_reason="Prerequisite failed")
    wf = make_workflow([t1], {"t1": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert len(pkg.verified_evidence) == 0
    assert len(pkg.findings) == 0


# =============================================================================
# Test 25: Clarification-Required Task Handling
# =============================================================================
def test_25_clarification_required_task_handling(aggregator):
    """Test 25: A task requiring clarification produces an unresolved finding with prompt and no verified evidence."""
    t1 = TaskNode(task_id="t1", task_type=TaskType.ABS_ASSESSMENT, description="T1", objective="O1", specialist=SpecialistServiceId.ABS_ENGINE)
    rec1 = TaskExecutionRecord(task_id="t1", task_type=TaskType.ABS_ASSESSMENT, status=TaskStatus.NEEDS_CLARIFICATION, failure_reason="Ambiguous citizenship")
    wf = make_workflow([t1], {"t1": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert len(pkg.verified_evidence) == 0
    assert len(pkg.findings) == 1
    assert pkg.findings[0].requires_clarification is True
    assert pkg.findings[0].clarification_prompt == "Ambiguous citizenship"


# =============================================================================
# Test 26: Per-Task Evidence Limit
# =============================================================================
def test_26_per_task_evidence_limit(aggregator):
    """Test 26: A task producing 8 chunks is strictly capped to at most 5 evidence items."""
    t1 = TaskNode(task_id="t1", task_type=TaskType.LEGAL_RAG, description="T1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    chunks = [
        build_chunk(f"c-{i}", "doc-patent_second_amendment_rules_2024", f"Rule {i}")
        for i in range(1, 9)  # 8 chunks
    ]
    resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=8, chunks=chunks)
    rec1 = TaskExecutionRecord(task_id="t1", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=resp)
    wf = make_workflow([t1], {"t1": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert len(pkg.verified_evidence) == 5  # Strictly capped at 5


# =============================================================================
# Test 27: Global Evidence Limit
# =============================================================================
def test_27_global_evidence_limit(aggregator):
    """Test 27: A workflow extracting >20 evidence items across tasks is capped at 20 with truncation logged."""
    tasks = []
    task_records = {}
    for task_idx in range(1, 6):  # 5 tasks * 5 items = 25 items
        t_id = f"task-{task_idx:02d}"
        t = TaskNode(task_id=t_id, task_type=TaskType.LEGAL_RAG, description=f"T{task_idx}", objective=f"O{task_idx}", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
        tasks.append(t)
        chunks = [
            build_chunk(f"c-{task_idx}-{i}", "doc-patent_second_amendment_rules_2024", f"Rule {task_idx * 10 + i}")
            for i in range(1, 6)
        ]
        resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=5, chunks=chunks)
        task_records[t_id] = TaskExecutionRecord(task_id=t_id, task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=resp)

    wf = make_workflow(tasks, task_records)
    pkg = aggregator.aggregate_workflow(wf)

    assert len(pkg.verified_evidence) <= 20
    assert pkg.diagnostics["total_retained"] <= 20
    assert pkg.diagnostics["truncated_count"] == 5


# =============================================================================
# Test 28: Deterministic Aggregation Ordering
# =============================================================================
def test_28_deterministic_aggregation_ordering(aggregator):
    """Test 28: Aggregating the same workflow state repeatedly produces identical evidence order."""
    t1 = TaskNode(task_id="t1", task_type=TaskType.LEGAL_RAG, description="T1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    t2 = TaskNode(task_id="t2", task_type=TaskType.LEGAL_RAG, description="T2", objective="O2", specialist=SpecialistServiceId.LEGAL_RETRIEVER)

    c1 = build_chunk("c1", "doc-patent_second_amendment_rules_2024", "Rule 1")
    c2 = build_chunk("c2", "doc-patent_second_amendment_rules_2024", "Rule 2")

    r1 = TaskExecutionRecord(task_id="t1", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=1, chunks=[c1]))
    r2 = TaskExecutionRecord(task_id="t2", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=1, chunks=[c2]))

    wf = make_workflow([t1, t2], {"t1": r1, "t2": r2})
    pkg1 = aggregator.aggregate_workflow(wf)
    pkg2 = aggregator.aggregate_workflow(wf)

    order1 = [e.evidence_id for e in pkg1.verified_evidence]
    order2 = [e.evidence_id for e in pkg2.verified_evidence]
    assert order1 == order2


# =============================================================================
# Test 29: Empty Evidence Package
# =============================================================================
def test_29_empty_evidence_package(aggregator):
    """Test 29: Workflow with no completed tasks yields an empty package with INSUFFICIENT status."""
    plan = TaskPlan(plan_id="empty-plan", query="empty", jurisdiction=JurisdictionMode.INDIA, total_tasks=0, dag_depth=0, tasks=[], is_valid=True)
    wf = WorkflowState(workflow_id="wf-empty", plan=plan)
    pkg = aggregator.aggregate_workflow(wf)

    assert pkg.status == AggregationStatus.INSUFFICIENT
    assert len(pkg.verified_evidence) == 0
    assert len(pkg.findings) == 0


# =============================================================================
# Test 30: Aggregation Failure Handling
# =============================================================================
def test_30_aggregation_failure_handling(aggregator):
    """Test 30: When all evidence is invalid or rejected, the package terminates with status FAILED."""
    t1 = TaskNode(task_id="t1", task_type=TaskType.LEGAL_RAG, description="T1", objective="O1", specialist=SpecialistServiceId.LEGAL_RETRIEVER)
    # Fabricated document chunk
    chunk = build_chunk("c-fab", "doc-non-existent-act-1234", "Section 999")
    resp = RetrievalResponse(query="q", jurisdiction=JurisdictionMode.INDIA, total_retrieved=1, chunks=[chunk])

    rec1 = TaskExecutionRecord(task_id="t1", task_type=TaskType.LEGAL_RAG, status=TaskStatus.COMPLETED, result_data=resp)
    wf = make_workflow([t1], {"t1": rec1})
    pkg = aggregator.aggregate_workflow(wf)

    assert pkg.status == AggregationStatus.FAILED
    assert len(pkg.verified_evidence) == 0
    assert len(pkg.rejected_evidence) == 1
