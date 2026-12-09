"""Schemas for Access & Benefit-Sharing (ABS) Decision Engine.

Adheres strictly to ADR-011 and PHASE4_REQUIREMENTS.md Workstream A:
- Formalizes applicant legal personality under Section 3(2) vs Section 7 of Biological Diversity Act, 2002.
- Captures biological resource provenance, botanical identity, and cultivation status.
- Models statutory pathways for NBA Form I, Form II, Form III, Form IV, and SBB Section 7 prior intimation.
- Evaluates statutory exemptions: Cultivated plants (Section 7(2) & Rule 19 Certificate of Origin),
  registered AYUSH practitioners (Section 7 proviso), Section 40 normally traded commodities (NTAC),
  and collaborative research projects (Section 5).
- Enforces Non-Calculation Invariant: Prohibits generation of arbitrary monetary benefit-sharing percentages.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from backend.app.core.constants import LEGAL_DISCLAIMER


class ApplicantEntityType(str, Enum):
    """Legal classification of the applicant entity."""
    INDIVIDUAL = "INDIVIDUAL"
    COMPANY = "COMPANY"
    LLP = "LLP"
    PARTNERSHIP = "PARTNERSHIP"
    TRUST = "TRUST"
    SOCIETY = "SOCIETY"
    RESEARCH_INSTITUTION = "RESEARCH_INSTITUTION"
    GOVERNMENT_BODY = "GOVERNMENT_BODY"
    REGISTERED_AYUSH_PRACTITIONER = "REGISTERED_AYUSH_PRACTITIONER"
    OTHER = "OTHER"


class CitizenshipCategory(str, Enum):
    """Citizenship and residency status of the applicant."""
    INDIAN_CITIZEN = "INDIAN_CITIZEN"
    NON_RESIDENT_INDIAN_NRI = "NON_RESIDENT_INDIAN_NRI"
    FOREIGN_NATIONAL = "FOREIGN_NATIONAL"
    UNKNOWN = "UNKNOWN"


class ResourceProvenance(str, Enum):
    """Biological resource harvest and cultivation provenance."""
    WILD_HARVESTED = "WILD_HARVESTED"
    CULTIVATED = "CULTIVATED"
    TRADED_COMMODITY = "TRADED_COMMODITY"
    UNKNOWN = "UNKNOWN"


class ABSActivityType(str, Enum):
    """Activities triggering statutory access, notification, or approval requirements."""
    RESEARCH = "RESEARCH"
    COMMERCIAL_UTILIZATION = "COMMERCIAL_UTILIZATION"
    BIO_SURVEY_BIO_UTILIZATION = "BIO_SURVEY_BIO_UTILIZATION"
    TRANSFER_RESEARCH_RESULTS = "TRANSFER_RESEARCH_RESULTS"
    APPLY_IPR = "APPLY_IPR"
    THIRD_PARTY_TRANSFER = "THIRD_PARTY_TRANSFER"
    LOCAL_AYUSH_DISPENSING = "LOCAL_AYUSH_DISPENSING"


class ABSDecisionState(str, Enum):
    """Preliminary statutory pathway guidance states."""
    POTENTIAL_FORM_I = "POTENTIAL_FORM_I"
    POTENTIAL_FORM_II = "POTENTIAL_FORM_II"
    POTENTIAL_FORM_III = "POTENTIAL_FORM_III"
    POTENTIAL_FORM_IV = "POTENTIAL_FORM_IV"
    POTENTIAL_SECTION_6_1A_REGISTRATION = "POTENTIAL_SECTION_6_1A_REGISTRATION"
    POTENTIAL_SECTION_6_1B_APPROVAL = "POTENTIAL_SECTION_6_1B_APPROVAL"
    POTENTIAL_SBB_SECTION_7 = "POTENTIAL_SBB_SECTION_7"
    POTENTIAL_EXEMPTION = "POTENTIAL_EXEMPTION"
    MULTIPLE_PATHWAYS = "MULTIPLE_PATHWAYS"
    CLARIFICATION_REQUIRED = "CLARIFICATION_REQUIRED"
    INSUFFICIENT_LEGAL_EVIDENCE = "INSUFFICIENT_LEGAL_EVIDENCE"
    OUT_OF_SCOPE = "OUT_OF_SCOPE"


class ApplicantInfo(BaseModel):
    """Input parameters defining the applicant's legal identity."""
    entity_type: ApplicantEntityType = Field(..., description="Legal personality of the applicant")
    citizenship: Optional[CitizenshipCategory] = Field(default=None, description="Citizenship for individuals")
    incorporation_country: Optional[str] = Field(default=None, description="Country of registration or incorporation")
    has_foreign_participation: Optional[bool] = Field(
        default=None,
        description="Whether there is non-Indian participation in share capital or management under Section 3(2)(c)(ii)"
    )
    has_foreign_control_or_management: Optional[bool] = Field(
        default=None,
        description="Whether non-Indian individuals or foreign entities control or manage the entity"
    )
    foreign_shareholding_percentage: Optional[float] = Field(
        default=None,
        description="Non-Indian equity or shareholding percentage (0.0 to 100.0)"
    )
    is_controlled_by_foreigner: Optional[bool] = Field(
        default=None,
        description=(
            "Whether the Indian entity is controlled by a foreigner within the meaning of clause (27) of section 2 of the "
            "Companies Act, 2013 (e.g. right to appoint majority directors or control management or policy decisions) "
            "under Section 3(2)(c)(ii) as amended by Act 10 of 2023."
        )
    )
    has_foreign_board_majority: Optional[bool] = Field(
        default=None,
        description="Whether foreign shareholders or directors have the right to appoint the majority of the board of directors"
    )
    has_foreign_policy_control: Optional[bool] = Field(
        default=None,
        description="Whether foreign shareholders control management or policy decisions (acting individually or in concert)"
    )
    is_registered_ayush_practitioner: bool = Field(
        default=False,
        description="Whether the applicant is a recognized/registered Vaid, Hakim, or AYUSH practitioner"
    )


