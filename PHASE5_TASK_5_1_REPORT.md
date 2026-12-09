# Phase 5 — Task 5.1: Embedded SQLite Property Graph Engine & Database Schema Implementation Report

**Document Version:** 1.0.0  
**Status:** Complete & Verified  
**Task:** Task 5.1 — Foundational Graph Engine & Database Schema  
**Target Environment:** Windows 11 x64, Python 3.13, In-Process Standard Library `sqlite3`  
**Date:** November 2026  

---

## 1. Executive Summary

Task 5.1 delivers the foundational **Embedded SQLite Property Graph Engine** for **IP-SAKTI Sahayak**. The engine provides persistent, ACID-compliant, lightweight graph storage for legal knowledge entities, directional relationships, documentary provenance evidence, and temporal validity lifecycles.

In accordance with strict scope boundaries:
- **Graph Engine & Database Schema Only:** Implemented standard-library SQLite property graph engine with zero external daemon requirements.
- **Corpus Invariance Maintained:** ChromaDB vector store counts remained completely locked (`ayurveda_legal_corpus`: 5,946 chunks, `ayurveda_classical_formulary_corpus`: 7 chunks).
- **Zero Real Legal Data Ingestion:** No production entities or relationships have been migrated or extracted yet (deferred to Task 5.2).
- **Comprehensive Automated Testing:** 37 dedicated graph engine tests passing (100% pass rate in 0.97s), expanding the full repository test suite to **304 passing tests across 19 test suites** (0 failures, 73.21s).
- **High-Throughput Synthetic Benchmarks:** Measured insert throughput of $> 6,100$ nodes/s and $> 3,400$ edges/s, with 2-hop recursive CTE traversals executing in **$0.45$ ms** and peak RAM footprint of **$22.1$ MB** at 10,000 nodes.

---

## 2. Implemented Architecture

The graph engine is implemented in `backend/app/services/graph/`:

```
backend/app/services/graph/
├── __init__.py          # Public package exports (Engine, Models, Exceptions)
├── engine.py            # SQLite GraphEngine implementation (ACID, CTEs, Constraints)
├── models.py            # Strongly typed Pydantic models, enums & domain/range rules
├── exceptions.py        # 18 custom exception types enforcing integrity boundaries
└── schema.sql           # Versioned SQLite DDL script with foreign keys and WAL mode
```

### Architectural Highlights
1. **Zero External Daemon Dependencies:** Standard Python `sqlite3` in-process C execution. No Java/JVM heap allocation, no Neo4j daemon, no background service port binding.
2. **ACID Transaction Management:** Uses a re-entrant lock (`threading.RLock`) and contextual transactions (`with engine.transaction() as conn:`) guaranteeing full rollback on failure.
3. **Thread-Safe Connection Pooling:** Supports thread-local connections for concurrent worker threads with configurable busy timeout (`timeout = 30.0s`).
4. **Write-Ahead Logging (WAL):** Enables concurrent readers during background write transactions with `PRAGMA journal_mode = WAL;` and `PRAGMA synchronous = NORMAL;`.
5. **Idempotent Database Initialization:** DDL script verifies `kg_schema_version`, recording schema version 1 upon initial setup.

---

## 3. Database Schema Specification

The normalized relational schema is defined in `backend/app/services/graph/schema.sql`:

```mermaid
erDiagram
    kg_schema_version {
        int version PK
        datetime applied_at
        text description
    }
    kg_nodes {
        text id PK
        text node_type
        text canonical_name
        text display_name
        text jurisdiction
        text attributes_json
        datetime created_at
        datetime updated_at
    }
    kg_edges {
        text id PK
        text source_id FK
        text target_id FK
        text relationship_type
        text relationship_category
        text verification_status
        datetime created_at
        datetime updated_at
    }
    kg_provenance {
        text id PK
        text subject_id
        text subject_type
        text corpus_document_id
        text document_sha256
        text source_chunk_id
        int source_page_start
        int source_page_end
        text pinpoint_citation
        text supporting_text
        text extraction_method
        text verification_status
        text verified_by
        datetime last_verified_at
        text confidence_tier
    }
    kg_temporal_validity {
        text id PK
        text subject_id FK
        text publication_date
        text enactment_date
        text commencement_date
        text effective_from
        text effective_until
        text amendment_date
        text supersession_date
        text repeal_date
        text temporal_status
        text version_id
        text parent_version_id
        datetime created_at
        datetime updated_at
    }

    kg_nodes ||--o{ kg_edges : "source_id"
    kg_nodes ||--o{ kg_edges : "target_id"
    kg_nodes ||--o{ kg_temporal_validity : "subject_id"
    kg_nodes ||--o{ kg_provenance : "subject_id (NODE)"
    kg_edges ||--o{ kg_provenance : "subject_id (EDGE)"
```

