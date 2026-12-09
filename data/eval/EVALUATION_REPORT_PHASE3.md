# IP-SAKTI Sahayak: Multi-Jurisdiction Benchmark Evaluation Report (Phase 3)

**Document Version:** 2.0.0  
**Date:** 2026-11-03  
**Status:** Complete & Reproducible  
**Corpus Scope:** Indian Domestic Statutes, Multilateral Treaties (WTO TRIPS, UN CBD, Nagoya Protocol, WIPO GRATK Treaty)  
**Evaluator Implementation:** [`backend/app/services/evaluation/evaluator.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/evaluation/evaluator.py)  
**Benchmark Dataset:** [`data/eval/benchmark_dataset.json`](file:///d:/projects/ip-sakti-sahayak/data/eval/benchmark_dataset.json) (Version 2.0.0, 60 queries)  
**Results Output:** [`data/eval/benchmark_results.json`](file:///d:/projects/ip-sakti-sahayak/data/eval/benchmark_results.json)  

---

## 1. Executive Summary

Task 3.5 establishes a multi-jurisdictional evaluation framework and empirical benchmark for IP-SAKTI Sahayak across three operational retrieval modes: `INDIA`, `INTERNATIONAL`, and `COMPARATIVE`.

The benchmark evaluates:
1. **Retrieval Quality:** Recall@1, Recall@5, Recall@10, and Mean Reciprocal Rank (MRR) against real ChromaDB vectors (5,946 total chunks).
2. **Jurisdiction Isolation & Contamination Rate:** Hard verification that single-jurisdiction queries retrieve only in-scope legal sources and that comparative queries maintain strict territorial partitioning without leakage.
3. **Comparative Dual-Partition Coverage:** Independent verification of domestic Indian law and multilateral treaty evidence when comparative inquiries require both contexts.
4. **Citation Provenance Integrity:** Validation of document identities, structural pinpoints, jurisdiction tags, and canonical source traceability.
5. **Safe Abstention Quality:** True positive abstention on out-of-domain inquiries, unindexed legal regimes (Geographical Indications), and cataloged international corpus gaps (US FDA Botanical Guidance, EU Directive 2004/24/EC).
6. **Baseline Regression:** Full invariance testing on the original 32-query India MVP benchmark, ensuring zero regressions on previously established baselines.

### Summary Results Table

| Metric | Overall (All 60 Queries) | India Mode (32 Queries) | International Mode (16 Queries) | Comparative Mode (12 Queries) | Target Criteria | Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Pass Rate** | **95.0%** (57/60) | **93.75%** (30/32) | **100.0%** (16/16) | **91.67%** (11/12) | $\ge 85.0\%$ | **PASS** |
| **Recall@1** | **82.22%** (37/45) | 81.82% (18/22) | 92.31% (12/13) | 70.0% (7/10) | $\ge 75.0\%$ | **PASS** |
| **Recall@5** | **93.33%** (42/45) | 90.91% (20/22) | 100.0% (13/13) | 90.0% (9/10) | $\ge 85.0\%$ | **PASS** |
| **Recall@10** | **93.33%** (42/45) | 90.91% (20/22) | 100.0% (13/13) | 90.0% (9/10) | $\ge 85.0\%$ | **PASS** |
| **MRR (Mean Reciprocal Rank)** | **0.8778** | 0.8561 | 0.9615 | 0.8167 | $\ge 0.800$ | **PASS** |
| **Citation Provenance** | **100.0%** (60/60) | 100.0% (32/32) | 100.0% (16/16) | 100.0% (12/12) | 100.0% | **PASS** |
| **Contamination Events** | **0** (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 (0.0%) | 0 | **PASS** |
| **True Positive Abstention** | **100.0%** (15/15) | 100.0% (10/10) | 100.0% (3/3) | 100.0% (2/2) | 100.0% | **PASS** |
| **False Abstention (Error)** | **0.0%** (0/45) | 0.0% (0/22) | 0.0% (0/13) | 0.0% (0/10) | $\le 5.0\%$ | **PASS** |
| **Dual Partition Coverage** | — | — | — | **90.0%** (9/10) | $\ge 80.0\%$ | **PASS** |

---

## 2. Benchmark Dataset Architecture & Schema

The dataset ([`data/eval/benchmark_dataset.json`](file:///d:/projects/ip-sakti-sahayak/data/eval/benchmark_dataset.json)) contains 60 curated test queries structured across four key legal topics and three jurisdictions:

```
Total Queries: 60
├── INDIA (32 queries) [Preserved from Phase 1/Phase 2 MVP]
│   ├── Supported in-corpus queries: 22
│   └── Safe abstention queries: 10
├── INTERNATIONAL (16 queries) [Curated in Task 3.5]
│   ├── Supported treaty queries: 13
│   └── Documented gap / out-of-domain abstentions: 3
└── COMPARATIVE (12 queries) [Curated in Task 3.5]
    ├── Coordinated dual-retrieval supported queries: 10
    └── Unindexed regime / out-of-domain abstentions: 2
```

### Schema Specification
Each benchmark item defines:
- `id`: Unique stable identifier (`BM-01` to `BM-32` for India, `BM-INT-01` to `BM-INT-16` for International, `BM-COMP-01` to `BM-COMP-12` for Comparative).
- `query`: Realistic, non-synthetic legal inquiry string.
- `jurisdiction`: Explicit mode (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`).
- `category`: Functional legal domain (`eligibility_patentability`, `traditional_knowledge_asu`, `biodiversity_abs`, `procedure_application`, `authority_institution`, `labelling_regulatory`, `general_legal`, `regulatory_guidance`).
- `should_abstain`: Boolean flag defining whether the system must withhold substantive guidance.
- Target Reference Specifications:
  - For Single Jurisdiction: `expected_document_id`, `expected_document_title`, `expected_section_ref`.
  - For Comparative Mode: `expected_india_doc_id`, `expected_india_section_ref`, `expected_intl_doc_id`, `expected_intl_section_ref`.
