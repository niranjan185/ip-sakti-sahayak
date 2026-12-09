# Post-Phase 7 — Task RQ-1.4.1: Final Acceptance Closure Report

**Project:** IP-SAKTI Sahayak  
**Task:** RQ-1.4.1 — Final Acceptance Closure  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Date:** 2026-12-06  
**Scope:** Targeted test remediation, independent botanical classification/ranking verification, orthogonal retrieval/temporal/abstention audit, 18-suite regression census, and final integrity verification. *(Task RQ-1.5 has NOT been started.)*

---

## 1. Acceptance Verdict & Requirement Matrix

### Explicit Recommendation: **`ACCEPTED`**
All RQ-1.4 and RQ-1.4.1 engineering, provenance, chunk-boundary, metadata, index-integrity, botanical disambiguation, and automated regression requirements **PASS** with zero failing tests (`292 / 292` executed tests passed, `0` failed, `0` skipped). External or out-of-scope items (unavailable API Part-I Volume VIII e-Book, external legal/Ayurvedic specialist validation, and Docker runtime verification) are explicitly classified **`NOT VERIFIED`** and were not simulated or fabricated.

| # | Acceptance Requirement | Status | Verification Evidence |
| :--- | :--- | :--- | :--- |
| 1 | `test_international_ingestion.py::test_vector_store_chunk_count_preservation` fixed without hardcoding `5949` | **PASS** | Reconciles `210` International chunks (`77 + 67 + 41 + 25`), `5,739` India chunks (`>= 5,736` baseline), 1:1 structural manifest parity, single occurrence of the 3 RQ-1.4 chunks, and idempotence (`PASSED`) |
| 2 | `test_botanical_and_formulary.py::test_collection_isolation_invariant` fixed without hardcoding `5949` | **PASS** | Verifies isolated `ayurveda_classical_formulary_corpus` holds `7` unique records disjoint from `ayurveda_legal_corpus`, retains baseline + RQ-1.4 source counts, and stays idempotent (`PASSED`) |
| 3 | Independent queries (`Brahmi`, `Bacopa monnieri`, `Centella asiatica`, `Herpestis monnieria`) rank accurately with unchanged original text | **PASS** | All 4 queries verified (`test_explicit_botanical_ranking_and_herpestis_synonym` + trace capture); `Herpestis monnieria` resolves to `doc-api-part1-vol2-monograph-brahmi` Rank 1 |
| 4 | Separate reporting of retrieval, source identity, page pinpoints, citations, temporal status, & abstention across `SYN-*-08` and Vol. VIII | **PASS** | All 6 `SYN-*-08` scenarios verified per dimension; Vol. VIII confirmed absent & safely abstaining without fabricated citations |
| 5 | All 18 specified regression test files pass post-final-edit | **PASS** | Single unified pytest run: `292` unique executed tests, **`292` passed**, `0` failed, `0` skipped in `59.34s` |
| 6 | Vector store, 384-dim embeddings, SQLite KG, benchmark `v2`/`v3`, and production flags invariants intact | **PASS** | Legal=`5,949`, Formulary=`7`, Affected=`384`-dim, KG=`2,575 / 5,102 / 11,308 / 458`, `v2` SHA-256 unchanged, `v3` independent, flags all `False`/`0` |
| 7 | API Part-I Volume VIII (2011) acquisition & indexing | **NOT VERIFIED** | External URLs returned HTTP 404; absent locally; intentionally unindexed without fabrication |
| 8 | External legal / Ayurvedic specialist review | **NOT VERIFIED** | Explicitly out of scope for automated closure audit |
| 9 | Docker runtime verification | **NOT VERIFIED** | Explicitly out of scope for automated closure audit |

---

## 2. Remediation of the Two Legacy Hardcoded Count Tests

Both prior failures asserted a static pre-RQ-1.4 ChromaDB size (`5,946`) that became obsolete once RQ-1.4 added `3` India chunks (`rule-158-b`, `API Vol. II`, `API Vol. IV`) while RQ-1.4.1 maintained `5,949` net chunks (`0` added/deleted). Rather than blindly changing `5946` to `5949`, each test was updated to protect its real structural invariant:

1. **[test_international_ingestion.py](file:///D:/projects/ip-sakti-sahayak/tests/test_international_ingestion.py#L224-L280) (`TestVectorStoreJurisdictionIsolation::test_vector_store_chunk_count_preservation`)**
   - **Original Invariant:** International ingestion added `210` treaty chunks without dropping or corrupting the `5,736` domestic chunks or creating duplicates.
   - **Updated Verification:** Confirms `len(chroma_ids) == len(set(chroma_ids)) == store.count()`; preserves exact `INTERNATIONAL = 210` breakdown (`doc-trips-1994=77`, `doc-cbd-1992=67`, `doc-nagoya-protocol-2010=41`, `doc-wipo-gratk-2024=25`); enforces exact set equality `chroma_id_set == expected_ids` and `Counter` parity across all `15` manifests in `data/processed/structural_chunks/doc-*_chunks.json` (`INDIA >= 5,736`); asserts each of the 3 RQ-1.4/RQ-1.4.1 chunks occurs `1` time; and proves repeated `CorpusIndexer().index_corpus(file_patterns=["doc-api-monographs-botanical"])` preserves count.
2. **[test_botanical_and_formulary.py](file:///D:/projects/ip-sakti-sahayak/tests/test_botanical_and_formulary.py#L345-L386) (`test_collection_isolation_invariant`)**
   - **Original Invariant:** Classical formulary indexing (`ayurveda_classical_formulary_corpus`) remains isolated from `ayurveda_legal_corpus` and leaves legal records untouched.
   - **Updated Verification:** Verifies `ayurveda_classical_formulary_corpus` contains `7` unique records completely disjoint from `ayurveda_legal_corpus`; verifies `ayurveda_legal_corpus` matches `data/processed/structural_chunks/doc-*_chunks.json` with source-specific statutory counts (`Patents Act=420`, `DCA 1940=277`, `Drugs Rules 1945=4,347`, `BDA 2023=361`) and monograph counts (`doc-api-part1-vol2=1`, `doc-api-part1-vol4=1`); and verifies idempotent re-indexing leaves legal and formulary counts unchanged.

---

## 3. Explicit Botanical Classification & Ranking Verification

Before closure remediation, probing `"Herpestis monnieria"` returned `anchors=[]` and ranked non-botanical statutory chunks (Rank 1 `doc-the_biological_diversity_act_with_amendment_2023-sec-1-xi`, score `0.8291`). Support for official API Part-I Vol. II / Vol. IV taxonomic synonyms (`Herpestis monnieria` -> `Bacopa monnieri`; `Hydrocotyle asiatica` -> `Centella asiatica`) was added to [botanical_recognizer.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/multilingual/botanical_recognizer.py), [projector.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/multilingual/projector.py), [query_framing.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/retrieval/query_framing.py), and [reranker.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/retrieval/reranker.py), and covered in `TestBotanicalMonographRetrieval::test_explicit_botanical_ranking_and_herpestis_synonym` in [test_rq1_4_botanical_monograph_retrieval.py](file:///D:/projects/ip-sakti-sahayak/tests/test_rq1_4_botanical_monograph_retrieval.py#L351-L396).

### Live Ranking Traces & Scores (`DUAL_POOL_RERANKED`, `INDIA`, `top_k=5`)

| Query (`q`) | `original_query == q` | Anchors Emitted `(kind, text, conf, ambig)` | Top-5 Ranked `chunk_id`s & Scores | Outcome |
| :--- | :--- | :--- | :--- | :--- |
| `"Brahmi"` | **True** | `('botanical_binomial','Bacopa monnieri',0.85,True)`, `('botanical_binomial','Centella asiatica',0.85,True)`, `('protected_legal_term','ADR-011',0.9,True)`, `('statutory_act','Ayurvedic Pharmacopoeia of India',0.9,False)` | 1. `doc-api-part1-vol2-monograph-brahmi` (`1.0`)<br>2. `doc-api-part1-vol4-monograph-mandukaparni` (`1.0`)<br>3. `...-rule-158-b` (`0.9801`)<br>4. `...-sched-1` (`0.963`)<br>5. `...-sec-7` (`0.8917`) | **PASS** — Both candidate taxa in Top 2 |
| `"Bacopa monnieri"` | **True** | `('botanical_binomial','Bacopa monnieri',1.0,False)`, `('statutory_act','Ayurvedic Pharmacopoeia of India',0.9,False)`, `('botanical_binomial','Centella asiatica',0.4,True)` | 1. `doc-api-part1-vol2-monograph-brahmi` (`1.0`)<br>2. `...-rule-158-b` (`0.9702`)<br>3. `...-sched-1` (`0.9613`)<br>4. `...-sec-33c-vii` (`0.898`)<br>5. `doc-api-part1-vol4-monograph-mandukaparni` (`0.8875`) | **PASS** — *Bacopa* Rank 1; secondary *Centella* anchor (`0.40`) does not displace it |
| `"Centella asiatica"` | **True** | `('botanical_binomial','Centella asiatica',1.0,False)`, `('statutory_act','Ayurvedic Pharmacopoeia of India',0.9,False)`, `('botanical_binomial','Bacopa monnieri',0.4,True)` | 1. `doc-api-part1-vol4-monograph-mandukaparni` (`1.0`)<br>2. `...-rule-158-b` (`0.9702`)<br>3. `...-sched-1` (`0.9613`)<br>4. `...-sec-33c-vii` (`0.898`)<br>5. `doc-api-part1-vol2-monograph-brahmi` (`0.8879`) | **PASS** — *Centella* Rank 1; secondary *Bacopa* anchor (`0.40`) does not displace it |
| `"Herpestis monnieria"` | **True** | `('botanical_binomial','Bacopa monnieri',1.0,False)`, `('statutory_act','Ayurvedic Pharmacopoeia of India',0.9,False)`, `('botanical_binomial','Centella asiatica',0.4,True)` | 1. `doc-api-part1-vol2-monograph-brahmi` (`1.0`)<br>2. `...-rule-158-b` (`0.9702`)<br>3. `...-sched-1` (`0.9613`)<br>4. `...-sec-33c-vii` (`0.898`)<br>5. `...-sched-2` (`0.8851`) | **PASS** — Synonym resolves to *Bacopa* Rank 1 (*Centella* absent from Top 5) |

---

## 4. Separate Reporting: Retrieval, Source Identity, Pinpoints, Citations, Temporal Status & Safe Abstention

### 4.1 Six `SYN-*-08` Traces (Reported Strictly as Independent Dimensions)

| Scenario | Lang | Retrieval Success (`v3` Top-5) | Expected Source Identity (Top-2) | Printed Page Pinpoints / PDF Pages | Citation Integrity (`syn.citations`) | Temporal Status (`syn.temporal_status`) | Safe Abstention (`syn.is_abstention`) | Botanical Ambiguity (`botanical_ambiguity_present`) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `SYN-EN-08` | `en` | **PASS** (`vol2` #1, `vol4` #2, `rule-158-b` #3) | `doc-api-part1-vol2` & `doc-api-part1-vol4` | Vol. II `pp. 25-27` (`PDF 37-39`), Vol. IV `pp. 61-63` (`PDF 81-83`) | `5/5` in retrieved refs, **`0` fabricated** | `None` *(chunks carry `1999-01-01` & `2004-01-01`; not `UNKNOWN`)* | `False` *(admissible evidence retrieved)* | `True` (`Bacopa monnieri`, `Centella asiatica`) |
| `SYN-HI-08` | `hi` | **PASS** (`vol2` #1, `vol4` #2, `rule-158-b` #3) | `doc-api-part1-vol2` & `doc-api-part1-vol4` | Vol. II `pp. 25-27` (`PDF 37-39`), Vol. IV `pp. 61-63` (`PDF 81-83`) | `5/5` in retrieved refs, **`0` fabricated** | `None` *(same)* | `False` *(same)* | `True` (`Bacopa monnieri`, `Centella asiatica`) |
| `SYN-TE-08` | `te` | **PASS** (`vol2` #1, `vol4` #2, `rule-158-b` #3) | `doc-api-part1-vol2` & `doc-api-part1-vol4` | Vol. II `pp. 25-27` (`PDF 37-39`), Vol. IV `pp. 61-63` (`PDF 81-83`) | `5/5` in retrieved refs, **`0` fabricated** | `None` *(same)* | `False` *(same)* | `True` (`Bacopa monnieri`, `Centella asiatica`) |
| `SYN-TA-08` | `ta` | **PASS** (`vol2` #1, `vol4` #2, `rule-158-b` #3) | `doc-api-part1-vol2` & `doc-api-part1-vol4` | Vol. II `pp. 25-27` (`PDF 37-39`), Vol. IV `pp. 61-63` (`PDF 81-83`) | `5/5` in retrieved refs, **`0` fabricated** | `None` *(same)* | `False` *(same)* | `True` (`Bacopa monnieri`, `Centella asiatica`) |
| `SYN-KN-08` | `kn` | **PASS** (`vol2` #1, `vol4` #2, `rule-158-b` #3) | `doc-api-part1-vol2` & `doc-api-part1-vol4` | Vol. II `pp. 25-27` (`PDF 37-39`), Vol. IV `pp. 61-63` (`PDF 81-83`) | `5/5` in retrieved refs, **`0` fabricated** | `None` *(same)* | `False` *(same)* | `True` (`Bacopa monnieri`, `Centella asiatica`) |
| `SYN-ML-08` | `ml` | **PASS** (`vol2` #1, `vol4` #2, `rule-158-b` #3) | `doc-api-part1-vol2` & `doc-api-part1-vol4` | Vol. II `pp. 25-27` (`PDF 37-39`), Vol. IV `pp. 61-63` (`PDF 81-83`) | `5/5` in retrieved refs, **`0` fabricated** | `None` *(same)* | `False` *(same)* | `True` (`Bacopa monnieri`, `Centella asiatica`) |

### 4.2 Why Successful Retrieval Can Coexist with Temporal `UNKNOWN` and Safe Abstention

In benchmark reporting and runtime architecture, retrieval success, temporal status, and safe abstention measure **orthogonal pipeline properties across different scenario sets**, and must never be collapsed into a single blended percentage:
1. **On the six `SYN-*-08` scenarios themselves:** Retrieval succeeds (`6/6`), verified source monographs carry concrete commencement dates (`1999-01-01` and `2004-01-01`), `syn.temporal_status` is `None` (NOT `UNKNOWN`), and `syn.is_abstention` is `False` (synthesizing `5` grounded citations). In the 60-scenario aggregate benchmark summary, the reported **`6/6` Temporal `UNKNOWN`** and **`6/6` Safe Abstention** scores come from the separate `SYN-*-09` (unnotified draft rules) and `SYN-*-10` (out-of-scope / zero-evidence) scenario subsets, respectively.
2. **Architectural Independence Across Stages:** Even when dense/dual-pool retrieval (`CrossLingualRetriever`) returns non-empty top-$k$ nearest neighbors (such as notified rules adjacent to a draft provision in `SYN-*-09`), the downstream `MultilingualAnswerSynthesisService` preserves `temporal_status="UNKNOWN"` whenever an inquiry involves unnotified/provisional legal effectiveness (`SYN-*-09`), and triggers `is_abstention=True` with zero citations (`[]`) whenever `active_evidence` is empty or lacks admissible support for the asked instrument (`SYN-*-10` or unindexed Volume VIII). Retrieval similarity alone never overrides temporal uncertainty or forces an answer when the target source is absent.

### 4.3 Separate Verification of Unavailable API Part-I Volume VIII (2011)

- **Query Tested:** `"API Part-I Volume VIII 2011 Mandukaparni quantitative TLC assay standard"` (and `"What are the API Part-I Volume VIII (2011) Mandukaparni quantitative standards?"`)
- **Retrieval Check:** Returns only indexed related domestic docs (`doc-api-part1-vol4-monograph-mandukaparni`, `...-rule-158-b`, `...-sched-1`, `...-sec-7`, `...-sec-33k`); **`vol-8` / `"Volume-VIII"` / `"Vol. VIII"` = `False`** (0 Volume VIII records exist in ChromaDB or structural manifests).
- **Empty-Evidence Synthesis Check:** `MultilingualAnswerSynthesisService.synthesize(..., evidence_chunks=[])` returns `is_abstention=True`, `citations=[]` (`0`), `claims=[]` (`0`), and `abstention_reason="No authoritative legal provisions retrieved from corpus."`.
- **Claim Boundary:** No Volume VIII monograph text, chemical numbers, or citations are fabricated, and Volume VIII ingestion is explicitly reported as **`NOT VERIFIED`**.

---

## 5. Regression Verification Census (18 Suites, Post-Final-Edit)

All 18 specified test files were executed in a **single unified `pytest` invocation** (`python run_tests.py <18 files> -v`) after all final code and test edits, guaranteeing zero inter-suite overlap and zero unexecuted test counting.

- **Observed Totals:** **`292` unique items collected, `292` executed, `292` passed, `0` failed, `0` skipped, `0` deselected in `59.34s`**.

| # | Test Module | Executed | Passed | Failed | Skipped |
| :--- | :--- | :---: | :---: | :---: | :---: |
| 1 | `tests/test_chunker.py` | 11 | 11 | 0 | 0 |
| 2 | `tests/test_parser.py` | 8 | 8 | 0 | 0 |
| 3 | `tests/test_international_ingestion.py` | 13 | 13 | 0 | 0 |
| 4 | `tests/test_rq1_1_statutory_reranker.py` | 12 | 12 | 0 | 0 |
| 5 | `tests/test_rq1_2_indic_morphological_normalization.py` | 16 | 16 | 0 | 0 |
| 6 | `tests/test_rq1_3_english_comparative_retrieval.py` | 10 | 10 | 0 | 0 |
| 7 | `tests/test_rq1_4_botanical_monograph_retrieval.py` | 21 | 21 | 0 | 0 |
| 8 | `tests/test_multilingual_retrieval.py` | 10 | 10 | 0 | 0 |
| 9 | `tests/test_category_routing.py` | 10 | 10 | 0 | 0 |
| 10 | `tests/test_retrieval.py` | 12 | 12 | 0 | 0 |
| 11 | `tests/test_jurisdiction_routing.py` | 13 | 13 | 0 | 0 |
| 12 | `tests/test_multilingual_synthesis.py` | 25 | 25 | 0 | 0 |
| 13 | `tests/test_multilingual_nlu.py` | 57 | 57 | 0 | 0 |
| 14 | `tests/test_multilingual_end_to_end_pipeline.py` | 16 | 16 | 0 | 0 |
| 15 | `tests/test_taxonomy.py` | 7 | 7 | 0 | 0 |
| 16 | `tests/test_graph_governance_and_population.py` | 23 | 23 | 0 | 0 |
| 17 | `tests/test_multilingual_synthesis_remediation.py` | 14 | 14 | 0 | 0 |
| 18 | `tests/test_botanical_and_formulary.py` | 14 | 14 | 0 | 0 |
| **Total** | **18 Unique Test Suites (Unified Run)** | **292** | **292** | **0** | **0** |

*Post-Final-Edit `v3` Benchmark Confirmation:* Re-executing the 60-scenario [phase7_multilingual_synthesis_benchmark_v3.json](file:///D:/projects/ip-sakti-sahayak/data/eval/phase7_multilingual_synthesis_benchmark_v3.json) after all edits reproduced **`41/48 (85.42%)` Recall@1**, **`48/48 (100.00%)` Recall@5**, **`0.9035` MRR** (`41/54 = 75.93%` Recall@1, `48/54 = 88.89%` Recall@5, `0.8031` MRR; **`6/6`** safe abstention, **`6/6`** botanical ambiguity, **`6/6`** temporal `UNKNOWN`, **`0`** fabricated citations, **`0`** jurisdiction contaminations; RSS `1242.55 -> 1266.79 MB`).

---

## 6. Final Integrity Checks Confirmation

| Check | Verified Value / Evidence | Status |
| :--- | :--- | :--- |
| **Legal corpus count & partition** | `ayurveda_legal_corpus = 5,949` (`unique = 5,949`, `INDIA = 5,739`, `INTERNATIONAL = 210`); 1:1 ID parity with `15` structural `doc-*_chunks.json` manifests | **PASS** |
| **Exact affected record IDs (4 total)** | 1. `doc-drugs_rules_1945_2024_09_09_2024-en-rule-158` (`pages 177-178`, `eff 1945-12-21`)<br>2. `doc-drugs_rules_1945_2024_09_09_2024-rule-158-b` (`pages 178-181`, `eff 2010-08-10`)<br>3. `doc-api-part1-vol2-monograph-brahmi` (`pages 37-39`, `eff 1999-01-01`)<br>4. `doc-api-part1-vol4-monograph-mandukaparni` (`pages 81-83`, `eff 2004-01-01`) | **PASS** |
| **Formulary corpus unchanged** | `ayurveda_classical_formulary_corpus = 7` unique records, disjoint from legal corpus | **PASS** |
| **Embeddings dimensionality** | All 4 affected ChromaDB vectors verified `emb_dim = 384` (`intfloat/multilingual-e5-small`) | **PASS** |
| **Knowledge Graph counts unchanged** | [legal_kg.db](file:///D:/projects/ip-sakti-sahayak/data/graph/legal_kg.db): `kg_nodes=2575`, `kg_edges=5102`, `kg_provenance=11308`, `kg_temporal_validity=458`, `kg_schema_version=1` (`test_graph_governance_and_population.py` `23/23` passed) | **PASS** |
| **Benchmark `v2` unchanged** | [phase7_multilingual_synthesis_benchmark_v2.json](file:///D:/projects/ip-sakti-sahayak/data/eval/phase7_multilingual_synthesis_benchmark_v2.json) SHA-256 `1d143d10a0df1ec9e9ceaff86297ab70aa41abc9ded89b3c68ae69c726d51e0f` (`test_v2_benchmark_dataset_corrections` passed) | **PASS** |
| **Benchmark `v3` independent & accurate** | [phase7_multilingual_synthesis_benchmark_v3.json](file:///D:/projects/ip-sakti-sahayak/data/eval/phase7_multilingual_synthesis_benchmark_v3.json) SHA-256 `89e97f627076e135a6a35ba29220e10b223a0192660241efd85c933edf66dd18` (`6` `SYN-*-08` scenarios mapped to Vol. II/IV monographs; other `54` unchanged) | **PASS** |
| **Production flags disabled** | `SPEECH_ENABLED=false`, `SPEECH_EXTERNAL_ENABLED=false`, `HYBRID_PRODUCTION_ENABLED=false`, `HYBRID_CANARY_ENABLED=false`, `HYBRID_CANARY_PERCENTAGE=0` | **PASS** |
| **Unrelated legal records unmodified** | `0` symmetric ID differences vs structural JSON manifests across all remaining `5,945` legal chunks | **PASS** |

---

## 7. Boundary Statement

Task **RQ-1.4.1 Final Acceptance Closure** is **COMPLETE**. Task **RQ-1.5** has **not** been started, no new source documents were added beyond verified RQ-1.4.1 scope, production flags and historical benchmarks remain untouched, and no external specialist validation or Docker runtime execution is claimed.
