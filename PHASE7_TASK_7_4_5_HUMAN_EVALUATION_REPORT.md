# Phase 7 — Task 7.4.5: Human Evaluation Report
## Human Panel Review Protocol, Evaluation Forms & Governance Status

**Project:** IP-SAKTI Sahayak  
**Repository:** `d:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.5 — End-to-End Evaluation, 36-Scenario Speech Benchmark & Acceptance Sign-Off  
**Date:** 2026-11-26  
**Status:** **PROTOCOL ESTABLISHED — FORMAL EXTERNAL REVIEWS PENDING**  

---

## 1. Protocol Objective & Integrity Invariants

The purpose of this protocol is to define structured, evidence-grounded human evaluation procedures for the multilingual speech pipeline in IP-SAKTI Sahayak across English, Hindi, Telugu, Tamil, Kannada, and Malayalam.

> [!IMPORTANT]
> **Authenticity & Integrity Invariant:**  
> In accordance with the project integrity principles established in [PHASE4_HUMAN_REVIEW_TEMPLATE.md](file:///d:/projects/ip-sakti-sahayak/PHASE4_HUMAN_REVIEW_TEMPLATE.md), IP-SAKTI Sahayak strictly prohibits fabricating reviewer names, qualifications, signatures, Likert scores, or fictitious endorsements. Internal automated test passing and algorithmic zero WER do NOT substitute for qualified external domain specialist review. All external specialist reviews are recorded as **PENDING** until completed by licensed practitioners.

---

## 2. Reviewer Specialization Profiles

Human evaluation requires four distinct reviewer profiles to assess linguistic, botanical, statutory, and patent search fidelity:

### Profile A: Biodiversity & Intellectual Property Legal Specialist
- **Required Qualifications:** Advocate / Legal Practitioner enrolled with the Bar Council of India, specializing in environmental law, the Biological Diversity Act 2002/2023, or patent prosecution before the Indian Patent Office (IPO) and National Biodiversity Authority (NBA).
- **Evaluation Responsibilities:**
  - Accuracy and complete preservation of statutory pinpoints (`Section 3(p)`, `Section 3(2)`, `Section 7`, `Section 73`, `Rule 83(1)`).
  - Validation that spoken output maintains non-adjudication boundaries and does not issue legal advice or binding patentability opinions.
  - Review of localized spoken disclaimers across all five statutory semantic points.

### Profile B: Classical Ayurveda & Pharmacopoeial Specialist
- **Required Qualifications:** Qualified Ayurvedic Physician (BAMS / MD Ayur) or Pharmacognosist / Pharmacopoeial Scientist familiar with PCIM&H standards, classical Ayurvedic literature, and Drugs and Cosmetics Act First Schedule treatises.
- **Evaluation Responsibilities:**
  - Pronunciation and phonetic intelligibility of classical Sanskrit formulation names (*Churna*, *Kwatha*, *Asava*, *Arishta*).
  - Accuracy of accepted botanical Latin binomials (*Withania somnifera*, *Bacopa monnieri*, *Convolvulus pluricaulis*).
  - Adherence to ADR-011 multi-taxon ambiguity boundaries when common vernacular names denote multiple botanical species.

### Profile C: Patent Searcher & Prior-Art Analyst
- **Required Qualifications:** Registered Patent Agent (IPO) or Senior Patent Search Specialist experienced in traditional knowledge prior art searching and TKDL prior art documentation.
- **Evaluation Responsibilities:**
  - Precision of transcribed prior art terminology and objection grounds under Section 3(p) and Section 3(e).
  - Verification that audio answers do not make misleading assertions regarding patent novelty, inventive step, or freedom to operate.

### Profile D: Indic Native Linguistic Panelists
- **Required Qualifications:** Native speakers with formal post-secondary language competence in the target Indic languages:
  - Hindi (`hi`)
  - Telugu (`te`)
  - Tamil (`ta`)
  - Kannada (`kn`)
  - Malayalam (`ml`)
- **Evaluation Responsibilities:**
  - Auditory intelligibility and natural cadence of synthesized speech segments.
  - Accurate pronunciation of legal terms, numbers, and Latin/English code-switched phrases.
  - Natural flow and clarity of localized spoken disclaimers.

---

## 3. Human Evaluation Dimensions & Scoring Rubric

Reviewers evaluate each scenario across six standardized dimensions using a 1–5 Likert scale:

| Dimension | Code | Description |
|:---|:---:|:---|
| **Transcript Intelligibility** | `DIM-01` | How easily understood and phonetically clear is the transcribed natural speech? |
| **Language Correctness** | `DIM-02` | Grammatical correctness, natural phrasing, and absence of synthetic translation artifacts. |
| **Legal Terminology Preservation** | `DIM-03` | Exact preservation of substantive statutory terms (e.g., prior approval, commercial utilization, prior art). |
| **Statutory Pinpoint Recognition** | `DIM-04` | Precision of numerical citations, section numbers, and subclause notations (e.g. `3(p)`). |
| **Spoken Answer Clarity** | `DIM-05` | Auditory clarity, natural pause placement, and cadence of the synthesized answer. |
| **Disclaimer Clarity & Prominence** | `DIM-06` | Comprehensibility and clear communication of the five statutory disclaimer principles. |

### Standard Likert 1–5 Rating Scale

- **1 — Unacceptable:** Severe distortion, omitted critical legal clauses, inverted statutory meaning, or unintelligible speech.
- **2 — Poor:** Noticeable grammatical errors, awkward sentence cadence, partial section numbers (e.g. missing subclause), or distracting artifacts.
- **3 — Adequate:** Understandable and legally safe, but with minor phonetic hesitation or unnatural phrasing.
- **4 — Good:** Highly clear, natural speech, complete statutory citations, and accurate legal terminology.
- **5 — Excellent:** Flawless pronunciation, natural conversational cadence, exact statutory preservation, and crystal-clear disclaimer delivery.

---

## 4. Human Review Form Template

Each panelist is provided the following evaluation form for each scenario:

```markdown
### IP-SAKTI Sahayak — Scenario Evaluation Form
- **Scenario ID:** [e.g., SP-HI-01]
- **Language / Script:** [e.g., Hindi / Devanagari]
- **Reviewer ID / Role:** [e.g., REV-ADV-01 / Biodiversity Legal Specialist]
- **Date of Review:** [YYYY-MM-DD]

