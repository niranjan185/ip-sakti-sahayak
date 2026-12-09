# Post-Phase 7 — Task RQ-0: Baseline & Retrieval Failure Analysis

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task:** RQ-0 — Initial Retrieval Quality Assessment  
**Mode:** READ-ONLY REPOSITORY AUDIT, FAILURE ANALYSIS AND ARCHITECTURE PROPOSAL  
**Author:** Antigravity Autonomous Agent — Google DeepMind  
**Date:** 2026-11-26  

---

## 1. Authoritative Phase 7 Task 7.6 Baseline

The Phase 7 Task 7.6 evaluation established the cross-lingual retrieval baseline across 6 Indic languages (English, Hindi, Telugu, Tamil, Kannada, Malayalam).

In strict adherence to project evaluation governance, all historical metrics, denominators, and scenario classifications are preserved:

### Summary of Authoritative Retrieval Baselines

| Evaluation Metric | Historical Statutory Denominator (54 Scenarios) | Corrected Retrieval-Evaluable Denominator (48 Scenarios) | Target Post-Phase 7 Goal | Status |
|---|:---:|:---:|:---:|:---:|
| **Evaluated Scenarios** | 54 (includes 6 UNKNOWN scope limitations) | 48 (excludes 6 UNKNOWN scope limitations) | Held-Out Test Set | Preserved Baseline |
| **Recall@1 Hits** | 27 | 27 | — | 27 Hits |
| **Recall@1 Rate** | **27/54 (50.00%)** | **27/48 (56.25%)** | $\ge 70.0\%$ | Preserved Baseline |
| **Recall@5 Hits** | 33 | 33 | — | 33 Hits |
| **Recall@5 Rate** | **33/54 (61.11%)** | **33/48 (68.75%)** | $\mathbf{\ge 90.0\%}$ | **Below Target** |
| **MRR Sum** | 29.1667 | 29.1667 | — | 29.1667 |
| **Mean Reciprocal Rank (MRR)** | **0.5401** | **0.6076** | $\ge 0.8000$ | Preserved Baseline |
| **Temporal UNKNOWN Limitations** | 6 scenarios (`SYN-*-09`) | Excluded (safety evaluation) | 0 Active In-Force Hallucinations | 100% Preserved |
| **Genuine Retrieval Misses** | **15 Scenarios** | **15 Scenarios** | 0 Genuine Misses | Requires Remediation |

> [!IMPORTANT]
> The target of $\ge 90.0\%$ Recall@5 has NOT been achieved. Achieving this target requires resolving the root causes of the 15 genuine retrieval misses and verifying performance against a genuinely held-out, non-overfitted test collection.

---

## 2. Exhaustive Audit of All 15 Genuine Retrieval Misses

Every genuine retrieval miss from `data/eval/phase7_multilingual_synthesis_benchmark_v2_results.json` was audited down to vector distance, candidate pool composition, reranker delta, and metadata attributes.

```
========================================================================================================
                                 THE 15 GENUINE RETRIEVAL MISSES MATRIX
========================================================================================================
Failure Classification                 Scenarios Affected     Expected Target Instrument & Pinpoint
--------------------------------------------------------------------------------------------------------
A. Subordinate Regulatory Displacement  SYN-EN-03, SYN-HI-03,  The Biological Diversity Act, 2002
   (6 cases)                           SYN-TE-03, SYN-TA-03,  Section 3(2) [doc-the_biological_diversity_act...-sec-3-2]
                                       SYN-KN-03, SYN-ML-03
B. Botanical Monograph Dispersion       SYN-EN-08, SYN-HI-08,  Ayurvedic Pharmacopoeia of India (API)
   (6 cases)                           SYN-TE-08, SYN-TA-08,  Monographs: Bacopa monnieri / Centella asiatica
                                       SYN-KN-08, SYN-ML-08
C. Indic Compound Term Dispersion       SYN-TE-02,             The Drugs and Cosmetics Act, 1940
   (2 cases)                           SYN-KN-02              THE FIRST SCHEDULE [doc-drugs_act-first-schedule]
D. Comparative Partition Dispersion     SYN-EN-07              Convention on Biological Diversity (CBD), 1992
   (1 case)                                                   Article 15 [doc-cbd-1992-art-15]
========================================================================================================
```

---

### A. Subordinate Regulatory Displacement (6 Cases: `SYN-*-03`)

