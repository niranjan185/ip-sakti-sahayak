# Phase 5: Legal Knowledge Graph — System Requirements Specification

**Document Version:** 1.0.0  
**Status:** Approved Architecture Plan  
**Target Architecture:** IP-SAKTI Sahayak — Phase 5  
**Author:** Knowledge Graph Architecture & Governance Team  
**Date:** November 2026  

---

## 1. Executive Summary & Purpose

The **IP-SAKTI Sahayak** platform is a multilingual, citation-grounded Retrieval-Augmented Generation (RAG) assistant for Indian and international intellectual property law, biodiversity regulations, classical Ayurvedic formulations, and traditional knowledge protection.

Phase 4 established:
1. Curated, SHA-256 verified legal corpus of 5,946 structural chunks (`ayurveda_legal_corpus`).
2. Verified classical formulary corpus of 7 reference monographs (`ayurveda_classical_formulary_corpus`).
3. Deterministic Access and Benefit-Sharing (ABS) Decision Engine under the Biological Diversity Act, 2002 (as amended in 2023).
4. Botanical Entity Governance Service managing multi-species classical ambiguities.
5. Five-tier Prior-Art Evidentiary Matcher under the Indian Patents Act, 1970 (Sections 3(p), 3(e), 3(d)).
6. React Web UI modules for ABS, Classical Formulation Exploration, and Prior-Art Reports.
7. Master 90-case benchmark (`data/eval/benchmark_dataset_v3.json`) achieving 96.67% pass rate (87/90).

**Phase 5 Objective:**  
Introduce a **Legal Knowledge Graph (LKG)** that explicitly models structural, statutory, administrative, and documentary relationships between legal instruments, statutory provisions, implementing rules, official notifications, governing bodies, classical treatises, formulations, and botanical entities.

The Legal Knowledge Graph is an **evidentiary augmentation layer** for RAG, designed to resolve structural cross-references and parent-child hierarchies that pure dense vector embeddings struggle to preserve. It does not replace dense vector retrieval; it grounds and enriches vector search results with explicit, verifiable relational paths.

---

## 2. Scope Boundaries & Non-Negotiable Invariants

### 2.1 Scope Invariants
1. **Planning & Architecture Only (Phase 5.0):** Phase 5.0 is restricted strictly to architectural design, ontology formalization, technology evaluation, governance protocols, and benchmark planning. No production graph database code, data migrations, or corpus modifications may be executed during Phase 5.0.
2. **Corpus Immutability:** The existing ChromaDB vector collections remain locked:
   - `ayurveda_legal_corpus`: Exactly 5,946 chunks.
   - `ayurveda_classical_formulary_corpus`: Exactly 7 chunks.
3. **Model Invariance:** The primary embedding model remains `intfloat/multilingual-e5-small` (384 dimensions). No graph-specific neural embedding fine-tuning is permitted during Phase 5.
4. **Historical Benchmark Immutability:**
   - Phase 3 baseline (`data/eval/benchmark_dataset.json`, 60 queries) must remain 100% reproducible with $\ge 95.0\%$ pass rate and 0.0% cross-jurisdiction contamination.
   - Phase 4 master benchmark (`data/eval/benchmark_dataset_v3.json`, 90 queries) must remain 100% reproducible with $\ge 96.67\%$ pass rate.
5. **Hardware Constraints:** The solution must execute locally on consumer-grade developer hardware:
   - Operating System: Windows 10/11 (PowerShell environment).
   - Memory Budget: Total system RAM 8 GB; graph storage and traversal process memory budget $\le 500$ MB RSS.
   - Execution Model: Zero external background daemon services (no mandatory Docker containers, JVM server daemons, or open external network ports).
6. **Non-Adjudication Invariant:** The graph and its queries represent documentary evidence and statutory cross-references. The system shall **never** adjudicate legal rights, guarantee patent novelty/inventive step, determine non-obviousness, or issue definitive legal advice.

---

## 3. Functional Requirements

### 3.1 Node Entity Requirements (FR-NODE)
The system must support at minimum 17 distinct, strongly-typed node categories:

