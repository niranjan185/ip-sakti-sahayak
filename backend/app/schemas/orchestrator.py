"""Pydantic schemas and typed models for Phase 6 Agentic Multi-Source Orchestration.

Defines schemas for:
- Task types and finite execution lifecycle states.
- Canonical specialist service identifiers.
- Task DAG nodes, dependencies, and execution plans.
- Conditional ABS evaluation contexts preserving unresolved facts.
- Query understanding and intent decomposition results.
"""

from enum import Enum
import time
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import Jurisdiction, JurisdictionMode, LEGAL_DISCLAIMER


class TaskType(str, Enum):
    """Categorization of supported typed specialist subtasks."""
    PRODUCT_CLASSIFICATION = "PRODUCT_CLASSIFICATION"
    LEGAL_RAG = "LEGAL_RAG"
    ABS_ASSESSMENT = "ABS_ASSESSMENT"
    CLASSICAL_FORMULATION = "CLASSICAL_FORMULATION"
    PRIOR_ART = "PRIOR_ART"
    INTERNATIONAL_LEGAL_RESEARCH = "INTERNATIONAL_LEGAL_RESEARCH"
    COMPARATIVE_RESEARCH = "COMPARATIVE_RESEARCH"
    BOTANICAL_DISAMBIGUATION = "BOTANICAL_DISAMBIGUATION"
    SYNTHESIS = "SYNTHESIS"


class TaskStatus(str, Enum):
    """Finite lifecycle states for tasks within an execution DAG."""
    PENDING = "PENDING"
    READY = "READY"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"


class WorkflowStatus(str, Enum):
    """Finite lifecycle states for an overall orchestration workflow execution."""
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    TIMED_OUT = "TIMED_OUT"


class SpecialistServiceId(str, Enum):
    """Canonical identifiers for existing, audited specialist services."""
    PRODUCT_CLASSIFIER = "DiagnosticDecisionTreeEngine"
    PRODUCT_TAXONOMY = "ProductTaxonomyService"
    ABS_ENGINE = "ABSDecisionEngine"
    CLASSICAL_RETRIEVER = "ClassicalRetrievalService"
    PRIOR_ART_MATCHER = "PriorArtRetrievalService"
    LEGAL_RETRIEVER = "LegalRetriever"
    BOTANICAL_GOVERNANCE = "BotanicalEntityGovernanceService"
    GRAPH_ENGINE = "GraphEngine"
    SYNTHESIZER = "ResultSynthesizer"


class ConditionalBranch(BaseModel):
    """A distinct conditional legal evaluation pathway based on unconfirmed facts."""
    branch_id: str = Field(..., description="Unique branch identifier (e.g. 'DOMESTIC_INDIAN', 'FOREIGN_ENTITY')")
    hypothesis: str = Field(..., description="Factual condition under which this branch operates")
    condition_description: str = Field(..., description="Detailed criteria governing this branch")
    relevant_sections: List[str] = Field(default_factory=list, description="Statutory sections or forms applicable")
    assumptions: Dict[str, Any] = Field(default_factory=dict, description="Explicit assumptions made for this branch")


class ABSConditionalContext(BaseModel):
    """Explicit conditional evaluation structure for unresolved ABS factual parameters."""
    applicant_legal_status_known: bool = Field(
        default=False,
        description="Whether the applicant legal personality is explicitly confirmed by the user"
    )
    applicant_legal_status_value: Optional[str] = Field(
        default=None,
        description="Confirmed applicant legal status if known"
    )
    branches: List[ConditionalBranch] = Field(
        default_factory=list,
        description="Conditional evaluation pathways"
    )
    uncertainty_areas: List[str] = Field(
        default_factory=list,
        description="List of factual dimensions subject to legal uncertainty"
    )
    missing_information: List[str] = Field(
        default_factory=list,
        description="Required facts that would definitively resolve the conditional branches"
    )
    clarification_prompt: Optional[str] = Field(
        default=None,
        description="Suggested clarification question for the user to resolve the branch"
    )


