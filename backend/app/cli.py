"""Command-line interface (CLI) for corpus indexing and legal retrieval.

Usage:
    python -m backend.app.cli index [--batch-size 32] [--force-reindex]
    python -m backend.app.cli query "<search query>" [--jurisdiction INDIA] [--top-k 5]
    python -m backend.app.cli status
"""

import argparse
import json
import sys

from backend.app.core.constants import Jurisdiction
from backend.app.schemas.retrieval import IndexingRequest, RetrievalRequest
from backend.app.services.retrieval.embeddings import EmbeddingService
from backend.app.services.retrieval.indexer import CorpusIndexer
from backend.app.services.retrieval.retriever import LegalRetriever
from backend.app.services.retrieval.vector_store import VectorStoreService


def cmd_status(args):
    """Display vector store status and collection statistics."""
    store = VectorStoreService()
    embedder = EmbeddingService()
    print("\n--- IP-SAKTI Sahayak: Vector Store Status ---")
    print(f"Collection Name:     {store.collection_name}")
    print(f"Persistence Path:    {store.persist_directory.resolve()}")
    print(f"Total Chunks:        {store.count()}")
    print(f"Embedding Model:     {embedder.model_name}")
    print(f"Query Prefix:        {repr(embedder.query_prefix)}")
    print(f"Passage Prefix:      {repr(embedder.passage_prefix)}")
    print("---------------------------------------------\n")


def cmd_index(args):
    """Run batch embedding and vector store indexing."""
    print(f"\n[Indexing] Starting corpus indexing (batch_size={args.batch_size}, force_reindex={args.force_reindex})...")
    indexer = CorpusIndexer()
    result = indexer.index_corpus(
        batch_size=args.batch_size,
        force_reindex=args.force_reindex,
    )
    print("\n--- Indexing Complete ---")
    print(f"Status:                      {result.status}")
    print(f"Chunk Files Evaluated:       {result.total_files_evaluated}")
    print(f"Total Chunks Read:           {result.total_chunks_read}")
    print(f"Total Chunks Indexed:        {result.total_chunks_indexed}")
    print(f"Total Chunks Skipped:        {result.total_chunks_skipped}")
    print(f"Failed Chunks:               {result.failed_chunks}")
    print(f"Collection Total Chunks:     {result.collection_total_count}")
    if result.skipped_duplicate_documents:
        print(f"Skipped Duplicates ({len(result.skipped_duplicate_documents)}):")
        for dup in result.skipped_duplicate_documents:
            print(f"  - {dup}")
    print("-------------------------\n")


def cmd_query(args):
    """Execute semantic search for a user query."""
    jurisdiction = Jurisdiction(args.jurisdiction)
    print(f"\n[Retrieval] Query: {repr(args.query)} | Jurisdiction: {jurisdiction.value} | Top-K: {args.top_k}")
    retriever = LegalRetriever()
    req = RetrievalRequest(
        query=args.query,
        jurisdiction=jurisdiction,
        top_k=args.top_k,
    )
    resp = retriever.retrieve(req)

    print(f"\n--- Retrieved Chunks ({resp.total_retrieved}) ---")
    for i, c in enumerate(resp.chunks, 1):
        print(f"\n[{i}] Chunk ID: {c.chunk_id} | Score: {c.score} | Distance: {c.distance}")
        print(f"    Context:    {c.parent_context}")
        print(f"    Reference:  {c.metadata.section_ref} (Pages {c.page_start}-{c.page_end})")
        print(f"    Document:   {c.metadata.title} ({c.metadata.document_id})")
        print(f"    Authority:  {c.metadata.authority}")
        print(f"    Text Preview:\n    {c.content[:200].replace(chr(10), ' ')}...")
    print("\n-------------------------------------------------")
    print(f"DISCLAIMER: {resp.disclaimer}\n")


