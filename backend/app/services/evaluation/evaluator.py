"""Reproducible multi-jurisdiction benchmark evaluation framework for IP-SAKTI Sahayak (Task 3.5).

Evaluates retrieval Recall@k (k=1, 5, 10), MRR, citation provenance correctness,
jurisdiction isolation (zero-contamination tracking), comparative dual-partition coverage,
and safe abstention over the curated legal benchmark against the real ChromaDB corpus.
"""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
from pydantic import BaseModel, Field

# Ensure HuggingFace offline mode is active for fast, reliable evaluation
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.retrieval import RetrievalRequest, RetrievedChunk
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.retrieval.query_framing import QueryFramer
from backend.app.services.retrieval.retriever import LegalRetriever


class EvaluationResult(BaseModel):
    """Detailed query-level evaluation result."""
    query_id: str
    category: str
    query: str
    jurisdiction: str
    should_abstain: bool
    actual_abstained: bool
    evidence_indicator: str
    expected_section_ref: Optional[str] = None
    expected_india_section_ref: Optional[str] = None
    expected_intl_section_ref: Optional[str] = None
    retrieved_sections: List[str] = Field(default_factory=list)
    retrieved_india_sections: List[str] = Field(default_factory=list)
    retrieved_intl_sections: List[str] = Field(default_factory=list)
    recall_at_1: bool = False
    recall_at_5: bool = False
    recall_at_10: bool = False
    reciprocal_rank: float = 0.0
    india_recall_at_1: Optional[bool] = None
    india_recall_at_5: Optional[bool] = None
    india_recall_at_10: Optional[bool] = None
    india_mrr: Optional[float] = None
    intl_recall_at_1: Optional[bool] = None
    intl_recall_at_5: Optional[bool] = None
    intl_recall_at_10: Optional[bool] = None
    intl_mrr: Optional[float] = None
    dual_partition_coverage: Optional[bool] = None
    is_contaminated: bool = False
    contamination_details: Optional[str] = None
    citation_count: int = 0
    citation_provenance_valid: bool = True
    abstention_correct: bool = False
    passed: bool = False
    failure_reasons: List[str] = Field(default_factory=list)
    answer_snippet: str = ""


class JurisdictionMetrics(BaseModel):
    """Metrics aggregated for a specific jurisdiction mode."""
    total_queries: int = 0
    supported_queries: int = 0
    abstention_queries: int = 0
    passed_queries: int = 0
    pass_rate: float = 0.0
    recall_at_1: float = 0.0
    recall_at_5: float = 0.0
    recall_at_10: float = 0.0
    mrr: float = 0.0
    citation_provenance_rate: float = 0.0
    true_positive_abstention_rate: float = 0.0
    false_abstention_rate: float = 0.0
    contamination_events: int = 0
    contamination_rate: float = 0.0
    dual_partition_coverage_rate: Optional[float] = None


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
    recall_at_10: float
    mrr: float
    citation_provenance_rate: float
    true_positive_abstention_rate: float
    false_abstention_rate: float
    total_contamination_events: int = 0
    contamination_rate: float = 0.0
    contaminated_query_ids: List[str] = Field(default_factory=list)
    jurisdiction_breakdown: Dict[str, JurisdictionMetrics] = Field(default_factory=dict)


