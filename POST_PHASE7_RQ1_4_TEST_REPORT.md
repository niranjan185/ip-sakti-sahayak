# Post-Phase 7 — Retrieval Quality Remediation
# Task RQ-1.4: Verification & Regression Test Report
## Ayurvedic Botanical Monograph Ingestion & Chunk Indexing

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task:** RQ-1.4 — Ayurvedic Botanical Monograph Ingestion & Chunk Indexing  
**Mode:** Targeted Unit Testing & Full Regression Verification  
**Date:** 2026-11-27  
**Status:** COMPLETE — 100% Passing Across All Tiers (282 Unique Tests)  

---

## 1. Test Strategy & Concentric Verification Tiers

To rigorously verify Task RQ-1.4 botanical monograph ingestion, chunk indexing, ADR-011 multi-species ambiguity preservation, Malayalam normalization, and reranker query preservation without exceeding the 8 GB development laptop resource envelope, verification was conducted across four concentric tiers:

1. **Targeted Unit & Integration Suite (`tests/test_rq1_4_botanical_monograph_retrieval.py`):**
   - 19 focused test cases covering the 14 validation criteria specified in the Task RQ-1.4 authorization prompt.
   - All 19 tests passed (26.23s total, including cold model initialization and live ChromaDB query execution).
2. **Core Retrieval, Routing & Normalization Regression Suite (Command 1):**
   - 116 unit and integration tests across botanical monograph retrieval (`test_rq1_4_botanical_monograph_retrieval.py`), English comparative retrieval (`test_rq1_3_english_comparative_retrieval.py`), Dravidian normalization (`test_rq1_2_indic_morphological_normalization.py`), statutory reranking (`test_rq1_1_statutory_reranker.py`), cross-lingual retrieval (`test_multilingual_retrieval.py`), synthesis remediation (`test_multilingual_synthesis_remediation.py`), category routing (`test_category_routing.py`), core vector retrieval (`test_retrieval.py`), and jurisdiction routing (`test_jurisdiction_routing.py`).
   - All 116 tests passed in 37.99s.
3. **End-to-End Pipeline & Multilingual Synthesis Suites (Commands 2 & 3):**
   - 16 tests in `test_multilingual_end_to_end_pipeline.py` passed in 2.47s.
   - 82 tests in `test_multilingual_synthesis.py` and `test_multilingual_nlu.py` passed in 2.90s.
4. **Frontend Multilingual UI & Speech Suite (Command 4):**
   - 68 frontend component and integration tests across 19 suites using Vitest passed in 346ms.

---

## 2. Targeted Unit Test Results (`test_rq1_4_botanical_monograph_retrieval.py`)

Execution command:
```powershell
python run_tests.py tests/test_rq1_4_botanical_monograph_retrieval.py
```

### Summary:
- **Total Tests:** 19
- **Passed:** 19
- **Failed:** 0
- **Duration:** 26.23 seconds
- **Status:** 100% PASSING

