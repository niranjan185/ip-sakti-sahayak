"""FastAPI endpoints for Phase 6 Agentic Multi-Source Orchestration & SSE Streaming.

Provides versioned REST endpoints and real-time Server-Sent Events (SSE) progress streaming:
- POST /api/v1/orchestrator/workflows — Initiate async research workflow (HTTP 202)
- GET  /api/v1/orchestrator/workflows/{id} — Overall workflow status and task counts
- GET  /api/v1/orchestrator/workflows/{id}/plan — Safe read-only DAG task plan
- GET  /api/v1/orchestrator/workflows/{id}/tasks — Task-level inspection & evidence count
- GET  /api/v1/orchestrator/workflows/{id}/report — Final synthesized GroundedResearchReport
- POST /api/v1/orchestrator/workflows/{id}/cancel — Cooperative workflow cancellation
- GET  /api/v1/orchestrator/workflows/{id}/events — Real-time SSE event stream
"""

import asyncio
from datetime import datetime, timezone
import json
import logging
import queue
from typing import Any, AsyncGenerator, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse, StreamingResponse

from backend.app.api.deps import get_current_principal
from backend.app.schemas.auth import AuthenticatedPrincipal
from backend.app.schemas.orchestrator import (
    CancelWorkflowResponse,
    CreateWorkflowRequest,
    CreateWorkflowResponse,
    TaskInspectionItem,
    TaskPlanResponse,
    WorkflowStatus,
    WorkflowStatusResponse,
)
from backend.app.services.orchestration.workflow_state import WorkflowCapacityExhaustedError
from backend.app.schemas.report import GroundedResearchReport
from backend.app.services.orchestration.execution_events import ExecutionEvent
from backend.app.services.orchestration.workflow_coordinator import (
    WorkflowCoordinator,
    get_workflow_coordinator,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/orchestrator", tags=["Multi-Source Orchestrator"])


# =============================================================================
# 1. Create Workflow
# =============================================================================
@router.post(
    "/workflows",
    response_model=CreateWorkflowResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Create and initiate an asynchronous multi-source research workflow",
)
def create_workflow(
    request: CreateWorkflowRequest,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    coordinator: WorkflowCoordinator = Depends(get_workflow_coordinator),
) -> CreateWorkflowResponse:
    """Intake complex user research inquiry, generate DAG plan, and start background workflow."""
    try:
        response = coordinator.create_workflow(request=request, owner_id=principal.user_id)
        return response
    except WorkflowCapacityExhaustedError as err:
        logger.warning("Workflow capacity exhausted: %s", err)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=str(err),
        )
    except ValueError as err:
        logger.warning("Invalid workflow request: %s", err)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(err),
        )
    except HTTPException:
        raise
    except Exception as err:
        logger.error("Unexpected error creating workflow: %s", err, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to initiate research workflow due to internal coordinator error.",
        )


# =============================================================================
# 2. Workflow Status
# =============================================================================
@router.get(
    "/workflows/{workflow_id}",
    response_model=WorkflowStatusResponse,
    summary="Get overall status and task completion summary for a workflow",
)
def get_workflow_status(
    workflow_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    coordinator: WorkflowCoordinator = Depends(get_workflow_coordinator),
) -> WorkflowStatusResponse:
    """Inspect workflow lifecycle progress, task completion counts, and error summaries."""
    resp = coordinator.get_status(workflow_id, owner_id=principal.user_id)
    if not resp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow '{workflow_id}' not found in active or cached workflows.",
        )
    return resp


# =============================================================================
# 3. Task Plan Inspection
# =============================================================================
@router.get(
    "/workflows/{workflow_id}/plan",
    response_model=TaskPlanResponse,
    summary="Inspect safe, read-only DAG task plan for a workflow",
)
def get_workflow_plan(
    workflow_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    coordinator: WorkflowCoordinator = Depends(get_workflow_coordinator),
) -> TaskPlanResponse:
    """Retrieve the validated DAG task plan, subtask objectives, and dependencies."""
    plan_resp = coordinator.get_plan(workflow_id, owner_id=principal.user_id)
    if not plan_resp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow '{workflow_id}' not found.",
        )
    return plan_resp


# =============================================================================
# 4. Task-Level Inspection
# =============================================================================
@router.get(
    "/workflows/{workflow_id}/tasks",
    response_model=List[TaskInspectionItem],
    summary="List individual task lifecycle statuses and evidence counts",
)
def get_workflow_tasks(
    workflow_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    coordinator: WorkflowCoordinator = Depends(get_workflow_coordinator),
) -> List[TaskInspectionItem]:
    """Retrieve fine-grained task execution statuses, attempts, and evidence counts."""
    tasks = coordinator.get_tasks(workflow_id, owner_id=principal.user_id)
    if tasks is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow '{workflow_id}' not found.",
        )
    return tasks


# =============================================================================
# 5. Final Report Retrieval
# =============================================================================
@router.get(
    "/workflows/{workflow_id}/report",
    response_model=GroundedResearchReport,
    summary="Retrieve final synthesized GroundedResearchReport once complete",
)
def get_workflow_report(
    workflow_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    coordinator: WorkflowCoordinator = Depends(get_workflow_coordinator),
) -> GroundedResearchReport:
    """Retrieve the authoritative 13-section grounded research report."""
    status_code, report = coordinator.get_report(workflow_id, owner_id=principal.user_id)

    if status_code == "NOT_FOUND":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow '{workflow_id}' not found.",
        )
    if status_code == "PENDING":
        return JSONResponse(
            status_code=status.HTTP_202_ACCEPTED,
            content={
                "status": "PENDING",
                "message": "Report synthesis is still in progress. Please poll status or stream events.",
            },
        )
    if status_code == "FAILED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Workflow terminated in FAILED status before report could be synthesized.",
        )

    return report


