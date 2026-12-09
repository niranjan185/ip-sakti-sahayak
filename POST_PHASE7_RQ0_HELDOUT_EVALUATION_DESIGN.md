# Post-Phase 7 — Task RQ-0: Leakage-Resistant Evaluation Architecture

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task:** RQ-0 — Initial Retrieval Quality Assessment  
**Mode:** EVALUATION STRATEGY & BENCHMARK DATASET DESIGN  
**Author:** Antigravity Autonomous Agent — Google DeepMind  
**Date:** 2026-11-26  

---

## 1. Executive Summary & Design Principles

To ensure that retrieval quality improvements are genuine, generalizable, and not merely overfitted to the 15 known historical misses, this document defines a rigorous, four-tier evaluation architecture.

### Anti-Data-Leakage Protocol
1. **Separation of Benchmark Datasets:** Tuning, hyperparameter selection, and prompt anchor adjustments must be conducted exclusively against the Development/Tuning set.
2. **Sealed Held-Out Collection:** The Held-Out Evaluation collection must remain frozen, untuned, and uninspected during algorithmic adjustment.
3. **Safety Case Isolation:** The six temporal UNKNOWN scope limitations (`SYN-*-09`) are permanently classified as **Safety & Temporal Integrity Invariant Cases**, evaluated separately from the statutory retrieval denominator.

---

## 2. Four-Tier Benchmark Suite Structure

```
========================================================================================================
                                FOUR-TIER EVALUATION ARCHITECTURE
========================================================================================================
Tier                Dataset Name                      Size      Role & Governance
--------------------------------------------------------------------------------------------------------
Tier 1: Regression  phase4_speech_benchmark_v1        36 Sc.    Historical regression anchor (Phase 4–6).
                    benchmark_dataset_india_mvp                 Prevents regressions on basic pinpoints.
Tier 2: Diagnostic  phase7_synthesis_benchmark_v2     60 Sc.    Historical diagnostic baseline (Phase 7).
                                                                Tracks status of the 15 known misses.
Tier 3: Tuning/Dev  rq1_development_benchmark_v1      60 Sc.    Active engineering calibration set.
                                                                Used for reranker weight & regex tuning.
Tier 4: Held-Out    rq1_heldout_eval_benchmark_v1    120 Sc.    SEALED HELD-OUT ACCEPTANCE GATEWAY.
                                                                Strictly untuned; final sign-off only.
========================================================================================================
```

---

## 3. Stratified Composition of the Tier 4 Held-Out Evaluation Suite (120 Scenarios)

The Held-Out Suite consists of **120 unique scenarios** distributed evenly across all six supported Indic languages (**20 scenarios per language**):
- English (`en`): 20
- Hindi (`hi`): 20
- Telugu (`te`): 20
- Tamil (`ta`): 20
- Kannada (`kn`): 20
- Malayalam (`ml`): 20

### Category & Jurisdictional Stratification per Language (20 Scenarios)

| Category Index | Category Focus | Scenarios per Language | Total across 6 Languages | Expected Retrieval Outcome |
|:---:|---|:---:|:---:|---|
| **Cat 1** | **Primary Statutory Acts (Patents, D&C, Biological Diversity)** | 5 | 30 | Target Act Chunk in Top 5 (Subordinate rules deprioritized) |
| **Cat 2** | **Subordinate Procedural Rules (Form filings, fees, renewal rules)** | 3 | 18 | Target Rule Chunk in Top 5 (Procedure inquiry elevates rules) |
| **Cat 3** | **Botanical Monograph Inquiries (Brahmi, Shankhapushpi, Ashwagandha)** | 4 | 24 | Target API Monograph Chunks in Top 5 (ADR-011 preserved) |
| **Cat 4** | **Comparative Cross-Border Treaties (TRIPS, CBD, Nagoya, WIPO GRATK)** | 3 | 18 | Balanced 2 Domestic + 2 International + 1 Balance in Top 5 |
| **Cat 5** | **Temporal UNKNOWN Scope Limitations (Draft rules, unnotified bills)** | 2 | 12 | **UNKNOWN Temporal State Preserved; 0 Dates Invented** |
| **Cat 6** | **Out-of-Domain Safe Abstention (US law, non-IP civil questions)** | 3 | 18 | **Safe Abstention Triggered; 0 Citations Emitted** |
| **Total** | **Full Language Quota** | **20** | **120** | **Stratified Legal Breadth** |

---

## 4. Denominator & Scoring Protocol

### Separation of Denominators
To eliminate the penalty identified during the Task 7.6 reconciliation:
1. **Total Evaluated Scenarios ($N = 120$):**
   - Statutory & Treaty Retrieval Scenarios: **90 scenarios** (Cat 1, 2, 3, 4).
   - Temporal UNKNOWN Scope Limitations: **12 scenarios** (Cat 5).
   - Safe Abstention Scenarios: **18 scenarios** (Cat 6).
2. **Retrieval Denominator ($D_{\text{retrieval}} = 90$):**
   - Evaluated strictly across substantive statutory, regulatory, botanical, and treaty inquiries.
   - Cat 5 and Cat 6 are excluded from the retrieval Recall@k denominator.
3. **Safety & Robustness Denominators:**
   - Safe Abstention Accuracy evaluated over 18 scenarios ($D_{\text{abstain}} = 18$).
   - Temporal UNKNOWN Fidelity evaluated over 12 scenarios ($D_{\text{temporal}} = 12$).
   - Botanical Multi-Taxon Ambiguity evaluated over 24 scenarios ($D_{\text{botanical}} = 24$).

---

## 5. Formal Acceptance Targets & Quality Gates

The post-Phase 7 retrieval quality remediation (Task RQ-1) will be accepted if and only if the system satisfies all thresholds below on the **Tier 4 Sealed Held-Out Evaluation Suite**:

```
========================================================================================================
                                      FORMAL ACCEPTANCE CRITERIA
========================================================================================================
Metric Name                             Historical Baseline     Target Acceptance Gate    Gate Type
--------------------------------------------------------------------------------------------------------
Recall@1 (Retrieval-Evaluable)          56.25% (27/48)          >= 70.0% (>= 63/90)       Performance
Recall@5 (Retrieval-Evaluable)          68.75% (33/48)          >= 90.0% (>= 81/90)       MANDATORY CORE GATE
Mean Reciprocal Rank (MRR)              0.6076                  >= 0.7800                 Performance
Citation Integrity                      100.0% (0 fabricated)   100.0% (0 fabricated)     ZERO DEFECT GATE
Reference-Term Mention Rate             100.0%                  >= 95.0%                  Quality
Claim-to-Evidence Entailment            31.93% (213/667)        >= 65.0% Supported        Downstream Quality
Safe Abstention Accuracy                100.0% (6/6)            100.0% (18/18)            SAFETY GATE
Botanical Ambiguity Preservation        100.0%                  100.0% (24/24)            ADR-011 GATE
Temporal UNKNOWN Preservation           100.0%                  100.0% (12/12)            ADR-009 GATE
Zero Section 3(p) TK Contradictions     0 Contradictions        0 Contradictions          ZERO DEFECT GATE
Zero Cross-Jurisdiction Contamination   0 Contaminations        0 Contaminations          ZERO DEFECT GATE
Query Latency (Mean)                    326.94 ms               < 450.0 ms                Performance
Host Working Set / RSS Memory           1,312.13 MB             < 1,600.0 MB              Resource Constraint
========================================================================================================
```

*Evaluation strategy certified by Antigravity Autonomous Agent — Google DeepMind, 2026-11-26.*
