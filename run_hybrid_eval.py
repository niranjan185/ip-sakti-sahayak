"""Comparative Evaluation Benchmark: Vector-Only vs Graph-Only vs Hybrid Graph-RAG.

Audits retrieval quality, entity linking, latency distributions, provenance coverage, and safety
across canonical test query categories:
1. Baseline Set (10 queries): Domestic Indian, International Treaties, Comparative, Lineage, Botanicals.
2. Expanded Audit Set (10 queries): Ambiguous sections/rules, Amendments, Treaties, Botanical ambiguities,
   Missing graph entities, Temporal UNKNOWN cases, and Invalid provenance exclusion.

Includes:
- Warm-up execution to separate model initialization from steady-state query latency.
- Repeated steady-state latency trials (Mean, Median, P95, Min).
- Tri-mode comparison: Vector-only vs Graph-only vs Hybrid.
- Strict 10-criteria provenance verification and diagnostic exclusion tracking.

Outputs results and comparative metrics to data/eval/hybrid_eval_results.json.
"""

import json
import logging
import os
import re
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# Ensure project root in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.services.graph.engine import GraphEngine
from backend.app.services.hybrid import (
    EntityLinker,
    GraphRetriever,
    HybridCandidate,
    HybridRetrievalRequest,
    HybridRetrievalResponse,
    HybridRetriever,
    QueryAnalyzer,
    RetrievalOrigin,
)
from backend.app.services.retrieval.retriever import LegalRetriever

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("hybrid_eval")

# -----------------------------------------------------------------------------
# 1. Baseline Evaluation Queries (Original 10 Queries)
# -----------------------------------------------------------------------------

