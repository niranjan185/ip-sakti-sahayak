# Phase 5 — Task 5.2.1: Extraction Reconciliation & Semantic Integrity Audit Report

**Task Status:** Complete & Fully Verified  
**Date:** November 2026  
**Audit Target:** Deterministic Extraction Pipeline & Staged Artifacts (`data/graph/staging/extraction/`)  
**Extractor Version:** `5.2.1`  
**Dedicated Extractor Tests:** **22/22 passed** in [test_graph_extractor.py](file:///d:/projects/ip-sakti-sahayak/tests/test_graph_extractor.py) (1.82s)  
**Dedicated Graph Engine Tests:** **54/54 passed** in [test_graph_engine.py](file:///d:/projects/ip-sakti-sahayak/tests/test_graph_engine.py) (1.56s)  
**Full Repository Test Suite:** **343/343 passed** across all 20 test suites (71.56s, 0 failures)  
**Historical Benchmarks:**  
- Phase 3 Benchmark: **95.0% (57/60 passed)** strictly preserved  
- Phase 4 Master Benchmark: **96.67% (87/90 passed)** strictly preserved  
**Vector Partitions:** `ayurveda_legal_corpus` (5,946 chunks), `ayurveda_classical_formulary_corpus` (7 chunks) strictly invariant  
**Critical Boundary:** Production database `data/graph/legal_kg.db` strictly unpopulated / non-existent (`production_db_written = False`)  

---

## 1. Executive Summary & Audit Census

Task 5.2.1 conducted a rigorous reconciliation and semantic integrity audit of the extraction layer generated under Task 5.2. The audit investigated numerical discrepancies identified in the initial extraction report, performed an in-depth legal analysis of candidate relationships (specifically `GOVERNED_BY`), audited point-in-time temporal evidence, verified cryptographic provenance hashes, and established complete byte-for-byte determinism across repeated extraction cycles.

All candidate records reside exclusively in `data/graph/staging/extraction/`. **Zero writes were performed to `data/graph/legal_kg.db`**, **no relationships were marked `VERIFIED`**, and **zero vector database modifications were permitted**.

### Staging Verification Census (100% Reconciled)

| Metric Category | Staged Artifact | Staged Total | Exact Sub-Category Breakdown | Reconciliation Status |
| :--- | :--- | :--- | :--- | :--- |
| **Entities** | `entities.jsonl` | **2,575** | Statutory: **2,544** (1,503 Rule, 444 Section, 431 Clause, 138 Form, 11 Legal Instrument, 8 Governing Body, 4 Act, 3 Jurisdiction, 2 Schedule)<br>Non-Statutory: **31** (21 Botanical Entity, 7 Formulation, 3 Classical Text) | 100% matched across JSONL, summary JSON, and report. Typo (2,543) in report resolved. |
| **Relationship Candidates** | `relationship_candidates.jsonl` | **5,102** | Statutory: **5,054** (2,516 `APPLIES_IN_JURISDICTION`, 1,494 `HAS_RULE`, 444 `HAS_SECTION`, 431 `HAS_CLAUSE`, 138 `PRESCRIBES_FORM`, 28 `AMENDS`, 2 `HAS_SCHEDULE`, 1 `SUPERSEDES`)<br>Contextual: **39** (25 `CONTAINS_BOTANICAL_ENTITY`, 7 `BELONGS_TO_TEXT`, 7 `CONTAINS_FORMULATION`)<br>Administrative: **6** (`ADMINISTERED_BY`)<br>Documentary: **3** (`REFERENCES`) | 100% matched across JSONL, summary JSON, and report. Reconciled 3 `REFERENCES` edges and quarantined 28 `GOVERNED_BY` edges. |
| **Temporal Candidates** | `temporal_candidates.jsonl` | **746** | `ACTIVE`: **722** (100% with explicit ISO `effective_from` date)<br>`UNKNOWN`: **24** (23 WIPO GRATK Treaty/Articles + 1 PIB Advisory) | Missing dates resolved. Zero ACTIVE records lack `effective_from`. |
| **Collisions Handled** | `entity_collisions.json` | **3,690** | `MERGE_SAME_PROVISION`: **3,690** (multi-chunk text and provenance aggregation) | Deterministic merging without metadata loss. |
| **Unresolved Candidates** | `unresolved_candidates.jsonl` | **41** | `DEFINITIONAL_SCOPE_QUARANTINED`: **28** (21 botanicals BDA s.2(c) + 7 formulations DCA s.3(a))<br>`TARGET_NOT_FOUND`: **10** (8 BDA 2023 amendment targets + 2 Sitopaladi ingredients)<br>`DOMAIN_RANGE_MISMATCH`: **3** (Delegation to legal instruments) | Staged quarantine for human/curated review in Task 5.3. |

---

## 2. Root Cause Analysis & Reconciliation

### 2.1 The 3-Record Discrepancy in Relationship Candidates

The Task 5.2 report cited 5,127 staged relationship candidates, whereas `extraction_summary.json` and `relationship_candidates.jsonl` contained 5,130 records.

- **Root Cause:** In `RelationshipExtractor.extract_classical_and_botanical_relationships`, cross-references linking the First Schedule of the Drugs and Cosmetics Act, 1940 (`sched:in-dca-1940-sched1`) to the three recognized classical treatises were generated:
  1. `cand:schedin-dca-1940-sched1-references-textashtanga-hridaya`
  2. `cand:schedin-dca-1940-sched1-references-textbhaishajya-ratnavali`
  3. `cand:schedin-dca-1940-sched1-references-textsarangadhara-samhita`
  These 3 candidates are valid documentary edges of type `REFERENCES` (category `DOCUMENTARY`), carrying pinpoint citation `"First Schedule, Drugs and Cosmetics Act, 1940 (See section 3(a))"`.
- **Defect:** In the Task 5.2 report draft, Table 5.1 contained 13 rows totaling 5,127, completely omitting the `REFERENCES` row (count 3, category `DOCUMENTARY`).
- **Resolution:** The candidate records themselves were valid. Table 5.1 of `PHASE5_TASK_5_2_REPORT.md` has been updated to include the `REFERENCES` relationship row, restoring mathematical alignment.

### 2.2 The Statutory Entity Count Discrepancy (2,544 vs. 2,543)

- **Root Cause:** In Section 1 of `PHASE5_TASK_5_2_REPORT.md`, the text stated *"2,543 statutory entities"*.
- **Calculation:** Summing the statutory entity categories extracted by the pipeline:
  $$\text{Statutory} = 1503 \text{ (Rule)} + 444 \text{ (Section)} + 431 \text{ (Clause)} + 138 \text{ (Form)} + 11 \text{ (Legal Instrument)} + 8 \text{ (Governing Body)} + 4 \text{ (Act)} + 3 \text{ (Jurisdiction)} + 2 \text{ (Schedule)} = \mathbf{2,544}$$
  Non-statutory entities:
  $$\text{Non-Statutory} = 21 \text{ (Botanical Entity)} + 7 \text{ (Formulation)} + 3 \text{ (Classical Text)} = \mathbf{31}$$
  $$\text{Total Entities} = 2544 + 31 = \mathbf{2,575}$$
- **Resolution:** The JSONL file and summary JSON have always contained exactly 2,575 entities (2,544 statutory + 31 non-statutory). The draft report contained an off-by-one clerical error (2,543), which has now been corrected in `PHASE5_TASK_5_2_REPORT.md`.

---

## 3. Legal Relationship Semantic Audit: `GOVERNED_BY`

### 3.1 Statutory Definition vs. Affirmative Regulatory Governance

The Task 5.2 pipeline staged 28 `GOVERNED_BY` relationship candidates:
- 21 edges from botanical taxa to `act:in-bda-2002` citing Section 2(c).
- 7 edges from classical formulations to `act:in-dca-1940` citing Section 3(a).

A thorough legal analysis confirms that treating these provisions as affirmative regulatory governance links (`GOVERNED_BY`) represents a semantic overreach:

1. **Biological Diversity Act, 2002 — Section 2(c):**
   - Section 2(c) is an interpretative, definitional provision stating that *"biological resources means plants, animals and micro-organisms or parts thereof..."*
   - It defines a class of subject matter. It does **not** create regulatory obligations, permissions, or prohibitions upon a botanical taxon in the abstract.
   - Affirmative regulatory governance under the BDA applies to **actions** (access, transfer of research results, commercial utilization, applying for IPR) undertaken by **specific classes of persons** (non-Indian persons/entities under s.3, domestic commercial entities under s.7, patent applicants under s.6). Furthermore, Indian local vaids and hakims are expressly exempted under the proviso to Section 7.
   - Asserting that a botanical taxon in isolation is "governed by" the Act misrepresents statutory definitions as affirmative regulatory compliance mandates.

2. **Drugs and Cosmetics Act, 1940 — Section 3(a):**
   - Section 3(a) defines *"Ayurvedic, Siddha or Unani drug"* by reference to the authoritative treatises listed in the First Schedule.
   - This provision establishes statutory classification. It does not by itself impose licensing, manufacturing, or inspection duties on the classical formulation recipe.
   - Regulatory governance is exercised under Chapter IVA (Sections 33B to 33O) and Drugs Rules 1945 Parts XVI, XVII, and XVIII over **manufacturers, licensees, and sellers**.

### 3.2 Quarantine Routing Decision

In accordance with the Task 5.2.1 directive to disentangle statutory definitions from regulatory governance without inventing unapproved ontology types:
- The 28 definitional links were removed from `relationship_candidates.jsonl`.
- All 28 candidates were routed to `unresolved_candidates.jsonl` under `candidate_type="DEFINITIONAL_SCOPE_QUARANTINED"`, preserving complete documentary evidence, source chunk citations, and explicit failure reasons:
  - Botanical taxa: *"Statutory definition under Section 2(c) BDA 2002 classifies 'biological resources' but does not establish affirmative regulatory governance over botanical taxa in isolation without an operational access nexus"*
  - Formulations: *"Statutory definition under Section 3(a) DCA 1940 defines 'Ayurvedic drug' by reference to First Schedule treatises, but does not establish affirmative regulatory governance obligations over the formulation in isolation without a manufacturing/sale licensing nexus"*
- The `RelationshipType.GOVERNED_BY` remains an approved relationship type in `backend/app/services/graph/models.py` for genuine affirmative regulatory governance edges (e.g., when a verified license or regulatory obligation is linked in Task 5.3), but the candidate relationship pool is now cleansed of definitional overreach.
- This adjustment reduced candidate edges in `relationship_candidates.jsonl` from 5,130 to **5,102**, and increased `unresolved_candidates.jsonl` from 13 to **41**.

---

## 4. Temporal Evidence Audit & Lifecycle Consistency

The audit evaluated all 746 temporal candidate records in `temporal_candidates.jsonl` against the requirements for explicit entry-into-force dates and safe abstention.

### 4.1 Remediation of Dates in Document Specifications

Two `ACTIVE` candidate records previously had `effective_from == None`:
1. `inst:amendmentbd-rules-2025`: Official gazette notification G.S.R. 295(E) dated 6th May 2025 was listed in `corpus_manifest.json` with an explicit commencement date of 1st November 2025. This metadata was missing in `structural_parser.py`.
   - **Remediation:** Added `publication_date="2025-05-06"` and `commencement_date="2025-11-01"` to `DOCUMENT_SPECIFICATIONS["doc-amendmentbd_rules"]`. Its `effective_from` is now `"2025-11-01"`. As of November 2026, the enactment is operative and properly `ACTIVE`.
2. `inst:ayurvedic-aahar-advisory-2022`: This document is a PIB press release / advisory release summarizing FSSAI regulations, not a primary statute with an official gazette commencement notification.
   - **Remediation:** Set `publication_date="2022-07-29"`, `commencement_date=None`, and `temporal_status=TemporalEvaluationResult.UNKNOWN` in `DOCUMENT_SPECIFICATIONS["doc-ayurvedic_aahar_products"]`.

### 4.2 Temporal Audit Metrics

Following remediation:
- **Total Temporal Candidates:** 746 (14 document roots + 732 statutory sections/articles).
- **`ACTIVE` Records:** 722 records. **Zero records have `effective_from == None`** (100% carry valid ISO YYYY-MM-DD dates).
- **`UNKNOWN` Records:** 24 records (23 for WIPO GRATK Treaty due to pending ratification/entry into force + 1 for Ayurvedic Aahar Advisory).
- **Point-in-Time Evaluation:** All point-in-time lifecycle queries continue to be evaluated strictly through `GraphEngine.evaluate_temporal_status(subject_id, as_of_date)`.

---

## 5. Provenance & Cryptographic Evidence Audit

An automated census script (`scratch/audit_provenance.py`) verified every provenance block across all staging records:

1. **Document ID Fidelity:**
   - 100% of corpus document IDs in `entities.jsonl` and `relationship_candidates.jsonl` match canonical documents in `data/corpus_manifest.json` or approved formulary datasets.
2. **Cryptographic SHA-256 Fidelity:**
   - 100% of document SHA-256 hashes match the authoritative 64-character lowercase hexadecimal hash recorded in `data/corpus_manifest.json`.
3. **Chunk ID Existence:**
   - In `entities.jsonl`: 100% of chunk IDs exist in `data/processed/structural_chunks/` or formulary monograph files.
   - In `relationship_candidates.jsonl`: The 6 `ADMINISTERED_BY` relationships previously used synthetic IDs (`f"{doc_id}_admin"`). These were updated to point directly to authentic corpus section chunks:
     - `act:in-bda-2002 -> body:in-nba`: `doc-the_biological_diversity_act_with_amendment_2023-sec-8` (Section 8: National Biodiversity Authority)
     - `act:in-bda-2002 -> body:in-sbb`: `doc-the_biological_diversity_act_with_amendment_2023-sec-22` (Section 22: State Biodiversity Boards)
     - `act:in-patents-1970 -> body:in-cgpdtm`: `doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-73` (Section 73: CGPDTM)
     - `act:in-dca-1940 -> body:in-cdsco`: `doc-drugs_and_cosmetics_act_1940-sec-5-intro` (Section 5: DTAB / CDSCO)
     - `inst:trips-1994 -> body:intl-wto`: `doc-trips-1994-art-68` (Article 68: WTO Council for TRIPS)
     - `inst:cbd-1992 -> body:intl-scbd`: `doc-cbd-1992-art-24` (Article 24: CBD Secretariat)
   - Following this update, **100% of relationship candidates reference authentic corpus chunk IDs**.

---

## 6. Determinism & Verification Suite

### 6.1 Byte-for-Byte Determinism

Two consecutive full pipeline executions were executed and compared via SHA-256 hash digests:

| Staged File | Run 1 SHA-256 Digest | Run 2 SHA-256 Digest | Byte-for-Byte Match |
| :--- | :--- | :--- | :---: |
| `entities.jsonl` | `ef33c8b118e8fc24...` | `ef33c8b118e8fc24...` | **MATCH** |
| `relationship_candidates.jsonl` | `c10236f923c24683...` | `c10236f923c24683...` | **MATCH** |
| `temporal_candidates.jsonl` | `55eacc209d56fabe...` | `55eacc209d56fabe...` | **MATCH** |
| `entity_collisions.json` | `2144e74a48ca0b02...` | `2144e74a48ca0b02...` | **MATCH** |
| `unresolved_candidates.jsonl` | `f6b1a9dd51af7a59...` | `f6b1a9dd51af7a59...` | **MATCH** |

### 6.2 Test Suite Execution

- **`test_graph_extractor.py`:** **22/22 passed** in 1.82s (added 4 new tests verifying `REFERENCES` extraction, `DEFINITIONAL_SCOPE_QUARANTINED` routing, temporal `effective_from` integrity, and administrative chunk fidelity).
- **`test_graph_engine.py`:** **54/54 passed** in 1.56s.
- **Full Repository Suite:** **343/343 passed** across all 20 test modules (71.56s, 0 errors, 0 failures).

### 6.3 Historical Benchmarks & Vector Isolation

- **Phase 3 Benchmark (`run_benchmark.py`):** **95.0% (57/60 passed)** strictly preserved.
  - Citation Provenance Accuracy: 100.0%
  - True Positive Abstention: 100.0%
  - Contamination Events: 0 (0.0%)
- **Phase 4 Master Benchmark (`run_master_benchmark.py`):** **96.67% (87/90 passed)** strictly preserved.
  - Workstream A (ABS): 10/10 (100.0%)
  - Workstream B (Traditional Knowledge): 10/10 (100.0%)
  - Workstream C (Prior Art): 10/10 (100.0%)
- **ChromaDB Vector Partitions:**
  - `ayurveda_legal_corpus`: **5,946 records** (unchanged)
  - `ayurveda_classical_formulary_corpus`: **7 records** (unchanged)
- **Production Graph Database:**
  - `data/graph/legal_kg.db` strictly does not exist (`assert not prod_db.exists()`).

---

## 7. Sign-Off & Authorization for Task 5.3

The Task 5.2.1 Extraction Reconciliation & Semantic Integrity Audit has resolved all reported discrepancies, audited relationship semantics, enforced temporal validity constraints, and validated cryptographic provenance.

The deterministic extraction pipeline is stable, mathematically verified, and authorized as the solid foundation for **Task 5.3: Graph Population, Verification & Multi-Hop Traversal Layer**.