#### 1. Scenario Profiles
- **Scenarios:** `SYN-EN-03`, `SYN-HI-03`, `SYN-TE-03`, `SYN-TA-03`, `SYN-KN-03`, `SYN-ML-03`.
- **Query Intent:** Inquiring whether foreign entities require prior approval from the National Biodiversity Authority before accessing Indian biological resources.
- **Expected Target Provision:** *The Biological Diversity Act, 2002* — Section 3(2) (`doc-the_biological_diversity_act_with_amendment_2023-sec-3-2`).
- **Actual Top-5 Retrieved Chunks:**
  * Rank 1: *Biological Diversity Rules, 2024* — Rule 13 (Export fee schedule for research) [Score: 1.0, Dist: 0.0975]
  * Rank 2: *Biological Diversity Rules, 2024* — Rule 2 (Application fee schedule for commercial utilization) [Score: 1.0, Dist: 0.1017]
  * Rank 3: *Biological Diversity Rules, 2024* — Rule 1 (Application fee schedule for research) [Score: 1.0, Dist: 0.1067]
  * Rank 4: *Biological Diversity Rules, 2024* — Rule 7 (Approval Form I for research) [Score: 1.0, Dist: 0.1148]
  * Rank 5: *Biological Diversity Rules, 2024* — Rule 5 (General meeting procedures) [Score: 1.0, Dist: 0.1155]
- **Target Location:** Displaced to **Rank 6** (EN, HI, TA, ML) and **Rank 7** (TE, KN).

#### 2. Root Cause Technical Analysis
1. **Dense Vector Proximity Bias:** The subordinate *Biological Diversity Rules, 2024* contain dense, repetitive procedural phrases: *"persons covered under subsection (2) of section 3 of the Act"*, *"foreign companies"*, *"commercial utilization"*, *"National Biodiversity Authority"*, and *"prior approval"*. Consequently, multilingual-e5 embeddings placed the 2024 Rules chunks at distances of $0.0975 - 0.1155$, compared to Section 3(2) of the parent Act at distance $\approx 0.1240$.
2. **Reranker Scoring Defect:** In `backend/app/services/retrieval/reranker.py` (lines 92–104 and 208–217):
   - Primary Statutory Act baseline bonus was set to only `+0.02` (line 94).
   - In Rule 3.D (`QueryCategory.BIODIVERSITY_ABS`), a `+0.16` bonus was applied to any chunk mentioning `"without previous approval of the national biodiversity authority"`, `"access to biological resources"`, or `"prior approval"`.
   - Because the 2024 subordinate procedural rules also explicitly cite these exact phrases, the subordinate rules received the `+0.16` bonus alongside the primary Act.
   - The tiny `+0.02` primary Act bonus was completely insufficient to overcome the $\approx 0.0265$ vector distance gap.
3. **Statutory Hierarchy Blindness:** The reranker failed to distinguish between primary substantive legislative mandates (prohibiting access without approval under an Act of Parliament) and subordinate procedural fee schedules under executive rules.
4. **Conclusion:** Combination of **Vector Density Bias** and **Insufficient Statutory Hierarchy Weighting** in the reranker.

---

### B. Botanical Monograph Dispersion (6 Cases: `SYN-*-08`)

#### 1. Scenario Profiles
- **Scenarios:** `SYN-EN-08`, `SYN-HI-08`, `SYN-TE-08`, `SYN-TA-08`, `SYN-KN-08`, `SYN-ML-08`.
- **Query Intent:** Inquiring about pharmacopoeial standards and taxonomic identity for Brahmi in Ayurvedic formulations.
- **Expected Target Provision:** *Ayurvedic Pharmacopoeia of India (API)* monographs for *Bacopa monnieri* (L.) Wettst. and *Centella asiatica* (L.) Urban.
- **Actual Top-5 Retrieved Chunks:**
  * Rank 1: *The Drugs Rules, 1945* — Rule 102 (Cosmetic manufacturing and labelling standards) [Score: 0.8460, Dist: 0.1540]
  * Rank 2: *The Drugs Rules, 1945* — Rule 5 (General administrative definitions) [Score: 0.8420, Dist: 0.1580]
  * Rank 3: *The Drugs and Cosmetics Act, 1940* — Section 6(c) (General administrative powers) [Score: 0.8405, Dist: 0.1795]
  * Rank 4: *The Drugs Rules, 1945* — Rule 255 (Miscellaneous provisions) [Score: 0.8404, Dist: 0.1596]
  * Rank 5: *The Drugs Rules, 1945* — Rule 3 (Administrative definitions) [Score: 0.8401, Dist: 0.1599]
- **Target Location:** Pharmacopoeial monograph chunks did not appear anywhere in the top 10 retrieved chunks (`hit_rank = 0`).

