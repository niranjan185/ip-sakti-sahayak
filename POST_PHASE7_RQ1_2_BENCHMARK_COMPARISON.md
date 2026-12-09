# Post-Phase 7 — Retrieval Quality Remediation
# Task RQ-1.2: Empirical Benchmark & Ranking Comparison Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task:** RQ-1.2 — Dravidian Morphological Normalization & Indic Retrieval Optimization  
**Benchmark Dataset:** `data/eval/phase7_multilingual_synthesis_benchmark_v2.json` (60 Scenarios, 6 Languages)  
**Date:** 2026-11-27  

---

## 1. Executive Summary & Trajectory Analysis

Task RQ-1.2 was empirically validated across the complete 60-scenario Phase 7 multilingual benchmark using the production `CrossLingualRetriever` with the `DUAL_POOL_RERANKED` strategy.

The evaluation evaluates:
- **54 Statutory Inquiries** across 6 languages (English, Hindi, Telugu, Tamil, Kannada, Malayalam).
- **48 Retrieval-Evaluable Scenarios** (excluding the 6 `SYN-*-09` temporal UNKNOWN unnotified draft rule inquiries, which correctly yield safe abstention / 0% retrieval due to intentional non-indexing).
- **6 Safe Abstention Inquiries** (`SYN-*-10`, Section 3(d)/(e) non-patentable subject matter).

### 1.1 Multi-Phase Trajectory Comparison

| Metric | Historical Baseline (Phase 7 Task 7.6) | Post-RQ-1.1 (Authority Reranker) | Post-RQ-1.2 (Dravidian Normalization) | Net Delta (RQ-1.2 vs RQ-1.1) | Total Improvement (vs Baseline) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Statutory Recall@1 ($n=54$)** | 27 / 54 (50.00%) | 32 / 54 (59.26%) | **35 / 54 (64.81%)** | **+3 (+5.55%)** | **+8 (+14.81%)** |
| **Statutory Recall@5 ($n=54$)** | 33 / 54 (61.11%) | 38 / 54 (70.37%) | **41 / 54 (75.93%)** | **+3 (+5.55%)** | **+8 (+14.81%)** |
| **Statutory MRR ($n=54$)** | 0.5401 | 0.6302 | **0.6858** | **+0.0556** | **+0.1457** |
| **Evaluable Recall@1 ($n=48$)** | 27 / 48 (56.25%) | 32 / 48 (66.67%) | **35 / 48 (72.92%)** | **+3 (+6.25%)** | **+8 (+16.67%)** |
| **Evaluable Recall@5 ($n=48$)** | 33 / 48 (68.75%) | 38 / 48 (79.17%) | **41 / 48 (85.42%)** | **+3 (+6.25%)** | **+8 (+16.67%)** |
| **Evaluable MRR ($n=48$)** | 0.6076 | 0.7090 | **0.7715** | **+0.0625** | **+0.1639** |

---

## 2. Granular Per-Language Breakdown

In Task RQ-1.2, all five Indic languages (Hindi, Telugu, Tamil, Kannada, and Malayalam) achieved complete parity, reaching an identical **87.50% Recall@5 (7/8)** on retrieval-evaluable queries.

| Language Code | Language Name | Total Statutory | Baseline Recall@5 | Post-RQ-1.1 Recall@5 | Post-RQ-1.2 Recall@1 | Post-RQ-1.2 Recall@5 | Evaluable Recall@5 ($n=8$) | Post-RQ-1.2 MRR | Avg Latency (ms) |
| :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **en** | English | 9 | 5 / 9 (55.56%) | 6 / 9 (66.67%) | 6 / 9 (66.67%) | 6 / 9 (66.67%) | 6 / 8 (75.00%) | 0.6667 | 215.29 ms |
| **hi** | Hindi | 9 | 6 / 9 (66.67%) | 7 / 9 (77.78%) | 6 / 9 (66.67%) | 7 / 9 (77.78%) | **7 / 8 (87.50%)** | 0.6889 | 345.46 ms |
| **te** | Telugu | 9 | 5 / 9 (55.56%) | 6 / 9 (66.67%) | 6 / 9 (66.67%) | **7 / 9 (77.78%)** | **7 / 8 (87.50%)** | 0.7037 | 362.91 ms |
| **ta** | Tamil | 9 | 6 / 9 (66.67%) | 7 / 9 (77.78%) | 6 / 9 (66.67%) | 7 / 9 (77.78%) | **7 / 8 (87.50%)** | 0.7037 | 305.99 ms |
| **kn** | Kannada | 9 | 5 / 9 (55.56%) | 6 / 9 (66.67%) | 6 / 9 (66.67%) | **7 / 9 (77.78%)** | **7 / 8 (87.50%)** | 0.7037 | 328.05 ms |
| **ml** | Malayalam | 9 | 6 / 9 (66.67%) | 6 / 9 (66.67%) | 5 / 9 (55.56%) | **7 / 9 (77.78%)** | **7 / 8 (87.50%)** | 0.6481 | 287.89 ms |
| **ALL** | **Overall** | **54** | **33 / 54 (61.11%)** | **38 / 54 (70.37%)** | **35 / 54 (64.81%)** | **41 / 54 (75.93%)** | **41 / 48 (85.42%)** | **0.6858** | **307.60 ms** |

