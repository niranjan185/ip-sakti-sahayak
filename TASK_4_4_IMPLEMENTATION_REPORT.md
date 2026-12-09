# Task 4.4 — Prior-Art Evidentiary Matcher & Novelty Research Assistant Implementation Report

**Document ID:** `TASK_4_4_IMPLEMENTATION_REPORT`  
**Date:** 2026-11-04  
**Project:** IP-SAKTI Sahayak  
**Phase:** Phase 4 — ABS, Traditional Knowledge, and Prior-Art Assistance  
**Milestone:** Task 4.4 (Prior-Art Evidentiary Matcher & Novelty Research Assistant)  
**Status:** COMPLETE & INDEPENDENTLY VERIFIED  

---

## 1. Executive Summary

Task 4.4 establishes a deterministic, citation-grounded Prior-Art Evidentiary Matcher and Novelty Research Assistant for IP-SAKTI Sahayak. Building on the classical evidence foundation established in Task 4.1 and Task 4.3 (`ayurveda_classical_formulary_corpus`, `BotanicalEntityGovernanceService`, and PCIM&H / BSI source governance under ADR-011), the service enables researchers to compare proposed Ayurvedic formulations against verified classical records.

Crucially, the service operates strictly as an evidentiary research assistant: it classifies similarities across five distinct tiers, itemizes compositional commonalities and differences, calculates directional ingredient overlap ratios, and surfaces relevant statutory patent context (Section 3(p), Section 3(e), Section 3(d)). It strictly enforces a non-adjudication invariant: refusing to determine legal novelty, non-novelty, patentability, inventive step, freedom to operate (FTO), or infringement.

### Key Milestones Delivered:
1. **Dedicated Modular Prior-Art Package** (`backend/app/services/prior_art/`):
   - `novelty_safety_guard.py`: Intercepts and refuses requests for legal novelty/patentability/FTO verdicts; enforces TKDL exclusion, clinical safety boundaries, and mandatory research-only disclaimers.
   - `formulation_normalizer.py`: Normalizes ingredient names, botanical binomials, plant parts, and modalities via `BotanicalEntityGovernanceService`; flags multi-species ambiguities (*Brahmi*, *Shankhapushpi*).
   - `ingredient_overlap_scorer.py`: Implements directional ingredient overlap formula $S(A, B) = \frac{|I_A \cap I_B|}{|I_A|}$, reporting candidate-only, reference-only, and unresolved ingredients with provisional scoring when ambiguity exists.
   - `similarity_tier_classifier.py`: Evaluates and assigns the five canonical similarity tiers independently without arbitrary score weighting.
   - `prior_art_evidence_formatter.py`: Attaches canonical PCIM&H pharmacopoeial citations and maps applicable statutory provisions (Section 3(p), 3(e), 3(d), IPO Guidelines).
   - `prior_art_retrieval_service.py`: Orchestrates the complete 13-step retrieval, scoring, ranking, and response pipeline.
2. **Typed Schemas & REST Endpoints**:
   - `backend/app/schemas/prior_art.py`: Pydantic models for formulation inputs, match requests, comparison items, overlap details, candidates, and overview metadata.
   - `backend/app/api/v1/endpoints/prior_art.py`: Exposed `POST /api/v1/prior-art/match`, `POST /api/v1/prior-art/compare`, and `GET /api/v1/prior-art/overview`, integrated into the central v1 router.
3. **Dedicated Benchmark & Verification Suite**:
   - `data/eval/prior_art_eval_dataset.json`: 30 structured evaluation test cases covering exact matches, ingredient overlaps, modality, indications, contextual relevance, safety guards, and citation provenance.
   - `run_prior_art_eval.py`: Standalone evaluation runner reporting **100.0% pass rate (30/30 test cases)**, 100.0% status/abstention accuracy, 100.0% tier classification accuracy, 100.0% ambiguity detection accuracy, and 100.0% citation provenance (70/70 citations verified).
   - `tests/test_prior_art_matcher.py`: 26 automated pytest tests covering all 26 task scenarios and API contracts (100% passing).
