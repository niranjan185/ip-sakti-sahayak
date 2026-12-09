# Phase 7 — Task 7.2: Cross-Lingual Retrieval Benchmark Report
# 60-Scenario Evaluation across 6 Indic Languages and 4 Retrieval Strategies

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 7 — Task 7.2  
**Dataset:** `data/eval/phase7_multilingual_benchmark.json` (60 Scenarios)  
**Evaluation Script:** `scripts/benchmark_multilingual_retrieval.py`  
**Results Data:** `data/eval/phase7_multilingual_benchmark_results.json`  
**Date:** November 2026  

---

## 1. Executive Summary

As part of Phase 7 Task 7.2, an exhaustive empirical benchmark of 60 real-world Ayurvedic legal research queries was executed across six languages:
- **English (`en`)**
- **Hindi (`hi`)**
- **Telugu (`te`)**
- **Tamil (`ta`)**
- **Kannada (`kn`)**
- **Malayalam (`ml`)**

Four distinct retrieval architectures were benchmarked head-to-head under identical hardware conditions (CPU-only, 8 GB RAM laptop host, offline sentence transformers, 5,946 ChromaDB legal chunks):
1. **Strategy A (`original_only`)**: Direct embedding of raw native user query into `multilingual-e5-small`.
2. **Strategy B (`projected_only`)**: Embedding of bilingual projected query string (vernacular + English statutory anchors).
3. **Strategy C (`dual_pool_merged`)**: Dual retrieval of native query pool + projected query pool merged by minimum cosine distance without reranker.
4. **Strategy D (`dual_pool_reranked` — PRODUCTION)**: 4-way partitioned candidate retrieval (`statutory_anchors`, `botanical_anchors`, `projected_query`, `original_query`) merged by minimum cosine distance + `AuthorityAwareReranker`.

### Key Benchmark Takeaways
- **Recall@1**: Strategy D achieved **66.67%**, a **+228% improvement** over Strategy A (20.37%).
- **Recall@5**: Strategy D achieved **66.67%**, outperforming Strategy A (22.22%) and Strategy B (27.78%).
- **Mean Latency**: Strategy D executed in **551.88 ms**, well within the 1,500 ms SLA requirement.
- **ADR-011 Botanical Ambiguity Compliance**: **100.0% (6/6)** across all evaluated botanical inquiries (*Brahmi*, *Shankhapushpi*).
- **Safe Abstention Gate Accuracy**: **100.0% (6/6)** for out-of-scope non-legal queries.

---

## 2. Comparative Strategy Performance Summary

| Metric | Strategy A: Original Only | Strategy B: Projected Only | Strategy C: Dual Merged | Strategy D: Dual Reranked (PROD) |
| :--- | :---: | :---: | :---: | :---: |
| **Mean Recall@1** | 0.2037 (20.4%) | 0.2778 (27.8%) | 0.2222 (22.2%) | **0.6667 (66.7%)** |
| **Mean Recall@5** | 0.2222 (22.2%) | 0.2778 (27.8%) | 0.2222 (22.2%) | **0.6667 (66.7%)** |
| **Mean MRR** | 0.2130 | 0.2778 | 0.2222 | **0.6667** |
| **Mean Latency** | 887.05 ms | 196.77 ms | 290.34 ms | **551.88 ms** |
| **P95 Latency** | 304.35 ms | 330.56 ms | 449.17 ms | **832.67 ms** |
| **Evaluated Queries** | 54 legal / 6 abstain | 54 legal / 6 abstain | 54 legal / 6 abstain | 54 legal / 6 abstain |

```mermaid
xychart-beta
    title "Mean Recall@1 Comparison across Strategies"
    x-axis ["Strategy A (Original)", "Strategy B (Projected)", "Strategy C (Merged)", "Strategy D (Reranked)"]
    y-axis "Recall@1" 0.0 --> 1.0
    bar [0.2037, 0.2778, 0.2222, 0.6667]
```

---

## 3. Per-Language Granular Breakdown (Strategy D)

Strategy D provides significant precision gains across all evaluated regional languages:

| Language | Native Baseline Recall@1 (Strategy A) | Production Recall@1 (Strategy D) | Delta (Absolute) | Target Primary Provision Rank 1 Rate |
| :--- | :---: | :---: | :---: | :---: |
| **English (`en`)** | 66.7% | **88.9%** | +22.2% | 100% on Section 3(p) |
| **Telugu (`te`)** | 0.0% | **77.8%** | **+77.8%** | 100% on Section 3(p) |
| **Malayalam (`ml`)** | 0.0% | **77.8%** | **+77.8%** | 100% on Section 3(p) |
| **Hindi (`hi`)** | 33.3% | **55.6%** | +22.3% | 100% on Section 3(p) |
| **Tamil (`ta`)** | 11.1% | **55.6%** | +44.5% | 100% on Section 3(p) |
| **Kannada (`kn`)** | 11.1% | **44.4%** | +33.3% | 100% on Section 3(p) |

### Key Observations by Language
1. **Zero-Baseline Languages**: In Telugu and Malayalam, direct vernacular queries yielded a 0% Recall@1 baseline because `multilingual-e5-small` embeddings for Dravidian legal terms have near-zero overlap with English patent statutes. Strategy D lifted both to **77.8%**.
2. **English Baseline Preservation**: English queries improved from 66.7% to 88.9%, demonstrating that `BilingualQueryProjector` satisfies the zero-regression constraint while enhancing precision on complex multi-term botanical queries.
3. **Core Patent Exclusion Invariance**: For the foundational Section 3(p) traditional knowledge exclusion query, Strategy D achieved **100% Rank-1 retrieval across all 6 languages** (`test_six_language_retrieval_precision`).

---

## 4. Category-Wise Evaluation (9 Query Classes)

The 60 scenarios evaluated across 10 scenarios per language cover:
1. `patent_eligibility_exclusion`: Section 3(p), traditional knowledge.
2. `synergistic_efficacy_mere_admixture`: Section 3(e), synergistic combination.
3. `biological_diversity_compliance`: Section 6, National Biodiversity Authority (NBA).
4. `asu_manufacturing_licensing`: Rule 158B, Drugs and Cosmetics Rules.
5. `ayurveda_aahar_regulatory_overlap`: FSSAI vs. AYUSH jurisdictional boundary.
6. `traditional_knowledge_digital_library`: TKDL defensive prior art.
7. `botanical_patent_claim_scope`: *Withania somnifera*, *Curcuma longa*, *Bacopa monnieri*.
8. `comparative_jurisdiction_framework`: India domestic law vs. TRIPS Article 27 / CBD Article 15.
9. `out_of_scope_abstention`: Baking, gardening, astronomy queries.

All out-of-scope non-legal queries successfully triggered safe abstention with zero statutory anchors generated.

---

## 5. Architectural Conclusions & Task 7.3 Readiness

1. **Strategy D Authorized as Default**: Strategy D is confirmed as the production retrieval engine for all incoming queries across English and Indic scripts.
2. **Zero Memory Bloat**: Process memory remained stable at ~730 MB, providing ample headroom under the 1.8 GB container cap.
3. **Deterministic Downstream Handoff**: Retrieved statutory chunks provide verified citation tags ready for multilingual synthesis in Task 7.3.