### Table Definitions
1. **`kg_schema_version`:** Records migration history and schema versions (`version`, `applied_at`, `description`).
2. **`kg_nodes`:** Stores 17 canonical entity types. Enforces unique primary key, valid JSON attributes, and domain CHECK constraints.
3. **`kg_edges`:** Stores 20 directional relationship types. Enforces foreign-key cascading on source and target, forbids self-loops (`CHECK (source_id != target_id)`), and enforces logical uniqueness on `(source_id, target_id, relationship_type)`.
4. **`kg_provenance`:** Stores documentary evidence independently for nodes and edges. Enforces 64-character lowercase hexadecimal SHA-256 validation, page range bounds (`source_page_end >= source_page_start`), and verification statuses.
5. **`kg_temporal_validity`:** Stores point-in-time statutory dates and legal statuses. Enforces ISO 8601 YYYY-MM-DD date validation and logical ranges (`effective_until >= effective_from`).

---

## 4. Ontological Identity & Relationship Semantics

### 4.1 Canonical Identity Strategy
- **Legal Enactment vs. Documentary Artifact:** An Act of Parliament (e.g., The Patents Act, 1970) is represented as a single canonical node in `kg_nodes` (`act:in-patents-1970`). The source PDF, gazette copy, or structural chunk is **never** modeled as a node; it is stored as documentary evidence in `kg_provenance` (`corpus_document_id`, `document_sha256`, `source_chunk_id`).
- **No Duplicate Entities:** Avoids parallel `ACT` and `LEGAL_INSTRUMENT` nodes for the same statute. Primary legislative acts are assigned `node_type = ACT`, while multilateral treaties and conventions are assigned `node_type = LEGAL_INSTRUMENT`.

### 4.2 Relationship Semantics & Direction Convention
All relationships are directional and strongly typed:
- `HAS_SECTION`: `ACT` $\to$ `SECTION` (structural parent to child).
- `HAS_SUBSECTION`: `SECTION` $\to$ `SUBSECTION`.
- `HAS_CLAUSE`: `SECTION`/`SUBSECTION` $\to$ `CLAUSE`.
- `HAS_RULE`: `LEGAL_INSTRUMENT`/`ACT` $\to$ `RULE`.
- `HAS_SUB_RULE`: `RULE` $\to$ `SUB_RULE`.
- `HAS_SCHEDULE`: `ACT`/`RULE` $\to$ `SCHEDULE`.
- `IMPLEMENTED_BY`: `ACT` $\to$ `RULE` (statutory delegation: Act is implemented by subordinate Rules).
- `AMENDS`: `NOTIFICATION`/`ACT` $\to$ `SECTION`/`ACT`/`RULE` (amending instrument modifies target provision).
- `AMENDED_BY`: `SECTION`/`ACT`/`RULE` $\to$ `NOTIFICATION`/`ACT` (target provision is amended by amending instrument).
- `ISSUED_BY`: `NOTIFICATION`/`FORM` $\to$ `GOVERNING_BODY` (instrument issued by executive body).
- `ADMINISTERED_BY`: `ACT`/`RULE`/`FORM` $\to$ `GOVERNING_BODY` (statutory regime administered by statutory authority).
- `GOVERNED_BY`: `BOTANICAL_ENTITY`/`FORMULATION` $\to$ `ACT`/`RULE`.
- `PRESCRIBES_FORM`: `SECTION`/`RULE` $\to$ `FORM`.
- `REFERENCES`: Any Node $\to$ Any Node (documentary cross-reference, non-binding).
- `BELONGS_TO_TEXT`: `CLASSICAL_CHAPTER`/`FORMULATION` $\to$ `CLASSICAL_TEXT`.
- `CONTAINS_FORMULATION`: `CLASSICAL_TEXT`/`CLASSICAL_CHAPTER` $\to$ `FORMULATION`.
- `CONTAINS_BOTANICAL_ENTITY`: `FORMULATION` $\to$ `BOTANICAL_ENTITY`.
- `APPLIES_IN_JURISDICTION`: Any Node $\to$ `JURISDICTION`.
- `EFFECTIVE_FROM`: Any Node $\to$ Date / Temporal Entity.
- `SUPERSEDES`: `RULE`/`NOTIFICATION`/`SECTION` $\to$ `RULE`/`NOTIFICATION`/`SECTION` (successor provision replaces predecessor).

