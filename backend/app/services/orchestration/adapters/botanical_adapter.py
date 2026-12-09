"""Specialist adapter for Botanical Entity Governance and Ambiguity Resolution.

Connects orchestration subtasks to BotanicalEntityGovernanceService.
"""

from typing import Any, Dict, Optional, Tuple

from backend.app.schemas.orchestrator import SpecialistServiceId
from backend.app.services.orchestration.adapters.base import BaseSpecialistAdapter


class BotanicalAdapter(BaseSpecialistAdapter):
    """Adapter for BotanicalEntityGovernanceService."""

    def __init__(self, service: Optional[Any] = None) -> None:
        self._service = service

    @property
    def service(self) -> Any:
        if self._service is None:
            from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService
            self._service = BotanicalEntityGovernanceService()
        return self._service

    @property
    def specialist_id(self) -> SpecialistServiceId:
        return SpecialistServiceId.BOTANICAL_GOVERNANCE

    @property
    def target_service_class(self) -> str:
        return "backend.app.services.botanical.entity_governance.BotanicalEntityGovernanceService"

    @property
    def target_method_name(self) -> str:
        return "resolve_term"

    def validate_inputs(self, input_context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Validate presence of a botanical term, ingredient name, or query."""
        if not input_context:
            return False, "Input context cannot be empty for botanical governance."

        term = input_context.get("term") or input_context.get("name") or input_context.get("query")
        if not term or not str(term).strip():
            return False, "Botanical governance requires a term, ingredient name, or query."
        return True, None

    def prepare_request(self, input_context: Dict[str, Any]) -> Dict[str, str]:
        """Construct validated input parameter for BotanicalEntityGovernanceService.resolve_term."""
        raw_term = input_context.get("term") or input_context.get("name") or input_context.get("query") or ""
        return {"term": str(raw_term).strip()}

    def execute(self, request: Dict[str, str], context: Optional[Any] = None) -> Any:
        """Invoke BotanicalEntityGovernanceService.resolve_term."""
        term = request.get("term", "")
        return self.service.resolve_term(term)

    def get_metadata(self) -> Dict[str, Any]:
        """Return audit metadata documenting the adapter contract."""
        return {
            "specialist_id": self.specialist_id.value,
            "target_service_class": self.target_service_class,
            "primary_method": "resolve_term",
            "supported_request_types": ["str (via term dictionary)"],
            "supported_response_types": ["List[BotanicalEntity]"],
            "limitations": [
                "Strictly enforces ADR-011: Never silently collapses multi-species ambiguities.",
                "Flags ambiguous botanical vernacular names (e.g., 'Brahmi' mapping to Bacopa monnieri and Centella asiatica).",
                "Indexes Sanskrit names, recognized synonyms, and accepted binomials.",
            ],
        }

