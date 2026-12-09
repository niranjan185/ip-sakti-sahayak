"""Phase 6 Agentic Multi-Source Orchestration subsystem."""

from backend.app.services.orchestration.adapter_registry import SpecialistAdapterRegistry
from backend.app.services.orchestration.cancellation import CancellationToken, WorkflowCancelledError
from backend.app.services.orchestration.decomposer import QueryDecomposer
from backend.app.services.orchestration.execution_context import TaskExecutionContext
from backend.app.services.orchestration.execution_engine import ExecutionEngine
from backend.app.services.orchestration.execution_events import (
    ExecutionEvent,
    ExecutionEventBus,
    ExecutionEventType,
)
from backend.app.services.orchestration.intent_classifier import IntentClassifier
from backend.app.services.orchestration.orchestration_service import OrchestrationPlannerService
from backend.app.services.orchestration.planner import DependencyPlanner
from backend.app.services.orchestration.query_understanding import QueryUnderstandingService
from backend.app.services.orchestration.result_validator import ResultValidationError, ResultValidator
from backend.app.services.orchestration.state_machine import IllegalStateTransitionError, TaskStateMachine
from backend.app.services.orchestration.task_executor import TaskExecutionResult, TaskExecutor
from backend.app.services.orchestration.task_scheduler import TaskScheduler
from backend.app.services.orchestration.claim_aligner import EvidenceClaimAligner
from backend.app.services.orchestration.conflict_detector import ConflictDetector
from backend.app.services.orchestration.deduplicator import EvidenceDeduplicator
from backend.app.services.orchestration.evidence_aggregator import EvidenceAggregator
from backend.app.services.orchestration.evidence_extractor import EvidenceExtractor
from backend.app.services.orchestration.provenance_validator import ProvenanceValidator
from backend.app.services.orchestration.temporal_validator import TemporalValidator
from backend.app.services.orchestration.validator import PlanValidator
from backend.app.services.orchestration.workflow_state import (
    TaskExecutionRecord,
    WorkflowCapacityExhaustedError,
    WorkflowState,
    WorkflowStateRegistry,
)
from backend.app.services.orchestration.citation_integrator import CitationIntegrator
from backend.app.services.orchestration.claim_selector import ClaimSelector
from backend.app.services.orchestration.report_composer import ReportComposer
from backend.app.services.orchestration.synthesis_engine import SynthesisEngine
from backend.app.services.orchestration.synthesis_validator import (
    SynthesisValidationResult,
    SynthesisValidator,
)
from backend.app.services.orchestration.uncertainty_handler import UncertaintyHandler
from backend.app.services.orchestration.workflow_coordinator import (
    WorkflowCoordinator,
    get_workflow_coordinator,
)

__all__ = [
    # Planning
    "SpecialistAdapterRegistry",
    "IntentClassifier",
    "QueryUnderstandingService",
    "QueryDecomposer",
    "DependencyPlanner",
    "PlanValidator",
    "OrchestrationPlannerService",
    # Execution & Lifecycle
    "ExecutionEngine",
    "TaskScheduler",
    "TaskExecutor",
    "TaskExecutionResult",
    "TaskStateMachine",
    "IllegalStateTransitionError",
    "CancellationToken",
    "WorkflowCancelledError",
    "TaskExecutionContext",
    "ResultValidator",
    "ResultValidationError",
    "WorkflowState",
    "TaskExecutionRecord",
    "WorkflowStateRegistry",
    "WorkflowCapacityExhaustedError",
    "ExecutionEvent",
    "ExecutionEventType",
    "ExecutionEventBus",
    # Aggregation & Reconciliation
    "EvidenceExtractor",
    "ProvenanceValidator",
    "TemporalValidator",
    "EvidenceDeduplicator",
    "ConflictDetector",
    "EvidenceClaimAligner",
    "EvidenceAggregator",
    # Synthesis & Reporting
    "ClaimSelector",
    "CitationIntegrator",
    "UncertaintyHandler",
    "ReportComposer",
    "SynthesisValidator",
    "SynthesisValidationResult",
    "SynthesisEngine",
    # Coordinator Facade
    "WorkflowCoordinator",
    "get_workflow_coordinator",
]
