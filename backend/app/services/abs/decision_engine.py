"""Deterministic Access & Benefit-Sharing (ABS) Decision Engine.

Adheres strictly to ADR-011 and PHASE4_REQUIREMENTS.md:
- Evaluates applicant personality under Section 3(2) vs Section 7 of the Biological Diversity Act, 2002.
- Evaluates biological resource provenance, botanical identity, and ambiguity via BotanicalEntityGovernanceService.
- Identifies candidate statutory pathways across NBA Forms I, II, III, IV, and SBB Section 7 prior intimation.
- Evaluates statutory exemptions: Cultivated medicinal plants (Section 7(2) & Rule 19), registered AYUSH
  practitioners (Section 7 proviso), Section 40 normally traded commodities (NTAC), and collaborative research (Section 5).
- Strictly enforces the Non-Calculation Invariant: Prohibits calculating or predicting monetary benefit-sharing percentages.
- Grounds all recommendations in verified statutory citations from the indexed corpus.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

from backend.app.schemas.abs import (
    ABSActivityType,
    ABSAssessmentRequest,
    ABSAssessmentResponse,
    ABSDecisionState,
    ApplicantClassificationResult,
    ApplicantEntityType,
    ApplicantInfo,
    BiologicalResourceClassificationResult,
    BiologicalResourceInfo,
    CitizenshipCategory,
    ExemptionEvaluation,
    ResourceProvenance,
    StatutoryPathwayResult,
)
from backend.app.services.botanical.entity_governance import BotanicalEntityGovernanceService

logger = logging.getLogger(__name__)


# Authoritative statutory corpus citations verified against indexed chunks
CITATIONS = {
    "bda_sec_3": "[Ref: doc-the_biological_diversity_act_with_amendment_2023 | Section 3 | v2023 | INDIA]",
    "bda_sec_4": "[Ref: doc-the_biological_diversity_act_with_amendment_2023 | Section 4 | v2023 | INDIA]",
    "bda_sec_5": "[Ref: doc-the_biological_diversity_act_with_amendment_2023 | Section 5 | v2023 | INDIA]",
    "bda_sec_6": "[Ref: doc-the_biological_diversity_act_with_amendment_2023 | Section 6 | v2023 | INDIA]",
    "bda_sec_6_1a": "[Ref: doc-2023_10 | Section 8 | v2023 | INDIA]",
    "bda_sec_7": "[Ref: doc-the_biological_diversity_act_with_amendment_2023 | Section 7 | v2023 | INDIA]",
    "bda_sec_19": "[Ref: doc-the_biological_diversity_act_with_amendment_2023 | Section 19 | v2023 | INDIA]",
    "bda_sec_20": "[Ref: doc-the_biological_diversity_act_with_amendment_2023 | Section 20 | v2023 | INDIA]",
    "bda_sec_21": "[Ref: doc-the_biological_diversity_act_with_amendment_2023 | Section 21 | v2023 | INDIA]",
    "bda_sec_40": "[Ref: doc-the_biological_diversity_act_with_amendment_2023 | Section 40 | v2023 | INDIA]",
    "rules_rule_13": "[Ref: doc-bd_rules | Rule 13 | v2024 | INDIA]",
    "rules_rule_14": "[Ref: doc-bd_rules | Rule 14 | v2004 | INDIA]",
    "rules_rule_15": "[Ref: doc-bd_rules | Rule 15 | v2024 | INDIA]",
    "rules_rule_16": "[Ref: doc-bd_rules | Rule 16 | v2024 | INDIA]",
    "rules_rule_17": "[Ref: doc-bd_rules | Rule 17 | v2004 | INDIA]",
    "rules_rule_18": "[Ref: doc-bd_rules | Rule 18 | v2004 | INDIA]",
    "rules_rule_19": "[Ref: doc-bd_rules | Rule 19 | v2004 | INDIA]",
    "rules_rule_20": "[Ref: doc-bd_rules | Rule 20 | v2004 | INDIA]",
    "amendment_rules_rule_19": "[Ref: doc-amendmentbd_rules | Rule 19 | v2024 | INDIA]",
}


class ABSDecisionEngine:
    """Deterministic, inspectable rule engine for Access & Benefit-Sharing pathway determination."""

    def __init__(self, botanical_service: Optional[BotanicalEntityGovernanceService] = None):
        self.botanical_service = botanical_service or BotanicalEntityGovernanceService()

    def evaluate_applicant(self, applicant: ApplicantInfo) -> Tuple[ApplicantClassificationResult, List[str]]:
        """Determine whether the applicant falls under Section 3(2) (NBA) or Section 7 (SBB).

        Statutory Rules:
        - Section 3(2)(a): Non-Indian citizens -> NBA
        - Section 3(2)(b): Indian citizens who are Non-Resident Indians (NRIs) -> NBA
        - Section 3(2)(c)(i): Entities not incorporated or registered in India -> NBA
        - Section 3(2)(c)(ii): Indian-registered entities with ANY non-Indian participation in share capital or management -> NBA
        - Section 7: Indian resident citizens and Indian-registered entities with 100% Indian capital and management -> SBB
        - Proviso to Section 7: Registered AYUSH practitioners (Vaids/Hakims) -> Potential exemption for local traditional practice
        """
        clarifications: List[str] = []

        # Case 1: Individual Natural Persons
        if applicant.entity_type in (ApplicantEntityType.INDIVIDUAL, ApplicantEntityType.REGISTERED_AYUSH_PRACTITIONER):
            if applicant.citizenship == CitizenshipCategory.FOREIGN_NATIONAL:
                return (
                    ApplicantClassificationResult(
                        is_section_3_2_entity=True,
                        classification_reason=(
                            "Applicant is a non-Indian citizen under Section 3(2)(a) of the Biological Diversity Act, 2002. "
                            "Access to any Indian biological resource or associated knowledge requires prior approval from the "
                            "National Biodiversity Authority (NBA)."
                        ),
                    ),
                    clarifications,
                )
            elif applicant.citizenship == CitizenshipCategory.NON_RESIDENT_INDIAN_NRI:
                return (
                    ApplicantClassificationResult(
                        is_section_3_2_entity=True,
                        classification_reason=(
                            "Applicant is a citizen of India who is a Non-Resident Indian (NRI) as defined in clause (30) "
                            "of section 2 of the Income-tax Act, 1961, falling under Section 3(2)(b) of the Biological Diversity Act, 2002. "
                            "Access requires prior approval from the National Biodiversity Authority (NBA)."
                        ),
                    ),
                    clarifications,
                )
            elif applicant.citizenship == CitizenshipCategory.INDIAN_CITIZEN:
                return (
                    ApplicantClassificationResult(
                        is_section_3_2_entity=False,
                        classification_reason=(
                            "Applicant is a resident citizen of India falling under Section 7 of the Biological Diversity Act, 2002. "
                            "Subject to State Biodiversity Board (SBB) prior intimation for commercial utilization, unless an exemption applies."
                        ),
                    ),
                    clarifications,
                )
            else:
                msg = (
                    "Applicant citizenship is not specified or unknown. Section 3(2) applies to foreign citizens and NRIs, "
                    "whereas Section 7 applies to resident Indian citizens. Please clarify citizenship and residency status."
                )
                clarifications.append(msg)
                return (
                    ApplicantClassificationResult(
                        is_section_3_2_entity=None,
                        classification_reason="Citizenship undetermined; requires clarification.",
                        clarification_needed=msg,
                    ),
                    clarifications,
                )

        # Case 2: Body Corporate, LLP, Partnership, Trust, Society, etc.
        inc_country = (applicant.incorporation_country or "").strip().lower()
        is_indian_inc = inc_country in ["india", "bharat", "in"]

        if not applicant.incorporation_country:
            msg = (
                "Country of incorporation or registration is not specified. Entities not registered or incorporated in India "
                "fall strictly under Section 3(2)(c)(i) requiring NBA approval. Please confirm place of incorporation."
            )
            clarifications.append(msg)
            return (
                ApplicantClassificationResult(
                    is_section_3_2_entity=None,
                    classification_reason="Country of incorporation missing.",
                    clarification_needed=msg,
                ),
                clarifications,
            )

        if not is_indian_inc:
            return (
                ApplicantClassificationResult(
                    is_section_3_2_entity=True,
                    classification_reason=(
                        f"Entity is incorporated outside India ({applicant.incorporation_country}), falling strictly under "
                        f"Section 3(2)(c)(i) of the Biological Diversity Act, 2002. All biological resource access and activity "
                        f"is governed by the National Biodiversity Authority (NBA)."
                    ),
                ),
                clarifications,
            )

        # Entity is incorporated in India: Evaluate Section 3(2)(c)(ii) under Act 10 of 2023
        # Statutory Standard: "incorporated or registered in India under any law for the time being in force,
        # which is controlled by a foreigner within the meaning of clause (27) of section 2 of the Companies Act, 2013."
        # Section 2(27) of Companies Act, 2013 defines control:
        # "control shall include the right to appoint majority of the directors or to control the management or policy
        # decisions exercisable by a person or persons acting individually or in concert, directly or indirectly,
        # including by virtue of their shareholding or management rights or shareholders agreements or voting agreements
        # or in any other manner."
        is_ctrl = applicant.is_controlled_by_foreigner
        board_maj = applicant.has_foreign_board_majority
        policy_ctrl = applicant.has_foreign_policy_control
        has_fp = applicant.has_foreign_participation
        has_fcm = applicant.has_foreign_control_or_management
        f_share = applicant.foreign_shareholding_percentage

        # Sub-case A: Foreign statutory control is affirmatively established
        if is_ctrl is True or board_maj is True or policy_ctrl is True:
            detail = []
            if f_share is not None and f_share > 0:
                detail.append(f"{f_share}% foreign equity")
            if board_maj is True:
                detail.append("right to appoint majority of the board of directors")
            if policy_ctrl is True:
                detail.append("control over management or policy decisions")
            detail_str = f" ({', '.join(detail)})" if detail else ""

            return (
                ApplicantClassificationResult(
                    is_section_3_2_entity=True,
                    classification_reason=(
                        f"Entity is incorporated in India but is controlled by a foreigner within the meaning of "
                        f"clause (27) of section 2 of the Companies Act, 2013{detail_str}, falling under Section 3(2)(c)(ii) "
                        f"of the Biological Diversity Act, 2002 (as amended by Act 10 of 2023). Governed by the National "
                        f"Biodiversity Authority (NBA)."
                    ),
                ),
                clarifications,
            )

        # Sub-case B: 100% Indian domestic ownership and management confirmed
        is_explicitly_domestic = (
            (is_ctrl is False or (has_fp is False and has_fcm is False))
            and (f_share is None or f_share == 0.0)
            and board_maj is not True
            and policy_ctrl is not True
            and has_fp is not True
            and has_fcm is not True
        )
        if is_explicitly_domestic:
            return (
                ApplicantClassificationResult(
                    is_section_3_2_entity=False,
                    classification_reason=(
                        "Entity is incorporated in India with 100% Indian share capital and management control. "
                        "It is not controlled by a foreigner within the meaning of Section 2(27) of the Companies Act, 2013. "
                        "Governed by Section 7 of the Biological Diversity Act, 2002 (State Biodiversity Board jurisdiction)."
                    ),
                ),
                clarifications,
            )

        # Sub-case C: Foreign shareholding exists, but statutory control is verified as absent (is_controlled_by_foreigner is False)
        # Under Act 10 of 2023, minority foreign equity WITHOUT statutory control does NOT trigger Section 3(2)(c)(ii)!
        if (f_share is not None and f_share > 0.0 or has_fp is True) and is_ctrl is False and board_maj is not True and policy_ctrl is not True:
            share_detail = f" ({f_share}% foreign equity)" if f_share is not None else ""
            return (
                ApplicantClassificationResult(
                    is_section_3_2_entity=False,
                    classification_reason=(
                        f"Entity is incorporated in India with foreign shareholding{share_detail}, but statutory foreign control is verified "
                        f"as absent (no right to appoint majority directors or control policy decisions under Section 2(27) of the Companies "
                        f"Act, 2013). Under Section 3(2)(c)(ii) as amended by Act 10 of 2023, foreign shareholding without statutory control "
                        f"does not subject an Indian entity to NBA jurisdiction. Governed by Section 7 (State Biodiversity Board jurisdiction)."
                    ),
                ),
                clarifications,
            )

        # Sub-case D: Foreign management participation present, but insufficient evidence to establish statutory control
        if has_fcm is True and is_ctrl is not True and board_maj is not True and policy_ctrl is not True:
            msg = (
                "Entity is incorporated in India with foreign management participation, but evidence is insufficient to establish "
                "statutory control. Under Section 3(2)(c)(ii) of the Biological Diversity Act as amended by Act 10 of 2023, "
                "NBA jurisdiction applies only if the Indian company is 'controlled by a foreigner within the meaning of clause (27) "
                "of section 2 of the Companies Act, 2013' (e.g. right to appoint majority directors or control management or policy decisions). "
                "Please clarify whether foreign participants exercise statutory control or merely hold minority/advisory management positions."
            )
            clarifications.append(msg)
            return (
                ApplicantClassificationResult(
                    is_section_3_2_entity=None,
                    classification_reason="Foreign management participation present, but Section 2(27) Companies Act statutory control is unverified.",
                    clarification_needed=msg,
                ),
                clarifications,
            )

        # Sub-case E: Foreign shareholding exists, but statutory control is unverified (is_ctrl is None)
        if (f_share is not None and f_share > 0.0) or has_fp is True:
            share_detail = f" ({f_share}% foreign equity)" if f_share is not None else ""
            msg = (
                f"Entity is incorporated in India with non-Indian shareholding{share_detail}, but statutory control has not been established. "
                f"Under Section 3(2)(c)(ii) of the Biological Diversity Act as amended by Act 10 of 2023, NBA jurisdiction applies only if "
                f"the entity is 'controlled by a foreigner within the meaning of clause (27) of section 2 of the Companies Act, 2013' "
                f"(e.g. right to appoint majority of the board of directors or control management or policy decisions). "
                f"Please clarify whether foreign shareholders hold statutory control under Section 2(27) of the Companies Act, 2013."
            )
            clarifications.append(msg)
            return (
                ApplicantClassificationResult(
                    is_section_3_2_entity=None,
                    classification_reason="Foreign equity present, but Section 2(27) statutory control is unverified.",
                    clarification_needed=msg,
                ),
                clarifications,
            )

        # Sub-case F: Ownership and control information completely unknown or omitted
        msg = (
            "Entity is incorporated in India, but foreign ownership and management control information is missing. "
            "Under Section 3(2)(c)(ii) of the Biological Diversity Act (as amended by Act 10 of 2023), Indian companies controlled by a "
            "foreigner within the meaning of Section 2(27) of the Companies Act, 2013 fall under the National Biodiversity Authority (NBA), "
            "whereas 100% domestic Indian companies fall under the State Biodiversity Board (SBB). "
            "Please clarify if there is any foreign shareholding or foreign management control."
        )
        clarifications.append(msg)
        return (
            ApplicantClassificationResult(
                is_section_3_2_entity=None,
                classification_reason="Indian entity with unspecified foreign ownership and control details.",
                clarification_needed=msg,
            ),
            clarifications,
        )

    def evaluate_resources(
        self,
        resources: List[BiologicalResourceInfo],
    ) -> Tuple[List[BiologicalResourceClassificationResult], List[str]]:
        """Evaluate biological resource identities, multi-species ambiguities, and cultivation status."""
        results: List[BiologicalResourceClassificationResult] = []
        clarifications: List[str] = []

        for res in resources:
            ambiguity_check = self.botanical_service.check_ambiguity(res.resource_name)
            is_ambiguous = ambiguity_check.get("is_ambiguous", False)
            candidates = [c["binomial"] for c in ambiguity_check.get("candidates", [])]

            resolved_id = ambiguity_check.get("entity_id") or res.botanical_entity_id
            accepted_binomial = ambiguity_check.get("accepted_botanical_binomial")

            clarification_prompt = None
            if is_ambiguous:
                # Check if user already provided specific binomial that matches candidate
                if res.specified_binomial and any(res.specified_binomial.lower() in c.lower() for c in candidates):
                    accepted_binomial = res.specified_binomial
                    is_ambiguous = False
                else:
                    clarification_prompt = ambiguity_check.get("clarification_prompt")
                    if clarification_prompt:
                        clarifications.append(
                            f"Biological resource '{res.resource_name}': {clarification_prompt} "
                            f"(Multi-species classical ambiguity; regulatory/conservation status diverges across candidate species)."
                        )

            # Check cultivation certificate status under Rule 19
            cultivation_verified = False
            if res.provenance == ResourceProvenance.CULTIVATED:
                if res.has_cultivation_certificate is True:
                    cultivation_verified = True
                elif res.has_cultivation_certificate is False or res.has_cultivation_certificate is None:
                    clarifications.append(
                        f"Resource '{res.resource_name}' is declared as cultivated, but a Certificate of Origin (Form 12) "
                        f"from the local Biodiversity Management Committee (BMC) under amended Rule 19 has not been verified. "
                        f"The statutory cultivation exemption from Section 7 requires a valid Certificate of Origin."
                    )

            results.append(
                BiologicalResourceClassificationResult(
                    resource_name=res.resource_name,
                    resolved_botanical_id=resolved_id,
                    accepted_binomial=accepted_binomial,
                    is_ambiguous_botanical=is_ambiguous,
                    ambiguity_candidates=candidates if is_ambiguous else [],
                    clarification_prompt=clarification_prompt,
                    provenance=res.provenance,
                    cultivation_status_verified=cultivation_verified,
                )
            )

        return results, clarifications

    def evaluate_pathways(
        self,
        applicant: ApplicantInfo,
        applicant_eval: ApplicantClassificationResult,
        resources: List[BiologicalResourceInfo],
        activities: List[ABSActivityType],
    ) -> List[StatutoryPathwayResult]:
        """Evaluate applicable statutory approval pathways under the Biological Diversity Act framework."""
        pathways: List[StatutoryPathwayResult] = []
        is_sec_3_2 = applicant_eval.is_section_3_2_entity

        # Cannot determine definitive statutory pathways if applicant classification is ambiguous
        if is_sec_3_2 is None:
            return pathways

        # --- Pathway 1: NBA Form I (Section 19(1) / Rule 14) ---
        # Triggered when a Section 3(2) entity obtains/accesses biological resources or associated knowledge
        # for research, commercial utilization, or bio-survey/bio-utilization.
        access_activities = {
            ABSActivityType.RESEARCH,
            ABSActivityType.COMMERCIAL_UTILIZATION,
            ABSActivityType.BIO_SURVEY_BIO_UTILIZATION,
        }
        has_access_activity = bool(access_activities.intersection(activities))

        if is_sec_3_2 and has_access_activity:
            pathways.append(
                StatutoryPathwayResult(
                    pathway_name="NBA Form I: Access to Biological Resources and Associated Knowledge",
                    governing_authority="National Biodiversity Authority (NBA)",
                    statutory_provisions=[
                        "The Biological Diversity Act, 2002: Section 3(1)",
                        "The Biological Diversity Act, 2002: Section 19(1)",
                    ],
                    rule_references=["The Biological Diversity Rules, 2004: Rule 14"],
                    supporting_citations=[CITATIONS["bda_sec_3"], CITATIONS["bda_sec_19"], CITATIONS["rules_rule_14"]],
                    triggering_condition=(
                        "Applicant is a Section 3(2) entity (non-Indian, NRI, or entity with non-Indian participation) "
                        "seeking access to Indian biological resources or associated traditional knowledge."
                    ),
                    required_form="Form I",
                    timing_requirement="MANDATORY PRIOR APPROVAL: Must obtain approval prior to obtaining or accessing the biological resource.",
                    safe_next_step=(
                        "Submit Form I to the National Biodiversity Authority (NBA) at Chennai with the prescribed fee. "
                        "Access may proceed only after formal execution of a written access agreement."
                    ),
                )
            )

        # --- Pathway 2: NBA Form II (Section 4 / Rule 16) ---
        # Triggered when ANY person transfers results of research on Indian biological resources
        # to a foreign individual, NRI, or foreign-participating entity.
        if ABSActivityType.TRANSFER_RESEARCH_RESULTS in activities:
            pathways.append(
                StatutoryPathwayResult(
                    pathway_name="NBA Form II: Transfer of Results of Research",
                    governing_authority="National Biodiversity Authority (NBA)",
                    statutory_provisions=["The Biological Diversity Act, 2002: Section 4"],
                    rule_references=["The Biological Diversity Rules, 2004: Rule 16"],
                    supporting_citations=[CITATIONS["bda_sec_4"], CITATIONS["rules_rule_16"]],
                    triggering_condition=(
                        "Transfer of research results relating to Indian biological resources for monetary consideration "
                        "or otherwise to a person/entity falling under Section 3(2)."
                    ),
                    required_form="Form II",
                    timing_requirement="MANDATORY PRIOR APPROVAL: Previous approval of the NBA is required before transferring research results.",
                    safe_next_step=(
                        "Submit Form II to the NBA. Publication of research papers in journals or dissemination in seminars "
                        "does not constitute a transfer if conducted under Central Government guidelines (Section 4 Explanation)."
                    ),
                )
            )

        # --- Pathway 3: Intellectual Property Rights / Patent Pathways (Section 6) ---
        # Under Act 10 of 2023 and the Biological Diversity Rules, 2024:
        # - Section 6(1) / Rule 16(1): Section 3(2) foreign entities must obtain prior approval before grant (Form 7 / Form III).
        # - Section 6(1A) / Rule 16(2): Section 7 domestic Indian entities must register before grant (Form 8).
        # - Section 6(1B) / Rule 16(3): Section 7 domestic Indian entities must obtain prior approval at commercialisation (Form 9).
        if ABSActivityType.APPLY_IPR in activities:
            if is_sec_3_2:
                # 3A: Section 3(2) Entities -> Section 6(1) Form 7 (Form III) Prior Approval
                pathways.append(
                    StatutoryPathwayResult(
                        pathway_name="NBA Prior Approval for IPR (Form 7 / Form III: Section 6(1))",
                        governing_authority="National Biodiversity Authority (NBA)",
                        statutory_provisions=[
                            "The Biological Diversity Act, 2002: Section 6(1) (as amended by Act 10 of 2023)",
                            "The Biological Diversity Act, 2002: Section 19(2) (as amended by Act 10 of 2023)",
                        ],
                        rule_references=[
                            "The Biological Diversity Rules, 2024: Rule 16(1)",
                            "The Biological Diversity Rules, 2004: Rule 17 (pre-2024 Form III)",
                        ],
                        supporting_citations=[
                            CITATIONS["bda_sec_6"],
                            CITATIONS["bda_sec_6_1a"],
                            CITATIONS["rules_rule_16"],
                        ],
                        triggering_condition=(
                            "Applicant is a Section 3(2) entity (non-Indian, NRI, foreign body corporate, or foreign-controlled "
                            "Indian company) applying for an intellectual property right (patent) in or outside India for an invention based "
                            "on research or information on biological resources accessed from India or associated traditional knowledge."
                        ),
                        required_form="Form 7",
                        timing_requirement=(
                            "MANDATORY PRIOR APPROVAL BEFORE GRANT: Under amended Section 6(1) and Rule 16(1)(a) of the Biological "
                            "Diversity Rules, 2024, prior approval of the NBA must be obtained BEFORE the grant of intellectual property "
                            "rights by the patent authority. Under Rule 16(1)(e), the applicant must intimate the Authority within 45 days "
                            "from the date of grant."
                        ),
                        safe_next_step=(
                            "Submit an application in Form 7 (or Form III) on the NBA web portal with the prescribed fee "
                            "(Rs. 5,000 for individual, Rs. 10,000 for entity) prior to patent grant. Approval is granted as an agreement "
                            "on mutually agreed terms (MAT)."
                        ),
                    )
                )
            else:
                # 3B: Section 7 Entities -> Section 6(1A) Form 8 Registration Before Grant
                pathways.append(
                    StatutoryPathwayResult(
                        pathway_name="NBA Registration for Intellectual Property Rights (Form 8: Section 6(1A))",
                        governing_authority="National Biodiversity Authority (NBA)",
                        statutory_provisions=[
                            "The Biological Diversity Act, 2002: Section 6(1A) (as inserted by Act 10 of 2023)",
                            "The Biological Diversity Act, 2002: Section 19(2A) (as inserted by Act 10 of 2023)",
                        ],
                        rule_references=["The Biological Diversity Rules, 2024: Rule 16(2)"],
                        supporting_citations=[
                            CITATIONS["bda_sec_6"],
                            CITATIONS["bda_sec_6_1a"],
                            CITATIONS["rules_rule_16"],
                        ],
                        triggering_condition=(
                            "Applicant is a Section 7 domestic Indian citizen or domestic entity applying for an intellectual property "
                            "right (patent) in or outside India for an invention based on research or information on biological resources "
                            "accessed from India."
                        ),
                        required_form="Form 8",
                        timing_requirement=(
                            "MANDATORY REGISTRATION BEFORE GRANT: Under Section 6(1A) as inserted by Act 10 of 2023 and Rule 16(2)(a) "
                            "of the Biological Diversity Rules, 2024, the applicant must REGISTER on the NBA web portal in Form 8 before "
                            "the grant of the patent. Substantive prior approval is NOT required at the pre-grant stage for domestic entities; "
                            "intimation to NBA is required within 45 days of grant."
                        ),
                        safe_next_step=(
                            "Register on the web portal of the National Biodiversity Authority in Form 8 with the prescribed fee "
                            "(Rs. 2,000 for individual, Rs. 5,000 for entity) prior to patent grant. At registration, submit an undertaking "
                            "that prior approval in Form 9 will be obtained prior to commercialisation."
                        ),
                    )
                )

                # 3C: Section 7 Entities -> Section 6(1B) Form 9 Commercialisation Approval
                if ABSActivityType.COMMERCIAL_UTILIZATION in activities:
                    pathways.append(
                        StatutoryPathwayResult(
                            pathway_name="NBA Commercialisation Approval for Patented Inventions (Form 9: Section 6(1B))",
                            governing_authority="National Biodiversity Authority (NBA)",
                            statutory_provisions=[
                                "The Biological Diversity Act, 2002: Section 6(1B) (as inserted by Act 10 of 2023)",
                                "The Biological Diversity Act, 2002: Section 19(2A) (as inserted by Act 10 of 2023)",
                            ],
                            rule_references=["The Biological Diversity Rules, 2024: Rule 16(3)"],
                            supporting_citations=[
                                CITATIONS["bda_sec_6"],
                                CITATIONS["bda_sec_6_1a"],
                                CITATIONS["rules_rule_16"],
                            ],
                            triggering_condition=(
                                "A Section 7 domestic patent holder or applicant commercialising an intellectual property right based on "
                                "Indian biological resources or associated traditional knowledge."
                            ),
                            required_form="Form 9",
                            timing_requirement=(
                                "MANDATORY PRIOR APPROVAL AT COMMERCIALISATION: Under Section 6(1B) as inserted by Act 10 of 2023 and "
                                "Rule 16(3)(a) of the Biological Diversity Rules, 2024, prior approval of the NBA must be obtained at the "
                                "time of commercialisation of the patented invention."
                            ),
                            safe_next_step=(
                                "Submit an application in Form 9 on the NBA web portal with the prescribed fee (Rs. 5,000 for individual, "
                                "Rs. 10,000 for entity) prior to commercial exploitation of the patent. Approval will specify benefit-sharing "
                                "terms under Mutually Agreed Terms (MAT)."
                            ),
                        )
                    )

        # --- Pathway 4: NBA Form IV (Section 20(2) / Rule 18) ---
        # Triggered when a person who accessed resources under Section 19 intends to transfer them to a third party.
        if ABSActivityType.THIRD_PARTY_TRANSFER in activities:
            pathways.append(
                StatutoryPathwayResult(
                    pathway_name="NBA Form IV: Third-Party Transfer of Accessed Biological Resources",
                    governing_authority="National Biodiversity Authority (NBA)",
                    statutory_provisions=["The Biological Diversity Act, 2002: Section 20(2)"],
                    rule_references=["The Biological Diversity Rules, 2004: Rule 18"],
                    supporting_citations=[CITATIONS["bda_sec_20"], CITATIONS["rules_rule_18"]],
                    triggering_condition=(
                        "Intending to transfer accessed biological resources or associated knowledge to any other person "
                        "or organization after initial access approval."
                    ),
                    required_form="Form IV",
                    timing_requirement="MANDATORY PRIOR APPROVAL: Third-party transfer requires explicit written agreement from the NBA.",
                    safe_next_step=(
                        "Submit Form IV to the NBA accompanied by a copy of the original access agreement and third-party details."
                    ),
                )
            )

        # --- Pathway 5: SBB Section 7 Prior Intimation ---
        # Triggered when an Indian domestic citizen/entity obtains biological resources for commercial utilization.
        if not is_sec_3_2:
            commercial_intimation = activities and any(
                a in activities for a in (ABSActivityType.COMMERCIAL_UTILIZATION, ABSActivityType.BIO_SURVEY_BIO_UTILIZATION)
            )
            # Check if AYUSH practitioner practicing locally (exempted from Section 7)
            is_exempt_ayush = (
                applicant.is_registered_ayush_practitioner
                and ABSActivityType.LOCAL_AYUSH_DISPENSING in activities
                and ABSActivityType.COMMERCIAL_UTILIZATION not in activities
            )
            # Check if all resources are verified cultivated with Certificate of Origin
            all_cultivated_verified = (
                resources and all(
                    r.provenance == ResourceProvenance.CULTIVATED and r.has_cultivation_certificate is True
                    for r in resources
                )
            )

            if commercial_intimation and not is_exempt_ayush and not all_cultivated_verified:
                pathways.append(
                    StatutoryPathwayResult(
                        pathway_name="SBB Section 7: Prior Intimation to State Biodiversity Board",
                        governing_authority="State Biodiversity Board (SBB)",
                        statutory_provisions=["The Biological Diversity Act, 2002: Section 7"],
                        rule_references=["State Biodiversity Rules (Applicable State)"],
                        supporting_citations=[CITATIONS["bda_sec_7"]],
                        triggering_condition=(
                            "Indian domestic citizen or 100% Indian-registered entity obtaining biological resources "
                            "for commercial utilization or bio-survey/bio-utilization for commercial utilization."
                        ),
                        required_form="State-Specific SBB Prior Intimation Form",
                        timing_requirement="PRIOR INTIMATION: Intimation must be submitted to the concerned SBB prior to obtaining resources.",
                        safe_next_step=(
                            "File prior intimation with the concerned State Biodiversity Board(s) in the State(s) where the "
                            "biological resource is obtained. Note: State-specific rules and forms vary by State."
                        ),
                    )
                )

        return pathways

    def evaluate_exemptions(
        self,
        applicant: ApplicantInfo,
        applicant_eval: ApplicantClassificationResult,
        resources: List[BiologicalResourceInfo],
        activities: List[ABSActivityType],
    ) -> List[ExemptionEvaluation]:
        """Evaluate four verified statutory exemptions under the Biological Diversity Act."""
        exemptions: List[ExemptionEvaluation] = []
        is_sec_3_2 = applicant_eval.is_section_3_2_entity

        # --- Exemption 1: Registered AYUSH Practitioners (Section 7 Proviso) ---
        is_ayush_claimed = applicant.is_registered_ayush_practitioner or applicant.entity_type == ApplicantEntityType.REGISTERED_AYUSH_PRACTITIONER
        ayush_applicable = bool(is_ayush_claimed and not is_sec_3_2)
        missing_ayush_ev = "Registration certificate from State Ayush Council / Board." if is_ayush_claimed else None

        exemptions.append(
            ExemptionEvaluation(
                exemption_name="Registered AYUSH Practitioner Exemption",
                statutory_basis="The Biological Diversity Act, 2002: Proviso to Section 7 (as amended by Act 10 of 2023)",
                is_potentially_applicable=ayush_applicable,
                evidence_required="Proof of active registration with State Ayush Council or Board as a Vaid, Hakim, or AYUSH practitioner.",
                limitations=(
                    "Exemption applies strictly to individual traditional medicine practitioners for local community healthcare dispensing. "
                    "Does NOT apply to commercial manufacturing companies, large-scale industrial processing, Section 3(2) foreign entities, "
                    "or patent applications under Section 6."
                ),
                missing_evidence=missing_ayush_ev,
            )
        )

        # --- Exemption 2: Cultivated Medicinal Plants (Section 7(2) & Rule 19) ---
        cultivated_present = any(r.provenance == ResourceProvenance.CULTIVATED for r in resources)
        has_form12_all = resources and all(r.has_cultivation_certificate is True for r in resources if r.provenance == ResourceProvenance.CULTIVATED)
        cultivated_applicable = bool(cultivated_present and not is_sec_3_2)
        missing_cult_ev = None
        if cultivated_present and not has_form12_all:
            missing_cult_ev = "Certificate of Origin (Form 12) from the local Biodiversity Management Committee (BMC) via web portal (Form 11A)."

        exemptions.append(
            ExemptionEvaluation(
                exemption_name="Cultivated Medicinal Plants Exemption from SBB Prior Intimation",
                statutory_basis="The Biological Diversity Act, 2002: Section 7(2) & Biological Diversity (Amendment) Rules, Rule 19",
                is_potentially_applicable=cultivated_applicable,
                evidence_required="Form 12 Certificate of Origin issued by the local Biodiversity Management Committee (BMC) under Rule 19.",
                limitations=(
                    "Exemption relieves Indian entities from Section 7 SBB prior intimation ONLY. It does NOT exempt Section 3(2) foreign "
                    "entities from Section 3(1) NBA access approval, nor does it exempt patent applicants from Section 6 Form III approval."
                ),
                missing_evidence=missing_cult_ev,
            )
        )

        # --- Exemption 3: Section 40 Normally Traded Commodities (NTAC) ---
        ntac_claimed = any(r.is_normally_traded_commodity is True or r.provenance == ResourceProvenance.TRADED_COMMODITY for r in resources)
        exemptions.append(
            ExemptionEvaluation(
                exemption_name="Normally Traded as Commodities (NTAC) Exemption",
                statutory_basis="The Biological Diversity Act, 2002: Section 40",
                is_potentially_applicable=bool(ntac_claimed),
                evidence_required="Proof that the specific item and plant part is explicitly enumerated in the Central Government Section 40 official gazette notification.",
                limitations=(
                    "Applies strictly when the resource is traded as an agricultural or market commodity. Does NOT apply if the resource is "
                    "accessed for biological research, bio-survey, commercial drug extraction, or patented under Section 6."
                ),
                missing_evidence="Verification against official gazetted Section 40 commodity schedule." if ntac_claimed else None,
            )
        )

        # --- Exemption 4: Collaborative Research Projects (Section 5) ---
        research_activity = ABSActivityType.RESEARCH in activities or ABSActivityType.TRANSFER_RESEARCH_RESULTS in activities
        exemptions.append(
            ExemptionEvaluation(
                exemption_name="Collaborative Research Projects Exemption",
                statutory_basis="The Biological Diversity Act, 2002: Section 5",
                is_potentially_applicable=bool(research_activity),
                evidence_required="Formal approval of the collaborative research project by the Central Government, complying with Central Government policy guidelines.",
                limitations=(
                    "Collaborative projects must involve institutions (including government sponsored institutions) and conform to "
                    "Central Government guidelines. Commercial exploitation resulting from collaborative research remains subject to ABS."
                ),
                missing_evidence=None,
            )
        )

        return exemptions

    def assess(self, request: ABSAssessmentRequest) -> ABSAssessmentResponse:
        """Execute deterministic ABS statutory pathway assessment."""
        clarifications: List[str] = []
        evidentiary_gaps: List[str] = []

        # 1. Non-calculation guard: check if user requested monetary figures
        if request.benefit_sharing_monetary_query:
            clarifications.append(
                "MONETARY INQUIRY DETECTED: The user requested a monetary benefit-sharing calculation or percentage. "
                "In accordance with ADR-011 and statutory governance rules, IP-SAKTI Sahayak strictly abstains from calculating, "
                "predicting, or inventing monetary benefit-sharing amounts. Under Section 21 and Rule 20, the quantum and mode "
                "of benefit sharing are determined on a case-by-case basis by the NBA/SBB via negotiated Mutually Agreed Terms (MAT)."
            )

        # 2. Evaluate applicant legal personality
        applicant_eval, app_clarifications = self.evaluate_applicant(request.applicant)
        clarifications.extend(app_clarifications)

        # 3. Evaluate biological resources and botanical ambiguity
        resource_evals, res_clarifications = self.evaluate_resources(request.resources)
        clarifications.extend(res_clarifications)

        # 4. Evaluate applicable statutory pathways
        pathways = self.evaluate_pathways(
            applicant=request.applicant,
            applicant_eval=applicant_eval,
            resources=request.resources,
            activities=request.activities,
        )

        # 5. Evaluate statutory exemptions
        exemptions = self.evaluate_exemptions(
            applicant=request.applicant,
            applicant_eval=applicant_eval,
            resources=request.resources,
            activities=request.activities,
        )

        # 6. Record known statutory corpus gaps
        if not applicant_eval.is_section_3_2_entity and any(p.governing_authority == "State Biodiversity Board (SBB)" for p in pathways):
            evidentiary_gaps.append(
                "State-specific SBB procedural regulations and local state forms are not fully indexed in the corpus. "
                "Applicants must consult the specific rules of the State Biodiversity Board in the relevant State of procurement."
            )

        if any(r.is_normally_traded_commodity for r in request.resources):
            evidentiary_gaps.append(
                "The complete schedule of 421+ items notified under Section 40 (NTAC Gazette 2014/2017) is currently cataloged "
                "as an external gazette reference. Primary gazette verification is required before relying on Section 40 exemption."
            )

        # 7. Determine primary decision state
        if clarifications:
            decision_state = ABSDecisionState.CLARIFICATION_REQUIRED
        elif len(pathways) > 1:
            decision_state = ABSDecisionState.MULTIPLE_PATHWAYS
        elif len(pathways) == 1:
            pw = pathways[0]
            req_form = pw.required_form or ""
            if req_form in ("Form I", "Form 1"):
                decision_state = ABSDecisionState.POTENTIAL_FORM_I
            elif req_form in ("Form II", "Form 2"):
                decision_state = ABSDecisionState.POTENTIAL_FORM_II
            elif req_form in ("Form III", "Form 7"):
                decision_state = ABSDecisionState.POTENTIAL_FORM_III
            elif req_form in ("Form IV", "Form 4"):
                decision_state = ABSDecisionState.POTENTIAL_FORM_IV
            elif req_form == "Form 8":
                decision_state = ABSDecisionState.POTENTIAL_SECTION_6_1A_REGISTRATION
            elif req_form == "Form 9":
                decision_state = ABSDecisionState.POTENTIAL_SECTION_6_1B_APPROVAL
            elif "Section 7" in pw.pathway_name or "SBB" in req_form:
                decision_state = ABSDecisionState.POTENTIAL_SBB_SECTION_7
            else:
                decision_state = ABSDecisionState.POTENTIAL_EXEMPTION
        elif any(e.is_potentially_applicable for e in exemptions):
            decision_state = ABSDecisionState.POTENTIAL_EXEMPTION
        elif not request.activities:
            decision_state = ABSDecisionState.OUT_OF_SCOPE
        else:
            decision_state = ABSDecisionState.OUT_OF_SCOPE

        return ABSAssessmentResponse(
            decision_state=decision_state,
            applicant_evaluation=applicant_eval,
            resource_evaluations=resource_evals,
            applicable_pathways=pathways,
            exemptions_evaluated=exemptions,
            clarifications_required=clarifications,
            evidentiary_gaps=evidentiary_gaps,
        )


_abs_decision_engine_instance: Optional[ABSDecisionEngine] = None


def get_abs_decision_engine() -> ABSDecisionEngine:
    """Singleton getter for the ABS Decision Engine."""
    global _abs_decision_engine_instance
    if _abs_decision_engine_instance is None:
        _abs_decision_engine_instance = ABSDecisionEngine()
    return _abs_decision_engine_instance
