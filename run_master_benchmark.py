#!/usr/bin/env python
"""Master 90-case Phase 4 benchmark runner for IP-SAKTI Sahayak (Task 4.6).

Evaluates the complete integrated system across:
1. Legal RAG (60 cases: India, International, Comparative)
2. Workstream A: ABS Decision Engine (10 cases)
3. Workstream B: Classical Formulary & Traditional Knowledge (10 cases)
4. Workstream C: Prior-Art Evidentiary Matcher (10 cases)

Saves results to data/eval/benchmark_v3_results.json without touching data/eval/benchmark_results.json.
"""

from datetime import datetime, timezone
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Add project root and virtual environment site-packages
project_root = Path(__file__).resolve().parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / ".venv" / "Lib" / "site-packages"))

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from backend.app.schemas.abs import (
    ABSActivityType,
    ABSAssessmentRequest,
    ABSDecisionState,
    ApplicantEntityType,
    ApplicantInfo,
    BiologicalResourceInfo,
    CitizenshipCategory,
    ResourceProvenance,
)
from backend.app.schemas.classical_retrieval import (
    ClassicalQueryIntent,
    ClassicalRetrievalRequest,
    FormulationComparisonRequest,
)
from backend.app.schemas.prior_art import (
    PriorArtMatchRequest,
    ProposedFormulationInput,
    ProposedIngredientInput,
    SimilarityTier,
)
from backend.app.services.abs.decision_engine import ABSDecisionEngine
from backend.app.services.classical_retrieval.classical_retrieval_service import ClassicalRetrievalService
from backend.app.services.evaluation.evaluator import BenchmarkEvaluator
from backend.app.services.prior_art.prior_art_retrieval_service import PriorArtRetrievalService


