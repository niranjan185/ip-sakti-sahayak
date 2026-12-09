# Task 4.2 Remediation Report — Citation Identity, Statutory Foreign-Control Classification, and Amended Section 6 Patent Pathways

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 4 — Access & Benefit-Sharing (ABS) Decision Engine (Task 4.2 Remediation)  
**Status:** Complete & Fully Verified  
**Date:** 2026-11-04  
**Audit Reference:** [`TASK_4_2_INDEPENDENT_AUDIT.md`](file:///d:/projects/ip-sakti-sahayak/TASK_4_2_INDEPENDENT_AUDIT.md)  
**Verification Standard:** Biological Diversity Act, 2002 as amended by Act 10 of 2023, Biological Diversity Rules (2004/2024), indexed corpus chunks (`data/processed/structural_chunks/`), live ChromaDB vector indexes, and reproducible test/benchmark runners.

---

## 1. Citation ID Defect and Correction Evidence

### The Defect
In the initial Task 4.2 implementation, [`backend/app/services/abs/decision_engine.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/abs/decision_engine.py), the statutory citation dictionary `CITATIONS` defined tags with a hyphenated document identifier:
`"[Ref: doc-the_biological_diversity_act_with-amendment-2023 | Section X | v2023 | INDIA]"`

However, the canonical document identifier cataloged in [`data/corpus_manifest.json`](file:///d:/projects/ip-sakti-sahayak/data/corpus_manifest.json), structural chunk files (`data/processed/structural_chunks/`), and ChromaDB persistent storage is:
`"doc-the_biological_diversity_act_with_amendment_2023"` (with underscores in `with_amendment`).

When ABS citation tags were verified by [`CitationVerifier`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/verification/citation.py), the verifier strictly enforced document identity matching (`doc_id_norm in chunk_by_doc`). Because `"doc-the_biological_diversity_act_with-amendment-2023" != "doc-the_biological_diversity_act_with_amendment_2023"`, `CitationVerifier` flagged `document_identity_mismatch`, reporting that the document was not found in active retrieved evidence.

### The Remediation
1. **Canonical Identifier Replaced:** All citations in `backend/app/services/abs/decision_engine.py` were corrected to use the exact canonical identifier `doc-the_biological_diversity_act_with_amendment_2023`.
2. **Corpus and Verifier Invariance:** The canonical corpus ID was untouched, `CitationVerifier` was neither bypassed nor weakened, and no aliases were introduced.
3. **Automated Regression Verification:**
   - Authored test `test_citation_verifier_with_abs_canonical_citation` in [`tests/test_abs_decision_engine.py`](file:///d:/projects/ip-sakti-sahayak/tests/test_abs_decision_engine.py). It reconstructs a real retrieved chunk from `data/processed/structural_chunks/doc-the_biological_diversity_act_with-amendment-2023_chunks.json` and evaluates `CITATIONS["bda_sec_3"]` through `CitationVerifier`. Result: **100% verified** (`total_citations=1, verified_citations=1, unbacked=[], mismatches=[]`).
   - Authored test `test_citation_verifier_rejects_hyphenated_or_invalid_doc_id` in [`tests/test_abs_decision_engine.py`](file:///d:/projects/ip-sakti-sahayak/tests/test_abs_decision_engine.py). It passes a hyphenated tag and verifies that `CitationVerifier` continues to reject invalid tags with `document_identity_mismatch` (`verified=0, unbacked=1`).

---

## 2. Section 3(2)(c)(ii) Amended Control-Standard Implementation

### Statutory Authority & Comparative Legal Text
Under Section 5 of the Biological Diversity (Amendment) Act, 2023 (Act No. 10 of 2023, chunk `doc-2023_10-sec-5`), the 2002 Act wording was explicitly substituted:

> **2002 Act Text (Superseded):**  
> *"incorporated or registered in India under any law for the time being in force which has any non-Indian participation in its share capital or management."*

> **2023 Amendment Act Text (Active Law):**  
> *"incorporated or registered in India under any law for the time being in force, which is controlled by a foreigner within the meaning of clause (27) of section 2 of the Companies Act, 2013."*

### Companies Act, 2013 Section 2(27) Control Standard
Section 2(27) of the Companies Act, 2013 defines control:
> *"control shall include the right to appoint majority of the directors or to control the management or policy decisions exercisable by a person or persons acting individually or in concert, directly or indirectly, including by virtue of their shareholding or management rights or shareholders agreements or voting agreements or in any other manner."*

### Implemented Deterministic Logic in `evaluate_applicant()`
The engine in [`backend/app/services/abs/decision_engine.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/abs/decision_engine.py) was rewritten to enforce this statutory control standard rather than treating any minority foreign equity as automatically conferring Section 3(2) status:

1. **Foreign Statutory Control Adequately Established:**
   - Evaluates `is_controlled_by_foreigner is True`, `has_foreign_board_majority is True` (right to appoint majority of directors), or `has_foreign_policy_control is True` (control over management/policy decisions).
   - **Determination:** Classified conclusively as **Section 3(2)(c)(ii)** (NBA jurisdiction).
2. **Foreign Equity Exists, But Statutory Control Verified as Absent:**
   - Evaluates an Indian company with foreign shareholding (e.g. 26% minority equity) where `is_controlled_by_foreigner is False`, `has_foreign_board_majority is False`, and `has_foreign_policy_control is False`.
   - **Determination:** Classified conclusively as **Section 7** (SBB jurisdiction). Under Act 10 of 2023, foreign shareholding without statutory control does not subject an Indian company to NBA jurisdiction.
3. **Foreign Equity Present, But Statutory Control Unverified:**
   - Evaluates an Indian company with foreign shareholding where control fields are omitted (`None`).
   - **Determination:** Returns `is_section_3_2_entity = None` with **`CLARIFICATION_REQUIRED`**, asking whether foreign shareholders hold control over majority directors or policy decisions under Section 2(27) of the Companies Act, 2013.
4. **Foreign Management Participation Present, But Statutory Control Ambiguous:**
   - Evaluates an Indian company with foreign management participation (`has_foreign_control_or_management is True`), but statutory control is unverified (`is_ctrl is not True`).
   - **Determination:** Returns `is_section_3_2_entity = None` with **`CLARIFICATION_REQUIRED`**, requesting clarification on whether foreign participants hold majority board control or policy decision control.
5. **100% Domestic Indian Ownership & Management:**
   - Verified 100% Indian capital and management with no foreign participation or control.
   - **Determination:** Conclusively classified as **Section 7** (SBB jurisdiction).
6. **Completely Unknown Ownership/Control Information:**
   - Returns `is_section_3_2_entity = None` with **`CLARIFICATION_REQUIRED`**.

---

## 3. Section 6(1), 6(1A), and 6(1B) Implementation Details

### Statutory Evolution & Structural Bifurcation
Under Section 8 of the Biological Diversity (Amendment) Act, 2023 (chunk `doc-2023_10-sec-8`) and Rule 16 of the Biological Diversity Rules, 2024 (chunk `doc-bd_rules-en-rule-16`), Section 6 was structurally overhauled into three discrete regimes:

```
                            ┌───────────────────────────────────────────────┐
                            │    Intellectual Property / Patent Activity    │
                            └───────────────────────┬───────────────────────┘
                                                    │
                        ┌───────────────────────────┴───────────────────────────┐
                        ▼                                                       ▼
        ┌───────────────────────────────┐                       ┌───────────────────────────────┐
        │   Section 3(2) Applicants    │                       │     Section 7 Applicants      │
        │    (Foreign Nationals, NRIs,  │                       │   (Resident Indian Citizens,  │
        │    Foreign Entities, Foreign- │                       │   100% Domestic Companies,    │
        │    Controlled Indian Cos)     │                       │   Domestic with No Control)   │
        └───────────────┬───────────────┘                       └───────────────┬───────────────┘
                        │                                                       │
                        ▼                                       ┌───────────────┴───────────────┐
         ┌─────────────────────────────┐                        ▼                               ▼
         │  Section 6(1) & Rule 16(1)  │         ┌─────────────────────────────┐ ┌─────────────────────────────┐
         │  Form 7 (Form III) Approval │         │ Section 6(1A) & Rule 16(2)  │ │ Section 6(1B) & Rule 16(3)  │
         │  - Mandatory PRIOR APPROVAL │         │ Form 8 Registration         │ │ Form 9 Prior Approval       │
         │  - BEFORE patent grant      │         │ - Mandatory REGISTRATION    │ │ - Mandatory PRIOR APPROVAL  │
         │  - Fee: Rs. 5k / 10k        │         │ - BEFORE patent grant       │ │ - AT COMMERCIALISATION      │
         │  - Intimate within 45 days  │         │ - No pre-grant approval     │ │ - Fee: Rs. 5k / 10k         │
         └─────────────────────────────┘         │ - Fee: Rs. 2k / 5k          │ │ - Mutually Agreed Terms     │
                                                 │ - Intimate within 45 days   │ └─────────────────────────────┘
                                                 └─────────────────────────────┘
```

### Implemented Decision Logic in `evaluate_pathways()`

1. **Section 3(2) Applicants Applying for IPR:**
   - **Governing Law:** Section 6(1) of BDA read with Rule 16(1) of BD Rules, 2024.
   - **Pathway Name:** `"NBA Prior Approval for IPR (Form 7 / Form III: Section 6(1))"`
   - **Required Form:** `"Form 7"` (or Form III under 2004 Rules).
   - **Timing Requirement:** Mandatory **prior approval before the grant** of intellectual property rights by the patent office. Intimation of grant within 45 days.
   - **Decision State:** `POTENTIAL_FORM_III`.
2. **Section 7 Domestic Indian Applicants Applying for IPR (Pre-Grant Stage):**
   - **Governing Law:** Section 6(1A) of BDA (as inserted by Act 10 of 2023) read with Rule 16(2) of BD Rules, 2024.
   - **Pathway Name:** `"NBA Registration for Intellectual Property Rights (Form 8: Section 6(1A))"`
   - **Required Form:** `"Form 8"`.
   - **Timing Requirement:** Mandatory **registration before the grant** of the patent. Substantive prior approval is *not* required at the application or grant stage for domestic applicants; intimation of grant within 45 days.
   - **Decision State:** `POTENTIAL_SECTION_6_1A_REGISTRATION`.
3. **Section 7 Domestic Indian Applicants Commercialising Patented Inventions (Commercialisation Stage):**
   - **Governing Law:** Section 6(1B) of BDA (as inserted by Act 10 of 2023) read with Rule 16(3) of BD Rules, 2024.
   - **Pathway Name:** `"NBA Commercialisation Approval for Patented Inventions (Form 9: Section 6(1B))"`
   - **Required Form:** `"Form 9"`.
   - **Timing Requirement:** Mandatory **prior approval at the time of commercialisation** of the patented product or process under Mutually Agreed Terms (MAT).
   - **Decision State:** `POTENTIAL_SECTION_6_1B_APPROVAL` (or `MULTIPLE_PATHWAYS` when concurrent with registration/SBB intimation).
4. **Concurrent Section 7 SBB Intimation:**
   - If a domestic entity commercialises a patented product manufactured from wild biological resources, it triggers:
     - Form 8 (Section 6(1A) Registration before patent grant)
     - Form 9 (Section 6(1B) Commercialisation approval for patent)
     - SBB Section 7 Prior Intimation (for obtaining/accessing the biological resource for commercial manufacture)
   - All three pathways coexist under `MULTIPLE_PATHWAYS` without conflict or suppression.

---

## 4. Exact Statutory Source Documents and Supporting Chunk IDs

| Provision | Source Enactment / Notification | Document ID | Chunk ID | Relevant Statutory Language in Corpus |
|:---|:---|:---|:---|:---|
| **Section 3(2)(c)(ii)** | Biological Diversity (Amendment) Act, 2023 (Act No. 10 of 2023) | `doc-2023_10` | `doc-2023_10-sec-5` | *"which is controlled by a foreigner within the meaning of clause (27) of section 2 of the Companies Act, 2013."* |
| **Section 6(1)** | Biological Diversity (Amendment) Act, 2023 | `doc-2023_10` | `doc-2023_10-sec-8` | *"Any person or entity covered under sub-section (2) of section 3 applying for an intellectual property right... shall obtain prior approval of the National Biodiversity Authority before grant of such intellectual property rights."* |
| **Section 6(1A)** | Biological Diversity (Amendment) Act, 2023 | `doc-2023_10` | `doc-2023_10-sec-8` | *"Any person covered under section 7 applying for any intellectual property right... shall register with the National Biodiversity Authority before grant of such intellectual property rights."* |
| **Section 6(1B)** | Biological Diversity (Amendment) Act, 2023 | `doc-2023_10` | `doc-2023_10-sec-8` | *"Any person covered under section 7 who has obtained intellectual property right... shall obtain prior approval of the National Biodiversity Authority at the time of commercialisation."* |
| **Section 7** | Biological Diversity (Amendment) Act, 2023 | `doc-2023_10` | `doc-2023_10-sec-9` | *"No person, other than the person covered under sub-section (2) of section 3, shall access any biological resource and its associated knowledge for commercial utilisation, without giving prior intimation to the concerned State Biodiversity Board..."* |
| **Section 7(2)** | Biological Diversity (Amendment) Act, 2023 | `doc-2023_10` | `doc-2023_10-sec-9` | *"In the case of cultivated medicinal plants, the exemption under sub-section (1) shall be available only if a certificate of origin is obtained from the Biodiversity Management Committee in such manner as may be prescribed."* |
| **Section 19(2) & (2A)** | Biological Diversity (Amendment) Act, 2023 | `doc-2023_10` | `doc-2023_10-sec-17` | *"Any person referred to in sub-section (1A) of section 6 shall register with the National Biodiversity Authority at the time of making application... and persons referred to in sub-section (1B) of section 6 shall obtain prior approval from the National Biodiversity Authority at the time of commercialisation."* |
| **Rule 16(1) (Form 7)** | Biological Diversity Rules, 2024 (MoEFCC S.O. 4596(E)) | `doc-bd_rules` | `doc-bd_rules-en-rule-16` | *"Any person referred to in sub-section (2) of section 3 of the Act, applying for any intellectual property rights... on the web portal of the Authority in Form 7... shall seek prior approval of the Authority, before grant of intellectual property rights..."* |
| **Rule 16(2) (Form 8)** | Biological Diversity Rules, 2024 | `doc-bd_rules` | `doc-bd_rules-en-rule-16` | *"any person referred to in under section 7 of the Act, applying for any intellectual property rights... shall register on the web portal of the Authority in Form 8... before grant of such intellectual property rights..."* |
| **Rule 16(3) (Form 9)** | Biological Diversity Rules, 2024 | `doc-bd_rules` | `doc-bd_rules-en-rule-16` | *"at the time of commercialisation of the intellectual property rights... the applicant shall obtain prior approval by applying on the web portal of the Authority in Form 9."* |
| **Rule 19 (Form 11A / 12)** | Biological Diversity (Amendment) Rules, 2024 | `doc-amendmentbd_rules` | `doc-amendmentbd_rules-en-rule-19` | *"An application for obtaining certificate of origin under sub-section 2 of section 7 of the Act shall be made to the Biodiversity Management Committee along with the fee in Form 11A on web portal... certificate of origin shall be generated in the web portal in the Form '12'."* |

---

## 5. New Tests and Actual Execution Results

In [`tests/test_abs_decision_engine.py`](file:///d:/projects/ip-sakti-sahayak/tests/test_abs_decision_engine.py), the test suite was expanded from 23 to **32 comprehensive automated tests** directly addressing all remediation criteria:

| Test Name | Category | Scope / Test Condition | Result |
|:---|:---|:---|:---:|
| `test_applicant_foreign_national_is_section_3_2` | Section 3(2)(a) | Foreign citizen natural person | **PASSED** |
| `test_applicant_nri_is_section_3_2` | Section 3(2)(b) | Non-Resident Indian under FEMA/IT Act | **PASSED** |
| `test_applicant_indian_resident_is_section_7` | Section 7 | Resident Indian citizen | **PASSED** |
| `test_applicant_foreign_incorporated_entity_is_section_3_2` | Section 3(2)(c)(i) | Foreign-registered company | **PASSED** |
| `test_applicant_indian_company_foreign_shareholding_without_control_is_section_7` | Section 3(2)(c)(ii) vs 7 | 26% foreign equity but verified NO statutory control under Companies Act 2(27) -> Section 7 | **PASSED** |
| `test_applicant_indian_company_foreign_shareholding_unverified_control_triggers_clarification` | Section 3(2)(c)(ii) | Foreign equity with unverified control -> `CLARIFICATION_REQUIRED` | **PASSED** |
| `test_applicant_indian_company_foreign_management_participation_unverified_control_triggers_clarification` | Section 3(2)(c)(ii) | Foreign management participation with ambiguous control -> `CLARIFICATION_REQUIRED` | **PASSED** |
| `test_applicant_indian_company_with_board_majority_control_is_section_3_2` | Section 3(2)(c)(ii) | Right to appoint majority of directors -> Section 3(2)(c)(ii) | **PASSED** |
| `test_applicant_indian_company_with_policy_control_is_section_3_2` | Section 3(2)(c)(ii) | Control over management or policy decisions -> Section 3(2)(c)(ii) | **PASSED** |
| `test_applicant_indian_company_100_percent_domestic_is_section_7` | Section 7 | 100% domestic Indian ownership & management | **PASSED** |
| `test_applicant_missing_ownership_and_control_triggers_clarification` | Safety Guard | Missing ownership/control info -> `CLARIFICATION_REQUIRED` | **PASSED** |
| `test_form_i_for_section_3_2_biological_access` | Form I | Section 3(2) biological resource access | **PASSED** |
| `test_form_ii_transfer_research_results` | Form II | Research transfer to foreign party | **PASSED** |
| `test_patent_section_3_2_foreign_applicant_requires_form_7_approval` | Section 6(1) | Foreign entity patent filing -> Form 7 approval before grant | **PASSED** |
| `test_patent_section_7_domestic_applicant_requires_form_8_registration` | Section 6(1A) | Domestic entity patent filing without commercialisation -> Form 8 registration before grant | **PASSED** |
| `test_patent_domestic_applicant_incomplete_classification_triggers_clarification` | Section 6 Safety | Domestic applicant with incomplete classification halts with clarification | **PASSED** |
| `test_patent_domestic_applicant_approaching_commercialisation` | Section 6(1A) + 6(1B) | Domestic entity filing patent AND commercialising -> Form 8, Form 9, and SBB Sec 7 (`MULTIPLE_PATHWAYS`) | **PASSED** |
| `test_patent_foreign_applicant_cultivated_resource_still_requires_form_7` | Section 6 Invariant | Foreign applicant using cultivated resource still requires Form 7 | **PASSED** |
| `test_form_iv_third_party_transfer` | Form IV | Third-party transfer by approval holder | **PASSED** |
| `test_sbb_section_7_indian_commercial_utilization` | Section 7 | Domestic entity commercial use -> SBB prior intimation | **PASSED** |
| `test_cultivated_resource_with_form_12_exemption` | Section 7(2) Exemption | Cultivated plant with BMC Form 12 certificate is exempt from SBB | **PASSED** |
| `test_cultivated_resource_without_certificate_triggers_clarification` | Section 7(2) Safety | Cultivated plant without Form 12 certificate halts with clarification | **PASSED** |
| `test_foreign_entity_cultivated_resource_still_requires_form_i` | Exemption Boundary | Foreign entity with cultivated resource still requires Form I | **PASSED** |
| `test_registered_ayush_practitioner_exemption` | Section 7 Proviso | Registered AYUSH practitioner local dispensing exempt from SBB | **PASSED** |
| `test_botanical_ambiguity_brahmi_triggers_clarification` | Botanical Disambiguation | Unspecified *Brahmi* triggers multi-taxa clarification prompt | **PASSED** |
| `test_botanical_ambiguity_resolved_when_binomial_specified` | Botanical Disambiguation | Specifying *Bacopa monnieri* resolves ambiguity cleanly | **PASSED** |
| `test_non_calculation_guard_rejects_monetary_query` | Non-Calculation Guard | Rejects monetary calculation query citing Sec 21 / Rule 20 | **PASSED** |
| `test_evidentiary_gaps_disclose_unindexed_state_sbb_rules` | Evidentiary Transparency | Transparently discloses unindexed State SBB rules gap | **PASSED** |
| `test_citation_verifier_with_abs_canonical_citation` | Citation Provenance | Canonical BDA citation resolves and verifies against real chunk | **PASSED** |
| `test_citation_verifier_rejects_hyphenated_or_invalid_doc_id` | Citation Safety | Verifies that defective hyphenated tag is rejected | **PASSED** |
| `test_api_abs_overview_endpoint` | API Contract | `GET /overview` returns canonical Form I, II, 7, 8, 9, IV, SBB Sec 7 | **PASSED** |
| `test_api_abs_assess_endpoint` | API Contract | `POST /assess` end-to-end payload execution | **PASSED** |

Execution time: **32 passed in 2.33s**.

---

## 6. Full Repository Regression Results

The complete test suite across all 15 test suites was executed using `python run_tests.py "tests"`:

```
============================= test session starts =============================
platform win32 -- Python 3.13.0, pytest-7.4.3, pluggy-1.6.0
rootdir: D:\projects\ip-sakti-sahayak
plugins: anyio-4.15.1, asyncio-0.21.1
asyncio: mode=Mode.STRICT
collected 185 items

tests\test_abs_decision_engine.py ................................       [ 17%]
tests\test_botanical_and_formulary.py ..............                     [ 24%]
tests\test_category_routing.py ..........                                [ 30%]
tests\test_chunker.py .........                                          [ 35%]
tests\test_classification_workflow.py ..........                         [ 40%]
tests\test_decision_tree.py .....................                        [ 51%]
tests\test_evaluation.py .....                                           [ 54%]
tests\test_frontend_jurisdiction.py ......                               [ 57%]
tests\test_international_ingestion.py .............                      [ 64%]
tests\test_international_verification.py .............                   [ 71%]
tests\test_jurisdiction_routing.py .............                         [ 78%]
tests\test_parser.py ........                                            [ 83%]
tests\test_retrieval.py ............                                     [ 89%]
tests\test_task_1_4.py ............                                      [ 96%]
tests\test_taxonomy.py .......                                           [100%]

======================= 185 passed in 141.60s (0:02:21) =======================
```

**Total Pass Rate:** **100% (185/185 tests passed, 0 failures, 0 errors)**.

---

## 7. Original 60-Query Benchmark Results and Comparison

The multi-jurisdiction benchmark runner ([`run_benchmark.py`](file:///d:/projects/ip-sakti-sahayak/run_benchmark.py)) was executed against [`data/eval/benchmark_dataset.json`](file:///d:/projects/ip-sakti-sahayak/data/eval/benchmark_dataset.json) without changing any queries, expected results, categories, or evaluator criteria:

```
==========================================================================
                       AGGREGATE BENCHMARK METRICS                        
==========================================================================
  Benchmark Version:                 2.0.0
  Timestamp:                         2026-11-04T15:36:18.320908+00:00
  Total Queries Evaluated:           60
  Supported (In-Corpus) Queries:     45
  Abstention (Out/Gap) Queries:      15
  Passed Queries:                    57 / 60
--------------------------------------------------------------------------
  Overall Pass Rate:                 95.0%
  Retrieval Recall@1:                82.22%
  Retrieval Recall@5:                93.33%
  Retrieval Recall@10:               93.33%
  Mean Reciprocal Rank (MRR):        0.8778
  Citation Provenance Accuracy:      100.0%
  True Positive Abstention Rate:     100.0%
  False Abstention Rate (Error):     0.0%
  Total Contamination Events:        0 (Rate: 0.0%)
==========================================================================
                 METRICS BREAKDOWN BY JURISDICTION MODE                   
==========================================================================
  [INDIA] (32 queries)
    - Pass Rate:            93.75% (30/32)
    - Recall@1 / @5 / @10:  81.82% / 90.91% / 90.91%
    - MRR:                  0.8561
    - Citation Provenance:  100.0%
    - TP Abstention Rate:   100.0%
    - Contamination Events: 0 (0.0%)

  [INTERNATIONAL] (16 queries)
    - Pass Rate:            100.0% (16/16)
    - Recall@1 / @5 / @10:  92.31% / 100.0% / 100.0%
    - MRR:                  0.9615
    - Citation Provenance:  100.0%
    - TP Abstention Rate:   100.0%
    - Contamination Events: 0 (0.0%)

  [COMPARATIVE] (12 queries)
    - Pass Rate:            91.67% (11/12)
    - Recall@1 / @5 / @10:  70.0% / 90.0% / 90.0%
    - MRR:                  0.8167
    - Citation Provenance:  100.0%
    - TP Abstention Rate:   100.0%
    - Contamination Events: 0 (0.0%)
    - Dual Partition Cov.:  90.0%
```

### Empirical Baseline Comparison Matrix

| Evaluation Dimension | Established Phase 3 Baseline (ADR-010) | Task 4.2 Post-Remediation | Invariance / Status |
|:---|:---:|:---:|:---:|
| **Total Benchmark Queries** | 60 | 60 | Identical |
| **Overall Pass Rate** | **95.0%** (57/60) | **95.0%** (57/60) | **Zero Regressions** |
| **India Mode (32 Queries)** | **93.75%** (30/32) | **93.75%** (30/32) | **Zero Regressions** |
| **International Mode (16 Queries)** | **100.0%** (16/16) | **100.0%** (16/16) | **Zero Regressions** |
| **Comparative Mode (12 Queries)** | **91.67%** (11/12) | **91.67%** (11/12) | **Zero Regressions** |
| **Known Retrieval Bounds** | BM-06, BM-15, BM-COMP-09 | BM-06, BM-15, BM-COMP-09 | Preserved Stable Bounds |
| **Citation Provenance Accuracy** | 100.0% | 100.0% | Zero Hallucinations |
| **Cross-Jurisdiction Contamination** | 0 events (0.0%) | 0 events (0.0%) | Strict Isolation |
| **True Positive Abstention** | 100.0% | 100.0% | Perfect Safety Abstention |

---

## 8. Corpus and Repository Integrity Verification

- **`ayurveda_legal_corpus`:** **5,946 chunks** (100% intact, zero chunks added, modified, or deleted).
- **`ayurveda_classical_formulary_corpus`:** **7 chunks** (100% intact, zero chunks added, modified, or deleted).
- **Manifest Provenance:** SHA-256 hashes and document entries in [`data/corpus_manifest.json`](file:///d:/projects/ip-sakti-sahayak/data/corpus_manifest.json) remain untouched.
- **Scope Discipline:** No code, schemas, or endpoints for Task 4.3 (Classical Retrieval Service) or Task 4.4 (Prior-Art Matcher) were created.

---

## 9. Files Changed During Remediation

1. [`backend/app/schemas/abs.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/schemas/abs.py):
   - Added `is_controlled_by_foreigner`, `has_foreign_board_majority`, and `has_foreign_policy_control` fields to `ApplicantInfo`.
   - Added `POTENTIAL_SECTION_6_1A_REGISTRATION` and `POTENTIAL_SECTION_6_1B_APPROVAL` to `ABSDecisionState`.
2. [`backend/app/services/abs/decision_engine.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/abs/decision_engine.py):
   - Corrected all hyphenated citation identifiers to `doc-the_biological_diversity_act_with_amendment_2023`.
   - Added citations for `bda_sec_6_1a` (`doc-2023_10 | Section 8`) and `rules_rule_16` (`doc-bd_rules | Rule 16`).
   - Implemented Companies Act 2013 Section 2(27) statutory control standard in `evaluate_applicant()`.
   - Implemented amended Section 6 patent pathways (Form 7 approval for Section 3(2); Form 8 registration and Form 9 commercialisation approval for Section 7).
3. [`backend/app/api/v1/endpoints/abs.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/api/v1/endpoints/abs.py):
   - Updated `GET /overview` to reflect Form I, II, 7 (Form III), 8 (Section 6(1A) Registration), 9 (Section 6(1B) Commercialisation Approval), IV, and SBB Section 7 intimation.
4. [`tests/test_abs_decision_engine.py`](file:///d:/projects/ip-sakti-sahayak/tests/test_abs_decision_engine.py):
   - Expanded test suite from 23 to 32 tests covering Section 3(2)(c)(ii) control evaluations, Section 6(1A)/6(1B) domestic pathways, and real `CitationVerifier` regression assertions.
5. [`scratch/test_audit_edge_cases.py`](file:///d:/projects/ip-sakti-sahayak/scratch/test_audit_edge_cases.py):
   - Updated the 12 edge cases to reflect the amended 2023 statutory control and patent standards (100% passing).
6. [`TASK_4_2_REMEDIATION_REPORT.md`](file:///d:/projects/ip-sakti-sahayak/TASK_4_2_REMEDIATION_REPORT.md):
   - Authored this formal remediation completion report.

---

## 10. Remaining Legal Evidence Gaps and Limitations

1. **Companies Act, 2013 Text Confinement:**
   - Section 2(27) of the Companies Act, 2013 is an external statute referenced by BDA 2023 (`doc-2023_10-sec-5`). The core legal vector index contains the BDA reference but not the full Companies Act enactment. The engine therefore evaluates specific factual representations of control (appointment of majority directors, management/policy control) and safely requests clarification when control cannot be determined.
2. **State Biodiversity Board (SBB) Specific Rules:**
   - State-level procedural regulations, fee schedules, and state-specific intimation forms for the 28 State Biodiversity Boards remain unindexed. The engine transparently outputs an evidentiary gap disclosure whenever Section 7 domestic commercial utilization is triggered.
3. **Section 40 NTAC Schedule Item-Level Indexing:**
   - The central gazette notification enumerating the 421 exempt commodity species remains cataloged as an external reference rather than an itemized vector index. The engine safely abstains from declaring blanket commodity exemptions and notes this evidentiary limitation.

---

### Remediation Sign-Off
All confirmed defects and statutory nuances identified in `TASK_4_2_INDEPENDENT_AUDIT.md` have been resolved with mathematical and statutory precision. Task 4.2 is fully completed, verified, and ready for **Task 4.3 — Classical Formulation & Traditional Knowledge Retrieval Service**.

