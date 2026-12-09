# Phase 5: Legal Knowledge Graph — Source Governance & Provenance Specification

**Document Version:** 1.0.0  
**Status:** Approved Source Governance Specification  
**Target System:** IP-SAKTI Sahayak — Phase 5  
**Author:** Source Governance & Legal Editorial Board  
**Date:** November 2026  

---

## 1. Principles of Legal Grounding & Evidence Hierarchy

The fundamental axiom of IP-SAKTI Sahayak is: **The Curated Legal Corpus is the Sole Authority.**  
In the Legal Knowledge Graph, this principle is enforced strictly: **No node, relationship, or temporal transition may exist without verifiable documentary backing.**

### 1.1 Five-Level Legal Evidence Hierarchy

Relationships in the graph are stratified into five legal evidence tiers:

```
[Level 1] Primary Statutory Enactments (Parliamentary Acts)
    │
    ▼
[Level 2] Subordinate Legislation (Rules & Regulations)
    │
    ▼
[Level 3] Official Gazette Notifications & Executive Orders
    │
    ▼
[Level 4] Statutory Pharmacopoeial Monographs (PCIM&H First Schedule)
    │
    ▼
[Level 5] Academic & Contextual References (Strictly Informational)
```

1. **Level 1 — Primary Parliamentary Legislation:**
   - Source: Official Gazettes of India (Acts of Parliament).
   - Authoritative For: Establishing primary statutory duties, offenses, prohibitions, and sovereign powers (`HAS_SECTION`, `AMENDS`, `APPLIES_IN_JURISDICTION`).
2. **Level 2 — Subordinate Legislation (Delegated Powers):**
   - Source: Statutory Rules and Regulations enacted under delegated rule-making provisions (e.g., Biological Diversity Rules, 2004 framed under Section 62).
   - Authoritative For: Procedural workflows, forms, timelines, and application fees (`IMPLEMENTED_BY`, `PRESCRIBES_FORM`, `HAS_RULE`).
3. **Level 3 — Executive Notifications & Orders:**
   - Source: Official Gazette Statutory Orders (S.O. / G.S.R.).
   - Authoritative For: Commencement dates, designation of competent authorities, exemption schedules under Section 40, and statutory fee revisions (`ISSUED_BY`, `SUPERSEDES`; temporal commencement attributes stored in `kg_temporal_validity`).
4. **Level 4 — Statutory Classical Pharmacopoeial Literature:**
   - Source: Ayurvedic Pharmacopoeia of India (API), Ayurvedic Formulary of India (AFI), and First Schedule classical treatises recognized under Section 3(a) of the Drugs & Cosmetics Act, 1940.
   - Authoritative For: Classical formulation names, botanical ingredients, processing techniques, and classical therapeutic indications (`BELONGS_TO_TEXT`, `CONTAINS_BOTANICAL_ENTITY`).
5. **Level 5 — Academic Commentary & Secondary Treatises:**
   - *Strict Restriction:* Contextual and explanatory only. **Under no circumstances** may an academic paper, textbook commentary, or secondary website be utilized to create an `AMENDS`, `SUPERSEDES`, or `IMPLEMENTED_BY` relationship.

---

## 2. Mandatory Provenance Metadata Schema

Every node and edge must store an immutable provenance record conforming to the 16-field standard:

| Field Name | Type | Description | Mandatory Example |
| :--- | :--- | :--- | :--- |
| `subject_id` | String | Target entity canonical ID or edge ID | `sec:in-bda-2002-s3` |
| `subject_type` | Enum | Classification of subject | `NODE` or `EDGE` |
| `corpus_document_id` | String | Canonical corpus identifier | `doc-the_biological_diversity_act_with_amendment_2023` |
| `document_sha256` | String | Hex SHA-256 hash of parent source document | `4b6c3e...` |
| `source_chunk_id` | String | Exact structural chunk containing the text | `doc-2023-10_chunk_0042` |
| `source_page_start` | Integer | Starting page in official gazette | `5` |
| `source_page_end` | Integer | Ending page in official gazette | `6` |
| `pinpoint_citation` | String | Exact statutory pinpoint | `Section 3(2)(c)(ii), BDA 2002 (as amended)` |
| `supporting_text` | String | Verbatim excerpt demonstrating the relation | `"an entity incorporated in India which is controlled..."` |
| `extraction_method` | Enum | Mechanism of creation | `DETERMINISTIC_PARSED`, `EXPLICIT_CROSS_REFERENCE`, `HUMAN_AUDITED` |
| `verification_status` | Enum | Formal review audit state | `VERIFIED`, `PROVISIONAL_STAGED`, `QUARANTINED` |
| `temporal_status` | Enum | Active legal status at extraction | `ACTIVE`, `AMENDED`, `SUPERSEDED`, `REPEALED` |
| `effective_date` | Date | Effective legal date in format YYYY-MM-DD | `2023-08-03` |
| `last_verified_at` | DateTime | Timestamp of last provenance audit | `2026-11-04T18:30:00Z` |
| `verified_by` | String | Identifier of automated parser or auditor | `statutory_structural_parser_v1` |
| `confidence_tier` | Enum | Qualitative certainty classification | `STATUTORY_CERTAINTY`, `ADMINISTRATIVE_CERTAINTY` |

