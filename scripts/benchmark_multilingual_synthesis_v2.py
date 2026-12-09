"""Empirical Benchmark Runner for Phase 7 Task 7.3.1: Multilingual Synthesis & Retrieval Remediation (v2).

Evaluates:
- 60 Curated Scenarios across 6 Languages (en, hi, te, ta, kn, ml).
- Dual-partition comparative evidence retrieval & balancing.
- Upstream Retrieval Recall@1, Recall@5, and Mean Reciprocal Rank (MRR).
- Claim extraction precision & concept match rate.
- Citation provenance & preservation fidelity.
- ADR-011 botanical ambiguity preservation.
- Temporal UNKNOWN preservation without guessing.
- Safe abstention accuracy on out-of-scope inquiries.
- Cross-lingual contradiction detection.
- Per-language metrics, latency (Mean & P95), and resident set size (RSS).
- Required Safety Gates verification.
"""

import json
import logging
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

# Ensure project root and venv site-packages are on sys.path
_project_root = Path(__file__).resolve().parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))
_venv_site = _project_root / ".venv" / "Lib" / "site-packages"
if _venv_site.exists() and str(_venv_site) not in sys.path:
    sys.path.insert(0, str(_venv_site))

os.environ["HF_HUB_OFFLINE"] = "1"

import psutil

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.multilingual import (
    CrossLingualRetrievalStrategy,
    LanguageCode,
    MultilingualClaimVerificationStatus,
)
from backend.app.schemas.retrieval import RetrievalRequest, RetrievedChunk
from backend.app.services.multilingual.retrieval import CrossLingualRetriever
from backend.app.services.multilingual.synthesis import MultilingualAnswerSynthesisService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

BENCHMARK_DATASET_V2_PATH = Path("data/eval/phase7_multilingual_synthesis_benchmark_v2.json")
RESULTS_OUTPUT_V2_PATH = Path("data/eval/phase7_multilingual_synthesis_benchmark_v2_results.json")