#### 2. Root Cause Technical Analysis
1. **Botanical Projection Disconnect:** In `backend/app/services/multilingual/projector.py`, although the NLU botanical entity recognizer (`BotanicalTerminologyRecognizer`) correctly resolved Brahmi to candidate taxa (*Bacopa monnieri* and *Centella asiatica*) adhering to ADR-011, the bilingual projector did NOT append domain-specific pharmacopoeial monograph anchors. It projected generic text (`"Brahmi Bacopa monnieri Centella asiatica Ayurvedic formulation standards"`).
2. **Corpus Imbalance & Dense Noise:** *The Drugs Rules, 1945* contains over 1,400 chunks in ChromaDB with dense repetitions of `"Ayurvedic"`, `"formulation"`, `"standards"`, and `"licence"`. The generic terms in the projected query pulled administrative cosmetic rules from Drugs Rules 1945 into the candidate pool rather than pharmacopoeial monographs.
3. **Reranker Domain Ignorance:** `backend/app/services/retrieval/reranker.py` contains zero rules recognizing botanical taxonomy, pharmacopoeial monographs, or Second Schedule pharmacopoeial standards. It treated Rule 102 of Drugs Rules 1945 identically to a pharmacopoeial monograph.
4. **Conclusion:** **Bilingual Projection Defect** (missing monograph anchors) combined with **Corpus Noise Saturation** and **Lack of Botanical Domain Reranking**.

---

### C. Indic Compound Term Dispersion (2 Cases: `SYN-TE-02` & `SYN-KN-02`)

#### 1. Scenario Profiles
- **Scenarios:** `SYN-TE-02` (Telugu) and `SYN-KN-02` (Kannada).
- **Equivalent Passing Scenarios:** `SYN-EN-02` (English: Hit Rank 1), `SYN-HI-02` (Hindi: Hit Rank 1), `SYN-TA-02` (Tamil: Hit Rank 1), `SYN-ML-02` (Malayalam: Hit Rank 1).
- **Query Intent:** Inquiring which classical Ayurvedic texts are recognized under the First Schedule of the Drugs and Cosmetics Act, 1940.
- **Expected Target Provision:** *The Drugs and Cosmetics Act, 1940* — THE FIRST SCHEDULE (`doc-drugs_and_cosmetics_act_1940-first-schedule`).
- **Actual Top-5 Retrieved Chunks:**
  * *SYN-TE-02:* Rank 1: BD Amendment Act 2023 Sec 3(iv); Rank 2: D&C Act Sec 1; Rank 3: D&C Act Sec 3; Rank 4: D&C Act Sec 33(k); Rank 5: D&C Act Sec 3(i). Target First Schedule displaced to **Rank 10**.
  * *SYN-KN-02:* Rank 1: BD Amendment Act 2023 Sec 3(iv); Rank 2: D&C Act Sec 1; Rank 3: D&C Act Sec 3; Rank 4: D&C Act Sec 33(k); Rank 5: D&C Act Sec 3(i). Target First Schedule displaced to **Rank > 10**.

#### 2. Root Cause Technical Analysis
1. **Agglutinative Postposition Collision:**
   - In Telugu: The query uses `మొదటి షెడ్యూల్‌లో` (mొదటి = first, షెడ్యూల్ = schedule, `-లో` = locative postposition meaning "in").
   - In Kannada: The query uses `ಮೊದಲ ಶೆಡ್ಯೂಲ್‌ನಲ್ಲಿ` (ಮೊದಲ = first, ಶೆಡ್ಯೂಲ್ = schedule, `-ನಲ್ಲಿ` = locative postposition meaning "in").
2. **Regex & Glossary Pinpoint Failure:**
   - In `backend/app/services/multilingual/legal_reference_extractor.py`, schedule matching relies on:
     `r"(?:schedule|షెడ్యూల్|ಶೆಡ್ಯೂಲ್)\s*([a-z0-9]+)"`
   - In Hindi (`पहली अनुसूची`), Tamil (`முதல் அட்டவணை`), and Malayalam (`ഒന്നാം പട്ടിക`), the ordinal adjective and the noun "schedule" are separate tokens without bound agglutinative suffixes.
   - In Telugu and Kannada, the bound postpositions (`-లో`, `-ನಲ್ಲಿ`) attached directly to `షెడ్యూల్` / `ಶೆಡ್ಯೂಲ್` prevented clean statutory pinpoint extraction.
3. **Loss of Statutory Anchor:** Because the pinpoint extraction failed, the projector could not append `"First Schedule The Drugs and Cosmetics Act, 1940"` to the query. Instead, it projected only general Ayurvedic formulary terms.
4. **Semantic Drift:** The unanchored query matched Section 3(iv) of the Biological Diversity (Amendment) Act, 2023 (which defines registered Ayush practitioners) and general definitions in Section 1 and Section 3 of the Drugs Act, pushing the First Schedule out of the top 5.
5. **Conclusion:** **Morphological / Agglutinative Segmentation Defect** in the Indic NLU legal reference extractor.

