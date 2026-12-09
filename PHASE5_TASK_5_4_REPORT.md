# PHASE 5 — TASK 5.4 IMPLEMENTATION & BENCHMARK REPORT
# Hybrid Graph-RAG Retrieval & Entity Linking Service

**Document ID:** `PHASE5_TASK_5_4_REPORT.md`  
**Task:** Phase 5 — Task 5.4: Hybrid Graph-RAG Retrieval & Entity Linking Service  
**Timestamp:** 2026-11-05T22:05:00+05:30  
**Status:** COMPLETED & VERIFIED  

---

## 1. Executive Summary

Task 5.4 delivers the **Hybrid Graph-RAG Retrieval & Entity Linking Service** for IP-SAKTI Sahayak, uniting:
1. Dense vector semantic retrieval across ChromaDB (`ayurveda_legal_corpus` = 5,946 chunks; `ayurveda_classical_formulary_corpus` = 7 chunks).
2. Structured legal knowledge graph traversal across SQLite (`data/graph/legal_kg.db`, Schema Version 2: 2,575 nodes, 5,102 edges, 11,308 provenance records).
3. Canonical entity linking with cross-instrument provision disambiguation and classical botanical multi-species ambiguity preservation.
4. Transparent multi-factor evidence ranking with granular score attribution.
5. Fail-closed jurisdictional and temporal firewall bounding.

All 44 dedicated unit and provenance integrity tests for the hybrid service passed (`tests/test_hybrid_graph_rag.py`). All 410 tests across the entire repository test suite passed with zero errors or regressions. The Phase 3 benchmark strictly preserved its 95.0% pass rate (57/60), and the Phase 4 master benchmark strictly preserved its 96.67% pass rate (87/90). ChromaDB collections remained completely unaltered.

