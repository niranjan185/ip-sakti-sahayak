"""Reproducible benchmark evaluation framework for IP-SAKTI Sahayak.

Evaluates retrieval Recall@k, citation provenance correctness, correct abstention rate,
and false abstention rate over the curated legal benchmark against the real ChromaDB corpus.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

from backend.app.core.constants import Jurisdiction
from backend.app.schemas.query import QueryResponse
from backend.app.schemas.retrieval import RetrievalRequest, RetrievedChunk
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.retrieval.query_framing import QueryFramer
from backend.app.services.retrieval.retriever import LegalRetriever


class EvaluationResult(BaseModel):
    """Detailed query-level evaluation result."""
    query_id: str
    category: str
    query: str
    should_abstain: bool
    actual_abstained: bool
    evidence_indicator: str
    expected_section_ref: Optional[str] = None
    retrieved_sections: List[str] = Field(default_factory=list)
    recall_at_1: bool = False
    recall_at_5: bool = False
    citation_count: int = 0
    citation_provenance_valid: bool = True
    abstention_correct: bool = False
    passed: bool = False
    failure_reasons: List[str] = Field(default_factory=list)
    answer_snippet: str = ""


class BenchmarkSummary(BaseModel):
    """Aggregate benchmark performance metrics."""
    benchmark_version: str
    timestamp: str
    total_queries: int
    supported_queries: int
    abstention_queries: int
    passed_queries: int
    overall_pass_rate: float
    recall_at_1: float
    recall_at_5: float
    citation_provenance_rate: float
    true_positive_abstention_rate: float
    false_abstention_rate: float


class BenchmarkEvaluator:
    """Orchestrates benchmark evaluation against live ChromaDB collection."""

    def __init__(
        self,
        benchmark_path: Optional[str] = None,
        retriever: Optional[LegalRetriever] = None,
        generator: Optional[GroundedAnswerGenerator] = None,
    ):
        self.benchmark_path = Path(benchmark_path or "data/eval/benchmark_dataset.json")
        self.framer = QueryFramer()
        self.retriever = retriever or LegalRetriever(query_framer=self.framer)
        self.generator = generator or GroundedAnswerGenerator()

    def load_dataset(self) -> Dict[str, Any]:
        """Load benchmark dataset from JSON file."""
        if not self.benchmark_path.exists():
            raise FileNotFoundError(f"Benchmark dataset not found at {self.benchmark_path}")
        with open(self.benchmark_path, "r", encoding="utf-8") as f:
            return json.load(f)

    def evaluate_item(self, item: Dict[str, Any]) -> EvaluationResult:
        """Run single benchmark item through retrieval and generation pipeline."""
        query_text = item["query"]
        should_abstain = item.get("should_abstain", False)
        expected_sec = item.get("expected_section_ref")
        jurisdiction_val = item.get("jurisdiction", "INDIA")
        jurisdiction = Jurisdiction.INDIA if jurisdiction_val == "INDIA" else None

        # Step 1: Query Framing & Retrieval
        framing = self.framer.frame_query(query_text)
        ret_req = RetrievalRequest(
            query=query_text,
            jurisdiction=jurisdiction or Jurisdiction.INDIA,
            top_k=5,
        )
        ret_resp = self.retriever.retrieve(ret_req, apply_reranking=True)
        retrieved_chunks = ret_resp.chunks

        # Extract retrieved section references
        retrieved_secs = [c.metadata.section_ref for c in retrieved_chunks]

        # Step 2: Generation, Claim Alignment & Abstention
        response = self.generator.generate(
            query=query_text,
            jurisdiction=jurisdiction,
            evidence_chunks=retrieved_chunks,
            framing=framing,
        )

        failures: List[str] = []

        # Evaluate Recall@1 and Recall@5
        recall_at_1 = False
        recall_at_5 = False
        if expected_sec and retrieved_chunks:
            targets = [t.strip().lower() for t in expected_sec.split(",") if t.strip()]

            def chunk_matches(chunk: RetrievedChunk) -> bool:
                c_sec = chunk.metadata.section_ref.lower().strip()
                c_ctx = chunk.parent_context.lower().strip()
                c_content = chunk.content[:450].lower()
                c_chunk_id = chunk.chunk_id.lower()

                for target in targets:
                    if target in c_sec or target in c_ctx:
                        return True
                    if target in c_content:
                        return True
                    # Check statutory clause patterns like Section 3(d), Section 3(b)
                    import re
                    match = re.search(r"section\s*(\d+[a-z]?)\s*(\([a-z0-9]+\))", target)
                    if match:
                        sec_num = match.group(1)
                        clause = match.group(2)  # e.g. "(d)"
                        if f"section {sec_num}" in c_sec or f"sec-{sec_num}" in c_chunk_id:
                            if clause in c_content or f"[{clause[1:]}" in c_content:
                                return True
                    # Check chapter iv-a in Drugs and Cosmetics Act
                    if "chapter iv-a" in target or "chapter iva" in target:
                        if "chapter iv-a" in c_content or "chapter iva" in c_content or "chapter iva" in c_sec or "33b" in c_sec:
                            return True
                return False

            if chunk_matches(retrieved_chunks[0]):
                recall_at_1 = True

            for c in retrieved_chunks:
                if chunk_matches(c):
                    recall_at_5 = True
                    break

            if not recall_at_5 and not should_abstain:
                failures.append(f"Expected section '{expected_sec}' not found in top 5 retrieved chunks: {retrieved_secs}")

        # Evaluate Abstention correctness
        abstention_correct = (response.is_abstention == should_abstain)
        if not abstention_correct:
            if should_abstain and not response.is_abstention:
                failures.append("System failed to abstain on query requiring safe abstention.")
            elif not should_abstain and response.is_abstention:
                failures.append(f"System erroneously abstained on supported query. Reason: {response.answer}")

        # Evaluate Citation Provenance correctness
        citation_provenance_valid = True
        if should_abstain:
            if len(response.citations) > 0:
                citation_provenance_valid = False
                failures.append(f"Abstained query emitted {len(response.citations)} unexpected citations.")
        else:
            # Check every citation corresponds to retrieved chunk
            retrieved_chunk_doc_ids = {c.metadata.document_id.lower().strip() for c in retrieved_chunks}
            for cit in response.citations:
                if cit.document_id.lower().strip() not in retrieved_chunk_doc_ids:
                    citation_provenance_valid = False
                    failures.append(f"Citation emitted unverified document ID: {cit.document_id}")

        # Overall pass condition
        passed = (len(failures) == 0)

        return EvaluationResult(
            query_id=item["id"],
            category=item.get("category", "general_legal"),
            query=query_text,
            should_abstain=should_abstain,
            actual_abstained=response.is_abstention,
            evidence_indicator=response.evidence_indicator.value,
            expected_section_ref=expected_sec,
            retrieved_sections=retrieved_secs,
            recall_at_1=recall_at_1,
            recall_at_5=recall_at_5,
            citation_count=len(response.citations),
            citation_provenance_valid=citation_provenance_valid,
            abstention_correct=abstention_correct,
            passed=passed,
            failure_reasons=failures,
            answer_snippet=response.answer[:140] if response.answer else "",
        )

    def run_benchmark(self, save_results_path: Optional[str] = "data/eval/benchmark_results.json") -> Tuple[BenchmarkSummary, List[EvaluationResult]]:
        """Run all benchmark items and compute summary metrics."""
        dataset = self.load_dataset()
        queries = dataset.get("queries", [])
        results: List[EvaluationResult] = []

        for item in queries:
            res = self.evaluate_item(item)
            results.append(res)

        # Aggregate metrics
        total = len(results)
        supported = [r for r in results if not r.should_abstain]
        abstentions = [r for r in results if r.should_abstain]

        passed_count = sum(1 for r in results if r.passed)
        overall_pass_rate = round((passed_count / total * 100) if total else 0.0, 2)

        recalled_1_count = sum(1 for r in supported if r.recall_at_1)
        recalled_5_count = sum(1 for r in supported if r.recall_at_5)
        recall_at_1 = round((recalled_1_count / len(supported) * 100) if supported else 0.0, 2)
        recall_at_5 = round((recalled_5_count / len(supported) * 100) if supported else 0.0, 2)

        valid_citations_count = sum(1 for r in results if r.citation_provenance_valid)
        citation_provenance_rate = round((valid_citations_count / total * 100) if total else 0.0, 2)

        correct_abstentions = sum(1 for r in abstentions if r.actual_abstained)
        tp_abstention_rate = round((correct_abstentions / len(abstentions) * 100) if abstentions else 0.0, 2)

        false_abstentions = sum(1 for r in supported if r.actual_abstained)
        fp_abstention_rate = round((false_abstentions / len(supported) * 100) if supported else 0.0, 2)

        summary = BenchmarkSummary(
            benchmark_version=dataset.get("benchmark_version", "1.0.0"),
            timestamp=datetime.now(timezone.utc).isoformat(),
            total_queries=total,
            supported_queries=len(supported),
            abstention_queries=len(abstentions),
            passed_queries=passed_count,
            overall_pass_rate=overall_pass_rate,
            recall_at_1=recall_at_1,
            recall_at_5=recall_at_5,
            citation_provenance_rate=citation_provenance_rate,
            true_positive_abstention_rate=tp_abstention_rate,
            false_abstention_rate=fp_abstention_rate,
        )

        if save_results_path:
            out_file = Path(save_results_path)
            out_file.parent.mkdir(parents=True, exist_ok=True)
            with open(out_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "summary": summary.model_dump(),
                        "results": [r.model_dump() for r in results],
                    },
                    f,
                    indent=2,
                )

        return summary, results