---

### D. Comparative Partition Dispersion (1 Case: `SYN-EN-07`)

#### 1. Scenario Profile
- **Scenario:** `SYN-EN-07` (English).
- **Query Intent:** Comparing international ABS obligations under Article 15 of the Convention on Biological Diversity (CBD) with Indian domestic biodiversity requirements.
- **Expected Target Provision:** *Convention on Biological Diversity (CBD), 1992* — Article 15 (`doc-cbd-1992-art-15`).
- **Actual Top-5 Retrieved Chunks in Combined Result:**
  * Rank 1: *Biological Diversity Rules, 2024* — Rule 13 (INDIA) [Score: 0.9812]
  * Rank 2: *Biological Diversity Rules, 2024* — Rule 14 (INDIA) [Score: 0.9811]
  * Rank 3: *The Biological Diversity Act, 2002* — Section 2(p) (INDIA) [Score: 0.9783]
  * Rank 4: *The Biological Diversity Act, 2002* — Section 16 (INDIA) [Score: 0.9712]
  * Rank 5: *Biological Diversity Rules, 2024* — Rule 13 (INDIA) [Score: 0.9711]
- **Target Location:** Displaced to **Rank 7 in combined chunks** (`hit_rank = 0` in top 5).

#### 2. Root Cause Technical Analysis (The Fast-Path Architectural Defect)
1. **Direct Verification of the Anomaly:**
   - In `backend/app/services/multilingual/retrieval.py` (lines 330–337), a dedicated `ComparativeEvidenceSelector` was built to balance comparative retrieval (2 domestic + 2 international + 1 balance).
   - When tested independently, `ComparativeEvidenceSelector` correctly selects CBD Article 15 at Rank 4 of the balanced set!
   - Why, then, did `SYN-EN-07` return 5 Indian chunks and push CBD Article 15 to Rank 7?
2. **The Fast-Path Bypass in `retrieval.py`:**
   - Look at lines 151–154 of `backend/app/services/multilingual/retrieval.py`:
     ```python
     # For pure English queries without projection, fast-path via base retriever
     if projection.source_language == LanguageCode.ENGLISH and not projection.has_projection:
         base_resp = self.base_retriever.retrieve(request, apply_reranking=apply_reranking)
         base_resp.bilingual_projection = projection.model_dump()
         return base_resp, projection
     ```
   - Because `SYN-EN-07` was in English, it bypassed `CrossLingualRetriever` entirely and routed to `self.base_retriever.retrieve(request)`!
3. **The Concatenation Bug in `LegalRetriever` (`retriever.py`):**
   - In `backend/app/services/retrieval/retriever.py` (line 239):
     ```python
     # Combine partitioned sets without interleaving or displacing either jurisdiction
     combined_chunks = final_india + final_intl
     ```
   - `base_retriever` independently retrieved 5 Indian chunks (`final_india`) and 5 International chunks (`final_intl`).
   - It then concatenated them: `final_india + final_intl`!
   - CBD Article 15 was retrieved at **Rank 2 of the International leg**, but because all 5 Indian chunks were placed first, CBD Article 15 was located at index 6 (Rank 7) of `combined_chunks`!
   - When the benchmark evaluator evaluated `chunks[:5]`, it saw only Indian chunks!
4. **Conclusion:** Pure **Pipeline Integration Defect** (the English fast-path bypassed `ComparativeEvidenceSelector` and used a naive list concatenation in the base retriever).

---

## 3. Summary of Failure Root Causes

| Failure Category | Cases | Primary Mechanism | Pipeline Stage | Remediation Type |
|---|:---:|---|---|---|
| **Subordinate Regulatory Displacement** | 6 | Dense procedural rules outrank parent Act; primary Act bonus (+0.02) too small. | `AuthorityAwareReranker` | Metadata-driven statutory authority hierarchy reranker. |
| **Botanical Monograph Dispersion** | 6 | Monograph anchors omitted in projection; generic cosmetic rules saturate candidate pool. | `BilingualQueryProjector` & `Reranker` | Botanical domain query expansion & monograph weighting. |
| **Indic Compound Term Dispersion** | 2 | Agglutinated postpositions (`-లో`, `-ನಲ್ಲಿ`) break statutory pinpoint regex matching. | `LegalReferenceExtractor` & `Normalizer` | Indic morphological de-inflection & compound splitting. |
| **Comparative Partition Dispersion** | 1 | English fast-path bypasses `ComparativeEvidenceSelector`; naive concatenation in base retriever. | `CrossLingualRetriever` & `LegalRetriever` | Route comparative mode through `ComparativeEvidenceSelector`. |

*Report certified by Antigravity Autonomous Agent — Google DeepMind, 2026-11-26.*
