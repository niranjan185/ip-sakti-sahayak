"""Unit and contract tests for Multi-Jurisdiction Benchmark Evaluation and Metrics Engine (Task 3.5)."""

import json
from pathlib import Path
import unittest

from backend.app.services.evaluation.evaluator import (
    BenchmarkEvaluator,
    EvaluationResult,
    BenchmarkSummary,
    JurisdictionMetrics,
)


class TestBenchmarkEvaluation(unittest.TestCase):
    """Test benchmark dataset integrity, multi-jurisdictional calculation, and isolation metrics."""

    def setUp(self):
        self.dataset_path = Path("data/eval/benchmark_dataset.json")
        self.evaluator = BenchmarkEvaluator(benchmark_path=str(self.dataset_path))

    def test_01_benchmark_dataset_integrity_and_case_ids(self):
        """Verify benchmark dataset exists, contains >= 50 queries across all 3 jurisdictions, and adheres to schema."""
        self.assertTrue(self.dataset_path.exists(), "Benchmark dataset file must exist")
        data = self.evaluator.load_dataset()

        self.assertIn("queries", data)
        queries = data["queries"]
        self.assertGreaterEqual(len(queries), 50, "Multi-jurisdiction benchmark must contain at least 50 questions")

        required_keys = {"id", "category", "query", "should_abstain", "jurisdiction"}
        jurisdictions_found = set()
        categories_found = set()

        seen_ids = set()
        for q in queries:
            self.assertNotIn(q["id"], seen_ids, f"Duplicate query ID detected: {q['id']}")
            seen_ids.add(q["id"])

            for k in required_keys:
                self.assertIn(k, q, f"Query {q.get('id')} missing required key '{k}'")

            jurisdictions_found.add(q["jurisdiction"])
            categories_found.add(q["category"])

            if not q["should_abstain"]:
                if q["jurisdiction"] == "COMPARATIVE":
                    self.assertTrue(
                        bool(q.get("expected_india_section_ref") or q.get("expected_intl_section_ref")),
                        f"Comparative query {q['id']} must define expected partition section references",
                    )
                else:
                    self.assertIsNotNone(
                        q.get("expected_section_ref"),
                        f"Supported query {q['id']} must define expected_section_ref",
                    )

        self.assertIn("INDIA", jurisdictions_found)
        self.assertIn("INTERNATIONAL", jurisdictions_found)
        self.assertIn("COMPARATIVE", jurisdictions_found)

    def test_02_retrieval_and_mrr_metrics_calculation(self):
        """Verify Recall@1, Recall@5, Recall@10, and MRR calculations."""
        results = [
            # 1. Rank 1 match (MRR = 1.0)
            EvaluationResult(
                query_id="TEST-01",
                category="eligibility_patentability",
                query="Query 1",
                jurisdiction="INDIA",
                should_abstain=False,
                actual_abstained=False,
                evidence_indicator="High",
                expected_section_ref="Section 3(p)",
                recall_at_1=True,
                recall_at_5=True,
                recall_at_10=True,
                reciprocal_rank=1.0,
                citation_count=1,
                citation_provenance_valid=True,
                abstention_correct=True,
                passed=True,
            ),
            # 2. Rank 3 match (MRR = 0.3333)
            EvaluationResult(
                query_id="TEST-02",
                category="procedure_application",
                query="Query 2",
                jurisdiction="INDIA",
                should_abstain=False,
                actual_abstained=False,
                evidence_indicator="Medium",
                expected_section_ref="Section 25",
                recall_at_1=False,
                recall_at_5=True,
                recall_at_10=True,
                reciprocal_rank=0.3333,
                citation_count=1,
                citation_provenance_valid=True,
                abstention_correct=True,
                passed=True,
            ),
            # 3. Not found in top 10 (MRR = 0.0)
            EvaluationResult(
                query_id="TEST-03",
                category="procedure_application",
                query="Query 3",
                jurisdiction="INDIA",
                should_abstain=False,
                actual_abstained=False,
                evidence_indicator="Low",
                expected_section_ref="Rule 158B",
                recall_at_1=False,
                recall_at_5=False,
                recall_at_10=False,
                reciprocal_rank=0.0,
                citation_count=1,
                citation_provenance_valid=True,
                abstention_correct=True,
                passed=False,
            ),
        ]

        metrics = self.evaluator._compute_group_metrics(results)
        self.assertEqual(metrics.total_queries, 3)
        self.assertEqual(metrics.supported_queries, 3)
        self.assertEqual(round(metrics.recall_at_1, 2), 33.33)
        self.assertEqual(round(metrics.recall_at_5, 2), 66.67)
        self.assertEqual(round(metrics.recall_at_10, 2), 66.67)
        expected_mrr = round((1.0 + 0.3333 + 0.0) / 3, 4)
        self.assertEqual(metrics.mrr, expected_mrr)

    def test_03_comparative_partition_metrics_calculation(self):
        """Verify dual-partition coverage calculation for comparative results."""
        results = [
            # 1. Dual coverage satisfied
            EvaluationResult(
                query_id="COMP-01",
                category="eligibility_patentability",
                query="Comp 1",
                jurisdiction="COMPARATIVE",
                should_abstain=False,
                actual_abstained=False,
                evidence_indicator="High",
                expected_india_section_ref="Section 3(p)",
                expected_intl_section_ref="Article 27",
                recall_at_1=True,
                recall_at_5=True,
                recall_at_10=True,
                reciprocal_rank=1.0,
                dual_partition_coverage=True,
                passed=True,
            ),
            # 2. Dual coverage missing one side
            EvaluationResult(
                query_id="COMP-02",
                category="biodiversity_abs",
                query="Comp 2",
                jurisdiction="COMPARATIVE",
                should_abstain=False,
                actual_abstained=False,
                evidence_indicator="Medium",
                expected_india_section_ref="Section 6",
                expected_intl_section_ref="Article 15",
                recall_at_1=False,
                recall_at_5=False,
                recall_at_10=False,
                reciprocal_rank=0.5,
                dual_partition_coverage=False,
                passed=False,
            ),
        ]

        metrics = self.evaluator._compute_group_metrics(results)
        self.assertEqual(metrics.total_queries, 2)
        self.assertEqual(metrics.dual_partition_coverage_rate, 50.0)

    def test_04_jurisdiction_contamination_detection(self):
        """Verify jurisdiction contamination detection flags contaminated cases."""
        results = [
            EvaluationResult(
                query_id="TEST-CLEAN",
                category="eligibility_patentability",
                query="Clean query",
                jurisdiction="INDIA",
                should_abstain=False,
                actual_abstained=False,
                evidence_indicator="High",
                is_contaminated=False,
                passed=True,
            ),
            EvaluationResult(
                query_id="TEST-CONTAMINATED",
                category="eligibility_patentability",
                query="Contaminated query",
                jurisdiction="INDIA",
                should_abstain=False,
                actual_abstained=False,
                evidence_indicator="High",
                is_contaminated=True,
                contamination_details="Non-India chunk leaked",
                passed=False,
            ),
        ]

        metrics = self.evaluator._compute_group_metrics(results)
        self.assertEqual(metrics.contamination_events, 1)
        self.assertEqual(metrics.contamination_rate, 50.0)

    def test_05_citation_provenance_and_abstention_evaluation(self):
        """Verify citation provenance correctness and safe abstention evaluation."""
        results = [
            # True positive abstention
            EvaluationResult(
                query_id="ABSTAIN-01",
                category="general_legal",
                query="Out of domain",
                jurisdiction="INDIA",
                should_abstain=True,
                actual_abstained=True,
                evidence_indicator="Abstain",
                citation_count=0,
                citation_provenance_valid=True,
                abstention_correct=True,
                passed=True,
            ),
            # False negative abstention (should abstain but answered)
            EvaluationResult(
                query_id="ABSTAIN-02",
                category="general_legal",
                query="Out of domain 2",
                jurisdiction="INTERNATIONAL",
                should_abstain=True,
                actual_abstained=False,
                evidence_indicator="Low",
                citation_count=2,
                citation_provenance_valid=False,
                abstention_correct=False,
                passed=False,
            ),
        ]

        metrics = self.evaluator._compute_group_metrics(results)
        self.assertEqual(metrics.true_positive_abstention_rate, 50.0)
        self.assertEqual(metrics.citation_provenance_rate, 50.0)


if __name__ == "__main__":
    unittest.main()
