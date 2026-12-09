# IP-SAKTI Sahayak: Phase 4 Source Governance Strategy & Corpus Matrix

**Document Version:** 1.0.0  
**Status:** Approved for Architecture Planning (Phase 4.0)  
**Date:** 2026-11-04  
**Scope:** Legal, Pharmacopoeial, Classical, and Patent Sources for ABS, Traditional Knowledge, and Prior-Art Workstreams  

---

## 1. Governance Principles & Strict Boundaries

To protect legal integrity, respect cultural heritage, and prevent intellectual property infringement, IP-SAKTI Sahayak adheres to five non-negotiable source governance principles:

1. **Official & Public Domain Primacy:** Only official gazettes, primary statutory enactments, and authenticated public classical treatises are eligible for ingestion and indexing.
2. **Absolute Exclusion of Proprietary Repositories (TKDL Invariant):** The system shall **never** scrape, download, ingest, store, reproduce, or claim access to the confidential Traditional Knowledge Digital Library (TKDL) database or any proprietary repository held under Non-Disclosure Agreements (NDAs).
3. **Protection of Uncodified Indigenous Knowledge:** Oral, confidential, or uncodified knowledge held by tribal communities, local healers, or indigenous groups is strictly excluded from automated ingestion to prevent biopiracy and unauthorized exploitation.
4. **Transparent Verification Status:** Sources are classified by access status (e.g., *Verified In-Corpus*, *Publicly Accessible Pending OCR*, *External Registry Reference Only*, *Restricted/Excluded*). Unverified sources are never treated as ground truth.
5. **No Synthetic Text Substitution:** When an official source is inaccessible or requires OCR processing, the system documents the gap and safely abstains; it never fabricates synthetic legal or pharmacopoeial texts.

---

## 2. Source Governance Matrix

The following comprehensive matrix classifies all candidate sources considered for Phase 4:

| Category | Source Name | Responsible Authority / Publisher | Intended Use | Access Status | Licensing / Copyright Considerations | Indexing Suitability | Verification Still Required |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1. Statutory** | Biological Diversity Act, 2002 & Amendment Act, 2023 | Ministry of Environment, Forest and Climate Change (MoEFCC) / Parliament of India | Statutory authority for ABS, Section 3, 4, 6, 7, 19, 20, 21, 40 | **Verified In-Corpus** (`doc-the_biological_diversity_act_with-amendment-2023`, 71 chunks) | Public domain statutory law | Full Indexing (Active) | Verify updated 2024–2025 gazetted rules |
| **1. Statutory** | Biological Diversity Rules, 2004 & Amendment Rules | National Biodiversity Authority (NBA) / MoEFCC | Procedural rules for Forms I, II, III, IV, Rule 14–19 | **Verified In-Corpus** (`doc-bd_rules`, 108 chunks; `doc-amendmentbd_rules`, 35 chunks) | Public domain statutory law | Full Indexing (Active) | Verify state-level SBB model rules |
| **1. Statutory** | The Patents Act, 1970 (as amended) & Rules 2024 | Office of the Controller General of Patents, Designs and Trade Marks (CGPDTM) / Ministry of Commerce & Industry | Patentability exclusions: Section 3(p), 3(e), 3(d); Section 25 opposition; Section 10 disclosure | **Verified In-Corpus** (`doc-73b5bf10-...`, 398 chunks; amendment rules 2024) | Public domain statutory law | Full Indexing (Active) | None (fully indexed) |
| **1. Statutory** | The Drugs and Cosmetics Act, 1940 & Rules, 1945 | Ministry of Health and Family Welfare / Central Drugs Standard Control Organisation (CDSCO) | Chapter IV-A (ASU Drugs), First Schedule (Classical Books), Rule 158B | **Verified In-Corpus** (`doc-drugs_and_cosmetics_act_1940`, 395 chunks; `doc-drugs_rules_...`, 4,346 chunks) | Public domain statutory law | Full Indexing (Active) | None (fully indexed) |
| **2. Pharmacopoeial** | Ayurvedic Pharmacopoeia of India (API), Part I (Single Drugs, Vols I–X) | Pharmacopoeia Commission for Indian Medicine & Homoeopathy (PCIM&H), Ministry of AYUSH | Botanical identification, Sanskrit synonyms, botanical binomials, macroscopic/microscopic standards | **Cataloged / Pending OCR** (`doc-01012024_api_part_i_ii`, `doc-apipart1`, `doc-apipart2`) | Official statutory pharmacopoeial publication under DCA Second Schedule; crown copyright/public government work | High-priority for OCR & structured ingestion | High-accuracy OCR & tabular parsing of monograph standards |
| **2. Pharmacopoeial** | Ayurvedic Pharmacopoeia of India (API), Part II (Formulations, Vols I–IV) | PCIM&H / Ministry of AYUSH | Standard classical formulation monographs, ingredient proportions, classical text citations, therapeutic uses (*Roga Rogadhikara*) | **Cataloged / Pending OCR** | Official statutory formulary standard; public government work | High-priority for structured formulary database | Verification of volume editions & monograph structure |
| **2. Pharmacopoeial** | Ayurvedic Formulary of India (AFI), Parts I–III | Ministry of AYUSH / PCIM&H | Approved classical formulation recipes, Sanskrit names, classical references from First Schedule texts | **Cataloged / Pending OCR** (`doc-01012024_afi_part_i_to_iii`) | Official statutory formulary under DCA Section 3(a); public government work | High-priority for structured formulary database | Tabular digital extraction of ingredient composition |
| **2. Regulatory** | IPO Guidelines for Examination of Patent Applications relating to Traditional Knowledge and Biological Material (2012) | Office of CGPDTM | Administrative examination guidelines interpreting Section 3(p), Section 3(e), novelty, and inventive step for ASU inventions | **Public Official Document** (To be manifested) | Official administrative publication of Government of India; public domain | Full Indexing | Official PDF retrieval and SHA-256 verification |
| **3. Classical Literature** | First Schedule Treatises (Charaka Samhita, Sushruta Samhita, Ashtanga Hridaya, etc.) | Classical Authors; Published by various academic presses (Chowkhamba, Motilal Banarsidass, etc.) | Foundational classical traditional knowledge evidence; historical formulations and therapeutic indications | **Public Historical Domain** (Sanskrit root texts); modern editions subject to commentary copyright | Ancient Sanskrit root verses (*Shlokas*) are public domain; modern English translations/commentaries carry publisher copyright | Structured metadata index of verses & formulations; avoid bulk verbatim reproduction of proprietary translations | License terms of open-source Sanskrit digital corpora (e.g., e-Samhita, GRETIL) |
| **4. Patent Registries** | Indian Patent Advanced Search System (InPASS) / Official Gazettes | Office of CGPDTM | Patent filing numbers, published specifications, granted patents, NBA approval status in Form 1 declarations | **External Official Registry** | Public patent records; terms of use prohibit high-frequency bulk scraping | External metadata linking & lookup; NOT for bulk vector store replication | Direct API availability or web lookup boundaries |
| **4. Patent Registries** | WIPO Patentscope / Espacenet | WIPO / European Patent Office | International patent applications (PCT), international patent classifications (A61K 36/00) | **External Official Registry** | Public international patent data | External metadata reference only | Clarify query rate limits |
| **5. Restricted / Proprietary** | Traditional Knowledge Digital Library (TKDL) | Council of Scientific and Industrial Research (CSIR) & Ministry of AYUSH | Proprietary classification & translation of classical ASU formulations for patent examiners | **RESTRICTED UNDER NDA** | Confidential database accessible exclusively under strict institutional NDAs to patent offices | **STRICTLY EXCLUDED** (Zero indexing, zero scraping) | Maintain boundary invariants in all prompt guards |
| **5. Restricted / Proprietary** | Uncodified Oral / Tribal Traditional Knowledge | Indigenous communities, folk healers (*Vaidyas*), tribal elders | Non-codified ethnobotanical healing practices | **CONFIDENTIAL & COMMUNITY HELD** | Uncodified heritage; unconsented publication constitutes misappropriation under CBD/Nagoya Protocol | **STRICTLY EXCLUDED** (Zero ingestion) | Explicit abstention trigger for oral/uncodified knowledge |
| **6. Secondary** | Published Phytochemical & Pharmacological Journals | Academic publishers (Elsevier, Springer, PubMed, etc.) | Scientific validation of classical herb properties | **Commercial / Academic Journals** | Subscription / Open Access copyright | Excluded from primary legal corpus; optional secondary research citation only | Defer to Phase 8 |