### 4.3 Structural Cycle Detection (Acyclic DAG Invariant)
The hierarchical structural relationships (`HAS_SECTION`, `HAS_SUBSECTION`, `HAS_CLAUSE`, `HAS_RULE`, `HAS_SUB_RULE`, `HAS_SCHEDULE`, `BELONGS_TO_TEXT`, `CONTAINS_FORMULATION`, and `SUPERSEDES`) must form Directed Acyclic Graphs (DAGs).  
Before adding an edge $u \to v$, `GraphEngine._creates_cycle` executes a recursive CTE checking if $v$ can reach $u$ via existing hierarchical edges. If reachable, adding $u \to v$ would complete a cycle, triggering immediate rejection with `CycleDetectedError`.

---

## 5. Temporal Validity & Point-in-Time Modeling

Statutory provisions are dynamic across time. The engine models this using `kg_temporal_validity`:
- **7 Lifecycle States:** `ENACTED`, `COMMENCED`, `ACTIVE`, `AMENDED`, `SUPERSEDED`, `REPEALED`, `UNKNOWN`.
- **Publication vs. Commencement:** If an Act is published in the Gazette on 2023-08-03 but its commencement is notified on 2023-09-15, queries for 2023-08-04 evaluate to `is_active_as_of() == False`.
- **Historical As-Of Queries:** When evaluating historical disputes or past patent applications (e.g. `as_of_date = "2021-06-01"`), a rule superseded in 2023 evaluates to `True` for 2021, and `False` for 2024.
- **Safe Unknown Handling:** Provisions with `temporal_status = UNKNOWN` or un-commenced `ENACTED` provisions evaluate to `False` by default.

---

## 6. Provenance Enforcement

- **Strict Evidence Requirement for Verified Relationships:**  
  If an edge is submitted with `verification_status = VERIFIED`, the engine checks whether at least one qualifying record exists in `kg_provenance` for that edge ID. If no evidence exists, `UnverifiedRelationshipMissingProvenanceError` is raised.
- **Multiple Evidence Records:** A node or relationship can accumulate multiple independent provenance entries across different corpus documents, amendments, and gazettes.
- **Cryptographic Grounding:** Provenance records enforce valid 64-character hexadecimal SHA-256 hashes matching parent corpus documents.

---

## 7. Python Service API

The `GraphEngine` service class implements:

| Category | Method | Description |
| :--- | :--- | :--- |
| **Lifecycle** | `initialize()` | Idempotently initializes DDL and schema version. |
| | `close()` | Closes open database connections. |
| | `health_check()` | Returns status, counts, file size, and schema version. |
| | `get_schema_version()` | Returns current integer schema version. |
| **Node Operations** | `add_node(node)` | Inserts a canonical node with validated JSON attributes. |
| | `get_node(node_id)` | Retrieves a node by canonical ID. |
| | `node_exists(node_id)` | Checks existence of node. |
| | `update_node(node_id, updates)` | Updates node fields and display properties. |
| | `delete_node(node_id)` | Deletes node and cascades deletion. |
| **Edge Operations** | `add_edge(edge)` | Inserts directed edge with domain/range, cycle, and provenance checks. |
| | `get_edge(edge_id)` | Retrieves edge by ID. |
| | `edge_exists(src, tgt, type)` | Checks existence of directed relationship. |
| | `get_edges(...)` | Queries edges with optional endpoint, type, and status filters. |
| | `delete_edge(edge_id)` | Deletes edge. |
| **Provenance** | `add_provenance(prov)` | Inserts documentary evidence record. |
| | `get_provenance(prov_id)` | Retrieves provenance record by ID. |
| | `get_subject_evidence(subj_id)` | Retrieves all evidence supporting a node or edge. |
| **Temporal** | `set_temporal_validity(tv)` | Sets or updates lifecycle dates and status. |
| | `get_temporal_validity(subj_id)`| Retrieves temporal validity record. |
| | `is_active_as_of(subj_id, date)`| Evaluates point-in-time statutory validity. |
| **Traversal** | `get_neighbors(node_id, ...)` | Retrieves 1-hop outgoing, incoming, or bidirectional neighbors. |
| | `find_path(src, tgt, max_depth)`| Finds shortest path using recursive CTE. |
| | `traverse(start_id, max_depth)` | Bounded multi-hop traversal with temporal, jurisdiction, and status filters. |