def cmd_evaluate(args):
    """Execute reproducible benchmark evaluation over the curated dataset."""
    from backend.app.services.evaluation.evaluator import BenchmarkEvaluator

    print(f"\n==========================================================================")
    print(f"       IP-SAKTI Sahayak: MVP Benchmark Evaluation & Metrics Engine        ")
    print(f"==========================================================================")
    print(f"Dataset Path:  {args.dataset}")
    print(f"Output Path:   {args.output}\n")

    evaluator = BenchmarkEvaluator(benchmark_path=args.dataset)
    summary, results = evaluator.run_benchmark(save_results_path=args.output)

    print("--- Individual Query Evaluation Results ---")
    for r in results:
        status_tag = "PASS" if r.passed else "FAIL"
        abstain_tag = "ABSTAIN" if r.actual_abstained else "ANSWER"
        rec1_tag = "R@1:[+]" if r.recall_at_1 else "R@1:[-]"
        rec5_tag = "R@5:[+]" if r.recall_at_5 else "R@5:[-]"
        
        info = f"[{status_tag}] {r.query_id} ({r.category}) | {abstain_tag} (Ind: {r.evidence_indicator}) | Citations: {r.citation_count}"
        if not r.should_abstain and r.expected_section_ref:
            info += f" | Exp: {r.expected_section_ref} | {rec1_tag} {rec5_tag}"
        print(info)
        print(f"      Q: {r.query}")
        if r.failure_reasons:
            for fail in r.failure_reasons:
                print(f"      [!] Failure: {fail}")
        print()

    print(f"==========================================================================")
    print(f"                       AGGREGATE BENCHMARK METRICS                        ")
    print(f"==========================================================================")
    print(f"  Benchmark Version:                 {summary.benchmark_version}")
    print(f"  Timestamp:                         {summary.timestamp}")
    print(f"  Total Queries Evaluated:           {summary.total_queries}")
    print(f"  Supported (In-Corpus) Queries:     {summary.supported_queries}")
    print(f"  Abstention (Out/Gap) Queries:      {summary.abstention_queries}")
    print(f"  Passed Queries:                    {summary.passed_queries} / {summary.total_queries}")
    print(f"--------------------------------------------------------------------------")
    print(f"  Overall Pass Rate:                 {summary.overall_pass_rate}%")
    print(f"  Retrieval Recall@1:                {summary.recall_at_1}%")
    print(f"  Retrieval Recall@5:                {summary.recall_at_5}%")
    print(f"  Retrieval Recall@10:               {summary.recall_at_10}%")
    print(f"  Mean Reciprocal Rank (MRR):        {summary.mrr}")
    print(f"  Citation Provenance Accuracy:      {summary.citation_provenance_rate}%")
    print(f"  True Positive Abstention Rate:     {summary.true_positive_abstention_rate}%")
    print(f"  False Abstention Rate (Error):     {summary.false_abstention_rate}%")
    print(f"  Total Contamination Events:        {summary.total_contamination_events} (Rate: {summary.contamination_rate}%)")
    if summary.contaminated_query_ids:
        print(f"  Contaminated Query IDs:            {summary.contaminated_query_ids}")
    print(f"==========================================================================")
    print(f"                 METRICS BREAKDOWN BY JURISDICTION MODE                   ")
    print(f"==========================================================================")
    for jur_name, jm in summary.jurisdiction_breakdown.items():
        print(f"  [{jur_name}] ({jm.total_queries} queries)")
        print(f"    - Pass Rate:            {jm.pass_rate}% ({jm.passed_queries}/{jm.total_queries})")
        print(f"    - Recall@1 / @5 / @10:  {jm.recall_at_1}% / {jm.recall_at_5}% / {jm.recall_at_10}%")
        print(f"    - MRR:                  {jm.mrr}")
        print(f"    - Citation Provenance:  {jm.citation_provenance_rate}%")
        print(f"    - TP Abstention Rate:   {jm.true_positive_abstention_rate}%")
        print(f"    - Contamination Events: {jm.contamination_events} ({jm.contamination_rate}%)")
        if jm.dual_partition_coverage_rate is not None:
            print(f"    - Dual Partition Cov.:  {jm.dual_partition_coverage_rate}%")
        print()
    print(f"==========================================================================")
    print(f"Detailed JSON results written to: {args.output}\n")


def main():
    parser = argparse.ArgumentParser(description="IP-SAKTI Sahayak Vector Retrieval CLI")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # status
    p_status = subparsers.add_parser("status", help="Check vector index status")
    p_status.set_defaults(func=cmd_status)

    # index
    p_index = subparsers.add_parser("index", help="Index structural chunks into ChromaDB")
    p_index.add_argument("--batch-size", type=int, default=32, help="Embedding batch size (default: 32)")
    p_index.add_argument("--force-reindex", action="store_true", help="Drop and rebuild collection from scratch")
    p_index.set_defaults(func=cmd_index)

    # query
    p_query = subparsers.add_parser("query", help="Retrieve chunks for a query")
    p_query.add_argument("query", type=str, help="Search query")
    p_query.add_argument("--jurisdiction", type=str, default="INDIA", choices=["INDIA", "INTERNATIONAL"])
    p_query.add_argument("--top-k", type=int, default=5, help="Number of chunks to retrieve (default: 5)")
    p_query.set_defaults(func=cmd_query)

    # evaluate
    p_eval = subparsers.add_parser("evaluate", help="Run benchmark evaluation suite")
    p_eval.add_argument("--dataset", type=str, default="data/eval/benchmark_dataset.json", help="Path to benchmark JSON dataset")
    p_eval.add_argument("--output", type=str, default="data/eval/benchmark_results.json", help="Path to save benchmark results")
    p_eval.set_defaults(func=cmd_evaluate)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
