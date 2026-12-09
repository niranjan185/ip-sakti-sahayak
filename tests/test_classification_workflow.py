"""Unit and integration tests for Task 2.4 — Formulation Classification Workflow & Guidance Generation.

Verifies the 10 required workflow scenarios:
1. Successful diagnostic workflow (question retrieval -> answer submission -> classification)
2. Valid category passed to legal query (category soft boosts applied, applied_category recorded)
3. Ambiguous diagnostic result does not force category (primary_category is None, dual pathways surfaced)
4. Contradictory result does not force category (statutory bar flagged, primary_category is None)
5. User changing a previous answer (clean transition from one category to another)
6. Resetting the workflow (clearing state removes category routing)
7. Query without category preserves existing Phase 1 behavior
8. Citation rendering and evidence indicators remain functional
9. Safe abstention remains functional even with an active category context
10. API failures and invalid inputs are handled clearly
"""

from datetime import date
import unittest

from backend.app.core.constants import DocumentType, EvidenceLevel, Jurisdiction, LegalStatus
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.product_classification import (
    ClassificationConfidence,
    DiagnosticResponse,
    DiagnosticStatus,
    DiagnosticSubmissionRequest,
    EvidenceStatus,
)
from backend.app.schemas.query import QueryRequest, QueryResponse
from backend.app.schemas.retrieval import RetrievalRequest, RetrievedChunk
from backend.app.services.classification.decision_tree import (
    DiagnosticDecisionTreeEngine,
    get_diagnostic_decision_tree_engine,
)
from backend.app.services.classification.taxonomy import (
    ProductTaxonomyService,
    get_product_taxonomy_service,
)
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.retrieval.query_framing import QueryCategory, QueryFramer
from backend.app.services.retrieval.reranker import AuthorityAwareReranker
from backend.app.services.retrieval.retriever import LegalRetriever


def _create_mock_chunk(
    chunk_id: str,
    doc_id: str,
    doc_type: str,
    section_ref: str,
    parent_ctx: str,
    content: str,
    score: float = 0.85,
    jurisdiction: str = "INDIA",
    title: str = "The Drugs and Cosmetics Act, 1940",
) -> RetrievedChunk:
    """Helper to assemble a structural chunk with full 16-field legal metadata."""
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        title=title,
        authority="Govt Authority",
        jurisdiction=Jurisdiction(jurisdiction),
        document_type=DocumentType(doc_type),
        section_ref=section_ref,
        parent_context=parent_ctx,
        applicable_domain=["IPR", "Traditional Knowledge"],
        status=LegalStatus.ACTIVE,
        source_url="https://example.gov.in",
        source_snapshot="snapshot.pdf",
        retrieval_date=date(2026, 11, 2),
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context=parent_ctx,
        structure_type=doc_type,
        page_start=1,
        page_end=2,
        is_ambiguous_structure=False,
        score=score,
        distance=round(1.0 - score, 4),
        metadata=meta,
    )


