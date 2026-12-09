"""Plan Validator for Phase 6 Multi-Source Orchestration.

Enforces execution governance bounds, verifies specialist mappings via SpecialistAdapterRegistry,
validates sovereign jurisdiction partitions, and prevents unconfirmed factual assumption leaks.
"""

import logging
from typing import List, Optional, Tuple

from backend.app.core.config import get_settings
from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.orchestrator import TaskNode, TaskPlan, TaskType
from backend.app.services.orchestration.adapter_registry import SpecialistAdapterRegistry

logger = logging.getLogger(__name__)


class PlanValidator:
    """Validates TaskPlans against architectural governance rules and specialist constraints."""

    def __init__(self, adapter_registry: Optional[SpecialistAdapterRegistry] = None) -> None:
        self.settings = get_settings()
        self.adapter_registry = adapter_registry or SpecialistAdapterRegistry()

    def validate_plan(self, plan: TaskPlan) -> Tuple[bool, List[str]]:
        """Perform comprehensive governance and boundary validation on a TaskPlan.
        
        Returns:
            Tuple of (is_valid: bool, validation_errors: List[str])
        """
        errors: List[str] = []

        # 1. Total task count governance
        max_tasks = getattr(self.settings, "ORCHESTRATOR_MAX_TASKS", 8)
        if plan.total_tasks > max_tasks:
            errors.append(
                f"Task count violation: plan has {plan.total_tasks} tasks, exceeding maximum allowable {max_tasks}."
            )

        # 2. DAG depth governance
        max_depth = getattr(self.settings, "ORCHESTRATOR_MAX_DAG_DEPTH", 3)
        if plan.dag_depth > max_depth:
            errors.append(
                f"DAG depth violation: plan has depth {plan.dag_depth}, exceeding maximum allowable {max_depth}."
            )

        # 3. Task-level validations
        seen_task_ids = set()
        for task in plan.tasks:
            # Task ID uniqueness
            if task.task_id in seen_task_ids:
                errors.append(f"Duplicate task_id detected: '{task.task_id}'.")
            seen_task_ids.add(task.task_id)

            # Specialist support check
            if not self.adapter_registry.supports_task_type(task.task_type):
                errors.append(
                    f"Unsupported task_type '{task.task_type.value}' in task '{task.task_id}'. "
                    f"No verified specialist adapter registered."
                )
            else:
                # Validate input payload via adapter
                try:
                    adapter = self.adapter_registry.get_adapter(task.task_type)
                    is_valid_input, err_msg = adapter.validate_inputs(task.input_context)
                    if not is_valid_input:
                        errors.append(f"Input validation failed for task '{task.task_id}': {err_msg}")
                except Exception as ex:
                    errors.append(f"Adapter validation error for task '{task.task_id}': {str(ex)}")

            # Sovereign Jurisdiction boundaries
            if plan.jurisdiction == JurisdictionMode.INDIA:
                if task.jurisdiction != JurisdictionMode.INDIA:
                    errors.append(
                        f"Jurisdiction contamination in task '{task.task_id}': workflow jurisdiction is INDIA, "
                        f"but task has '{task.jurisdiction.value}'."
                    )
            elif plan.jurisdiction == JurisdictionMode.INTERNATIONAL:
                if task.jurisdiction != JurisdictionMode.INTERNATIONAL:
                    errors.append(
                        f"Jurisdiction contamination in task '{task.task_id}': workflow jurisdiction is INTERNATIONAL, "
                        f"but task has '{task.jurisdiction.value}'."
                    )
            elif plan.jurisdiction == JurisdictionMode.COMPARATIVE:
                # Comparative workflow must preserve partition per task
                if task.jurisdiction not in [
                    JurisdictionMode.INDIA,
                    JurisdictionMode.INTERNATIONAL,
                    JurisdictionMode.COMPARATIVE,
                ]:
                    errors.append(
                        f"Invalid jurisdiction '{task.jurisdiction.value}' in comparative task '{task.task_id}'."
                    )

            # Conditional context integrity (prevent assumed facts)
            if task.task_type == TaskType.ABS_ASSESSMENT and task.conditional_context:
                cond = task.conditional_context
                is_known = cond.get("applicant_legal_status_known", False)
                branches = cond.get("branches", [])
                if not is_known and len(branches) < 2:
                    errors.append(
                        f"Conditional ABS task '{task.task_id}' has unconfirmed applicant status "
                        f"but lacks required domestic and foreign branches."
                    )

        # Mutate plan with validation state
        is_valid = len(errors) == 0
        plan.is_valid = is_valid
        plan.validation_errors = errors

        return is_valid, errors

