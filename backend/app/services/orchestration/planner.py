"""Dependency Planner for Phase 6 Multi-Source Orchestration.

Constructs Directed Acyclic Graph (DAG) task structures, executes cycle detection
via Kahn's algorithm, calculates DAG dependency depth, and produces topologically sorted TaskPlans.
"""

from collections import deque
import logging
import time
from typing import Dict, List, Optional, Set, Tuple
import uuid

from backend.app.core.config import get_settings
from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.orchestrator import TaskNode, TaskPlan, TaskStatus

logger = logging.getLogger(__name__)


class DependencyPlanner:
    """Computes topological execution order, validates DAG acyclicity, and calculates graph depth."""

    def __init__(self) -> None:
        self.settings = get_settings()

    def build_plan(
        self,
        query: str,
        tasks: List[TaskNode],
        jurisdiction: JurisdictionMode = JurisdictionMode.INDIA,
        plan_id: Optional[str] = None,
    ) -> TaskPlan:
        """Construct a validated, topologically ordered TaskPlan from input task nodes.
        
        Raises:
            ValueError: If cycles, self-dependencies, or missing dependencies are detected.
        """
        start_time = time.perf_counter()
        plan_id = plan_id or f"plan-{uuid.uuid4().hex[:8]}"

        if not tasks:
            return TaskPlan(
                plan_id=plan_id,
                query=query,
                jurisdiction=jurisdiction,
                total_tasks=0,
                dag_depth=0,
                tasks=[],
                is_valid=True,
                validation_errors=[],
                planning_duration_ms=(time.perf_counter() - start_time) * 1000.0,
            )

        task_map: Dict[str, TaskNode] = {t.task_id: t for t in tasks}

        # 1. Validate dependency existence and self-dependency
        for task in tasks:
            for dep_id in task.dependencies:
                if dep_id == task.task_id:
                    raise ValueError(f"Self-dependency detected: Task '{task.task_id}' cannot depend on itself.")
                if dep_id not in task_map:
                    raise ValueError(
                        f"Missing dependency detected: Task '{task.task_id}' depends on non-existent task '{dep_id}'."
                    )

        # 2. Build adjacency list and compute in-degrees
        # edge: dep_id -> task_id (dep_id must complete before task_id can run)
        adj: Dict[str, List[str]] = {t.task_id: [] for t in tasks}
        in_degree: Dict[str, int] = {t.task_id: 0 for t in tasks}

        for task in tasks:
            for dep_id in task.dependencies:
                adj[dep_id].append(task.task_id)
                in_degree[task.task_id] += 1

        # 3. Kahn's Algorithm for cycle detection and topological sorting
        queue = deque([task_id for task_id, deg in in_degree.items() if deg == 0])
        topological_order: List[TaskNode] = []

        while queue:
            curr_id = queue.popleft()
            topological_order.append(task_map[curr_id])

            for neighbor_id in adj[curr_id]:
                in_degree[neighbor_id] -= 1
                if in_degree[neighbor_id] == 0:
                    queue.append(neighbor_id)

        # Check for cycles
        if len(topological_order) != len(tasks):
            cycle_tasks = [task_id for task_id, deg in in_degree.items() if deg > 0]
            raise ValueError(
                f"Cyclic dependency detected in task plan. Tasks involved in cycle: {cycle_tasks}."
            )

        # 4. Compute DAG depth (length of longest dependency path)
        depths: Dict[str, int] = {}
        for task in topological_order:
            if not task.dependencies:
                depths[task.task_id] = 1
            else:
                max_parent_depth = max(depths[dep_id] for dep_id in task.dependencies)
                depths[task.task_id] = max_parent_depth + 1

        dag_depth = max(depths.values()) if depths else 0

        # Mark status: root tasks without dependencies are READY, others PENDING
        for task in topological_order:
            if not task.dependencies:
                task.status = TaskStatus.READY
            else:
                task.status = TaskStatus.PENDING

        duration_ms = (time.perf_counter() - start_time) * 1000.0

        return TaskPlan(
            plan_id=plan_id,
            query=query,
            jurisdiction=jurisdiction,
            total_tasks=len(topological_order),
            dag_depth=dag_depth,
            tasks=topological_order,
            is_valid=True,
            validation_errors=[],
            planning_duration_ms=round(duration_ms, 2),
        )