#### Evaluated Texts:
- **Reference Natural Query:** "क्या पेटेंट अधिनियम की धारा 3(p) के तहत पारंपरिक औषधीय ज्ञान का पेटेंट कराया जा सकता है?"
- **Transcribed Output:** [ASR Hypothesis Transcript]
- **Synthesized Spoken Answer:** [Audio Playback Link / ID]

#### Numerical Ratings (1–5):
1. Transcript Intelligibility (DIM-01): [ ] / 5
2. Language Correctness (DIM-02):       [ ] / 5
3. Legal Terminology (DIM-03):         [ ] / 5
4. Statutory Pinpoint (DIM-04):        [ ] / 5
5. Spoken Answer Clarity (DIM-05):     [ ] / 5
6. Disclaimer Clarity (DIM-06):        [ ] / 5

#### Qualitative Observations:
- **Statutory Accuracy Observations:** [Notes on subclause notation, numbers, or section titles]
- **Acoustic & Pronunciation Notes:** [Notes on synthetic cadence, pauses, or stress]
- **Identified Deficiencies / Ambiguities:** [Specific points requiring remediation]
- **Reviewer Verdict:** [ACCEPTABLE / CONDITIONAL / UNACCEPTABLE]
- **Signature / License Number:** [Advocate / Scientist Registration ID]
```

---

## 5. Current Review Provenance & Governance Status

### 5.1 English Canonical Disclaimer Provenance
- **Origin & Basis:** Drafted by the legal engineering team adhering to the Bar Council of India non-solicitation rules (Rule 36 of Bar Council of India Rules), IPO practice guidelines, and the Biological Diversity Rules 2024.
- **Classification:** `canonical_english_statutory_baseline_verified` (`human_reviewed: true`).
- **External Sign-Off Status:** While internally verified against primary statutory gazettes, formal independent bar-certified advocate sign-off remains **PENDING** under Profile A.

### 5.2 Indic Spoken Disclaimers Governance
- **Status:** Explicitly classified as `indic_machine_assisted_legal_draft_pending_formal_human_advocate_review` (`human_reviewed: false`) across all five Indic languages:
  - Hindi (`hi`)
  - Telugu (`te`)
  - Tamil (`ta`)
  - Kannada (`kn`)
  - Malayalam (`ml`)
- **API and UI Disclosures:** Both backend schemas (`SpokenDisclaimerResponse`) and frontend audio controls openly surface the pending review status, preventing users or auditors from misinterpreting machine-assisted drafts as certified statutory translations.

### 5.3 Overall Human Panel Status
- **Engineering Target:** Mean Likert Score $\ge 4.0 / 5.0$ across all six dimensions.
- **Current Operational Status:** **PENDING FORMAL HUMAN PANEL REVIEW**.
- **Reason:** Qualified independent external advocates (Profile A), Ayurvedic pharmacopoeial specialists (Profile B), and native linguistic panelists (Profile D) have not yet completed and submitted formal signed review forms for the full 36-scenario benchmark.
- **Integrity Rule:** In accordance with project governance, no scores or approvals are fabricated. The evaluation framework is fully built, tested, and ready for deployment to the human review panel.
