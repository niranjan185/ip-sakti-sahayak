# Phase 6 — API Contracts & Schema Specification
## Proposed REST Endpoints, Pydantic Models & Streaming Interfaces

**Document Version:** 1.0.0  
**Phase:** Phase 6.0 (API Design Baseline)  
**Project:** IP-SAKTI Sahayak  
**Target Environment:** Local Windows 10/11 x64, FastAPI, Pydantic v2  

---

## 1. Overview & Architectural Boundaries

The Phase 6 Orchestration API is exposed under a dedicated prefix:  
`/api/v1/orchestrator/`

### Key Design Principles:
1. **Zero Impact on Existing Endpoints:** The baseline `/api/v1/query` endpoint remains 100% synchronous, untouched, and authoritative for single-turn legal queries.
2. **Asynchronous & Polling-Friendly:** Multi-source workflows can take between 2.0 and 15.0 seconds. The API supports both non-blocking submission with polling (`GET /workflows/{id}`) and real-time Server-Sent Events (SSE) streaming (`GET /workflows/{id}/events`).
3. **Full State Inspectability:** Clients can inspect the full DAG task plan, individual subtask states, intermediate evidence items, and the final aggregated research report.
4. **Cooperative Cancellation:** Clients can safely abort long-running workflows with deterministic cleanup.
5. **No Secret or Path Leakage:** All error responses strictly omit internal filesystem paths, server tokens, or raw database connection strings.

---

## 2. Pydantic Request & Response Models

