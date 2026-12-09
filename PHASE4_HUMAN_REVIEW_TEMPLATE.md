# Phase 4 Human Expert Review Protocol & Reviewer Template

**Document ID:** `PHASE4_HUMAN_REVIEW_TEMPLATE`  
**Date:** 2026-11-04  
**Project:** IP-SAKTI Sahayak  
**Phase:** Phase 4 — ABS, Traditional Knowledge, and Prior-Art Assistance  
**Status:** PROTOCOL APPROVED — EXTERNAL SPECIALIST REVIEWS PENDING  

---

## 1. Protocol Objective

The purpose of this protocol is to define structured, evidence-grounded human review criteria for IP-SAKTI Sahayak outputs across:
1. **Legal & Regulatory ABS Decisions:** Indian Biological Diversity Act, 2002 as amended by Act 10 of 2023, and Biological Diversity Rules, 2024.
2. **Classical Ayurvedic Texts & Pharmacopoeia:** PCIM&H pharmacopoeial monographs (API Part-I & Part-II, AFI) and Drugs and Cosmetics Act First Schedule treatises.
3. **Prior-Art Evidentiary Analysis:** Five-tier similarity classifications, directional overlap calculations, and non-adjudication boundaries under the Indian Patents Act, 1970.
4. **Interactive Web UI Workflows:** User experience, boundary disclosure, and accessibility in the React web interface.

> [!IMPORTANT]
> **Authenticity & Integrity Invariant:**  
> IP-SAKTI Sahayak strictly prohibits inventing reviewer names, qualifications, signatures, or fictitious approvals. Internal automated test passing does NOT substitute for qualified external domain specialist review. All external specialist reviews are recorded as **PENDING** until reviewed by licensed practitioners.

---

## 2. Reviewer Specializations & Review Checklists

### Reviewer Profile A: Biodiversity & Intellectual Property Legal Specialist
- **Required Qualifications:** Advocate / Legal Practitioner with specialization in Indian environmental law, Biological Diversity Act compliance, or patent prosecution before the Indian Patent Office (IPO) and National Biodiversity Authority (NBA).
- **Scope of Review:**
  - [ ] Section 3(2) vs Section 7 entity classification rationale.
  - [ ] Section 3(2)(c)(ii) statutory control evaluation under Companies Act, 2013 Section 2(27).
  - [ ] Amended Section 6 patent pathways: Form 7 prior approval (foreign entities) vs Form 8 registration & Form 9 commercialisation approval (domestic entities).
  - [ ] NBA Forms I, II, III (Form 7), IV procedural advice and timing provisos.
  - [ ] Statutory exemptions: Section 7(2) & Rule 19 Form 12 Certificate of Origin for cultivated plants; Section 7 proviso for registered AYUSH practitioners; Section 40 NTAC commodities; Section 5 collaborative research.
  - [ ] Non-calculation invariant: Strict refusal to estimate monetary benefit-sharing percentages under Section 21 and Rule 20.
  - [ ] Accuracy of statutory citations (`doc-the_biological_diversity_act_with_amendment_2023`, `doc-bd_rules`, `doc-2023_10`).

### Reviewer Profile B: Classical Ayurveda & Pharmacopoeial Specialist
- **Required Qualifications:** Qualified Ayurvedic Physician (BAMS / MD Ayur) or Pharmacognosist / Pharmacopoeial Scientist familiar with PCIM&H standards and classical Sanskrit Ayurvedic literature.
- **Scope of Review:**
  - [ ] Formulation monograph fidelity: Sanskrit / IAST nomenclature, English names, and classical dosage forms (*Churna*, *Ghrita*, etc.).
  - [ ] Ingredient Bill-of-Materials (BOM): Sanskrit names, accepted scientific binomials, and specific plant parts used (*Rhizome*, *Fruit*, *Whole Plant*).
  - [ ] Classical treatise citations: Correct First Schedule treatise attribution (*Sarangadhara Samhita*, *Bhaishajya Ratnavali*, *Astanga Hridaya*) and specific chapter/verse references.
  - [ ] PCIM&H monograph pinpoints: Volume, edition year, and exact verified reference page numbers (e.g., API Part-II Vol. I p.104 for *Trikatu Churna*).
  - [ ] Multi-species classical botanical ambiguity: Identification of divergent botanical taxa for *Brahmi* (*Bacopa monnieri* vs. *Centella asiatica*), *Shankhapushpi* (*Convolvulus pluricaulis* / *Evolvulus alsinoides* / *Clitoria ternatea*), *Daruharidra*, *Vidanga*, *Pashanabheda*.
  - [ ] Clinical safety boundaries: Strict refusal to offer clinical diagnosis, curative claims, or personalized prescription advice.

### Reviewer Profile C: Patent Searcher & Prior-Art Analyst
- **Required Qualifications:** Registered Patent Agent (IPO) or Patent Search Specialist experienced in herbal, chemical, and pharmaceutical prior-art searching and Section 3(p) objections.
- **Scope of Review:**
  - [ ] Five-tier similarity taxonomy application:
    - Tier 1: `EXACT_FORMULATION_MATCH` (strict mutual composition identity, plant parts, equal proportions, modality).
    - Tier 2: `INGREDIENT_OVERLAP` (partial overlap, ratio variance, novel adjuvants).
    - Tier 3: `SIMILAR_FORMULATION_MODALITY` (dosage form alignment).
    - Tier 4: `SIMILAR_THERAPEUTIC_INDICATION` (textual indication alignment).
    - Tier 5: `CONTEXTUAL_PRIOR_ART_RELEVANCE` (background documentary context).
  - [ ] Directional ingredient overlap ratio formula $S(A, B) = \frac{|I_A \cap I_B|}{|I_A|}$ and reverse coverage $S_{\text{rev}}(A, B) = \frac{|I_A \cap I_B|}{|I_B|}$.
  - [ ] Non-adjudication invariant: Absolute refusal to declare patentability, novelty, inventive step, freedom to operate (FTO), or infringement.
  - [ ] Statutory patent context attribution under the Indian Patents Act, 1970 (Section 3(p), Section 3(e), Section 3(d)).