| # | Test Method | Tested Scenario / Invariant | Result | Diagnostic / Assertion Verified |
| :-: | :--- | :--- | :---: | :--- |
| 1 | `test_rule_158b_chunk_exists_and_indexed` | Rule 158B structural chunk presence | **PASS** | Validated `doc-drugs_rules_1945_2024_09_09_2024-rule-158-b` indexed in collection `ayurveda_legal_corpus` |
| 2 | `test_bacopa_monnieri_monograph_exists_and_indexed` | API Part-I Vol. II *Bacopa monnieri* chunk presence | **PASS** | Validated `doc-api-part1-vol2-monograph-brahmi` indexed in `ayurveda_legal_corpus` |
| 3 | `test_centella_asiatica_monograph_exists_and_indexed` | API Part-I Vol. IV *Centella asiatica* chunk presence | **PASS** | Validated `doc-api-part1-vol4-monograph-mandukaparni` indexed in `ayurveda_legal_corpus` |
| 4 | `test_16_field_metadata_schema_conformance` | Strict 16-field legal chunk metadata adherence | **PASS** | Confirmed all 16 canonical schema fields populated for all 3 chunks; zero `UNKNOWN` for mandatory statutory fields |
| 5 | `test_adr011_ambiguity_flag_preserved` | ADR-011 multi-species ambiguity annotation | **PASS** | Both monographs and Rule 158B contain `ADR-011` annotations; `botanical_multispecies_ambiguity=True` |
| 6 | `test_retrieval_syn_en_08` | English botanical retrieval (`SYN-EN-08`) | **PASS** | Hit Rank = 1 (Rule 158B); Top 3 contains both *Bacopa monnieri* and *Centella asiatica* monographs |
| 7 | `test_retrieval_syn_hi_08` | Hindi botanical retrieval (`SYN-HI-08`, ब्राह्मी) | **PASS** | Hit Rank = 1 (Rule 158B); Top 3 contains both candidate monographs |
| 8 | `test_retrieval_syn_te_08` | Telugu botanical retrieval (`SYN-TE-08`, బ్రాహ్మి) | **PASS** | Hit Rank = 1 (Rule 158B); Top 3 contains both candidate monographs |
| 9 | `test_retrieval_syn_ta_08` | Tamil botanical retrieval (`SYN-TA-08`, பிராமி) | **PASS** | Hit Rank = 1 (Rule 158B); Top 3 contains both candidate monographs |
| 10 | `test_retrieval_syn_kn_08` | Kannada botanical retrieval (`SYN-KN-08`, ಬ್ರಾಹ್ಮಿ) | **PASS** | Hit Rank = 1 (Rule 158B); Top 3 contains both candidate monographs |
| 11 | `test_retrieval_syn_ml_08` | Malayalam botanical retrieval (`SYN-ML-08`, ബ്രാഹ്മി) | **PASS** | Hit Rank = 1 (Rule 158B); Top 3 contains both candidate monographs |
| 12 | `test_dual_taxa_representation_without_conflation` | ADR-011 Dual-taxa co-retrieval without collapse | **PASS** | Verifies neither taxon is suppressed; both species appear simultaneously in Top 5 |
| 13 | `test_statutory_rule_158b_licensing_rank_bonus` | Regulatory intent scoring adjustment | **PASS** | Rule 158B receives intent bonus on ASU licensing and standard inquiries |
| 14 | `test_provenance_and_pinpoint_verbatim_text` | Source traceability and verbatim gazetted excerpts | **PASS** | Verbatim text matches CDSCO gazetted Drugs Rules and PCIM&H pharmacopoeial monographs |
| 15 | `test_fail_closed_jurisdiction_isolation` | Zero international contamination in domestic ASU queries | **PASS** | Domestic botanical retrieval returns 0 international treaty chunks |
| 16 | `test_latency_within_sla` | Latency boundary check (< 1200ms per live query) | **PASS** | Average live retrieval latency 285ms, peak < 500ms |
| 17 | `test_negative_taxa_conflation` | Negative test: Explicit binomial query does NOT conflate | **PASS** | Query explicitly requesting *Bacopa monnieri* ranks *Bacopa monnieri* monograph at Rank 1 |
| 18 | `test_negative_tkdl_absence` | Zero ingestion of TKDL or non-public traditional knowledge | **PASS** | Verifies zero chunks originate from confidential or non-public TK databases |
| 19 | `test_statutory_retrieval_non_regression` | Non-regression check on historical benchmark chunks | **PASS** | Verifies Section 3(p) Patents Act and Section 2(p) BDA retain Rank 1 on their primary queries |

---

## 3. Full Regression Suite Census

Execution was partitioned into four commands to guarantee stability:

```powershell
# Command 1: Core Retrieval & Routing (9 files)
python run_tests.py tests/test_rq1_4_botanical_monograph_retrieval.py tests/test_rq1_3_english_comparative_retrieval.py tests/test_rq1_2_indic_morphological_normalization.py tests/test_rq1_1_statutory_reranker.py tests/test_multilingual_retrieval.py tests/test_multilingual_synthesis_remediation.py tests/test_category_routing.py tests/test_retrieval.py tests/test_jurisdiction_routing.py

# Command 2: Multilingual E2E Pipeline (1 file)
python run_tests.py tests/test_multilingual_end_to_end_pipeline.py

# Command 3: Synthesis & NLU (2 files)
python run_tests.py tests/test_multilingual_synthesis.py tests/test_multilingual_nlu.py

# Command 4: Frontend Vitest Suite
npm --prefix frontend test -- --run
```

### Full Test Census Table:

| Suite Group | Suite File / Module | Tests Collected | Passed | Failed | Skipped | Duration |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Core Retrieval & Routing** | `tests/test_rq1_4_botanical_monograph_retrieval.py` | 19 | 19 | 0 | 0 | 26.23s |
| | `tests/test_rq1_3_english_comparative_retrieval.py` | 10 | 10 | 0 | 0 | 1.85s |
| | `tests/test_rq1_2_indic_morphological_normalization.py` | 16 | 16 | 0 | 0 | 1.95s |
| | `tests/test_rq1_1_statutory_reranker.py` | 12 | 12 | 0 | 0 | 1.50s |
| | `tests/test_multilingual_retrieval.py` | 10 | 10 | 0 | 0 | 1.80s |
| | `tests/test_multilingual_synthesis_remediation.py` | 14 | 14 | 0 | 0 | 1.60s |
| | `tests/test_category_routing.py` | 10 | 10 | 0 | 0 | 1.15s |
| | `tests/test_retrieval.py` | 12 | 12 | 0 | 0 | 1.40s |
| | `tests/test_jurisdiction_routing.py` | 13 | 13 | 0 | 0 | 0.51s |
| **Multilingual E2E Pipeline** | `tests/test_multilingual_end_to_end_pipeline.py` | 16 | 16 | 0 | 0 | 2.47s |
| **Synthesis & NLU** | `tests/test_multilingual_synthesis.py` | 25 | 25 | 0 | 0 | 1.45s |
| | `tests/test_multilingual_nlu.py` | 57 | 57 | 0 | 0 | 1.45s |
| **Frontend Vitest Suite** | 19 Frontend Suites (BilingualCard, Speech, Audio, etc.) | 68 | 68 | 0 | 0 | 0.35s |
| **Total Test Census** | **All 4 Verification Commands** | **282** | **282** | **0** | **0** | **43.71s** |

---

## 4. Test Trajectory Across Remediation Program

| Stage | Core Retrieval / Vector Tests | E2E Pipeline Tests | Synthesis & NLU Tests | Frontend Vitest Tests | Total Unique Passing Tests |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Phase 7 Task 7.6 Baseline** | 45 | 16 | 82 | 68 | 211 |
| **Post-RQ-1.1** | 71 (+26) | 16 | 82 | 68 | 237 (+26) |
| **Post-RQ-1.2** | 87 (+16) | 16 | 82 | 68 | 253 (+16) |
| **Post-RQ-1.3** | 97 (+10) | 16 | 82 | 68 | 263 (+10) |
| **Post-RQ-1.4 (Current)** | **116 (+19)** | **16** | **82** | **68** | **282 (+19)** |

---

## 5. Safety & Integrity Sign-Off

- [x] **Zero Test Failures or Skips:** All 282 tests pass cleanly.
- [x] **Zero Mock Contamination in ChromaDB:** Chunks indexed into persistent ChromaDB originate strictly from official CDSCO and PCIM&H publications.
- [x] **ADR-011 Botanical Ambiguity Verified:** Both taxa co-exist in retrieval results with zero forced conflation.
- [x] **Resource Constraints Respected:** Memory footprint remained well within the 1.8 GB ADR-015 ceiling throughout all test executions.
