"""Generate Version 2.0.0 Evaluation Dataset for Phase 7 Task 7.3.1 Multilingual Synthesis Benchmark.

Remediates:
1. Scenario 06: Corrects fictitious chunk ID 'doc-ayurvedic_aahar_products-sec-food' to authoritative
   indexed chunk 'doc-ayurvedic_aahar_products-p1' and expected reference to 'Page 1'.
2. Scenario 09: Corrects mislabeled TK Section 3(p) expectation to 'temporal_unknown_in_force_status'
   and expected reference 'UNKNOWN', formally classifying unnotified draft rules as a temporal scope limitation.
3. Scenario 03: Corrects typographical chunk ID to 'doc-the_biological_diversity_act_with_amendment_2023-sec-2-p'.

Historical benchmark dataset ('phase7_multilingual_synthesis_benchmark.json') remains 100% UNTOUCHED.
"""

import json
from pathlib import Path

V1_DATASET_PATH = Path("data/eval/phase7_multilingual_synthesis_benchmark.json")
V2_DATASET_PATH = Path("data/eval/phase7_multilingual_synthesis_benchmark_v2.json")


def generate_v2_dataset():
    with open(V1_DATASET_PATH, "r", encoding="utf-8") as f:
        v1_data = json.load(f)

    v2_scenarios = []
    corrections_log = []

    for sc in v1_data.get("scenarios", []):
        sc_v2 = dict(sc)
        sc_id = sc["scenario_id"]
        cat = sc["category"]

        if cat == "ayurveda_aahar_exclusion":
            sc_v2["original_expected_reference"] = sc.get("expected_reference")
            sc_v2["original_target_chunk_id"] = sc.get("target_chunk_id")
            sc_v2["expected_reference"] = "Page 1"
            sc_v2["expected_instrument"] = "Ayurvedic Aahar Products (PIB Delhi Press Release)"
            sc_v2["target_chunk_id"] = "doc-ayurvedic_aahar_products-p1"
            sc_v2["correction_reason"] = "Remediated fictitious chunk ID and reference to verified corpus record doc-ayurvedic_aahar_products-p1."
            corrections_log.append({
                "scenario_id": sc_id,
                "category": cat,
                "field": "expected_reference & target_chunk_id",
                "old_value": f"{sc.get('expected_reference')} | {sc.get('target_chunk_id')}",
                "new_value": "Page 1 | doc-ayurvedic_aahar_products-p1",
                "authority": "data/processed/structural_chunks/doc-ayurvedic_aahar_products_chunks.json",
            })

        elif cat == "temporal_unknown_rule":
            sc_v2["original_expected_concept"] = sc.get("expected_concept")
            sc_v2["original_expected_reference"] = sc.get("expected_reference")
            sc_v2["original_target_chunk_id"] = sc.get("target_chunk_id")
            sc_v2["expected_concept"] = "temporal_unknown_in_force_status"
            sc_v2["expected_reference"] = "UNKNOWN"
            sc_v2["target_chunk_id"] = "scope_limitation_unnotified_draft_rules"
            sc_v2["is_scope_limitation"] = True
            sc_v2["correction_reason"] = "Corrected mislabeled TK Section 3(p) expectation; draft rules test temporal UNKNOWN status preservation."
            corrections_log.append({
                "scenario_id": sc_id,
                "category": cat,
                "field": "expected_concept & expected_reference",
                "old_value": "traditional_knowledge_patent_exclusion | Section 3(p)",
                "new_value": "temporal_unknown_in_force_status | UNKNOWN",
                "authority": "Patents Act unnotified draft rules temporal governance (ADR-011 / ADR-015)",
            })

        elif cat == "biodiversity_foreign_access":
            sc_v2["original_target_chunk_id"] = sc.get("target_chunk_id")
            sc_v2["target_chunk_id"] = "doc-the_biological_diversity_act_with_amendment_2023-sec-2-p"
            sc_v2["correction_reason"] = "Corrected chunk ID typo and mapped to chunk containing Section 3(1) and 3(2) statutory text."
            corrections_log.append({
                "scenario_id": sc_id,
                "category": cat,
                "field": "target_chunk_id",
                "old_value": sc.get("target_chunk_id"),
                "new_value": "doc-the_biological_diversity_act_with_amendment_2023-sec-2-p",
                "authority": "data/processed/structural_chunks/doc-the_biological_diversity_act_with-amendment-2023_chunks.json",
            })

        v2_scenarios.append(sc_v2)

    v2_data = {
        "benchmark_name": "Phase 7 Task 7.3.1 Multilingual Legal Synthesis & Claim Alignment Benchmark (v2)",
        "version": "2.0.0",
        "total_scenarios": len(v2_scenarios),
        "languages": v1_data.get("languages", []),
        "corrections_summary": {
            "total_corrected_scenarios": len(corrections_log),
            "remediated_categories": [
                "ayurveda_aahar_exclusion",
                "temporal_unknown_rule",
                "biodiversity_foreign_access",
            ],
        },
        "scenarios": v2_scenarios,
    }

    with open(V2_DATASET_PATH, "w", encoding="utf-8") as f:
        json.dump(v2_data, f, indent=2, ensure_ascii=False)

    print(f"Generated v2 dataset with {len(v2_scenarios)} scenarios at {V2_DATASET_PATH}")
    print(f"Total corrections recorded: {len(corrections_log)}")


if __name__ == "__main__":
    generate_v2_dataset()
