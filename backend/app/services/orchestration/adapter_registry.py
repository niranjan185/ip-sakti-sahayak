"""Specialist Adapter Registry for Phase 6 Multi-Source Orchestration.

Maintains canonical mappings from TaskType and SpecialistServiceId to verified adapter instances.
Enforces explicit registration and rejects unsupported or unknown specialist requests fail-closed.
"""

import logging
from typing import Any, Dict, List, Optional

from backend.app.schemas.orchestrator import SpecialistServiceId, TaskType
from backend.app.services.orchestration.adapters.abs_adapter import ABSAdapter
from backend.app.services.orchestration.adapters.base import BaseSpecialistAdapter
from backend.app.services.orchestration.adapters.botanical_adapter import BotanicalAdapter
from backend.app.services.orchestration.adapters.classical_adapter import ClassicalAdapter
from backend.app.services.orchestration.adapters.classification_adapter import ClassificationAdapter
from backend.app.services.orchestration.adapters.graph_adapter import GraphAdapter
from backend.app.services.orchestration.adapters.legal_rag_adapter import LegalRAGAdapter
from backend.app.services.orchestration.adapters.prior_art_adapter import PriorArtAdapter

logger = logging.getLogger(__name__)


class SpecialistAdapterRegistry:
    """Registry maintaining active specialist adapters and their task-type mappings."""

    def __init__(self) -> None:
        self._adapters_by_task_type: Dict[TaskType, BaseSpecialistAdapter] = {}
        self._adapters_by_service_id: Dict[SpecialistServiceId, BaseSpecialistAdapter] = {}
        self._initialize_default_adapters()

    def _initialize_default_adapters(self) -> None:
        """Instantiate and register all audited specialist adapters."""
        classification = ClassificationAdapter()
        abs_adapter = ABSAdapter()
        classical = ClassicalAdapter()
        prior_art = PriorArtAdapter()
        legal_rag = LegalRAGAdapter()
        botanical = BotanicalAdapter()
        graph = GraphAdapter()

        # Service ID mappings
        self._adapters_by_service_id[SpecialistServiceId.PRODUCT_CLASSIFIER] = classification
        self._adapters_by_service_id[SpecialistServiceId.PRODUCT_TAXONOMY] = classification
        self._adapters_by_service_id[SpecialistServiceId.ABS_ENGINE] = abs_adapter
        self._adapters_by_service_id[SpecialistServiceId.CLASSICAL_RETRIEVER] = classical
        self._adapters_by_service_id[SpecialistServiceId.PRIOR_ART_MATCHER] = prior_art
        self._adapters_by_service_id[SpecialistServiceId.LEGAL_RETRIEVER] = legal_rag
        self._adapters_by_service_id[SpecialistServiceId.BOTANICAL_GOVERNANCE] = botanical
        self._adapters_by_service_id[SpecialistServiceId.GRAPH_ENGINE] = graph

        # TaskType mappings
        self._adapters_by_task_type[TaskType.PRODUCT_CLASSIFICATION] = classification
        self._adapters_by_task_type[TaskType.LEGAL_RAG] = legal_rag
        self._adapters_by_task_type[TaskType.ABS_ASSESSMENT] = abs_adapter
        self._adapters_by_task_type[TaskType.CLASSICAL_FORMULATION] = classical
        self._adapters_by_task_type[TaskType.PRIOR_ART] = prior_art
        self._adapters_by_task_type[TaskType.INTERNATIONAL_LEGAL_RESEARCH] = legal_rag
        self._adapters_by_task_type[TaskType.COMPARATIVE_RESEARCH] = legal_rag
        self._adapters_by_task_type[TaskType.BOTANICAL_DISAMBIGUATION] = botanical

    def get_adapter(self, task_type: TaskType) -> BaseSpecialistAdapter:
        """Retrieve adapter for a given TaskType.
        
        Raises:
            KeyError: If task_type is unsupported or has no registered adapter.
        """
        if not isinstance(task_type, TaskType):
            try:
                task_type = TaskType(str(task_type))
            except ValueError:
                raise KeyError(f"Invalid or unrecognized TaskType: '{task_type}'")

        adapter = self._adapters_by_task_type.get(task_type)
        if adapter is None:
            raise KeyError(f"No specialist adapter registered for TaskType '{task_type.value}'")
        return adapter

    def get_adapter_by_service_id(self, service_id: SpecialistServiceId) -> BaseSpecialistAdapter:
        """Retrieve adapter for a given SpecialistServiceId.
        
        Raises:
            KeyError: If service_id is unsupported.
        """
        adapter = self._adapters_by_service_id.get(service_id)
        if adapter is None:
            raise KeyError(f"No specialist adapter registered for SpecialistServiceId '{service_id.value}'")
        return adapter

    def supports_task_type(self, task_type: Any) -> bool:
        """Check whether a given task type has a registered adapter."""
        try:
            if not isinstance(task_type, TaskType):
                task_type = TaskType(str(task_type))
            return task_type in self._adapters_by_task_type
        except (ValueError, KeyError):
            return False

    def list_adapters(self) -> Dict[str, Dict[str, Any]]:
        """Return audit metadata across all registered specialist adapters."""
        metadata: Dict[str, Dict[str, Any]] = {}
        for task_type, adapter in self._adapters_by_task_type.items():
            metadata[task_type.value] = {
                "task_type": task_type.value,
                "specialist_id": adapter.specialist_id.value,
                "target_service_class": adapter.target_service_class,
                "target_method_name": adapter.target_method_name,
                "adapter_details": adapter.get_metadata(),
            }
        return metadata

    def get_registered_task_types(self) -> List[TaskType]:
        """Return list of all supported TaskTypes."""
        return list(self._adapters_by_task_type.keys())

    def register_adapter(self, task_type: TaskType, adapter: BaseSpecialistAdapter) -> None:
        """Register or override an adapter for testing or specialized execution."""
        if not isinstance(task_type, TaskType):
            task_type = TaskType(str(task_type))
        self._adapters_by_task_type[task_type] = adapter
        if hasattr(adapter, "specialist_id"):
            self._adapters_by_service_id[adapter.specialist_id] = adapter