---

## 8. Verification and Integrity Test Results

The test suite (`tests/test_graph_engine.py`) exercises 37 dedicated test cases using temporary SQLite database files:

```
tests/test_graph_engine.py::test_database_initialization PASSED          [  2%]
tests/test_graph_engine.py::test_repeated_initialization_is_idempotent PASSED [  5%]
tests/test_graph_engine.py::test_connection_closure_and_reopening PASSED [  8%]
tests/test_graph_engine.py::test_wal_configuration PASSED                [ 10%]
tests/test_graph_engine.py::test_valid_node_insertion_and_retrieval PASSED [ 13%]
tests/test_graph_engine.py::test_duplicate_node_insertion_rejected PASSED [ 16%]
tests/test_graph_engine.py::test_unknown_node_type_rejected PASSED       [ 18%]
tests/test_graph_engine.py::test_invalid_attributes_serialization_rejected PASSED [ 21%]
tests/test_graph_engine.py::test_update_node PASSED                      [ 24%]
tests/test_graph_engine.py::test_delete_node_cascades PASSED             [ 27%]
tests/test_graph_engine.py::test_valid_directed_edge PASSED              [ 29%]
tests/test_graph_engine.py::test_missing_source_or_target_node_rejected PASSED [ 32%]
tests/test_graph_engine.py::test_self_loops_forbidden PASSED             [ 35%]
tests/test_graph_engine.py::test_invalid_relationship_type_rejected PASSED [ 37%]
tests/test_graph_engine.py::test_relationship_domain_range_enforcement PASSED [ 40%]
tests/test_graph_engine.py::test_duplicate_edge_rejected PASSED          [ 43%]
tests/test_graph_engine.py::test_structural_cycle_detection PASSED       [ 45%]
tests/test_graph_engine.py::test_multiple_provenance_records PASSED      [ 48%]
tests/test_graph_engine.py::test_unverified_relationship_with_evidence PASSED [ 51%]
tests/test_graph_engine.py::test_repealed_and_unknown_temporal_status PASSED [ 54%]
tests/test_graph_engine.py::test_publication_differs_from_commencement PASSED [ 56%]
tests/test_graph_engine.py::test_traversal_filtering_and_max_depth PASSED [ 59%]
tests/test_graph_engine.py::test_atomic_multi_node_and_edge_insertion PASSED [ 62%]
tests/test_graph_engine.py::test_provenance_insertion_and_retrieval PASSED [ 64%]
tests/test_graph_engine.py::test_invalid_sha256_format_rejected PASSED   [ 67%]
tests/test_graph_engine.py::test_invalid_page_range_rejected PASSED      [ 70%]
tests/test_graph_engine.py::test_verified_edge_requires_qualifying_provenance PASSED [ 72%]
tests/test_graph_engine.py::test_temporal_validity_active_provision PASSED [ 75%]
tests/test_graph_engine.py::test_future_commencement_not_active PASSED   [ 78%]
tests/test_graph_engine.py::test_superseded_provision_historical_query PASSED [ 81%]
tests/test_graph_engine.py::test_invalid_date_range_rejected PASSED      [ 83%]
tests/test_graph_engine.py::test_invalid_date_format_rejected PASSED     [ 86%]
tests/test_graph_engine.py::test_one_hop_neighbors_directional PASSED    [ 89%]
tests/test_graph_engine.py::test_two_hop_traversal_and_find_path PASSED  [ 91%]
tests/test_graph_engine.py::test_traversal_jurisdiction_filtering PASSED [ 94%]
tests/test_graph_engine.py::test_transaction_rollback_on_failure PASSED  [ 97%]
tests/test_graph_engine.py::test_concurrent_connections_threaded PASSED  [100%]

============================= 37 passed in 0.97s ==============================
```

