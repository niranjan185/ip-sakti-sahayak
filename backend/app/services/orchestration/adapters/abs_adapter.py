"""Specialist adapter for Access and Benefit-Sharing (ABS) Decision Engine.

Connects orchestration subtasks to ABSDecisionEngine with support for conditional evaluations.
"""

from typing import Any, Dict, List, Optional, Tuple

from backend.app.schemas.abs import (
    ABSActivityType,
    ABSAssessmentRequest,
    ApplicantEntityType,
    ApplicantInfo,
    BiologicalResourceInfo,
    CitizenshipCategory,
    ResourceProvenance,
)
from backend.app.schemas.orchestrator import SpecialistServiceId
from backend.app.services.orchestration.adapters.base import BaseSpecialistAdapter


class ABSAdapter(BaseSpecialistAdapter):
    """Adapter for ABSDecisionEngine."""

    def __init__(self, service: Optional[Any] = None) -> None:
        self._service = service

    @property
    def service(self) -> Any:
        if self._service is None:
            from backend.app.services.abs.decision_engine import ABSDecisionEngine
            self._service = ABSDecisionEngine()
        return self._service

    @property
    def specialist_id(self) -> SpecialistServiceId:
        return SpecialistServiceId.ABS_ENGINE

    @property
    def target_service_class(self) -> str:
        return "backend.app.services.abs.decision_engine.ABSDecisionEngine"

    @property
    def target_method_name(self) -> str:
        return "assess"

    def validate_inputs(self, input_context: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Validate presence of necessary ABS parameters."""
        if not input_context:
            return False, "Input context cannot be empty for ABS assessment."
        # Biological resource or query context is required
        has_resource = "resources" in input_context or "query" in input_context or "formulation_name" in input_context
        if not has_resource:
            return False, "ABS assessment requires biological resource names, formulation context, or a query."
        return True, None

    def prepare_request(self, input_context: Dict[str, Any]) -> ABSAssessmentRequest:
        """Construct ABSAssessmentRequest from input context.
        
        Preserves applicant status uncertainty rather than assuming Indian citizenship.
        """
        applicant_ctx = input_context.get("applicant", {})

        # Parse citizenship
        citizenship_raw = applicant_ctx.get("citizenship", "UNKNOWN")
        if isinstance(citizenship_raw, CitizenshipCategory):
            citizenship = citizenship_raw
        elif str(citizenship_raw).upper() in ["INDIAN", "INDIAN_CITIZEN"]:
            citizenship = CitizenshipCategory.INDIAN_CITIZEN
        elif str(citizenship_raw).upper() in ["FOREIGN", "FOREIGN_NATIONAL"]:
            citizenship = CitizenshipCategory.FOREIGN_NATIONAL
        elif str(citizenship_raw).upper() == "NRI":
            citizenship = CitizenshipCategory.NRI
        else:
            citizenship = CitizenshipCategory.UNKNOWN

        # Parse entity type
        entity_type_raw = applicant_ctx.get("entity_type", "INDIVIDUAL")
        if isinstance(entity_type_raw, ApplicantEntityType):
            entity_type = entity_type_raw
        elif str(entity_type_raw).upper() == "BODY_CORPORATE_FOREIGN":
            entity_type = ApplicantEntityType.BODY_CORPORATE_FOREIGN
        elif str(entity_type_raw).upper() == "BODY_CORPORATE_INDIA":
            entity_type = ApplicantEntityType.BODY_CORPORATE_INDIA
        elif str(entity_type_raw).upper() == "COLLABORATIVE_RESEARCH_ENTITY":
            entity_type = ApplicantEntityType.COLLABORATIVE_RESEARCH_ENTITY
        else:
            entity_type = ApplicantEntityType.INDIVIDUAL

        applicant_info = ApplicantInfo(
            citizenship=citizenship,
            entity_type=entity_type,
            has_foreign_participation=bool(applicant_ctx.get("has_foreign_participation", False)),
            incorporated_in_india=bool(applicant_ctx.get("incorporated_in_india", True)),
            is_ayush_practitioner=bool(applicant_ctx.get("is_ayush_practitioner", False)),
            is_local_grower_community=bool(applicant_ctx.get("is_local_grower_community", False)),
        )

        # Build resources list
        resources: List[BiologicalResourceInfo] = []
        raw_resources = input_context.get("resources", [])
        if raw_resources and isinstance(raw_resources, list):
            for r in raw_resources:
                if isinstance(r, BiologicalResourceInfo):
                    resources.append(r)
                elif isinstance(r, dict):
                    resources.append(
                        BiologicalResourceInfo(
                            resource_name=r.get("resource_name") or r.get("name", "Unknown Herb"),
                            specified_binomial=r.get("specified_binomial") or r.get("botanical_name"),
                            provenance=ResourceProvenance(r.get("provenance", "UNKNOWN")),
                            state_of_origin=r.get("state_of_origin") or r.get("source_state"),
                        )
                    )
        elif "formulation_name" in input_context or "query" in input_context:
            # Fallback biological resource representation from query/formulation context
            res_name = input_context.get("formulation_name") or input_context.get("query") or "Ayurvedic Herbal Ingredient"
            resources.append(
                BiologicalResourceInfo(
                    resource_name=str(res_name)[:100],
                    provenance=ResourceProvenance.UNKNOWN,
                )
            )

        # Parse activities
        activities: List[ABSActivityType] = []
        raw_activities = input_context.get("activities", [ABSActivityType.COMMERCIAL_UTILIZATION])
        for act in raw_activities:
            if isinstance(act, ABSActivityType):
                activities.append(act)
            elif str(act).upper() in ABSActivityType.__members__:
                activities.append(ABSActivityType[str(act).upper()])
            else:
                activities.append(ABSActivityType.COMMERCIAL_UTILIZATION)

        return ABSAssessmentRequest(
            applicant=applicant_info,
            resources=resources,
            activities=activities,
            collaborative_project=bool(input_context.get("collaborative_project", False)),
            ayush_practitioner=bool(input_context.get("ayush_practitioner", False)),
        )

    def execute(self, request: ABSAssessmentRequest, context: Optional[Any] = None) -> Any:
        """Invoke ABSDecisionEngine.assess."""
        return self.service.assess(request)

    def get_metadata(self) -> Dict[str, Any]:
        return {
            "specialist_id": self.specialist_id.value,
            "target_service_class": self.target_service_class,
            "target_method": self.target_method_name,
            "input_type": "ABSAssessmentRequest",
            "output_type": "ABSAssessmentResponse",
            "validation_requirements": "Requires applicant status (can be UNKNOWN for conditional analysis) and biological resource info",
            "known_limitations": "Enforces strict Non-Calculation Invariant (zero monetary figures); evaluates statutory pathways only",
            "safe_for_orchestration": True,
        }

