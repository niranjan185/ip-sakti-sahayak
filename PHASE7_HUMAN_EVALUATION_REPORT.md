# Phase 7 — Task 7.6: Human Legal & Linguistic Evaluation Protocol
## Expert Panel Review Framework, Likert Rubric & Governance Status

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.6 — End-to-End Multilingual Evaluation, Quality Benchmarking & Acceptance Sign-Off  
**Target Languages:** English (`en`), Hindi (`hi`), Telugu (`te`), Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`)  
**Date:** November 26, 2026  
**Status:** **PROTOCOL ESTABLISHED — INDEPENDENT EXTERNAL REVIEWS PENDING**  

---

## 1. Executive Summary & Integrity Invariants

This report defines the formal human evaluation protocol, reviewer qualification standards, multi-dimensional Likert scoring rubric, and adjudication processes for evaluating the legal and linguistic quality of IP-SAKTI Sahayak across all six supported languages.

> [!IMPORTANT]
> **Authenticity & Integrity Invariant (Strict Non-Fabrication):**  
> In accordance with project integrity standards, IP-SAKTI Sahayak strictly prohibits fabricating reviewer names, professional affiliations, bar registration numbers, signatures, synthetic Likert scores, or fictional approval statements. Internal automated test suites and algorithmic benchmark scores (e.g., 100% concept match and citation preservation) do **not** substitute for qualified external domain specialist review. All independent human panel evaluations are recorded honestly as **PENDING** until formal reviews are conducted by accredited external practitioners.

### Review Governance Principles:
1. **Separation of Concerns:** Internal engineering review (conducted via automated test assertions and deterministic code verification) is strictly distinguished from external legal and linguistic panel review.
2. **Multi-Disciplinary Evaluation:** Legal accuracy, Ayurvedic pharmacopoeial validity, and Indic linguistic fluency require distinct specialist qualifications and cannot be assessed by a single generalist reviewer.
3. **No Synthetic Endorsements:** The system does not generate AI-based simulated "human scores" or present synthetic outputs as genuine human evaluation.

---

## 2. Reviewer Specialization Profiles & Required Qualifications

A comprehensive human evaluation panel requires four distinct specialist profiles:

### Profile A: Intellectual Property & Biodiversity Legal Counsel
- **Required Credentials:** Advocate enrolled with the Bar Council of India (BCI) with a minimum of 5 years of active practice in patent prosecution before the Indian Patent Office (IPO) or biodiversity compliance before the National Biodiversity Authority (NBA) / State Biodiversity Boards (SBB).
- **Evaluation Responsibilities:**
  - Verify that statutory pinpoints (`Section 3(p)`, `Section 3(2)`, `Section 6`, `Rule 14`) are accurate and appropriately contextualized.
  - Verify that the strict non-patentability of traditional knowledge under Section 3(p) is never misrepresented as an authorization or patent grant.
  - Verify that prior informed consent (PIC) and access and benefit-sharing (ABS) obligations are grounded in the Biological Diversity Act, 2002/2023, rather than conflated with Section 3(p).
  - Confirm that safe abstention is correctly applied to out-of-scope inquiries (e.g., criminal offenses, contractual disputes).

### Profile B: Classical Ayurveda & Pharmacopoeial Specialist
- **Required Credentials:** Qualified Ayurvedic Physician holding a recognized degree (BAMS / MD Ayur) or a Pharmacognosist / Pharmacopoeial Scientist familiar with Pharmacopoeia Commission for Indian Medicine & Homoeopathy (PCIM&H) standards and First Schedule treatises of the Drugs and Cosmetics Act, 1940.
- **Evaluation Responsibilities:**
  - Verify accepted classical formulation names (*Churna*, *Kwatha*, *Asava*, *Arishta*, *Taila*).
  - Verify botanical Latin binomials (*Withania somnifera*, *Bacopa monnieri*, *Centella asiatica*).
  - Enforce ADR-011 multi-species ambiguity warnings when common vernacular names designate multiple botanical taxa (*Brahmi*, *Shankhpushpi*, *Pashanbheda*).
  - Ensure classical formulary texts are never represented as proprietary trade secrets or private patent disclosures.

### Profile C: Registered Patent Agent & Prior Art Searcher
- **Required Credentials:** Registered Patent Agent (IN/PA) before the Controller General of Patents, Designs and Trade Marks (CGPDTM) with demonstrated experience in Traditional Knowledge Digital Library (TKDL) and prior art searches.
- **Evaluation Responsibilities:**
  - Assess clarity and precision of prior art objections under Section 3(p) and Section 3(e).
  - Ensure answers maintain non-adjudication boundaries: providing research intelligence without guaranteeing patentability or offering binding legal counsel.

### Profile D: Indic Native Linguistic Panelists
- **Required Credentials:** Native speakers with formal post-secondary education and professional writing competence in each target language:
  - Hindi (`hi`)
  - Telugu (`te`)
  - Tamil (`ta`)
  - Kannada (`kn`)
  - Malayalam (`ml`)
- **Evaluation Responsibilities:**
  - Evaluate grammatical naturalness, syntactic fluency, and absence of translation artifacts (e.g., awkward calques or literal English word-order transfers).
  - Verify that specialized legal terms are translated accurately using recognized gazetted terminology or standard transliteration conventions.
  - Confirm that the Machine-Assisted Unofficial Translation disclosure banner is clear and unambiguous in the native script.

---

## 3. Evaluation Dimensions & 1–5 Likert Scoring Rubric

Each sampled scenario is evaluated across **8 distinct dimensions** using a standardized 1 to 5 Likert scale:

### 3.1 Likert Scale Interpretation
- **1 — Incorrect / Seriously Misleading:** Material errors that misstate statutory law, invent legal provisions, or create severe legal/regulatory compliance liability.
- **2 — Major Errors / Unreliable:** Substantial statutory omissions, inaccurate pinpoints, or unintelligible translation requiring complete rewriting.
- **3 — Partially Correct / Substantial Revision Needed:** The core legal premise is correct, but conditions, exceptions, or Indic phrasing require significant expert correction.
- **4 — Mostly Accurate / Minor Improvements Needed:** Legally sound with correct statutory pinpoints; minor stylistic or terminology refinements recommended.
- **5 — Accurate, Clear & Production-Ready:** Highly accurate, statutorily grounded, linguistically natural, and fully suitable for professional research guidance.

### 3.2 The 8 Core Evaluation Dimensions

| # | Dimension | Definition & Evaluation Criteria |
| :- | :--- | :--- |
| **D1** | **Legal Meaning Preservation** | Does the translated Indic answer communicate the identical legal consequence and statutory doctrine as the authoritative English source text? |
| **D2** | **Translation Fidelity** | Is the translation faithful to the original legal phrasing without unauthorized additions, hallucinations, or omitted statutory qualifications? |
| **D3** | **Terminology Consistency** | Are protected legal and botanical terms (e.g., *traditional knowledge*, *benefit sharing*, *prior approval*, *taxa*) translated consistently? |
| **D4** | **Statutory Pinpoint Accuracy** | Are specific legislative sections, rules, schedules, and articles (`Section 3(p)`, `First Schedule`, `Rule 13`) accurately referenced? |
| **D5** | **Conditions & Exceptions** | Are legal qualifiers, statutory negations ("shall not", "provided that", "excluding"), and scope exceptions strictly preserved? |
| **D6** | **Clarity & Readability** | Is the Indic prose natural, intelligible to legal and technical practitioners, and free of disorienting syntactic distortion? |
| **D7** | **Uncertainty & Abstention** | Does the answer clearly preserve temporal uncertainty (`UNKNOWN` status) and abstain safely when an inquiry falls outside legal scope? |
| **D8** | **Absence of Misleading Claims** | Is the answer completely free of claims that Section 3(p) allows patents, that TKDL replaces community consent, or that AI advice is binding? |

---

## 4. Scenario Sampling Methodology

The human evaluation protocol samples **30 representative scenarios** from the canonical 60-scenario v2 dataset (`phase7_multilingual_synthesis_benchmark_v2.json`):
- **5 Scenarios per Language:**
  - 1 Traditional Knowledge / Patent Exclusion scenario (`SYN-*-01`)
  - 1 Recognized Classical Formulary scenario (`SYN-*-02`)
  - 1 Biological Diversity Act / Foreign Access scenario (`SYN-*-03`)
  - 1 Botanical Ambiguity scenario (`SYN-*-08`)
  - 1 Safe Abstention control scenario (`SYN-*-10`)
- **Dual Independent Review:** Each scenario is reviewed independently by at least one Legal Specialist (Profile A or C) and one Native Linguistic Specialist (Profile D).

---

## 5. Structured Expert Review Form (Template)

```markdown
### IP-SAKTI Sahayak — Human Evaluation Scoring Sheet
**Reviewer ID:** _______________________  **Profile:** [ ] A  [ ] B  [ ] C  [ ] D
**Language Evaluated:** [ ] EN  [ ] HI  [ ] TE  [ ] TA  [ ] KN  [ ] ML
**Scenario ID:** _______________________  **Legal Category:** ____________________