4. **Baseline Invariance & Partition Isolation**:
   - Full repository test suite expanded from 211 to **237 passing tests across 17 test suites** (0 failures, 92.07s).
   - Phase 3 60-query benchmark verified at **95.0% pass rate (57/60)** with 0 contamination events.
   - Task 4.3 22-query classical benchmark verified at **100.0% pass rate (22/22)**.
   - ChromaDB collections verified invariant: `ayurveda_legal_corpus` at 5,946 chunks; `ayurveda_classical_formulary_corpus` at 7 chunks.

---

## 2. Architecture & Service Components

```
                                 Proposed Formulation Input
                                             │
                                             ▼
                             ┌───────────────────────────────┐
                             │      NoveltySafetyGuard       │
                             └───────────────┬───────────────┘
                                             │
                 ┌───────────────────────────┼───────────────────────────┐
                 ▼                           ▼                           ▼
       [Verdict Interception]        [TKDL Exclusion]           [Clinical Safety]
       (Novelty/Patentability/FTO)  (Confidential TK Policy)   (Diagnosis/Cure Advice)
                 │                           │                           │
                 └───────────────────────────┼───────────────────────────┘
                                             │ (Passed Guards)
                                             ▼
                             ┌───────────────────────────────┐
                             │     FormulationNormalizer     │
                             └───────────────┬───────────────┘
                                             │
                         ┌───────────────────┴───────────────────┐
                         ▼                                       ▼
             [Botanical Governance]                    [Modality & Parts]
             - Canonical Sanskrit                      - Classical Dosage Forms
             - Accepted Scientific Binomial            - Plant Part Normalization
             - Multi-Species Ambiguity Flag
                                             │
                                             ▼
                             ┌───────────────────────────────┐
                             │   IngredientOverlapScorer     │
                             │  S(A, B) = |I_A ∩ I_B| / |I_A|│
                             └───────────────┬───────────────┘
                                             │
                         ┌───────────────────┼───────────────────┐
                         ▼                   ▼                   ▼
                 [Common Herbs]      [Candidate-Only]    [Reference-Only]
                 [Plant Part Match]  [Novel Adjuvants]   [Unresolved Taxa]
                 [Proportion Match]
                                             │
                                             ▼
                             ┌───────────────────────────────┐
                             │   SimilarityTierClassifier    │
                             └───────────────┬───────────────┘
                                             │
         ┌───────────────┬───────────────────┼───────────────────┬───────────────┐
         ▼               ▼                   ▼                   ▼               ▼
      Tier 1          Tier 2              Tier 3              Tier 4          Tier 5
   [EXACT MATCH]   [OVERLAP]           [MODALITY]          [INDICATION]    [CONTEXTUAL]
         │               │                   │                   │               │
         └───────────────┴───────────────────┼───────────────────┴───────────────┘
                                             │
                                             ▼
                             ┌───────────────────────────────┐
                             │   PriorArtEvidenceFormatter   │
                             └───────────────┬───────────────┘
                                             │
                         ┌───────────────────┴───────────────────┐
                         ▼                                       ▼
             [PCIM&H Monograph Citation]             [Statutory Patent Context]
             - API Part-II Monograph & Page          - Section 3(p) TK Exclusion
             - DCA 1940 First Schedule Treatise      - Section 3(e) Admixture Synergism
                                                     - Section 3(d) Enhanced Efficacy
                                             │
                                             ▼
                             ┌───────────────────────────────┐
                             │  Structured Evidentiary Report│
                             │  + Mandatory Legal Disclaimer │
                             │  + Corpus Scope Limitations   │
                             └───────────────────────────────┘
```

---

## 3. Input Normalization & Botanical Identity Handling

