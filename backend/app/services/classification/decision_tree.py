"""Deterministic diagnostic decision tree engine for Phase 2 product classification.

Evaluates user answers against a small sequence of diagnostic questions
to determine preliminary category assignments based on the grounded product taxonomy.
Does not use an LLM for classification decisions and does not provide legal advice.
"""

from typing import Dict, List, Optional, Set, Tuple

from backend.app.core.constants import LEGAL_DISCLAIMER
from backend.app.schemas.product_classification import (
    ClassificationConfidence,
    DiagnosticQuestion,
    DiagnosticQuestionOption,
    DiagnosticQuestionsResponse,
    DiagnosticResponse,
    DiagnosticResultCategory,
    DiagnosticStatus,
    DiagnosticSubmissionRequest,
)
from backend.app.services.classification.taxonomy import (
    ProductTaxonomyService,
    get_product_taxonomy_service,
)


class DiagnosticDecisionTreeEngine:
    """Deterministic decision tree engine for preliminary product formulation classification."""

    def __init__(self, taxonomy_service: Optional[ProductTaxonomyService] = None):
        """Initialize the decision tree engine with a taxonomy service dependency."""
        self.taxonomy_service = taxonomy_service or get_product_taxonomy_service()
        self._questions = self._build_questions()
        self._valid_question_ids: Set[str] = {q.question_id for q in self._questions}
        self._valid_options_by_q: Dict[str, Set[str]] = {
            q.question_id: {opt.option_id for opt in q.options} for q in self._questions
        }

    def _build_questions(self) -> List[DiagnosticQuestion]:
        """Construct the sequence of 4 non-technical diagnostic questions."""
        return [
            DiagnosticQuestion(
                question_id="q_primary_purpose",
                prompt="What is the primary intended purpose and form of your product?",
                help_text="Select whether the formulation is aimed at medical treatment, dietary nutrition, or cosmetic grooming.",
                options=[
                    DiagnosticQuestionOption(
                        option_id="therapeutic_cure",
                        label="Therapeutic Medicine / Healthcare",
                        description="Intended for the diagnosis, treatment, mitigation, or prevention of a disease or health disorder in humans or animals.",
                    ),
                    DiagnosticQuestionOption(
                        option_id="dietary_food",
                        label="Food / Dietary Supplement / Nutrition",
                        description="Intended as a daily food, nutritional supplement, health drink, or dietary recipe, without claiming to cure diseases.",
                    ),
                    DiagnosticQuestionOption(
                        option_id="topical_beauty",
                        label="Topical Beauty / Cosmetic / Personal Care",
                        description="Intended for external application (skin, hair, oral care, body) for cleansing, beautification, grooming, or promoting attractiveness.",
                    ),
                    DiagnosticQuestionOption(
                        option_id="unsure",
                        label="I don't know / Unsure",
                        description="The primary regulatory intent or formulation purpose is not yet determined.",
                    ),
                ],
            ),
            DiagnosticQuestion(
                question_id="q_classical_composition",
                prompt="Is the recipe and ingredient composition taken unmodified from an authoritative classical text?",
                help_text="Authoritative classical texts include Charaka Samhita, Sushruta Samhita, Astanga Hridaya, etc. listed in the First Schedule of the Drugs and Cosmetics Act.",
                options=[
                    DiagnosticQuestionOption(
                        option_id="exact_classical_text",
                        label="Yes, exactly as described in classical texts",
                        description="Follows the exact ingredients, proportions, and manufacturing process detailed in an authoritative classical text.",
                    ),
                    DiagnosticQuestionOption(
                        option_id="modified_or_new_combination",
                        label="No, modified combination or modern dosage form",
                        description="Uses traditional botanical ingredients, but in an innovative combination, altered proportions, or modern dosage form (capsule, tablet, syrup).",
                    ),
                    DiagnosticQuestionOption(
                        option_id="purified_extract_fractions",
                        label="No, purified and standardized plant fractions",
                        description="Uses purified, highly standardized chemical fractions of a medicinal plant extract rather than traditional crude preparations.",
                    ),
                    DiagnosticQuestionOption(
                        option_id="unsure",
                        label="I don't know / Unsure",
                        description="Uncertain whether the formulation strictly matches a classical text recipe.",
                    ),
                ],
            ),
            DiagnosticQuestion(
                question_id="q_ingredient_standardization",
                prompt="How are the active herbal ingredients processed and standardized?",
                help_text="Distinguish between traditional crude processing (Churna, Kwath, Taila, Bhasma) and advanced standardized chemical fractions.",
                options=[
                    DiagnosticQuestionOption(
                        option_id="traditional_crude_processing",
                        label="Traditional processing (Churna, Kwath, Taila, Asava, Bhasma)",
                        description="Raw powdered herbs, aqueous decoctions, medicated oils/ghees, fermented preparations, or classical calcined preparations.",
                    ),
                    DiagnosticQuestionOption(
                        option_id="aqueous_or_hydroalcoholic_extract",
                        label="Simple crude extracts (aqueous or hydro-alcoholic dry/wet extracts)",
                        description="Crude aqueous or hydro-alcoholic plant extracts, or conventional botanical powders.",
                    ),
                    DiagnosticQuestionOption(
                        option_id="standardized_purified_fractions",
                        label="Standardized purified fractions with defined chemical markers",
                        description="Purified and standardized fractions with a minimum of four defined bio-active or phytochemical marker compounds assessed qualitatively and quantitatively (e.g. HPLC/MS).",
                    ),
                    DiagnosticQuestionOption(
                        option_id="unsure",
                        label="I don't know / Unsure",
                        description="The exact chemical extraction and standardization profile is not yet known.",
                    ),
                ],
            ),
            DiagnosticQuestion(
                question_id="q_claims_and_route",
                prompt="What claims are made for the product, and how is it administered?",
                help_text="Consider whether the product makes classical textual therapeutic claims, novel clinical claims, or general cosmetic/wellness claims.",
                options=[
                    DiagnosticQuestionOption(
                        option_id="textual_indications_oral_topical",
                        label="Traditional therapeutic claims (oral or external topical use)",
                        description="Promoted for traditional health indications explicitly documented in classical texts; administered orally or topically.",
                    ),
                    DiagnosticQuestionOption(
                        option_id="new_medical_indication",
                        label="New or modified medical indication",
                        description="Promoted for a novel therapeutic medical claim, new disease indication, or modern clinical use not found in classical texts.",
                    ),
                    DiagnosticQuestionOption(
                        option_id="general_wellness_or_beauty",
                        label="General wellness, dietary nutrition, or cosmetic grooming",
                        description="Promoted for daily health promotion, nutritional balance, or cosmetic appearance, without claiming to cure or treat medical diseases.",
                    ),
                    DiagnosticQuestionOption(
                        option_id="parenteral_injection",
                        label="Injectable / parenteral administration",
                        description="Administered by direct injection into tissue or bloodstream (intravenous, intramuscular, subcutaneous).",
                    ),
                    DiagnosticQuestionOption(
                        option_id="unsure",
                        label="I don't know / Unsure",
                        description="Administration route or marketing claims have not been finalized.",
                    ),
                ],
            ),
        ]

    def get_questions(self) -> DiagnosticQuestionsResponse:
        """Return the structured sequence of diagnostic questions."""
        return DiagnosticQuestionsResponse(
            questions=self._questions,
            total_questions=len(self._questions),
            disclaimer=LEGAL_DISCLAIMER,
        )

    def _validate_submission(self, answers: Dict[str, str]) -> Tuple[Dict[str, str], List[str]]:
        """Validate question IDs and answer option IDs.

        Raises:
            ValueError: If an unrecognized question ID or option ID is provided.
        """
        for qid, opt in answers.items():
            if qid not in self._valid_question_ids:
                raise ValueError(f"Unrecognized question ID '{qid}'. Allowed: {sorted(self._valid_question_ids)}")
            allowed_opts = self._valid_options_by_q[qid]
            if opt not in allowed_opts:
                raise ValueError(
                    f"Invalid option ID '{opt}' for question '{qid}'. Allowed options: {sorted(allowed_opts)}"
                )

        unanswered = [
            qid for qid in self._valid_question_ids
            if qid not in answers or answers[qid] == "unsure"
        ]
        return answers, unanswered

    def _to_result_category(self, category_id: str) -> Optional[DiagnosticResultCategory]:
        """Fetch category from the grounded taxonomy service and convert to result model."""
        cat = self.taxonomy_service.get_category(category_id)
        if not cat:
            return None
        return DiagnosticResultCategory(
            category_id=cat.category_id,
            display_name=cat.display_name,
            evidence_status=cat.evidence_status,
            governing_act=cat.regulatory_context.governing_act,
            licensing_authority=cat.regulatory_context.licensing_authority,
            short_description=cat.short_description,
        )

    def diagnose(self, submission: DiagnosticSubmissionRequest) -> DiagnosticResponse:
        """Execute deterministic decision tree logic on the submitted answers.

        Args:
            submission: DiagnosticSubmissionRequest containing answers mapping.

        Returns:
            DiagnosticResponse containing the preliminary classification outcome.
        """
        answers, unanswered = self._validate_submission(submission.answers)

        purpose = answers.get("q_primary_purpose")
        composition = answers.get("q_classical_composition")
        standardization = answers.get("q_ingredient_standardization")
        route_claims = answers.get("q_claims_and_route")

        # =====================================================================
        # Step 1: Explicit Contradiction Checks
        # =====================================================================

        # Rule C1: Parenteral / Injection is strictly barred in ASU and Phytopharmaceuticals
        if route_claims == "parenteral_injection":
            return DiagnosticResponse(
                status=DiagnosticStatus.CONTRADICTORY,
                primary_category=None,
                possible_categories=[],
                confidence=ClassificationConfidence.HIGH,
                explanation=(
                    "Statutory Contradiction: Ayurvedic medicines (Classical, Proprietary, and Phytopharmaceuticals) "
                    "explicitly exclude parenteral (injectable) administration under Section 3(h) of The Drugs and "
                    "Cosmetics Act, 1940 and Rule 2(eb) of The Drugs Rules, 1945. Formulations requiring injection "
                    "must be evaluated under modern pharmaceutical/biopharmaceutical regulatory pathways under CDSCO."
                ),
                unanswered_questions=unanswered,
            )

        # Rule C2: Food products claiming curative therapeutic disease treatment
        if purpose == "dietary_food" and route_claims in [
            "textual_indications_oral_topical",
            "new_medical_indication",
        ]:
            pos = [
                c for c in [
                    self._to_result_category("ayurveda_aahar"),
                    self._to_result_category("patent_proprietary_asu"),
                ] if c is not None
            ]
            return DiagnosticResponse(
                status=DiagnosticStatus.CONTRADICTORY,
                primary_category=None,
                possible_categories=pos,
                confidence=ClassificationConfidence.HIGH,
                explanation=(
                    "Regulatory Conflict: Food products under the Food Safety and Standards (Ayurveda Aahara) "
                    "Regulations framework are strictly prohibited from claiming to treat, mitigate, or cure medical "
                    "diseases. If disease-curing claims are intended, the formulation must be licensed as a drug "
                    "(e.g., Patent or Proprietary ASU medicine under Chapter IV-A of The Drugs and Cosmetics Act), "
                    "not as a dietary food."
                ),
                unanswered_questions=unanswered,
            )

        # Rule C3: Cosmetics making curative medical claims
        if purpose == "topical_beauty" and route_claims in [
            "textual_indications_oral_topical",
            "new_medical_indication",
        ]:
            pos = [
                c for c in [
                    self._to_result_category("asu_cosmetic"),
                    self._to_result_category("patent_proprietary_asu"),
                ] if c is not None
            ]
            return DiagnosticResponse(
                status=DiagnosticStatus.CONTRADICTORY,
                primary_category=None,
                possible_categories=pos,
                confidence=ClassificationConfidence.HIGH,
                explanation=(
                    "Regulatory Conflict: Cosmetic products (Saundarya Prasadak) are intended for external cleansing, "
                    "grooming, and beautification without medical cure claims. A topical formulation claiming to cure or "
                    "treat medical dermatological diseases (such as eczema or psoriasis) must be licensed as an ASU drug "
                    "rather than a cosmetic."
                ),
                unanswered_questions=unanswered,
            )

        # =====================================================================
        # Step 2: Insufficient Information / Missing Core Intent
        # =====================================================================

        # If no answers provided or all answers are unsure
        if not answers or len(unanswered) == len(self._valid_question_ids):
            all_cats = [
                c for c in [self._to_result_category(cat.category_id) for cat in self.taxonomy_service.list_categories()]
                if c is not None
            ]
            return DiagnosticResponse(
                status=DiagnosticStatus.INSUFFICIENT_INFORMATION,
                primary_category=None,
                possible_categories=all_cats,
                confidence=ClassificationConfidence.NONE,
                explanation=(
                    "Insufficient information to classify the product. Please provide answers to the diagnostic "
                    "questions regarding primary purpose, classical formulation adherence, and standardization."
                ),
                unanswered_questions=unanswered,
            )

        # If primary purpose is omitted or unsure
        if not purpose or purpose == "unsure":
            all_cats = [
                c for c in [self._to_result_category(cat.category_id) for cat in self.taxonomy_service.list_categories()]
                if c is not None
            ]
            return DiagnosticResponse(
                status=DiagnosticStatus.NEEDS_CLARIFICATION,
                primary_category=None,
                possible_categories=all_cats,
                confidence=ClassificationConfidence.LOW,
                explanation=(
                    "Clarification needed: The primary intended purpose of the product (therapeutic drug vs. dietary "
                    "food vs. topical cosmetic) is essential to determine the applicable statutory authority (Ayush vs. "
                    "FSSAI vs. CDSCO)."
                ),
                unanswered_questions=unanswered,
            )

        # =====================================================================
        # Step 3: Phytopharmaceutical Pathway
        # =====================================================================

        # Defined minimum 4 standardized active fractions under modern CDSCO drug rules
        if (
            standardization == "standardized_purified_fractions"
            or composition == "purified_extract_fractions"
        ):
            if purpose == "therapeutic_cure" or purpose not in ["dietary_food", "topical_beauty"]:
                cat = self._to_result_category("phytopharmaceutical")
                conf = (
                    ClassificationConfidence.HIGH
                    if len(unanswered) == 0
                    else ClassificationConfidence.MEDIUM
                )
                return DiagnosticResponse(
                    status=DiagnosticStatus.CLASSIFIED,
                    primary_category=cat,
                    possible_categories=[cat] if cat else [],
                    confidence=conf,
                    explanation=(
                        "Preliminary classification: Phytopharmaceutical Drug. The formulation uses purified and "
                        "standardized botanical fractions with defined chemical markers, conforming to the statutory "
                        "definition under Rule 2(eb) and Rule 122E(a) of The Drugs Rules, 1945, regulated as a new drug "
                        "under CDSCO. Note: Clinical trial protocols under New Drugs Rules 2019 are pending corpus ingestion."
                    ),
                    unanswered_questions=unanswered,
                )

        # =====================================================================
        # Step 4: Ayurveda Aahara Pathway
        # =====================================================================

        if purpose == "dietary_food":
            cat = self._to_result_category("ayurveda_aahar")
            conf = (
                ClassificationConfidence.HIGH
                if route_claims == "general_wellness_or_beauty"
                else ClassificationConfidence.MEDIUM
            )
            return DiagnosticResponse(
                status=DiagnosticStatus.CLASSIFIED,
                primary_category=cat,
                possible_categories=[cat] if cat else [],
                confidence=conf,
                explanation=(
                    "Preliminary classification: Ayurveda Aahara (Food / Dietary Supplement). The product is positioned "
                    "as a food or dietary recipe derived from Ayurvedic texts without medical cure claims, governed by "
                    "the Food Safety and Standards (Ayurveda Aahara) Regulations framework. Note: The primary FSSAI 2022 "
                    "gazette is pending in the corpus; current evidence rests on official ministerial notifications."
                ),
                unanswered_questions=unanswered,
            )

        # =====================================================================
        # Step 5: ASU Cosmetic / Saundarya Prasadak Pathway
        # =====================================================================

        if purpose == "topical_beauty":
            cat = self._to_result_category("asu_cosmetic")
            conf = (
                ClassificationConfidence.HIGH
                if route_claims == "general_wellness_or_beauty"
                else ClassificationConfidence.MEDIUM
            )
            return DiagnosticResponse(
                status=DiagnosticStatus.CLASSIFIED,
                primary_category=cat,
                possible_categories=[cat] if cat else [],
                confidence=conf,
                explanation=(
                    "Preliminary classification: ASU Cosmetic / Saundarya Prasadak. The product is intended for external "
                    "application for beauty and grooming (skin, hair, body, or oral care) using ingredients from First "
                    "Schedule books, regulated under Chapter IV-A and Rule 158B.IV of The Drugs Rules, 1945. "
                    "Note: Standalone modern Cosmetics Rules 2020 are absent from the corpus."
                ),
                unanswered_questions=unanswered,
            )

        # =====================================================================
        # Step 6: Therapeutic ASU Drugs (Classical vs. Patent/Proprietary)
        # =====================================================================

        if purpose == "therapeutic_cure":
            # Classical / Generic ASU
            if (
                composition == "exact_classical_text"
                and route_claims == "textual_indications_oral_topical"
                and standardization in ["traditional_crude_processing", "aqueous_or_hydroalcoholic_extract", "unsure", None]
            ):
                cat = self._to_result_category("classical_generic_asu")
                conf = (
                    ClassificationConfidence.HIGH
                    if len(unanswered) == 0
                    else ClassificationConfidence.MEDIUM
                )
                return DiagnosticResponse(
                    status=DiagnosticStatus.CLASSIFIED,
                    primary_category=cat,
                    possible_categories=[cat] if cat else [],
                    confidence=conf,
                    explanation=(
                        "Preliminary classification: Classical / Generic ASU Medicine. The product is manufactured "
                        "exclusively in accordance with formulae described in authoritative classical texts listed in "
                        "the First Schedule of The Drugs and Cosmetics Act, 1940 (Section 3(a)) and maintains textual "
                        "indications under Rule 158B.I.(A)."
                    ),
                    unanswered_questions=unanswered,
                )

            # Patent or Proprietary ASU
            if (
                composition == "modified_or_new_combination"
                or route_claims == "new_medical_indication"
                or (composition == "exact_classical_text" and route_claims == "new_medical_indication")
            ):
                cat = self._to_result_category("patent_proprietary_asu")
                conf = (
                    ClassificationConfidence.HIGH
                    if len(unanswered) == 0
                    else ClassificationConfidence.MEDIUM
                )
                return DiagnosticResponse(
                    status=DiagnosticStatus.CLASSIFIED,
                    primary_category=cat,
                    possible_categories=[cat] if cat else [],
                    confidence=conf,
                    explanation=(
                        "Preliminary classification: Patent or Proprietary ASU Medicine. The formulation contains ingredients "
                        "mentioned in First Schedule texts but utilizes modified combinations, modern dosage forms, or new "
                        "therapeutic indications, governed by Section 3(h) of The Drugs and Cosmetics Act, 1940 and Rule 158B.I.(B)."
                    ),
                    unanswered_questions=unanswered,
                )

            # Unsure on classical composition
            if composition in ["unsure", None]:
                pos = [
                    c for c in [
                        self._to_result_category("classical_generic_asu"),
                        self._to_result_category("patent_proprietary_asu"),
                    ] if c is not None
                ]
                return DiagnosticResponse(
                    status=DiagnosticStatus.NEEDS_CLARIFICATION,
                    primary_category=None,
                    possible_categories=pos,
                    confidence=ClassificationConfidence.LOW,
                    explanation=(
                        "Clarification needed: Whether the product is classified as Classical ASU or Patent/Proprietary "
                        "depends on whether the formulation recipe, proportions, and manufacturing process are taken "
                        "unmodified from an authoritative text listed in the First Schedule."
                    ),
                    unanswered_questions=unanswered,
                )

        # =====================================================================
        # Step 7: Ambiguous / Dual-Regulatory Scenarios
        # =====================================================================

        # General wellness with herbal ingredients taken orally
        if route_claims == "general_wellness_or_beauty":
            pos = [
                c for c in [
                    self._to_result_category("patent_proprietary_asu"),
                    self._to_result_category("ayurveda_aahar"),
                ] if c is not None
            ]
            return DiagnosticResponse(
                status=DiagnosticStatus.AMBIGUOUS,
                primary_category=None,
                possible_categories=pos,
                confidence=ClassificationConfidence.MEDIUM,
                explanation=(
                    "Ambiguous classification: General wellness formulations may follow either of two regulatory pathways: "
                    "(1) Balya / Poshak (Health Promoter) patent or proprietary medicine under Rule 158B.I.(B)(ii) of The "
                    "Drugs Rules, or (2) Ayurveda Aahara food supplement under FSSAI regulations, depending on whether it is "
                    "licensed as an Ayush proprietary medicine or as a dietary food."
                ),
                unanswered_questions=unanswered,
            )

        # Fallback ambiguous
        all_cats = [
            c for c in [self._to_result_category(cat.category_id) for cat in self.taxonomy_service.list_categories()]
            if c is not None
        ]
        return DiagnosticResponse(
            status=DiagnosticStatus.AMBIGUOUS,
            primary_category=None,
            possible_categories=all_cats,
            confidence=ClassificationConfidence.LOW,
            explanation=(
                "The submitted answers suggest multiple overlapping categories. Please verify whether the formulation "
                "is intended as a curative drug, food supplement, or cosmetic grooming product."
            ),
            unanswered_questions=unanswered,
        )


_decision_tree_engine_instance: Optional[DiagnosticDecisionTreeEngine] = None


def get_diagnostic_decision_tree_engine() -> DiagnosticDecisionTreeEngine:
    """Singleton getter for the DiagnosticDecisionTreeEngine."""
    global _decision_tree_engine_instance
    if _decision_tree_engine_instance is None:
        _decision_tree_engine_instance = DiagnosticDecisionTreeEngine()
    return _decision_tree_engine_instance
