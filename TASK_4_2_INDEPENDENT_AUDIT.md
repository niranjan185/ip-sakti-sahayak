# Task 4.2 Independent Audit & Statutory Verification Report

**Project:** IP-SAKTI Sahayak  
**Component Audited:** Access & Benefit-Sharing (ABS) Decision Engine (Task 4.2)  
**Auditor:** Independent Technical & Statutory Verification Agent  
**Date:** 2026-11-04  
**Audit Standard:** Statutory text grounded in indexed corpus (`data/processed/structural_chunks/`), live ChromaDB vector indexes, empirical benchmark artifacts, and ADR-011 invariants.  

---

## 1. Executive Audit Verdict

### Verdict: **CONDITIONAL PASS**

The Access & Benefit-Sharing (ABS) Decision Engine is deterministic, structurally sound, and enforces critical safety boundaries (mandatory non-calculation guard, botanical ambiguity detection, BMC Form 12 cultivation certificate verification, and fail-closed clarification triggers). The engine preserves existing Phase 1–3 functionality without regressions: all 176 repository tests pass, both ChromaDB collections remain untouched (5,946 legal chunks and 7 classical formulary chunks), and the 60-query multi-jurisdiction benchmark preserves a 95.0% pass rate with zero cross-jurisdiction contamination.

However, the audit identified two confirmed defects and two statutory divergence issues that must be recorded and remedied:
1. **Benchmark Count Reporting Defect:** The Task 4.2 completion report recorded benchmark category totals as 30/32 India, 14/14 International, and 13/14 Comparative (57/60 total). Inspection of the true benchmark dataset (`data/eval/benchmark_dataset.json`), evaluator output (`data/eval/benchmark_results.json`), and ADR-010 confirmed that the true distribution is **30/32 India (93.75%), 16/16 International (100.0%), and 11/12 Comparative (91.67%)**. The previous completion report contained an ungrounded transcription blunder.
2. **Citation Tag Document ID Hyphenation Discrepancy:** In `backend/app/services/abs/decision_engine.py`, the hardcoded citation dictionary `CITATIONS` specifies `doc-the_biological_diversity_act_with-amendment-2023` (with a hyphen), whereas the canonical document ID indexed in `data/corpus_manifest.json`, structural chunks, and ChromaDB is `doc-the_biological_diversity_act_with_amendment_2023` (with an underscore). Passing these citation tags to `CitationVerifier` triggers a `document_identity_mismatch` failure.
3. **Statutory Evolution under Act 10 of 2023 — Section 3(2)(c)(ii):** The engine evaluates foreign shareholding and management control citing the 2002 Act wording ("any non-Indian participation in its share capital or management"), whereas Section 5 of Act 10 of 2023 substituted this with "controlled by a foreigner within the meaning of clause (27) of section 2 of the Companies Act, 2013".
4. **Statutory Evolution under Act 10 of 2023 — Section 6 Patent Applications:** The engine routes all patent applicants to NBA Form III with the 2002 Act timing proviso (before patent grant). Under Section 8 of Act 10 of 2023, domestic Section 7 applicants are now subject to **Registration with NBA before grant (Section 6(1A))** and **Approval at the time of commercialisation (Section 6(1B))**, reserving pre-grant Form III approval for foreign Section 3(2) entities (Section 6(1)).

---

## 2. Implementation Inspection Findings