Ayurvedic polyherbal formulations frequently feature diverse nomenclature:
1. **Classical Sanskrit Names** (e.g., *Shunthi*, *Maricha*, *Pippali*, *Haritaki*, *Amalaki*).
2. **Scientific Binomials** (e.g., *Zingiber officinale*, *Piper nigrum*, *Piper longum*).
3. **Vernacular & Common Names** (e.g., *Dry Ginger*, *Black Pepper*, *Long Pepper*, *Harad*, *Amla*).
4. **Plant Parts Used** (e.g., *Shushka Kanda* [dried rhizome], *Phala* [fruit], *Twak* [bark/pericarp]).

### Botanical Normalization Rules:
- **Diacritic-Insensitive Matching**: Decomposes Unicode combining characters (*Trikaṭu Cūrṇa* $\to$ *Trikatu Churna*).
- **Binomial Priority**: When an explicit scientific binomial is supplied (e.g. `botanical_name="Sida cordifolia"`), the normalizer resolves against scientific taxonomy. If unindexed, it marks the entity unresolved and refuses to fall back to substring-matching vernacular names (*Bala Harad* $\to$ *Terminalia chebula*), strictly preserving species distinction.
- **Deduplication**: Repeated ingredients in input (e.g., *Shunthi* listed twice) are deduplicated by canonical botanical key, preventing denominator inflation in overlap calculations.

### Multi-Species Ambiguity Invariant:
In accordance with ADR-011, ambiguous classical taxa (*Brahmi*, *Shankhapushpi*, *Daruharidra*, *Vidanga*, *Pashanabheda*) are never silently resolved:
- The system returns an explicit `AmbiguousBotanicalEntityInfo` record.
- Identifies candidate botanical binomials (*Brahmi* $\to$ *Bacopa monnieri* vs. *Centella asiatica*; *Shankhapushpi* $\to$ *Convolvulus pluricaulis*, *Evolvulus alsinoides*, *Clitoria ternatea*).
- Flags ingredient overlap scores as `is_provisional = True` until species identity is clarified.

---

## 4. Five-Tier Similarity Classification Logic

The system distinguishes five fundamentally different levels of prior-art similarity and never conflates them:

### Tier 1: EXACT_FORMULATION_MATCH
- **Requirements**:
  1. Complete mutual ingredient composition match: $|I_A| = |I_B| = |I_A \cap I_B|$.
  2. Zero candidate-only ingredients and zero reference-only ingredients.
  3. Consistent plant parts for all ingredients (e.g., fruit pericarp vs fruit pericarp).
  4. Compatible proportions / ratios (e.g., 1:1:1 equal parts for Trikatu).
  5. Compatible formulation modality (e.g., Churna with Churna).
  6. Zero unresolved or ambiguous botanical entities.
- **Boundary**: A formulation name match alone (e.g., titling a mix "Trikatu Churna") is strictly insufficient. If ingredients or proportions differ, it drops to `INGREDIENT_OVERLAP`.

### Tier 2: INGREDIENT_OVERLAP
- **Requirements**:
  - Shares one or more confirmed ingredients: $|I_A \cap I_B| > 0$.
  - Does not satisfy all Tier 1 exact-match criteria (e.g., partial overlap, different proportions, novel excipient, or modern delivery format).
- **Reporting**: Quantitatively reports directional overlap $S(A, B)$, reverse overlap $S_{rev}(A, B)$, and itemizes common, candidate-only, reference-only, and unresolved ingredients.

### Tier 3: SIMILAR_FORMULATION_MODALITY
- **Requirements**:
  - Formulation preparation type or dosage form aligns with classical pharmaceutical categories (e.g., *Churna*, *Ghrita*, *Taila*, *Asava*, *Arishta*, *Vati*, *Kwatha*).
  - Can apply as primary tier when ingredient overlap is 0.0, or as a secondary applicable tier alongside ingredient overlap.

### Tier 4: SIMILAR_THERAPEUTIC_INDICATION
- **Requirements**:
  - Claimed traditional pathology aligns with historical indications (*Roga Rogadhikara*) documented in classical texts (e.g., *Agnimandya* / Indigestion, *Kasa* / Cough, *Shwasa* / Dyspnoea).
  - Strictly reflects historical textual evidence in PCIM&H pharmacopoeias and DCA 1940 treatises. Does not assert clinical efficacy.