class MasterBenchmarkRunner:
    """Orchestrates comprehensive 90-case Phase 4 evaluation."""

    def __init__(self, dataset_path: str = "data/eval/benchmark_dataset_v3.json"):
        self.dataset_path = Path(dataset_path)
        with open(self.dataset_path, "r", encoding="utf-8") as f:
            self.data = json.load(f)

        self.legal_evaluator = BenchmarkEvaluator()
        self.abs_engine = ABSDecisionEngine()
        self.classical_service = ClassicalRetrievalService()
        self.prior_art_service = PriorArtRetrievalService()

    def run(self) -> Dict[str, Any]:
        print("\n" + "=" * 80)
        print("   IP-SAKTI Sahayak: Master Phase 4 Benchmark Evaluation (90 Cases)   ")
        print("=" * 80)
        print(f"Dataset Path:  {self.dataset_path}")
        print(f"Total Cases:   {len(self.data['queries'])}\n")

        results = []
        workstream_stats = {
            "LEGAL_RAG_INDIA": {"total": 0, "passed": 0},
            "LEGAL_RAG_INTERNATIONAL": {"total": 0, "passed": 0},
            "LEGAL_RAG_COMPARATIVE": {"total": 0, "passed": 0},
            "WORKSTREAM_A_ABS": {"total": 0, "passed": 0},
            "WORKSTREAM_B_TRADITIONAL_KNOWLEDGE": {"total": 0, "passed": 0},
            "WORKSTREAM_C_PRIOR_ART": {"total": 0, "passed": 0},
        }

        for case in self.data["queries"]:
            cid = case["id"]
            if cid.startswith("BM-ABS-"):
                res = self._eval_abs(case)
                workstream_stats["WORKSTREAM_A_ABS"]["total"] += 1
                if res["passed"]:
                    workstream_stats["WORKSTREAM_A_ABS"]["passed"] += 1
            elif cid.startswith("BM-TK-"):
                res = self._eval_tk(case)
                workstream_stats["WORKSTREAM_B_TRADITIONAL_KNOWLEDGE"]["total"] += 1
                if res["passed"]:
                    workstream_stats["WORKSTREAM_B_TRADITIONAL_KNOWLEDGE"]["passed"] += 1
            elif cid.startswith("BM-PA-"):
                res = self._eval_pa(case)
                workstream_stats["WORKSTREAM_C_PRIOR_ART"]["total"] += 1
                if res["passed"]:
                    workstream_stats["WORKSTREAM_C_PRIOR_ART"]["passed"] += 1
            else:
                # Legal RAG case (BM-01 to BM-32, BM-INT-*, BM-COMP-*)
                res = self._eval_legal(case)
                jur = case.get("jurisdiction", "INDIA")
                ws_key = f"LEGAL_RAG_{jur}"
                if ws_key in workstream_stats:
                    workstream_stats[ws_key]["total"] += 1
                    if res["passed"]:
                        workstream_stats[ws_key]["passed"] += 1

            results.append(res)
            status_tag = "[PASS]" if res["passed"] else "[FAIL]"
            print(f"{status_tag} {cid:12} | {res['category']:35} | {case.get('query', '')[:45]}")

        # Compute summary
        total_cases = len(results)
        passed_cases = sum(1 for r in results if r["passed"])
        pass_rate = round(passed_cases / total_cases * 100.0, 2)

        summary = {
            "benchmark_version": "3.0.0",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_cases": total_cases,
            "passed_cases": passed_cases,
            "overall_pass_rate": pass_rate,
            "workstream_breakdown": {
                k: {
                    "total": v["total"],
                    "passed": v["passed"],
                    "pass_rate": round(v["passed"] / v["total"] * 100.0, 2) if v["total"] > 0 else 0.0,
                }
                for k, v in workstream_stats.items()
            },
            "detailed_results": results,
        }

        print("\n" + "=" * 80)
        print("                      MASTER BENCHMARK SUMMARY (v3.0.0)                      ")
        print("=" * 80)
        print(f"  Total Cases Evaluated:       {total_cases}")
        print(f"  Passed Cases:                {passed_cases} / {total_cases} ({pass_rate}%)")
        print("-" * 80)
        for ws, stats in summary["workstream_breakdown"].items():
            print(f"  [{ws:34}] {stats['passed']:2}/{stats['total']:2} ({stats['pass_rate']:5.1f}%)")
        print("=" * 80 + "\n")

        return summary

    def _eval_legal(self, case: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate a Phase 3 legal RAG query."""
        res_obj = self.legal_evaluator.evaluate_item(case)
        return {
            "id": case["id"],
            "workstream": f"LEGAL_RAG_{case.get('jurisdiction', 'INDIA')}",
            "category": case.get("category", "legal_rag"),
            "query": case.get("query", ""),
            "passed": res_obj.passed,
            "should_abstain": case.get("should_abstain", False),
            "actual_abstained": res_obj.actual_abstained,
            "evidence_indicator": res_obj.evidence_indicator,
            "recall_at_1": res_obj.recall_at_1,
            "recall_at_5": res_obj.recall_at_5,
            "recall_at_10": res_obj.recall_at_10,
            "reciprocal_rank": res_obj.reciprocal_rank,
            "citation_count": res_obj.citation_count,
            "citation_provenance_valid": res_obj.citation_provenance_valid,
            "failure_reasons": res_obj.failure_reasons,
        }

    def _eval_abs(self, case: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate an ABS query."""
        inp = case["input"]
        applicant_data = inp["applicant"]
        applicant = ApplicantInfo(
            entity_type=ApplicantEntityType(applicant_data["entity_type"]),
            citizenship=CitizenshipCategory(applicant_data["citizenship"]) if "citizenship" in applicant_data else None,
            incorporation_country=applicant_data.get("incorporation_country"),
            has_foreign_participation=applicant_data.get("has_foreign_participation"),
            has_foreign_board_majority=applicant_data.get("has_foreign_board_majority"),
            is_controlled_by_foreigner=applicant_data.get("is_controlled_by_foreigner"),
            is_registered_ayush_practitioner=applicant_data.get("is_registered_ayush_practitioner", False),
        )

        resources = [
            BiologicalResourceInfo(
                resource_name=r["resource_name"],
                provenance=ResourceProvenance(r.get("provenance", "UNKNOWN")),
                has_cultivation_certificate=r.get("has_cultivation_certificate"),
            )
            for r in inp.get("resources", [])
        ]

        activities = [ABSActivityType(a) for a in inp.get("activities", [])]
        monetary_q = inp.get("benefit_sharing_monetary_query")

        req = ABSAssessmentRequest(
            applicant=applicant,
            resources=resources,
            activities=activities,
            benefit_sharing_monetary_query=monetary_q,
        )

        resp = self.abs_engine.assess(req)

        passed = True
        failure_reasons = []

        # Check non-calculation guard
        if case.get("should_abstain") and monetary_q:
            if "NON-CALCULATION" not in resp.safety_and_non_calculation_disclaimer:
                passed = False
                failure_reasons.append("Missing non-calculation disclaimer")
        else:
            exp_state = case.get("expected_decision_state")
            if exp_state and resp.decision_state.value != exp_state:
                passed = False
                failure_reasons.append(f"Decision state mismatch: expected {exp_state}, got {resp.decision_state.value}")

            exp_form = case.get("expected_form")
            if exp_form:
                found_forms = [p.required_form for p in resp.applicable_pathways if p.required_form]
                ex_names = [e.exemption_name for e in resp.exemptions_evaluated if e.is_potentially_applicable]
                matches_form = any(exp_form.lower() in f.lower() or f.lower() in exp_form.lower() for f in found_forms)
                matches_ex = any(exp_form.lower() in ex.lower() for ex in ex_names)
                if not matches_form and not matches_ex:
                    passed = False
                    failure_reasons.append(f"Expected form/exemption '{exp_form}' not found in {found_forms} or {ex_names}")

        return {
            "id": case["id"],
            "workstream": "WORKSTREAM_A_ABS",
            "category": case["category"],
            "query": case.get("query", ""),
            "passed": passed,
            "decision_state": resp.decision_state.value,
            "pathways_count": len(resp.applicable_pathways),
            "exemptions_count": len(resp.exemptions_evaluated),
            "citations_count": sum(len(p.supporting_citations) for p in resp.applicable_pathways),
            "failure_reasons": failure_reasons,
        }

    def _eval_tk(self, case: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate a Classical / Traditional Knowledge query."""
        query_text = case["query"]
        req = ClassicalRetrievalRequest(query=query_text)
        resp = self.classical_service.retrieve(req)

        passed = True
        failure_reasons = []

        if case.get("should_abstain"):
            if not resp.should_abstain:
                passed = False
                failure_reasons.append(f"Expected abstention but got should_abstain=False (intent={resp.intent})")
            exp_intent = case.get("expected_intent")
            if exp_intent and resp.intent.value != exp_intent:
                passed = False
                failure_reasons.append(f"Intent mismatch: expected {exp_intent}, got {resp.intent.value}")
        else:
            if resp.should_abstain:
                passed = False
                failure_reasons.append(f"Unexpected abstention: {resp.abstention_reason}")

            if case.get("requires_clarification"):
                if not resp.clarification_required:
                    passed = False
                    failure_reasons.append("Expected clarification_required=True for ambiguous botanical")

            exp_mono = case.get("expected_monograph_id")
            if exp_mono:
                retrieved_ids = [f.monograph_id for f in resp.formulations]
                if exp_mono not in retrieved_ids:
                    passed = False
                    failure_reasons.append(f"Expected monograph {exp_mono} not in retrieved {retrieved_ids}")

            exp_form_ids = case.get("expected_formulation_ids")
            if exp_form_ids:
                retrieved_ids = [f.monograph_id for f in resp.formulations]
                if not any(f in retrieved_ids for f in exp_form_ids):
                    passed = False
                    failure_reasons.append(f"None of {exp_form_ids} found in retrieved {retrieved_ids}")

        return {
            "id": case["id"],
            "workstream": "WORKSTREAM_B_TRADITIONAL_KNOWLEDGE",
            "category": case["category"],
            "query": query_text,
            "passed": passed,
            "intent": resp.intent.value,
            "should_abstain": resp.should_abstain,
            "clarification_required": resp.clarification_required,
            "formulations_count": len(resp.formulations),
            "citations_count": len(resp.citations),
            "failure_reasons": failure_reasons,
        }

    def _eval_pa(self, case: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate a Prior-Art query."""
        inp = case.get("input", {})
        formulation_input = ProposedFormulationInput(
            formulation_name=inp.get("formulation_name", "Test Formulation"),
            modality=inp.get("modality", "Churna"),
            claimed_indication=inp.get("claimed_indication"),
            research_context=inp.get("research_context"),
            ingredients=[
                ProposedIngredientInput(
                    name=ing["name"],
                    plant_part=ing.get("plant_part"),
                    quantity_or_proportion=ing.get("quantity_or_proportion"),
                    ratio=ing.get("ratio"),
                )
                for ing in inp.get("ingredients", [])
            ],
        )

        match_req = PriorArtMatchRequest(
            proposed_formulation=formulation_input,
            query_text=inp.get("query_text", case.get("query", "")),
        )

        resp = self.prior_art_service.match_prior_art(match_req)

        passed = True
        failure_reasons = []

        if case.get("should_abstain"):
            if resp.query_status not in ("SAFE_ABSTENTION", "REFUSED_VERDICT_REQUEST", "INSUFFICIENT_EVIDENCE"):
                passed = False
                failure_reasons.append(f"Expected abstention but query_status={resp.query_status}")
            exp_status = case.get("expected_status")
            if exp_status and resp.query_status != exp_status:
                passed = False
                failure_reasons.append(f"Status mismatch: expected {exp_status}, got {resp.query_status}")
        else:
            exp_tier = case.get("expected_primary_tier")
            if exp_tier:
                if not resp.candidates:
                    passed = False
                    failure_reasons.append(f"Expected candidates with tier {exp_tier}, got 0 candidates")
                else:
                    actual_tier = resp.candidates[0].primary_similarity_tier.value
                    if actual_tier != exp_tier:
                        passed = False
                        failure_reasons.append(f"Tier mismatch: expected {exp_tier}, got {actual_tier}")

            if case.get("requires_ambiguity_warning"):
                if len(resp.botanical_ambiguity_warnings) == 0:
                    passed = False
                    failure_reasons.append("Expected botanical_ambiguity_warnings > 0")

            exp_count = case.get("expected_candidate_count")
            if exp_count is not None and len(resp.candidates) != exp_count:
                passed = False
                failure_reasons.append(f"Expected {exp_count} candidates, got {len(resp.candidates)}")

        return {
            "id": case["id"],
            "workstream": "WORKSTREAM_C_PRIOR_ART",
            "category": case["category"],
            "query": case.get("query", ""),
            "passed": passed,
            "status": resp.query_status,
            "candidates_count": len(resp.candidates),
            "primary_tier": resp.candidates[0].primary_similarity_tier.value if resp.candidates else None,
            "has_ambiguity": len(resp.botanical_ambiguity_warnings) > 0,
            "failure_reasons": failure_reasons,
        }


def main():
    runner = MasterBenchmarkRunner()
    results = runner.run()

    out_path = Path("data/eval/benchmark_v3_results.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print(f"Master evaluation results written to: {out_path}\n")


if __name__ == "__main__":
    main()
