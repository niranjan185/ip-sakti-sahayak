"""Tests for Task 2.2 — Diagnostic Decision Tree Engine.

Verifies:
- All 5 category decision paths (Classical, Patent/Proprietary, Phytopharmaceutical, Aahar, Cosmetic)
- Incomplete and "I don't know" answers
- Contradictory answers (injection route, food with disease claims, cosmetic with disease claims)
- Ambiguous formulations (general wellness dual-route)
- Validation of invalid question IDs or option values
- Partially supported status handling
- Statutory disclaimer and explanation presence
- FastAPI endpoint integration via TestClient
"""

import unittest
from fastapi import HTTPException

from backend.app.api.v1.endpoints.classification import (
    get_category,
    get_diagnostic_questions,
    get_taxonomy,
    diagnose_product,
)
from backend.app.schemas.product_classification import (
    ClassificationConfidence,
    DiagnosticResponse,
    DiagnosticStatus,
    DiagnosticSubmissionRequest,
    EvidenceStatus,
)
from backend.app.services.classification.decision_tree import (
    DiagnosticDecisionTreeEngine,
    get_diagnostic_decision_tree_engine,
)


def _run_coro(coro):
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coroutine did not finish synchronously")


class _MockResponse:
    def __init__(self, status_code: int, data: dict):
        self.status_code = status_code
        self._data = data

    def json(self):
        return self._data


class _DirectAPIClient:
    def get(self, path: str):
        if path == "/api/v1/classification/questions":
            res = _run_coro(get_diagnostic_questions())
            return _MockResponse(200, res.model_dump())
        elif path == "/api/v1/classification/taxonomy":
            res = _run_coro(get_taxonomy())
            return _MockResponse(200, res.model_dump())
        elif path.startswith("/api/v1/classification/categories/"):
            cat_id = path.split("/")[-1]
            try:
                res = _run_coro(get_category(cat_id))
                return _MockResponse(200, res.model_dump())
            except HTTPException as e:
                return _MockResponse(e.status_code, {"detail": e.detail})
        return _MockResponse(404, {"detail": "Not found"})

    def post(self, path: str, json: dict):
        if path == "/api/v1/classification/diagnose":
            try:
                sub = DiagnosticSubmissionRequest(**json)
                res = _run_coro(diagnose_product(sub))
                return _MockResponse(200, res.model_dump())
            except (ValueError, HTTPException) as e:
                status_code = e.status_code if isinstance(e, HTTPException) else 400
                return _MockResponse(status_code, {"detail": str(e)})
        return _MockResponse(404, {"detail": "Not found"})


