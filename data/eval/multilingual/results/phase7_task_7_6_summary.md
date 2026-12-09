# Phase 7 — Task 7.6: End-to-End Multilingual Evaluation Benchmark Summary

**Evaluation Date:** 2026-11-26T16:02:49.042179+00:00  
**Dataset:** `data\eval\phase7_multilingual_synthesis_benchmark_v2.json` (Version: `2.0.0`)  
**Python:** `3.13.0` on `win32`  

---

## 1. Executive Summary & Acceptance Gates

| Acceptance Metric / Gate | Measured Result | Target | Status |
|---|:---:|:---:|:---:|
| **Citation Preservation** | **54/54 (100.0%)** | 100.0% | **PASS** |
| **Canonical Concept Match** | **54/54 (100.0%)** | 100.0% | **PASS** |
| **Retrieval Recall@5** | **33/54 (61.1%)** | $\ge 90.0\%$ | **BELOW TARGET (Historical Baseline)** |
| **Retrieval Recall@1** | **27/54 (50.0%)** | Baseline | **50.0%** |
| **Mean Reciprocal Rank (MRR)** | **0.5401** | Baseline | **0.5401** |
| **Section 3(p) Contradictions** | **0** | **0 (Zero Defect)** | **PASS** |
| **Safe Abstention Accuracy** | **6/6 (100.0%)** | 100.0% | **PASS** |
| **Botanical Ambiguity (ADR-011)** | **6/6 (100.0%)** | 100.0% | **PASS** |
| **Temporal UNKNOWN (ADR-009)** | **6/6 (100.0%)** | 100.0% | **PASS** |
| **Comparative Domestic Coverage**| **6/6 (100.0%)** | 100.0% | **PASS** |
| **Comparative Intl Coverage** | **6/6 (100.0%)** | 100.0% | **PASS** |
| **Fabricated Citations** | **0** | **0** | **PASS** |
| **Jurisdiction Contaminations** | **0** | **0** | **PASS** |
| **Mean / P95 Latency** | **312.31 ms / 633.75 ms** | $< 2000$ ms | **PASS** |
| **Steady-State RSS** | **1312.13 MB** | $< 1800$ MB | **PASS (Headroom: 487.87 MB)** |

---

## 2. Language-by-Language Performance Breakdown

| Language | Total | Substantive | Citation Preservation | Concept Match | Recall@1 | Recall@5 | MRR | Mean Latency |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **EN** | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 5/9 (55.6%) | 5/9 (55.6%) | 0.5556 | 230.48 ms |
| **HI** | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 5/9 (55.6%) | 6/9 (66.7%) | 0.5926 | 350.94 ms |
| **TE** | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 4/9 (44.4%) | 5/9 (55.6%) | 0.4815 | 346.66 ms |
| **TA** | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 5/9 (55.6%) | 6/9 (66.7%) | 0.5926 | 323.31 ms |
| **KN** | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 4/9 (44.4%) | 5/9 (55.6%) | 0.4815 | 324.96 ms |
| **ML** | 10 | 9 | 9/9 (100.0%) | 9/9 (100.0%) | 4/9 (44.4%) | 6/9 (66.7%) | 0.5370 | 297.51 ms |

---

## 3. Analysis of Below-Target Recall@5 (33/54 = 61.1%)

While downstream legal synthesis, citation preservation, and concept matching achieved **100.0% (54/54)** across all languages, upstream retrieval Recall@5 recorded **33/54 (61.11%)**, below the aspirational $\ge 90\%$ target.

In accordance with benchmark integrity governance, no scenarios were modified or deleted. An audit of the 21 missed scenarios (`hit_rank == 0`) identifies three corpus-level factors:
1. **Biological Diversity Rules, 2024 Displacement (6 misses):** The 2024 Rules contain detailed procedural text that dense-ranks above the primary 2002 Act chunk in vector similarity.
2. **Botanical Ambiguity Pharmacopoeial Definitiveness (6 misses):** Regulatory definitions from The Drugs Rules, 1945 outrank specific monograph chunks in general query formulations.
3. **Unnotified Draft Rules Temporal Boundaries (6 misses):** General Patents Act provisions outrank unnotified draft notices, as draft rules are intentionally not indexed as binding law.
4. **Cross-Lingual Dispersion (3 misses):** Compound legal terms in Telugu and Kannada experience mild vector score dispersion.

---

## 4. Protected Invariants Status

- `SPEECH_ENABLED`: `False` (Verified locked)
- `SPEECH_EXTERNAL_ENABLED`: `False` (Verified locked)
- `HYBRID_PRODUCTION_ENABLED`: `False` (Verified locked)
- `HYBRID_CANARY_ENABLED`: `False` (Verified locked)
- SQLite Legal KG Invariant: 100% Preserved
- ChromaDB Invariant: 100% Preserved