> [!WARNING]
> **Numeric Confidence Scoring Prohibition:**  
> A floating-point number (e.g., `0.95`) must **never** be accepted as a substitute for documentary evidence. Confidence is strictly derived from verified statutory authority and human editorial review.

### 2.1 Polymorphic Referential Integrity & Evidence Cascade
`kg_provenance` links evidence records polymorphically via `subject_id` to either `kg_nodes` or `kg_edges` depending on `subject_type` (`NODE` or `EDGE`). Because standard relational foreign keys cannot span multiple tables conditionally, the Graph Engine enforces application-level referential integrity:
- **Existence Verification on Ingestion:** `add_provenance` strictly validates that the referenced `subject_id` exists in `kg_nodes` (if `subject_type = 'NODE'`) or `kg_edges` (if `subject_type = 'EDGE'`). Insertion without an existing subject raises `NodeNotFoundError` or `EdgeNotFoundError`. Unknown subject types raise `InvalidSubjectTypeError`.
- **Atomic Co-Insertion:** `add_edge(..., provenance_data=...)` supports atomic co-insertion of verified relationships and their documentary evidence within a single transaction.
- **Cascading Deletion:** When a node or edge is deleted via `delete_node` or `delete_edge`, all associated polymorphic records in `kg_provenance` are deleted atomically, preventing dangling or orphaned provenance records.

---

## 3. Staging, Verification & Quarantine Pipeline

All proposed nodes and relationships must transition through a strict five-stage gate:

```
[1. DISCOVERED] ──> [2. EXTRACTED] ──> [3. AUDITED] ──> [4. VERIFIED] ──> [5. GRAPH_INDEXED]
                                           │                   ▲
                                           ▼ (Fail)            │ (Manual Resolution)
                                   [QUARANTINED] ──────────────┘
```

### Stage 1: Discovered (`DISCOVERED`)
- Structural parser scans legal chunks (`data/processed/structural_chunks/`) or classical monographs (`data/processed/classical_formulary/`).
- Discovers potential entities, section titles, rule cross-references, or botanical citations.

### Stage 2: Extracted (`EXTRACTED`)
- Generates candidate triples with canonical IDs and provenance attributes.
- Links structural hierarchies based on `parent_context` arrays (e.g., `Act > Chapter > Section`).

### Stage 3: Automated Provable Cross-Check (`AUDITED`)
- The automated verification harness verifies:
  1. `source_chunk_id` exists in `chunks_summary.json`.
  2. `document_sha256` exactly matches `data/corpus_manifest.json`.
  3. Verbatim supporting text is present in the chunk payload.
  4. Both source and target nodes belong to consistent sovereign jurisdictions.
- If any check fails, the record is immediately moved to `QUARANTINED`.

### Stage 4: Editorial & Human-in-the-Loop Review (`VERIFIED`)
- High-stakes relationships (e.g., `AMENDS`, `SUPERSEDES`, cross-act delegation, multi-species botanical mappings) require explicit verification by legal and botanical specialists.
- Once signed off, the record is flagged as `VERIFIED`.

### Stage 5: Graph Indexing (`GRAPH_INDEXED`)
- Only records with `verification_status = 'VERIFIED'` are written to the production SQLite property graph (`data/graph/legal_kg.db`).
- Quarantined or unverified records remain quarantined in `data/graph/staging/quarantine.jsonl`.

---

## 4. Temporal Disambiguation & Statutory Conflict Rules

