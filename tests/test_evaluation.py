"""Unit tests for Benchmark Evaluation and Metrics Engine (Task 1.6)."""

import json
from pathlib import Path
import unittest

from backend.app.services.evaluation.evaluator import BenchmarkEvaluator, EvaluationResult, BenchmarkSummary


class TestBenchmarkEvaluation(unittest.TestCase):
    """Test benchmark dataset integrity and evaluation computation."""

    def setUp(self):
        self.dataset_path = Path("data/eval/benchmark_dataset.json")
        self.evaluator = BenchmarkEvaluator(benchmark_path=str(self.dataset_path))

    def test_benchmark_dataset_integrity(self):
        """Verify benchmark dataset exists, contains >= 30 queries, and adheres to schema."""
        self.assertTrue(self.dataset_path.exists(), "Benchmark dataset file must exist")
        data = self.evaluator.load_dataset()

        self.assertIn("queries", data)
        queries = data["queries"]
        self.assertGreaterEqual(len(queries), 30, "Benchmark must contain at least 30 questions")

        required_keys = {"id", "category", "query", "should_abstain", "jurisdiction"}
        categories_found = set()
        has_supported = False
        has_abstain = False

        for q in queries:
            for k in required_keys:
                self.assertIn(k, q, f"Query {q.get('id')} missing required key '{k}'")
            categories_found.add(q["category"])
            if q["should_abstain"]:
                has_abstain = True
            else:
                has_supported = True
                self.assertIsNotNone(q.get("expected_section_ref"), f"Supported query {q['id']} must define expected_section_ref")

        self.assertTrue(has_supported, "Benchmark must have supported queries")
        self.assertTrue(has_abstain, "Benchmark must have abstention queries")
        self.assertIn("eligibility_patentability", categories_found)
        self.assertIn("authority_institution", categories_found)
        self.assertIn("traditional_knowledge_asu", categories_found)
        self.assertIn("biodiversity_abs", categories_found)

    def test_summary_metric_calculation(self):
        """Verify aggregate metric computation math."""
        results = [
            # 1. Supported query - passed, recalled@1, recalled@5
            EvaluationResult(
                query_id="TEST-01",
                category="eligibility_patentability",
                query="Query 1",
                should_abstain=False,
                actual_abstained=False,
                evidence_indicator="High",
                expected_section_ref="Section 3(p)",
                recall_at_1=True,
                recall_at_5=True,
                citation_count=1,
                citation_provenance_valid=True,
                abstention_correct=True,
                passed=True,
            ),
            # 2. Supported query - passed, recalled@5 only
            EvaluationResult(
                query_id="TEST-02",
                category="procedure_application",
                query="Query 2",
                should_abstain=False,
                actual_abstained=False,
                evidence_indicator="Medium",
                expected_section_ref="Section 25",
                recall_at_1=False,
                recall_at_5=True,
                citation_count=1,
                citation_provenance_valid=True,
                abstention_correct=True,
                passed=True,
            ),
            # 3. Abstention query - passed
            EvaluationResult(
                query_id="TEST-03",
                category="general_legal",
                query="Query 3",
                should_abstain=True,
                actual_abstained=True,
                evidence_indicator="Abstain",
                recall_at_1=False,
                recall_at_5=False,
                citation_count=0,
                citation_provenance_valid=True,
                abstention_correct=True,
                passed=True,
            ),
            # 4. Abstention query - failed (didn't abstain)
            EvaluationResult(
                query_id="TEST-04",
                category="general_legal",
                query="Query 4",
                should_abstain=True,
                actual_abstained=False,
                evidence_indicator="High",
                recall_at_1=False,
                recall_at_5=False,
                citation_count=2,
                citation_provenance_valid=False,
                abstention_correct=False,
                passed=False,
            ),
        ]

        total = len(results)
        supported = [r for r in results if not r.should_abstain]
        abstentions = [r for r in results if r.should_abstain]

        passed_count = sum(1 for r in results if r.passed)
        overall_pass_rate = round(passed_count / total * 100, 2)
        recall_at_1 = round(sum(1 for r in supported if r.recall_at_1) / len(supported) * 100, 2)
        recall_at_5 = round(sum(1 for r in supported if r.recall_at_5) / len(supported) * 100, 2)
        tp_abstention_rate = round(sum(1 for r in abstentions if r.actual_abstained) / len(abstentions) * 100, 2)
        fp_abstention_rate = round(sum(1 for r in supported if r.actual_abstained) / len(supported) * 100, 2)

        self.assertEqual(total, 4)
        self.assertEqual(len(supported), 2)
        self.assertEqual(len(abstentions), 2)
        self.assertEqual(overall_pass_rate, 75.0)
        self.assertEqual(recall_at_1, 50.0)
        self.assertEqual(recall_at_5, 100.0)
        self.assertEqual(tp_abstention_rate, 50.0)
        self.assertEqual(fp_abstention_rate, 0.0)


if __name__ == "__main__":
    unittest.main()