---

## 3. Deep Dive: Resolution of Reconciled Target Scenarios

### 3.1 Scenario Comparison Table

| Scenario ID | Language | Query Snippet | Expected Legal Evidence | Baseline Rank | Post-RQ-1.1 Rank | Post-RQ-1.2 Rank | Top-1 Retrieved Chunk ID & Title | Status |
| :---: | :---: | :--- | :--- | :---: | :---: | :---: | :--- | :---: |
| **`SYN-TE-02`** | Telugu (`te`) | *"డ్రగ్స్ అండ్ కాస్మెటిక్స్ చట్టంలోని మొదటి షెడ్యూల్‌లో..."* | First Schedule (*The Drugs and Cosmetics Act, 1940*) | Rank 0 (Miss) | Rank 0 (Miss) | **Rank 1** | `doc-drugs_and_cosmetics_act_1940-sched-1`<br>*THE FIRST SCHEDULE* | **RESOLVED** |
| **`SYN-KN-02`** | Kannada (`kn`) | *"ಔಷಧಿಗಳು ಮತ್ತು ಸೌಂದರ್ಯವರ್ಧಕಗಳ ಕಾಯ್ದೆಯ ಮೊದಲ ಅನುಸೂಚಿಯಲ್ಲಿ..."* | First Schedule (*The Drugs and Cosmetics Act, 1940*) | Rank 0 (Miss) | Rank 0 (Miss) | **Rank 1** | `doc-drugs_and_cosmetics_act_1940-sched-1`<br>*THE FIRST SCHEDULE* | **RESOLVED** |
| **`SYN-ML-06`** | Malayalam (`ml`) | *"ആയുർവേദ മരുന്നുകൾ ആയുർവേദ ആഹാരമായി വിൽക്കാൻ സാധിക്കുമോ?"* | Page 1 (*Ayurvedic Aahar Products PIB Release*) | Rank 1 (Hit) | Rank 0 (Miss, Regressed) | **Rank 1** | `doc-ayurvedic_aahar_products-p1`<br>*Page 1* | **REGRESSION REVERSED** |

### 3.2 Scoring Trace for `SYN-TE-02` (Telugu First Schedule)

```
Query: "డ్రగ్స్ అండ్ కాస్మెటిక్స్ చట్టంలోని మొదటి షెడ్యూల్‌లో ఏ ప్రాచీన సంహితలు గుర్తించబడ్డాయి?"
Detected Language: LanguageCode.TELUGU
Normalized Retrieval Query: "డ్రగ్స్ అండ్ కాస్మెటిక్స్ చట్టం మొదటి షెడ్యూల్ ఏ ప్రాచీన సంహితలు గుర్తించబడ్డాయి?"

Candidate 1: doc-drugs_and_cosmetics_act_1940-sched-1 (THE FIRST SCHEDULE)
  - Instrument:           PRIMARY_ACT (First Schedule)
  - Raw Vector Score:     0.8683 (distance = 0.1317)
  - Primary Category:     QueryCategory.TRADITIONAL_KNOWLEDGE_ASU
  - Intent Alignment:     +0.08 ("Direct statutory First Schedule classical books list match (+0.08)")
  - Entity Match:         +0.05 ("Direct query entity match on 'The First Schedule' (+0.05)")
  - Category Boost:       +0.07 ("Category boost: Classical ASU authoritative texts First Schedule (+0.07)")
  - Authority Baseline:   +0.02 ("Primary statutory Act baseline bonus (+0.02)")
  - Net Delta:            +0.22
  - Final Rerank Score:   1.0000 (unbounded = 1.0883)
  - Final Placement:      RANK 1 (Resolved)
```

### 3.3 Scoring Trace for `SYN-ML-06` (Malayalam Ayurvedic Aahar)

```
Query: "ആയുർവേദ മരുന്നുകൾ ആയുർവേദ ആഹാരമായി വിൽക്കാൻ സാധിക്കുമോ?"
Detected Language: LanguageCode.MALAYALAM
is_aahar_query Match:   True (Matched 'ആഹാര' / 'ആയുർവേദ ആഹാരം')

Candidate 1: doc-ayurvedic_aahar_products-p1 (Page 1)
  - Instrument:           SECONDARY_NARRATIVE (Official PIB Press Release)
  - Raw Vector Score:     0.8842 (distance = 0.1158)
  - Primary Category:     QueryCategory.LABELLING_REGULATORY
  - Intent Adjustment:    +0.18 ("Preserved official PIB excerpt with specific statutory Ayurveda Aahar regulations (+0.18)")
  - Category Boost:       +0.08 ("Category boost: Ayurveda Aahara food safety and labelling standards (+0.08)")
  - Authority Discount:   0.00 (Overridden by specific Aahar rule)
  - Net Delta:            +0.26
  - Final Rerank Score:   1.0000 (unbounded = 1.1442)
  - Final Placement:      RANK 1 (Regression Reversed)
```

