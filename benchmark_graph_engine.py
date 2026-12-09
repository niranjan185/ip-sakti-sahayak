"""Reproducible Performance Benchmark for the Embedded SQLite Property Graph Engine.

Measures initialization, insertion throughput, single-node lookup, 1-hop and 2-hop traversal,
temporal validity filtering, memory footprint, and database file size across 100, 1,000, and 10,000 synthetic nodes.
"""

from datetime import date, datetime
import json
import os
from pathlib import Path
import platform
import random
import sys
import tempfile
import time
import tracemalloc

# Ensure project root is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from backend.app.services.graph.engine import GraphEngine
from backend.app.services.graph.models import (
    EdgeCreate,
    JurisdictionCode,
    NodeCreate,
    NodeType,
    RelationshipType,
    TemporalStatus,
    TemporalValidityCreate,
    VerificationStatus,
)


def run_benchmark_scale(n_nodes: int) -> dict:
    """Run benchmark for a specific scale (n_nodes)."""
    with tempfile.TemporaryDirectory() as temp_dir:
        db_path = Path(temp_dir) / f"bench_{n_nodes}.db"

        tracemalloc.start()
        mem_start, _ = tracemalloc.get_traced_memory()

        # 1. Database Initialization
        t0 = time.perf_counter()
        engine = GraphEngine(db_path=db_path)
        engine.initialize()
        init_time_ms = (time.perf_counter() - t0) * 1000

        # 2. Node Insertion Throughput
        nodes = []
        for i in range(n_nodes):
            # Alternate types
            if i % 4 == 0:
                nt = NodeType.ACT
                nid = f"act:in-act-{i}"
            elif i % 4 == 1:
                nt = NodeType.SECTION
                nid = f"sec:in-sec-{i}"
            elif i % 4 == 2:
                nt = NodeType.RULE
                nid = f"rule:in-rule-{i}"
            else:
                nt = NodeType.BOTANICAL_ENTITY
                nid = f"botanical:bot-{i}"

            nodes.append(NodeCreate(
                id=nid,
                node_type=nt,
                canonical_name=f"Entity {i}",
                display_name=f"Display Entity {i}",
                jurisdiction=JurisdictionCode.IN,
                attributes={"index": i, "scale": n_nodes},
            ))

        t0 = time.perf_counter()
        with engine.transaction() as conn:
            for node in nodes:
                engine.add_node(node)
        node_insert_time_s = time.perf_counter() - t0
        node_throughput = n_nodes / node_insert_time_s if node_insert_time_s > 0 else 0

        # 3. Edge Insertion Throughput (~1.5x N unique edges)
        edges = []
        # Edge set 1: Ring topology (i -> i+1)
        for i in range(n_nodes):
            src_node = nodes[i]
            tgt_node = nodes[(i + 1) % n_nodes]
            edges.append(EdgeCreate(
                source_id=src_node.id,
                target_id=tgt_node.id,
                relationship_type=RelationshipType.REFERENCES,
                verification_status=VerificationStatus.UNVERIFIED,
            ))
        # Edge set 2: Cross jump edges (i -> i+2) for the first 0.5*N nodes
        for i in range(n_nodes // 2):
            src_node = nodes[i]
            tgt_node = nodes[(i + 2) % n_nodes]
            edges.append(EdgeCreate(
                source_id=src_node.id,
                target_id=tgt_node.id,
                relationship_type=RelationshipType.REFERENCES,
                verification_status=VerificationStatus.UNVERIFIED,
            ))
        n_edges = len(edges)

        t0 = time.perf_counter()
        with engine.transaction() as conn:
            for edge in edges:
                engine.add_edge(edge)
        edge_insert_time_s = time.perf_counter() - t0
        edge_throughput = n_edges / edge_insert_time_s if edge_insert_time_s > 0 else 0

        # 4. Temporal Validity Insertion
        for i in range(min(n_nodes, 1000)):
            engine.set_temporal_validity(TemporalValidityCreate(
                subject_id=nodes[i].id,
                effective_from="2020-01-01",
                effective_until="2025-01-01" if i % 2 == 0 else None,
                temporal_status=TemporalStatus.ACTIVE if i % 2 != 0 else TemporalStatus.SUPERSEDED,
            ))

        # 5. Single-Node Lookup Latency (100 random samples)
        sample_ids = [nodes[random.randint(0, n_nodes - 1)].id for _ in range(100)]
        t0 = time.perf_counter()
        for sid in sample_ids:
            engine.get_node(sid)
        lookup_avg_ms = ((time.perf_counter() - t0) / 100) * 1000

        # 6. One-Hop Traversal Latency (50 samples)
        t0 = time.perf_counter()
        for sid in sample_ids[:50]:
            engine.get_neighbors(sid, direction="outgoing")
        one_hop_avg_ms = ((time.perf_counter() - t0) / 50) * 1000

        # 7. Two-Hop Traversal Latency (50 samples)
        t0 = time.perf_counter()
        for sid in sample_ids[:50]:
            engine.traverse(sid, max_depth=2, limit=50)
        two_hop_avg_ms = ((time.perf_counter() - t0) / 50) * 1000

        # 8. Temporal Filtering Latency (100 samples)
        t0 = time.perf_counter()
        for sid in sample_ids:
            engine.is_active_as_of(sid, "2024-06-01")
        temporal_filter_avg_ms = ((time.perf_counter() - t0) / 100) * 1000

        # 9. Storage and Memory Metrics
        db_file_size_kb = os.path.getsize(db_path) / 1024
        current_mem, peak_mem = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_mem_mb = peak_mem / (1024 * 1024)

        engine.close()

        return {
            "scale_nodes": n_nodes,
            "scale_edges": n_edges,
            "init_time_ms": round(init_time_ms, 2),
            "node_insert_time_s": round(node_insert_time_s, 4),
            "node_throughput_per_sec": round(node_throughput, 1),
            "edge_insert_time_s": round(edge_insert_time_s, 4),
            "edge_throughput_per_sec": round(edge_throughput, 1),
            "lookup_avg_ms": round(lookup_avg_ms, 4),
            "one_hop_avg_ms": round(one_hop_avg_ms, 4),
            "two_hop_avg_ms": round(two_hop_avg_ms, 4),
            "temporal_filter_avg_ms": round(temporal_filter_avg_ms, 4),
            "db_file_size_kb": round(db_file_size_kb, 2),
            "peak_memory_mb": round(peak_mem_mb, 2),
        }


def main():
    print("=" * 70)
    print(" IP-SAKTI Sahayak — SQLite Property Graph Engine Benchmark")
    print("=" * 70)
    print(f"Platform: {platform.system()} {platform.release()} ({platform.architecture()[0]})")
    print(f"Python: {platform.python_version()}")
    print(f"Timestamp: {datetime.now().isoformat()}")
    print("-" * 70)

    scales = [100, 1000, 10000]
    results = []

    for n in scales:
        print(f"Running benchmark with {n:,} nodes...")
        res = run_benchmark_scale(n)
        results.append(res)
        print(f"  -> Insert Throughput: {res['node_throughput_per_sec']:,} nodes/s | {res['edge_throughput_per_sec']:,} edges/s")
        print(f"  -> Single Node Lookup: {res['lookup_avg_ms']} ms")
        print(f"  -> 1-Hop Traversal: {res['one_hop_avg_ms']} ms")
        print(f"  -> 2-Hop Traversal: {res['two_hop_avg_ms']} ms")
        print(f"  -> DB File Size: {res['db_file_size_kb']:,} KB | Peak RAM: {res['peak_memory_mb']} MB\n")

    # Save benchmark results
    out_dir = Path("data/eval")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "graph_engine_benchmark_results.json"
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump({
            "environment": {
                "os": f"{platform.system()} {platform.release()}",
                "python": platform.python_version(),
                "machine": platform.machine(),
                "timestamp": datetime.now().isoformat(),
            },
            "benchmarks": results,
        }, f, indent=2)

    print("=" * 70)
    print(f"Benchmark results successfully saved to {out_file}")
    print("=" * 70)


if __name__ == "__main__":
    main()