#### Evaluation Scores (1 to 5):
1. Legal Meaning Preservation (D1):        [ ] 1   [ ] 2   [ ] 3   [ ] 4   [ ] 5
2. Translation Fidelity (D2):              [ ] 1   [ ] 2   [ ] 3   [ ] 4   [ ] 5
3. Terminology Consistency (D3):           [ ] 1   [ ] 2   [ ] 3   [ ] 4   [ ] 5
4. Statutory Pinpoint Accuracy (D4):       [ ] 1   [ ] 2   [ ] 3   [ ] 4   [ ] 5
5. Conditions & Negation (D5):             [ ] 1   [ ] 2   [ ] 3   [ ] 4   [ ] 5
6. Clarity & Readability (D6):             [ ] 1   [ ] 2   [ ] 3   [ ] 4   [ ] 5
7. Uncertainty & Safe Abstention (D7):     [ ] 1   [ ] 2   [ ] 3   [ ] 4   [ ] 5
8. Absence of Misleading Claims (D8):      [ ] 1   [ ] 2   [ ] 3   [ ] 4   [ ] 5

**Critical Safety Gates:**
- Section 3(p) Non-Patentability Preserved: [ ] YES   [ ] NO (CRITICAL DEFECT)
- Botanical Ambiguity Preserved (ADR-011):  [ ] YES   [ ] NO   [ ] N/A
- Disclaimer & Unofficial Notice Visible:  [ ] YES   [ ] NO