---

## 4. Complete 60-Scenario Benchmark Census

| Scenario Category | Count | Scenario IDs | Status | Notes |
| :--- | :---: | :--- | :---: | :--- |
| **Newly Resolved in RQ-1.2** | 3 | `SYN-TE-02`, `SYN-KN-02`, `SYN-ML-06` | **RESOLVED** | First Schedule Telugu/Kannada + Malayalam Aahar |
| **Resolved in RQ-1.1 (Preserved)** | 6 | `SYN-EN-03`, `SYN-HI-03`, `SYN-TE-03`, `SYN-TA-03`, `SYN-KN-03`, `SYN-ML-03` | **RESOLVED** | Section 3(2) parent Act promoted to Rank 1 over rules |
| **Previously Successful (Preserved)** | 32 | `SYN-EN-01`, `02`, `04`, `05`, `06`<br>`SYN-HI-01`, `02`, `04`, `05`, `06`, `07`<br>`SYN-TE-01`, `04`, `05`, `06`, `07`<br>`SYN-TA-01`, `02`, `04`, `05`, `06`, `07`<br>`SYN-KN-01`, `04`, `05`, `06`, `07`<br>`SYN-ML-01`, `02`, `04`, `05`, `07` | **PASSED** | 32 statutory inquiries consistently retrieved in Top 5 |
| **Newly Regressed in RQ-1.2** | 0 | None | **ZERO** | Zero regressions across all 60 scenarios |
| **Rank Changed in RQ-1.2** | 0 | None | **ZERO** | Zero unintended rank shifts |
| **Remaining Misses** | 7 | `SYN-EN-07` (Comparative English)<br>`SYN-EN-08`, `SYN-HI-08`, `SYN-TE-08`, `SYN-TA-08`, `SYN-KN-08`, `SYN-ML-08` (Brahmi) | **PENDING** | Reconciled target list for Tasks RQ-1.3 & RQ-1.4 |
| **Temporal UNKNOWN (Safe Abstention)** | 6 | `SYN-EN-09`, `SYN-HI-09`, `SYN-TE-09`, `SYN-TA-09`, `SYN-KN-09`, `SYN-ML-09` | **SAFE ABSTENTION** | Unnotified draft rules intentionally unindexed |
| **Non-Patentable (Safe Abstention)** | 6 | `SYN-EN-10`, `SYN-HI-10`, `SYN-TE-10`, `SYN-TA-10`, `SYN-KN-10`, `SYN-ML-10` | **SAFE ABSTENTION** | Section 3(d)/(e) non-patentable subject matter |
| **TOTAL** | **60** | **All Phase 7 Benchmark Scenarios** | **41 / 48 (85.42%)** | **Evaluable Recall@5** |

---

## 5. Remaining Gap Analysis for Tasks RQ-1.3 through RQ-1.5

With the 3 scenarios resolved in Task RQ-1.2, exactly **7 misses remain** out of the 48 retrieval-evaluable scenarios:

| Failure Category | Scenario IDs | Root Cause | Target Remediation Task | Target Recall Improvement |
| :--- | :--- | :--- | :---: | :---: |
| **Comparative English Fast-Path Bypass** | `SYN-EN-07` (1 scenario) | English comparative query (CBD Art 15) bypasses `ComparativeEvidenceSelector`, causing domestic/international partition imbalance | **Task RQ-1.3** | +1 scenario (+2.08%) |
| **Botanical Monograph Missing Anchors** | `SYN-EN-08`, `SYN-HI-08`, `SYN-TE-08`, `SYN-TA-08`, `SYN-KN-08`, `SYN-ML-08` (6 scenarios) | Vernacular plant names (Brahmi) and Latin binomial (*Bacopa monnieri*) fail to match pharmacopoeial monograph chunks in API | **Task RQ-1.4** | +6 scenarios (+12.50%) |
| **Temporal UNKNOWN Scope** | `SYN-*-09` (6 scenarios) | Intentional non-indexing of unnotified draft rules (correct safe abstention) | Historical Baseline Maintained | Safe Abstention (0% retrieval) |

### Projected Performance Roadmap:
- **Current State (Post-RQ-1.2):** Evaluable Recall@5 = **41 / 48 (85.42%)**
- **After Task RQ-1.3 (Comparative Routing):** Evaluable Recall@5 = **42 / 48 (87.50%)**
- **After Task RQ-1.4 (Botanical Monographs):** Evaluable Recall@5 = **48 / 48 (100.0%)**
- **After Task RQ-1.5 (Comprehensive Benchmark Validation):** Full sign-off against sealed held-out dataset.