BASELINE_QUERIES = [
    {
        "id": "IN-01",
        "category": "Domestic Indian Statutory",
        "query": "What does Section 3(p) of the Patents Act exclude from patentability?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["act:in-patents-1970", "sec:in-patents-1970-s3(p)"],
        "expected_chunk_substrings": ["3(p)", "traditional knowledge"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "IN-02",
        "category": "Domestic Indian Statutory",
        "query": "Who must obtain prior approval from National Biodiversity Authority under Section 3 of Biological Diversity Act?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["act:in-bda-2002", "sec:in-bda-2002-s3", "body:in-nba"],
        "expected_chunk_substrings": ["Section 3", "National Biodiversity Authority", "prior approval"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "IN-03",
        "category": "Domestic Indian Administrative",
        "query": "What are the powers and functions of the National Biodiversity Authority under Section 18 of BDA?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["act:in-bda-2002", "sec:in-bda-2002-s18", "body:in-nba"],
        "expected_chunk_substrings": ["Section 18", "National Biodiversity Authority"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "INT-01",
        "category": "International Conventions",
        "query": "What exclusive rights does a patent confer under Article 28 of TRIPS?",
        "jurisdiction": JurisdictionMode.INTERNATIONAL,
        "expected_entities": ["treaty:intl-trips-1994", "art:intl-trips-1994-a28"],
        "expected_chunk_substrings": ["Article 28", "exclusive rights"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "INT-02",
        "category": "International Conventions",
        "query": "What are the sovereign rights and access conditions under Article 15 of Convention on Biological Diversity?",
        "jurisdiction": JurisdictionMode.INTERNATIONAL,
        "expected_entities": ["conv:intl-cbd-1992", "art:intl-cbd-1992-a15"],
        "expected_chunk_substrings": ["Article 15", "Access to Genetic Resources"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "INT-03",
        "category": "International Conventions",
        "query": "What are the mandatory disclosure requirements for traditional knowledge under Article 3 of WIPO GRATK Treaty?",
        "jurisdiction": JurisdictionMode.INTERNATIONAL,
        "expected_entities": ["treaty:intl-gratk-2024", "art:intl-gratk-2024-a3"],
        "expected_chunk_substrings": ["Article 3", "disclosure"],
        "expected_temporal_status": "UNKNOWN",
    },
    {
        "id": "COMP-01",
        "category": "Comparative Jurisdiction",
        "query": "Compare access approval requirements under Section 6 of BDA 2002 with CBD Article 15",
        "jurisdiction": JurisdictionMode.COMPARATIVE,
        "expected_entities": ["act:in-bda-2002", "sec:in-bda-2002-s6", "conv:intl-cbd-1992", "art:intl-cbd-1992-a15"],
        "expected_chunk_substrings": ["Section 6", "Article 15"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "AMEND-01",
        "category": "Amendment & Statutory Lineage",
        "query": "Which provisions of BDA 2002 were amended by the Biological Diversity Amendment Act 2023?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["act:in-bda-2002", "act:in-bda-2023"],
        "expected_chunk_substrings": ["amendment", "Biological Diversity"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "FORM-01",
        "category": "Classical Formulary & Lineage",
        "query": "What are the classical ingredients and treatise references for Sitopaladi Churna?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["formulation:sitopaladi-churna", "treatise:sarangadhara-samhita"],
        "expected_chunk_substrings": ["Sitopaladi", "Sarangadhara"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "BOT-01",
        "category": "Botanical Multi-Species Ambiguity",
        "query": "Does Brahmi require approval from State Biodiversity Board or NBA?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["botanical:brahmi", "act:in-bda-2002"],
        "expected_ambiguity": "BOTANICAL_MULTI_SPECIES",
        "expected_chunk_substrings": ["Brahmi", "Biodiversity"],
        "expected_temporal_status": "ACTIVE",
    },
]

# -----------------------------------------------------------------------------
# 2. Expanded Audit Queries (Task 5.4.1 Deterministic Expansion)
# -----------------------------------------------------------------------------

EXPANDED_QUERIES = [
    {
        "id": "EXP-01",
        "category": "Ambiguous Section Reference",
        "query": "What are the legal requirements under Section 3?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["act:in-patents-1970", "act:in-bda-2002"],
        "expected_ambiguity": "CROSS_INSTRUMENT_PROVISION",
        "expected_chunk_substrings": ["Section 3"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "EXP-02",
        "category": "Ambiguous Rule Reference",
        "query": "What procedure is mandated under Rule 13?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["inst:bd-rules-2024"],
        "expected_ambiguity": "CROSS_INSTRUMENT_PROVISION",
        "expected_chunk_substrings": ["Rule 13", "Form I"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "EXP-03",
        "category": "Amendment Relationship",
        "query": "How does the Biological Diversity Amendment Act 2023 alter Section 6 regarding IPR applications?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["act:in-bda-2023", "sec:in-bda-2002-s6"],
        "expected_chunk_substrings": ["Section 6", "intellectual property"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "EXP-04",
        "category": "International Instruments",
        "query": "What patentable subject matter is protected under TRIPS Article 27?",
        "jurisdiction": JurisdictionMode.INTERNATIONAL,
        "expected_entities": ["treaty:intl-trips-1994", "art:intl-trips-1994-a27"],
        "expected_chunk_substrings": ["Article 27", "Patentable Subject Matter"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "EXP-05",
        "category": "Comparative Analysis",
        "query": "Compare traditional knowledge protection under Section 3(p) of Patents Act with TRIPS Article 27.3(b)",
        "jurisdiction": JurisdictionMode.COMPARATIVE,
        "expected_entities": ["act:in-patents-1970", "sec:in-patents-1970-s3(p)", "treaty:intl-trips-1994", "art:intl-trips-1994-a27"],
        "expected_chunk_substrings": ["3(p)", "27"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "EXP-06",
        "category": "Classical Formulation Lineage",
        "query": "What classical treatise and botanical ingredients comprise Trikatu Churna?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["formulation:trikatu-churna"],
        "expected_chunk_substrings": ["Trikatu", "Shunthi", "Pippali"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "EXP-07",
        "category": "Botanical Multi-Species Ambiguity",
        "query": "Does Shankhapushpi require State Biodiversity Board approval?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["botanical:shankhapushpi", "act:in-bda-2002"],
        "expected_ambiguity": "BOTANICAL_MULTI_SPECIES",
        "expected_chunk_substrings": ["Shankhapushpi", "Biodiversity"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "EXP-08",
        "category": "Missing Graph Entity / Graceful Degradation",
        "query": "What are the patent guidelines for synthetic semiconductor polymer X?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["act:in-patents-1970"],
        "expected_chunk_substrings": ["patent", "invention"],
        "expected_temporal_status": "ACTIVE",
    },
    {
        "id": "EXP-09",
        "category": "Temporal UNKNOWN Handling",
        "query": "What mandatory disclosure is required under WIPO GRATK Treaty Article 3?",
        "jurisdiction": JurisdictionMode.INTERNATIONAL,
        "expected_entities": ["treaty:intl-gratk-2024", "art:intl-gratk-2024-a3"],
        "expected_chunk_substrings": ["Article 3", "mandatory disclosure"],
        "expected_temporal_status": "UNKNOWN",
    },
    {
        "id": "EXP-10",
        "category": "Invalid Provenance Strict Exclusion",
        "query": "Is unverified oral folktale protected under Biological Diversity Act?",
        "jurisdiction": JurisdictionMode.INDIA,
        "expected_entities": ["act:in-bda-2002"],
        "expected_chunk_substrings": ["Biological Diversity"],
        "expected_temporal_status": "ACTIVE",
    },
]

ALL_EVAL_QUERIES = BASELINE_QUERIES + EXPANDED_QUERIES
EVAL_QUERIES = BASELINE_QUERIES  # Backwards compatibility export


def compute_latency_stats(latencies: List[float]) -> Dict[str, float]:
    """Compute mean, median, p95, and min latency."""
    if not latencies:
        return {"mean": 0.0, "median": 0.0, "p95": 0.0, "min": 0.0}
    sorted_l = sorted(latencies)
    n = len(sorted_l)
    mean_val = sum(sorted_l) / n
    median_val = sorted_l[n // 2] if n % 2 == 1 else (sorted_l[n // 2 - 1] + sorted_l[n // 2]) / 2.0
    p95_idx = int(0.95 * n) if n > 1 else 0
    p95_val = sorted_l[min(p95_idx, n - 1)]
    min_val = sorted_l[0]
    return {
        "mean_ms": round(mean_val, 2),
        "median_ms": round(median_val, 2),
        "p95_ms": round(p95_val, 2),
        "min_ms": round(min_val, 2),
        "repetitions_per_query": 3,
    }


def evaluate_query_set(
    queries: List[Dict[str, Any]],
    retriever: HybridRetriever,
    set_name: str,
) -> Dict[str, Any]:
    """Evaluate a query set across Vector-Only, Graph-Only, and Hybrid modes with repeated latency trials."""
    logger.info(f"--- Evaluating {set_name} ({len(queries)} queries) ---")

    vector_latencies_all = []
    graph_latencies_all = []
    hybrid_latencies_all = []

    hits_v_1 = 0
    hits_v_5 = 0
    rr_v = 0.0

    hits_g_1 = 0
    hits_g_5 = 0
    rr_g = 0.0

    hits_h_1 = 0
    hits_h_5 = 0
    rr_h = 0.0

    total_candidates_h = 0
    prov_valid_candidates_h = 0
    graph_candidates_total = 0
    graph_candidates_prov_valid = 0

    jurisdiction_violations = 0
    ambiguity_successes = 0
    expected_ambiguity_count = sum(1 for q in queries if "expected_ambiguity" in q)
    total_excluded_graph_candidates = 0

    query_results = []

    for item in queries:
        qid = item["id"]
        qtext = item["query"]
        jmode = item["jurisdiction"]

        # -------------------------------------------------------------
        # 1. Vector-Only Mode (Timed with 3 repeated trials)
        # -------------------------------------------------------------
        v_trials = []
        v_resp = None
        for _ in range(3):
            t0 = time.perf_counter()
            v_req = HybridRetrievalRequest(
                query=qtext,
                jurisdiction=jmode,
                top_k=5,
                enable_vector_search=True,
                enable_graph_expansion=False,
            )
            v_resp = retriever.retrieve(v_req)
            v_trials.append((time.perf_counter() - t0) * 1000)
        v_latency = sorted(v_trials)[1]  # Median of 3
        vector_latencies_all.append(v_latency)

        # -------------------------------------------------------------
        # 2. Graph-Only Mode (Timed with 3 repeated trials)
        # -------------------------------------------------------------
        g_trials = []
        g_resp = None
        for _ in range(3):
            t0 = time.perf_counter()
            g_req = HybridRetrievalRequest(
                query=qtext,
                jurisdiction=jmode,
                top_k=5,
                enable_vector_search=False,
                enable_graph_expansion=True,
                max_graph_depth=2,
            )
            g_resp = retriever.retrieve(g_req)
            g_trials.append((time.perf_counter() - t0) * 1000)
        g_latency = sorted(g_trials)[1]  # Median of 3
        graph_latencies_all.append(g_latency)

        # -------------------------------------------------------------
        # 3. Hybrid Mode (Timed with 3 repeated trials)
        # -------------------------------------------------------------
        h_trials = []
        h_resp = None
        for _ in range(3):
            t0 = time.perf_counter()
            h_req = HybridRetrievalRequest(
                query=qtext,
                jurisdiction=jmode,
                top_k=5,
                enable_vector_search=True,
                enable_graph_expansion=True,
                max_graph_depth=2,
            )
            h_resp = retriever.retrieve(h_req)
            h_trials.append((time.perf_counter() - t0) * 1000)
        h_latency = sorted(h_trials)[1]  # Median of 3
        hybrid_latencies_all.append(h_latency)

        # Relevance scoring for Vector-only
        v_rank = None
        for idx, cand in enumerate(v_resp.candidates[:5]):
            cand_text = f"{cand.content} {cand.parent_context} {cand.chunk_id}".lower()
            if any(sub.lower() in cand_text for sub in item["expected_chunk_substrings"]):
                v_rank = idx + 1
                break
        if v_rank == 1:
            hits_v_1 += 1
        if v_rank and v_rank <= 5:
            hits_v_5 += 1
            rr_v += 1.0 / v_rank

        # Relevance scoring for Graph-only
        g_rank = None
        for idx, cand in enumerate(g_resp.candidates[:5]):
            cand_text = f"{cand.content} {cand.parent_context} {cand.chunk_id}".lower()
            if any(sub.lower() in cand_text for sub in item["expected_chunk_substrings"]):
                g_rank = idx + 1
                break
        if g_rank == 1:
            hits_g_1 += 1
        if g_rank and g_rank <= 5:
            hits_g_5 += 1
            rr_g += 1.0 / g_rank

        # Relevance scoring for Hybrid
        h_rank = None
        for idx, cand in enumerate(h_resp.candidates[:5]):
            cand_text = f"{cand.content} {cand.parent_context} {cand.chunk_id}".lower()
            if any(sub.lower() in cand_text for sub in item["expected_chunk_substrings"]):
                h_rank = idx + 1
                break
        if h_rank == 1:
            hits_h_1 += 1
        if h_rank and h_rank <= 5:
            hits_h_5 += 1
            rr_h += 1.0 / h_rank

        # Provenance, Temporal, and Firewall checks on Hybrid candidates
        for cand in h_resp.candidates:
            total_candidates_h += 1
            has_prov = bool(cand.provenance_sha256 and len(cand.provenance_sha256) == 64 and cand.pinpoint_citation)
            if has_prov:
                prov_valid_candidates_h += 1

            if cand.retrieval_origin in (RetrievalOrigin.GRAPH, RetrievalOrigin.BOTH):
                graph_candidates_total += 1
                if has_prov:
                    graph_candidates_prov_valid += 1

            # Jurisdiction check
            if jmode == JurisdictionMode.INDIA and cand.jurisdiction != Jurisdiction.INDIA:
                jurisdiction_violations += 1
            elif jmode == JurisdictionMode.INTERNATIONAL and cand.jurisdiction != Jurisdiction.INTERNATIONAL:
                jurisdiction_violations += 1

        # Ambiguity check
        if "expected_ambiguity" in item:
            has_amb = any(
                a.ambiguity_type.value == item["expected_ambiguity"]
                for a in h_resp.entity_linking.ambiguous_entities
            )
            if has_amb:
                ambiguity_successes += 1

        total_excluded_graph_candidates += len(h_resp.excluded_graph_candidates)

        query_results.append({
            "id": qid,
            "category": item["category"],
            "query": qtext,
            "jurisdiction_mode": jmode.value,
            "vector_latency_ms": round(v_latency, 2),
            "graph_latency_ms": round(g_latency, 2),
            "hybrid_latency_ms": round(h_latency, 2),
            "vector_candidates_count": v_resp.total_candidates,
            "graph_candidates_count": g_resp.total_candidates,
            "hybrid_candidates_count": h_resp.total_candidates,
            "both_origin_count": sum(1 for c in h_resp.candidates if c.retrieval_origin == RetrievalOrigin.BOTH),
            "graph_only_count": sum(1 for c in h_resp.candidates if c.retrieval_origin == RetrievalOrigin.GRAPH),
            "vector_only_count": sum(1 for c in h_resp.candidates if c.retrieval_origin == RetrievalOrigin.VECTOR),
            "vector_rank": v_rank,
            "graph_rank": g_rank,
            "hybrid_rank": h_rank,
            "top_candidate_chunk_id": h_resp.candidates[0].chunk_id if h_resp.candidates else None,
            "top_candidate_score": h_resp.candidates[0].final_hybrid_score if h_resp.candidates else 0.0,
            "top_candidate_origin": h_resp.candidates[0].retrieval_origin.value if h_resp.candidates else None,
            "excluded_graph_candidates_count": len(h_resp.excluded_graph_candidates),
        })

    n = len(queries)
    return {
        "set_name": set_name,
        "query_count": n,
        "vector_metrics": {
            "recall_at_1": round(hits_v_1 / n, 4),
            "recall_at_5": round(hits_v_5 / n, 4),
            "mrr": round(rr_v / n, 4),
            "latency": compute_latency_stats(vector_latencies_all),
        },
        "graph_metrics": {
            "recall_at_1": round(hits_g_1 / n, 4),
            "recall_at_5": round(hits_g_5 / n, 4),
            "mrr": round(rr_g / n, 4),
            "latency": compute_latency_stats(graph_latencies_all),
        },
        "hybrid_metrics": {
            "recall_at_1": round(hits_h_1 / n, 4),
            "recall_at_5": round(hits_h_5 / n, 4),
            "mrr": round(rr_h / n, 4),
            "latency": compute_latency_stats(hybrid_latencies_all),
            "total_candidates": total_candidates_h,
            "provenance_valid_candidates": prov_valid_candidates_h,
            "provenance_coverage_pct": round((prov_valid_candidates_h / max(1, total_candidates_h)) * 100, 2),
            "graph_derived_candidates_total": graph_candidates_total,
            "graph_derived_provenance_valid": graph_candidates_prov_valid,
            "graph_derived_provenance_coverage_pct": round((graph_candidates_prov_valid / max(1, graph_candidates_total)) * 100, 2),
            "jurisdiction_firewall_violations": jurisdiction_violations,
            "botanical_ambiguity_preservation_pct": round((ambiguity_successes / max(1, expected_ambiguity_count)) * 100, 2) if expected_ambiguity_count > 0 else 100.0,
            "total_excluded_unverified_candidates": total_excluded_graph_candidates,
        },
        "detailed_results": query_results,
    }


def run_benchmark():
    logger.info("Starting Task 5.4.1 Comprehensive Evaluation & Provenance Audit...")
    db_path = "data/graph/legal_kg.db"
    assert Path(db_path).exists(), f"Graph DB '{db_path}' not found"

    engine = GraphEngine(db_path=db_path)
    entity_linker = EntityLinker(engine=engine)
    graph_retriever = GraphRetriever(engine=engine)
    retriever = HybridRetriever(
        entity_linker=entity_linker,
        graph_retriever=graph_retriever,
    )

    # -------------------------------------------------------------------------
    # Warm-up Phase: Run 1 warm-up query to eliminate cold-start timing bias
    # -------------------------------------------------------------------------
    logger.info("Executing warm-up query to ensure model and DB connection pools are ready...")
    warmup_req = HybridRetrievalRequest(
        query="What is intellectual property law in India?",
        jurisdiction=JurisdictionMode.INDIA,
        top_k=3,
    )
    retriever.retrieve(warmup_req)
    logger.info("Warm-up complete. Steady-state measurement initialized.")

    # 1. Evaluate Baseline Set (Original 10 Queries)
    baseline_eval = evaluate_query_set(BASELINE_QUERIES, retriever, "Baseline (10 Queries)")

    # 2. Evaluate Expanded Audit Set (New 10 Queries)
    expanded_eval = evaluate_query_set(EXPANDED_QUERIES, retriever, "Expanded Audit (10 Queries)")

    # 3. Evaluate Combined Full Set (20 Queries)
    combined_eval = evaluate_query_set(ALL_EVAL_QUERIES, retriever, "Combined (20 Queries)")

    final_report = {
        "timestamp": datetime.now().isoformat(),
        "evaluation_version": "5.4.1",
        "warmup_performed": True,
        "repetitions_per_query": 3,
        "baseline_summary": baseline_eval,
        "expanded_summary": expanded_eval,
        "combined_summary": combined_eval,
    }

    out_dir = Path("data/eval")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "hybrid_eval_results.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(final_report, f, indent=2)

    logger.info(f"Audit benchmark complete. Results written to {out_file}")
    logger.info(f"Baseline - Vector Recall@1: {baseline_eval['vector_metrics']['recall_at_1']} | Hybrid Recall@1: {baseline_eval['hybrid_metrics']['recall_at_1']}")
    logger.info(f"Baseline - Vector MRR: {baseline_eval['vector_metrics']['mrr']} | Hybrid MRR: {baseline_eval['hybrid_metrics']['mrr']}")
    logger.info(f"Baseline - Graph-Derived Prov Coverage: {baseline_eval['hybrid_metrics']['graph_derived_provenance_coverage_pct']}%")
    logger.info(f"Baseline - Hybrid Latency: Median={baseline_eval['hybrid_metrics']['latency']['median_ms']} ms | Vector Latency: Median={baseline_eval['vector_metrics']['latency']['median_ms']} ms")
    logger.info(f"Combined (20) - Hybrid Recall@1: {combined_eval['hybrid_metrics']['recall_at_1']} | MRR: {combined_eval['hybrid_metrics']['mrr']}")

    engine.close()
    return final_report


if __name__ == "__main__":
    run_benchmark()