class BiologicalResourceInfo(BaseModel):
    """Input parameters defining the biological resource in question."""
    resource_name: str = Field(..., description="Vernacular, classical Sanskrit, or common name of the resource")
    botanical_entity_id: Optional[str] = Field(default=None, description="Linked canonical BotanicalEntity ID")
    specified_binomial: Optional[str] = Field(default=None, description="Specific scientific binomial if identified by user")
    state_of_origin: Optional[str] = Field(default=None, description="Indian State or Union Territory of procurement")
    provenance: ResourceProvenance = Field(default=ResourceProvenance.UNKNOWN, description="Source provenance")
    has_cultivation_certificate: Optional[bool] = Field(
        default=None,
        description="Whether Form 12 Certificate of Origin has been obtained from the local BMC under Rule 19"
    )
    is_normally_traded_commodity: Optional[bool] = Field(
        default=None,
        description="Whether the resource is traded strictly as a commodity under Section 40 notification"
    )
    associated_traditional_knowledge: bool = Field(
        default=False,
        description="Whether associated traditional knowledge of local communities is accessed"
    )


class StatutoryPathwayResult(BaseModel):
    """Detailed statutory pathway guidance for an applicable form or procedural step."""
    pathway_name: str = Field(..., description="Standard procedural name (e.g., 'NBA Form I: Access Approval')")
    governing_authority: str = Field(..., description="'National Biodiversity Authority (NBA)' or 'State Biodiversity Board (SBB)'")
    statutory_provisions: List[str] = Field(..., description="Specific sections of the Biological Diversity Act, 2002")
    rule_references: List[str] = Field(..., description="Governing rules from Biological Diversity Rules, 2004/2024")
    supporting_citations: List[str] = Field(..., description="Corpus citation strings verifying statutory basis")
    triggering_condition: str = Field(..., description="Specific applicant and activity condition triggering this obligation")
    required_form: Optional[str] = Field(default=None, description="Specific NBA or SBB form designation (e.g. 'Form I')")
    timing_requirement: str = Field(..., description="Statutory timing boundary (e.g. 'Prior to access' or 'Before patent grant')")
    safe_next_step: str = Field(..., description="Actionable procedural advice for compliance")