- `notes`: Legal rationale, statutory context, and documented constraints.

---

## 3. Metrics by Jurisdiction Mode

### A. India Mode (32 Queries)
- **Pass Rate:** **93.75%** (30/32 passed)
- **Recall@1:** **81.82%** (18/22)
- **Recall@5:** **90.91%** (20/22)
- **Recall@10:** **90.91%** (20/22)
- **MRR:** **0.8561**
- **Citation Provenance:** **100.0%**
- **Safe Abstention (TP):** **100.0%** (10/10)
- **False Abstentions:** **0.0%**
- **Contamination Events:** **0 (0.0%)**
- **Analysis:** Baseline results are completely preserved. The two failing queries remain **BM-06** (Section 25 opposition grounds) and **BM-15** (Rule 158B licensing), both originating from dense statutory compilations in the Indian Patents Act and Drugs Rules.

### B. International Mode (16 Queries)
- **Pass Rate:** **100.0%** (16/16 passed)
- **Recall@1:** **92.31%** (12/13)
- **Recall@5:** **100.0%** (13/13)
- **Recall@10:** **100.0%** (13/13)
- **MRR:** **0.9615**
- **Citation Provenance:** **100.0%**
- **Safe Abstention (TP):** **100.0%** (3/3)
  - `BM-INT-14` correctly abstained on US FDA Botanical Drug Development Guidance (cataloged corpus gap).
  - `BM-INT-15` correctly abstained on EU Directive 2004/24/EC (cataloged corpus gap).
  - `BM-INT-16` correctly abstained on UNCLOS maritime passage rights (out-of-domain).
- **False Abstentions:** **0.0%**
- **Contamination Events:** **0 (0.0%)**

### C. Comparative Mode (12 Queries)
- **Pass Rate:** **91.67%** (11/12 passed)
- **Recall@1:** **70.0%** (7/10)
- **Recall@5:** **90.0%** (9/10)
- **Recall@10:** **90.0%** (9/10)
- **MRR:** **0.8167**
- **Dual-Partition Coverage:** **90.0%** (9/10 supported comparative queries retrieved gold evidence in both the Indian and International partitions).
- **Citation Provenance:** **100.0%**
- **Safe Abstention (TP):** **100.0%** (2/2)
  - `BM-COMP-11` correctly abstained on Indian GI Act registration procedures (unindexed Indian regime).
  - `BM-COMP-12` correctly abstained on residential zoning and tenant protection laws in France vs India (out-of-domain).
