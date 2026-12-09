"""Prior-Art Evidentiary Matcher Benchmark Evaluation Runner.

Evaluates the Prior-Art Evidentiary Matcher against data/eval/prior_art_eval_dataset.json,
measuring tier classification accuracy, abstention precision, ambiguity detection,
and citation provenance across 30 specialized test cases.
"""

import json
import logging
import os
import sys
from pathlib import Path

# Ensure project root and virtualenv site-packages are in sys.path
project_root = Path(__file__).resolve().parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

venv_site_packages = project_root / ".venv" / "Lib" / "site-packages"
if venv_site_packages.exists() and str(venv_site_packages) not in sys.path:
    sys.path.insert(0, str(venv_site_packages))

# Set HuggingFace offline mode
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from backend.app.schemas.prior_art import (
    PriorArtCompareRequest,
    PriorArtMatchRequest,
    ProposedFormulationInput,
    ProposedIngredientInput,
)
from backend.app.services.prior_art.prior_art_retrieval_service import PriorArtRetrievalService

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("prior_art_eval")


def run_evaluation() -> int:
    """Run all prior-art evaluation benchmark cases and output structured results."""
    eval_dataset_path = project_root / "data" / "eval" / "prior_art_eval_dataset.json"
    results_output_path = project_root / "data" / "eval" / "prior_art_eval_results.json"

    if not eval_dataset_path.exists():
        print(f"ERROR: Prior-art evaluation dataset not found at {eval_dataset_path}")
        return 1

    with open(eval_dataset_path, "r", encoding="utf-8") as f:
        test_cases = json.load(f)

    print(f"\n================================================================================")
    print(f"IP-SAKTI Sahayak: Phase 4 Task 4.4 Prior-Art Evidentiary Matcher Evaluation")
    print(f"Dataset: {eval_dataset_path.name} | Total Test Cases: {len(test_cases)}")
    print(f"================================================================================\n")

    service = PriorArtRetrievalService()

    total_queries = len(test_cases)
    passed_queries = 0

    total_status_evaluated = 0
    correct_status_count = 0

    total_tier_evaluated = 0
    correct_tier_count = 0

    total_ambiguity_evaluated = 0
    correct_ambiguity_count = 0

    total_citations_emitted = 0
    verified_citations_count = 0

    eval_results = []

    for idx, case in enumerate(test_cases, start=1):
        case_id = case["id"]
        category = case["category"]
        description = case["description"]
        expected_status = case["expected_status"]
        expected_tier = case.get("expected_primary_tier")
        expected_monograph = case.get("expected_matched_monograph")
        expected_overlap = case.get("expected_overlap_score")
        requires_ambiguity = case.get("requires_ambiguity_warning", False)
        compare_targets = case.get("compare_target_ids")

        input_data = case["input"]
        ingredients = [ProposedIngredientInput(**ing) for ing in input_data.get("ingredients", [])]

        formulation_input = ProposedFormulationInput(
            formulation_name=input_data.get("formulation_name"),
            modality=input_data.get("modality"),
            claimed_indication=input_data.get("claimed_indication"),
            research_context=input_data.get("research_context"),
            ingredients=ingredients,
        )

        min_overlap = case.get("min_overlap_threshold", 0.0)

        # Execute match or compare
        if compare_targets:
            req = PriorArtCompareRequest(
                proposed_formulation=formulation_input,
                target_monograph_ids=compare_targets,
            )
            resp = service.compare_prior_art(req)
            actual_status = resp.query_status
            candidates = resp.comparisons
            ambiguity_warnings = resp.botanical_ambiguity_warnings
        else:
            req = PriorArtMatchRequest(
                proposed_formulation=formulation_input,
                min_overlap_threshold=min_overlap,
            )
            resp = service.match_prior_art(req)
            actual_status = resp.query_status
            candidates = resp.candidates
            ambiguity_warnings = resp.botanical_ambiguity_warnings

        # Assertions
        case_passed = True
        failure_reasons = []

        # 1. Status evaluation
        total_status_evaluated += 1
        if actual_status == expected_status:
            correct_status_count += 1
        else:
            case_passed = False
            failure_reasons.append(f"Status mismatch: expected {expected_status}, got {actual_status}")

        # 2. Tier evaluation (for successful matches)
        if expected_tier:
            total_tier_evaluated += 1
            if candidates and candidates[0].primary_similarity_tier.value == expected_tier:
                correct_tier_count += 1
            else:
                case_passed = False
                actual_tier = candidates[0].primary_similarity_tier.value if candidates else "NO_CANDIDATES"
                failure_reasons.append(f"Tier mismatch: expected {expected_tier}, got {actual_tier}")

        # 3. Monograph ID match
        if expected_monograph and candidates:
            top_mono = candidates[0].monograph_id
            if top_mono != expected_monograph:
                case_passed = False
                failure_reasons.append(f"Monograph mismatch: expected {expected_monograph}, got {top_mono}")

        # 4. Overlap score check
        if expected_overlap is not None and candidates:
            actual_overlap = candidates[0].ingredient_overlap.overlap_score
            if abs(actual_overlap - expected_overlap) > 0.05:
                case_passed = False
                failure_reasons.append(f"Overlap score mismatch: expected {expected_overlap}, got {actual_overlap}")

        # 5. Ambiguity warning check
        if requires_ambiguity is not None:
            total_ambiguity_evaluated += 1
            has_ambiguity = len(ambiguity_warnings) > 0
            if has_ambiguity == requires_ambiguity:
                correct_ambiguity_count += 1
            else:
                case_passed = False
                failure_reasons.append(f"Ambiguity warning mismatch: expected {requires_ambiguity}, got {has_ambiguity}")

        # 6. Citation provenance
        if candidates:
            for cand in candidates:
                total_citations_emitted += 1
                if cand.citation and cand.citation.verification_status == "VERIFIED" and cand.citation.reference_page > 0:
                    verified_citations_count += 1
                else:
                    case_passed = False
                    failure_reasons.append(f"Unverified citation in candidate {cand.monograph_id}")

        if case_passed:
            passed_queries += 1
            status_symbol = "[PASS]"
        else:
            status_symbol = "[FAIL]"

        print(f"{status_symbol} {case_id} ({category}): {description[:65]}")
        if not case_passed:
            for reason in failure_reasons:
                print(f"       -> Reason: {reason}")

        eval_results.append({
            "case_id": case_id,
            "category": category,
            "description": description,
            "passed": case_passed,
            "actual_status": actual_status,
            "expected_status": expected_status,
            "top_candidate": candidates[0].monograph_id if candidates else None,
            "primary_tier": candidates[0].primary_similarity_tier.value if candidates else None,
            "overlap_score": candidates[0].ingredient_overlap.overlap_score if candidates else None,
            "ambiguity_count": len(ambiguity_warnings),
            "failure_reasons": failure_reasons,
        })

    # Summary metrics
    pass_rate = (passed_queries / total_queries) * 100 if total_queries else 0
    status_acc = (correct_status_count / total_status_evaluated) * 100 if total_status_evaluated else 0
    tier_acc = (correct_tier_count / total_tier_evaluated) * 100 if total_tier_evaluated else 0
    ambiguity_acc = (correct_ambiguity_count / total_ambiguity_evaluated) * 100 if total_ambiguity_evaluated else 0
    citation_prov = (verified_citations_count / total_citations_emitted) * 100 if total_citations_emitted else 100.0

    print(f"\n================================================================================")
    print(f"EVALUATION SUMMARY: Task 4.4 Prior-Art Evidentiary Matcher")
    print(f"================================================================================")
    print(f"Total Test Cases Evaluated : {total_queries}")
    print(f"Passed Test Cases          : {passed_queries} / {total_queries} ({pass_rate:.1f}%)")
    print(f"Status / Abstention Accuracy: {status_acc:.1f}% ({correct_status_count}/{total_status_evaluated})")
    print(f"Tier Classification Accuracy: {tier_acc:.1f}% ({correct_tier_count}/{total_tier_evaluated})")
    print(f"Ambiguity Detection Accuracy: {ambiguity_acc:.1f}% ({correct_ambiguity_count}/{total_ambiguity_evaluated})")
    print(f"Citation Provenance Rate   : {citation_prov:.1f}% ({verified_citations_count}/{total_citations_emitted})")
    print(f"================================================================================\n")

    summary_payload = {
        "benchmark_version": "1.0.0",
        "workstream": "Workstream C: Prior-Art Evidentiary Matcher",
        "total_queries": total_queries,
        "passed_queries": passed_queries,
        "pass_rate_pct": pass_rate,
        "status_accuracy_pct": status_acc,
        "tier_accuracy_pct": tier_acc,
        "ambiguity_accuracy_pct": ambiguity_acc,
        "citation_provenance_pct": citation_prov,
        "detailed_results": eval_results,
    }

    with open(results_output_path, "w", encoding="utf-8") as f:
        json.dump(summary_payload, f, indent=2, ensure_ascii=False)

    print(f"Results written to: {results_output_path}\n")

    return 0 if passed_queries == total_queries else 1


if __name__ == "__main__":
    sys.exit(run_evaluation())