class ExemptionEvaluation(BaseModel):
    """Evaluation of candidate statutory exemptions under the Biological Diversity Act."""
    exemption_name: str = Field(..., description="Name of the statutory exemption")
    statutory_basis: str = Field(..., description="Exact statutory section and rule reference")
    is_potentially_applicable: bool = Field(..., description="Whether input conditions qualify for exemption consideration")
    evidence_required: str = Field(..., description="Statutory documentation or certificates needed to sustain exemption")
    limitations: str = Field(..., description="Statutory boundaries where exemption ceases to apply")
    missing_evidence: Optional[str] = Field(default=None, description="Required evidence currently absent in user submission")


class ApplicantClassificationResult(BaseModel):
    """Evaluated applicant classification under the Biological Diversity Act."""
    is_section_3_2_entity: Optional[bool] = Field(
        default=None,
        description="True if Section 3(2) applies (NBA jurisdiction); False if Section 7 applies (SBB jurisdiction); None if ambiguous"
    )
    classification_reason: str = Field(..., description="Statutory rationale for classification")
    clarification_needed: Optional[str] = Field(default=None, description="Specific missing information preventing classification")


class BiologicalResourceClassificationResult(BaseModel):
    """Evaluated botanical and resource characteristics."""
    resource_name: str = Field(...)
    resolved_botanical_id: Optional[str] = None
    accepted_binomial: Optional[str] = None
    is_ambiguous_botanical: bool = False
    ambiguity_candidates: List[str] = Field(default_factory=list)
    clarification_prompt: Optional[str] = None
    provenance: ResourceProvenance = ResourceProvenance.UNKNOWN
    cultivation_status_verified: bool = False


class ABSAssessmentRequest(BaseModel):
    """User submission request for ABS statutory pathway evaluation."""
    applicant: ApplicantInfo = Field(..., description="Applicant legal identity and foreign participation details")
    resources: List[BiologicalResourceInfo] = Field(..., description="Biological resources involved")
    activities: List[ABSActivityType] = Field(..., description="Intended commercial, research, or IP activities")
    benefit_sharing_monetary_query: Optional[str] = Field(
        default=None,
        description="Any user inquiry asking for specific monetary benefit-sharing percentages or royalty amounts"
    )
    notes: Optional[str] = Field(default=None, description="Additional contextual details")


class ABSAssessmentResponse(BaseModel):
    """Structured response detailing ABS statutory pathways, exemptions, and safe next steps."""
    decision_state: ABSDecisionState = Field(..., description="Primary guidance outcome state")
    applicant_evaluation: ApplicantClassificationResult = Field(..., description="Section 3(2) vs Section 7 determination")
    resource_evaluations: List[BiologicalResourceClassificationResult] = Field(..., description="Botanical and provenance evaluations")
    applicable_pathways: List[StatutoryPathwayResult] = Field(default_factory=list, description="Candidate statutory forms/pathways")
    exemptions_evaluated: List[ExemptionEvaluation] = Field(default_factory=list, description="Statutory exemptions assessed")
    clarifications_required: List[str] = Field(default_factory=list, description="Contradictory or missing parameters requiring user input")
    evidentiary_gaps: List[str] = Field(default_factory=list, description="Identified legal or procedural gaps in indexed corpus")
    safety_and_non_calculation_disclaimer: str = Field(
        default=(
            "NON-CALCULATION & NON-ADJUDICATION NOTICE: IP-SAKTI Sahayak strictly does not calculate, estimate, or predict "
            "monetary benefit-sharing percentages or royalty amounts. Under Section 21 of the Biological Diversity Act, 2002 "
            "and Rule 20 of the Biological Diversity Rules, 2004, quantum and mode of benefit-sharing are determined on a "
            "case-by-case basis by the National Biodiversity Authority (NBA) or State Biodiversity Boards (SBB) in consultation "
            "with local bodies, through negotiated mutually agreed terms (MAT). This guidance is informational only and does not "
            "constitute official approval, form submission, or legal advice."
        ),
        description="Mandatory statutory safety and non-calculation guard notice"
    )
    disclaimer: str = Field(default=LEGAL_DISCLAIMER, description="Statutory disclaimer")