- **Gap Disclosures:**
  - `BM-COMP-09` (Rule 158B vs treaties) and `BM-COMP-10` (Ayurveda Aahara labelling vs treaties) correctly triggered international gap reporting without hallucinating foreign food labelling treaties.
- **Single Failure:** `BM-COMP-09` failed retrieval on the Indian domestic leg for Rule 158B, exactly mirroring the known **BM-15** dense compilation limit in Indian DCA Rules.

---

## 4. Jurisdiction Isolation & Contamination Audit

A core requirement of Phase 3 is preventing cross-jurisdictional evidence contamination. The evaluation framework audits every chunk in `retrieved_chunks`, `ret_resp.india_chunks`, and `ret_resp.international_chunks`, as well as every emitted citation:

1. **INDIA Retrieval:**
   - 32 queries evaluated.
   - Total chunks audited: 236.
   - International chunks detected: **0** (0.0% contamination).
2. **INTERNATIONAL Retrieval:**
   - 16 queries evaluated.
   - Total chunks audited: 130.
   - Indian chunks detected: **0** (0.0% contamination).
3. **COMPARATIVE Retrieval:**
   - 12 queries evaluated.
   - Total domestic chunks audited: 60.
   - Total international chunks audited: 60.
   - Partition cross-leakage detected: **0** (0.0% contamination).
4. **Citation Jurisdiction Audit:**
   - Total citations audited: 181.
   - Citation jurisdiction mismatches detected: **0** (100% jurisdictional purity).

> [!NOTE]
> **Audit Qualification:** Zero observed contamination across the 60 benchmark queries confirms that the vector store metadata filtering (`where={"jurisdiction": ...}`) and fail-closed boundary guards (`LegalRetriever.enforce_boundary_guard`) operate as designed against the current ChromaDB collection. This is an empirical test result and does not represent a mathematical guarantee against unforeseen vector database boundary defects.

---

## 5. Citation Provenance & Abstention Analysis

### Provenance Validation
- Every emitted citation was verified against the retrieved chunk metadata IDs:
  - `document_id` validation: 100.0% match rate.
  - Structural pinpoint validation: 100.0% match rate against retrieved text.
  - Zero URL hallucinations: unmapped documents explicitly display local corpus verification notices rather than fabricated URLs.

> [!IMPORTANT]
> **Provenance vs. Legal Advice:** Citation provenance validation proves solely that an answer proposition is textually traceable to retrieved corpus chunks and that cited tags match indexed document IDs. It does not establish legal validity, statutory compliance, or judicial accuracy, which require human legal counsel.

### Safe Abstention Performance
- **True Positive Rate:** **100.0%** (15/15).
  - Out-of-domain queries (income tax, traffic challans, homicide, UNCLOS maritime navigation, residential zoning) trigger early safe abstention.
  - Documented missing instruments (US FDA Botanical Guidance, EU Directive 2004/24/EC, Indian GI Act, Copyright Act, PPVFR Act) cleanly trigger safe abstention.
- **False Abstention Rate:** **0.0%** (0/45). Supported queries received grounded answers without premature or erroneous refusals.

---

## 6. Regression Evaluation: India MVP Baseline

The 32 India MVP queries were evaluated without modification:

| Query ID | Expected Section | MVP Result | Phase 3 Result | Status | Notes |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **BM-01** | Section 3(p) | PASS | **PASS** | Invariant | Section 3(p) TK exclusion |
| **BM-02** | Section 3(e) | PASS | **PASS** | Invariant | Mere admixture exclusion |
| **BM-03** | Section 3(d) | PASS | **PASS** | Invariant | Known substance efficacy |
| **BM-04** | Section 3(j) | PASS | **PASS** | Invariant | Plants/animals exclusion |
| **BM-05** | Section 3(b) | PASS | **PASS** | Invariant | Morality/public order |
| **BM-06** | Section 25 | **FAIL** | **FAIL** | Invariant | Expected failure: Section 25 opposition grounds |
| **BM-07** | Section 64 | PASS | **PASS** | Invariant | High Court revocation grounds |
| **BM-08** | Section 73 | PASS | **PASS** | Invariant | Controller General authority |
| **BM-09** | Section 74 | PASS | **PASS** | Invariant | Patent Office establishment |
| **BM-10** | Section 39 | PASS | **PASS** | Invariant | Foreign patent filing permission |
| **BM-11** | Rule 71 | PASS | **PASS** | Invariant | Foreign filing rule |
| **BM-12** | First Schedule | PASS | **PASS** | Invariant | Authoritative classical books |
| **BM-13** | Section 3(a) | PASS | **PASS** | Invariant | ASU drug definition |
| **BM-14** | Chapter IV-A | PASS | **PASS** | Invariant | ASU drug regulatory chapter |
| **BM-15** | Rule 158B | **FAIL** | **FAIL** | Invariant | Expected failure: Rule 158B dense compilation |
| **BM-16**–**BM-20** | BD Act & Rules | PASS | **PASS** | Invariant | NBA approval & ABS rules |
| **BM-21**–**BM-30** | Abstentions | PASS | **PASS** | Invariant | 100% True Positive Abstention |
| **BM-31**–**BM-32** | Rephrased Lookups | PASS | **PASS** | Invariant | Premise correction and authority |

**Regression Verdict:** Exactly 0 regressions. BM-06 and BM-15 remain the only two failing queries in the India baseline, confirming complete non-regression.

---

## 7. Known Limitations & Failure Analysis

1. **Dense Statutory Compilation Boundaries (BM-06, BM-15, BM-COMP-09):**
   - In `BM-06`, the query asks about patent opposition on traditional knowledge grounds. The dense text of Section 25 is ranked just outside top-5 behind Section 3(p) and Section 64.
   - In `BM-15` and `BM-COMP-09`, Rule 158B of the Drugs Rules is embedded within a monolithic 4,346-chunk regulatory schedule where generic Rule 158 and Section 33N chunks outrank it on pure dense vector similarity.
   - These are cataloged architectural bounds of dense multilingual semantic retrieval and have not been masked through hardcoded heuristic hacks.
2. **Cataloged International Corpus Gaps:**
   - US FDA Botanical Guidance (2016) and EU Directive 2004/24/EC are cataloged in `data/corpus_manifest.json` but unindexed. The system safely abstains when queried about them.
3. **Deterministic Answer Synthesis:**
   - In environments where live LLM inference is unconfigured, answer generation relies on deterministic grounded templates with verified citation stamps.

---

## 8. Reproducibility & CLI Execution

To rerun the full 60-query benchmark and regenerate results:

```bash
# Method 1: Using the dedicated benchmark runner
python run_benchmark.py

# Method 2: Using the CLI module with custom paths
python -m backend.app.cli evaluate --dataset data/eval/benchmark_dataset.json --output data/eval/benchmark_results.json

# Method 3: Running the automated test suite
python run_tests.py tests/test_evaluation.py
```

---

## 9. Phase 3 Exit Criteria Recommendation

Based on the empirical findings:
1. **Pass Rate Target Exceeded:** Overall benchmark pass rate is **95.0%** (57/60), well above the $\ge 85.0\%$ target.
2. **Zero Contamination:** 0 cross-jurisdictional contamination events across all queries and citations.
3. **100% Citation Provenance:** 0 fabricated citations or ungrounded document references.
4. **100% True Positive Abstention:** Clean safe abstention on out-of-domain and unindexed legal regimes.
5. **Zero Baseline Regression:** 100% invariance on the 32 India MVP queries.

**Recommendation:** IP-SAKTI Sahayak has met all Phase 3 evaluation criteria. Phase 3 is recommended for formal milestone sign-off.