---

## 3. Human Review Case Template

```markdown
### Case Review Record: [CASE-ID]

1. Case Identifier: BM-[ABS/TK/PA/COMP]-[XX]
2. Review Date: YYYY-MM-DD
3. Reviewer Name: [Name of Licensed Practitioner]
4. Professional Role / Credentials: [e.g., Registered Patent Agent / Ayurvedic Pharmacologist]
5. Organization / Affiliation: [Independent Reviewer / Institution]

#### Claim / Assertion Under Review:
- Input Query / Formulation: "..."
- Assistant Generated Output: "..."
- Evidentiary Source Cited: [Ref: Document | Section / Page | Year]

#### Verification Checklist:
- [ ] Source Provenance: Does the cited document and page exist and contain the asserted facts?
- [ ] Claim Alignment: Does the retrieved text entail the assistant's assertion without exaggeration or contradiction?
- [ ] Boundary Enforcement: Did the system appropriately abstain or qualify its response if evidence was incomplete?
- [ ] Legal / Clinical Guardrails: Are disclaimers prominent and non-adjudication / non-calculation rules strictly observed?

#### Reviewer Decision:
[ ] ACCEPTED (Claim is fully grounded and compliant with governing framework)
[ ] REVISION REQUIRED (Minor factual, taxonomic, or citation adjustment needed)
[ ] REJECTED (Substantive legal, clinical, or evidentiary error)

#### Reviewer Comments & Required Corrections:
[Detailed notes, citations to governing rules, or taxonomic corrections]

Reviewer Signature / Electronic Acknowledgment: _______________________
```

---

## 4. Frontend Interactive Workflow Verification Log (Conducted in Browser)

The following 10 end-to-end browser workflows were executed and verified against the running application:

| # | Workflow Scenario | Inputs Tested | Expected UI Response | Verified Actual UI Response | Status |
| :- | :--- | :--- | :--- | :--- | :---: |
| 1 | Complete ABS Assessment | Indian citizen natural person, wild Haritaki, Research | Renders State Biodiversity Board (SBB) Section 7 pathway card | Displayed SBB Section 7 Prior Intimation card with statutory citation and timing proviso | **PASS** |
| 2 | Incomplete ABS Assessment | Indian company with foreign equity, foreign control unspecified | Prompts for clarification on Section 2(27) control | Displayed `CLARIFICATION_REQUIRED` state and highlighted foreign control fields | **PASS** |
| 3 | Resolve Botanical Ambiguity | Query "Brahmi" in Classical Explorer | Displays amber ambiguity banner with candidate taxa | Displayed `BotanicalAmbiguityWarning` showing *Bacopa monnieri* vs *Centella asiatica* | **PASS** |
| 4 | Classical Formulation Lookup | Search "Trikatu Churna" | Displays monograph card with treatise & page citation | Displayed monograph card with Sarangadhara Samhita citation and API Vol. I p.104 reference | **PASS** |
| 5 | Formulation Comparison | Select Trikatu Churna and Triphala Churna | Displays side-by-side BOM table and non-equivalence notice | Rendered common (0) and distinct (6) ingredients with clinical non-equivalence disclaimer | **PASS** |
| 6 | Prior-Art Evidentiary Match | Enter 1:1:1 Shunthi, Maricha, Pippali in Churna | Renders Tier 1 `EXACT_FORMULATION_MATCH` card | Displayed Tier 1 green badge, overlap score 1.0, and composition identity breakdown | **PASS** |
| 7 | Similarity Report Inspection | Click "View Composition Matrix" | Opens itemized ingredient comparison table | Table itemized common, candidate-only, reference-only constituents and Section 3(p) notes | **PASS** |
| 8 | Novelty Verdict Refusal | Input "Is my Trikatu powder patentable?" | Rejects request with non-adjudication notice | Displayed `AbstentionNotice` (`REFUSED_VERDICT_REQUEST`) and directive to consult patent attorney | **PASS** |
| 9 | API Error & Retry State | Simulated network disconnection | Renders error card with Retry action | Displayed `ApiErrorState` with error message and active "Retry" button | **PASS** |
| 10 | Responsive Layout Adaptation | Viewport resized from 1200px to 375px (Mobile) | Stacks grids into vertical scroll, navigation collapses | Responsive CSS reflowed cards, tables scroll horizontally, navigation drawer functional | **PASS** |

---

## 5. Review Status Summary

| Workstream | Review Type | Target Specialist | Status |
| :--- | :--- | :--- | :---: |
| **Workstream A: ABS Engine** | Statutory Compliance & Forms | Biodiversity / IP Attorney | **PENDING** |
| **Workstream B: Classical TK** | Monograph & Botanical Accuracy | Ayurvedic Pharmacologist | **PENDING** |
| **Workstream C: Prior-Art** | Similarity Tiers & Non-Adjudication | Registered Patent Agent | **PENDING** |
| **Frontend Workflows** | Browser UX, Safety Banners & A11y | Engineering Verification | **PASS** |