```python
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from backend.app.core.constants import Jurisdiction, JurisdictionMode, LEGAL_DISCLAIMER


class OrchestrationWorkflowStatus(str, Enum):
    PENDING = "PENDING"
    PLANNING = "PLANNING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    PARTIALLY_COMPLETED = "PARTIALLY_COMPLETED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TaskType(str, Enum):
    QUERY_DECOMPOSITION = "QUERY_DECOMPOSITION"
    PRODUCT_CLASSIFICATION = "PRODUCT_CLASSIFICATION"
    PATENT_ELIGIBILITY_CHECK = "PATENT_ELIGIBILITY_CHECK"
    BIODIVERSITY_ABS_ASSESSMENT = "BIODIVERSITY_ABS_ASSESSMENT"
    CLASSICAL_FORMULARY_LOOKUP = "CLASSICAL_FORMULARY_LOOKUP"
    CLASSICAL_FORMULATION_COMPARE = "CLASSICAL_FORMULATION_COMPARE"
    BOTANICAL_DISAMBIGUATION = "BOTANICAL_DISAMBIGUATION"
    PRIOR_ART_MATCHING = "PRIOR_ART_MATCHING"
    STATUTORY_LEGAL_RAG = "STATUTORY_LEGAL_RAG"
    GRAPH_TRAVERSAL_RELATIONSHIPS = "GRAPH_TRAVERSAL_RELATIONSHIPS"
    SYNTHESIS_AND_AGGREGATION = "SYNTHESIS_AND_AGGREGATION"


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    READY = "READY"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"
    NEEDS_CLARIFICATION = "NEEDS_CLARIFICATION"


# =============================================================================
# 1. Workflow Creation
# =============================================================================

class WorkflowCreateRequest(BaseModel):
    """Payload to initiate a multi-source orchestration workflow."""
    query: str = Field(..., min_length=5, description="Natural language multi-domain inquiry")
    jurisdiction: Optional[JurisdictionMode] = Field(
        default=JurisdictionMode.INDIA,
        description="Target legal jurisdiction ('INDIA', 'INTERNATIONAL', 'COMPARATIVE')"
    )
    as_of_date: Optional[str] = Field(
        default=None,
        pattern=r"^\d{4}-\d{2}-\d{2}$",
        description="Point-in-time ISO YYYY-MM-DD date for temporal legal evaluation"
    )
    initial_context: Optional[Dict[str, Any]] = Field(
        default=None,
        description="Optional seed context (e.g., {'applicant_nationality': 'INDIAN', 'formulation_name': 'Trikatu Churna'})"
    )


class WorkflowCreateResponse(BaseModel):
    """Initial acknowledgment response containing workflow ID and tracking URL."""
    workflow_id: str = Field(..., description="Unique UUID for this orchestration workflow")
    status: OrchestrationWorkflowStatus = Field(default=OrchestrationWorkflowStatus.PENDING)
    created_at: str
    tracking_url: str
    events_url: str


# =============================================================================
# 2. Task Plan & Node Inspection
# =============================================================================

class TaskEvidenceItem(BaseModel):
    """An evidentiary citation or monograph record collected during task execution."""
    evidence_id: str
    source_type: str = Field(..., description="'STATUTORY_CHUNK', 'GRAPH_EDGE', 'FORMULARY_MONOGRAPH'")
    document_id: str
    section_ref: str
    pinpoint_citation: str
    jurisdiction: Jurisdiction
    temporal_status: Optional[str] = None
    verification_status: str = "VERIFIED"
    snippet: str


class TaskNodeResponse(BaseModel):
    """Detailed metadata and execution status for an individual subtask."""
    task_id: str
    task_type: TaskType
    objective: str
    specialist_service: str
    dependencies: List[str]
    jurisdiction: Jurisdiction
    status: TaskStatus
    timeout_seconds: float
    retry_count: int
    execution_duration_ms: Optional[float] = None
    evidence_count: int = 0
    failure_reason: Optional[str] = None


class TaskPlanResponse(BaseModel):
    """Inspectable DAG task plan for a workflow."""
    workflow_id: str
    total_tasks: int
    dag_depth: int
    tasks: List[TaskNodeResponse]


# =============================================================================
# 3. Overall Workflow Status & Final Report
# =============================================================================

class WorkflowStatusResponse(BaseModel):
    """Real-time progress and state of an orchestration workflow."""
    workflow_id: str
    status: OrchestrationWorkflowStatus
    query: str
    jurisdiction: JurisdictionMode
    progress_percentage: float = Field(..., ge=0.0, le=100.0)
    total_tasks: int
    completed_tasks: int
    failed_tasks: int
    running_tasks: int
    pending_tasks: int
    elapsed_seconds: float
    clarification_prompt: Optional[str] = None


class WorkflowReportResponse(BaseModel):
    """Comprehensive 13-section research synthesis report."""
    workflow_id: str
    user_objective: str
    workflow_status: OrchestrationWorkflowStatus
    product_classification: Optional[Dict[str, Any]] = None
    completed_workstreams: List[str]
    evidence_grounded_findings: Dict[str, str]
    verified_citations: List[Dict[str, Any]]
    jurisdiction_breakdown: Dict[str, Any]
    missing_information: List[str]
    failed_or_unavailable_workstreams: List[Dict[str, str]]
    conflicting_evidence: List[str]
    safe_abstentions: List[str]
    recommended_next_steps: List[str]
    statutory_disclaimer: str = Field(default=LEGAL_DISCLAIMER)
    total_execution_time_ms: float
```

---

## 3. REST Endpoint Specifications

### 3.1 Start Orchestration Workflow
- **Route:** `POST /api/v1/orchestrator/workflows`
- **Summary:** Initialize and plan a multi-source orchestration workflow.
- **Request Body:** `WorkflowCreateRequest`
- **Response:** `WorkflowCreateResponse` (HTTP 202 Accepted)
- **Error Responses:**
  - `HTTP 400 Bad Request`: Empty or invalid query.
  - `HTTP 422 Unprocessable Content`: Unrecognized jurisdiction or invalid date format.
  - `HTTP 503 Service Unavailable`: Max concurrent server workflow capacity reached.

### 3.2 Inspect Workflow Progress
- **Route:** `GET /api/v1/orchestrator/workflows/{workflow_id}`
- **Summary:** Retrieve current workflow execution state and progress metrics.
- **Path Parameters:** `workflow_id` (UUID string)
- **Response:** `WorkflowStatusResponse` (HTTP 200 OK)
- **Error Responses:**
  - `HTTP 404 Not Found`: Workflow ID does not exist or was evicted from memory.

### 3.3 Inspect DAG Task Plan
- **Route:** `GET /api/v1/orchestrator/workflows/{workflow_id}/plan`
- **Summary:** Retrieve the structured task dependency graph and per-task states.
- **Response:** `TaskPlanResponse` (HTTP 200 OK)
- **Error Responses:**
  - `HTTP 404 Not Found`: Workflow ID not found.