# =============================================================================
# 6. Cancel Workflow
# =============================================================================
@router.post(
    "/workflows/{workflow_id}/cancel",
    response_model=CancelWorkflowResponse,
    summary="Request cooperative cancellation of an active workflow",
)
def cancel_workflow(
    workflow_id: str,
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    coordinator: WorkflowCoordinator = Depends(get_workflow_coordinator),
) -> CancelWorkflowResponse:
    """Request cooperative cancellation; running tasks stop gracefully within 500ms."""
    cancel_resp = coordinator.cancel_workflow(workflow_id, owner_id=principal.user_id)
    if not cancel_resp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow '{workflow_id}' not found.",
        )
    return cancel_resp


# =============================================================================
# 7. Server-Sent Events (SSE) Progress Streaming
# =============================================================================
@router.get(
    "/workflows/{workflow_id}/events",
    summary="Stream real-time workflow lifecycle events via Server-Sent Events (SSE)",
)
async def stream_workflow_events(
    workflow_id: str,
    request: Request,
    last_event_id: Optional[int] = Query(default=None, description="Resume event stream after this sequence ID"),
    principal: AuthenticatedPrincipal = Depends(get_current_principal),
    coordinator: WorkflowCoordinator = Depends(get_workflow_coordinator),
) -> StreamingResponse:
    """Stream structured execution events (tasks, aggregation, synthesis) in real-time."""
    wf = coordinator.get_workflow(workflow_id, owner_id=principal.user_id)
    if not wf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow '{workflow_id}' not found.",
        )

    # Detect Last-Event-ID header or query param for durable resume
    resume_after_seq: Optional[int] = None
    hdr_id = request.headers.get("last-event-id")
    if hdr_id:
        try:
            resume_after_seq = int(hdr_id.strip())
        except ValueError:
            pass
    if resume_after_seq is None and last_event_id is not None:
        resume_after_seq = last_event_id

    async def event_generator() -> AsyncGenerator[str, None]:
        event_counter = resume_after_seq or 0

        # 1. Replay historical events from persistent store or in-memory state
        if coordinator.persistence_store:
            persisted_events = coordinator.persistence_store.get_events(
                workflow_id,
                owner_id=principal.user_id,
                after_seq=resume_after_seq,
            )
            for p_evt in persisted_events:
                seq = p_evt["event_seq"]
                event_counter = max(event_counter, seq)
                payload = json.dumps({
                    "workflow_id": p_evt["workflow_id"],
                    "event_type": p_evt["event_type"],
                    "timestamp": p_evt["created_at"],
                    "task_id": p_evt["task_id"],
                    "details": p_evt["details"],
                })
                yield f"id: {seq}\nevent: {p_evt['event_type']}\ndata: {payload}\n\n"
        else:
            with wf._lock:
                past_events = list(wf.events)
            for evt in past_events:
                event_counter += 1
                if resume_after_seq and event_counter <= resume_after_seq:
                    continue
                payload = json.dumps({
                    "workflow_id": evt.workflow_id,
                    "event_type": evt.event_type.value,
                    "timestamp": evt.timestamp.isoformat(),
                    "task_id": evt.task_id,
                    "details": evt.details,
                })
                yield f"id: {event_counter}\nevent: {evt.event_type.value}\ndata: {payload}\n\n"

        # If workflow has already completed, end stream cleanly
        if wf.is_terminal():
            return

        # 2. Live subscription queue
        live_queue: queue.Queue = queue.Queue(maxsize=100)

        def _on_event(evt: ExecutionEvent):
            if evt.workflow_id == workflow_id:
                try:
                    live_queue.put_nowait(evt)
                except queue.Full:
                    logger.warning("Live SSE queue full for workflow %s; dropping event", workflow_id)

        coordinator.event_bus.subscribe(_on_event)

        try:
            while True:
                # Detect client disconnect cleanly without cancelling workflow
                if await request.is_disconnected():
                    logger.info("SSE client disconnected from workflow %s", workflow_id)
                    break

                try:
                    # Non-blocking poll using run_in_executor to avoid blocking asyncio event loop
                    loop = asyncio.get_running_loop()
                    evt: Optional[ExecutionEvent] = await loop.run_in_executor(
                        None, lambda: live_queue.get(timeout=2.0)
                    )
                    if evt:
                        event_counter += 1
                        payload = json.dumps({
                            "workflow_id": evt.workflow_id,
                            "event_type": evt.event_type.value,
                            "timestamp": evt.timestamp.isoformat(),
                            "task_id": evt.task_id,
                            "details": evt.details,
                        })
                        yield f"id: {event_counter}\nevent: {evt.event_type.value}\ndata: {payload}\n\n"

                        if evt.event_type in (
                            "WORKFLOW_COMPLETED",
                            "WORKFLOW_FAILED",
                            "WORKFLOW_CANCELLED",
                            "WORKFLOW_TIMED_OUT",
                        ):
                            break
                except queue.Empty:
                    # Send periodic SSE heartbeat comment during idle periods
                    yield ": heartbeat\n\n"

                    # If workflow became terminal while waiting and queue is empty, close stream
                    if wf.is_terminal() and live_queue.empty():
                        break

        finally:
            coordinator.event_bus.unsubscribe(_on_event)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
