"""Base adapter interface and contracts for specialist services.

Phase 6 — Task 6.1: Specialist Adapter Contracts.
Provides typed parameter validation and request payload mapping without executing the underlying service.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple
from backend.app.schemas.orchestrator import SpecialistServiceId, TaskType


class BaseSpecialistAdapter(ABC):
    """Abstract contract for specialist service adapters.
    
    Translates untyped or normalized task context dictionaries into validated,
    specialist-specific Pydantic request payloads, enforcing domain invariants.
    """

    @property
    @abstractmethod
    def specialist_id(self) -> SpecialistServiceId:
        """Canonical identifier of the specialist service."""
        pass

    @property
    @abstractmethod
    def target_service_class(self) -> str:
        """Class name of the actual existing service implementation."""
        pass

    @property
    @abstractmethod
    def target_method_name(self) -> str:
        """Public method name invoked on the specialist service."""
        pass

    @abstractmethod
    def validate_inputs(self, input_context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Validate whether input context contains necessary fields.
        
        Returns:
            Tuple of (is_valid: bool, error_message: Optional[str])
        """
        pass

    @abstractmethod
    def prepare_request(self, input_context: Dict[str, Any]) -> Any:
        """Construct the validated Pydantic request model for the specialist service.
        
        Does NOT execute the service.
        """
        pass

    @abstractmethod
    def execute(self, request: Any, context: Optional[Any] = None) -> Any:
        """Execute the target specialist service with the prepared request payload."""
        pass

    @abstractmethod
    def get_metadata(self) -> Dict[str, Any]:
        """Return audit metadata documenting the adapter contract, input/output types, and limitations."""
        pass

