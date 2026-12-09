# Phase 7 — Task 7.6: Initial Evaluation Audit & Environment Baseline
## Pre-Implementation Repository & Dataset Inventory

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.6 — End-to-End Multilingual Evaluation, Quality Benchmarking & Acceptance Sign-Off  
**Audit Date:** November 26, 2026  
**Status:** Pre-Implementation Inspection Complete  

---

## 1. Executive Summary

This audit establishes the pre-implementation baseline for **Phase 7 — Task 7.6**. In accordance with the prompt's instructions, this inspection was conducted in a strictly read-only mode prior to authoring or modifying any evaluation scripts, benchmark datasets, or application code.

The primary objective of Task 7.6 is to conduct an evidence-based, reproducible, end-to-end evaluation of the integrated six-language system:
1. English (`en`)
2. Hindi (`hi`)
3. Telugu (`te`)
4. Tamil (`ta`)
5. Kannada (`kn`)
6. Malayalam (`ml`)

This document inventories all existing benchmark datasets, evaluation scripts, unit/integration test suites, previously recorded quality baselines, known retrieval and linguistic weaknesses, and outstanding validation gaps.

---

## 2. Inventory of Existing Evaluation Datasets

| Dataset Identifier | File Path | Version | Scenarios | Languages | Purpose & Scope |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **Multilingual Synthesis Benchmark v2 (Authoritative)** | `data/eval/phase7_multilingual_synthesis_benchmark_v2.json` | `2.0.0` | **60** | 6 (en, hi, te, ta, kn, ml) | Reconciled ground-truth dataset created in Task 7.3.1. Contains 54 statutory substantive queries and 6 safe-abstention control queries with verified corpus chunk IDs, statutory pinpoints, and concepts. |
| **Multilingual Synthesis Benchmark v1 (Historical)** | `data/eval/phase7_multilingual_synthesis_benchmark.json` | `1.0.0` | 60 | 6 (en, hi, te, ta, kn, ml) | Task 7.3 baseline dataset. Preserved 100% immutable as a historical reference. |
| **Multilingual Retrieval Benchmark v1 (Historical)** | `data/eval/phase7_multilingual_benchmark.json` | `1.0.0` | 60 | 6 (en, hi, te, ta, kn, ml) | Task 7.2 cross-lingual retrieval benchmark dataset. Preserved 100% immutable. |
| **Speech Pipeline Benchmark v1** | `data/eval/speech/phase7_speech_benchmark_v1.json` | `1.0.0` | **36** | 6 (en, hi, te, ta, kn, ml) | Task 7.4.5 acoustic & functional speech benchmark dataset (6 scenarios per language) with accompanying synthetic audio files (`data/eval/speech/audio/*.wav`). |
| **Historical Master Benchmarks (Phases 3–6)** | `data/eval/benchmark_dataset_v3.json`, `phase5_benchmark_120.json`, `phase6_orchestration_eval_dataset.json` | Various | 30–120 | English | Historical legal RAG, hybrid Canary, and multi-agent DAG benchmarks. Preserved 100% immutable. |

### 2.1 Scenario Distribution of Reconciled v2 Dataset (`phase7_multilingual_synthesis_benchmark_v2.json`)
The 60 scenarios are distributed uniformly across all six languages (10 scenarios per language: 9 substantive statutory + 1 safe abstention):
- **English (`en`):** `SYN-EN-01` to `SYN-EN-10`
- **Hindi (`hi`):** `SYN-HI-01` to `SYN-HI-10`
- **Telugu (`te`):** `SYN-TE-01` to `SYN-TE-10`
- **Tamil (`ta`):** `SYN-TA-01` to `SYN-TA-10`
- **Kannada (`kn`):** `SYN-KN-01` to `SYN-KN-10`
- **Malayalam (`ml`):** `SYN-ML-01` to `SYN-ML-10`

### 2.2 Category Composition (Per Language)
1. Traditional knowledge & patentability exclusions (`Section 3(p)`)
2. Recognized classical Ayurvedic formularies (`First Schedule`, Drugs & Cosmetics Act)
3. Foreign access to biological resources (`Section 3`, Biological Diversity Act)
4. Commercial utilization benefit sharing (`Rule 14`, Biological Diversity Rules)
5. Patent regulatory authority & powers (`Controller General of Patents`)
6. Ayurveda Aahara food category exclusion (`PIB Delhi / FSSAI Regulations 2022`)
7. International comparative ABS (`Nagoya Protocol / CBD vs BDA`)
8. Botanical multi-species ambiguity (`Brahmi: Bacopa monnieri vs Centella asiatica`)
9. Temporal uncertainty / unnotified draft rules (`UNKNOWN` in-force status)
10. Out-of-scope non-patentable inquiry (`Criminal Law / IPC` safe abstention control)

---

## 3. Inventory of Existing Evaluation Scripts