class BenchmarkEvaluator:
    """Orchestrates multi-jurisdictional benchmark evaluation against live ChromaDB collection."""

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

    @staticmethod
    def chunk_matches_target(chunk: RetrievedChunk, target_str: str) -> bool:
        """Evaluate if retrieved chunk matches a target legal reference."""
        if not target_str or not chunk:
            return False

        targets = [t.strip().lower() for t in target_str.split(",") if t.strip()]
        c_sec = chunk.metadata.section_ref.lower().strip()
        c_ctx = chunk.parent_context.lower().strip()
        c_content = chunk.content[:500].lower()
        c_chunk_id = chunk.chunk_id.lower()

        for target in targets:
            # 1. Exact or partial substring match in section_ref or parent_context
            if target in c_sec or target in c_ctx:
                return True
            if target in c_content:
                return True

            # 2. Treaty article pinpoint checks (e.g. "Article 27", "Article 8(j)", "Article 3")
            art_match = re.search(r"article\s*(\d+[a-z]?)(?:\.([0-9a-z]+)|\(([0-9a-z]+)\))?", target)
            if art_match:
                art_num = art_match.group(1)
                sub_clause = art_match.group(2) or art_match.group(3)
                if f"article {art_num}" in c_sec or f"art-{art_num}" in c_chunk_id:
                    if not sub_clause:
                        return True
                    if f"({sub_clause})" in c_sec or f".{sub_clause}" in c_sec or sub_clause in c_content:
                        return True

            # 3. Statutory clause patterns like Section 3(d), Section 3(p), Section 3(e)
            sec_match = re.search(r"section\s*(\d+[a-z]?)\s*(\([a-z0-9]+\))", target)
            if sec_match:
                sec_num = sec_match.group(1)
                clause = sec_match.group(2)  # e.g. "(d)"
                if f"section {sec_num}" in c_sec or f"sec-{sec_num}" in c_chunk_id:
                    if clause in c_content or f"[{clause[1:]}" in c_content:
                        return True

            # 4. Schedule and Chapter checks
            if "first schedule" in target:
                if "first schedule" in c_content or "first schedule" in c_sec or "first schedule" in c_ctx:
                    return True
            if "chapter iv-a" in target or "chapter iva" in target:
                if "chapter iv-a" in c_content or "chapter iva" in c_content or "chapter iva" in c_sec or "33b" in c_sec:
                    return True
            if "ayurveda aahar" in target:
                if "ayurveda aahar" in c_content or "ayurveda aahar" in c_ctx or "ayurveda aahar" in c_sec:
                    return True

        return False

    def evaluate_item(self, item: Dict[str, Any]) -> EvaluationResult:
        """Run single benchmark item through multi-jurisdiction retrieval and generation pipeline."""
        query_text = item["query"]
        should_abstain = item.get("should_abstain", False)
        expected_sec = item.get("expected_section_ref")
        expected_india_sec = item.get("expected_india_section_ref")
        expected_intl_sec = item.get("expected_intl_section_ref")
        jurisdiction_val = item.get("jurisdiction", "INDIA")

        try:
            jurisdiction_mode = JurisdictionMode(jurisdiction_val)
        except ValueError:
            jurisdiction_mode = JurisdictionMode.INDIA

        failures: List[str] = []

        # Step 1: Retrieval with top_k=10 for full Recall@1, Recall@5, Recall@10, and MRR
        framing = self.framer.frame_query(query_text)
        ret_req = RetrievalRequest(
            query=query_text,
            jurisdiction=jurisdiction_mode,
            top_k=10,
        )
        ret_resp = self.retriever.retrieve(ret_req, apply_reranking=True)
        retrieved_chunks = ret_resp.chunks

        retrieved_secs = [c.metadata.section_ref for c in retrieved_chunks]
        retrieved_india_secs = [c.metadata.section_ref for c in ret_resp.india_chunks]
        retrieved_intl_secs = [c.metadata.section_ref for c in ret_resp.international_chunks]

        # Step 2: Jurisdiction Isolation & Contamination Audit
        is_contaminated = False
        contamination_reasons = []

        if jurisdiction_mode == JurisdictionMode.INDIA:
            for c in retrieved_chunks:
                if c.metadata.jurisdiction != Jurisdiction.INDIA:
                    is_contaminated = True
                    contamination_reasons.append(
                        f"Non-India chunk '{c.chunk_id}' (jur: {c.metadata.jurisdiction}) leaked into INDIA retrieval"
                    )
        elif jurisdiction_mode == JurisdictionMode.INTERNATIONAL:
            for c in retrieved_chunks:
                if c.metadata.jurisdiction != Jurisdiction.INTERNATIONAL:
                    is_contaminated = True
                    contamination_reasons.append(
                        f"Non-International chunk '{c.chunk_id}' (jur: {c.metadata.jurisdiction}) leaked into INTERNATIONAL retrieval"
                    )
        elif jurisdiction_mode == JurisdictionMode.COMPARATIVE:
            for c in ret_resp.india_chunks:
                if c.metadata.jurisdiction != Jurisdiction.INDIA:
                    is_contaminated = True
                    contamination_reasons.append(f"Non-India chunk in domestic partition: {c.chunk_id}")
            for c in ret_resp.international_chunks:
                if c.metadata.jurisdiction != Jurisdiction.INTERNATIONAL:
                    is_contaminated = True
                    contamination_reasons.append(f"Non-International chunk in treaty partition: {c.chunk_id}")

        contamination_details = "; ".join(contamination_reasons) if is_contaminated else None
        if is_contaminated:
            failures.append(f"Jurisdiction contamination detected: {contamination_details}")

        # Step 3: Retrieval Quality Metrics
        recall_at_1 = False
        recall_at_5 = False
        recall_at_10 = False
        reciprocal_rank = 0.0

        india_rec1 = None
        india_rec5 = None
        india_rec10 = None
        india_mrr = None
        intl_rec1 = None
        intl_rec5 = None
        intl_rec10 = None
        intl_mrr = None
        dual_partition_coverage = None

        if jurisdiction_mode in [JurisdictionMode.INDIA, JurisdictionMode.INTERNATIONAL]:
            if expected_sec and retrieved_chunks:
                # Find rank of first matching chunk (1 to 10)
                first_rank = None
                for idx, c in enumerate(retrieved_chunks[:10], start=1):
                    if self.chunk_matches_target(c, expected_sec):
                        first_rank = idx
                        break

                if first_rank is not None:
                    recall_at_1 = (first_rank == 1)
                    recall_at_5 = (first_rank <= 5)
                    recall_at_10 = (first_rank <= 10)
                    reciprocal_rank = round(1.0 / first_rank, 4)

                if not recall_at_5 and not should_abstain:
                    failures.append(
                        f"Expected reference '{expected_sec}' not found in top 5 retrieved chunks: {retrieved_secs[:5]}"
                    )

        elif jurisdiction_mode == JurisdictionMode.COMPARATIVE:
            # Independent Indian partition evaluation
            if expected_india_sec:
                first_india_rank = None
                for idx, c in enumerate(ret_resp.india_chunks[:10], start=1):
                    if self.chunk_matches_target(c, expected_india_sec):
                        first_india_rank = idx
                        break
                if first_india_rank is not None:
                    india_rec1 = (first_india_rank == 1)
                    india_rec5 = (first_india_rank <= 5)
                    india_rec10 = (first_india_rank <= 10)
                    india_mrr = round(1.0 / first_india_rank, 4)
                else:
                    india_rec1 = False
                    india_rec5 = False
                    india_rec10 = False
                    india_mrr = 0.0
                    if not should_abstain:
                        failures.append(
                            f"Expected Indian reference '{expected_india_sec}' not found in domestic chunks: {retrieved_india_secs[:5]}"
                        )

            # Independent International partition evaluation
            if expected_intl_sec:
                first_intl_rank = None
                for idx, c in enumerate(ret_resp.international_chunks[:10], start=1):
                    if self.chunk_matches_target(c, expected_intl_sec):
                        first_intl_rank = idx
                        break
                if first_intl_rank is not None:
                    intl_rec1 = (first_intl_rank == 1)
                    intl_rec5 = (first_intl_rank <= 5)
                    intl_rec10 = (first_intl_rank <= 10)
                    intl_mrr = round(1.0 / first_intl_rank, 4)
                else:
                    intl_rec1 = False
                    intl_rec5 = False
                    intl_rec10 = False
                    intl_mrr = 0.0
                    if not should_abstain:
                        failures.append(
                            f"Expected International reference '{expected_intl_sec}' not found in treaty chunks: {retrieved_intl_secs[:5]}"
                        )

            # Comparative aggregate recall
            if expected_india_sec and expected_intl_sec:
                recall_at_1 = bool(india_rec1 and intl_rec1)
                recall_at_5 = bool(india_rec5 and intl_rec5)
                recall_at_10 = bool(india_rec10 and intl_rec10)
                reciprocal_rank = round(((india_mrr or 0.0) + (intl_mrr or 0.0)) / 2.0, 4)
                dual_partition_coverage = bool(india_rec5 and intl_rec5)
            elif expected_india_sec and not expected_intl_sec:
                # One-sided comparative inquiry with domestic focus
                recall_at_1 = bool(india_rec1)
                recall_at_5 = bool(india_rec5)
                recall_at_10 = bool(india_rec10)
                reciprocal_rank = india_mrr or 0.0
                dual_partition_coverage = bool(india_rec5)
            elif expected_intl_sec and not expected_india_sec:
                recall_at_1 = bool(intl_rec1)
                recall_at_5 = bool(intl_rec5)
                recall_at_10 = bool(intl_rec10)
                reciprocal_rank = intl_mrr or 0.0
                dual_partition_coverage = bool(intl_rec5)

        # Step 4: Generation, Claim Alignment & Abstention
        response = self.generator.generate(
            query=query_text,
            jurisdiction=jurisdiction_mode,
            evidence_chunks=retrieved_chunks,
            framing=framing,
        )

        # Check Abstention Correctness
        abstention_correct = (response.is_abstention == should_abstain)
        if not abstention_correct:
            if should_abstain and not response.is_abstention:
                failures.append("System failed to abstain on query requiring safe abstention.")
            elif not should_abstain and response.is_abstention:
                failures.append(f"System erroneously abstained on supported query. Reason: {response.answer}")

        # Check Citation Provenance & Citation Jurisdiction Isolation
        citation_provenance_valid = True
        if should_abstain:
            if len(response.citations) > 0:
                citation_provenance_valid = False
                failures.append(f"Abstained query emitted {len(response.citations)} unexpected citations.")
        else:
            retrieved_chunk_doc_ids = {c.metadata.document_id.lower().strip() for c in retrieved_chunks}
            for cit in response.citations:
                if cit.document_id.lower().strip() not in retrieved_chunk_doc_ids:
                    citation_provenance_valid = False
                    failures.append(f"Citation emitted unverified document ID: {cit.document_id}")

                # Check citation jurisdiction purity
                if jurisdiction_mode == JurisdictionMode.INDIA and cit.jurisdiction != Jurisdiction.INDIA:
                    citation_provenance_valid = False
                    failures.append(f"Citation claimed non-India jurisdiction: {cit.jurisdiction}")
                elif jurisdiction_mode == JurisdictionMode.INTERNATIONAL and cit.jurisdiction != Jurisdiction.INTERNATIONAL:
                    citation_provenance_valid = False
                    failures.append(f"Citation claimed non-International jurisdiction: {cit.jurisdiction}")

        # Overall pass condition
        passed = (len(failures) == 0)

        return EvaluationResult(
            query_id=item["id"],
            category=item.get("category", "general_legal"),
            query=query_text,
            jurisdiction=jurisdiction_val,
            should_abstain=should_abstain,
            actual_abstained=response.is_abstention,
            evidence_indicator=response.evidence_indicator.value,
            expected_section_ref=expected_sec,
            expected_india_section_ref=expected_india_sec,
            expected_intl_section_ref=expected_intl_sec,
            retrieved_sections=retrieved_secs,
            retrieved_india_sections=retrieved_india_secs,
            retrieved_intl_sections=retrieved_intl_secs,
            recall_at_1=recall_at_1,
            recall_at_5=recall_at_5,
            recall_at_10=recall_at_10,
            reciprocal_rank=reciprocal_rank,
            india_recall_at_1=india_rec1,
            india_recall_at_5=india_rec5,
            india_recall_at_10=india_rec10,
            india_mrr=india_mrr,
            intl_recall_at_1=intl_rec1,
            intl_recall_at_5=intl_rec5,
            intl_recall_at_10=intl_rec10,
            intl_mrr=intl_mrr,
            dual_partition_coverage=dual_partition_coverage,
            is_contaminated=is_contaminated,
            contamination_details=contamination_details,
            citation_count=len(response.citations),
            citation_provenance_valid=citation_provenance_valid,
            abstention_correct=abstention_correct,
            passed=passed,
            failure_reasons=failures,
            answer_snippet=response.answer[:140] if response.answer else "",
        )

    def _compute_group_metrics(self, group_results: List[EvaluationResult]) -> JurisdictionMetrics:
        """Compute metrics for a specific subset of query results."""
        if not group_results:
            return JurisdictionMetrics()

        total = len(group_results)
        supported = [r for r in group_results if not r.should_abstain]
        abstentions = [r for r in group_results if r.should_abstain]

        passed_count = sum(1 for r in group_results if r.passed)
        pass_rate = round((passed_count / total * 100), 2)

        rec1_count = sum(1 for r in supported if r.recall_at_1)
        rec5_count = sum(1 for r in supported if r.recall_at_5)
        rec10_count = sum(1 for r in supported if r.recall_at_10)

        recall_at_1 = round((rec1_count / len(supported) * 100) if supported else 0.0, 2)
        recall_at_5 = round((rec5_count / len(supported) * 100) if supported else 0.0, 2)
        recall_at_10 = round((rec10_count / len(supported) * 100) if supported else 0.0, 2)

        mrr_sum = sum(r.reciprocal_rank for r in supported)
        mrr = round((mrr_sum / len(supported)) if supported else 0.0, 4)

        valid_citations = sum(1 for r in group_results if r.citation_provenance_valid)
        citation_provenance_rate = round((valid_citations / total * 100), 2)

        correct_abstentions = sum(1 for r in abstentions if r.actual_abstained)
        tp_abstention_rate = round((correct_abstentions / len(abstentions) * 100) if abstentions else 0.0, 2)

        false_abstentions = sum(1 for r in supported if r.actual_abstained)
        fp_abstention_rate = round((false_abstentions / len(supported) * 100) if supported else 0.0, 2)

        contamination_count = sum(1 for r in group_results if r.is_contaminated)
        contamination_rate = round((contamination_count / total * 100), 2)

        dual_coverage_supported = [r for r in supported if r.dual_partition_coverage is not None]
        dual_coverage_rate = None
        if dual_coverage_supported:
            dual_count = sum(1 for r in dual_coverage_supported if r.dual_partition_coverage)
            dual_coverage_rate = round((dual_count / len(dual_coverage_supported) * 100), 2)

        return JurisdictionMetrics(
            total_queries=total,
            supported_queries=len(supported),
            abstention_queries=len(abstentions),
            passed_queries=passed_count,
            pass_rate=pass_rate,
            recall_at_1=recall_at_1,
            recall_at_5=recall_at_5,
            recall_at_10=recall_at_10,
            mrr=mrr,
            citation_provenance_rate=citation_provenance_rate,
            true_positive_abstention_rate=tp_abstention_rate,
            false_abstention_rate=fp_abstention_rate,
            contamination_events=contamination_count,
            contamination_rate=contamination_rate,
            dual_partition_coverage_rate=dual_coverage_rate,
        )

    def run_benchmark(
        self,
        save_results_path: Optional[str] = "data/eval/benchmark_results.json",
    ) -> Tuple[BenchmarkSummary, List[EvaluationResult]]:
        """Run all benchmark items and compute summary metrics grouped by jurisdiction."""
        dataset = self.load_dataset()
        queries = dataset.get("queries", [])
        results: List[EvaluationResult] = []

        for item in queries:
            res = self.evaluate_item(item)
            results.append(res)

        total = len(results)
        supported = [r for r in results if not r.should_abstain]
        abstentions = [r for r in results if r.should_abstain]

        passed_count = sum(1 for r in results if r.passed)
        overall_pass_rate = round((passed_count / total * 100) if total else 0.0, 2)

        recalled_1_count = sum(1 for r in supported if r.recall_at_1)
        recalled_5_count = sum(1 for r in supported if r.recall_at_5)
        recalled_10_count = sum(1 for r in supported if r.recall_at_10)

        recall_at_1 = round((recalled_1_count / len(supported) * 100) if supported else 0.0, 2)
        recall_at_5 = round((recalled_5_count / len(supported) * 100) if supported else 0.0, 2)
        recall_at_10 = round((recalled_10_count / len(supported) * 100) if supported else 0.0, 2)

        mrr_sum = sum(r.reciprocal_rank for r in supported)
        overall_mrr = round((mrr_sum / len(supported)) if supported else 0.0, 4)

        valid_citations_count = sum(1 for r in results if r.citation_provenance_valid)
        citation_provenance_rate = round((valid_citations_count / total * 100) if total else 0.0, 2)

        correct_abstentions = sum(1 for r in abstentions if r.actual_abstained)
        tp_abstention_rate = round((correct_abstentions / len(abstentions) * 100) if abstentions else 0.0, 2)

        false_abstentions = sum(1 for r in supported if r.actual_abstained)
        fp_abstention_rate = round((false_abstentions / len(supported) * 100) if supported else 0.0, 2)

        contaminated_results = [r for r in results if r.is_contaminated]
        total_contamination_events = len(contaminated_results)
        contamination_rate = round((total_contamination_events / total * 100) if total else 0.0, 2)
        contaminated_ids = [r.query_id for r in contaminated_results]

        # Partition results by jurisdiction
        india_results = [r for r in results if r.jurisdiction == "INDIA"]
        intl_results = [r for r in results if r.jurisdiction == "INTERNATIONAL"]
        comp_results = [r for r in results if r.jurisdiction == "COMPARATIVE"]

        breakdown = {
            "INDIA": self._compute_group_metrics(india_results),
            "INTERNATIONAL": self._compute_group_metrics(intl_results),
            "COMPARATIVE": self._compute_group_metrics(comp_results),
        }

        summary = BenchmarkSummary(
            benchmark_version=dataset.get("benchmark_version", "2.0.0"),
            timestamp=datetime.now(timezone.utc).isoformat(),
            total_queries=total,
            supported_queries=len(supported),
            abstention_queries=len(abstentions),
            passed_queries=passed_count,
            overall_pass_rate=overall_pass_rate,
            recall_at_1=recall_at_1,
            recall_at_5=recall_at_5,
            recall_at_10=recall_at_10,
            mrr=overall_mrr,
            citation_provenance_rate=citation_provenance_rate,
            true_positive_abstention_rate=tp_abstention_rate,
            false_abstention_rate=fp_abstention_rate,
            total_contamination_events=total_contamination_events,
            contamination_rate=contamination_rate,
            contaminated_query_ids=contaminated_ids,
            jurisdiction_breakdown=breakdown,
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