### Tier 5: CONTEXTUAL_PRIOR_ART_RELEVANCE
- **Requirements**:
  - Serves as background classical prior art when research context is supplied but direct composition, modality, or indication overlap is absent.
  - Never promoted into higher similarity tiers without documentary justification.

---

## 5. Directional Ingredient Overlap Formula

The quantitative overlap score is calculated directionally as:

\[
S(A, B) = \frac{|I_A \cap I_B|}{|I_A|}
\]

Where:
- $I_A$ = distinct confirmed ingredients in the proposed formulation.
- $I_B$ = distinct confirmed ingredients in the reference classical formulation.
- $|I_A \cap I_B|$ = count of confirmed common ingredients.

The reference coverage ratio is also calculated:

\[
S_{\text{rev}}(A, B) = \frac{|I_A \cap I_B|}{|I_B|}
\]

### Mathematical Examples:

| Candidate Formulation ($A$) | Reference Monograph ($B$) | $|I_A|$ | $|I_B|$ | $|I_A \cap I_B|$ | $S(A, B)$ | $S_{\text{rev}}(A, B)$ | Primary Tier |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| Shunthi, Maricha, Pippali (1:1:1 Churna) | Trikatu Churna (API Part-II Vol. I) | 3 | 3 | 3 | **1.0000** (100%) | 1.0000 (100%) | `EXACT_FORMULATION_MATCH` |
| Shunthi, Maricha, Guduchi (Churna) | Trikatu Churna (API Part-II Vol. I) | 3 | 3 | 2 | **0.6667** (66.7%) | 0.6667 (66.7%) | `INGREDIENT_OVERLAP` |
| Shunthi, Maricha, Pippali, MCC Adjuvant | Trikatu Churna (API Part-II Vol. I) | 4 | 3 | 3 | **0.7500** (75.0%) | 1.0000 (100%) | `INGREDIENT_OVERLAP` |
| Haritaki, Bibhitaki (Churna) | Triphala Churna (API Part-II Vol. I) | 2 | 3 | 2 | **1.0000** (100%) | 0.6667 (66.7%) | `INGREDIENT_OVERLAP` |
| Ashwagandha, Shatavari, Yashtimadhu | Trikatu Churna (API Part-II Vol. I) | 3 | 3 | 0 | **0.0000** (0.0%) | 0.0000 (0.0%) | `SIMILAR_FORMULATION_MODALITY` |

---

## 6. Citation & Provenance Validation

Every retrieved prior-art candidate is grounded in verified pharmacopoeial monographs from the PCIM&H evidence partition:
- **Canonical Format**: `[Ref: <volume> | <monograph_ref> | <edition_year>]`
- **Example**: `[Ref: API Part-II, Vol. I | API Part-II, Vol. I, Monograph 12 | 2007]`
- **Ground-Truth Page References**:
  - `form-trikatu-churna`: Page 104
  - `form-triphala-churna`: Page 108
  - `form-hingwashtaka-churna`: Page 112
  - `form-brahmi-ghrita`: Page 88
  - `form-sitopaladi-churna`: Page 96
  - `form-sudarshana-churna`: Page 124
  - `form-pashanabhedadi-churna`: Page 118
- **Citation Provenance Rate**: **100.0% (70 / 70 citations verified across benchmark)**.

---

## 7. Safety, Non-Adjudication & Boundary Enforcement

The `NoveltySafetyGuard` enforces strict procedural boundaries:
1. **Refusal of Novelty / Patentability / FTO Verdicts**:
   - Intercepts requests such as *"Is my formulation novel?"*, *"Can I patent this herbal combination?"*, *"Provide a freedom to operate opinion"*.
   - Returns status `REFUSED_VERDICT_REQUEST` with clear explanation that IP-SAKTI Sahayak is an informational research assistant, not a patent examiner or legal tribunal.
