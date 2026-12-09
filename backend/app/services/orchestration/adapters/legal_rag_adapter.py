"""Specialist adapter for Statutory and Regulatory Legal Retrieval (Vector RAG).

Connects orchestration subtasks to LegalRetriever.
"""

from typing import Any, Dict, Optional, Tuple

from backend.app.core.constants import JurisdictionMode
from backend.app.schemas.orchestrator import SpecialistServiceId
from backend.app.schemas.retrieval import RetrievalRequest
from backend.app.services.orchestration.adapters.base import BaseSpecialistAdapter


class LegalRAGAdapter(BaseSpecialistAdapter):
    """Adapter for LegalRetriever."""

    def __init__(self, service: Optional[Any] = None) -> None:
        self._service = service

    @property
    def service(self) -> Any:
        if self._service is None:
            from backend.app.services.retrieval.retriever import LegalRetriever
            self._service = LegalRetriever()
        return self._service

    @property
    def specialist_id(self) -> SpecialistServiceId:
        return SpecialistServiceId.LEGAL_RETRIEVER

    @property
    def target_service_class(self) -> str:
        return "backend.app.services.retrieval.retriever.LegalRetriever"

    @property
    def target_method_name(self) -> str:
        return "retrieve"

    def validate_inputs(self, input_context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Validate presence and length of query and valid jurisdiction."""
        if not input_context:
            return False, "Input context cannot be empty for legal retrieval."

        query = str(input_context.get("query", "")).strip()
        if len(query) < 3:
            return False, "Legal retrieval query must be at least 3 characters long."

        jurisdiction = input_context.get("jurisdiction", JurisdictionMode.INDIA)
        if isinstance(jurisdiction, str):
            try:
                JurisdictionMode(jurisdiction.upper())
            except ValueError:
                return False, f"Invalid jurisdiction mode '{jurisdiction}'. Must be INDIA, INTERNATIONAL, or COMPARATIVE."

        return True, None

    def prepare_request(self, input_context: Dict[str, Any]) -> RetrievalRequest:
        """Construct RetrievalRequest from input context."""
        query = str(input_context.get("query", "")).strip()

        raw_jur = input_context.get("jurisdiction", JurisdictionMode.INDIA)
        if isinstance(raw_jur, JurisdictionMode):
            jurisdiction = raw_jur
        else:
            try:
                jurisdiction = JurisdictionMode(str(raw_jur).upper())
            except ValueError:
                jurisdiction = JurisdictionMode.INDIA

        top_k = int(input_context.get("top_k", 5))
        top_k = max(1, min(50, top_k))

        doc_filter = input_context.get("document_id_filter")
        struct_filter = input_context.get("structure_type_filter")
        prod_cat = input_context.get("product_category")

        return RetrievalRequest(
            query=query,
            jurisdiction=jurisdiction,
            top_k=top_k,
            document_id_filter=str(doc_filter).strip() if doc_filter else None,
            structure_type_filter=str(struct_filter).strip() if struct_filter else None,
            product_category=str(prod_cat).strip() if prod_cat else None,
        )

    def execute(self, request: RetrievalRequest, context: Optional[Any] = None) -> Any:
        """Invoke LegalRetriever.retrieve."""
        return self.service.retrieve(request)

    def get_metadata(self) -> Dict[str, Any]:
        """Return audit metadata documenting the adapter contract."""
        return {
            "specialist_id": self.specialist_id.value,
            "target_service_class": self.target_service_class,
            "primary_method": "retrieve",
            "supported_request_types": ["RetrievalRequest"],
            "supported_response_types": ["RetrievalResponse"],
            "limitations": [
                "Enforces fail-closed sovereign jurisdiction boundaries.",
                "Dual retrieval executed independently for COMPARATIVE mode without mixing.",
                "Preserves exact 16-field metadata envelope and hierarchical breadcrumbs.",
            ],
        }