class TaskNode(BaseModel):
    """A single inspectable, typed task node within an orchestration execution DAG."""
    task_id: str = Field(..., description="Unique deterministic task ID (e.g. 'task-01-classification')")
    task_type: TaskType = Field(..., description="Typed category of specialist subtask")
    description: str = Field(..., description="Human-readable description of the task")
    objective: str = Field(..., description="Concrete research objective to be fulfilled")
    specialist: SpecialistServiceId = Field(..., description="Canonical specialist service assigned")
    jurisdiction: JurisdictionMode = Field(
        default=JurisdictionMode.INDIA,
        description="Target sovereign jurisdiction boundary for this subtask"
    )
    dependencies: List[str] = Field(
        default_factory=list,
        description="List of prerequisite task_ids that must complete before this task is READY"
    )
    status: TaskStatus = Field(default=TaskStatus.PENDING, description="Current execution lifecycle status")
    input_context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Normalized parameter bundle provided to the specialist adapter"
    )
    timeout_seconds: float = Field(default=5.0, ge=1.0, le=10.0, description="Task execution timeout limit")
    max_retries: int = Field(default=1, ge=0, le=2, description="Maximum execution retry attempts")
    retry_count: int = Field(default=0, ge=0, description="Current retry attempt counter")
    required_evidence: List[str] = Field(
        default_factory=list,
        description="Types of evidentiary citations expected (e.g. ['ACT_SECTION', 'FORMULARY_MONOGRAPH'])"
    )
    conditional_context: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Conditional branching details if task operates under factual uncertainty"
    )
    completion_criteria: Optional[str] = Field(
        default=None,
        description="Verification condition required for COMPLETED status transition"
    )
    failure_reason: Optional[str] = Field(default=None, description="Diagnostic error reason if task failed")


class TaskPlan(BaseModel):
    """A validated, topologically ordered Directed Acyclic Graph (DAG) task plan."""
    plan_id: str = Field(..., description="Unique identifier for this task plan")
    query: str = Field(..., description="The user's original inquiry")
    jurisdiction: JurisdictionMode = Field(..., description="Overall workflow jurisdiction scope")
    total_tasks: int = Field(..., ge=0, description="Total count of tasks in the DAG")
    dag_depth: int = Field(..., ge=0, description="Maximum dependency chain depth of the DAG")
    tasks: List[TaskNode] = Field(default_factory=list, description="Topologically ordered subtasks")
    is_valid: bool = Field(default=True, description="True if plan passed all Kahn's and governance checks")
    validation_errors: List[str] = Field(default_factory=list, description="List of plan validation errors if any")
    planning_duration_ms: float = Field(default=0.0, description="Time taken to understand and plan in ms")
    planner_version: str = Field(default="1.0.0", description="Version of the planner engine")


class QueryUnderstandingResult(BaseModel):
    """Structured output of semantic query analysis and parameter extraction."""
    query: str = Field(..., description="Raw user query")
    normalized_query: str = Field(..., description="Cleaned, lowercase, normalized query string")
    overall_objective: str = Field(..., description="Synthesized plain-English user objective")
    detected_domains: List[TaskType] = Field(default_factory=list, description="Identified legal/technical domains")
    jurisdiction: JurisdictionMode = Field(default=JurisdictionMode.INDIA, description="Detected jurisdiction")
    is_comparative: bool = Field(default=False, description="True if comparative cross-jurisdiction requested")
    applicant_context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Extracted applicant parameters (distinguishing confirmed facts from unknown)"
    )
    formulation_context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Extracted formulation, ingredient, and treatise parameters"
    )
    commercial_context: Dict[str, Any] = Field(
        default_factory=dict,
        description="Extracted commercial activity parameters (e.g. manufacturing, research, export)"
    )
    temporal_context: Optional[str] = Field(default=None, description="Point-in-time date if specified")
    missing_information: List[str] = Field(default_factory=list, description="Unresolved factual parameters")
    is_clarification_required: bool = Field(default=False, description="True if missing facts block analysis")
    clarification_prompt: Optional[str] = Field(default=None, description="Suggested question for the user")
    botanical_ambiguities: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Detected botanical multi-species ambiguity records"
    )


# =============================================================================
# API Request & Response Models for Orchestration Endpoints
# =============================================================================

