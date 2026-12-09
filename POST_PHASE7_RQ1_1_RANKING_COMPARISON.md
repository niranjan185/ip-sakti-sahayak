# Post-Phase 7 — Retrieval Quality Remediation
# Task RQ-1.1: Empirical Benchmark & Ranking Comparison Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task:** RQ-1.1 — Statutory Authority & Intent-Aware Reranking  
**Benchmark Dataset:** `data/eval/phase7_multilingual_synthesis_benchmark_v2.json` (60 Scenarios, 6 Languages)  
**Date:** 2026-11-27  

---

## 1. Executive Summary of Benchmark Metrics

Task RQ-1.1 was empirically validated across the complete 60-scenario Phase 7 multilingual benchmark using the production `CrossLingualRetriever` with the `DUAL_POOL_RERANKED` strategy.

The benchmark evaluates:
- **54 Statutory Retrieval Inquiries** across 6 Indic languages (English, Hindi, Telugu, Tamil, Kannada, Malayalam).
- **6 Temporal UNKNOWN Abstention Scenarios** (`SYN-*-09`, which correctly yield no retrieved chunks due to intentional non-indexing of unnotified draft rules).

### 1.1 Comparative Metric Trajectory

| Metric | Historical Baseline (Phase 7 / RQ-0) | Post-RQ-1.1 Recalibrated | Net Delta | Relative Improvement |
| :--- | :---: | :---: | :---: | :---: |
| **Recall@1 (Statutory Scenarios)** | **27 / 54 (50.00%)** | **32 / 54 (59.26%)** | **+5 (+9.26%)** | **+18.52%** |
| **Recall@5 (Statutory Scenarios)** | **33 / 54 (61.11%)** | **38 / 54 (70.37%)** | **+5 (+9.26%)** | **+15.15%** |
| **MRR (Statutory Scenarios)** | **0.5401** | **0.6302** | **+0.0901** | **+16.68%** |
| **Retrieval-Evaluable Recall@1 (n=48)** | **27 / 48 (56.25%)** | **32 / 48 (66.67%)** | **+5 (+10.42%)** | **+18.52%** |
| **Retrieval-Evaluable Recall@5 (n=48)** | **33 / 48 (68.75%)** | **38 / 48 (79.17%)** | **+5 (+10.42%)** | **+15.15%** |
| **Retrieval-Evaluable MRR (n=48)** | **0.6076** | **0.7090** | **+0.1014** | **+16.69%** |

*(Note on Net Delta Reconciliation: In the historical Phase 7 baseline, all six `SYN-*-03` queries failed to retrieve Section 3(2) in the Top-5 (`hit_rank: 0`). Post-RQ-1.1, all six `SYN-*-03` queries rank at Rank 1 (+6 resolved). However, exactly one scenario regressed: `SYN-ML-06` fell from Rank 1 to Miss (-1) due to a missing Malayalam token in `is_aahar_query`. The net improvement is $+6 - 1 = \mathbf{+5}$ statutory scenarios, raising retrieval-evaluable Recall@5 from 68.75% to 79.17% (+10.42%). Detailed audit in `POST_PHASE7_RQ1_1_FINAL_RECONCILIATION.md`).*

---

## 2. Granular Per-Language Breakdown

| Language Code | Language | Statutory Queries | Recall@1 (Post-RQ-1.1) | Recall@5 (Post-RQ-1.1) | MRR (Post-RQ-1.1) |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **en** | English | 9 | 6 / 9 (66.67%) | 6 / 9 (66.67%) | 0.6667 |
| **hi** | Hindi | 9 | 6 / 9 (66.67%) | 7 / 9 (77.78%) | 0.6889 |
| **ta** | Tamil | 9 | 6 / 9 (66.67%) | 7 / 9 (77.78%) | 0.7037 |
| **te** | Telugu | 9 | 5 / 9 (55.56%) | 6 / 9 (66.67%) | 0.5926 |
| **kn** | Kannada | 9 | 5 / 9 (55.56%) | 6 / 9 (66.67%) | 0.5926 |
| **ml** | Malayalam | 9 | 4 / 9 (44.44%) | 6 / 9 (66.67%) | 0.5370 |
| **ALL** | **Cross-Lingual Total** | **54** | **32 / 54 (59.26%)** | **38 / 54 (70.37%)** | **0.6302** |

---

## 3. Deep Dive: Resolution of the 6 `SYN-*-03` Biodiversity Access Scenarios