| Script Path | Primary Role | Status in Repository | Reusability in Task 7.6 |
| :--- | :--- | :--- | :--- |
| `scripts/benchmark_multilingual_synthesis_v2.py` | Runs 60-scenario v2 synthesis evaluation, computing concept match, citation preservation, ADR-011, temporal, and RSS. | Fully functional, executed in Task 7.3.1. | Core logic directly reusable for the unified runner. |
| `scripts/benchmark_multilingual_retrieval.py` | Legacy Task 7.2 script comparing Strategies A, B, C, D on v1 retrieval dataset. | Functional for retrieval only; lacks end-to-end synthesis and CLI flags. | **Target for upgrade:** To be refactored into the canonical reproducible runner supporting `--dataset`, `--output`, `--summary`, and full-pipeline evaluation. |
| `scripts/benchmark_speech_pipeline.py` | Runs 36-scenario speech pipeline benchmark, computing CER, WER, SPRA, and provider fallback. | Fully functional, executed in Task 7.4.5. | Reusable for validating the speech subsystem. |
| `scripts/measure_production_performance.py` | Measures backend lifespan model warm-up, embedding latency, and DAG workflow memory. | Production benchmark script from Phase 8. | Reference for memory and latency profiling. |

---

## 4. Previously Recorded Baseline Metrics

### 4.1 Multilingual Retrieval & Synthesis Baselines (Tasks 7.2 – 7.3.1)

| Metric | Task 7.2 Retrieval Baseline | Task 7.3 Synthesis Baseline | Task 7.3.1 Reconciled Baseline | Target / SLA |
| :--- | :---: | :---: | :---: | :---: |
| **Total Scenarios** | 60 | 60 | 60 | 60 |
| **Substantive Denominator** | 60 (mixed) | 54 | 54 | 54 |
| **Abstention Denominator** | 0 | 6 | 6 | 6 |
| **Overall Citation Preservation** | N/A | 24 / 54 (44.4%) | **54 / 54 (100.0%)** | 100.0% |
| **Concept Match Rate** | N/A | 36 / 54 (66.7%) | **54 / 54 (100.0%)** | 100.0% |
| **Retrieval Recall@1** | 24 / 60 (40.0%) | 18 / 54 (33.3%) | **27 / 54 (50.0%)** | $\ge 70.0\%$ |
| **Retrieval Recall@5** | 36 / 60 (60.0%) | 24 / 54 (44.4%) | **33 / 54 (61.1%)** | $\ge 90.0\%$ |
| **Mean Reciprocal Rank (MRR)**| 0.4611 | 0.3704 | **0.5401** | $\ge 0.7000$ |
| **Safe Abstention Accuracy** | 6 / 6 (100.0%) | 6 / 6 (100.0%) | **6 / 6 (100.0%)** | 100.0% |
| **Section 3(p) Contradictions** | 0 | 0 | **0** | **0 (Zero Defect)** |
| **Comparative Coverage** | N/A | 0 / 6 (0.0%) | **6 / 6 (100.0%)** | 100.0% |
| **Botanical Ambiguity Preserved**| 6 / 6 (100.0%) | 6 / 6 (100.0%) | **6 / 6 (100.0%)** | 100.0% |
| **Temporal UNKNOWN Preserved** | N/A | 6 / 6 (100.0%) | **6 / 6 (100.0%)** | 100.0% |
| **Mean End-to-End Latency** | 142.10 ms | 289.45 ms | **326.94 ms** | $< 2,000$ ms |
| **P95 End-to-End Latency** | 280.50 ms | 542.10 ms | **653.63 ms** | $< 2,000$ ms |
| **Steady-State RSS** | 710.20 MB | 1,185.30 MB | **1,231.78 MB** | $< 1,800$ MB |

### 4.2 Speech Benchmark Baseline (Task 7.4.5)
- **Scenarios:** 36 scenarios across 6 languages.
- **Provider Status:** Evaluated using deterministic `MockSpeechProvider`.
- **Metrics Recorded:**
  - Mock CER: 0.0% (MOCK_FUNCTIONAL_BASELINE)
  - Mock WER: 0.0% (MOCK_FUNCTIONAL_BASELINE)
  - Statutory Pinpoint Retention (SPRA): 100.0% (MOCK_FUNCTIONAL_BASELINE)
- **Important Qualification:** These metrics confirm pipeline integration and string parsing, but **do not establish real acoustic accuracy**. Live Bhashini integration and real-world acoustic WER/CER remain unverified due to lack of production cloud credentials.

---

## 5. Diagnostic Analysis of Known Retrieval Weaknesses

In Task 7.3.1, while citation preservation and concept matching achieved 100% (54/54), **Retrieval Recall@5 remained at 33/54 (61.11%)**, below the aspirational $\ge 90\%$ acceptance target. 

An inspection of the 21 missed scenarios (`hit_rank == 0`) reveals three primary architectural root causes:

1. **Subordinate Rule Overlap in Biodiversity Queries (6 misses: `SYN-*-03` across all 6 languages):**
   - *Query:* Foreign company approvals under the Biological Diversity Act.
   - *Expected Chunk:* `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` (containing Section 3(1) and 3(2)).
   - *Actual Retrieval:* The retriever pulls the newly amended *Biological Diversity Rules, 2024* (Rule 13, Rule 2, Rule 7), which contain detailed procedure text on foreign entity approvals. Because the rules are dense with query terms, they displace the 2002 Act chunk from the top 5 slots.
2. **Botanical Ambiguity vs Pharmacopoeial Standards (6 misses: `SYN-*-08` across all 6 languages):**
   - *Query:* Ambiguity of *Brahmi* (*Bacopa monnieri* vs *Centella asiatica*).
   - *Actual Retrieval:* The retriever pulls general definitions from *The Drugs Rules, 1945* (e.g., Rule 102, Rule 5) rather than the classical formulary monograph chunks.
3. **Temporal In-Force Scope on Draft Rules (6 misses: `SYN-*-09` across all 6 languages):**
   - *Query:* In-force date for unnotified draft amendment rules under the Patents Act.
   - *Actual Retrieval:* The vector index retrieves general Patents Act provisions (e.g., Section 45, Section 11(b), Section 80) rather than unnotified gazette notices, as unnotified draft rules are intentionally not indexed as binding law.
4. **Cross-Lingual Embedding Dispersion in Dravidian Languages (3 misses: `SYN-TE-02`, `SYN-KN-02`, `SYN-EN-07`):**
   - Cross-lingual semantic alignment for complex statutory compounds (e.g., *ఔషధాలు మరియు సౌందర్య సాధనాల చట్టం* for Drugs & Cosmetics Act in Telugu) exhibits minor vector score depression compared to English.

> [!IMPORTANT]
> In strict accordance with benchmark integrity governance, these 21 scenarios will **not** be modified, deleted, or re-labeled to manufacture an artificial 90% pass. They represent genuine corpus distribution characteristics and will be reported with complete fidelity.

---

## 6. Inventory of Existing Test Suites

| Suite Domain | Primary Command | Test Files Included | Tests Count |
| :--- | :--- | :--- | :-: |
| **Frontend Test Suite** | `npm test --prefix frontend` | 9 files in `frontend/test/` (LanguageSelector, WaveformVisualizer, BilingualAnswerCard, AudioPlayer, SpeechApi, WebSpeech, etc.) | **68** |
| **Backend Speech Subsystem** | `python run_tests.py tests/test_speech_*.py tests/test_spoken_*.py tests/test_bhashini_*.py` | 9 test files (foundation, formatter, disclaimers, TTS extended, Bhashini client, circuit breaker, SSRF, benchmark runner) | **111** |
| **Backend Multilingual NLU & Synthesis** | `python run_tests.py tests/test_multilingual_nlu.py tests/test_multilingual_synthesis_remediation.py` | 2 test files (intent classification, entity extraction, cross-lingual projection, synthesis remediation) | **71** |
| **Backend Authentication & Security** | `python run_tests.py tests/test_orchestrator_auth.py` | 1 test file (JWT authentication, role authorization, non-disclosing 404 policy) | **25** |
| **Total Automated Regression Baseline** | | | **275** |

---

## 7. Mismatch Audit: Canonical `TODO.md` vs Actual Repository

1. **Evaluation Runner Script:** `TODO.md` line 714 calls for implementing `scripts/benchmark_multilingual_retrieval.py`. The file exists from Task 7.2, but only runs retrieval strategies on the v1 dataset. It must be upgraded to run the full production pipeline (NLU $\to$ Retrieval $\to$ Synthesis $\to$ Claim Verification $\to$ Citations $\to$ Disclaimers) on the v2 dataset with command-line options.
2. **Result Destination Directory:** `data/eval/multilingual/results/` does not exist yet. The new runner must ensure this directory is created automatically upon saving `phase7_task_7_6_results.json` and `phase7_task_7_6_summary.md`.
3. **Task 7.5 Status:** `TODO.md` lines 703–711 correctly reflect Task 7.5 as Completed & Reconciled with all 68 frontend tests verified.

---

## 8. Audit Conclusion & Implementation Plan

The repository, indexed corpus, datasets, and test suites are intact and well-governed. Task 7.6 can proceed cleanly with:
1. Upgrading `scripts/benchmark_multilingual_retrieval.py` to the unified reproducible runner.
2. Executing the 60-scenario v2 multilingual benchmark and generating structured JSON and Markdown artifacts.
3. Authoring the qualitative human evaluation protocol and report (`PHASE7_HUMAN_EVALUATION_REPORT.md`).
4. Authoring the benchmark analysis and final acceptance reports (`PHASE7_TASK_7_6_BENCHMARK_REPORT.md` and `PHASE7_TASK_7_6_FINAL_ACCEPTANCE_REPORT.md`).
5. Running full regression verification across all 275 tests.
