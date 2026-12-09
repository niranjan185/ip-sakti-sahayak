"""Canonical Pydantic Schemas for Phase 6 Multi-Source Evidence Aggregation and Reconciliation.

Defines the normalized evidence data models, verification statuses, conflict classifications,
claim-evidence mappings, jurisdiction partitions, and the comprehensive AggregatedEvidencePackage
produced for downstream synthesis (Task 6.4) in strict accordance with ADR-014 and PHASE6_REQUIREMENTS.md.
"""

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.orchestrator import SpecialistServiceId, TaskType


# =============================================================================
# Evidence Lifecycle & Governance Enums
# =============================================================================

class EvidenceVerificationStatus(str, Enum):
    """Authoritative provenance and pinpoint verification audit state."""
    VERIFIED = "VERIFIED"
    PARTIALLY_VERIFIED = "PARTIALLY_VERIFIED"
    UNRESOLVED = "UNRESOLVED"
    INVALID = "INVALID"
    NOT_APPLICABLE = "NOT_APPLICABLE"


class EvidenceTemporalStatus(str, Enum):
    """Tri-state point-in-time statutory temporal validity status."""
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    UNKNOWN = "UNKNOWN"


class ConflictType(str, Enum):
    """Taxonomy of cross-source and cross-specialist factual or statutory contradictions."""
    PROVISION_INTERPRETATION = "PROVISION_INTERPRETATION"
    TEMPORAL_VALIDITY = "TEMPORAL_VALIDITY"
    DOCUMENT_VERSION = "DOCUMENT_VERSION"
    METADATA_DISCREPANCY = "METADATA_DISCREPANCY"
    SPECIALIST_FINDING_DISAGREEMENT = "SPECIALIST_FINDING_DISAGREEMENT"
    CONDITIONAL_BRANCH_ASYMMETRY = "CONDITIONAL_BRANCH_ASYMMETRY"


class ConflictStatus(str, Enum):
    """Classification of detected discrepancy severity without legal resolution."""
    NO_CONFLICT_DETECTED = "NO_CONFLICT_DETECTED"
    POTENTIAL_CONFLICT = "POTENTIAL_CONFLICT"
    MATERIAL_CONFLICT = "MATERIAL_CONFLICT"
    UNRESOLVED_CONFLICT = "UNRESOLVED_CONFLICT"


class EvidenceClaimAlignmentStatus(str, Enum):
    """Evidentiary entailment status mapping claims to supporting/contradicting records."""
    SUPPORTED = "SUPPORTED"
    PARTIALLY_SUPPORTED = "PARTIALLY_SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    CONTRADICTED = "CONTRADICTED"
    CONDITIONAL = "CONDITIONAL"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class AggregationStatus(str, Enum):
    """Overall status of multi-source evidence aggregation for the workflow."""
    COMPLETE = "COMPLETE"
    PARTIAL = "PARTIAL"
    INSUFFICIENT = "INSUFFICIENT"
    FAILED = "FAILED"


# =============================================================================
# Core Evidence Record Model
# =============================================================================