### Full Repository Regression Verification
The complete repository test suite was executed:
```
python run_tests.py "tests"
======================= 304 passed in 73.21s (0:01:13) ========================
```
Zero failures across 19 test suites. All historical Phase 1–4 baselines remain 100% operational.

---

## 9. Performance Benchmark Results

Measured using `benchmark_graph_engine.py` across 100, 1,000, and 10,000 synthetic nodes on Windows 11 x64 (Python 3.13):

| Metric | 100 Nodes (150 Edges) | 1,000 Nodes (1,500 Edges) | 10,000 Nodes (15,000 Edges) | Architectural Target |
| :--- | :--- | :--- | :--- | :--- |
| **Database Initialization** | 11.20 ms | 8.52 ms | 8.65 ms | $< 100$ ms |
| **Node Insertion Throughput** | 7,632.2 nodes/s | 6,806.9 nodes/s | 6,189.4 nodes/s | $\ge 2,000$ nodes/s |
| **Edge Insertion Throughput** | 3,778.5 edges/s | 3,629.5 edges/s | 3,409.4 edges/s | $\ge 1,000$ edges/s |
| **Single-Node Lookup Latency** | 0.0352 ms | 0.0351 ms | 0.0451 ms | $\le 1.0$ ms |
| **1-Hop Traversal Latency** | 0.1323 ms | 0.1370 ms | 0.1713 ms | $\le 5.0$ ms |
| **2-Hop Traversal Latency** | 0.4253 ms | 0.3993 ms | 0.4576 ms | $\le 25.0$ ms |
| **Temporal Filter Latency** | 0.0899 ms | 0.0793 ms | 0.0676 ms | $\le 2.0$ ms |
| **Database File Size** | 188.0 KB | 1,124.0 KB (~1.1 MB) | 8,484.0 KB (~8.3 MB) | $\le 50.0$ MB |
| **Peak Memory Footprint (RAM)**| 1.36 MB | 2.23 MB | 22.13 MB | $\le 500.0$ MB |

*Results saved to `data/eval/graph_engine_benchmark_results.json`.*

### Performance Takeaways
- **Ultra-Low Latency:** 2-hop traversals complete in **under 0.46 milliseconds**, providing a $\sim 50\times$ margin over the 25 ms interactive budget.
- **Extreme Memory Efficiency:** Peak memory at 10,000 nodes is **22.1 MB**, leaving abundant headroom under the 500 MB RAM budget on 8 GB RAM developer hardware.
- **Compact Storage:** 10,000 nodes and 15,000 edges occupy only **8.3 MB** on disk.

---

## 10. Known Limitations & Deviations

1. **Known Limitations:**
   - **Deep Arbitrary Traversals ($> 5$ hops):** SQLite recursive CTEs are optimized for local neighborhood expansion ($\le 2$ hops). Traversal depths are hard-capped at depth 5 to prevent pathological recursive expansions.
   - **No Built-In Full-Text Indexing (FTS) on Nodes:** Full-text keyword search across entity attributes currently relies on `canonical_name` exact matching or SQL `LIKE`. (ChromaDB continues to handle dense semantic search).
2. **Deviations from ADR-012 and ADR-013:**
   - *Zero Architectural Deviations.*
   - In accordance with ADR-013 and Section 3 of the task prompt, `SUPERSEDES` was explicitly classified as an acyclic DAG relationship in `HIERARCHICAL_RELATIONSHIPS` to prevent historical supersession loops (e.g. Rule A supersedes Rule B, Rule B supersedes Rule A).

---

## 11. Core Documentation Updates

1. [`ARCHITECTURE.md`](file:///d:/projects/ip-sakti-sahayak/ARCHITECTURE.md): Updated Section 14 to document the implemented SQLite graph engine, schema architecture, and 304-test baseline.
2. [`TODO.md`](file:///d:/projects/ip-sakti-sahayak/TODO.md): Checked off Task 5.1; updated status for Task 5.2.
3. [`CHANGELOG.md`](file:///d:/projects/ip-sakti-sahayak/CHANGELOG.md): Documented Task 5.1 deliverables under `## [Unreleased]`.
4. [`.gitignore`](file:///d:/projects/ip-sakti-sahayak/.gitignore): Added `*.db`, `*.db-wal`, `*.db-shm`, and `data/graph/*.db` to guarantee runtime database artifacts remain untracked.
5. [`backend/app/core/config.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/core/config.py): Added `GRAPH_DATABASE_PATH` configuration default.

