"""Specialist adapter for Product and Formulation Classification.

Connects orchestration subtasks to DiagnosticDecisionTreeEngine and ProductTaxonomyService.
"""

from typing import Any, Dict, Optional, Tuple

from backend.app.schemas.orchestrator import SpecialistServiceId
from backend.app.schemas.product_classification import (
    DiagnosticResponse,
    DiagnosticSubmissionRequest,
)
from backend.app.services.orchestration.adapters.base import BaseSpecialistAdapter


class ClassificationAdapter(BaseSpecialistAdapter):
    """Adapter for DiagnosticDecisionTreeEngine."""

    def __init__(self, service: Optional[Any] = None) -> None:
        self._service = service

    @property
    def service(self) -> Any:
        if self._service is None:
            from backend.app.services.classification.decision_tree import DiagnosticDecisionTreeEngine
            self._service = DiagnosticDecisionTreeEngine()
        return self._service

    @property
    def specialist_id(self) -> SpecialistServiceId:
        return SpecialistServiceId.PRODUCT_CLASSIFIER

    @property
    def target_service_class(self) -> str:
        return "backend.app.services.classification.decision_tree.DiagnosticDecisionTreeEngine"

    @property
    def target_method_name(self) -> str:
        return "diagnose"

    def validate_inputs(self, input_context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Validate presence of classification parameters or query context."""
        if not input_context:
            return False, "Input context cannot be empty for classification."
        has_answers = "answers" in input_context or "query" in input_context or "formulation_name" in input_context
        if not has_answers:
            return False, "Classification requires either diagnostic questionnaire answers, a query, or a formulation name."
        return True, None

    def prepare_request(self, input_context: Dict[str, Any]) -> DiagnosticSubmissionRequest:
        """Construct DiagnosticSubmissionRequest with answers dict from input context."""
        if "answers" in input_context and isinstance(input_context["answers"], dict):
            return DiagnosticSubmissionRequest(answers=dict(input_context["answers"]))

        # Build answers mapping from context or heuristics
        answers: Dict[str, str] = {}
        query = str(input_context.get("query", "")).lower()
        form_name = str(input_context.get("formulation_name", "")).lower()
        combined_text = f"{query} {form_name}"

        # 1. q_primary_purpose
        if any(w in combined_text for w in ["cosmetic", "beauty", "skin care", "grooming", "soap"]):
            answers["q_primary_purpose"] = "topical_beauty"
        elif any(w in combined_text for w in ["food", "supplement", "dietary", "nutraceutical", "fssai"]):
            answers["q_primary_purpose"] = "dietary_food"
        else:
            answers["q_primary_purpose"] = "therapeutic_cure"

        # 2. q_classical_composition
        if any(w in combined_text for w in ["proprietary", "patent", "modified", "syrup", "innovative"]):
            answers["q_classical_composition"] = "modified_or_new_combination"
        elif any(w in combined_text for w in ["classical", "samhita", "treatise", "churna", "ghrita", "taila", "bhasma"]):
            answers["q_classical_composition"] = "exact_classical_text"
        else:
            answers["q_classical_composition"] = "unsure"

        # 3. q_ingredient_standardization
        if any(w in combined_text for w in ["purified", "fraction", "standardized", "marker"]):
            answers["q_ingredient_standardization"] = "standardized_purified_fractions"
        elif any(w in combined_text for w in ["extract", "hydroalcoholic"]):
            answers["q_ingredient_standardization"] = "aqueous_or_hydroalcoholic_extract"
        else:
            answers["q_ingredient_standardization"] = "traditional_crude_processing"

        # 4. q_claims_and_route
        if any(w in combined_text for w in ["injection", "parenteral"]):
            answers["q_claims_and_route"] = "parenteral_injection"
        elif any(w in combined_text for w in ["proprietary", "new indication", "novel", "cure"]):
            answers["q_claims_and_route"] = "new_medical_indication"
        elif any(w in combined_text for w in ["wellness", "cosmetic", "beauty"]):
            answers["q_claims_and_route"] = "general_wellness_or_beauty"
        else:
            answers["q_claims_and_route"] = "textual_indications_oral_topical"

        return DiagnosticSubmissionRequest(answers=answers)

    def execute(self, request: DiagnosticSubmissionRequest, context: Optional[Any] = None) -> DiagnosticResponse:
        """Invoke DiagnosticDecisionTreeEngine.diagnose."""
        return self.service.diagnose(request)

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "specialist_id": self.specialist_id.value,
            "target_service_class": self.target_service_class,
            "target_method": self.target_method_name,
            "input_type": "DiagnosticSubmissionRequest",
            "output_type": "DiagnosticResponse",
            "validation_requirements": "Requires diagnostic answers mapping (q_primary_purpose, q_classical_composition, etc.) or query context",
            "known_limitations": "Deterministic 4-question decision tree; free-text queries require heuristic signal extraction",
            "safe_for_orchestration": True,
        }
