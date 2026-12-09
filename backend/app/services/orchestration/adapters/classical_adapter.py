"""Specialist adapter for Classical Formulation & Traditional Knowledge Retrieval.

Connects orchestration subtasks to ClassicalRetrievalService.
"""

from typing import Any, Dict, List, Optional, Tuple, Union

from backend.app.schemas.classical_retrieval import (
    ClassicalRetrievalFilter,
    ClassicalRetrievalRequest,
    FormulationComparisonRequest,
)
from backend.app.schemas.orchestrator import SpecialistServiceId
from backend.app.services.orchestration.adapters.base import BaseSpecialistAdapter


class ClassicalAdapter(BaseSpecialistAdapter):
    """Adapter for ClassicalRetrievalService."""

    def __init__(self, service: Optional[Any] = None) -> None:
        self._service = service

    @property
    def service(self) -> Any:
        if self._service is None:
            from backend.app.services.classical_retrieval.classical_retrieval_service import ClassicalRetrievalService
            self._service = ClassicalRetrievalService()
        return self._service

    @property
    def specialist_id(self) -> SpecialistServiceId:
        return SpecialistServiceId.CLASSICAL_RETRIEVER

    @property
    def target_service_class(self) -> str:
        return "backend.app.services.classical_retrieval.classical_retrieval_service.ClassicalRetrievalService"

    @property
    def target_method_name(self) -> str:
        return "retrieve"

    def validate_inputs(self, input_context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Validate presence of necessary classical retrieval parameters."""
        if not input_context:
            return False, "Input context cannot be empty for classical retrieval."

        is_comparison = "formulation_identifiers" in input_context
        if is_comparison:
            ids = input_context.get("formulation_identifiers")
            if not isinstance(ids, list) or len(ids) < 2:
                return False, "Formulation comparison requires a list of at least 2 formulation identifiers."
            return True, None

        has_query = bool(input_context.get("query") or input_context.get("formulation_name") or input_context.get("ingredient_names"))
        if not has_query:
            return False, "Classical retrieval requires a query, formulation name, or ingredient names."
        return True, None

    def prepare_request(
        self, input_context: Dict[str, Any]
    ) -> Union[ClassicalRetrievalRequest, FormulationComparisonRequest]:
        """Construct ClassicalRetrievalRequest or FormulationComparisonRequest from input context."""
        if "formulation_identifiers" in input_context:
            raw_ids = input_context["formulation_identifiers"]
            cleaned_ids = [str(item).strip() for item in raw_ids if str(item).strip()]
            return FormulationComparisonRequest(formulation_identifiers=cleaned_ids)

        query = str(input_context.get("query") or input_context.get("formulation_name") or "classical formulation").strip()
        formulation_name = input_context.get("formulation_name")
        if formulation_name:
            formulation_name = str(formulation_name).strip()

        ingredient_names: List[str] = []
        raw_ingredients = input_context.get("ingredient_names") or input_context.get("ingredients")
        if isinstance(raw_ingredients, list):
            for ing in raw_ingredients:
                if isinstance(ing, dict) and "name" in ing:
                    ingredient_names.append(str(ing["name"]).strip())
                elif isinstance(ing, str) and ing.strip():
                    ingredient_names.append(ing.strip())

        botanical_identifiers: List[str] = []
        raw_botanicals = input_context.get("botanical_identifiers")
        if isinstance(raw_botanicals, list):
            botanical_identifiers = [str(b).strip() for b in raw_botanicals if str(b).strip()]

        filters = None
        raw_filters = input_context.get("filters")
        if isinstance(raw_filters, dict):
            filters = ClassicalRetrievalFilter(
                dosage_form=raw_filters.get("dosage_form"),
                treatise=raw_filters.get("treatise"),
                min_ingredients=raw_filters.get("min_ingredients"),
                max_ingredients=raw_filters.get("max_ingredients"),
                volume=raw_filters.get("volume"),
            )

        return ClassicalRetrievalRequest(
            query=query,
            formulation_name=formulation_name,
            ingredient_names=ingredient_names,
            botanical_identifiers=botanical_identifiers,
            filters=filters,
        )

    def execute(
        self, request: Union[ClassicalRetrievalRequest, FormulationComparisonRequest], context: Optional[Any] = None
    ) -> Any:
        """Invoke ClassicalRetrievalService.retrieve or .compare."""
        if isinstance(request, FormulationComparisonRequest):
            return self.service.compare(request)
        return self.service.retrieve(request)

    def get_metadata(self) -> Dict[str, Any]:
        """Return audit metadata documenting the adapter contract."""
        return {
            "specialist_id": self.specialist_id.value,
            "target_service_class": self.target_service_class,
            "primary_method": "retrieve",
            "comparison_method": "compare",
            "supported_request_types": [
                "ClassicalRetrievalRequest",
                "FormulationComparisonRequest",
            ],
            "supported_response_types": [
                "ClassicalRetrievalResponse",
                "FormulationComparisonResponse",
            ],
            "limitations": [
                "Corpus currently contains verified First Schedule pharmacopoeial formulations.",
                "Non-exhaustive repository disclosure required on all outputs.",
                "TKDL and confidential community knowledge strictly excluded.",
            ],
        }