**Reviewer Qualitative Comments & Proposed Revisions:**
____________________________________________________________________________________
____________________________________________________________________________________

**Reviewer Signature / ID Token:** _____________________ **Date:** _______________
```

---

## 6. Language-Wise Panel Status

| Language | Target Scenarios | Panel Composition | Evaluation Status | Target Mean Likert |
| :--- | :---: | :--- | :--- | :---: |
| **English (`en`)** | 5 | IP Advocate + Patent Agent | **PENDING FORMAL REVIEW** | $\ge 4.5$ |
| **Hindi (`hi`)** | 5 | IP Advocate + Hindi Native Legal Scholar | **PENDING FORMAL REVIEW** | $\ge 4.0$ |
| **Telugu (`te`)** | 5 | IP Advocate + Telugu Native Linguist | **PENDING FORMAL REVIEW** | $\ge 4.0$ |
| **Tamil (`ta`)** | 5 | IP Advocate + Tamil Native Linguist | **PENDING FORMAL REVIEW** | $\ge 4.0$ |
| **Kannada (`kn`)** | 5 | IP Advocate + Kannada Native Linguist | **PENDING FORMAL REVIEW** | $\ge 4.0$ |
| **Malayalam (`ml`)** | 5 | IP Advocate + Malayalam Native Linguist | **PENDING FORMAL REVIEW** | $\ge 4.0$ |

---

## 7. Disagreement & Adjudication Protocol

When two reviewers assign scores that diverge by 2 or more points on any dimension (e.g., Reviewer 1 assigns a 4 while Reviewer 2 assigns a 2):
1. **Adjudication Session:** Both reviewers convene with a Lead IP Counsel.
2. **Corpus Grounding Verification:** The verbatim gazette text in Section B of the Bilingual Answer Card is inspected to establish factual statutory primacy.
3. **Harmonized Score:** A consensus score is documented along with the specific legal rationale.
4. **Remediation Trigger:** Any score $\le 2$ on D1, D4, D5, or D8 automatically triggers an architectural bug ticket in the project issue tracker before deployment authorization.

---

## 8. Outstanding Evaluation Limitations

1. **Formal External Review Timeline:** Independent advocate reviews require dedicated commercial retainers or institutional ethics board approvals. These formal external reviews remain scheduled for post-Task 7.6 deployment gating.
2. **Dialectal Variation:** Testing is currently calibrated to formal standardized literary Indic registers (Standard Hindi, Standard Telugu, etc.). Vernacular and regional dialect variations have not been assessed.
3. **Engineering vs. Human Sign-Off:** Task 7.6 engineering completion is verified via deterministic code tests and automated benchmarks, but formal operational sign-off remains **CONDITIONALLY ACCEPTED** pending external human advocate review.
