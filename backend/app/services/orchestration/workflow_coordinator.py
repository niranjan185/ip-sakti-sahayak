"""Workflow coordinator facade connecting Phase 6 planning, execution, aggregation, and synthesis.

Coordinates the end-to-end lifecycle of multi-source orchestration workflows:
1. Validates intake queries and sovereign jurisdiction boundaries.
2. Generates validated Directed Acyclic Graph (DAG) task plans via OrchestrationPlannerService.
3. Dispatches DAG tasks asynchronously through ExecutionEngine without blocking the FastAPI event loop.
4. Aggregates and reconciles domain evidence via EvidenceAggregator.
5. Synthesizes citation-grounded research reports via SynthesisEngine.
6. Publishes lifecycle observability events to ExecutionEventBus for SSE streaming.
7. Enforces bounded capacity (50 workflows max) with active workflow protection.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Tuple
import uuid

from backend.app.core.config import get_settings
from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.evidence import AggregatedEvidencePackage
from backend.app.schemas.orchestrator import (
    CancelWorkflowResponse,
    CreateWorkflowRequest,
    CreateWorkflowResponse,
    QueryUnderstandingResult,
    TaskInspectionItem,
    TaskNode,
    TaskPlan,
    TaskPlanResponse,
    TaskStatus,
    TaskType,
    WorkflowStatus,
    WorkflowStatusResponse,
)
from backend.app.services.orchestration.workflow_state import (
    WorkflowCapacityExhaustedError,
    WorkflowState,
    WorkflowStateRegistry,
)
from backend.app.schemas.report import GroundedResearchReport
from backend.app.services.orchestration.cancellation import CancellationToken
from backend.app.services.orchestration.evidence_aggregator import EvidenceAggregator
from backend.app.services.orchestration.execution_engine import ExecutionEngine
from backend.app.services.orchestration.execution_events import (
    ExecutionEvent,
    ExecutionEventBus,
    ExecutionEventType,
)
from backend.app.services.orchestration.orchestration_service import OrchestrationPlannerService
from backend.app.services.orchestration.persistence import SQLiteWorkflowStateStore
from backend.app.services.orchestration.synthesis_engine import SynthesisEngine

logger = logging.getLogger(__name__)


class WorkflowCoordinator:
    """Master workflow coordinator and service facade for Phase 6 & Phase 8 API orchestration."""

    def __init__(
        self,
        planner: Optional[OrchestrationPlannerService] = None,
        execution_engine: Optional[ExecutionEngine] = None,
        evidence_aggregator: Optional[EvidenceAggregator] = None,
        synthesis_engine: Optional[SynthesisEngine] = None,
        state_registry: Optional[WorkflowStateRegistry] = None,
        event_bus: Optional[ExecutionEventBus] = None,
        persistence_store: Optional[SQLiteWorkflowStateStore] = None,
    ):
        settings = get_settings()
        self.persistence_store = persistence_store or (
            state_registry.persistence if state_registry and state_registry.persistence
            else SQLiteWorkflowStateStore()
        )
        self.state_registry = state_registry if state_registry is not None else WorkflowStateRegistry(
            persistence_store=self.persistence_store
        )
        if self.state_registry.persistence is None:
            self.state_registry.persistence = self.persistence_store

        self.event_bus = event_bus or ExecutionEventBus()
        self.default_principal = getattr(settings, "ORCHESTRATOR_DEFAULT_PRINCIPAL", "default_local_user")

        self.planner = planner or OrchestrationPlannerService()
        self.execution_engine = execution_engine or ExecutionEngine(
            state_registry=self.state_registry,
            event_bus=self.event_bus,
        )
        self.evidence_aggregator = evidence_aggregator or EvidenceAggregator()
        self.synthesis_engine = synthesis_engine or SynthesisEngine()

        # Dedicated background executor to run workflow lifecycles asynchronously
        max_workers = getattr(settings, "ORCHESTRATOR_MAX_WORKERS", 2)
        self._bg_executor = ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="orch-workflow")
        self._idempotency_cache: Dict[Tuple[str, str], str] = {}  # (owner_id, request_id) -> workflow_id
        self._is_shutting_down: bool = False

    def create_workflow(
        self,
        request: CreateWorkflowRequest,
        base_url: str = "/api/v1/orchestrator",
        owner_id: Optional[str] = None,
    ) -> CreateWorkflowResponse:
        """Validate input, generate DAG plan, register state, and launch async background execution."""
        if self._is_shutting_down:
            from fastapi import HTTPException
            raise HTTPException(
                status_code=503,
                detail="Application is shutting down. Cannot accept new workflows.",
            )

        effective_owner = owner_id or self.default_principal

        # 1. Idempotency Check (Persistent & Scoped Cache)
        if request.request_id:
            # Check SQLite persistent store first
            existing_id = None
            if self.persistence_store:
                existing_id = self.persistence_store.get_idempotent_workflow(effective_owner, request.request_id)
            if not existing_id:
                existing_id = self._idempotency_cache.get((effective_owner, request.request_id))

            if existing_id:
                existing_wf = self.state_registry.get(existing_id)
                if existing_wf is not None:
                    return CreateWorkflowResponse(
                        workflow_id=existing_id,
                        status=existing_wf.status,
                        status_url=f"{base_url}/workflows/{existing_id}",
                        events_url=f"{base_url}/workflows/{existing_id}/events",
                        report_url=f"{base_url}/workflows/{existing_id}/report",
                        created_at=existing_wf.created_at.isoformat(),
                    )

        # 2. Parse Evaluation Date if provided
        eval_date = None
        if request.evaluation_date:
            try:
                eval_date = date.fromisoformat(request.evaluation_date)
            except ValueError:
                raise ValueError(f"Invalid evaluation_date format '{request.evaluation_date}'. Expected YYYY-MM-DD.")

        # 3. Generate DAG Plan via Task 6.1 Planner
        plan = self.planner.plan_workflow(
            query=request.query,
            jurisdiction=request.jurisdiction,
            as_of_date=request.evaluation_date,
        )
        if not plan.is_valid:
            raise ValueError(f"Plan validation failed: {plan.validation_errors}")

        # 4. Generate Workflow Identifier & State
        workflow_id = f"wf-{uuid.uuid4().hex[:8]}"
        cancellation_token = CancellationToken()
        workflow = WorkflowState(
            workflow_id=workflow_id,
            plan=plan,
            cancellation_token=cancellation_token,
            owner_id=effective_owner,
            request_id=request.request_id,
        )

        # 5. Register in state registry & SQLite persistence
        self.state_registry.register(workflow)

        # Attach event listener to record events into workflow.events & SQLite
        def _record_event(evt: ExecutionEvent):
            if evt.workflow_id == workflow_id:
                if hasattr(workflow, "cancellation_token") and workflow.cancellation_token.reason == "Registry cleared":
                    self.event_bus.unsubscribe(_record_event)
                    return
                workflow.record_event(evt)
                if self.persistence_store:
                    try:
                        self.persistence_store.record_event(evt)
                    except Exception as ex:
                        logger.warning("Failed to persist event %s for %s: %s", evt.event_type, workflow_id, ex)
                if evt.event_type in (
                    ExecutionEventType.WORKFLOW_COMPLETED,
                    ExecutionEventType.WORKFLOW_FAILED,
                    ExecutionEventType.WORKFLOW_CANCELLED,
                ):
                    self.event_bus.unsubscribe(_record_event)
        self.event_bus.subscribe(_record_event)

        # Register idempotency key
        if request.request_id:
            self._idempotency_cache[(effective_owner, request.request_id)] = workflow_id
            if self.persistence_store:
                self.persistence_store.register_idempotency_key(
                    owner_id=effective_owner,
                    request_id=request.request_id,
                    workflow_id=workflow_id,
                )

        # 6. Launch asynchronous background execution
        self._bg_executor.submit(
            self._execute_workflow_lifecycle,
            workflow,
            plan,
            eval_date,
        )

        return CreateWorkflowResponse(
            workflow_id=workflow_id,
            status=WorkflowStatus.PENDING,
            status_url=f"{base_url}/workflows/{workflow_id}",
            events_url=f"{base_url}/workflows/{workflow_id}/events",
            report_url=f"{base_url}/workflows/{workflow_id}/report",
            created_at=workflow.created_at.isoformat(),
        )

    def _execute_workflow_lifecycle(
        self,
        workflow: WorkflowState,
        plan: TaskPlan,
        eval_date: Optional[date],
    ) -> None:
        """Complete background execution lifecycle: dispatch -> aggregate -> synthesize."""
        wf_id = workflow.workflow_id
        if workflow.cancellation_token.is_cancelled():
            return
        try:
            workflow.started_at = datetime.now(timezone.utc)
            self.event_bus.publish(
                ExecutionEvent(
                    workflow_id=wf_id,
                    event_type=ExecutionEventType.WORKFLOW_STARTED,
                    details={"total_tasks": plan.total_tasks, "query": plan.query},
                )
            )

            # Stage 1: Execute DAG tasks through ExecutionEngine
            self.execution_engine.execute_plan(plan=plan, workflow_id=wf_id, workflow=workflow)
            if workflow.cancellation_token.reason == "Registry cleared":
                return
            self.state_registry.persist(workflow)

            if workflow.cancellation_token.is_cancelled():
                if workflow.cancellation_token.reason == "Registry cleared":
                    return
                workflow.status = WorkflowStatus.CANCELLED
                workflow.completed_at = datetime.now(timezone.utc)
                self.state_registry.persist(workflow)
                self.event_bus.publish(
                    ExecutionEvent(
                        workflow_id=wf_id,
                        event_type=ExecutionEventType.WORKFLOW_CANCELLED,
                        details={"reason": workflow.cancellation_token.reason or "Cancelled by user"},
                    )
                )
                return

            if workflow.cancellation_token.reason == "Registry cleared":
                return

            # Keep workflow in RUNNING state during evidence aggregation and synthesis stages
            if workflow.status not in (WorkflowStatus.CANCELLED, WorkflowStatus.TIMED_OUT, WorkflowStatus.FAILED):
                workflow.status = WorkflowStatus.RUNNING
                self.state_registry.persist(workflow)

            # Stage 2: Evidence Aggregation & Cross-Source Reconciliation (Task 6.3)
            self.event_bus.publish(
                ExecutionEvent(
                    workflow_id=wf_id,
                    event_type=ExecutionEventType.EVIDENCE_AGGREGATION_STARTED,
                )
            )
            package = self.evidence_aggregator.aggregate_workflow(workflow, as_of_date=eval_date)
            if workflow.cancellation_token.reason == "Registry cleared":
                return
            workflow.set_evidence_package(package)
            self.state_registry.persist(workflow)
            self.event_bus.publish(
                ExecutionEvent(
                    workflow_id=wf_id,
                    event_type=ExecutionEventType.EVIDENCE_AGGREGATION_COMPLETED,
                    details={
                        "verified_evidence_count": len(package.verified_evidence),
                        "conflict_count": len(package.conflict_records),
                    },
                )
            )

            if workflow.cancellation_token.is_cancelled():
                if workflow.cancellation_token.reason == "Registry cleared":
                    return
                workflow.status = WorkflowStatus.CANCELLED
                workflow.completed_at = datetime.now(timezone.utc)
                self.state_registry.persist(workflow)
                return

            # Stage 3: Grounded Report Synthesis (Task 6.4)
            self.event_bus.publish(
                ExecutionEvent(
                    workflow_id=wf_id,
                    event_type=ExecutionEventType.SYNTHESIS_STARTED,
                )
            )
            report = self.synthesis_engine.synthesize_report(
                user_objective=plan.query,
                package=package,
                plan=plan,
                workflow_state=workflow,
                evaluation_date=eval_date,
            )
            workflow.set_report(report)
            self.state_registry.persist(workflow)
            self.event_bus.publish(
                ExecutionEvent(
                    workflow_id=wf_id,
                    event_type=ExecutionEventType.SYNTHESIS_COMPLETED,
                    details={"report_id": report.report_id, "overall_status": report.overall_status.value},
                )
            )

            # Stage 4: Terminal Workflow Transition
            workflow.completed_at = datetime.now(timezone.utc)
            if workflow.status not in (WorkflowStatus.CANCELLED, WorkflowStatus.TIMED_OUT):
                has_failures = bool(workflow.get_failed_tasks() or workflow.get_skipped_tasks())
                if has_failures:
                    workflow.status = WorkflowStatus.PARTIALLY_COMPLETED if package.verified_evidence else WorkflowStatus.FAILED
                else:
                    workflow.status = WorkflowStatus.COMPLETED

            self.state_registry.persist(workflow)
            term_evt = (
                ExecutionEventType.WORKFLOW_COMPLETED
                if workflow.status in (WorkflowStatus.COMPLETED, WorkflowStatus.PARTIALLY_COMPLETED)
                else ExecutionEventType.WORKFLOW_FAILED
            )
            self.event_bus.publish(
                ExecutionEvent(
                    workflow_id=wf_id,
                    event_type=term_evt,
                    details={"final_status": workflow.status.value},
                )
            )

        except Exception as exc:
            if hasattr(workflow, "cancellation_token") and workflow.cancellation_token.reason == "Registry cleared":
                return
            logger.error("Workflow '%s' encountered execution error: %s", wf_id, exc, exc_info=True)
            workflow.status = WorkflowStatus.FAILED
            workflow.error_summary = str(exc)
            workflow.completed_at = datetime.now(timezone.utc)
            self.state_registry.persist(workflow)
            self.event_bus.publish(
                ExecutionEvent(
                    workflow_id=wf_id,
                    event_type=ExecutionEventType.WORKFLOW_FAILED,
                    details={"error": str(exc)},
                )
            )

    # -------------------------------------------------------------------------
    # Inspection & Lifecycle Facade Methods
    # -------------------------------------------------------------------------

    def get_workflow(self, workflow_id: str, owner_id: Optional[str] = None) -> Optional[WorkflowState]:
        """Fetch raw WorkflowState by ID with owner isolation."""
        return self.state_registry.get(workflow_id, owner_id=owner_id)

    def get_status(self, workflow_id: str, owner_id: Optional[str] = None) -> Optional[WorkflowStatusResponse]:
        """Produce structured WorkflowStatusResponse with owner isolation."""
        wf = self.state_registry.get(workflow_id, owner_id=owner_id)
        if not wf:
            return None

        total = len(wf.task_states)
        completed = len(wf.get_completed_tasks())
        failed = len(wf.get_failed_tasks())
        skipped = len(wf.get_skipped_tasks())
        running = sum(1 for rec in wf.task_states.values() if rec.status == TaskStatus.RUNNING)
        clarification = sum(1 for rec in wf.task_states.values() if rec.status == TaskStatus.NEEDS_CLARIFICATION)

        progress = (completed / total * 100.0) if total > 0 else 0.0

        return WorkflowStatusResponse(
            workflow_id=wf.workflow_id,
            status=wf.status,
            created_at=wf.created_at.isoformat(),
            started_at=wf.started_at.isoformat() if wf.started_at else None,
            completed_at=wf.completed_at.isoformat() if wf.completed_at else None,
            progress_percent=round(progress, 1),
            total_tasks=total,
            completed_tasks=completed,
            running_tasks=running,
            failed_tasks=failed,
            skipped_tasks=skipped,
            clarification_tasks=clarification,
            error_summary=wf.error_summary,
        )

    def get_plan(self, workflow_id: str, owner_id: Optional[str] = None) -> Optional[TaskPlanResponse]:
        """Produce safe, read-only TaskPlanResponse with owner isolation."""
        wf = self.state_registry.get(workflow_id, owner_id=owner_id)
        if not wf:
            return None

        plan = wf.plan
        safe_tasks = []
        for t in plan.tasks:
            rec = wf.task_states.get(t.task_id)
            current_status = rec.status if rec else t.status
            safe_tasks.append({
                "task_id": t.task_id,
                "task_type": t.task_type.value,
                "objective": t.objective,
                "specialist": t.specialist.value,
                "jurisdiction": t.jurisdiction.value,
                "dependencies": t.dependencies,
                "status": current_status.value,
            })

        return TaskPlanResponse(
            plan_id=plan.plan_id,
            workflow_id=wf.workflow_id,
            query=plan.query,
            jurisdiction=plan.jurisdiction,
            total_tasks=plan.total_tasks,
            dag_depth=plan.dag_depth,
            tasks=safe_tasks,
            is_valid=plan.is_valid,
        )

    def get_tasks(self, workflow_id: str, owner_id: Optional[str] = None) -> Optional[List[TaskInspectionItem]]:
        """Produce task inspection list with owner isolation."""
        wf = self.state_registry.get(workflow_id, owner_id=owner_id)
        if not wf:
            return None

        items = []
        for t in wf.plan.tasks:
            rec = wf.task_states.get(t.task_id)
            ev_count = len(rec.evidence_items) if rec else 0
            items.append(
                TaskInspectionItem(
                    task_id=t.task_id,
                    task_type=t.task_type,
                    specialist=t.specialist,
                    objective=t.objective,
                    status=rec.status if rec else t.status,
                    dependencies=t.dependencies,
                    attempt_count=rec.attempt_count if rec else 0,
                    failure_reason=rec.failure_reason if rec else None,
                    evidence_count=ev_count,
                )
            )
        return items

    def get_report(self, workflow_id: str, owner_id: Optional[str] = None) -> Tuple[str, Optional[GroundedResearchReport]]:
        """Return (status_code, report) tuple for final report inspection with owner isolation.
        
        status_code in ['READY', 'PENDING', 'NOT_FOUND', 'FAILED']
        """
        wf = self.state_registry.get(workflow_id, owner_id=owner_id)
        if not wf:
            return ("NOT_FOUND", None)

        report = wf.get_report()
        if report is not None:
            return ("READY", report)

        if wf.is_active():
            return ("PENDING", None)

        if wf.status == WorkflowStatus.FAILED:
            return ("FAILED", None)

        return ("PENDING", None)

    def cancel_workflow(self, workflow_id: str, owner_id: Optional[str] = None) -> Optional[CancelWorkflowResponse]:
        """Request cooperative cancellation of an active workflow with owner isolation."""
        wf = self.state_registry.get(workflow_id, owner_id=owner_id)
        if not wf:
            return None

        wf.cancellation_token.cancel("User cancelled workflow via API")
        wf.status = WorkflowStatus.CANCELLED
        wf.completed_at = datetime.now(timezone.utc)
        self.state_registry.persist(wf)

        self.event_bus.publish(
            ExecutionEvent(
                workflow_id=wf.workflow_id,
                event_type=ExecutionEventType.WORKFLOW_CANCEL_REQUESTED,
                details={"reason": "Explicit cancellation request received via API"},
            )
        )

        return CancelWorkflowResponse(
            workflow_id=wf.workflow_id,
            status=wf.status,
            is_cancelled=wf.cancellation_token.is_cancelled(),
            message="Cooperative cancellation requested. Running tasks will stop safely.",
        )

    def recover_interrupted_workflows(self) -> Dict[str, int]:
        """Execute deterministic crash recovery for interrupted workflows upon startup."""
        if self.persistence_store:
            return self.persistence_store.recover_interrupted_workflows()
        return {"recovered_workflows": 0, "recovered_tasks": 0}

    def prune_expired_workflows(self, retention_days: Optional[int] = None) -> Dict[str, int]:
        """Execute 7-day TTL retention pruning of completed/terminal workflows."""
        if self.persistence_store:
            return self.persistence_store.prune_expired_workflows(retention_days=retention_days)
        return {"pruned_workflows": 0, "pruned_idempotency": 0}

    def shutdown(self, wait_seconds: Optional[float] = None) -> Dict[str, Any]:
        """Gracefully drain and shut down workflow execution infrastructure."""
        self._is_shutting_down = True
        settings = get_settings()
        timeout = wait_seconds if wait_seconds is not None else getattr(settings, "SHUTDOWN_GRACE_PERIOD_SECONDS", 5.0)

        cancelled_count = 0
        with self.state_registry._lock:
            store_dict = getattr(self.state_registry, "_store", getattr(self.state_registry, "_states", {}))
            for wf in list(store_dict.values()):
                if wf.status in (WorkflowStatus.PENDING, WorkflowStatus.RUNNING):
                    try:
                        wf.cancellation_token.cancel("Application shutting down")
                        wf.status = WorkflowStatus.CANCELLED
                        wf.completed_at = datetime.now(timezone.utc)
                        self.state_registry.persist(wf)
                        cancelled_count += 1
                    except Exception as ex:
                        logger.warning("Error cancelling active workflow %s during shutdown: %s", wf.workflow_id, ex)

        if hasattr(self, "_bg_executor") and self._bg_executor:
            try:
                self._bg_executor.shutdown(wait=False, cancel_futures=True)
                logger.info("Workflow coordinator background executor drained successfully.")
            except Exception as exc:
                logger.warning("Error shutting down coordinator executor: %s", exc)

        return {"cancelled_workflows": cancelled_count, "shut_down": True}


# Singleton instance accessor
_coordinator_instance: Optional[WorkflowCoordinator] = None


def get_workflow_coordinator() -> WorkflowCoordinator:
    """Return shared application singleton WorkflowCoordinator."""
    global _coordinator_instance
    if _coordinator_instance is None:
        _coordinator_instance = WorkflowCoordinator()
    return _coordinator_instance


def reset_workflow_coordinator() -> None:
    """Reset shared coordinator singleton (primarily for testing and clean lifecycles)."""
    global _coordinator_instance
    _coordinator_instance = None