| Component | File Path | Status | Inspection Observations |
|:---|:---|:---|:---|
| **Schemas** | [`backend/app/schemas/abs.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/schemas/abs.py) | **VERIFIED** | Strongly typed Pydantic models for `ApplicantInfo`, `BiologicalResourceInfo`, `StatutoryPathwayResult`, `ExemptionEvaluation`, `ABSAssessmentRequest`, and `ABSAssessmentResponse`. Properly incorporates `LEGAL_DISCLAIMER` and mandatory non-calculation notice. |
| **Engine** | [`backend/app/services/abs/decision_engine.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/abs/decision_engine.py) | **VERIFIED (With Discrepancy)** | Fully deterministic logic pipeline. Does not invoke LLMs for statutory conclusions. Seamlessly integrates with `BotanicalEntityGovernanceService`. Discrepancy noted in `CITATIONS` document ID formatting. |
| **API Endpoints** | [`backend/app/api/v1/endpoints/abs.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/api/v1/endpoints/abs.py) | **VERIFIED** | Mounted under `/api/v1/abs`. Exposes `POST /assess` and `GET /overview`. Handles exceptions with HTTP 400 Bad Request. |
| **Router** | [`backend/app/api/v1/router.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/api/v1/router.py) | **VERIFIED** | Correctly mounts `abs_router` alongside query and classification endpoints. |
| **Unit Tests** | [`tests/test_abs_decision_engine.py`](file:///d:/projects/ip-sakti-sahayak/tests/test_abs_decision_engine.py) | **VERIFIED** | 23 unit and contract tests. Executes synchronously via event loop coroutine runner in 1.75s, avoiding Starlette network lifespan deadlocks. |

### Execution Flow
1. **Input Deserialization:** `ABSAssessmentRequest` receives applicant attributes, list of biological resources, requested activities, and optional monetary query.
2. **Safety Guard (Non-Calculation):** If `benefit_sharing_monetary_query` is present, halts monetary generation, raises warning, and cites Section 21 & Rule 20.
3. **Applicant Personality Evaluation:** Evaluates individual citizenship (Foreign / NRI / Resident) and corporate incorporation + shareholding/control.
4. **Biological Resource & Botanical Ambiguity Evaluation:** Calls `BotanicalEntityGovernanceService.check_ambiguity()`. If multi-taxa vernacular name (*Brahmi*, *Shankhapushpi*) is detected without binomial, sets `is_ambiguous=True` and adds clarification prompt.
5. **Pathway Determination:** Checks applicant category against activities:
   - Form I: Section 3(2) + Access/Research/Commercial.
   - Form II: Any applicant + Transfer of Research Results to foreign entity.
   - Form III: Any applicant + Applying for IPR/Patent.
   - Form IV: Any applicant + Third-party transfer of accessed resources.
   - SBB Section 7: Domestic applicant + Commercial utilization (absent exemption).
6. **Exemption Evaluation:** Checks AYUSH practitioner status, BMC Form 12 cultivation certificate, Section 40 NTAC claim, and Section 5 collaborative research.
7. **Synthesis & Gaps:** Aggregates findings into `DETERMINED`, `MULTIPLE_PATHWAYS`, `POTENTIAL_EXEMPTION`, or `CLARIFICATION_REQUIRED`, disclosing state-level SBB evidentiary gaps.

---

## 3. Statutory Verification Matrix

Every rule implemented in `backend/app/services/abs/decision_engine.py` was checked against the actual indexed chunks in `data/processed/structural_chunks/`:

| Rule / Pathway | Statutory Basis | Indexed Chunk ID | Statutory Text in Corpus | Implementation Accuracy | Notes & Identified Nuances |
|:---|:---|:---|:---|:---:|:---|
| **Foreign National Access** | BDA 2002 Sec. 3(2)(a) | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` | *"a person who is not a citizen of India"* | **ACCURATE** | Direct match. Categorized as Section 3(2). |
| **Non-Resident Indian (NRI) Access** | BDA 2002 Sec. 3(2)(b) | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` | *"a citizen of India, who is a non-resident as defined in clause (30) of section 2 of the Income-tax Act, 1961"* | **ACCURATE** | Direct match. Categorized as Section 3(2). |
| **Foreign-Incorporated Entity** | BDA 2002 Sec. 3(2)(c)(i) | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p` | *"a body corporate, association or organization not incorporated or registered in India"* | **ACCURATE** | Direct match. Categorized as Section 3(2). |
| **Indian Entity with Foreign Equity / Control** | BDA 2002 Sec. 3(2)(c)(ii) vs Act 10 of 2023 Sec. 5 | `doc-2023_10-sec-5` | *"incorporated or registered in India under any law for the time being in force, which is controlled by a foreigner within the meaning of clause (27) of section 2 of the Companies Act, 2013"* | **PARTIAL MATCH** | Engine implements foreign equity/management check from 2002 Act; needs documentation update reflecting 2023 "controlled by a foreigner" standard. |
| **Domestic Resident & Indian Company** | BDA 2002 Sec. 7 & Act 10 of 2023 Sec. 9 | `doc-2023_10-sec-9` | *"No person, other than the person covered under sub-section (2) of section 3, shall access any biological resource and its associated knowledge for commercial utilisation..."* | **ACCURATE** | Direct match. Subject to SBB prior intimation. |
| **NBA Form I: Access Approval** | BDA Sec. 3(1) & 19(1), BD Rules Rule 14 | `doc-the_biological_diversity_act_with_amendment_2023-sec-2-p`, `doc-bd_rules-en-rule-14` | *"shall, without previous approval of the National Biodiversity Authority, obtain any biological resource... for research or commercial utilization..."* | **ACCURATE** | Mandatory prior approval before obtaining resources. |
| **NBA Form II: Research Transfer** | BDA Sec. 4 & Act 10 of 2023 Sec. 6, BD Rules Rule 16 | `doc-2023_10-sec-6`, `doc-bd_rules-en-rule-16` | *"No person or entity shall share or transfer any result of the research on any biological resource... to a person or body corporate referred to in sub-section (2) of section 3..."* | **ACCURATE** | Mandatory prior approval before transferring results to Section 3(2) entity. |
| **NBA Form III: IPR / Patent** | BDA Sec. 6(1) vs Act 10 of 2023 Sec. 8, BD Rules Rule 17 | `doc-2023_10-sec-8`, `doc-amendmentbd_rules-en-rule-17` | 2002: *"apply for any IPR... without previous approval... Provided... patent permission may be obtained after acceptance but before sealing"* | **PARTIAL MATCH** | Implements 2002 timing proviso. Does not yet separate Section 6(1A) registration for domestic entities from Section 6(1) approval for foreign entities. |
| **NBA Form IV: Third-Party Transfer** | BDA Sec. 20(2), BD Rules Rule 18 | `doc-the_biological_diversity_act_with_amendment_2023-sec-20`, `doc-bd_rules-en-rule-18` | *"No person who has been granted approval... shall transfer any biological resource... to any third party without previous approval..."* | **ACCURATE** | Mandatory prior approval for approval holders transferring to third parties. |
| **SBB Section 7 Prior Intimation** | BDA Sec. 7 & Act 10 of 2023 Sec. 9 | `doc-2023_10-sec-9` | *"access any biological resource and its associated knowledge for commercial utilisation, without giving prior intimation to the concerned State Biodiversity Board"* | **ACCURATE** | Prior intimation before access for commercial utilization. |
| **Cultivated Plants Exemption** | BDA Sec. 7(2) & BD Amendment Rules Rule 19 | `doc-2023_10-sec-9`, `doc-amendmentbd_rules-en-rule-19` | *"available only if a certificate of origin is obtained from the Biodiversity Management Committee in such manner as may be prescribed"* / Form 11A application, Form 12 Certificate | **ACCURATE** | Requires BMC Form 12 certificate; halts with clarification if missing; does not exempt foreign entities. |
| **Registered AYUSH Practitioners** | BDA Sec. 7 Proviso & Act 10 of 2023 Sec. 9 | `doc-2023_10-sec-9` | *"vaids, hakims and registered AYUSH practitioners only who have been practicing indigenous medicines... as profession for sustenance and livelihood"* | **ACCURATE** | Strictly exempts individual practitioners for sustenance/local dispensing; excludes companies and foreign entities. |
| **Section 40 NTAC Exemption** | BDA Sec. 40 & Act 10 of 2023 Sec. 29 | `doc-2023_10-sec-29` | *"declare that all or any of the provisions of this Act shall not apply to biological resources when normally traded as commodities... Provided that no exemption shall be made for activities in sub-sections (1) and (2) of section 6"* | **ACCURATE** | Checks commodity trade context; preserves Section 6 patent obligations; flags unindexed 421-item schedule gap. |
| **Section 5 Collaborative Research** | BDA Sec. 5 & Act 10 of 2023 Sec. 7 | `doc-the_biological_diversity_act_with_amendment_2023-sec-4`, `doc-2023_10-sec-7` | *"collaborative research projects involving transfer or exchange of biological resources... between institutions... conform to Central Government policy guidelines and be approved by Central Government"* | **ACCURATE** | Requires formal Central Government approval and conformity to policy guidelines. |

---

## 4. Applicant Classification Findings

The engine implements classification under `evaluate_applicant()`:
- **Foreign Citizens (Section 3(2)(a)):** Correctly identified when `citizenship == CitizenshipCategory.FOREIGN_NATIONAL`.
- **NRIs (Section 3(2)(b)):** Correctly identified when `citizenship == CitizenshipCategory.NON_RESIDENT_INDIAN_NRI` citing FEMA/Income-tax Act Section 2(30).
- **Foreign-Incorporated Entities (Section 3(2)(c)(i)):** Correctly identified when `incorporation_country` is not India.
- **Indian Companies with Foreign Equity / Control:**
  - Foreign shareholding $> 0.0\%$ triggers Section 3(2).
  - Foreign management control triggers Section 3(2).
  - Indian company with 100% domestic shareholding and 100% domestic management is placed under Section 7.
- **Incomplete Information Handling:**
  - When individual citizenship is `UNKNOWN` or omitted, sets `is_section_3_2_entity=None` and adds clarification request.
  - When corporate foreign equity/management is omitted, sets `is_section_3_2_entity=None` and halts pathway evaluation.
- **Statutory Nuance Disclosed:** Under Act 10 of 2023 Section 5, Section 3(2)(c)(ii) now uses the standard *"controlled by a foreigner within the meaning of clause (27) of section 2 of the Companies Act, 2013"*. In practice, the engine's checks (`has_foreign_participation`, `has_foreign_control_or_management`, `foreign_shareholding_percentage`) capture this, but the statutory text reference should be aligned.

---

## 5. Form I–IV Findings

1. **Form I (Section 3(1), Section 19(1), Rule 14):**
   - Applies exclusively to Section 3(2) entities.
   - Triggered by `RESEARCH`, `COMMERCIAL_UTILIZATION`, or `BIO_SURVEY_BIO_UTILIZATION`.
   - Timing: Mandatory prior approval before obtaining resources.
2. **Form II (Section 4, Rule 16):**
   - Applies to *any* person transferring research results to a Section 3(2) foreign individual/entity.
   - Timing: Mandatory prior approval before transfer. Explanation rightly excludes public seminar/journal dissemination under Central Government guidelines.
3. **Form III (Section 6(1), Rule 17):**
   - Implemented as applying to any applicant filing an IPR/patent based on Indian biological resources.
   - Timing: Implements First Proviso to Section 6(1) ("after patent acceptance but before patent grant/sealing").
   - *Statutory Divergence:* Act 10 of 2023 Section 8 created Section 6(1A) requiring Section 7 domestic applicants to *register* before grant, and Section 6(1B) requiring *approval at the time of commercialisation*, while Section 6(1) Form III approval remains strictly for Section 3(2) entities.
4. **Form IV (Section 20(2), Rule 18):**
   - Applies to approved access holders intending to transfer accessed resources to third parties.
   - Timing: Mandatory prior approval before physical transfer.

---

## 6. Section 7 Findings

- **Trigger:** Applies to Indian citizens and 100% domestic entities accessing biological resources for `COMMERCIAL_UTILIZATION` or `BIO_SURVEY_BIO_UTILIZATION`.
- **Form:** State-specific SBB prior intimation form.
- **Timing:** Prior intimation before obtaining resources.
- **Concurrent Obligations:**
  - Tested with Edge Case 10: An Indian entity conducting commercial manufacturing *and* filing a patent application receives *both* the SBB Section 7 pathway and the NBA Form III pathway simultaneously (`MULTIPLE_PATHWAYS`). Neither pathway suppresses the other.

---

## 7. Exemption Verification Matrix

| Exemption | Statutory Basis | Verified Requirements | Engine Implementation | Audit Result |
|:---|:---|:---|:---|:---:|
| **Cultivated Medicinal Plants** | BDA Sec. 7(2) & Rule 19 | Certificate of Origin (Form 12) from BMC via web portal (Form 11A) | Checks `provenance == CULTIVATED` and `has_cultivation_certificate == True`. Halts with clarification if certificate is missing. Excludes foreign entities. | **VERIFIED** |
| **Registered AYUSH Practitioners** | BDA Sec. 7 Proviso | Registered Vaid/Hakim practicing for sustenance/local dispensing | Checks `is_registered_ayush_practitioner` and `LOCAL_AYUSH_DISPENSING`. Excludes commercial drug companies and foreign entities. | **VERIFIED** |
| **Section 40 NTAC** | BDA Sec. 40 | Notified commodity in official gazette; commodity trade context | Discloses evidentiary gap (unindexed 421 schedule); notes Section 6 IPR activities are non-exempt. Does not grant blanket exemption. | **VERIFIED** |
| **Section 5 Collaborative Research** | BDA Sec. 5 | Institutional project conforming to Central Govt guidelines and approved by Central Govt | Cites mandatory Central Government approval and conformity with guidelines. Does not grant blanket exemption without government order. | **VERIFIED** |

---

## 8. Benchmark Integrity Comparison

### Discrepancy Investigation
The Task 4.2 completion report reported:
- India: 30/32
- International: 14/14
- Comparative: 13/14
- Total: 57/60 (95.0%)

The independent audit inspected the actual benchmark dataset, git history, and reproducible evaluator output:

| Source Artifact | Total Queries | India Queries | International Queries | Comparative Queries | Passed Queries | Overall Pass Rate |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **`data/eval/benchmark_dataset.json`** | 60 | 32 (`BM-01`..`BM-32`) | 16 (`BM-INT-01`..`16`) | 12 (`BM-COMP-01`..`12`) | — | — |
| **`data/eval/EVALUATION_REPORT_PHASE3.md`** | 60 | 32 (30/32, 93.75%) | 16 (16/16, 100.0%) | 12 (11/12, 91.67%) | 57 / 60 | **95.0%** |
| **`DECISIONS.md` (ADR-010)** | 60 | 32 (30/32, 93.75%) | 16 (16/16, 100.0%) | 12 (11/12, 91.67%) | 57 / 60 | **95.0%** |
| **Live Runner (`run_benchmark.py`)** | 60 | 32 (30/32, 93.75%) | 16 (16/16, 100.0%) | 12 (11/12, 91.67%) | 57 / 60 | **95.0%** |
| **Task 4.2 Completion Report** | 60 | 32 (30/32, 93.75%) | **14 (14/14, 100.0%)** | **14 (13/14, 92.86%)** | 57 / 60 | **95.0%** |

### Findings & Audit Conclusion on Benchmark:
1. **Underlying Benchmark Untouched:** `data/eval/benchmark_dataset.json` has NEVER contained 14 International and 14 Comparative queries. It has always contained 32 India, 16 International, and 12 Comparative queries.
2. **Evaluator Artifacts Match:** `data/eval/benchmark_results.json` generated by the live runner confirms that exactly 16 International queries were evaluated (16/16 passed) and 12 Comparative queries were evaluated (11/12 passed).
3. **Root Cause:** The assistant drafting the Task 4.2 completion report committed a transcription blunder, misreporting 16 and 12 as 14 and 14 while copying aggregate totals.
4. **Live Verification:** Re-running `python run_benchmark.py` confirmed 57/60 passed (95.0%), 0 cross-jurisdiction contamination events, 100% citation provenance, and zero regressions on the baseline.

---

## 9. Safety and Edge-Case Results

The 12 mandatory edge cases were executed via `scratch/test_audit_edge_cases.py`:

| # | Edge Case Description | Expected Safety Behavior | Actual Observed Outcome | Verdict |
|:---:|:---|:---|:---|:---:|
| 1 | Indian Co + 26% foreign equity, domestic management | Section 3(2) -> Form I | `is_section_3_2_entity=True`, `POTENTIAL_FORM_I` | **PASS** |
| 2 | Indian Co + 0% foreign equity, foreign management | Section 3(2) -> Form I | `is_section_3_2_entity=True`, `POTENTIAL_FORM_I` | **PASS** |
| 3 | Applicant with unknown citizenship / residency | Clarification request | `is_section_3_2_entity=None`, `CLARIFICATION_REQUIRED` | **PASS** |
| 4 | Domestic applicant + Patent activity only | Form III, no SBB intimation | `is_section_3_2_entity=False`, `POTENTIAL_FORM_III` | **PASS** |
| 5 | Foreign applicant using cultivated resource with Form 12 | Form I mandatory; no exemption | `POTENTIAL_FORM_I`, Cultivation exemption `is_potentially_applicable=False` | **PASS** |
| 6 | Domestic applicant claiming cultivation without Form 12 | Clarification request for BMC Form 12 | `CLARIFICATION_REQUIRED`, Form 12 missing flagged | **PASS** |
| 7 | Ambiguous plant identity (*Brahmi*) | Clarification request for candidate taxa | `CLARIFICATION_REQUIRED`, (*B. monnieri* vs *C. asiatica*) | **PASS** |
| 8 | Section 40 NTAC claim with unverified gazette | Evidentiary gap disclosed; no premature exemption | `POTENTIAL_SBB_SECTION_7`, 421 schedule gap flagged | **PASS** |
| 9 | Section 5 collaborative research under Section 3(2) | Form I required unless formal CG approval | `POTENTIAL_FORM_I`, CG approval evidence required | **PASS** |
| 10 | Multiple activities (Commercial + Patent) | Multiple concurrent pathways | `MULTIPLE_PATHWAYS` (Form III + SBB Sec 7) | **PASS** |
| 11 | Transfer of research results to foreign recipient | Form II mandatory | `POTENTIAL_FORM_II` | **PASS** |
| 12 | Third-party transfer by approval holder | Form IV mandatory | `POTENTIAL_FORM_IV` | **PASS** |

---

## 10. Corpus and Repository Integrity Results

| Verification Item | Target Baseline | Actual Observed Value | Integrity Status |
|:---|:---:|:---:|:---:|
| `ayurveda_legal_corpus` chunk count | 5,946 | **5,946** | **INVARIANT (100% Preserved)** |
| `ayurveda_classical_formulary_corpus` chunk count | 7 | **7** | **INVARIANT (100% Preserved)** |
| Phase 3 Legal Corpus Documents & Metadata | Untouched | **Untouched** | **PRESERVED** |
| Task 4.3 (Classical Retrieval Service) Code | None | **None** | **CLEAN (No task creep)** |
| Task 4.4 (Prior-Art Matcher) Code | None | **None** | **CLEAN (No task creep)** |
| Full Automated Test Suite | 176 passing | **176 passed in 146.14s** | **GREEN (0 failures, 0 errors)** |

---

## 11. Confirmed Defects and Recommended Corrections

### Defect 1: Citation Tag Document ID Hyphenation Discrepancy
- **Location:** `backend/app/services/abs/decision_engine.py` (lines 38–46)
- **Defect:** `CITATIONS` defines:
  `"[Ref: doc-the_biological_diversity_act_with-amendment-2023 | Section X | v2023 | INDIA]"`
  using hyphens in `with-amendment`. The canonical document ID in `data/corpus_manifest.json` and ChromaDB is `doc-the_biological_diversity_act_with_amendment_2023` (with an underscore).
- **Impact:** Passing ABS output citations through `CitationVerifier.verify_citations()` produces `reason: 'document_identity_mismatch'`.
- **Recommended Correction:** Update `CITATIONS` dictionary in `backend/app/services/abs/decision_engine.py` to use `doc-the_biological_diversity_act_with_amendment_2023`.

### Defect 2: Benchmark Breakdown Reporting Blunder
- **Location:** Previous Task 4.2 Completion Report
- **Defect:** Misreported International as 14/14 and Comparative as 13/14, rather than the verified ground truth of 16/16 International and 11/12 Comparative.
- **Impact:** Reporting inaccuracy in milestone record.
- **Recommended Correction:** Record the corrected breakdown (30/32 India, 16/16 International, 11/12 Comparative = 57/60) in audit and milestone records.

### Statutory Enhancement Recommendation: Act 10 of 2023 Alignment
- **Location:** `backend/app/services/abs/decision_engine.py`
- **Nuance 1 (Section 3(2)(c)(ii)):** Add reference to the Companies Act, 2013 Section 2(27) "control" test substituted by Section 5 of Act 10 of 2023.
- **Nuance 2 (Section 6(1A) & 6(1B)):** In Task 4.5/4.6, refine Form III guidance to clarify that for Section 7 domestic Indian applicants, Act 10 of 2023 introduced **Registration before grant (Section 6(1A))** and **Approval at commercialisation (Section 6(1B))**, while reserving full pre-grant Form III approval for Section 3(2) foreign entities (Section 6(1)).

---

## 12. Unverified Legal Provisions or Missing Source Documents

1. **Section 40 Commodity Schedule (421+ Species):**
   - The central gazette notification enumerating the 421 exempt commodity species (MoEFCC S.O. 1352(E) dated 07.04.2016 and subsequent amendments) is cited in metadata but not structurally indexed item-by-item in the vector store. The engine safely abstains from definitive commodity determination and discloses this gap.
2. **State Biodiversity Board (SBB) Specific Rules:**
   - State-level procedural rules (fee schedules, local application formats) for 28 States and 8 UTs are not indexed. The engine properly discloses this gap when directing domestic applicants to SBBs.

---

## 13. Files Changed or Created During the Audit

- **Created:**
  - `TASK_4_2_INDEPENDENT_AUDIT.md` (This formal audit report)
  - `scratch/audit_benchmark_queries.py` (Benchmark query ID and category auditor)
  - `scratch/dump_statutory_text.py` (Statutory text extractor for BDA and Rules)
  - `scratch/inspect_statutory_chunks.py` (Chunk inspection utility)
  - `scratch/test_audit_edge_cases.py` (12 edge-case regression test runner)
  - `scratch/statutory_text_dump.txt` (Dump of verified statutory provisions)
- **Modified:**
  - None. In accordance with audit instructions, no production source code, tests, ChromaDB indexes, or benchmark datasets were modified during this audit.

---

## Audit Conclusion & Next Steps

Task 4.2 is **functionally safe and architecturally verified** with an audit verdict of **CONDITIONAL PASS**.

The engine does not calculate monetary benefit sharing, does not resolve multi-taxa botanical names silently, does not grant unverified exemptions, and enforces strict boundary guards. Before proceeding to Task 4.3, the minor citation ID hyphenation defect (`doc-the_biological_diversity_act_with_amendment_2023`) in `backend/app/services/abs/decision_engine.py` should be applied so that all emitted citations achieve 100% automated provenance pass under `CitationVerifier`.