### Rule T-01: Publication Date vs. Commencement Date
- An Act or Rule published in the Official Gazette is not legally binding until its **commencement date**.
- If a statute states: *"It shall come into force on such date as the Central Government may, by notification in the Official Gazette, appoint"*, its temporal status remains `ENACTED` until the commencement notification is indexed.
- The `commencement_date` and `effective_from` attributes in `kg_temporal_validity` reflect the commencement notification date, not the presidential assent or publication date.

### Rule T-02: Amending Acts vs. Principal Acts
- An amending Act (e.g., Act No. 10 of 2023) creates an `AMENDS` relationship targeting specific provisions in the principal Act (e.g., BDA 2002).
- The principal provision's status transitions to `AMENDED`.
- The historical wording is archived in `kg_temporal_validity` with `effective_until = commencement_of_amendment`.
- The current wording is marked `ACTIVE` with `effective_from = commencement_of_amendment`.

### Rule T-03: Supersession vs. Repeal
- When a new regulation replaces an older regulation (e.g., Biological Diversity Rules, 2024 replacing 2004 Rules), the older provisions must be marked `SUPERSEDED`, not deleted.
- They remain in the graph with `SUPERSEDES` relationships (and `SUPERSEDED_BY` query inverses) to preserve historical provenance for past commercialization or patent validity assessments.

### Rule T-04: Tri-State Temporal Outcomes & Evidentiary Incompleteness
- Evaluation of temporal validity via `evaluate_temporal_status` must return `ACTIVE`, `INACTIVE`, or `UNKNOWN`.
- When commencement dates are unindexed, missing from the gazette corpus, or when boundary dates conflict, the status is strictly `UNKNOWN`.
- The system shall **never** convert an evidentiary gap (`UNKNOWN`) into a conclusive finding of legal invalidity or repeal (`INACTIVE`).
- The boolean helper `is_active_as_of` collapses `UNKNOWN` into `False` for boolean branching, but legal synthesis prompts must explicitly report knowledge boundary uncertainty when `evaluate_temporal_status == UNKNOWN`.

---

## 5. Strict Anti-Hallucination & Non-Inference Invariants

1. **No Inference of Delegated Power:**  
   The system shall **never** infer that a Rule was enacted under an Act simply because both discuss similar subject matter. An `IMPLEMENTED_BY` edge requires an express statutory citation in the Rule's preamble citing the parent Act and section (e.g., *"In exercise of the powers conferred by section 62 of the Biological Diversity Act, 2002..."*).
2. **No Association from Incidental Mentions:**  
   If a court judgment or legal notice mentions Section 3(p) and the Biological Diversity Act in the same paragraph, the graph parser must **not** generate an `AMENDS` or `GOVERNS` edge between them. Only a generic `REFERENCES` (Documentary) edge may be created.
3. **Botanical Ambiguity Firewall:**  
   If an Ayurvedic text mentions *Brahmi*, the graph must **never** connect it exclusively to *Bacopa monnieri* or *Centella asiatica* without creating an explicit `ambiguity_flag = true` record linking both candidate species.
4. **TKDL Non-Ingestion Rule:**  
   Under no circumstances shall any confidential TKDL database content, internal IPO search tools, or non-public community registers be processed, staged, or indexed.

---

## 6. Extraction Pipeline Governance Rules (Task 5.2 Operational Baseline)

### Rule E-01: Deterministic Multi-Chunk Resolution
When multiple structural chunks describe the same legislative provision, the extraction engine must merge evidence references into a single canonical entity. Conflicting metadata across identical canonical IDs must trigger a quarantined `CollisionRecord` without silent overwrites.

### Rule E-02: Strict Staging Isolation & Production Graph Immunity
All extraction outputs must be written exclusively to candidate staging files (`data/graph/staging/extraction/`). Under no circumstances may Task 5.2 write to `data/graph/legal_kg.db` or assign `VERIFIED` status to candidate edges.

### Rule E-03: Verbatim Amending Text Requirement
A candidate relationship of type `AMENDS` is strictly prohibited unless supported by verbatim statutory amending clauses (*"In section X of the principal Act...", "In rule Y of the said rules..."*).

### Rule E-04: Botanical Multi-Species Ambiguity Flagging
Candidate composition edges connecting formulations to ambiguous botanical taxa (*Brahmi*, *Shankhapushpi*, *Daruharidra*, *Vidanga*, *Pashanabheda*) must carry `AMBIGUITY_WARNING` notes, list all candidate scientific binomials, and cap confidence at `DOCUMENTARY_INFERRED`.