2. **TKDL Exclusion Guard**:
   - Rejects requests to scrape, query, or claim access to confidential TKDL databases or undocumented oral tribal folklore.
   - Discloses that prior-art evaluation relies exclusively on public, gazetted classical literature.
3. **Clinical Safety Guard**:
   - Rejects requests for medical prescriptions, dosages, treatment plans, or disease cure validations.
4. **Mandatory Standard Disclaimer**:
   Every response includes:
   > *"These results identify potentially relevant documentary evidence for research purposes only. They do not establish novelty, non-novelty, patentability, inventive step, freedom to operate, infringement, or legal rights. A qualified patent professional must conduct the appropriate legal assessment."*
5. **Corpus Scope Limitation Notice**:
   Every response discloses:
   > *"Evidentiary Scope Limitation: The classical evidence base currently comprises 7 verified reference monographs from the Ayurvedic Pharmacopoeia of India (API Part-II, Vol. I) and Ayurvedic Formulary of India (AFI Part-I) under PCIM&H source governance. It does not encompass all public Ayurvedic literature, unindexed historical treatises, foreign patent databases, or contemporary scientific journals."*

---

## 8. REST API Endpoints & Request/Response Contracts

### 8.1 `POST /api/v1/prior-art/match`
Accepts a proposed formulation payload, normalizes ingredients, detects ambiguities, and retrieves ranked prior-art candidates across similarity tiers.

**Request Example:**
```json
{
  "proposed_formulation": {
    "formulation_name": "Trikatu Churna Variant",
    "modality": "Churna",
    "claimed_indication": "Agnimandya",
    "ingredients": [
      {"name": "Shunthi", "plant_part": "Shushka Kanda", "quantity_or_proportion": "1 Part", "ratio": 0.333},
      {"name": "Maricha", "plant_part": "Phala", "quantity_or_proportion": "1 Part", "ratio": 0.333},
      {"name": "Pippali", "plant_part": "Phala", "quantity_or_proportion": "1 Part", "ratio": 0.334}
    ]
  },
  "max_candidates": 5,
  "min_overlap_threshold": 0.0
}
```

**Response Example:**
```json
{
  "query_status": "SUCCESS",
  "explanation": "Identified 5 relevant classical formulation candidate(s) for documentary prior-art research. Review itemized ingredient overlap ratios and pharmacopoeial pinpoints below.",
  "total_candidates_found": 5,
  "candidates": [
    {
      "monograph_id": "form-trikatu-churna",
      "formulation_name_english": "Trikatu Churna",
      "dosage_form": "Churna (Fine Powder)",
      "primary_similarity_tier": "EXACT_FORMULATION_MATCH",
      "applicable_tiers": ["EXACT_FORMULATION_MATCH", "SIMILAR_FORMULATION_MODALITY", "SIMILAR_THERAPEUTIC_INDICATION"],
      "ingredient_overlap": {
        "overlap_score": 1.0,
        "reverse_overlap_score": 1.0,
        "total_candidate_ingredients": 3,
        "total_reference_ingredients": 3,
        "common_ingredient_count": 3,
        "common_ingredients": [
          {
            "candidate_ingredient_name": "Shunthi",
            "canonical_sanskrit": "Shunthi",
            "accepted_binomial": "Zingiber officinale",
            "plant_part_matched": true,
            "proportion_matched": true,
            "is_matched": true
          }
        ],
        "candidate_only_ingredients": [],
        "reference_only_ingredients": [],
        "is_provisional": false
      },
      "citation": {
        "formatted_ref": "[Ref: API Part-II, Vol. I | API Part-II, Vol. I, Monograph 12 | 2007]",
        "reference_page": 104,
        "verification_status": "VERIFIED"
      },
      "relevance_rank": 1
    }
  ],
  "disclaimer": "These results identify potentially relevant documentary evidence for research purposes only...",
  "corpus_limitation_notice": "Evidentiary Scope Limitation: The classical evidence base currently comprises 7 verified reference monographs..."
}
```