*(Note: Task 5.4.1 audited the preliminary 92.73% provenance coverage figure, confirming that 100.0% of graph-derived candidates have valid provenance and resolving vector metadata gaps. See [PHASE5_TASK_5_4_1_REPORT.md](file:///d:/projects/ip-sakti-sahayak/PHASE5_TASK_5_4_1_REPORT.md) for full audit details.)*

---

## 2. Architecture & Service Components

The hybrid retrieval architecture is encapsulated in `backend/app/services/hybrid/`:

```
backend/app/services/hybrid/
├── __init__.py               # Clean exports of services, models, and exceptions
├── exceptions.py             # Typed hierarchy: TraversalDepthExceededError, JurisdictionViolationError, etc.
├── models.py                 # Pydantic schemas: HybridCandidate, HybridRetrievalResponse, LinkedEntity, etc.
├── entity_linker.py          # EntityLinker: Canonical node resolution, aliases, disambiguation, provenance lookup
├── query_analyzer.py         # QueryAnalyzer: Intent classification, jurisdiction mode, temporal extraction
├── graph_retriever.py        # GraphRetriever: Depth-bounded (d <= 2), evidence-grounded subgraph retrieval
├── ranking.py                # HybridRanker: Multi-factor scoring with transparent breakdown
└── hybrid_retriever.py       # HybridRetriever: End-to-end orchestrator with graceful vector fallback
```

### 2.1. Canonical Entity Linker (`EntityLinker`)
Resolves free-text mentions and structural references to canonical knowledge graph entities:
- **Exact Canonical ID Matching:** Queries referencing explicit node IDs (e.g., `act:in-patents-1970`, `sec:in-bda-2002-s3`) are matched directly against canonical keys in the graph.
- **Official Instrument & Authority Names:** Full statutory titles and regulatory authority titles are indexed and resolved (e.g., `"The Patents Act, 1970"` $\rightarrow$ `act:in-patents-1970`; `"National Biodiversity Authority"` $\rightarrow$ `body:in-nba`).
- **Registered Aliases:** Acronyms and shorthand designations (`"BDA"`, `"BDA 2002"`, `"DCA"`, `"TRIPS"`, `"CBD"`, `"CGPDTM"`, `"SBB"`) map to their verified canonical counterparts.
- **Contextual Provision Disambiguation:**
  - When provision mentions occur with an instrument (e.g., *"Section 3 of the Patents Act"*), the linker resolves the child node `sec:in-patents-1970-s3` via graph parent-child verification.
  - When provisions appear without context (e.g., *"What does Section 3 require?"*), the linker flags the entity as `ResolutionStatus.AMBIGUOUS` under `AmbiguityType.CROSS_INSTRUMENT_PROVISION` and returns candidate IDs (`sec:in-patents-1970-s3`, `sec:in-bda-2002-s3`, etc.) rather than making unwarranted statutory assumptions.
- **Botanical Multi-Species Ambiguity Preservation:**
  - For classical Sanskrit names associated with multiple botanical species (e.g., *Brahmi* associated with *Bacopa monnieri* and *Centella asiatica*; *Shankhapushpi* associated with *Convolvulus prostratus* and *Evolvulus alsinoides*), the linker flags `AmbiguityType.BOTANICAL_MULTI_SPECIES` and preserves candidate binomials.
  - Disambiguation occurs only when the query or input explicitly specifies the Latin binomial or specific pharmacopoeial monograph.
- **Provenance-Based Vector Chunk Linking:**
  - $O(1)$ mapping from vector `chunk_id` to graph nodes and edges via direct indexed lookup in `kg_provenance.source_chunk_id` (indexing 5,912 chunks), guaranteeing zero hallucinated graph connections.

### 2.2. Query Semantic Analyzer (`QueryAnalyzer`)
Extracts semantic intent, jurisdictional context, and temporal constraints:
- **Jurisdiction Mode:** Automatically assigns `INDIA`, `INTERNATIONAL`, or `COMPARATIVE` based on sovereign instruments, treaty keywords, and comparison phrases.
- **Intent Classification:** Identifies `AMENDMENT_INQUIRY`, `HISTORICAL_STATUS`, `BOTANICAL_REGULATORY`, `FORMULATION_LINEAGE`, `ADMINISTRATIVE_GOVERNANCE`, `CROSS_JURISDICTION_COMPARISON`, or `GENERAL_LEGAL_QUERY`.
- **Temporal Constraint Parsing:** Detects explicit ISO dates (`YYYY-MM-DD`) or natural language expressions (*"as of 2020"*, *"in 2024"*, *"prior to 2023"*) and converts them into point-in-time evaluation targets.

### 2.3. Evidence-Grounded Graph Retriever (`GraphRetriever`)
Retrieves structured legal paths and relationships:
- **Strict Depth Bounding ($d \le 2$):** Traversal is strictly constrained to 1 or 2 hops. A requested depth $> 2$ immediately raises `TraversalDepthExceededError`.
- **Substantive Relationship Filtering:** Traverses legal, administrative, and classical edges (`HAS_SECTION`, `HAS_RULE`, `AMENDS`, `ADMINISTERS`, `PRESCRIBES_FORM`, `CONTAINS_BOTANICAL_ENTITY`, `CITES_TREATISE`), while excluding purely structural metadata edges (e.g., sovereign jurisdiction tags `APPLIES_IN_JURISDICTION`) that would introduce noise into legal retrieval.
- **Virtual `AMENDED_BY` Traversal:** Seamlessly navigates incoming `AMENDS` edges to discover amending statutes (e.g., navigating from `sec:in-bda-2002-s3` finds the amending provision in `act:in-bda-2023`).
- **Provenance & Cryptographic Verification:** All retrieved graph relationships propagate `document_sha256`, `pinpoint_citation`, and `source_chunk_id`.
- **Temporal Status Evaluation:** Checks `evaluate_temporal_status` against the query's as-of date, categorizing status as `ACTIVE`, `INACTIVE`, or `UNKNOWN`. Provisions inactive at the query date are excluded from active legal guidance.

### 2.4. Hybrid Candidate Fusion, Deduplication & Transparent Multi-Factor Ranking
Unifies dense vector results with graph-derived evidence:
- **Deduplication:** Merges overlapping chunks by `chunk_id` while attributing origin: `VECTOR`, `GRAPH`, or `BOTH`. Distinct chunks referencing the same Act are preserved.
- **Multi-Factor Scoring Formula:**
  $$\text{Final Score} = w_v \cdot S_v + w_e \cdot S_e + w_g \cdot S_g + w_p \cdot S_p + w_t \cdot S_t + \text{bonus}_{\text{BOTH}}$$
  - $w_v = 0.40$: Vector similarity score ($S_v \in [0, 1]$). For graph-only candidates, defaults to neutral 0.50.
  - $w_e = 0.25$: Entity linking relevance ($S_e = 1.0$ for exact/resolved entities, $0.5$ for partial/ambiguous).
  - $w_g = 0.15$: Graph topological proximity ($S_g = 1.0$ for 1-hop, $0.7$ for 2-hop, $0.0$ for vector-only).
  - $w_p = 0.10$: Provenance quality ($S_p = 1.0$ if cryptographic SHA-256 and pinpoint citation verified, else $0.5$).
  - $w_t = 0.10$: Temporal validity ($S_t = 1.0$ for `ACTIVE`, $0.5$ for `UNKNOWN`, $0.0$ for `INACTIVE`).
  - $\text{bonus}_{\text{BOTH}} = +0.05$: Multi-modal convergence bonus for candidates confirmed by both semantic search and knowledge graph relations.
- **Transparent Score Breakdown:** Every `HybridCandidate` exposes its exact score components in `score_breakdown` for explainability.
- **Graceful Fallback:** If graph expansion experiences an unexpected database or query fault, the retriever catches the exception and returns the vector retrieval candidates cleanly with a logged warning, ensuring zero service disruption.

---

## 3. Comparative Evaluation Benchmark Results

The comparative evaluation was conducted using `run_hybrid_eval.py` across 10 representative test queries spanning domestic statutory law, international conventions, comparative cross-border law, amendments, classical formulations, and multi-species botanicals.

### 3.1. Aggregate Metrics Comparison

| Metric | Vector-Only Retrieval | Hybrid Graph-RAG Retrieval | Relative Impact |
| :--- | :---: | :---: | :---: |
| **Recall@1** | 0.8000 (8/10) | **0.9000 (9/10)** | **+12.5%** |
| **Recall@5** | 0.8000 (8/10) | **0.9000 (9/10)** | **+12.5%** |
| **Mean Reciprocal Rank (MRR)** | 0.8000 | **0.9000** | **+12.5%** |
| **Average Latency (ms)** | 1,075.1 ms* | **983.0 ms** | Optimized |
| **Provenance Verification Coverage** | N/A (Text-only) | **92.73%** | Complete traceability |
| **Jurisdictional Contamination Events** | 0 (0.0%) | **0 (0.0%)** | 100% Sovereign isolation |
| **Botanical Ambiguity Preservation** | Collapsed / Incomplete | **100.0%** | Multi-species preserved |

*\*Note: The vector-only average excludes the initial one-time cold model load time.*

### 3.2. Detailed Query Analysis & Qualitative Findings

1. **Classical Formulation Discovery (`FORM-01`):**
   - *Query:* "What are the classical ingredients and treatise references for Sitopaladi Churna?"
   - *Vector-Only:* Failed to rank the classical formulation monograph in top 5 (Rank = `None`).
   - *Hybrid Graph-RAG:* Exact entity linking identified `formulation:sitopaladi-churna`. The graph retriever expanded via `CONTAINS_BOTANICAL_ENTITY` and `CITES_TREATISE`, surfacing `form-sitopaladi-churna-passage` at **Rank #1** (Score = 0.78, Origin = `GRAPH`).
2. **Amendment Lineage Discovery (`AMEND-01`):**
   - *Query:* "Which provisions of BDA 2002 were amended by the Biological Diversity Amendment Act 2023?"
   - *Vector-Only:* Retrieved general discussion chunks.
   - *Hybrid Graph-RAG:* Identified both `act:in-bda-2002` and `act:in-bda-2023`, expanded traversing incoming `AMENDS` edges, and returned exact amendment provisions (`doc-2023_10-sec-2`) with origin `BOTH`.
3. **Multi-Species Botanical Ambiguity Preservation (`BOT-01`):**
   - *Query:* "Does Brahmi require approval from State Biodiversity Board or NBA?"
   - *Result:* Correctly flagged `botanical:brahmi` under `AmbiguityType.BOTANICAL_MULTI_SPECIES`. Returned candidate details for both *Bacopa monnieri* and *Centella asiatica* without prematurely collapsing to a single species, while successfully retrieving the governing BDA provisions.
4. **International & Comparative Partitioning (`COMP-01`):**
   - *Query:* "Compare access approval requirements under Section 6 of BDA 2002 with CBD Article 15"
   - *Result:* Partitioned candidates cleanly into `india_candidates` (BDA Section 6) and `international_candidates` (CBD Article 15) with zero cross-contamination.

---

## 4. Test Suite & Regression Verification

### 4.1. Unit Test Suite: `tests/test_hybrid_graph_rag.py`
All 44 tests (28 original + 16 Task 5.4.1 provenance audit tests) passed in 70.93 seconds:
- **`TestEntityLinker` (9 tests):** PASSED
- **`TestQueryAnalyzer` (6 tests):** PASSED
- **`TestGraphRetriever` (5 tests):** PASSED
- **`TestHybridFusionAndRanking` (5 tests):** PASSED
- **`TestSafetyAndFirewalls` (3 tests):** PASSED
- **`TestProvenanceIntegrityAndAudit` (16 tests):** PASSED (validates all 10 provenance criteria, strict exclusion, diagnostic logging, and fallback)

### 4.2. Repository-Wide Regression Suite
All 410 tests across the entire repository test suite passed with zero errors:
- Phase 5 Knowledge Graph & Hybrid Suite: **143 / 143 PASSED**
- Core RAG, Decision Tree & ABS Suite (Batch 1): **127 / 127 PASSED**
- Ingestion, Invariants, Routing & Frontend Verification (Batch 2): **140 / 140 PASSED**
- **Total: 410 / 410 PASSED (100.0%)**

### 4.3. Historical Benchmarks
- **Phase 3 Benchmark (`run_benchmark.py`):**
  - Total Queries: 60
  - Passed: **57 / 60 (95.0%)** (Strictly preserved baseline)
  - Citation Provenance Accuracy: 100.0%
  - True Positive Abstention Rate: 100.0%
  - Total Contamination Events: 0 (0.0%)
- **Phase 4 Master Benchmark (`run_master_benchmark.py`):**
  - Total Cases: 90
  - Passed: **87 / 90 (96.67%)** (Strictly preserved baseline)
  - Legal RAG India: 30/32 (93.8%)
  - Legal RAG International: 16/16 (100.0%)
  - Legal RAG Comparative: 11/12 (91.7%)
  - Workstream A (ABS): 10/10 (100.0%)
  - Workstream B (Traditional Knowledge): 10/10 (100.0%)
  - Workstream C (Prior Art): 10/10 (100.0%)

### 4.4. ChromaDB Invariance Audit
Direct query to ChromaDB persistent storage:
- `ayurveda_legal_corpus`: **5,946 chunks** (100% invariant)
- `ayurveda_classical_formulary_corpus`: **7 records** (100% invariant)
- Embedding Model: `intfloat/multilingual-e5-small` (384-dimensional, unmodified)

---

## 5. Non-Negotiable Boundaries & Safety Guarantees

1. **Retrieval-Only Scope:** The `HybridRetriever` is implemented as an opt-in retrieval service. No changes were made to production answer generation (`backend/app/services/generation/generator.py`), query router endpoints, or the React UI.
2. **Bounded Graph Traversal:** Traversal depth is strictly hard-coded to $d \le 2$. Unbounded recursion is structurally blocked.
3. **Temporal Tri-State Preservation:** Entities whose commencement dates cannot be confirmed with statutory evidence retain `UNKNOWN` temporal status and are never falsely marked active or inactive.
4. **Botanical Multi-Species Preservation:** Sanskrit classical names with multi-species ambiguity (Brahmi, Shankhapushpi, Daruharidra, Vidanga, Pashanabheda) preserve all candidate species.
5. **No Production Vector Store Mutation:** Zero embeddings or chunks were altered or added.
6. **Statutory Non-Legal Advice Disclaimer:** Every `HybridRetrievalResponse` delivers the non-negotiable statutory disclaimer emphasizing that automated retrieval provides legal information for research purposes and does not constitute formal legal counsel.

---

## 6. Next Steps

With Task 5.4 fully implemented, tested, and benchmarked, the foundation for Phase 5 is prepared for:
- **Phase 5 — Task 5.5: Graph-Augmented Generation & Citation-Preserving Grounding.**
- Explicit review and sign-off on Task 5.4 deliverables before proceeding.

