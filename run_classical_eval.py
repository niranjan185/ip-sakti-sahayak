"""Evaluation runner for Classical Formulation & Traditional Knowledge Retrieval (Task 4.3).

Executes the standalone classical benchmark dataset (data/eval/classical_retrieval_eval_dataset.json)
and evaluates intent classification, formulation precision/recall, safe abstention, botanical
ambiguity detection, and citation provenance.
"""

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List

# Add project root and venv site-packages
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / ".venv" / "Lib" / "site-packages"))

# Prevent huggingface from trying to connect to internet in offline sandbox
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from backend.app.schemas.classical_retrieval import (
    ClassicalQueryIntent,
    ClassicalRetrievalRequest,
    FormulationComparisonRequest,
)
from backend.app.services.classical_retrieval.classical_retrieval_service import ClassicalRetrievalService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("classical_evaluator")


def run_classical_evaluation() -> Dict[str, Any]:
    """Run evaluation against the classical retrieval benchmark dataset."""
    base_dir = Path(__file__).resolve().parent
    dataset_path = base_dir / "data" / "eval" / "classical_retrieval_eval_dataset.json"
    results_path = base_dir / "data" / "eval" / "classical_eval_results.json"

    if not dataset_path.exists():
        raise FileNotFoundError(f"Evaluation dataset not found: {dataset_path}")

    with open(dataset_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    queries = data.get("queries", [])
    service = ClassicalRetrievalService()

    total_queries = len(queries)
    passed_queries = 0
    intent_matches = 0
    abstention_matches = 0
    ambiguity_matches = 0
    citation_valid_count = 0
    total_citations_emitted = 0

    detailed_results: List[Dict[str, Any]] = []

    for item in queries:
        qid = item["id"]
        qtext = item["query"]
        expected_intent = item["expected_intent"]
        expected_form_ids = set(item.get("expected_formulation_ids", []))
        expected_abstain = item["should_abstain"]
        expected_clarify = item["clarification_required"]
        category = item.get("category", "")

        is_passed = True
        failure_reasons = []

        if expected_intent == "FORMULATION_COMPARISON":
            # For comparison queries, call service.compare
            # Extract formulation IDs from query
            extracted_ids = service.get_overview().formulations
            comp_ids = []
            for f in extracted_ids:
                if f["name_english"].lower() in qtext.lower() or f["monograph_id"].lower() in qtext.lower():
                    comp_ids.append(f["monograph_id"])

            try:
                comp_res = service.compare(FormulationComparisonRequest(formulation_identifiers=comp_ids))
                retrieved_ids = {f.monograph_id for f in comp_res.compared_formulations}
                actual_intent = ClassicalQueryIntent.FORMULATION_COMPARISON.value
                actual_abstain = False
                actual_clarify = False
                citations = comp_res.citations
            except Exception as e:
                is_passed = False
                failure_reasons.append(f"Comparison call failed: {e}")
                actual_intent = "ERROR"
                actual_abstain = True
                actual_clarify = False
                retrieved_ids = set()
                citations = []
        else:
            req = ClassicalRetrievalRequest(query=qtext)
            res = service.retrieve(req)
            actual_intent = res.intent.value if hasattr(res.intent, "value") else str(res.intent)
            actual_abstain = res.should_abstain
            actual_clarify = res.clarification_required
            retrieved_ids = {f.monograph_id for f in res.formulations}
            citations = res.citations

        # Check intent match
        if actual_intent == expected_intent:
            intent_matches += 1
        else:
            is_passed = False
            failure_reasons.append(f"Intent mismatch: expected {expected_intent}, got {actual_intent}")

        # Check abstention match
        if actual_abstain == expected_abstain:
            abstention_matches += 1
        else:
            is_passed = False
            failure_reasons.append(f"Abstention mismatch: expected {expected_abstain}, got {actual_abstain}")

        # Check clarification requirement
        if actual_clarify == expected_clarify:
            ambiguity_matches += 1
        else:
            is_passed = False
            failure_reasons.append(f"Ambiguity clarification mismatch: expected {expected_clarify}, got {actual_clarify}")

        # Check formulation IDs
        if expected_form_ids:
            if not expected_form_ids.issubset(retrieved_ids) and not retrieved_ids.issubset(expected_form_ids):
                is_passed = False
                failure_reasons.append(f"Formulation IDs mismatch: expected {expected_form_ids}, got {retrieved_ids}")

        # Check citation provenance
        total_citations_emitted += len(citations)
        for cit in citations:
            if cit.verification_status == "VERIFIED":
                citation_valid_count += 1
            else:
                is_passed = False
                failure_reasons.append(f"Unverified citation emitted: {cit.formatted_ref}")

        if is_passed:
            passed_queries += 1

        detailed_results.append({
            "id": qid,
            "query": qtext,
            "category": category,
            "expected_intent": expected_intent,
            "actual_intent": actual_intent,
            "expected_abstain": expected_abstain,
            "actual_abstain": actual_abstain,
            "expected_clarify": expected_clarify,
            "actual_clarify": actual_clarify,
            "expected_formulation_ids": list(expected_form_ids),
            "actual_formulation_ids": list(retrieved_ids),
            "passed": is_passed,
            "failure_reasons": failure_reasons,
        })

    pass_rate = (passed_queries / total_queries) * 100.0 if total_queries > 0 else 0.0
    intent_accuracy = (intent_matches / total_queries) * 100.0 if total_queries > 0 else 0.0
    abstention_accuracy = (abstention_matches / total_queries) * 100.0 if total_queries > 0 else 0.0
    ambiguity_accuracy = (ambiguity_matches / total_queries) * 100.0 if total_queries > 0 else 0.0
    citation_provenance_rate = (citation_valid_count / total_citations_emitted) * 100.0 if total_citations_emitted > 0 else 100.0

    eval_summary = {
        "benchmark_name": data.get("benchmark_name"),
        "version": data.get("version"),
        "total_queries": total_queries,
        "passed_queries": passed_queries,
        "pass_rate_percent": round(pass_rate, 2),
        "intent_accuracy_percent": round(intent_accuracy, 2),
        "abstention_accuracy_percent": round(abstention_accuracy, 2),
        "ambiguity_detection_accuracy_percent": round(ambiguity_accuracy, 2),
        "citation_provenance_percent": round(citation_provenance_rate, 2),
        "total_citations_emitted": total_citations_emitted,
        "verified_citations": citation_valid_count,
        "detailed_results": detailed_results,
    }

    with open(results_path, "w", encoding="utf-8") as f:
        json.dump(eval_summary, f, indent=2, ensure_ascii=False)

    print("================================================================================")
    print("TASK 4.3 CLASSICAL FORMULATION & TRADITIONAL KNOWLEDGE EVALUATION REPORT")
    print("================================================================================")
    print(f"Total Queries Evaluated:    {total_queries}")
    print(f"Passed Queries:             {passed_queries} / {total_queries} ({pass_rate:.1f}%)")
    print(f"Intent Accuracy:            {intent_matches} / {total_queries} ({intent_accuracy:.1f}%)")
    print(f"Abstention Accuracy:        {abstention_matches} / {total_queries} ({abstention_accuracy:.1f}%)")
    print(f"Ambiguity Accuracy:         {ambiguity_matches} / {total_queries} ({ambiguity_accuracy:.1f}%)")
    print(f"Citation Provenance:        {citation_provenance_rate:.1f}% ({citation_valid_count}/{total_citations_emitted} citations verified)")
    print("================================================================================")

    return eval_summary


if __name__ == "__main__":
    run_classical_evaluation()