class CreateWorkflowRequest(BaseModel):
    """Payload for initiating a new multi-source orchestration research workflow."""
    query: str = Field(
        ...,
        min_length=3,
        max_length=2000,
        description="Complex natural language research question (IPR, regulatory, ABS, classical formulation)"
    )
    jurisdiction: JurisdictionMode = Field(
        default=JurisdictionMode.INDIA,
        description="Target sovereign jurisdiction boundary ('INDIA', 'INTERNATIONAL', or 'COMPARATIVE')"
    )
    evaluation_date: Optional[str] = Field(
        default=None,
        description="Optional ISO date string (YYYY-MM-DD) for point-in-time statutory temporal validity analysis"
    )
    request_id: Optional[str] = Field(
        default=None,
        description="Optional client-provided pseudonymous request identifier for idempotency"
    )


class CreateWorkflowResponse(BaseModel):
    """HTTP 202 response acknowledging initiation of an orchestration workflow."""
    workflow_id: str = Field(..., description="Unique deterministic or generated workflow identifier")
    status: WorkflowStatus = Field(default=WorkflowStatus.PENDING, description="Initial workflow status")
    status_url: str = Field(..., description="REST URL to poll workflow status")
    events_url: str = Field(..., description="Server-Sent Events (SSE) streaming URL for live progress")
    report_url: str = Field(..., description="REST URL to retrieve synthesized report once ready")
    created_at: str = Field(..., description="ISO 8601 creation timestamp")


class WorkflowStatusResponse(BaseModel):
    """Summary of workflow execution lifecycle state and task progress."""
    workflow_id: str = Field(..., description="Workflow identifier")
    status: WorkflowStatus = Field(..., description="Current lifecycle state")
    created_at: str = Field(..., description="Creation timestamp")
    started_at: Optional[str] = Field(default=None, description="Execution start timestamp")
    completed_at: Optional[str] = Field(default=None, description="Completion timestamp")
    progress_percent: float = Field(default=0.0, ge=0.0, le=100.0, description="Estimated completion percentage")
    total_tasks: int = Field(default=0, description="Total tasks in DAG plan")
    completed_tasks: int = Field(default=0, description="Tasks successfully completed")
    running_tasks: int = Field(default=0, description="Tasks currently executing")
    failed_tasks: int = Field(default=0, description="Tasks that failed")
    skipped_tasks: int = Field(default=0, description="Tasks skipped due to prerequisite failure")
    clarification_tasks: int = Field(default=0, description="Tasks needing clarification")
    error_summary: Optional[str] = Field(default=None, description="Aggregated error summary if any task failed")


class TaskPlanResponse(BaseModel):
    """Safe, read-only representation of a validated DAG task plan."""
    plan_id: str = Field(..., description="Plan identifier")
    workflow_id: str = Field(..., description="Associated workflow identifier")
    query: str = Field(..., description="Original user inquiry")
    jurisdiction: JurisdictionMode = Field(..., description="Target sovereign jurisdiction")
    total_tasks: int = Field(..., description="Total task count in DAG")
    dag_depth: int = Field(..., description="Maximum dependency chain depth")
    tasks: List[Dict[str, Any]] = Field(default_factory=list, description="Topologically ordered subtasks")
    is_valid: bool = Field(default=True, description="True if plan satisfied all DAG governance criteria")


class TaskInspectionItem(BaseModel):
    """Task-level inspection record detailing execution status and evidence output."""
    task_id: str = Field(..., description="Task identifier")
    task_type: TaskType = Field(..., description="Category of specialist subtask")
    specialist: SpecialistServiceId = Field(..., description="Assigned specialist service")
    objective: str = Field(..., description="Subtask research objective")
    status: TaskStatus = Field(..., description="Current task lifecycle status")
    dependencies: List[str] = Field(default_factory=list, description="Prerequisite task IDs")
    attempt_count: int = Field(default=0, description="Execution attempts")
    failure_reason: Optional[str] = Field(default=None, description="Diagnostic failure reason if any")
    evidence_count: int = Field(default=0, description="Count of admitted evidence items")


class CancelWorkflowResponse(BaseModel):
    """Response confirming workflow cooperative cancellation status."""
    workflow_id: str = Field(..., description="Workflow identifier")
    status: WorkflowStatus = Field(..., description="Final workflow lifecycle status")
    is_cancelled: bool = Field(..., description="True if cancellation token was flagged")
    message: str = Field(..., description="Diagnostic confirmation message")




