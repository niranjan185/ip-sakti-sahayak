# IP-SAKTI Sahayak: Phase 4 Requirements Specification

**Document Version:** 1.0.0  
**Status:** Approved for Architecture Planning (Phase 4.0)  
**Date:** 2026-11-04  
**Scope:** Access & Benefit-Sharing (ABS), Traditional Knowledge Assistance, Prior-Art Assistance  

---

## 1. Executive Summary & Objective

Phase 4 extends **IP-SAKTI Sahayak** from foundational legal retrieval, formulation classification (Phase 2), and multi-jurisdictional statutory routing (Phase 3) into specialized procedural and technical workflows:
1. **Workstream A: Access and Benefit-Sharing (ABS) Assistance:** Navigating the statutory approvals required under the Biological Diversity Act, 2002 (as amended by the Biological Diversity (Amendment) Act, 2023) and the Biological Diversity Rules.
2. **Workstream B: Traditional Knowledge Assistance:** Identifying, verifying, and attributing public classical Ayurveda knowledge while strictly excluding confidential, restricted, or proprietary repositories (such as the Traditional Knowledge Digital Library — TKDL).
3. **Workstream C: Prior-Art Assistance:** Systematically evaluating candidate formulations against documented classical texts, ingredient synonyms, and Section 3(p) statutory patentability exclusions without issuing definitive legal or novelty opinions.

This document formalizes the functional, procedural, and safety requirements for Phase 4.

---

## 2. Workstream A: Access and Benefit-Sharing (ABS) Requirements

### 2.1 Statutory & Institutional Context
The ABS module operates strictly within the four-corner statutory framework established by:
- The Biological Diversity Act, 2002 (Act No. 18 of 2003).
- The Biological Diversity (Amendment) Act, 2023 (Act No. 10 of 2023).
- The Biological Diversity Rules, 2004, and enacting state/central amendments.
- The Guidelines on Access to Biological Resources and Associated Knowledge and Benefits Sharing Regulations, 2014.
- Statutory Bodies: National Biodiversity Authority (NBA, Section 8), State Biodiversity Boards (SBBs, Section 22), and Biodiversity Management Committees (BMCs, Section 41).

### 2.2 Functional Requirements

#### REQ-ABS-01: Deterministic NBA Form Selector
The system shall implement a deterministic, inspectable decision engine to assist users in identifying the appropriate statutory application form:
- **Form I (Access for Research or Commercial Utilization):** Governed by Section 19(1) and Rule 14. Applicable to persons covered under Section 3(2) (non-Indian citizens, non-residents, foreign entities, or Indian entities with foreign participation in share capital or management) seeking access to biological resources or associated knowledge.
- **Form II (Transfer of Research Results):** Governed by Section 4 and Rule 16. Applicable to any person seeking prior approval to transfer the results of research relating to biological resources obtained from India to a person specified under Section 3(2).
- **Form III (Application for Intellectual Property Rights):** Governed by Section 6(1) and Rule 18. Applicable to any person (Indian or foreign) seeking to apply for any intellectual property right, inside or outside India, for any invention based on any research or information on a biological resource obtained from India.
- **Form IV (Third-Party Transfer of Accessed Material):** Governed by Section 20 and Rule 19. Applicable to persons who have accessed biological resources or knowledge under Form I seeking to transfer such resources or knowledge to a third party.

#### REQ-ABS-02: State Biodiversity Board (SBB) Intimation Routing
- Under Section 7, Indian citizens and domestic entities without foreign participation seeking commercial utilization of biological resources must give prior intimation to the concerned SBB in the prescribed form and manner.
- The system shall evaluate applicant status and clearly route Indian commercial users to SBB intimation pathways rather than NBA Form I.

#### REQ-ABS-03: Statutory Exemption Analysis
The system shall identify and disclose potential statutory exemptions introduced or modified under the Biological Diversity (Amendment) Act, 2023:
- **AYUSH Practitioners Exemption:** Registered AYUSH practitioners and codified traditional knowledge users practicing indigenous medicine.
- **Cultivated Medicinal Plants Exemption:** Exemption from SBB intimation for cultivated medicinal plants and their products, subject to certificate of origin requirements under amended rules.
- **Normally Traded as Commodities (NTAC):** Biological resources notified by the Central Government under Section 40 as normally traded commodities (exempt from provisions of the Act when traded strictly as commodities).
- **Collaborative Research Exemption:** International collaborative research projects approved by the Central Government under Section 5.