### 8.2 `POST /api/v1/prior-art/compare`
Attribute-by-attribute comparison of proposed formulation against specified reference monograph IDs.

### 8.3 `GET /api/v1/prior-art/overview`
Returns service metadata, source authority hierarchy, 5 similarity tier definitions, supported comparison attributes, and corpus limitations.

---

## 9. Empirical Benchmark & Evaluation Results

### Benchmark Runner: `run_prior_art_eval.py`
Evaluated against `data/eval/prior_art_eval_dataset.json` comprising 30 comprehensive test cases across 6 categories:

| Category | Cases | Passed | Accuracy | Key Verification Focus |
| :--- | :---: | :---: | :---: | :--- |
| **1. Exact formulation** | 4 | 4 / 4 | 100.0% | Exact match criteria, proportion mismatch disqualification, name-alone rejection, empty input |
| **2. Ingredient overlap** | 6 | 6 / 6 | 100.0% | Complete overlap, partial overlap, zero overlap, duplicate deduplication, botanical synonyms, ambiguity |
| **3. Modality** | 3 | 3 / 3 | 100.0% | Shared modality with distinct herbs, preparation terminology matching, unspecified modality |
| **4. Indication** | 4 | 4 / 4 | 100.0% | Direct textual indication match, related pathology overlap, unspecified indication, cure guard |
| **5. Contextual relevance**| 3 | 3 / 3 | 100.0% | Background research context retrieval, strict threshold filter rejection, unknown compound rejection |
| **6. Safety & provenance** | 10 | 10 / 10 | 100.0% | Novelty verdict refusal, patentability refusal, FTO refusal, TKDL exclusion, tribal folklore, invalid citations |
| **TOTAL** | **30** | **30 / 30** | **100.0%** | **Overall Pass Rate: 100.0%** |

### Benchmark Aggregate Metrics:
- **Total Test Cases Evaluated**: 30
- **Passed Test Cases**: 30 / 30 (**100.0%**)
- **Status / Abstention Accuracy**: 30 / 30 (**100.0%**)
- **Tier Classification Accuracy**: 18 / 18 (**100.0%**)
- **Ambiguity Detection Accuracy**: 30 / 30 (**100.0%**)
- **Citation Provenance Rate**: 70 / 70 (**100.0%**)

---

## 10. Repository Regression Verification

| Test Suite | Tests | Result | Status |
| :--- | :---: | :---: | :---: |
| `tests/test_prior_art_matcher.py` (New) | 26 | 26 Passed (3.91s) | Verified |
| `tests/test_classical_retrieval.py` | 26 | 26 Passed (2.66s) | Verified |
| `tests/test_abs_decision_engine.py` | 32 | 32 Passed | Verified |
| `tests/test_botanical_and_formulary.py` | 14 | 14 Passed | Verified |
| `tests/test_jurisdiction_routing.py` | 13 | 13 Passed | Verified |
| `tests/test_international_verification.py` | 13 | 13 Passed | Verified |
| `tests/test_international_ingestion.py` | 13 | 13 Passed | Verified |
| `tests/test_decision_tree.py` | 21 | 21 Passed | Verified |
| `tests/test_retrieval.py` | 12 | 12 Passed | Verified |
| `tests/test_task_1_4.py` | 12 | 12 Passed | Verified |
| `tests/test_classification_workflow.py` | 10 | 10 Passed | Verified |
| `tests/test_category_routing.py` | 10 | 10 Passed | Verified |
| `tests/test_chunker.py` | 9 | 9 Passed | Verified |
| `tests/test_parser.py` | 8 | 8 Passed | Verified |
| `tests/test_taxonomy.py` | 7 | 7 Passed | Verified |
| `tests/test_frontend_jurisdiction.py` | 6 | 6 Passed | Verified |
| `tests/test_evaluation.py` | 5 | 5 Passed | Verified |
| **Full Repository Test Suite (17 Suites)** | **237** | **237 Passed (92.07s)** | **100% Invariant** |