class EvidenceRecord(BaseModel):
    """Canonical normalized evidence item extracted from specialist execution outputs."""
    evidence_id: str = Field(..., description="Unique deterministic identifier for this evidence item")
    workflow_id: str = Field(..., description="Parent orchestration workflow ID")
    task_id: str = Field(..., description="Originating task ID that produced this evidence")
    task_type: TaskType = Field(..., description="Originating task category")
    specialist_id: SpecialistServiceId = Field(..., description="Specialist service that retrieved or produced it")

    # Documentary and Provenance Metadata
    source_document_id: Optional[str] = Field(default=None, description="Authoritative corpus document ID (e.g. 'act-patents-1970')")
    source_title: Optional[str] = Field(default=None, description="Official legal instrument or monograph title")
    source_type: str = Field(default="STATUTORY", description="Statutory, formulary monograph, taxonomy, or graph edge")
    jurisdiction: Jurisdiction = Field(default=Jurisdiction.INDIA, description="Strict sovereign jurisdiction boundary")

    # Structural Pinpoint
    legal_provision: Optional[str] = Field(default=None, description="Section, Rule, Article, or Monograph pinpoint")
    chapter: Optional[str] = Field(default=None, description="Statutory chapter or part breadcrumb")
    section: Optional[str] = Field(default=None, description="Specific Section or Article reference")
    subsection: Optional[str] = Field(default=None, description="Specific Subsection or Clause reference")
    rule: Optional[str] = Field(default=None, description="Specific statutory rule reference")
    page: Optional[int] = Field(default=None, description="Source gazette or document page number")

    # Content and Integrity
    chunk_id: Optional[str] = Field(default=None, description="Corpus chunk ID if retrieved from vector or graph store")
    source_hash: Optional[str] = Field(default=None, description="Cryptographic SHA-256 hash of authoritative source")
    citation_text: Optional[str] = Field(default=None, description="Formatted citation reference tag")
    supporting_excerpt: Optional[str] = Field(default=None, description="Exact textual excerpt supporting the proposition")
    claim_reference: Optional[str] = Field(default=None, description="Claim or objective fulfilled by this item")

    # Temporal Lifecycle
    temporal_status: EvidenceTemporalStatus = Field(default=EvidenceTemporalStatus.UNKNOWN, description="Temporal validity state")
    valid_from: Optional[date] = Field(default=None, description="Commencement or effective from date")
    valid_to: Optional[date] = Field(default=None, description="Repeal, amendment, or supersession date")

    # Verification and Quality
    verification_status: EvidenceVerificationStatus = Field(default=EvidenceVerificationStatus.UNRESOLVED, description="Provenance audit status")
    conditional_status: Optional[str] = Field(default=None, description="Conditional branch ID if contingent on unconfirmed facts")
    retrieval_metadata: Dict[str, Any] = Field(default_factory=dict, description="Raw scores, distances, or specialist flags")

    # Audit & Multi-Task Corroboration Tracking
    referencing_task_ids: List[str] = Field(default_factory=list, description="All tasks that referenced or retrieved this same evidence")
    rejection_reason: Optional[str] = Field(default=None, description="Reason if marked INVALID or REJECTED")


# =============================================================================
# Specialist Finding & Proposition Models
# =============================================================================

class SpecialistFinding(BaseModel):
    """Substantive finding or proposition emitted by a specialist service."""
    finding_id: str = Field(..., description="Unique deterministic identifier for this finding")
    task_id: str = Field(..., description="Originating task ID")
    task_type: TaskType = Field(..., description="Specialist task type")
    specialist_id: SpecialistServiceId = Field(..., description="Specialist service that produced this finding")
    statement: str = Field(..., description="Core substantive proposition asserted by the specialist")
    evidence_ids: List[str] = Field(default_factory=list, description="IDs of evidence records grounding this statement")
    jurisdiction: JurisdictionMode = Field(default=JurisdictionMode.INDIA, description="Jurisdiction partition")
    is_conditional: bool = Field(default=False, description="Whether finding relies on unconfirmed factual assumptions")
    branch_id: Optional[str] = Field(default=None, description="Branch ID (e.g. 'DOMESTIC_INDIAN', 'FOREIGN_ENTITY')")
    assumptions: Dict[str, Any] = Field(default_factory=dict, description="Assumed facts not confirmed by user")
    requires_clarification: bool = Field(default=False, description="True if specialist flagged ambiguity requiring user input")
    clarification_prompt: Optional[str] = Field(default=None, description="Prompt question to resolve ambiguity")


class EvidenceClaimMapping(BaseModel):
    """Formal audit linkage between an asserted claim and its supporting/contradicting evidence."""
    claim_id: str = Field(..., description="Unique claim identifier")
    statement: str = Field(..., description="Propositional assertion statement")
    alignment_status: EvidenceClaimAlignmentStatus = Field(..., description="Evidentiary entailment status")
    supporting_evidence_ids: List[str] = Field(default_factory=list, description="Evidence records confirming this claim")
    contradicting_evidence_ids: List[str] = Field(default_factory=list, description="Evidence records refuting this claim")
    jurisdiction: Optional[JurisdictionMode] = Field(default=None, description="Jurisdiction partition")
    temporal_status: EvidenceTemporalStatus = Field(default=EvidenceTemporalStatus.UNKNOWN, description="Temporal status of supporting evidence")
    conditional_assumptions: Dict[str, Any] = Field(default_factory=dict, description="Contingent assumptions if conditional")
    notes: Optional[str] = Field(default=None, description="Audit notes or explanation of evidentiary gap")


# =============================================================================
# Conflict, Deduplication & Partition Models
# =============================================================================

class DeduplicationRecord(BaseModel):
    """Audit record capturing the deterministic merge of identical evidence from multiple tasks."""
    surviving_evidence_id: str = Field(..., description="ID of retained canonical evidence record")
    duplicate_evidence_id: str = Field(..., description="ID of deduplicated duplicate evidence item")
    match_criteria: str = Field(..., description="Exact identity fields matched (e.g. 'chunk_id', 'doc_and_provision')")
    referencing_tasks: List[str] = Field(..., description="All task IDs that retrieved this evidence item")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Time of deduplication")


