"""Top-level Orchestration Planner Service for Phase 6.1.

Coordinates query understanding, domain intent classification, subtask decomposition,
topological dependency planning, and plan governance validation.
Strictly limited to planning and validation: does NOT execute specialist subtasks.
"""

import logging
from typing import Any, Dict, Optional

from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.orchestrator import QueryUnderstandingResult, TaskPlan
from backend.app.services.orchestration.adapter_registry import SpecialistAdapterRegistry
from backend.app.services.orchestration.decomposer import QueryDecomposer
from backend.app.services.orchestration.planner import DependencyPlanner
from backend.app.services.orchestration.query_understanding import QueryUnderstandingService
from backend.app.services.orchestration.validator import PlanValidator

logger = logging.getLogger(__name__)


class OrchestrationPlannerService:
    """Entry point for query understanding and DAG task planning subsystem."""

    def __init__(
        self,
        understanding_service: Optional[QueryUnderstandingService] = None,
        decomposer: Optional[QueryDecomposer] = None,
        dependency_planner: Optional[DependencyPlanner] = None,
        validator: Optional[PlanValidator] = None,
        adapter_registry: Optional[SpecialistAdapterRegistry] = None,
    ) -> None:
        self.adapter_registry = adapter_registry or SpecialistAdapterRegistry()
        self.understanding_service = understanding_service or QueryUnderstandingService()
        self.decomposer = decomposer or QueryDecomposer()
        self.dependency_planner = dependency_planner or DependencyPlanner()
        self.validator = validator or PlanValidator(adapter_registry=self.adapter_registry)

    def plan_workflow(
        self,
        query: str,
        jurisdiction: Optional[JurisdictionMode] = None,
        as_of_date: Optional[str] = None,
        initial_context: Optional[Dict[str, Any]] = None,
    ) -> TaskPlan:
        """Analyze query and construct a validated, topologically ordered DAG execution plan.
        
        Note: Does NOT execute the generated subtasks.
        """
        logger.info("Beginning workflow planning for query: %s", query[:80])

        # Step 1: Semantic Query Understanding
        understanding = self.understanding_service.understand_query(
            query=query,
            requested_jurisdiction=jurisdiction,
            as_of_date=as_of_date,
            initial_context=initial_context,
        )

        # Step 2: Query Decomposition into Typed Subtasks
        tasks = self.decomposer.decompose(understanding)

        # Step 3: DAG Dependency Resolution & Cycle Detection
        plan = self.dependency_planner.build_plan(
            query=query,
            tasks=tasks,
            jurisdiction=understanding.jurisdiction,
        )

        # Step 4: Execution Governance & Boundary Validation
        is_valid, errors = self.validator.validate_plan(plan)
        if not is_valid:
            logger.warning("Plan validation generated %d issues: %s", len(errors), errors)

        return plan

    def understand_only(
        self,
        query: str,
        jurisdiction: Optional[JurisdictionMode] = None,
        as_of_date: Optional[str] = None,
        initial_context: Optional[Dict[str, Any]] = None,
    ) -> QueryUnderstandingResult:
        """Execute only the semantic query analysis and parameter extraction phase."""
        return self.understanding_service.understand_query(
            query=query,
            requested_jurisdiction=jurisdiction,
            as_of_date=as_of_date,
            initial_context=initial_context,
        )

    def get_adapter_registry(self) -> SpecialistAdapterRegistry:
        """Access the underlying specialist adapter registry."""
        return self.adapter_registry