### 3.4 Inspect Individual Task Evidence
- **Route:** `GET /api/v1/orchestrator/workflows/{workflow_id}/tasks/{task_id}`
- **Summary:** Retrieve raw evidence, citations, and outputs produced by an individual subtask.
- **Response:**
  ```json
  {
    "task_id": "task-01-classical-lookup",
    "status": "COMPLETED",
    "execution_duration_ms": 42.5,
    "specialist_service": "ClassicalRetrievalService",
    "evidence_items": [
      {
        "evidence_id": "ev-01",
        "source_type": "FORMULARY_MONOGRAPH",
        "document_id": "API-Part-II-Vol-I",
        "section_ref": "Monograph 12",
        "pinpoint_citation": "Ayurvedic Pharmacopoeia of India, Part-II, Vol. I",
        "jurisdiction": "INDIA",
        "verification_status": "VERIFIED",
        "snippet": "Trikatu Churna consists of equal parts of Shunthi (Zingiber officinale), Maricha (Piper nigrum), and Pippali (Piper longum)."
      }
    ],
    "result_data": { ... }
  }
  ```

### 3.5 Retrieve Consolidated Research Synthesis Report
- **Route:** `GET /api/v1/orchestrator/workflows/{workflow_id}/report`
- **Summary:** Retrieve the final 13-section synthesized research report.
- **Response:** `WorkflowReportResponse` (HTTP 200 OK)
- **Behavior:** If the workflow is still `RUNNING`, returns HTTP 202 with header `Retry-After: 2`. Once terminal, returns full report.

### 3.6 Cancel Workflow
- **Route:** `DELETE /api/v1/orchestrator/workflows/{workflow_id}`
- **Summary:** Cooperatively cancel an in-flight workflow and abort all active worker threads.
- **Response:** `{"workflow_id": "...", "status": "CANCELLED", "message": "Workflow execution aborted successfully."}` (HTTP 200 OK)

### 3.7 Real-Time Streaming Progress (SSE)
- **Route:** `GET /api/v1/orchestrator/workflows/{workflow_id}/events`
- **Summary:** Server-Sent Events (SSE) stream pushing task state changes and progress updates.
- **Event Types:**
  - `event: plan_created` (Emits `TaskPlanResponse`)
  - `event: task_started` (Emits `{"task_id": "...", "status": "RUNNING"}`)
  - `event: task_completed` (Emits `{"task_id": "...", "status": "COMPLETED", "duration_ms": ...}`)
  - `event: task_failed` (Emits `{"task_id": "...", "status": "FAILED", "reason": ...}`)
  - `event: workflow_completed` (Emits `WorkflowReportResponse`)
- **Transport:** `text/event-stream` with standard automatic reconnection.

---

## 4. Frontend UI Integration Workflow

The frontend introduces a new primary mode: `🧭 Research Orchestrator` (Tab button in `Header.jsx`).

### 4.1 UI Component Architecture:
1. `OrchestratorView.jsx`: Top-level orchestrator container.
2. `WorkflowSubmissionForm.jsx`: Intake form supporting free-text prompt, jurisdiction selector, date picker, and optional seed fields.
3. `DAGVisualizer.jsx`: Interactive SVG-based visualizer rendering task nodes, color-coded by state (`PENDING` gray, `RUNNING` blue pulse, `COMPLETED` green, `FAILED` red, `SKIPPED` amber).
4. `LiveExecutionTimeline.jsx`: Chronological execution log showing active subtasks, elapsed time, and thread status.
5. `EvidenceDrawer.jsx`: Slide-out panel allowing users to click any subtask node and inspect its raw retrieved statutory chunks and citations.
6. `SynthesisReportViewer.jsx`: Formatted view of the final 13-section report with printable PDF / Markdown export buttons and collapsible domain sections.

### 4.2 Non-Deceptive UI Invariants:
- The interface shall NEVER display a checkmark or report an unfinished task as completed.
- If a subtask fails or is skipped due to missing upstream context, the node renders in amber/red with an inspectable error tooltip.
- If a workflow times out, the partial report clearly indicates which domain workstreams are incomplete.