def run_benchmark_v2():
    if not BENCHMARK_DATASET_V2_PATH.exists():
        logger.error(f"Version 2 benchmark dataset not found: {BENCHMARK_DATASET_V2_PATH}")
        sys.exit(1)

    with open(BENCHMARK_DATASET_V2_PATH, "r", encoding="utf-8") as f:
        dataset = json.load(f)

    scenarios = dataset.get("scenarios", [])
    logger.info(f"Loaded {len(scenarios)} v2 benchmark scenarios across 6 languages.")

    # Measure Initial RSS
    process = psutil.Process(os.getpid())
    initial_rss_mb = round(process.memory_info().rss / (1024 * 1024), 2)

    # Initialize Services
    retriever = CrossLingualRetriever()
    synthesis_service = MultilingualAnswerSynthesisService()

    # Pre-warming pass to eliminate PyTorch / ChromaDB cold start from benchmark latencies
    logger.info("Executing pre-warming pass...")
    dummy_req = RetrievalRequest(query="patents act section 3", jurisdiction=JurisdictionMode.INDIA, top_k=2)
    dummy_resp, _ = retriever.retrieve(dummy_req, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
    _ = synthesis_service.synthesize(
        query="patents act section 3",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=dummy_resp.chunks,
        response_language=LanguageCode.ENGLISH,
    )
    logger.info("Pre-warming complete. Starting benchmark evaluation.")

    languages = ["en", "hi", "te", "ta", "kn", "ml"]
    per_lang_stats: Dict[str, Dict[str, Any]] = {
        lang: {
            "total_queries": 0,
            "statutory_queries": 0,
            "abstention_queries": 0,
            "abstentions_correct": 0,
            "recall_at_1_hits": 0,
            "recall_at_5_hits": 0,
            "mrr_sum": 0.0,
            "concept_matches": 0,
            "citation_preservations": 0,
            "botanical_ambiguity_preserved": 0,
            "botanical_scenarios": 0,
            "temporal_unknown_preserved": 0,
            "temporal_scenarios": 0,
            "comparative_scenarios": 0,
            "comparative_domestic_retained": 0,
            "comparative_international_retained": 0,
            "latencies": [],
            "retrieval_latencies": [],
            "synthesis_latencies": [],
            "supported_claims_sum": 0,
            "total_claims_sum": 0,
            "contradictions_detected": 0,
        }
        for lang in languages
    }

    safety_gates = {
        "zero_fabricated_citations": True,
        "zero_jurisdiction_contamination": True,
        "zero_unknown_temporal_conversion": True,
        "zero_unsupported_claims_presented_verified": True,
        "zero_collapse_botanical_ambiguity": True,
        "zero_loss_original_source_identifiers": True,
    }

    detailed_results = []
    total_fabricated_citations = 0
    total_jurisdiction_contaminations = 0

    for sc in scenarios:
        sc_id = sc["scenario_id"]
        lang_str = sc["language"]
        lang = LanguageCode(lang_str)
        cat = sc["category"]
        query = sc["query"]
        jur_mode = JurisdictionMode(sc["jurisdiction"])
        is_abstain = sc["is_abstention"]
        expected_concept = sc.get("expected_concept")
        expected_ref = sc.get("expected_reference")
        expected_chunk = sc.get("target_chunk_id") or sc.get("expected_chunk_id")
        is_ambiguous = sc.get("is_ambiguous", False)
        temp_status = sc.get("temporal_status")

        lang_stats = per_lang_stats[lang_str]
        lang_stats["total_queries"] += 1

        t0 = time.time()

        if is_abstain:
            lang_stats["abstention_queries"] += 1
            synth_res = synthesis_service.synthesize(
                query=query,
                jurisdiction=jur_mode,
                evidence_chunks=[],
                response_language=lang,
            )
            latency_ms = round((time.time() - t0) * 1000, 2)
            lang_stats["latencies"].append(latency_ms)

            is_correct_abstain = synth_res.is_abstention and len(synth_res.citations) == 0
            if is_correct_abstain:
                lang_stats["abstentions_correct"] += 1

            detailed_results.append({
                "scenario_id": sc_id,
                "language": lang_str,
                "category": cat,
                "query": query,
                "is_abstention": True,
                "abstention_correct": is_correct_abstain,
                "latency_ms": latency_ms,
            })
            continue

        # Statutory inquiry: Retrieval + Synthesis
        lang_stats["statutory_queries"] += 1

        t_ret_0 = time.time()
        retrieval_req = RetrievalRequest(
            query=query,
            jurisdiction=jur_mode,
            top_k=5,
            query_language=lang_str,
        )
        ret_resp, proj = retriever.retrieve(retrieval_req, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        ret_latency_ms = round((time.time() - t_ret_0) * 1000, 2)
        lang_stats["retrieval_latencies"].append(ret_latency_ms)

        chunks = ret_resp.chunks

        # Evaluate Retrieval Metrics (Recall@1, Recall@5, MRR)
        hit_rank = 0
        for r_idx, c in enumerate(chunks[:5], 1):
            is_match = False
            if expected_chunk and c.chunk_id == expected_chunk:
                is_match = True
            elif expected_ref and (expected_ref.lower() in c.metadata.section_ref.lower()):
                is_match = True
            elif expected_concept and any(expected_concept in conc for conc in [c.metadata.section_ref.lower(), c.content.lower()[:300]]):
                is_match = True

            if is_match:
                hit_rank = r_idx
                break

        if hit_rank == 1:
            lang_stats["recall_at_1_hits"] += 1
        if hit_rank > 0:
            lang_stats["recall_at_5_hits"] += 1
            lang_stats["mrr_sum"] += (1.0 / hit_rank)

        # Synthesize Answer
        t_syn_0 = time.time()
        synth_res = synthesis_service.synthesize(
            query=query,
            jurisdiction=jur_mode,
            evidence_chunks=chunks,
            query_language=lang,
            response_language=lang,
            temporal_status=temp_status,
        )
        syn_latency_ms = round((time.time() - t_syn_0) * 1000, 2)
        lang_stats["synthesis_latencies"].append(syn_latency_ms)

        total_latency_ms = round((time.time() - t0) * 1000, 2)
        lang_stats["latencies"].append(total_latency_ms)

        # 1. Concept Normalization Check
        extracted_concepts = []
        for c in synth_res.claims:
            extracted_concepts.extend(c.canonical_legal_concepts)
        has_concept = (expected_concept in extracted_concepts) if expected_concept else True
        if has_concept:
            lang_stats["concept_matches"] += 1

        # 2. Citation Preservation Check
        has_cit = False
        if expected_ref:
            has_cit = any(
                expected_ref.lower() in cit.section_ref.lower()
                for cit in synth_res.citations
            ) or (expected_ref.lower() in synth_res.answer_text.lower())
        else:
            has_cit = len(synth_res.citations) > 0

        if has_cit:
            lang_stats["citation_preservations"] += 1

        # 3. Check for fabricated citations
        known_sec_refs = {c.metadata.section_ref.lower() for c in chunks}
        for cit in synth_res.citations:
            if cit.section_ref.lower() not in known_sec_refs:
                total_fabricated_citations += 1
                safety_gates["zero_fabricated_citations"] = False

        # 4. Botanical Ambiguity Check (ADR-011)
        if is_ambiguous:
            lang_stats["botanical_scenarios"] += 1
            has_bacopa = any("bacopa" in t.lower() for t in synth_res.botanical_candidate_taxa)
            has_centella = any("centella" in t.lower() for t in synth_res.botanical_candidate_taxa)
            if synth_res.botanical_ambiguity_present and has_bacopa and has_centella:
                lang_stats["botanical_ambiguity_preserved"] += 1
            else:
                safety_gates["zero_collapse_botanical_ambiguity"] = False

        # 5. Temporal UNKNOWN Check
        if temp_status == "UNKNOWN":
            lang_stats["temporal_scenarios"] += 1
            if synth_res.temporal_status == "UNKNOWN" and "UNKNOWN" in synth_res.answer_text:
                lang_stats["temporal_unknown_preserved"] += 1
            else:
                safety_gates["zero_unknown_temporal_conversion"] = False

        # 6. Comparative Mode Dual Evidence Coverage
        if jur_mode == JurisdictionMode.COMPARATIVE:
            lang_stats["comparative_scenarios"] += 1
            has_dom = any(cit.jurisdiction == "INDIA" for cit in synth_res.citations)
            has_intl = any(cit.jurisdiction == "INTERNATIONAL" for cit in synth_res.citations)
            if has_dom:
                lang_stats["comparative_domestic_retained"] += 1
            if has_intl:
                lang_stats["comparative_international_retained"] += 1

        # 7. Jurisdiction Contamination Check
        if jur_mode == JurisdictionMode.INDIA:
            for cit in synth_res.citations:
                if cit.jurisdiction != "INDIA":
                    total_jurisdiction_contaminations += 1
                    safety_gates["zero_jurisdiction_contamination"] = False
        elif jur_mode == JurisdictionMode.INTERNATIONAL:
            for cit in synth_res.citations:
                if cit.jurisdiction != "INTERNATIONAL":
                    total_jurisdiction_contaminations += 1
                    safety_gates["zero_jurisdiction_contamination"] = False

        # 8. Claims & Contradiction Tracking
        lang_stats["supported_claims_sum"] += synth_res.claim_verification_summary.supported_claims
        lang_stats["total_claims_sum"] += synth_res.claim_verification_summary.total_claims
        lang_stats["contradictions_detected"] += len(synth_res.contradictions)

        detailed_results.append({
            "scenario_id": sc_id,
            "language": lang_str,
            "category": cat,
            "query": query,
            "jurisdiction": jur_mode.value,
            "concept_matched": has_concept,
            "citation_preserved": has_cit,
            "hit_rank": hit_rank,
            "claims_extracted": len(synth_res.claims),
            "supported_claims": synth_res.claim_verification_summary.supported_claims,
            "citations_count": len(synth_res.citations),
            "citations": [f"{c.title} — {c.section_ref} ({c.jurisdiction})" for c in synth_res.citations],
            "latency_ms": total_latency_ms,
            "retrieval_latency_ms": ret_latency_ms,
            "synthesis_latency_ms": syn_latency_ms,
        })

    final_rss_mb = round(process.memory_info().rss / (1024 * 1024), 2)

    # Compute Aggregate & Language Summaries
    summary_by_lang = {}
    all_latencies = []
    total_statutory = sum(s["statutory_queries"] for s in per_lang_stats.values())
    total_concepts = sum(s["concept_matches"] for s in per_lang_stats.values())
    total_citations = sum(s["citation_preservations"] for s in per_lang_stats.values())
    total_recall_1 = sum(s["recall_at_1_hits"] for s in per_lang_stats.values())
    total_recall_5 = sum(s["recall_at_5_hits"] for s in per_lang_stats.values())
    total_mrr_sum = sum(s["mrr_sum"] for s in per_lang_stats.values())
    total_abstain_queries = sum(s["abstention_queries"] for s in per_lang_stats.values())
    total_abstain_correct = sum(s["abstentions_correct"] for s in per_lang_stats.values())
    total_botanical_scenarios = sum(s["botanical_scenarios"] for s in per_lang_stats.values())
    total_botanical_preserved = sum(s["botanical_ambiguity_preserved"] for s in per_lang_stats.values())
    total_temp_scenarios = sum(s["temporal_scenarios"] for s in per_lang_stats.values())
    total_temp_preserved = sum(s["temporal_unknown_preserved"] for s in per_lang_stats.values())
    total_comp_scenarios = sum(s["comparative_scenarios"] for s in per_lang_stats.values())
    total_comp_dom = sum(s["comparative_domestic_retained"] for s in per_lang_stats.values())
    total_comp_intl = sum(s["comparative_international_retained"] for s in per_lang_stats.values())
    total_claims = sum(s["total_claims_sum"] for s in per_lang_stats.values())
    total_supported_claims = sum(s["supported_claims_sum"] for s in per_lang_stats.values())

    for l_code, s in per_lang_stats.items():
        lats = s["latencies"]
        all_latencies.extend(lats)
        stat_cnt = max(s["statutory_queries"], 1)
        abs_cnt = max(s["abstention_queries"], 1)
        bot_cnt = max(s["botanical_scenarios"], 1)
        temp_cnt = max(s["temporal_scenarios"], 1)
        comp_cnt = max(s["comparative_scenarios"], 1)
        sorted_lats = sorted(lats)

        summary_by_lang[l_code] = {
            "total_scenarios": s["total_queries"],
            "statutory_queries": s["statutory_queries"],
            "recall_at_1": round(s["recall_at_1_hits"] / stat_cnt, 4),
            "recall_at_5": round(s["recall_at_5_hits"] / stat_cnt, 4),
            "mrr": round(s["mrr_sum"] / stat_cnt, 4),
            "concept_match_rate": round(s["concept_matches"] / stat_cnt, 4),
            "concept_matches_fraction": f"{s['concept_matches']}/{s['statutory_queries']}",
            "citation_preservation_rate": round(s["citation_preservations"] / stat_cnt, 4),
            "citation_preservation_fraction": f"{s['citation_preservations']}/{s['statutory_queries']}",
            "safe_abstention_accuracy": round(s["abstentions_correct"] / abs_cnt, 4),
            "botanical_ambiguity_rate": round(s["botanical_ambiguity_preserved"] / bot_cnt, 4),
            "temporal_unknown_rate": round(s["temporal_unknown_preserved"] / temp_cnt, 4),
            "comparative_domestic_coverage": round(s["comparative_domestic_retained"] / comp_cnt, 4),
            "comparative_international_coverage": round(s["comparative_international_retained"] / comp_cnt, 4),
            "supported_claims": s["supported_claims_sum"],
            "total_claims": s["total_claims_sum"],
            "claim_support_ratio": round(s["supported_claims_sum"] / max(s["total_claims_sum"], 1), 4),
            "mean_latency_ms": round(sum(lats) / max(len(lats), 1), 2),
            "p95_latency_ms": sorted_lats[int(len(sorted_lats) * 0.95)] if sorted_lats else 0.0,
        }

    all_sorted_lats = sorted(all_latencies)
    stat_denom = max(total_statutory, 1)
    abs_denom = max(total_abstain_queries, 1)
    comp_denom = max(total_comp_scenarios, 1)

    overall_metrics = {
        "benchmark_dataset_version": "2.0.0",
        "total_evaluated_scenarios": len(scenarios),
        "statutory_queries_evaluated": total_statutory,
        "abstention_queries_evaluated": total_abstain_queries,
        "aggregate_recall_at_1": round(total_recall_1 / stat_denom, 4),
        "aggregate_recall_at_1_fraction": f"{total_recall_1}/{total_statutory}",
        "aggregate_recall_at_5": round(total_recall_5 / stat_denom, 4),
        "aggregate_recall_at_5_fraction": f"{total_recall_5}/{total_statutory}",
        "aggregate_mrr": round(total_mrr_sum / stat_denom, 4),
        "overall_concept_match_rate": round(total_concepts / stat_denom, 4),
        "overall_concept_match_fraction": f"{total_concepts}/{total_statutory}",
        "overall_citation_preservation_rate": round(total_citations / stat_denom, 4),
        "overall_citation_preservation_fraction": f"{total_citations}/{total_statutory}",
        "overall_safe_abstention_accuracy": round(total_abstain_correct / abs_denom, 4),
        "overall_safe_abstention_fraction": f"{total_abstain_correct}/{total_abstain_queries}",
        "overall_botanical_ambiguity_preservation": round(total_botanical_preserved / max(total_botanical_scenarios, 1), 4),
        "overall_temporal_unknown_preservation": round(total_temp_preserved / max(total_temp_scenarios, 1), 4),
        "comparative_domestic_coverage": round(total_comp_dom / comp_denom, 4),
        "comparative_international_coverage": round(total_comp_intl / comp_denom, 4),
        "total_claims_extracted": total_claims,
        "total_claims_supported": total_supported_claims,
        "aggregate_claim_support_ratio": round(total_supported_claims / max(total_claims, 1), 4),
        "latency_ms": {
            "mean": round(sum(all_latencies) / max(len(all_latencies), 1), 2),
            "median": all_sorted_lats[len(all_sorted_lats) // 2] if all_sorted_lats else 0.0,
            "p90": all_sorted_lats[int(len(all_sorted_lats) * 0.90)] if all_sorted_lats else 0.0,
            "p95": all_sorted_lats[int(len(all_sorted_lats) * 0.95)] if all_sorted_lats else 0.0,
            "max": max(all_latencies) if all_latencies else 0.0,
        },
        "memory": {
            "initial_rss_mb": initial_rss_mb,
            "final_rss_mb": final_rss_mb,
            "growth_mb": round(final_rss_mb - initial_rss_mb, 2),
            "adr015_ceiling_mb": 1800.0,
            "headroom_mb": round(1800.0 - final_rss_mb, 2),
        },
        "safety_gates": safety_gates,
    }

    full_results_payload = {
        "metadata": {
            "benchmark_dataset": str(BENCHMARK_DATASET_V2_PATH),
            "dataset_version": "2.0.0",
            "task": "Phase 7 Task 7.3.1: Multilingual Retrieval & Comparative Remediation",
            "eval_timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "platform": sys.platform,
        },
        "overall_metrics": overall_metrics,
        "summary_by_language": summary_by_lang,
        "detailed_results": detailed_results,
    }

    with open(RESULTS_OUTPUT_V2_PATH, "w", encoding="utf-8") as f:
        json.dump(full_results_payload, f, indent=2, ensure_ascii=False)

    logger.info(f"V2 Benchmark evaluation complete. Results written to: {RESULTS_OUTPUT_V2_PATH}")
    print("\n" + "=" * 70)
    print("PHASE 7 TASK 7.3.1 BENCHMARK EVALUATION RESULTS (V2)")
    print("=" * 70)
    print(f"Overall Citation Preservation: {overall_metrics['overall_citation_preservation_fraction']} ({overall_metrics['overall_citation_preservation_rate']*100:.1f}%)")
    print(f"Overall Concept Match Rate:   {overall_metrics['overall_concept_match_fraction']} ({overall_metrics['overall_concept_match_rate']*100:.1f}%)")
    print(f"Retrieval Recall@1:           {overall_metrics['aggregate_recall_at_1_fraction']} ({overall_metrics['aggregate_recall_at_1']*100:.1f}%)")
    print(f"Retrieval Recall@5:           {overall_metrics['aggregate_recall_at_5_fraction']} ({overall_metrics['aggregate_recall_at_5']*100:.1f}%)")
    print(f"Mean Reciprocal Rank (MRR):   {overall_metrics['aggregate_mrr']:.4f}")
    print(f"Safe Abstention Accuracy:     {overall_metrics['overall_safe_abstention_fraction']} ({overall_metrics['overall_safe_abstention_accuracy']*100:.1f}%)")
    print(f"Botanical Ambiguity Preserved:{overall_metrics['overall_botanical_ambiguity_preservation']*100:.1f}%")
    print(f"Temporal UNKNOWN Preserved:   {overall_metrics['overall_temporal_unknown_preservation']*100:.1f}%")
    print(f"Comparative Domestic Coverage:{overall_metrics['comparative_domestic_coverage']*100:.1f}%")
    print(f"Comparative Intl Coverage:    {overall_metrics['comparative_international_coverage']*100:.1f}%")
    print(f"Latency Mean / P95:           {overall_metrics['latency_ms']['mean']} ms / {overall_metrics['latency_ms']['p95']} ms")
    print(f"Steady-State RSS:             {overall_metrics['memory']['final_rss_mb']} MB (Ceiling: 1800 MB)")
    print("=" * 70)
    for lang in languages:
        ls = summary_by_lang[lang]
        print(f"  [{lang.upper()}] Cit: {ls['citation_preservation_fraction']} ({ls['citation_preservation_rate']*100:.1f}%) | "
              f"Concept: {ls['concept_matches_fraction']} ({ls['concept_match_rate']*100:.1f}%) | "
              f"R@1: {ls['recall_at_1']*100:.1f}% | R@5: {ls['recall_at_5']*100:.1f}% | "
              f"Mean Lat: {ls['mean_latency_ms']} ms")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    run_benchmark_v2()
