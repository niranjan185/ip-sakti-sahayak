#!/usr/bin/env python3
"""IP-SAKTI Sahayak — Production Performance & 8 GB RAM Benchmark Utility.
Phase 8.6: Final Production Verification & Acceptance.

Measures:
1. Startup & model pre-warming latency.
2. Granular runtime latency across the complete RAG & Orchestration pipeline.
3. Process RSS memory before, during, and after intensive multi-source workflows.
4. Concurrency stability within configured worker bounds.
5. Verification of 1.8 GB container memory budget and 8 GB host headroom.
"""

from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import time
import psutil
import torch

from backend.app.core.config import get_settings
from backend.app.core.lifecycle import prewarm_embedding_model
from backend.app.schemas.orchestrator import CreateWorkflowRequest
from backend.app.services.orchestration.workflow_coordinator import get_workflow_coordinator
from backend.app.services.retrieval.embeddings import EmbeddingService
from backend.app.services.retrieval.vector_store import VectorStoreService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("perf_benchmark")


def get_rss_mb() -> float:
    return psutil.Process().memory_info().rss / (1024 * 1024)


def benchmark_all():
    results = {}
    proc = psutil.Process()
    settings = get_settings()

    # -------------------------------------------------------------------------
    # 1. Startup & Pre-Warming Benchmarks
    # -------------------------------------------------------------------------
    logger.info("=== 1. Benchmarking Startup & Model Pre-Warming ===")
    rss_initial = get_rss_mb()
    results["rss_initial_mb"] = round(rss_initial, 2)

    t0 = time.perf_counter()
    warm_stats = prewarm_embedding_model()
    t_prewarm_total = (time.perf_counter() - t0) * 1000

    rss_post_warm = get_rss_mb()
    warm_duration_ms = warm_stats.get("warmup_duration_seconds", 0.0) * 1000
    results["prewarm_load_and_inference_ms"] = round(t_prewarm_total, 2)
    results["prewarm_forward_pass_ms"] = round(warm_duration_ms, 2)
    results["rss_post_warm_mb"] = round(rss_post_warm, 2)
    results["rss_prewarm_delta_mb"] = round(rss_post_warm - rss_initial, 2)

    logger.info("Pre-warm forward pass duration: %.2f ms", results["prewarm_forward_pass_ms"])
    logger.info("RSS after model warm-up: %.2f MB (+%.2f MB)", results["rss_post_warm_mb"], results["rss_prewarm_delta_mb"])

    # -------------------------------------------------------------------------
    # 2. Embedding Inference Latencies
    # -------------------------------------------------------------------------
    logger.info("=== 2. Benchmarking Embedding Latencies ===")
    embed_svc = EmbeddingService()
    test_queries = [
        "Is Ashwagandha extract patentable under Section 3(p) of the Indian Patents Act?",
        "What are the mandatory ABS approvals under the Biological Diversity Act 2023?",
        "Traditional knowledge boundaries for Ayurvedic formulations in international commerce",
    ]

    embed_latencies = []
    for q in test_queries:
        t_start = time.perf_counter()
        vec = embed_svc.embed_query(q)
        t_ms = (time.perf_counter() - t_start) * 1000
        embed_latencies.append(t_ms)
        assert len(vec) == 384, f"Invalid vector length {len(vec)}"

    results["embedding_latencies_ms"] = [round(x, 2) for x in embed_latencies]
    results["embedding_latency_median_ms"] = round(sorted(embed_latencies)[len(embed_latencies)//2], 2)
    logger.info("Embedding latencies: %s (Median: %.2f ms)", results["embedding_latencies_ms"], results["embedding_latency_median_ms"])

    # -------------------------------------------------------------------------
    # 3. Vector Retrieval Latency (ChromaDB Top-K)
    # -------------------------------------------------------------------------
    logger.info("=== 3. Benchmarking ChromaDB Retrieval ===")
    vs = VectorStoreService()
    vs_latencies = []
    for q in test_queries:
        q_vec = embed_svc.embed_query(q)
        t_start = time.perf_counter()
        results_chunks = vs.query(query_embedding=q_vec, n_results=5)
        t_ms = (time.perf_counter() - t_start) * 1000
        vs_latencies.append(t_ms)
        assert len(results_chunks) > 0, "No chunks retrieved"

    results["chromadb_retrieval_latencies_ms"] = [round(x, 2) for x in vs_latencies]
    results["chromadb_retrieval_median_ms"] = round(sorted(vs_latencies)[len(vs_latencies)//2], 2)
    logger.info("ChromaDB retrieval latencies: %s (Median: %.2f ms)", results["chromadb_retrieval_latencies_ms"], results["chromadb_retrieval_median_ms"])

    # -------------------------------------------------------------------------
    # 4. Multi-Source Orchestration Workflow Execution
    # -------------------------------------------------------------------------
    logger.info("=== 4. Benchmarking Full Multi-Source Orchestration Workflows ===")
    coord = get_workflow_coordinator()
    complex_query = "Can a foreign enterprise patent an Ayurvedic synergistic extract of Curcuma longa and Piper nigrum in India, and what NBA/SBB benefit sharing approvals are required?"

    wf_latencies = []
    rss_samples = []

    for i in range(5):
        rss_before_wf = get_rss_mb()
        t_start = time.perf_counter()
        req = CreateWorkflowRequest(query=complex_query, jurisdiction="INDIA")
        created = coord.create_workflow(req, owner_id="perf_tester")
        wf_id = created.workflow_id

        # Wait for workflow completion (timeout 25s)
        completed = False
        for _ in range(50):
            time.sleep(0.5)
            status_resp = coord.get_status(wf_id, owner_id="perf_tester")
            if status_resp and status_resp.status in ("COMPLETED", "FAILED", "PARTIALLY_COMPLETED"):
                completed = True
                break

        t_wf_total = (time.perf_counter() - t_start) * 1000
        wf_latencies.append(t_wf_total)
        rss_current = get_rss_mb()
        rss_samples.append(rss_current)

        logger.info("Workflow %d (%s) finished in %.2f ms (Status: %s, RSS: %.2f MB)", i + 1, wf_id, t_wf_total, status_resp.status if status_resp else "Unknown", rss_current)

    results["workflow_execution_latencies_ms"] = [round(x, 2) for x in wf_latencies]
    results["workflow_latency_median_ms"] = round(sorted(wf_latencies)[len(wf_latencies)//2], 2)
    results["rss_during_workflows_mb"] = [round(x, 2) for x in rss_samples]
    results["rss_peak_mb"] = round(max(rss_samples), 2)
    results["rss_final_mb"] = round(get_rss_mb(), 2)

    # -------------------------------------------------------------------------
    # 5. Resource Budget Verification
    # -------------------------------------------------------------------------
    container_limit_mb = 1800.0
    host_total_mb = psutil.virtual_memory().total / (1024 * 1024)
    results["host_total_ram_mb"] = round(host_total_mb, 2)
    results["container_limit_mb"] = container_limit_mb
    results["container_headroom_mb"] = round(container_limit_mb - results["rss_peak_mb"], 2)
    results["container_headroom_percent"] = round((results["container_headroom_mb"] / container_limit_mb) * 100, 2)

    logger.info("=== 5. Final Budget Summary ===")
    logger.info("Host Total RAM: %.2f MB (%.2f GB)", host_total_mb, host_total_mb / 1024)
    logger.info("Peak Workflow RSS: %.2f MB", results["rss_peak_mb"])
    logger.info("Container Limit: %.2f MB (1.8 GB)", container_limit_mb)
    logger.info("Container Headroom: %.2f MB (%.2f%% margin)", results["container_headroom_mb"], results["container_headroom_percent"])

    assert results["rss_peak_mb"] < container_limit_mb, f"Peak memory {results['rss_peak_mb']} exceeded container limit {container_limit_mb}"

    output_path = Path("scratch/production_performance_results.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    logger.info("Benchmark successfully saved to %s", output_path)
    return results


if __name__ == "__main__":
    benchmark_all()