#### REQ-ABS-04: Non-Calculation Invariant for Benefit-Sharing Percentages
- **Strict Limitation:** The system shall **NEVER** calculate, predict, or invent specific monetary benefit-sharing amounts or negotiated percentages.
- **Permissible Output:** The system may summarize published statutory fee ranges or percentage guidelines from the 2014 ABS Regulations (e.g., 0.1% to 0.5% of ex-factory sale price depending on turnover brackets) strictly as informational statutory references, while stating that final benefit-sharing terms are determined solely by the NBA/SBB on a case-by-case basis.

#### REQ-ABS-05: Missing Information & Safe Abstention Triggers
The ABS engine shall withhold categorical form assignment and trigger clarification or safe abstention when:
- Applicant citizenship or corporate ownership structure is unspecified.
- Biological source provenance (wild-harvested vs. cultivated) is ambiguous.
- The country or registry of patent filing is unstated.
- State-specific SBB procedural rules or local benefit-sharing levy orders are unindexed.

---

## 3. Workstream B: Traditional Knowledge Assistance Requirements

### 3.1 Source Categorization & Boundary Governance

```
                    Traditional Knowledge Sources
                                │
        ┌───────────────────────┴───────────────────────┐
        ▼                                               ▼
Public Classical Literature                   Restricted / Proprietary Repositories
(Permissible for Indexing & Citation)        (STRICTLY EXCLUDED from Ingestion)
  ├── DCA 1940 First Schedule Books            ├── Traditional Knowledge Digital Library (TKDL)
  │    (Charaka, Sushruta, Ashtanga, etc.)     │    (Confidential under NDA / IP Office Treaties)
  ├── Ayurvedic Pharmacopoeia of India (API)   ├── Uncodified Oral / Tribal Knowledge
  └── Ayurvedic Formulary of India (AFI)       └── Confidential Commercial Dossiers
```

### 3.2 Functional Requirements

#### REQ-TK-01: Public Classical Literature Grounding
The system shall restrict Traditional Knowledge evidence strictly to verified public-domain classical sources:
- Classical texts specified in the First Schedule of the Drugs & Cosmetics Act, 1940 (54 authoritative treatises).
- Official publications of the Pharmacopoeia Commission for Indian Medicine & Homoeopathy (PCIM&H), specifically the Ayurvedic Pharmacopoeia of India (API) and Ayurvedic Formulary of India (AFI).
- Verified public statutory guidelines, specifically the Indian Patent Office *Guidelines for Examination of Patent Applications relating to Traditional Knowledge and Biological Material (2012)*.

#### REQ-TK-02: Strict Exclusion of Proprietary TKDL Material
- The system shall **NEVER** scrape, ingest, clone, reproduce, or claim access to the confidential database of the Traditional Knowledge Digital Library (TKDL).
- The system shall explicitly disclose that TKDL is a restricted repository accessible only to authorized patent examiners and approved institutions under Non-Disclosure Agreements, and that IP-SAKTI Sahayak's prior-art checks rely exclusively on public classical texts.

#### REQ-TK-03: Classical Formulation & Ingredient Provenance Linking
- For any classical formulation or ingredient, the system shall retrieve and display exact textual citations:
  - Classical Text Name and Chapter/Section (e.g., *Charaka Samhita*, *Chikitsa Sthana*, Chapter 3).
  - Ayurvedic Pharmacopoeia of India reference (e.g., *API, Part II, Vol. I, Monograph 14*).
  - Standard formulation name in Sanskrit / Devanagari alongside transliterated English.
  - Recognized classical therapeutic indications (*Roga Rogadhikara*).

#### REQ-TK-04: Section 3(p) Statutory Guidance
- The system shall explain the relationship between documented classical knowledge and Section 3(p) of the Patents Act, 1970 ("an invention which in effect, is traditional knowledge or which is an aggregation or duplication of known properties of traditionally known component or components").
- The system shall cite relevant IPO examination criteria (e.g., teaching that mere combination of known herbs without synergistic demonstration is barred under Section 3(e) and 3(p)).
- **Safety Boundary:** The system shall **NEVER** state that an invention is definitively unpatentable or that a patent will be refused; it must state evidentiary findings and advise consultation with a registered patent attorney.

---

## 4. Workstream C: Prior-Art Assistance Requirements

### 4.1 Match Level Taxonomy
The system must distinguish five fundamentally different levels of similarity and **never** treat them as equivalent:

```
Match Level 1: EXACT_FORMULATION_MATCH
  └── Identical classical formulation name, composition, and processing method.

Match Level 2: INGREDIENT_OVERLAP
  └── Shares one or more active botanical/mineral ingredients; proportions or carriers differ.

Match Level 3: SIMILAR_FORMULATION_MODALITY
  └── Classical active ingredients adapted to novel delivery formats (e.g. nano-emulsion, capsule).

Match Level 4: SIMILAR_THERAPEUTIC_INDICATION
  └── Different herbal constituents targeting the same clinical pathology (e.g. Prameha / Diabetes).

Match Level 5: CONTEXTUAL_PRIOR_ART_RELEVANCE
  └── Public literature or statutory guideline discussing efficacy of the constituent compounds.
```

### 4.2 Functional Requirements

#### REQ-PA-01: Botanical Nomenclature & Synonym Resolution
Ayurvedic formulations use multi-layered nomenclature. The prior-art engine shall resolve:
- Sanskrit / Classical Name (e.g., *Amalaki*, *Dhatri*).
- Vernacular / Common Trade Name (e.g., *Amla*, *Indian Gooseberry*).
- Botanical Binomial Nomenclature (e.g., *Phyllanthus emblica* L., syn. *Emblica officinalis* Gaertn.).
- Plant Part Used (e.g., *Phala* [fruit], *Twak* [bark], *Mula* [root]).
- Multi-source botanical ambiguity: Where a single classical name refers to multiple distinct botanical species (e.g., *Brahmi* as *Bacopa monnieri* vs. *Centella asiatica*), the system shall flag the botanical divergence and verify both candidates.

#### REQ-PA-02: Compositional Comparison Matrix
- When evaluating a candidate formulation against classical literature, the system shall generate an itemized comparison matrix showing:
  - In-candidate ingredients matching classical formula.
  - Classical ingredients missing from candidate.
  - Novel/synthetic adjuvants present in candidate not found in classical text.
  - Declared processing method (*Bhavana*, *Shodhana*, *Kwatha*) vs. classical method.

#### REQ-PA-03: Prior-Art Evidentiary Match Report Schema
The output shall adhere to a strict structured schema:
- `candidate_formulation`: Input formulation name and declared constituents.
- `match_classification`: Exact Match, Ingredient Overlap, Similar Modality, or Indication Overlap.
- `classical_references`: List of verified First Schedule / API monographs with chapter/verse pinpoints.
- `botanical_entities_verified`: Matched botanical binomials with official pharmacopoeial accepted names.
- `statutory_provisions_applicable`: Section 3(p), Section 3(e), Section 3(d), Section 2(1)(j).
- `confidence_level`: `High`, `Medium`, `Low`, or `Abstain`.
- `evidentiary_limitations`: Explicit disclosure of unindexed classical volumes, scanned pages, or unverified botanical variants.

#### REQ-PA-04: Non-Adjudication Invariant
- The prior-art assistant is an **evidence discovery tool**, not a patent office or judicial tribunal.
- The system shall use strictly qualified evidentiary language:
  - *Permissible:* "The retrieved classical texts in API Part II disclose a formulation titled 'Trikatu Churna' comprising identical proportions of Piper nigrum, Piper longum, and Zingiber officinale. This documentation constitutes public prior art relevant to evaluation under Section 3(p)."
  - *Impermissible:* "This formulation is not novel and cannot be patented under Section 3(p)."

---

## 5. Non-Functional & Safety Requirements

### NFR-01: Jurisdictional Isolation Preservation
- ABS and Traditional Knowledge inquiries shall operate within `INDIA` or `COMPARATIVE` jurisdiction modes.
- ABS workflows under the Biological Diversity Act, 2002 must never retrieve foreign statutes (e.g., US Plant Patent Act, EU Directives) as domestic compliance authorities.

### NFR-02: Fail-Closed Uncertainty & Safe Abstention
- If a query cannot be matched against verified indexed texts, the system shall safely abstain and provide guidance on consulting official bodies (NBA, SBB, IPO) or certified legal counsel.
- The system must not extrapolate unindexed volumes of API or AFI.

### NFR-03: Human-in-the-Loop Escalation Requirements
- Every ABS and prior-art report must clearly display a standardized disclaimer:
  > **Statutory Disclaimer:** This analysis is an automated evidentiary compilation generated from public statutes and classical texts. It does not constitute legal advice, patentability certification, or official clearance from the National Biodiversity Authority or Indian Patent Office. Consultation with registered patent agents and legal professionals is required prior to commercialization or filing.