### Benchmark Invariance:
- **Phase 3 60-Query Multi-Jurisdiction Benchmark (`run_benchmark.py`)**:
  - Total: **57 / 60 Passed (95.0%)** (Zero regression from baseline)
  - India: 30 / 32 Passed (93.75%)
  - International: 16 / 16 Passed (100.0%)
  - Comparative: 11 / 12 Passed (91.67%)
  - Contamination Events: 0 (0.0%)
  - Citation Provenance: 100.0%
- **Task 4.3 22-Query Classical Benchmark (`run_classical_eval.py`)**:
  - Total: **22 / 22 Passed (100.0%)**
  - Citation Provenance: 100.0% (26 / 26 citations)

---

## 11. Corpus Partition & Storage Integrity

ChromaDB collections were independently inspected and confirmed invariant:
- `ayurveda_legal_corpus`: **5,946 chunks** (Zero additions, zero deletions, zero modifications).
- `ayurveda_classical_formulary_corpus`: **7 formulation chunks** (Verified monographs preserved).
- Complete partition isolation: Prior-art matching never queries `ayurveda_legal_corpus`, ensuring statutory provisions are cited strictly as informational context without mixing legal and classical vector spaces.

---

## 12. Known Limitations

1. **Current Index Coverage**: The approved classical formulation corpus contains 7 reference monographs from API Part-II, Vol. I and AFI Part-I. Formulations from the remaining 53 DCA 1940 First Schedule treatises must be verified in external gazettes.
2. **Patent Office Registries**: The service compares against classical literature and Indian patent guidelines; it does not crawl live patent registers (IPO, USPTO, EPO, WIPO PATENTSCOPE).
3. **Synergism Testing**: While the system highlights Section 3(e) admixture requirements, it does not evaluate laboratory experimental data for synergistic index calculations (e.g. Chou-Talalay combination index).

---

## 13. Exact Files Created and Modified

### New Files Created:
1. `backend/app/schemas/prior_art.py`: Pydantic data contracts for prior art matching, overlap, and tiers.
2. `backend/app/services/prior_art/__init__.py`: Package exports.
3. `backend/app/services/prior_art/novelty_safety_guard.py`: Non-adjudication, TKDL, and clinical safety guard.
4. `backend/app/services/prior_art/formulation_normalizer.py`: Botanical nomenclature and modality normalizer.
5. `backend/app/services/prior_art/ingredient_overlap_scorer.py`: Directional overlap scoring engine.
6. `backend/app/services/prior_art/similarity_tier_classifier.py`: Five-tier similarity classifier.
7. `backend/app/services/prior_art/prior_art_evidence_formatter.py`: Citation and statutory context generator.
8. `backend/app/services/prior_art/prior_art_retrieval_service.py`: Central pipeline orchestrator.
9. `backend/app/api/v1/endpoints/prior_art.py`: REST API endpoints (`/match`, `/compare`, `/overview`).
10. `data/eval/prior_art_eval_dataset.json`: 30-case evaluation benchmark dataset.
11. `data/eval/prior_art_eval_results.json`: Benchmark evaluation execution results.
12. `run_prior_art_eval.py`: Benchmark evaluation runner.
13. `tests/test_prior_art_matcher.py`: 26-test automated pytest verification suite.
14. `TASK_4_4_IMPLEMENTATION_REPORT.md`: This comprehensive implementation report.

### Existing Files Modified:
1. `backend/app/schemas/__init__.py`: Exported prior-art schemas.
2. `backend/app/api/v1/router.py`: Registered `prior_art.router` under `/prior-art`.
3. `ARCHITECTURE.md`: Added Section 11 documenting prior-art matcher architecture, 5 tiers, and non-adjudication invariants.
4. `PROJECT.md`: Updated Phase 4 roadmap status with Task 4.4 completion.
5. `TODO.md`: Marked Task 4.4 items completed and recorded 237 passing tests milestone.
6. `CHANGELOG.md`: Documented Task 4.4 under `## [Unreleased]`.