class TestFormulationClassificationWorkflow(unittest.TestCase):
    """End-to-end unit and integration tests for Task 2.4."""

    def setUp(self):
        self.engine = get_diagnostic_decision_tree_engine()
        self.taxonomy_service = get_product_taxonomy_service()
        self.reranker = AuthorityAwareReranker()
        self.generator = GroundedAnswerGenerator()
        self.retriever = LegalRetriever()

    def test_01_successful_diagnostic_workflow(self):
        """1. Diagnostic questions retrieved, answered, and evaluated into a classified outcome."""
        # Step A: Retrieve questions
        q_resp = self.engine.get_questions()
        self.assertEqual(q_resp.total_questions, 4)
        self.assertEqual(len(q_resp.questions), 4)

        # Step B: Submit classical ASU answers
        submission = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "therapeutic_cure",
                "q_classical_composition": "exact_classical_text",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "textual_indications_oral_topical",
            }
        )
        res = self.engine.diagnose(submission)

        # Step C: Verify classification outcome
        self.assertEqual(res.status, DiagnosticStatus.CLASSIFIED)
        self.assertIsNotNone(res.primary_category)
        self.assertEqual(res.primary_category.category_id, "classical_generic_asu")
        self.assertEqual(res.confidence, ClassificationConfidence.HIGH)
        self.assertEqual(res.primary_category.evidence_status, EvidenceStatus.SUPPORTED)
        self.assertIn("Section 3(a)", res.explanation)
        self.assertIn("legal advice", res.disclaimer.lower())

    def test_02_valid_category_passed_to_legal_query(self):
        """2. Valid category from diagnostic outcome is passed to retrieval and applied in query response."""
        # Diagnostic gives classical_generic_asu
        cat_id = "classical_generic_asu"

        classical_chunk = _create_mock_chunk(
            chunk_id="dca-sched-1",
            doc_id="doc-drugs_and_cosmetics_act_1940",
            doc_type="Statute",
            section_ref="First Schedule",
            parent_ctx="[The Drugs and Cosmetics Act, 1940 > First Schedule > Ayurvedic books]",
            content="The First Schedule specifies authoritative books of Ayurvedic medicine including Charaka Samhita, Sushruta Samhita for classical manufacture.",
            score=0.80,
            title="The Drugs and Cosmetics Act, 1940",
        )
        generic_chunk = _create_mock_chunk(
            chunk_id="pat-sec-39",
            doc_id="doc-73b5bf10_b04e_4f45_abef_87ff117315dc",
            doc_type="Statute",
            section_ref="Section 39",
            parent_ctx="[The Patents Act, 1970 > Section 39]",
            content="Residents not to apply for patents outside India without prior permission",
            score=0.81,
            title="The Patents Act, 1970",
        )

        query = "What authoritative books govern classical Ayurvedic formulation manufacturing?"

        # Rerank with category context
        reranked = self.reranker.rerank(
            query=query,
            chunks=[generic_chunk, classical_chunk],
            top_k=2,
            product_category=cat_id,
        )
        # Classical chunk should outrank generic chunk (+0.07 boost)
        self.assertEqual(reranked[0].chunk_id, "dca-sched-1")

        # Generate response
        resp = self.generator.generate(
            query=query,
            jurisdiction=Jurisdiction.INDIA,
            evidence_chunks=reranked,
            product_category=cat_id,
        )
        self.assertEqual(resp.applied_category, "classical_generic_asu")
        self.assertFalse(resp.is_abstention)
        self.assertTrue(len(resp.citations) >= 1)

    def test_03_ambiguous_diagnostic_result_does_not_force_category(self):
        """3. Ambiguous formulation surfaces multiple candidate categories without forcing routing."""
        # Dual-route: general wellness oral formulation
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
        candidate_ids = {c.category_id for c in res.possible_categories}
        self.assertIn("patent_proprietary_asu", candidate_ids)
        self.assertIn("ayurveda_aahar", candidate_ids)

        # When category is None, query generator does not set applied_category
        c1 = _create_mock_chunk("c1", "doc-1", "Statute", "Section 10", "[Ctx]", "Content A", score=0.85)
        resp = self.generator.generate(
            query="What are the regulatory requirements for wellness formulations?",
            jurisdiction=Jurisdiction.INDIA,
            evidence_chunks=[c1],
            product_category=None,
        )
        self.assertIsNone(resp.applied_category)

    def test_04_contradictory_result_does_not_force_category(self):
        """4. Contradictory answers trigger explicit contradiction bar and do not force category."""
        # Parenteral / injection route barred for ASU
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
        self.assertEqual(res.confidence, ClassificationConfidence.HIGH)
        self.assertIn("Section 3(h)", res.explanation)
        self.assertIn("Rule 2(eb)", res.explanation)

    def test_05_user_changing_previous_answer(self):
        """5. Modifying answers cleanly transitions the diagnostic outcome to a new category."""
        # Initial submission: Classical ASU
        sub_classical = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "therapeutic_cure",
                "q_classical_composition": "exact_classical_text",
                "q_ingredient_standardization": "traditional_crude_processing",
                "q_claims_and_route": "textual_indications_oral_topical",
            }
        )
        res1 = self.engine.diagnose(sub_classical)
        self.assertEqual(res1.primary_category.category_id, "classical_generic_asu")

        # User revises answers: modifies to purified standardized fractions
        sub_phytopharm = DiagnosticSubmissionRequest(
            answers={
                "q_primary_purpose": "therapeutic_cure",
                "q_classical_composition": "purified_extract_fractions",
                "q_ingredient_standardization": "standardized_purified_fractions",
                "q_claims_and_route": "new_medical_indication",
            }
        )
        res2 = self.engine.diagnose(sub_phytopharm)
        self.assertEqual(res2.status, DiagnosticStatus.CLASSIFIED)
        self.assertEqual(res2.primary_category.category_id, "phytopharmaceutical")
        self.assertIn("Rule 2(eb)", res2.explanation)

    def test_06_resetting_workflow(self):
        """6. Resetting workflow removes active category context, restoring unconstrained baseline."""
        c_classical = _create_mock_chunk("c-cl", "doc-dca", "Statute", "First Schedule", "[Ctx]", "Classical text", score=0.80)
        c_general = _create_mock_chunk("c-gen", "doc-pat", "Statute", "Section 10", "[Ctx]", "General text", score=0.81)

        # With category
        reranked_with_cat = self.reranker.rerank(
            query="Classical text requirements",
            chunks=[c_general, c_classical],
            top_k=2,
            product_category="classical_generic_asu",
        )
        self.assertEqual(reranked_with_cat[0].chunk_id, "c-cl")

        # After workflow reset (category cleared)
        reranked_reset = self.reranker.rerank(
            query="Classical text requirements",
            chunks=[c_general, c_classical],
            top_k=2,
            product_category=None,
        )
        # c_general has higher raw score (0.81 vs 0.80)
        self.assertEqual(reranked_reset[0].chunk_id, "c-gen")

    def test_07_query_without_category_preserves_existing_behavior(self):
        """7. Query without category retains unmodified baseline scoring and rank order."""
        c1 = _create_mock_chunk("c1", "doc-1", "Statute", "Section 10", "[Ctx]", "Content A", score=0.85)
        c2 = _create_mock_chunk("c2", "doc-2", "Statute", "Section 20", "[Ctx]", "Content B", score=0.80)

        reranked = self.reranker.rerank(
            query="General procedural requirements",
            chunks=[c1, c2],
            top_k=2,
            product_category=None,
        )
        self.assertEqual(reranked[0].chunk_id, "c1")
        self.assertEqual(reranked[1].chunk_id, "c2")

    def test_08_citation_rendering_and_evidence_indicators_remain_functional(self):
        """8. Generated responses with category include verified citations and evidence indicators."""
        c = _create_mock_chunk(
            chunk_id="dca-sec-3-a",
            doc_id="doc-drugs_and_cosmetics_act_1940",
            doc_type="Statute",
            section_ref="Section 3(a)",
            parent_ctx="[The Drugs and Cosmetics Act, 1940 > Section 3(a)]",
            content="3. Definitions.—(a) Ayurvedic, Siddha or Unani drug includes all medicines intended for internal or external use in human beings or animals and manufactured exclusively in accordance with the First Schedule.",
            score=0.90,
            title="The Drugs and Cosmetics Act, 1940",
        )
        resp = self.generator.generate(
            query="What is the definition of Ayurvedic drug under Section 3(a)?",
            jurisdiction=Jurisdiction.INDIA,
            evidence_chunks=[c],
            product_category="classical_generic_asu",
        )
        self.assertEqual(resp.applied_category, "classical_generic_asu")
        self.assertEqual(resp.evidence_indicator, EvidenceLevel.HIGH)
        self.assertEqual(len(resp.citations), 1)
        self.assertEqual(resp.citations[0].document_id, "doc-drugs_and_cosmetics_act_1940")
        self.assertEqual(resp.citations[0].section_ref, "Section 3(a)")
        self.assertIn("not legal advice", resp.disclaimer.lower())

    def test_09_safe_abstention_remains_functional_with_category(self):
        """9. Safe abstention triggers for out-of-domain queries even when an active category is present."""
        resp = self.generator.generate(
            query="What are the real estate zoning regulations in France?",
            jurisdiction=Jurisdiction.INDIA,
            evidence_chunks=[],
            product_category="classical_generic_asu",
        )
        self.assertTrue(resp.is_abstention)
        self.assertEqual(resp.evidence_indicator, EvidenceLevel.ABSTAIN)
        self.assertEqual(len(resp.citations), 0)
        self.assertTrue(
            "Safe Abstention" in resp.answer or "Unable to provide substantive guidance" in resp.answer
        )

    def test_10_api_failures_and_invalid_inputs_handled_clearly(self):
        """10. Validation failures raise expected exceptions and invalid category strings are ignored."""
        # Unrecognized question ID raises ValueError
        with self.assertRaises(ValueError) as ctx1:
            self.engine.diagnose(DiagnosticSubmissionRequest(answers={"bogus_question": "dietary_food"}))
        self.assertIn("Unrecognized question ID", str(ctx1.exception))

        # Unrecognized option ID raises ValueError
        with self.assertRaises(ValueError) as ctx2:
            self.engine.diagnose(DiagnosticSubmissionRequest(answers={"q_primary_purpose": "bogus_option"}))
        self.assertIn("Invalid option ID", str(ctx2.exception))

        # Invalid category passed to generator is safely ignored (applied_category remains None)
        c = _create_mock_chunk("c1", "doc-1", "Statute", "Section 1", "[Ctx]", "Content", score=0.85)
        resp = self.generator.generate(
            query="Any query",
            jurisdiction=Jurisdiction.INDIA,
            evidence_chunks=[c],
            product_category="non_existent_category",
        )
        self.assertIsNone(resp.applied_category)


if __name__ == "__main__":
    unittest.main()