class EvidenceConflictRecord(BaseModel):
    """Structured capture of an unresolved discrepancy or contradiction between sources."""
    conflict_id: str = Field(..., description="Unique conflict identifier")
    conflict_type: ConflictType = Field(..., description="Type of detected conflict")
    status: ConflictStatus = Field(default=ConflictStatus.UNRESOLVED_CONFLICT, description="Conflict severity status")
    evidence_id_a: str = Field(..., description="First conflicting evidence ID")
    evidence_id_b: str = Field(..., description="Second conflicting evidence ID")
    provision_ref: Optional[str] = Field(default=None, description="Statutory provision or subject matter contested")
    description: str = Field(..., description="Factual description of the discrepancy")
    source_a_summary: str = Field(..., description="Proposition or metadata from source A")
    source_b_summary: str = Field(..., description="Proposition or metadata from source B")
    recommended_review: str = Field(..., description="Instruction for human or legal review")


class JurisdictionPartition(BaseModel):
    """Segregated partition of evidence and findings by sovereign legal jurisdiction."""
    jurisdiction: JurisdictionMode = Field(..., description="Jurisdiction partition (INDIA, INTERNATIONAL)")
    evidence_count: int = Field(default=0, description="Total evidence records in partition")
    evidence_ids: List[str] = Field(default_factory=list, description="Evidence IDs within this partition")
    findings_count: int = Field(default=0, description="Findings count within this partition")


class ConditionalBranchRecord(BaseModel):
    """Isolated branch containing conditional evidence and findings under factual uncertainty."""
    branch_id: str = Field(..., description="Unique branch identifier (e.g. 'DOMESTIC_INDIAN')")
    hypothesis: str = Field(..., description="Factual hypothesis underlying this branch")
    assumptions: Dict[str, Any] = Field(default_factory=dict, description="Assumptions made in this branch")
    evidence_ids: List[str] = Field(default_factory=list, description="Evidence items pertinent only to this branch")
    findings: List[str] = Field(default_factory=list, description="Findings contingent on this hypothesis")
    clarification_needed: Optional[str] = Field(default=None, description="Question needed to confirm or eliminate branch")


# =============================================================================
# Aggregated Evidence Package
# =============================================================================

class AggregatedEvidencePackage(BaseModel):
    """The canonical, validated, and normalized evidence collection produced for Task 6.4 synthesis."""
    workflow_id: str = Field(..., description="Orchestration workflow execution ID")
    status: AggregationStatus = Field(..., description="Overall evidence aggregation outcome")
    source_task_ids: List[str] = Field(default_factory=list, description="List of all successfully aggregated task IDs")

    # Evidence Buckets
    verified_evidence: List[EvidenceRecord] = Field(default_factory=list, description="Evidence with authenticated provenance")
    unresolved_evidence: List[EvidenceRecord] = Field(default_factory=list, description="Evidence needing verification or ambiguous")
    rejected_evidence: List[EvidenceRecord] = Field(default_factory=list, description="Evidence failing provenance or pinpoint audit")

    # Specialist Findings
    findings: List[SpecialistFinding] = Field(default_factory=list, description="Structured propositions emitted by specialists")

    # Reconciliation Ledgers
    deduplication_records: List[DeduplicationRecord] = Field(default_factory=list, description="Audit of deduplicated records")
    conflict_records: List[EvidenceConflictRecord] = Field(default_factory=list, description="Audit of detected cross-source conflicts")
    claim_mappings: List[EvidenceClaimMapping] = Field(default_factory=list, description="Claim-to-evidence alignment records")

    # Partitions & Uncertainty Isolation
    jurisdiction_partitions: Dict[str, JurisdictionPartition] = Field(default_factory=dict, description="Partitioned jurisdictional evidence")
    temporal_uncertainty_records: List[Dict[str, Any]] = Field(default_factory=list, description="Provisions with UNKNOWN temporal status")
    conditional_branches: List[ConditionalBranchRecord] = Field(default_factory=list, description="Isolated conditional evaluation pathways")
    missing_evidence_requirements: List[str] = Field(default_factory=list, description="Gaps identified where mandatory evidence was absent")

    # Observability & Metadata
    diagnostics: Dict[str, Any] = Field(default_factory=dict, description="Audit metrics, truncated counts, and execution timings")
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc), description="Timestamp package was created")
