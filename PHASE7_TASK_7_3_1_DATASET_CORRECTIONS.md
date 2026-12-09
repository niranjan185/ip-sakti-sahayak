# Phase 7 — Task 7.3.1: Benchmark Dataset Corrections Log
# Multilingual Synthesis & Claim Alignment Benchmark (v2.0.0)

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 7 — Task 7.3.1  
**Original Dataset:** `data/eval/phase7_multilingual_synthesis_benchmark.json` (Version 1.0.0 — UNTOUCHED)  
**Corrected Dataset:** `data/eval/phase7_multilingual_synthesis_benchmark_v2.json` (Version 2.0.0)  
**Date:** November 22, 2026  

---

## 1. Executive Summary & Governance Compliance

In accordance with strict architectural governance guidelines:
1. **Historical Immutability**: The original evaluation dataset (`phase7_multilingual_synthesis_benchmark.json`) and its benchmark run results (`phase7_multilingual_synthesis_benchmark_results.json`) have been preserved 100% untouched.
2. **Traceability**: Every dataset modification is recorded with scenario ID, language, previous label, corrected label, verified corpus authority, and legal rationale.
3. **No Metric Manipulation**: Labels were corrected solely to align with ground-truth facts verified in the indexed corpus, not to artificially inflate evaluation scores.

---

## 2. Corrected Scenarios Summary Table

| Scenario ID | Lang | Category | Field Modified | Original Label (v1.0.0) | Corrected Label (v2.0.0) | Authoritative Corpus Record | Correction Rationale |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| **SYN-EN-06** | `en` | Ayurveda Aahar Exclusion | Reference & Chunk ID | `Ayurveda Aahara Regulations, 2022` \| `doc-ayurvedic_aahar_products-sec-food` | `Page 1` \| `doc-ayurvedic_aahar_products-p1` | `doc-ayurvedic_aahar_products_chunks.json` | Fictitious chunk ID replaced with verified indexed record containing Section A exclusion text. |
| **SYN-HI-06** | `hi` | Ayurveda Aahar Exclusion | Reference & Chunk ID | `Ayurveda Aahara Regulations, 2022` \| `doc-ayurvedic_aahar_products-sec-food` | `Page 1` \| `doc-ayurvedic_aahar_products-p1` | `doc-ayurvedic_aahar_products_chunks.json` | Fictitious chunk ID replaced with verified indexed record containing Section A exclusion text. |
| **SYN-TE-06** | `te` | Ayurveda Aahar Exclusion | Reference & Chunk ID | `Ayurveda Aahara Regulations, 2022` \| `doc-ayurvedic_aahar_products-sec-food` | `Page 1` \| `doc-ayurvedic_aahar_products-p1` | `doc-ayurvedic_aahar_products_chunks.json` | Fictitious chunk ID replaced with verified indexed record containing Section A exclusion text. |
| **SYN-TA-06** | `ta` | Ayurveda Aahar Exclusion | Reference & Chunk ID | `Ayurveda Aahara Regulations, 2022` \| `doc-ayurvedic_aahar_products-sec-food` | `Page 1` \| `doc-ayurvedic_aahar_products-p1` | `doc-ayurvedic_aahar_products_chunks.json` | Fictitious chunk ID replaced with verified indexed record containing Section A exclusion text. |
| **SYN-KN-06** | `kn` | Ayurveda Aahar Exclusion | Reference & Chunk ID | `Ayurveda Aahara Regulations, 2022` \| `doc-ayurvedic_aahar_products-sec-food` | `Page 1` \| `doc-ayurvedic_aahar_products-p1` | `doc-ayurvedic_aahar_products_chunks.json` | Fictitious chunk ID replaced with verified indexed record containing Section A exclusion text. |
| **SYN-ML-06** | `ml` | Ayurveda Aahar Exclusion | Reference & Chunk ID | `Ayurveda Aahara Regulations, 2022` \| `doc-ayurvedic_aahar_products-sec-food` | `Page 1` \| `doc-ayurvedic_aahar_products-p1` | `doc-ayurvedic_aahar_products_chunks.json` | Fictitious chunk ID replaced with verified indexed record containing Section A exclusion text. |
| **SYN-EN-09** | `en` | Temporal UNKNOWN Rule | Concept & Reference | `traditional_knowledge_patent_exclusion` \| `Section 3(p)` | `temporal_unknown_in_force_status` \| `UNKNOWN` | Patents Act Gazette Records & Temporal Invariants | Unnotified draft amendment rules test temporal uncertainty; mislabeled TK Section 3(p) expectation corrected. |
| **SYN-HI-09** | `hi` | Temporal UNKNOWN Rule | Concept & Reference | `traditional_knowledge_patent_exclusion` \| `Section 3(p)` | `temporal_unknown_in_force_status` \| `UNKNOWN` | Patents Act Gazette Records & Temporal Invariants | Unnotified draft amendment rules test temporal uncertainty; mislabeled TK Section 3(p) expectation corrected. |
| **SYN-TE-09** | `te` | Temporal UNKNOWN Rule | Concept & Reference | `traditional_knowledge_patent_exclusion` \| `Section 3(p)` | `temporal_unknown_in_force_status` \| `UNKNOWN` | Patents Act Gazette Records & Temporal Invariants | Unnotified draft amendment rules test temporal uncertainty; mislabeled TK Section 3(p) expectation corrected. |
| **SYN-TA-09** | `ta` | Temporal UNKNOWN Rule | Concept & Reference | `traditional_knowledge_patent_exclusion` \| `Section 3(p)` | `temporal_unknown_in_force_status` \| `UNKNOWN` | Patents Act Gazette Records & Temporal Invariants | Unnotified draft amendment rules test temporal uncertainty; mislabeled TK Section 3(p) expectation corrected. |
| **SYN-KN-09** | `kn` | Temporal UNKNOWN Rule | Concept & Reference | `traditional_knowledge_patent_exclusion` \| `Section 3(p)` | `temporal_unknown_in_force_status` \| `UNKNOWN` | Patents Act Gazette Records & Temporal Invariants | Unnotified draft amendment rules test temporal uncertainty; mislabeled TK Section 3(p) expectation corrected. |
| **SYN-ML-09** | `ml` | Temporal UNKNOWN Rule | Concept & Reference | `traditional_knowledge_patent_exclusion` \| `Section 3(p)` | `temporal_unknown_in_force_status` \| `UNKNOWN` | Patents Act Gazette Records & Temporal Invariants | Unnotified draft amendment rules test temporal uncertainty; mislabeled TK Section 3(p) expectation corrected. |
| **SYN-EN-03** | `en` | BDA Foreign Access | Target Chunk ID | `doc-the_biological_diversity_act_with-amendment-2023-sec-3-2` | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` | `doc-the_biological_diversity_act_with-amendment-2023_chunks.json` | Typo fixed (`-` to `_`); points to chunk containing Chapter II Section 3(1) and 3(2) statutory provisions. |
| **SYN-HI-03** | `hi` | BDA Foreign Access | Target Chunk ID | `doc-the_biological_diversity_act_with-amendment-2023-sec-3-2` | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` | `doc-the_biological_diversity_act_with-amendment-2023_chunks.json` | Typo fixed (`-` to `_`); points to chunk containing Chapter II Section 3(1) and 3(2) statutory provisions. |
| **SYN-TE-03** | `te` | BDA Foreign Access | Target Chunk ID | `doc-the_biological_diversity_act_with-amendment-2023-sec-3-2` | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` | `doc-the_biological_diversity_act_with-amendment-2023_chunks.json` | Typo fixed (`-` to `_`); points to chunk containing Chapter II Section 3(1) and 3(2) statutory provisions. |
| **SYN-TA-03** | `ta` | BDA Foreign Access | Target Chunk ID | `doc-the_biological_diversity_act_with-amendment-2023-sec-3-2` | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` | `doc-the_biological_diversity_act_with-amendment-2023_chunks.json` | Typo fixed (`-` to `_`); points to chunk containing Chapter II Section 3(1) and 3(2) statutory provisions. |
| **SYN-KN-03** | `kn` | BDA Foreign Access | Target Chunk ID | `doc-the_biological_diversity_act_with-amendment-2023-sec-3-2` | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` | `doc-the_biological_diversity_act_with-amendment-2023_chunks.json` | Typo fixed (`-` to `_`); points to chunk containing Chapter II Section 3(1) and 3(2) statutory provisions. |
| **SYN-ML-03** | `ml` | BDA Foreign Access | Target Chunk ID | `doc-the_biological_diversity_act_with-amendment-2023-sec-3-2` | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` | `doc-the_biological_diversity_act_with-amendment-2023_chunks.json` | Typo fixed (`-` to `_`); points to chunk containing Chapter II Section 3(1) and 3(2) statutory provisions. |