| Node Type | Domain Description | Canonical Identifier Pattern |
| :--- | :--- | :--- |
| `LEGAL_INSTRUMENT` | Top-level statutory or treaty instrument | `inst:{doc_id}` |
| `ACT` | Primary parliamentary or legislative enactment | `act:{country}-{shortname}-{year}` |
| `SECTION` | Main substantive provision of an Act | `sec:{act_id}-s{number}` |
| `SUBSECTION` | Subordinate numbered subdivision of a Section | `subsec:{act_id}-s{number}({sub})` |
| `CLAUSE` | Specific alphanumeric clause within a section or subsection | `clause:{act_id}-s{number}-{clause}` |
| `RULE` | Subordinate legislation provision enacted under statutory power | `rule:{instrument_id}-r{number}` |
| `SUB_RULE` | Numbered subdivision of a subordinate Rule | `subrule:{instrument_id}-r{number}({sub})` |
| `SCHEDULE` | Statutory schedule annexed to an Act or Rule | `sched:{instrument_id}-sched{number}` |
| `NOTIFICATION` | Official Gazette executive order, commencement, or amendment | `notif:{authority}-{gazette_id}` |
| `GOVERNING_BODY` | Statutory authority, board, tribunal, or council | `body:{jurisdiction}-{acronym}` |
| `FORM` | Prescribed statutory application or intimation schedule | `form:{instrument_id}-form{number}` |
| `CLASSICAL_TEXT` | Authoritative treatise recognized under First Schedule | `text:{treatise_slug}` |
| `CLASSICAL_CHAPTER` | Named division or *Sthana*/*Adhyaya* of a classical treatise | `chap:{treatise_slug}-{sthana}-{adhyaya}` |
| `CLASSICAL_VERSE_OR_REFERENCE` | Specific verse, formula, or monograph pinpoint citation | `ref:{treatise_slug}-{pinpoint}` |
| `FORMULATION` | Documented classical Ayurvedic medicinal recipe or monograph | `formulation:{monograph_id}` |
| `BOTANICAL_ENTITY` | Botanical taxon with accepted scientific binomial | `botanical:{accepted_binomial_slug}` |
| `JURISDICTION` | Territorial sovereign legal domain | `jurisdiction:{iso_country_code}` |

**Rule FR-NODE-01 (Evidence Prerequisite):** No node may exist in the graph without a verified citation back to an authenticated corpus document, pharmacopoeial monograph, or statutory gazette. Synthetic or hypothetical nodes are strictly prohibited.

---

### 3.2 Relationship Requirements (FR-REL)
The system must support at minimum 20 distinct, directional relationship types:

| ID | Relationship Type | Source Domain | Target Range | Category |
| :--- | :--- | :--- | :--- | :--- |
| R01 | `HAS_SECTION` | `ACT` | `SECTION` | Structural |
| R02 | `HAS_SUBSECTION` | `SECTION` | `SUBSECTION` | Structural |
| R03 | `HAS_CLAUSE` | `SECTION` / `SUBSECTION` | `CLAUSE` | Structural |
| R04 | `HAS_RULE` | `LEGAL_INSTRUMENT` | `RULE` | Structural |
| R05 | `HAS_SUB_RULE` | `RULE` | `SUB_RULE` | Structural |
| R06 | `HAS_SCHEDULE` | `ACT` / `RULE` | `SCHEDULE` | Structural |
| R07 | `AMENDED_BY` | `SECTION` / `ACT` / `RULE` | `NOTIFICATION` / `ACT` | Temporal / Statutory |
| R08 | `AMENDS` | `NOTIFICATION` / `ACT` | `SECTION` / `ACT` / `RULE` | Statutory Modification |
| R09 | `IMPLEMENTED_BY` | `ACT` | `RULE` | Delegation of Power |
| R10 | `ISSUED_BY` | `NOTIFICATION` / `FORM` | `GOVERNING_BODY` | Administrative |
| R11 | `GOVERNED_BY` | `BOTANICAL_ENTITY` / `FORMULATION` | `ACT` / `RULE` | Regulatory Scope |
| R12 | `ADMINISTERED_BY` | `ACT` / `RULE` / `FORM` | `GOVERNING_BODY` | Administrative |
| R13 | `PRESCRIBES_FORM` | `SECTION` / `RULE` | `FORM` | Procedural |
| R14 | `REFERENCES` | Any Legal or Classical Node | Any Legal or Classical Node | Documentary Cross-Ref |
| R15 | `BELONGS_TO_TEXT` | `CLASSICAL_CHAPTER` / `FORMULATION` | `CLASSICAL_TEXT` | Textual Hierarchy |
| R16 | `CONTAINS_FORMULATION` | `CLASSICAL_TEXT` / `CLASSICAL_CHAPTER` | `FORMULATION` | Pharmacopoeial |
| R17 | `CONTAINS_BOTANICAL_ENTITY` | `FORMULATION` | `BOTANICAL_ENTITY` | Compositional |
| R18 | `APPLIES_IN_JURISDICTION` | Any Legal Entity | `JURISDICTION` | Jurisdictional Scope |
| R19 | `EFFECTIVE_FROM` | `ACT` / `RULE` / `NOTIFICATION` | Temporal Attribute Node | Temporal Validity |
| R20 | `SUPERSEDES` | `RULE` / `NOTIFICATION` / `SECTION` | `RULE` / `NOTIFICATION` / `SECTION` | Legislative Repeal/Override |

**Rule FR-REL-01 (Directionality & Traceability):** Every edge must be strictly directed. Inverse queries must navigate the explicit reverse relationship or utilize bi-directional adjacency indexing.  
**Rule FR-REL-02 (Documentary Evidentiary Grounding):** Every edge must record a `source_chunk_id` and `corpus_document_id`. Textual references that express informal discussion rather than legal enactment must be categorized as `REFERENCES` (Documentary) and never promoted to `AMENDS`, `SUPERSEDES`, or `IMPLEMENTED_BY`.

---

### 3.3 Temporal Validity Requirements (FR-TEMP)
Legal provisions are temporally dynamic. The knowledge graph must model the chronological lifecycle of statutes:

1. **Lifecycle States:** Every statutory provision node must possess a verified `temporal_status`:
   - `ENACTED`: Passed by the legislature but commencement date not yet notified.
   - `COMMENCED`: Formally brought into force by official gazette commencement notification.
   - `ACTIVE`: Currently in force and legally binding.
   - `AMENDED`: Maintained in force subject to statutory modifications from an amending Act or Notification.
   - `SUPERSEDED`: Replaced by a subsequent regulation or enactment.
   - `REPEALED`: Formally struck down or revoked.
   - `UNKNOWN`: Insufficient official gazette evidence to determine current status.
2. **Point-in-Time Queries:** The engine must support temporal filtering:
   - Default query: Retrieves provisions where `temporal_status IN ('ACTIVE', 'AMENDED')` and `effective_from <= CURRENT_DATE` and `(effective_until IS NULL OR effective_until > CURRENT_DATE)`.
   - Historical query: Allows passing `as_of_date=YYYY-MM-DD` to evaluate provisions applicable at the time of a past patent filing or commercialization event.
3. **Notification Disambiguation:** An official notification citing an Act must not be categorized as an `AMENDS` relationship unless:
   - The gazette text contains express amending provisions (e.g., "In the principal Act, in section 3...").
   - Purely administrative notifications (e.g., appointment of NBA Chairperson, fee payment modes) must be categorized as `ADMINISTERED_BY` or `REFERENCES`.

---

### 3.4 Hybrid Graph-RAG Retrieval Requirements (FR-RET)
The knowledge graph must operate in tight coupling with vector retrieval:

1. **Step-by-Step Traversal Protocol:**
   - Step 1: Execute dense vector retrieval against `ayurveda_legal_corpus` and/or `ayurveda_classical_formulary_corpus` to obtain top-$k$ relevant chunks ($k=5$).
   - Step 2: Extract verified canonical entity IDs from the retrieved chunk metadata (`document_id`, `structure_type`, `parent_context`, `botanical_entities`).
   - Step 3: Perform constrained graph expansion from the anchor entities to a maximum depth of **2 hops**.
   - Step 4: Filter traversed edges by active temporal validity and jurisdictional boundary.
   - Step 5: Verify edge provenance against corpus hash manifest.
   - Step 6: Fuse graph triples (e.g., `(Section 3) -[AMENDED_BY]-> (Act 10 of 2023)`) into the synthesized context prompt.
   - Step 7: Subject synthesized outputs to existing `CitationVerifier` and `ClaimAlignmentVerifier`.
2. **Traversal Depth Limit:** Max traversal depth is hard-capped at $d=2$ hops to prevent semantic drift and associative explosion.
3. **Safe Abstention on Missing Edges:** If a user query explicitly asks for a relationship (e.g., "Which Rule operationalizes Section 21?"), and the graph contains no verified edge, the system must abstain and report that no official implementing Rule has been indexed, rather than hallucinating an association.

---

### 3.5 Provenance and Audit Requirements (FR-PROV)
Every node and edge must store complete provenance metadata:
1. `source_document_id`: Corpus document identifier (e.g., `doc-the_biological_diversity_act_with_amendment_2023`).
2. `source_chunk_id`: Exact structural chunk identifier (e.g., `doc-2023-10_chunk_0042`).
3. `source_document_sha256`: SHA-256 hash of the parent document.
4. `source_pinpoint`: Section number, Rule number, or pharmacopoeia volume/page.
5. `extraction_method`: `DETERMINISTIC_PARSED`, `EXPLICIT_CROSS_REFERENCE`, or `HUMAN_AUDITED`.
6. `verification_status`: `VERIFIED`, `PROVISIONAL_STAGED`, or `QUARANTINED`.
7. `confidence_category`: `STATUTORY_CERTAINTY` (1.0), `ADMINISTRATIVE_CERTAINTY` (0.9), or `DOCUMENTARY_INFERRED` (0.7). Numeric floats must never replace documentary citations.

---

## 4. Non-Functional Requirements

### 4.1 Resource & Performance Constraints (NFR-PERF)
1. **Memory Ceiling:** Peak Resident Set Size (RSS) for the embedded graph engine must remain $\le 500$ MB under concurrent traversals.
2. **Query Latency:** 2-hop neighborhood expansion and subgraph serialization must complete in $\le 25$ ms.
3. **Storage Overhead:** On-disk database artifact size must remain $\le 50$ MB for the initial corpus scale.
4. **Environment Portability:** Must run locally on Windows 10/11 x64, Python 3.10+, without native compilation toolchain requirements or Docker dependencies.

### 4.2 Security, Integrity & Boundary Constraints (NFR-SEC)
1. **Jurisdiction Firewalls:** Traversal across jurisdictional boundaries is strictly disabled unless the query is explicitly routed to `COMPARATIVE` mode. An Indian statutory node cannot traverse directly to an International treaty node via a domestic relationship.
2. **TKDL Confidentiality Invariant:** The graph shall strictly contain zero scraped, confidential, or proprietary Traditional Knowledge Digital Library records. Only publicly authorized pharmacopoeial texts listed in the First Schedule of the Drugs & Cosmetics Act, 1940 may be linked.
3. **ACID Transactional Guarantees:** All graph writes (during future Phase 5 ingestion) must support transactional rollback to prevent orphaned nodes or corrupt adjacency indexes.

---

## 5. Requirement Traceability Matrix

| Requirement ID | Architectural Component | Evaluation Metric | Target Threshold |
| :--- | :--- | :--- | :--- |
| **FR-NODE** | Ontology Schema & Node Store | Node Extraction Precision ($P_e$) | $\ge 98.0\%$ |
| **FR-REL** | Edge Store & Adjacency Index | Relationship Extraction Precision ($P_r$) | $\ge 95.0\%$ |
| **FR-REL-DIR** | Directional Traversal Engine | Relationship Directionality Accuracy | $100.0\%$ |
| **FR-TEMP** | Temporal Validity Filter | Temporal Classification Accuracy | $\ge 98.0\%$ |
| **FR-RET** | Hybrid Graph-RAG Pipeline | Context Recall @ 2-hops | $\ge 92.0\%$ |
| **FR-RET-SAFE** | Safe Abstention Engine | Unsupported Relationship Rate ($URR$) | $0.0\%$ |
| **FR-PROV** | Provenance Validator | Source Provenance Pinpoint Rate | $100.0\%$ |
| **NFR-PERF** | Embedded SQLite Engine | Traversal Execution Time (2 hops) | $\le 25$ ms |
| **NFR-SEC** | Jurisdiction Router Guard | Cross-Jurisdiction Contamination | $0.0\%$ |