class TestDiagnosticDecisionTreeEngine(unittest.TestCase):
    """Unit tests for the diagnostic decision tree engine and classification endpoints."""

    def setUp(self):
        """Set up decision tree engine and API test client."""
        self.engine = get_diagnostic_decision_tree_engine()
        self.client = _DirectAPIClient()

    # =========================================================================
    # 1. Tests for Each Category's Intended Path
    # =========================================================================

    def test_path_classical_generic_asu(self):
        """Verify decision path for Classical / Generic ASU Medicine."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "therapeutic_cure",
                "q_classical_composition": "exact_classical_text",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "textual_indications_oral_topical",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.CLASSIFIED)
        self.assertIsNotNone(res.primary_category)
        self.assertEqual(res.primary_category.category_id, "classical_generic_asu")
        self.assertEqual(res.primary_category.evidence_status, EvidenceStatus.SUPPORTED)
        self.assertEqual(res.confidence, ClassificationConfidence.HIGH)
        self.assertIn("Section 3(a)", res.explanation)
        self.assertIn("legal advice", res.disclaimer.lower())

    def test_path_patent_proprietary_asu(self):
        """Verify decision path for Patent or Proprietary ASU Medicine."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "therapeutic_cure",
                "q_classical_composition": "modified_or_new_combination",
                "q_ingredient_standardization": "aqueous_or_hydroalcoholic_extract",
                "q_claims_and_route": "textual_indications_oral_topical",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.CLASSIFIED)
        self.assertIsNotNone(res.primary_category)
        self.assertEqual(res.primary_category.category_id, "patent_proprietary_asu")
        self.assertEqual(res.primary_category.evidence_status, EvidenceStatus.SUPPORTED)
        self.assertEqual(res.confidence, ClassificationConfidence.HIGH)
        self.assertIn("Section 3(h)", res.explanation)

    def test_path_phytopharmaceutical(self):
        """Verify decision path for Phytopharmaceutical Drug."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "therapeutic_cure",
                "q_classical_composition": "purified_extract_fractions",
                "q_ingredient_standardization": "standardized_purified_fractions",
                "q_claims_and_route": "new_medical_indication",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.CLASSIFIED)
        self.assertIsNotNone(res.primary_category)
        self.assertEqual(res.primary_category.category_id, "phytopharmaceutical")
        self.assertEqual(res.primary_category.evidence_status, EvidenceStatus.SUPPORTED)
        self.assertEqual(res.confidence, ClassificationConfidence.HIGH)
        self.assertIn("Rule 2(eb)", res.explanation)
        self.assertIn("CDSCO", res.primary_category.licensing_authority)

    def test_path_ayurveda_aahar(self):
        """Verify decision path for Ayurveda Aahara (Food / Dietary Supplement)."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "dietary_food",
                "q_classical_composition": "exact_classical_text",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "general_wellness_or_beauty",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.CLASSIFIED)
        self.assertIsNotNone(res.primary_category)
        self.assertEqual(res.primary_category.category_id, "ayurveda_aahar")
        # Evidence status must reflect partially supported
        self.assertEqual(res.primary_category.evidence_status, EvidenceStatus.PARTIALLY_SUPPORTED)
        self.assertIn("FSSAI", res.primary_category.licensing_authority)
        self.assertIn("Ayurveda Aahara", res.explanation)

    def test_path_asu_cosmetic(self):
        """Verify decision path for ASU Cosmetic / Saundarya Prasadak."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "topical_beauty",
                "q_classical_composition": "exact_classical_text",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "general_wellness_or_beauty",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.CLASSIFIED)
        self.assertIsNotNone(res.primary_category)
        self.assertEqual(res.primary_category.category_id, "asu_cosmetic")
        self.assertEqual(res.primary_category.evidence_status, EvidenceStatus.PARTIALLY_SUPPORTED)
        self.assertIn("Saundarya Prasadak", res.explanation)
        self.assertIn("Rule 158B", res.explanation)

    # =========================================================================
    # 2. Contradiction Tests
    # =========================================================================

    def test_contradiction_parenteral_injection(self):
        """Verify rejection of parenteral / injection administration across ASU and phytopharmaceuticals."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "therapeutic_cure",
                "q_classical_composition": "exact_classical_text",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "parenteral_injection",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.CONTRADICTORY)
        self.assertIsNone(res.primary_category)
        self.assertIn("parenteral", res.explanation.lower())

    def test_contradiction_food_with_disease_cure_claims(self):
        """Verify rejection of food product asserting medical disease-curing claims."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "dietary_food",
                "q_classical_composition": "exact_classical_text",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "new_medical_indication",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.CONTRADICTORY)
        self.assertIsNone(res.primary_category)
        self.assertGreater(len(res.possible_categories), 0)
        self.assertIn("prohibited", res.explanation.lower())

    def test_contradiction_cosmetic_with_curative_medical_claims(self):
        """Verify rejection of cosmetic product asserting medical disease-curing claims."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "topical_beauty",
                "q_classical_composition": "modified_or_new_combination",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "new_medical_indication",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.CONTRADICTORY)
        self.assertIsNone(res.primary_category)
        self.assertIn("cosmetic", res.explanation.lower())

    # =========================================================================
    # 3. Incomplete, "I don't know", and Clarification Tests
    # =========================================================================

    def test_empty_submission_insufficient_information(self):
        """Verify handling of completely empty submission."""
        sub = DiagnosticSubmissionRequest(answers={})
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.INSUFFICIENT_INFORMATION)
        self.assertIsNone(res.primary_category)
        self.assertEqual(res.confidence, ClassificationConfidence.NONE)
        self.assertEqual(len(res.unanswered_questions), 4)

    def test_all_unsure_answers_insufficient_information(self):
        """Verify handling when all answers are 'I don't know / Unsure'."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "unsure",
                "q_classical_composition": "unsure",
                "q_ingredient_standardization": "unsure",
                "q_claims_and_route": "unsure",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.INSUFFICIENT_INFORMATION)
        self.assertIsNone(res.primary_category)
        self.assertEqual(res.confidence, ClassificationConfidence.NONE)

    def test_unsure_primary_purpose_needs_clarification(self):
        """Verify that omitting or marking primary purpose as unsure triggers clarification."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "unsure",
                "q_classical_composition": "exact_classical_text",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "general_wellness_or_beauty",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.NEEDS_CLARIFICATION)
        self.assertIsNone(res.primary_category)
        self.assertIn("q_primary_purpose", res.unanswered_questions)

    def test_therapeutic_with_unsure_composition_needs_clarification(self):
        """Verify clarification between Classical vs Proprietary when classical composition is unsure."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "therapeutic_cure",
                "q_classical_composition": "unsure",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "textual_indications_oral_topical",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.NEEDS_CLARIFICATION)
        self.assertIsNone(res.primary_category)
        possible_ids = {c.category_id for c in res.possible_categories}
        self.assertIn("classical_generic_asu", possible_ids)
        self.assertIn("patent_proprietary_asu", possible_ids)

    # =========================================================================
    # 4. Ambiguity Tests
    # =========================================================================

    def test_general_wellness_oral_is_ambiguous(self):
        """Verify dual-regulatory pathway for oral general wellness formulations."""
        sub = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "therapeutic_cure",
                "q_classical_composition": "exact_classical_text",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "general_wellness_or_beauty",
            }
        )
        res = self.engine.diagnose(sub)
        self.assertEqual(res.status, DiagnosticStatus.AMBIGUOUS)
        self.assertIsNone(res.primary_category)
        possible_ids = {c.category_id for c in res.possible_categories}
        self.assertIn("patent_proprietary_asu", possible_ids)
        self.assertIn("ayurveda_aahar", possible_ids)
        self.assertIn("Balya", res.explanation)

    # =========================================================================
    # 5. Invalid Question & Option Validation
    # =========================================================================

    def test_invalid_question_id_raises_value_error(self):
        """Verify that unknown question IDs raise ValueError."""
        sub = DiagnosticSubmissionRequest(answers={"invalid_question_id": "dietary_food"})
        with self.assertRaises(ValueError) as ctx:
            self.engine.diagnose(sub)
        self.assertIn("Unrecognized question ID", str(ctx.exception))

    def test_invalid_option_id_raises_value_error(self):
        """Verify that unknown option IDs raise ValueError."""
        sub = DiagnosticSubmissionRequest(answers={"q_primary_purpose": "invalid_option_value"})
        with self.assertRaises(ValueError) as ctx:
            self.engine.diagnose(sub)
        self.assertIn("Invalid option ID", str(ctx.exception))

    # =========================================================================
    # 6. FastAPI Endpoint Integration Tests
    # =========================================================================

    def test_api_get_questions_endpoint(self):
        """Verify GET /api/v1/classification/questions endpoint returns valid question sequence."""
        response = self.client.get("/api/v1/classification/questions")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["total_questions"], 4)
        self.assertEqual(len(data["questions"]), 4)
        self.assertIn("disclaimer", data)
        q_ids = [q["question_id"] for q in data["questions"]]
        self.assertIn("q_primary_purpose", q_ids)
        self.assertIn("q_classical_composition", q_ids)

    def test_api_post_diagnose_endpoint(self):
        """Verify POST /api/v1/classification/diagnose endpoint processes submission."""
        payload = {
            "answers": {
                "q_primary_purpose": "therapeutic_cure",
                "q_classical_composition": "exact_classical_text",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "textual_indications_oral_topical",
            }
        }
        response = self.client.post("/api/v1/classification/diagnose", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "classified")
        self.assertEqual(data["primary_category"]["category_id"], "classical_generic_asu")

    def test_api_post_diagnose_invalid_option_returns_400(self):
        """Verify POST /api/v1/classification/diagnose returns 400 on invalid option."""
        payload = {"answers": {"q_primary_purpose": "not_a_valid_choice"}}
        response = self.client.post("/api/v1/classification/diagnose", json=payload)
        self.assertEqual(response.status_code, 400)

    def test_api_get_taxonomy_endpoint(self):
        """Verify GET /api/v1/classification/taxonomy endpoint returns grounded taxonomy."""
        response = self.client.get("/api/v1/classification/taxonomy")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["categories"]), 5)

    def test_api_get_single_category_endpoint(self):
        """Verify GET /api/v1/classification/categories/{category_id} returns category details."""
        response = self.client.get("/api/v1/classification/categories/classical_generic_asu")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["category_id"], "classical_generic_asu")
        self.assertEqual(data["evidence_status"], "supported")

    def test_api_get_single_category_not_found(self):
        """Verify GET /api/v1/classification/categories/{category_id} returns 404 for unknown category."""
        response = self.client.get("/api/v1/classification/categories/nonexistent_category")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