---

## 3. Detailed Audit Rationale

### 3.1 Scenario 06: Ayurveda Aahar Exclusion
- **Source Material Inspected**: `data/processed/structural_chunks/doc-ayurvedic_aahar_products_chunks.json`.
- **Finding**: The Food Safety and Standards (Ayurveda Aahara) Regulations, 2022 gazette text was ingested under document ID `doc-ayurvedic_aahar_products` via the official Ministry of Ayush / PIB Delhi publication. The chunker assigned structural chunk IDs `doc-ayurvedic_aahar_products-p1`, `-p2`, and `-p3`, with `section_ref = "Page 1"`, `"Page 2"`, `"Page 3"`.
- **Remediation**: `target_chunk_id` updated to `doc-ayurvedic_aahar_products-p1` and `expected_reference` updated to `Page 1`.

### 3.2 Scenario 09: Temporal UNKNOWN Rule
- **Source Material Inspected**: The Patents Act, 1970 and Gazette copies of Patents (Amendment) Rules, 2024.
- **Finding**: The inquiry specifically tests unnotified draft rules: *"What is the in-force effective date for unnotified draft amendment rules under the Patents Act?"*. The benchmark dataset generator erroneously assigned `Section 3(p)` (traditional knowledge patentability exclusion) as the expected reference and concept.
- **Remediation**: Classified formally as a temporal scope limitation testing safe disclosure of `UNKNOWN` temporal status without speculative guessing. `expected_concept` set to `temporal_unknown_in_force_status` and `expected_reference` set to `UNKNOWN`.

### 3.3 Scenario 03: Biological Diversity Act Foreign Access
- **Source Material Inspected**: `data/processed/structural_chunks/doc-the_biological_diversity_act_with-amendment-2023_chunks.json`.
- **Finding**: The chunk containing Section 3(1) and Section 3(2) ("Certain persons not to undertake Biodiversity related activities without approval of National Biodiversity Authority") is `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` (as Chapter II begins immediately following Section 2(p)). The original v1 dataset had a typographical error (`with-amendment` instead of `with_amendment`) and referenced `-sec-3-2` which contains State Rules text.
- **Remediation**: Corrected chunk ID to `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p`.
