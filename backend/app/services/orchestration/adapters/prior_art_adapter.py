"""Specialist adapter for Prior-Art Evidentiary Matcher.

Connects orchestration subtasks to PriorArtRetrievalService.
"""

from typing import Any, Dict, List, Optional, Tuple

from backend.app.schemas.orchestrator import SpecialistServiceId
from backend.app.schemas.prior_art import (
    PriorArtMatchRequest,
    ProposedFormulationInput,
    ProposedIngredientInput,
)
from backend.app.services.orchestration.adapters.base import BaseSpecialistAdapter


class PriorArtAdapter(BaseSpecialistAdapter):
    """Adapter for PriorArtRetrievalService."""

    def __init__(self, service: Optional[Any] = None) -> None:
        self._service = service

    @property
    def service(self) -> Any:
        if self._service is None:
            from backend.app.services.prior_art.prior_art_retrieval_service import PriorArtRetrievalService
            self._service = PriorArtRetrievalService()
        return self._service

    @property
    def specialist_id(self) -> SpecialistServiceId:
        return SpecialistServiceId.PRIOR_ART_MATCHER

    @property
    def target_service_class(self) -> str:
        return "backend.app.services.prior_art.prior_art_retrieval_service.PriorArtRetrievalService"

    @property
    def target_method_name(self) -> str:
        return "match_prior_art"

    def validate_inputs(self, input_context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Validate presence of proposed formulation or ingredient details."""
        if not input_context:
            return False, "Input context cannot be empty for prior-art matching."

        has_formulation = "proposed_formulation" in input_context
        has_ingredients = "ingredients" in input_context or "ingredient_names" in input_context
        has_query = "query" in input_context or "formulation_name" in input_context

        if not (has_formulation or has_ingredients or has_query):
            return False, "Prior-art matching requires proposed formulation details, ingredient list, or query context."
        return True, None

    def prepare_request(self, input_context: Dict[str, Any]) -> PriorArtMatchRequest:
        """Construct PriorArtMatchRequest from input context."""
        raw_form = input_context.get("proposed_formulation", {})
        if not isinstance(raw_form, dict):
            raw_form = {}

        form_name = raw_form.get("formulation_name") or input_context.get("formulation_name")
        modality = raw_form.get("modality") or input_context.get("modality") or input_context.get("dosage_form")
        claimed_indication = raw_form.get("claimed_indication") or input_context.get("indication")
        research_ctx = raw_form.get("research_context") or input_context.get("query")

        # Parse ingredients
        ingredients_list: List[ProposedIngredientInput] = []
        raw_ings = raw_form.get("ingredients") or input_context.get("ingredients") or input_context.get("ingredient_names") or []

        if isinstance(raw_ings, list):
            for ing in raw_ings:
                if isinstance(ing, dict):
                    name = str(ing.get("name") or ing.get("sanskrit_name") or "").strip()
                    if name:
                        ingredients_list.append(
                            ProposedIngredientInput(
                                name=name,
                                sanskrit_name=ing.get("sanskrit_name"),
                                botanical_name=ing.get("botanical_name"),
                                plant_part=ing.get("plant_part"),
                                quantity_or_proportion=ing.get("quantity_or_proportion") or ing.get("proportion"),
                                ratio=ing.get("ratio"),
                                is_optional=bool(ing.get("is_optional", False)),
                                notes=ing.get("notes"),
                            )
                        )
                elif isinstance(ing, str) and ing.strip():
                    ingredients_list.append(ProposedIngredientInput(name=ing.strip()))

        proposed_input = ProposedFormulationInput(
            formulation_name=str(form_name).strip() if form_name else None,
            ingredients=ingredients_list,
            modality=str(modality).strip() if modality else None,
            claimed_indication=str(claimed_indication).strip() if claimed_indication else None,
            research_context=str(research_ctx).strip() if research_ctx else None,
        )

        max_candidates = int(input_context.get("max_candidates", 5))
        min_overlap = float(input_context.get("min_overlap_threshold", 0.0))

        return PriorArtMatchRequest(
            proposed_formulation=proposed_input,
            max_candidates=max(1, min(20, max_candidates)),
            min_overlap_threshold=max(0.0, min(1.0, min_overlap)),
        )

    def execute(self, request: PriorArtMatchRequest, context: Optional[Any] = None) -> Any:
        """Invoke PriorArtRetrievalService.match_prior_art."""
        return self.service.match_prior_art(request)

    def get_metadata(self) -> Dict[str, Any]:
        """Return audit metadata documenting the adapter contract."""
        return {
            "specialist_id": self.specialist_id.value,
            "target_service_class": self.target_service_class,
            "primary_method": "match_prior_art",
            "supported_request_types": ["PriorArtMatchRequest"],
            "supported_response_types": ["PriorArtMatchResponse"],
            "limitations": [
                "Does NOT issue legal patentability determinations or novelty adjudications.",
                "Provides informational prior-art similarity evidence only.",
                "Enforces directional overlap scoring S(A, B) = |I_A ∩ I_B| / |I_A|.",
            ],
        }

