"""Specialist adapter for Legal Knowledge Graph Engine & Traversal.

Connects orchestration subtasks to GraphEngine.
"""

from typing import Any, Dict, List, Optional, Tuple

from backend.app.schemas.graph_api import BoundedTraversalRequest
from backend.app.schemas.orchestrator import SpecialistServiceId
from backend.app.services.orchestration.adapters.base import BaseSpecialistAdapter


class GraphAdapter(BaseSpecialistAdapter):
    """Adapter for GraphEngine."""

    def __init__(self, service: Optional[Any] = None) -> None:
        self._service = service

    @property
    def service(self) -> Any:
        if self._service is None:
            from backend.app.services.graph.engine import GraphEngine
            self._service = GraphEngine()
        return self._service

    @property
    def specialist_id(self) -> SpecialistServiceId:
        return SpecialistServiceId.GRAPH_ENGINE

    @property
    def target_service_class(self) -> str:
        return "backend.app.services.graph.engine.GraphEngine"

    @property
    def target_method_name(self) -> str:
        return "traverse"

    def validate_inputs(self, input_context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Validate presence of start node ID and max_depth <= 2 bound."""
        if not input_context:
            return False, "Input context cannot be empty for graph traversal."

        start_id = (
            input_context.get("start_node_id")
            or input_context.get("node_id")
            or input_context.get("subject_id")
            or input_context.get("entity_id")
        )
        if not start_id or not str(start_id).strip():
            return False, "Graph traversal requires a start_node_id or entity_id."

        max_depth = input_context.get("max_depth", 1)
        try:
            depth_val = int(max_depth)
            if depth_val > 2:
                return False, f"Graph traversal max_depth cannot exceed 2 (requested: {depth_val})."
            if depth_val < 1:
                return False, f"Graph traversal max_depth must be at least 1 (requested: {depth_val})."
        except (ValueError, TypeError):
            return False, f"Invalid max_depth value: {max_depth}"

        return True, None

    def prepare_request(self, input_context: Dict[str, Any]) -> BoundedTraversalRequest:
        """Construct BoundedTraversalRequest from input context."""
        start_id = str(
            input_context.get("start_node_id")
            or input_context.get("node_id")
            or input_context.get("subject_id")
            or input_context.get("entity_id")
        ).strip()

        max_depth = int(input_context.get("max_depth", 1))
        max_depth = max(1, min(2, max_depth))

        direction = str(input_context.get("direction", "both")).lower()
        if direction not in ["out", "in", "both"]:
            direction = "both"

        edge_types = input_context.get("edge_types")
        if isinstance(edge_types, list):
            edge_types = [str(e).strip() for e in edge_types if str(e).strip()]
        else:
            edge_types = None

        node_types = input_context.get("node_types")
        if isinstance(node_types, list):
            node_types = [str(n).strip() for n in node_types if str(n).strip()]
        else:
            node_types = None

        as_of_date = input_context.get("as_of_date")
        if as_of_date:
            as_of_date = str(as_of_date).strip()

        return BoundedTraversalRequest(
            start_node_id=start_id,
            max_depth=max_depth,
            direction=direction,
            edge_types=edge_types,
            node_types=node_types,
            as_of_date=as_of_date,
        )

    def execute(self, request: BoundedTraversalRequest, context: Optional[Any] = None) -> Any:
        """Invoke GraphEngine.traverse."""
        return self.service.traverse(
            start_node_id=request.start_node_id,
            max_depth=request.max_depth,
            direction=request.direction,
            edge_types=request.edge_types,
            node_types=request.node_types,
            as_of_date=request.as_of_date,
        )

    def get_metadata(self) -> Dict[str, Any]:
        """Return audit metadata documenting the adapter contract."""
        return {
            "specialist_id": self.specialist_id.value,
            "target_service_class": self.target_service_class,
            "primary_method": "traverse",
            "amendments_method": "get_amendments",
            "supported_request_types": ["BoundedTraversalRequest"],
            "supported_response_types": ["BoundedTraversalResponse"],
            "limitations": [
                "Strict max_depth <= 2 bound enforced at request and schema levels.",
                "Zero internal database paths or connection strings leaked.",
                "Documentary provenance attached to all verified canonical edges.",
            ],
        }