In Phase 7 Task 7.6, all six `SYN-*-03` scenarios failed to retrieve the parent statutory Act chunk (`doc-the_biological_diversity_act_with_amendment_2023-sec-2-p`, containing Section 3(2)) in the Top-5 because subordinate rules from the *Biological Diversity Rules, 2024* occupied Ranks 1 through 9.

### 3.1 Before vs After Scenario Audit

| Scenario ID | Language | Query Snippet | Target Reference | Historical Baseline Rank | Post-RQ-1.1 Rank | Status | Top-1 Retrieved Chunk ID |
| :---: | :---: | :--- | :---: | :---: | :---: | :---: | :--- |
| **`SYN-EN-03`** | en | *"Do foreign companies require prior approval from the NBA..."* | Section 3(2) | Rank 10 (Miss) | **Rank 1** | **RESOLVED** | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` |
| **`SYN-HI-03`** | hi | *"क्या विदेशी कंपनियों को भारतीय जैविक संसाधनों तक पहुंच के लिए..."* | Section 3(2) | Rank 10 (Miss) | **Rank 1** | **RESOLVED** | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` |
| **`SYN-TE-03`** | te | *"విదేశీ సంస్థలు భారతీయ జీవ వనరులను సేకరించేందుకు..."* | Section 3(2) | Rank 10 (Miss) | **Rank 1** | **RESOLVED** | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` |
| **`SYN-TA-03`** | ta | *"இந்திய உயிரியல் வளங்களை அணுக வெளிநாட்டு நிறுவனங்கள்..."* | Section 3(2) | Rank 10 (Miss) | **Rank 1** | **RESOLVED** | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` |
| **`SYN-KN-03`** | kn | *"ವಿದೇಶಿ ಸಂಸ್ಥೆಗಳು ಭಾರತೀಯ ಜೈವಿಕ ಸಂಪನ್ಮೂಲಗಳನ್ನು ಪ್ರವೇಶಿಸಲು..."* | Section 3(2) | Rank 10 (Miss) | **Rank 1** | **RESOLVED** | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` |
| **`SYN-ML-03`** | ml | *"വിദേശ സ്ഥാപനങ്ങൾ ഇന്ത്യൻ ജൈവവിഭവങ്ങൾ ഉപയോഗിക്കുന്നതിന്..."* | Section 3(2) | Rank 10 (Miss) | **Rank 1** | **RESOLVED** | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` |

### 3.2 Diagnostic Scoring Trace for `SYN-EN-03`

```
Query: "Do foreign companies require prior approval from the National Biodiversity Authority before accessing Indian biological resources?"
Detected Intent: StatutoryIntent.SUBSTANTIVE_STATUTORY_MANDATE
Primary Category: QueryCategory.BIODIVERSITY_ABS

Candidate 1: doc-the_biological_diversity_act_with_amendment_2023-sec-2-p (Section 3(2) Parent Act)
  - Raw Vector Score:     0.8729 (distance = 0.1271)
  - Instrument:           PRIMARY_ACT
  - Authority Adjustment: +0.12 ("Substantive statutory mandate: Primary Act authority preference (+0.12)")
  - Intent Alignment:     +0.16 ("Direct biological diversity access/prior approval statutory provision: Section 3/3(2) (+0.16)")
  - Anchor Adjustment:    0.00
  - Procedural Adj:       0.00
  - Net Delta:            +0.28
  - Final Rerank Score:   1.0000 (unbounded = 1.1529)
  - Final Placement:      RANK 1

Candidate 2: doc-bd_rules-en-rule-13-2 (Rule 13 Subordinate Procedural Rules, 2024)
  - Raw Vector Score:     0.9025 (distance = 0.0975)
  - Instrument:           SUBORDINATE_RULE
  - Authority Adjustment: -0.06 ("Substantive statutory mandate: Subordinate procedural rule discounted (-0.06)")
  - Intent Alignment:     +0.10 ("Subordinate biological diversity approval process provision (+0.10)")
  - Anchor Adjustment:    0.00
  - Procedural Adj:       0.00
  - Net Delta:            +0.04
  - Final Rerank Score:   0.9425 (unbounded = 0.9425)
  - Final Placement:      RANK 6 (Displaced below Act chunks)
```

The parent statutory Act chunk now commands a $+0.2104$ net score advantage over the procedural rule, decisively resolving the ranking imbalance.

---

## 4. Counterexample Invariant Audits

To prove that the reranker did not introduce a blind, universal preference for Acts over Rules, four intentional counterexamples were audited:

### 4.1 Counterexample 1: Procedural Inquiry (Forms & Filing Steps)
- **Query:** *"What is the procedure and application process for filing Form 1 with the National Biodiversity Authority?"*
- **Detected Intent:** `StatutoryIntent.PROCEDURAL_REQUIREMENT`
- **Scoring Behavior:**
  - Subordinate Rule chunk (`bd-rules-rule-13`): Receives `+0.12` procedural rule priority.
  - Parent Act chunk (`bda-sec-3`): Receives `0.00` neutral baseline.
- **Outcome:** Subordinate procedural rule outranks the parent Act (**PASS**).

### 4.2 Counterexample 2: Fee Schedule Inquiry
- **Query:** *"What is the prescribed official fee and schedule of charges for patent filing in India?"*
- **Detected Intent:** `StatutoryIntent.FEES_AND_SCHEDULES`
- **Scoring Behavior:**
  - Fee Schedule chunk (`pat-sched-1-fees`): Receives `+0.18` fee schedule priority.
  - Parent Act chunk (`pat-sec-142`): Receives `0.00` general provision baseline.
- **Outcome:** Official fee schedule outranks general statutory provisions (**PASS**).

### 4.3 Counterexample 3: Exact Rule Inquiry
- **Query:** *"What requirements are prescribed under Rule 158B for licensing ASU formulations?"*
- **Detected Intent:** `StatutoryIntent.RULE_SPECIFIC_QUERY`
- **Scoring Behavior:**
  - Rule 158B chunk (`en-rule-158b`): Receives `+0.20` direct rule anchor boost.
  - General DCA Chapter IV-A statutory chunk: Receives `0.00` anchor boost.
- **Outcome:** Exact Rule match outranks broader statutory provisions (**PASS**).

### 4.4 Counterexample 4: General Legal Inquiry
- **Query:** *"Overview of legal principles regarding intellectual property in India"*
- **Detected Intent:** `StatutoryIntent.GENERAL_LEGAL_QUERY`
- **Scoring Behavior:**
  - Primary Act chunk: Receives `+0.02` conservative Act baseline bonus.
  - Subordinate Rule chunk: Receives `0.00` baseline.
- **Outcome:** Conservative baseline behavior is preserved (**PASS**).

---

## 5. Remaining Gap Analysis for Tasks RQ-1.2 through RQ-1.5

With the 6 `SYN-*-03` statutory authority failures resolved and 1 newly regressed scenario (`SYN-ML-06`), exactly 10 genuine retrieval misses remain out of the 48 retrieval-evaluable scenarios (or 16 total misses including the 6 `SYN-*-09` unnotified draft rule abstentions):

| Failure Category | Scenario IDs | Root Cause | Target Remediation Task | Target Recall Improvement |
| :--- | :--- | :--- | :---: | :---: |
| **Botanical Monograph Missing Anchors** | `SYN-EN-08`, `SYN-HI-08`, `SYN-TE-08`, `SYN-TA-08`, `SYN-KN-08`, `SYN-ML-08` (6 scenarios) | Vernacular plant names (Brahmi) and Latin binomial (*Bacopa monnieri*) fail to match pharmacopoeial monograph chunks | **Task RQ-1.4** | +6 scenarios (+12.50%) |
| **Dravidian Schedule Agglutination** | `SYN-TE-02`, `SYN-KN-02` (2 scenarios) | Agglutinated case postpositions (`-లో`, `-ನಲ್ಲಿ`) attached to First Schedule patent fee queries prevent exact anchor regex match | **Task RQ-1.2** | +2 scenarios (+4.17%) |
| **Comparative English Fast-Path Bypass** | `SYN-EN-07` (1 scenario) | English comparative query (CBD Art 15) bypasses `ComparativeEvidenceSelector`, causing domestic/international partition imbalance | **Task RQ-1.3** | +1 scenario (+2.08%) |
| **Malayalam Aahar Script Missing** | `SYN-ML-06` (1 scenario) | Missing Malayalam token in `is_aahar_query` causes Act authority boost on Drugs Act chunk to demote PIB release chunk | **Task RQ-1.2 / RQ-1.5** | +1 scenario (+2.08%) |
| **Temporal UNKNOWN Scope** | `SYN-*-09` (6 scenarios) | Intentional non-indexing of unnotified draft rules (correct safe abstention) | Historical Baseline Maintained | Safe Abstention (0% retrieval) |

Execution of Tasks RQ-1.2, RQ-1.3, and RQ-1.4 in subsequent planned steps will address all 10 remaining evaluable misses, projecting total evaluable Recall@5 to $\mathbf{48/48 = 100.0\%}$ (or $48/54 = 88.89\%$ overall).