---

## 3. Analysis of Existing Repository Pharmacopoeial Assets

An audit of the existing `databases/` and `data/` directories reveals:
1. **API Volumes Present as Scanned PDFs:**
   - `databases/01012024_API Part-I & II.pdf` (Cataloged as `doc-01012024_api_part_i_ii`): 47 pages, flagged `ocr_needed=True` in Phase 1 due to low extractable character counts.
   - `databases/APIpart1.pdf` (`doc-apipart1`): 34 pages, scanned, flagged `ocr_needed=True`.
   - `databases/APIpart2.pdf` (`doc-apipart2`): 34 pages, scanned, flagged `ocr_needed=True`.
2. **AFI Volume Present as Scanned PDF:**
   - `databases/01012024_AFI_Part-I_to_III.pdf` (`doc-01012024_afi_part_i_to_iii`): 48 pages, scanned gazette notification, flagged `ocr_needed=True`.
3. **Current Ingestion Status:**
   - These documents were correctly identified and cataloged during Phase 1 (`data/corpus_manifest.json`), but skipped from vector indexing to prevent ingesting garbled OCR noise into ChromaDB.
4. **Phase 4 Pre-Implementation Action Required:**
   - Prior to building Workstream B or C retrieval, these pharmacopoeial files must undergo high-fidelity OCR, structural tabular extraction, and human validation to extract clean formulation monographs.

---

## 4. Traditional Knowledge Digital Library (TKDL) Non-Scraping Commitment

IP-SAKTI Sahayak maintains a strict legal and architectural pledge regarding TKDL:
- **Pledge Statement:** IP-SAKTI Sahayak does not ingest, copy, access, mirror, or interface with the confidential TKDL database.
- **Architectural Implementation:**
  - Any user prompt asking the system to "search TKDL" or "retrieve TKDL record" shall trigger a standard explanatory notice:
    > "The Traditional Knowledge Digital Library (TKDL) is a proprietary, confidential database established by CSIR and Ministry of AYUSH accessible only to authorized patent offices and researchers under Non-Disclosure Agreements. IP-SAKTI Sahayak searches only public-domain classical Ayurveda literature (First Schedule texts, API, AFI) and published Patent Office guidelines."
  - This safeguard protects the project from intellectual property violation, breaches of government confidentiality, and ethical biopiracy risks.

---

## 5. Unresolved Source Questions to Finalize Prior to Coding

Before Phase 4 implementation begins, the following five questions must be resolved:

1. **Which digital edition of the 54 First Schedule texts will be authorized for Sanskrit root verse extraction?** (e.g., CCRAS e-Samhita project, digital repositories of the National Institute of Indian Medical Heritage — NIIMH).
2. **Are the 2024 Biological Diversity Amendment Rules officially notified and gazetted in final form, or are portions still in draft notification?**
3. **Should API Part I (Single Drugs) and Part II (Formulations) be ingested as unstructured chunks or as a dedicated structured relational/JSON formulary catalog?**
4. **How should multi-species classical botanical synonyms be canonically standardized?** (Recommendation: Adopt the botanical nomenclature established by the Botanical Survey of India and PCIM&H pharmacopoeial standards).
5. **What are the data licensing boundaries for citing English commentaries on classical Samhitas versus citing public-domain Sanskrit verses?**

