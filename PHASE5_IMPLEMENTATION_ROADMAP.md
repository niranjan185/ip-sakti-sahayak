# Phase 5: Legal Knowledge Graph — Implementation Roadmap & Workstream Plan

**Document Version:** 1.0.0  
**Status:** Approved Implementation Roadmap  
**Target Architecture:** IP-SAKTI Sahayak — Phase 5  
**Author:** Engineering Leadership & Technical Program Management  
**Date:** November 2026  

---

## 1. Roadmap Architecture & Workstream Overview

The Phase 5 implementation translates the approved ontology, storage design, and governance rules into an operational, production-grade Legal Knowledge Graph (LKG) integrated with IP-SAKTI Sahayak.

The execution plan is organized into seven sequential, strictly gated tasks:

```mermaid
flowchart TD
    T50["Task 5.0: Architecture & Ontology Planning (COMPLETED)"] --> T51["Task 5.1: SQLite Property Graph Engine & DDL (COMPLETED)"]
    T51 --> T52["Task 5.2: Deterministic Extraction Pipeline (COMPLETED)"]
    T52 --> T53["Task 5.3: Staging, Verification & Quarantine Store (COMPLETED)"]
    T53 --> T54["Task 5.4: Hybrid Graph-RAG Retrieval Service (COMPLETED)"]
    T54 --> T55["Task 5.5: FastAPI Knowledge Graph Endpoints (COMPLETED)"]
    T55 --> T56["Task 5.6: React Web UI Graph Explorer (COMPLETED)"]
    T56 --> T57["Task 5.7: Comprehensive 120-Case Evaluation & Sign-Off"]
```

---

## 2. Detailed Task Breakdown & Deliverables

### Task 5.1: Embedded SQLite Property Graph Engine & Schema
- **Scope:**
  - Implement the physical database engine (`backend/app/services/graph/engine.py`) using Python's standard `sqlite3` library.
  - Execute database DDL (`kg_nodes`, `kg_edges`, `kg_temporal_validity`, `kg_provenance`) with WAL mode, foreign keys, and indexes.
  - Implement bidirectional traversal methods and recursive CTE execution helpers (`get_neighbors`, `traverse_k_hops`, `find_path`).
  - Implement JSON-LD and Neo4j Cypher export serializers for future portability.
- **Key Deliverables:**
  - `backend/app/services/graph/engine.py`
  - `backend/app/schemas/graph.py`
  - `data/graph/schema.sql`
  - `tests/test_graph_engine.py`
- **Gating Criteria:** 100% test pass on node/edge creation, foreign key constraints, cycle-free recursive traversal, and $<5$ ms 2-hop traversal benchmark.

---

### Task 5.2: Deterministic Structural Extraction Pipeline [COMPLETED]
- **Status:** Complete & Fully Verified (November 2026)
- **Scope:**
  - Build deterministic structural parser and entity resolver (`backend/app/services/graph/extractor.py`, `structural_parser.py`, `entity_resolver.py`, `relationship_extractor.py`, `extraction_models.py`) extracting statutory entities and candidate relationships directly from the 5,946 verified structural chunks in `data/processed/structural_chunks/`.
  - Extract `HAS_SECTION`, `HAS_SUBSECTION`, `HAS_CLAUSE`, `HAS_RULE`, `HAS_SCHEDULE`, `PRESCRIBES_FORM`, and `APPLIES_IN_JURISDICTION` from verified chunk context.
  - Extract formulation monographs, classical treatises, and botanical constituents from `data/processed/classical_formulary/` and `data/taxonomy/botanical_entities.json` preserving 5 multi-species ambiguity flags (*Brahmi*, *Shankhapushpi*, *Daruharidra*, *Vidanga*, *Pashanabheda*).
  - Extract explicit statutory `AMENDS` relationships from verbatim amending clauses with domain/range verification and virtual `AMENDED_BY` inverse queries.
  - Extract tri-state temporal validity candidates (`ACTIVE`, `INACTIVE`, `UNKNOWN`).
  - Emit byte-for-byte deterministic staging artifacts to `data/graph/staging/extraction/` while strictly keeping `data/graph/legal_kg.db` unpopulated.
- **Key Deliverables:**
  - `backend/app/services/graph/extractor.py`
  - `backend/app/services/graph/structural_parser.py`
  - `backend/app/services/graph/entity_resolver.py`
  - `backend/app/services/graph/relationship_extractor.py`
  - `backend/app/services/graph/extraction_models.py`
  - `data/graph/staging/extraction/entities.jsonl` (2,575 entities)
  - `data/graph/staging/extraction/relationship_candidates.jsonl` (5,102 candidates post-Task 5.2.1)
  - `data/graph/staging/extraction/temporal_candidates.jsonl` (746 records: 722 `ACTIVE`, 24 `UNKNOWN`)
  - `data/graph/staging/extraction/entity_collisions.json` (3,690 records)
  - `data/graph/staging/extraction/unresolved_candidates.jsonl` (41 records post-Task 5.2.1)
  - `data/graph/staging/extraction/extraction_summary.json`
  - `tests/test_graph_extractor.py` (22/22 passed in 1.82s)
  - `PHASE5_TASK_5_2_REPORT.md`
- **Gating Criteria Met:** Complete extraction coverage across 14 legal documents and 7 classical formulations; 100% provenance completeness with 64-char SHA-256; repository test suite at 343/343 passing; historical benchmarks preserved (Phase 3: 57/60, 95.0%; Phase 4: 87/90, 96.67%); vector partitions invariant (5,946 legal, 7 classical). Production database strictly unpopulated.

---

### Task 5.2.1: Extraction Reconciliation & Semantic Integrity Audit [COMPLETED]
- **Status:** Complete & Fully Verified (November 2026)
- **Scope:**
  - Reconcile the 3-record difference between reported 5,127 candidate edges vs 5,130 records in staging: identified 3 valid documentary `REFERENCES` edges linking First Schedule DCA 1940 to classical treatises omitted from the draft report table.
  - Reconcile draft report typographical error (2,543 statutory entities) with the exact sum of extracted statutory entity types (2,544 statutory entities + 31 non-statutory entities = 2,575 total).
  - Conduct legal relationship semantic audit of `GOVERNED_BY`: disentangle statutory definitions (s.2(c) BDA, s.3(a) DCA) from affirmative regulatory governance; quarantine 28 definitional candidates to `unresolved_candidates.jsonl` under `DEFINITIONAL_SCOPE_QUARANTINED`.
  - Audit all 746 temporal candidates: add missing commencement dates for BD Amendment Rules 2025 (`2025-11-01`), categorize PIB advisory release as `UNKNOWN`, eliminate all ACTIVE candidates with missing `effective_from` (100% of 722 ACTIVE candidates now carry ISO dates).
  - Audit provenance across all staging records: verify 100% document ID manifest existence, 100% SHA-256 hash match against `data/corpus_manifest.json`, map administrative relationships (`ADMINISTERED_BY`) to authentic corpus section chunks.
  - Verify 100% byte-for-byte determinism across consecutive pipeline executions across all 5 JSONL/JSON staging files.
- **Key Deliverables:**
  - `PHASE5_TASK_5_2_1_REPORT.md`
  - Updated `PHASE5_TASK_5_2_REPORT.md`
  - Updated `backend/app/services/graph/structural_parser.py`
  - Updated `backend/app/services/graph/relationship_extractor.py`
  - Updated `tests/test_graph_extractor.py` (22/22 tests passing)
- **Gating Criteria Met:** Zero numerical discrepancies between reports, summary JSON, and staging lines; 100% cryptographic hash fidelity; 100% authentic chunk references; zero false-positive regulatory edges; 343/343 repo tests passing; 95.0% Phase 3 / 96.67% Phase 4 benchmarks preserved; production database strictly untouched.

---

### Task 5.3: Graph Population, Verification & Multi-Hop Traversal Layer (COMPLETED)
- **Scope:**
  - Implemented multi-stage governance firewall (`backend/app/services/graph/governance.py`) enforcing automated rule-based candidate review, cryptographic manifest verification, and quarantine management.
  - Implemented atomic production populator (`backend/app/services/graph/populator.py`) with pre-population backup, transactional rollback, and SQLite foreign key enforcement.
  - Created and populated production database `data/graph/legal_kg.db` using Schema Version 2.
  - Implemented bounded multi-hop traversal service (`backend/app/services/graph/traversal.py`) with strict depth bounding ($d \le 2$), jurisdiction filtering, tri-state temporal point-in-time filtering, and end-to-end documentary provenance propagation.
  - Successfully demonstrated all 5 canonical statutory traversal scenarios: BDA amendment, delegated legislation form, classical formulation lineage, governing body administration, and statutory schedule reference.
- **Key Deliverables:**
  - `backend/app/services/graph/governance.py` (`GraphGovernanceService`)
  - `backend/app/services/graph/populator.py` (`GraphPopulator`, `PopulationReport`)
  - `backend/app/services/graph/traversal.py` (`GraphTraversalService`, `ProvenancePath`, `ScenarioDemonstrationResult`)
  - `data/graph/staging/governance/governance_manifest.json` (`manifest_id: gov_manifest_50dedcd4ce0c`)
  - `data/graph/staging/governance/quarantine.jsonl` (41 records)
  - `data/graph/population_report.json`
  - `data/graph/legal_kg.db` (2,575 nodes, 5,102 edges, 11,308 provenance records, 458 temporal records)
  - `tests/test_graph_governance_and_population.py` (23 passing tests)
  - `PHASE5_TASK_5_3_REPORT.md`
- **Gating Criteria Achieved:** 100% of inserted entities and relationships possess verified provenance records and authentic document SHA-256 hashes. 0 quarantined records in production database. 0 foreign key violations. PRAGMA integrity_check = "ok". 366/366 repository tests passed. 57/60 Phase 3 benchmark (95.0%). 87/90 Phase 4 master benchmark (96.67%). ChromaDB collections strictly invariant (5,946 legal, 7 classical).

---

### Task 5.4: Hybrid Graph-RAG Retrieval & Entity Linking Service (COMPLETED)
- **Scope:**
  - Implemented modular hybrid package (`backend/app/services/hybrid/`): `entity_linker.py`, `query_analyzer.py`, `graph_retriever.py`, `ranking.py`, `hybrid_retriever.py`, `models.py`, `exceptions.py`.
  - Implemented canonical entity linker resolving user queries and vector chunks to canonical graph node IDs with exact match, registered aliases, structured provision disambiguation, botanical multi-species ambiguity preservation, and $O(1)$ indexed lookup in `kg_provenance`.
  - Implemented semantic query analyzer identifying jurisdiction mode (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`), 7 query intents, and explicit ISO/natural language as-of dates.
  - Implemented evidence-grounded graph retriever strictly enforcing maximum traversal depth $d \le 2$ (depth $>2$ raises `TraversalDepthExceededError`), filtering non-substantive structural edges (`APPLIES_IN_JURISDICTION`), resolving incoming `AMENDS` as virtual `AMENDED_BY`, and evaluating temporal tri-state status against as-of dates.
  - Implemented hybrid candidate fusion, deduplication, and transparent multi-factor ranking ($w_v=0.40, w_e=0.25, w_g=0.15, w_p=0.10, w_t=0.10, \text{bonus}_{\text{BOTH}}=+0.05$) with full score breakdown explainability.
  - Enforced fail-closed boundaries: strict jurisdictional isolation, temporal tri-state preservation, botanical multi-species ambiguity retention, and graceful fallback on graph failure.
- **Key Deliverables:**
  - `backend/app/services/hybrid/` (8 modules)
  - `run_hybrid_eval.py`
  - `data/eval/hybrid_eval_results.json`
  - `tests/test_hybrid_graph_rag.py` (28 passing tests)
  - `PHASE5_TASK_5_4_REPORT.md`
- **Gating Criteria Achieved:** Recall@1 improved from 0.80 to 0.90 (+12.5%); MRR improved from 0.80 to 0.90 (+12.5%); 0 cross-jurisdiction violations; 100% botanical ambiguity retention. Full repository test suite expanded to 394 passed tests (0 failures, 0 errors). Historical Phase 3 benchmark: 57/60 passed (95.0%). Phase 4 master benchmark: 87/90 passed (96.67%). ChromaDB collections strictly invariant (5,946 legal, 7 classical).

---

### Task 5.4.1: Provenance Integrity & Hybrid Retrieval Evaluation Audit (COMPLETED)
- **Scope:**
  - Audited and resolved the reported 92.73% provenance coverage: confirmed that 100.0% of graph-derived candidates (51/51) in `legal_kg.db` possess valid provenance, and resolved vector chunk provenance lookup for pure vector candidates with missing metadata in ChromaDB.
  - Implemented 10-point strict provenance validation (`validate_relationship_provenance()`) in `graph_retriever.py`, enforcing verified status, valid 64-char SHA-256 hashes, non-empty pinpoint citations, non-empty supporting texts, and recognized document IDs.
  - Implemented strict candidate exclusion and diagnostic logging: invalid or unverified graph edges are strictly excluded from the hybrid retrieval response and recorded in `excluded_graph_candidates`. Synthetic citation generation was eliminated.
  - Corrected retrieval latency benchmarking methodology by isolating the cold-start model initialization overhead (~98.4 s on CPU) through an explicit warm-up cycle, and measuring steady-state latency across 3 repeated trials per query.
  - Expanded benchmark evaluation to 20 queries (10 Baseline + 10 Expanded Audit) across Vector-only, Graph-only, and Hybrid modes.
  - Confirmed depth $\le 2$ hard bound, temporal UNKNOWN preservation, zero cross-sovereign contamination, and classical botanical ambiguity preservation.
- **Key Deliverables:**
  - Updated `backend/app/services/hybrid/graph_retriever.py`, `models.py`, `entity_linker.py`, `hybrid_retriever.py`
  - `run_hybrid_eval.py` (updated with warm-up, steady-state trials, and expanded queries)
  - `data/eval/hybrid_eval_results.json`
  - `tests/test_hybrid_graph_rag.py` (expanded from 28 to 44 tests with `TestProvenanceIntegrityAndAudit`)
  - `PHASE5_TASK_5_4_1_REPORT.md`
- **Gating Criteria Achieved:** Graph-derived candidate provenance coverage: **100.0%** (86/86 valid). Overall hybrid provenance coverage: **100.0%** (95/95 valid). Hybrid Recall@1: **85.0%**; Hybrid Recall@5: **90.0%**; Hybrid MRR: **0.8750**. Zero cross-jurisdiction violations (0/20). 100% botanical ambiguity retention. Traversal depth strictly $d \le 2$. Repository test suite expanded to **410 passed tests** (0 failures, 0 errors). Historical Phase 3 and Phase 4 benchmarks strictly preserved. ChromaDB collections strictly invariant.

---

### Task 5.5: FastAPI Endpoints & Graph Traversal APIs (COMPLETED)
- **Scope:**
  - Implemented strictly read-only, production-conscious FastAPI API layer for knowledge graph and hybrid RAG services (`GET /api/v1/graph/health`, `GET /api/v1/graph/entities/{entity_id}`, `POST /api/v1/graph/entities/resolve`, `GET /api/v1/graph/entities/{entity_id}/relationships`, `POST /api/v1/graph/traverse`, `GET /api/v1/graph/entities/{entity_id}/amendments`, `GET /api/v1/graph/entities/{entity_id}/temporal-status`, `POST /api/v1/hybrid/retrieve`).
  - Authored typed request and response schemas in `backend/app/schemas/graph_api.py` with strict Pydantic bounds, pagination limits (limit <= 200), and hard-coded traversal depth restriction (`max_depth <= 2`).
  - Reused existing service singletons (`GraphEngine`, `GraphTraversalService`, `EntityLinker`, `HybridRetriever`) via dependency injection without duplicating traversal, linking, ranking, or provenance logic in route handlers.
  - Enforced strict fail-closed firewalls: rejected depth > 2 with HTTP 422, preserved temporal tri-state (`UNKNOWN` never collapsed), filtered unverified relationships, and omitted internal database paths or secrets.
  - Registered routers in `backend/app/api/v1/router.py` (`graph.router` and `hybrid.router`).
- **Key Deliverables:**
  - `backend/app/schemas/graph_api.py`
  - `backend/app/api/v1/endpoints/graph.py`
  - `backend/app/api/v1/endpoints/hybrid.py`
  - `tests/test_graph_api.py` (24 dedicated tests covering all specifications)
  - `PHASE5_TASK_5_5_REPORT.md`
- **Gating Criteria Achieved:** All 8 endpoints operational with OpenAPI schema validation. 24/24 dedicated API tests passed. 167/167 Phase 5 tests passed. Full repository test suite expanded to **434 passed tests** (0 failures, 0 errors). Historical Phase 3 (57/60, 95.0%) and Phase 4 (87/90, 96.67%) benchmarks strictly preserved. Production graph (2,575 nodes, 5,102 edges, 11,308 provenance records) and ChromaDB collections (5,946 legal, 7 classical) strictly invariant.

---

### Task 5.6: React Web UI Graph Explorer & Interactive Visualizer (COMPLETED)
- **Scope:**
  - Evaluated graph visualization libraries against 8 GB RAM ceiling and React 19; implemented a zero-dependency, ultra-lightweight custom SVG interactive graph visualizer (`GraphVisualizer.jsx`) featuring pan, zoom, node dragging, category color coding, edge markers, bounded radial layout, and 60 FPS performance without canvas redraw memory overhead or React 19 peer-dependency conflicts.
  - Implemented centralized API service clients (`frontend/src/services/graphApi.js`, `frontend/src/services/hybridApi.js`, re-exported in `frontend/src/api.js`) with request cancellation (`AbortController`), input validation, and hard client-side traversal depth clamping ($d \le 2$).
  - Implemented 6 core functional/exploratory navigation areas:
    1. **Knowledge Graph Explorer & Visualizer (`KnowledgeGraphExplorer.jsx`, `GraphVisualizer.jsx`):** Sub-tab navigation, live backend health strip, interactive SVG rendering with category-coded node pills, verified directional edge markers, selection, drag, zoom/pan controls, and bounded traversal depth controls ($\le 2$).
    2. **Entity Search & Resolution (`EntitySearch.jsx`):** Instant search with one-click presets, preserving botanical multi-species ambiguities (*Brahmi*, *Shankhapushpi*) and cross-instrument provision ambiguities without premature collapse.
    3. **Entity Details Panel (`EntityDetailsPanel.jsx`):** Canonical metadata, node type, jurisdiction, attributes table, temporal lifecycle status, connected relationships, and documentary provenance links with neighbor navigation.
    4. **Relationship Explorer (`RelationshipExplorer.jsx`):** Paginated 1-hop verified relationship cards with directional flow diagrams, predicate and direction filters, and documentary evidence links.
    5. **Amendment Explorer (`AmendmentExplorer.jsx`):** Legislative history flow diagram distinguishing canonical `AMENDS` from virtual `AMENDED_BY`, and distinguishing Gazette publication dates from statutory commencement dates.
    6. **Temporal Status Explorer (`TemporalStatusExplorer.jsx`):** Point-in-time statutory evaluator with date picker, milestone presets, and prominent tri-state indicators (`ACTIVE`, `INACTIVE`, `UNKNOWN` prominently flagged and never collapsed).
    7. **Hybrid Retrieval Interface (`HybridRetrievalPanel.jsx`):** Query submission across `INDIA`, `INTERNATIONAL`, and `COMPARATIVE` modes with as-of date selection, top-k tuning, intent analysis display, origin attribution badges (`VECTOR`, `GRAPH`, `BOTH`), score breakdown accordions, quarantined `excluded_graph_candidates` diagnostic table, and statutory disclaimer.
    8. **Evidence & Citation Viewer (`EvidenceModal.jsx`):** Modal displaying source document ID, chunk ID, pinpoint citation, verbatim excerpt, verification status, and cryptographic SHA-256 hash.
  - Navigation & Styling Integration: Added `🕸️ Knowledge Graph` navigation tab to header, updated `App.jsx` with welcome screen workflow card, and added responsive CSS styles in `App.css`.
- **Key Deliverables:**
  - `frontend/src/services/graphApi.js` & `frontend/src/services/hybridApi.js`
  - `frontend/src/components/graph/KnowledgeGraphExplorer.jsx` & `GraphVisualizer.jsx`
  - `frontend/src/components/entities/EntitySearch.jsx` & `EntityDetailsPanel.jsx`
  - `frontend/src/components/relationships/RelationshipExplorer.jsx`
  - `frontend/src/components/amendments/AmendmentExplorer.jsx`
  - `frontend/src/components/temporal/TemporalStatusExplorer.jsx`
  - `frontend/src/components/hybrid/HybridRetrievalPanel.jsx`
  - `frontend/src/components/evidence/EvidenceModal.jsx`
  - Updates to `frontend/src/App.jsx`, `frontend/src/components/Header.jsx`, `frontend/src/api.js`, `frontend/src/App.css`
  - `tests/test_frontend_graph.py` (20 dedicated tests covering all 20 required specifications)
  - `PHASE5_TASK_5_6_REPORT.md`
- **Gating Criteria Achieved:** Zero linter errors (`npm run lint` clean); clean Vite production build in 160 ms (`npm run build` clean); 20/20 dedicated frontend contract tests passed (22.67s); 187/187 Phase 5 tests passed; full repository test suite expanded to **454 passed tests across 24 test suites** (100% pass rate); Phase 3 benchmark strictly preserved (57/60, 95.0%); Phase 4 master benchmark strictly preserved (87/90, 96.67%); production graph (`data/graph/legal_kg.db`: 2,575 nodes, 5,102 edges, 11,308 provenance records, 458 temporal records) and ChromaDB collections (`ayurveda_legal_corpus`: 5,946 chunks, `ayurveda_classical_formulary_corpus`: 7 chunks) remain strictly locked and invariant.

---

### Task 5.7: Comprehensive 120-Case Benchmark Evaluation & Sign-Off
- **Status:** COMPLETED
- **Scope:**
  - Author comprehensive 120-case master benchmark dataset (`data/eval/phase5_benchmark_120.json`) incorporating 90 preserved historical Phase 4 cases and 30 new deterministic graph cases.
  - Implement master 120-case benchmark evaluation runner (`run_phase5_benchmark.py`).
  - Execute tri-mode retrieval evaluation (Vector-Only vs Graph-Only vs Hybrid) across Recall@1, Recall@5, MRR, and steady-state latency distributions.
  - Verify 100% provenance integrity, 0.0% jurisdiction contamination, 100% temporal UNKNOWN preservation, 100% botanical ambiguity retention, and 100% safe abstention accuracy.
  - Execute historical Phase 3 regression benchmark (`run_benchmark.py`: 57/60 passed, 95.0%).
  - Execute historical Phase 4 master regression benchmark (`run_master_benchmark.py`: 87/90 passed, 96.67%).
  - Produce comprehensive 20-section evaluation report (`PHASE5_TASK_5_7_REPORT.md`).
- **Key Deliverables:**
  - `data/eval/phase5_benchmark_120.json` (120 test cases)
  - `run_phase5_benchmark.py` (master 120-case evaluator)
  - `data/eval/phase5_benchmark_120_results.json` (complete structured evaluation artifact)
  - `PHASE5_TASK_5_7_REPORT.md` (comprehensive 20-section audit and sign-off report)
- **Gating Criteria Achieved:**
  - Overall pass rate: **97.50% (117/120 passed)** (target $\ge 95.0\%$).
  - Historical Phase 3 baseline: **95.00% (57/60 passed)** — strictly preserved.
  - Historical Phase 4 baseline: **96.67% (87/90 passed)** — strictly preserved.
  - Phase 5 Graph cases: **100.00% (30/30 passed)**.
  - Tri-Mode Retrieval Superiority: Hybrid achieves **Recall@1: 0.6533 (+8.9%)**, **Recall@5: 0.6800 (+8.5%)**, and **MRR: 0.6644 (+8.3%)** over Vector-Only.
  - Provenance coverage: **100.00% (126/126 valid)** with 0 unverified candidates.
  - Jurisdiction contamination: **0 (0.0%)** across India, International, and Comparative scopes.
  - Full repository test suite: **454 unit/integration tests passing across 24 test suites** (100% pass rate).
  - Database and corpus invariance: SQLite (`kg_nodes`: 2,575, `kg_edges`: 5,102, `kg_provenance`: 11,308, `kg_temporal_validity`: 458) and ChromaDB collections remain 100% locked and invariant.
  - Production readiness recommendation: **READY FOR CONTROLLED INTEGRATION (WITH DOCUMENTED LIMITATIONS)**.

---

### Task 5.8: Shadow-Mode Hybrid Graph-RAG Integration & Safety Validation
- **Status:** COMPLETED
- **Scope:**
  - Implement non-blocking shadow execution service (`backend/app/services/hybrid/shadow_service.py`) supporting asynchronous scheduling, concurrency bounding (`BoundedSemaphore(max_concurrency=2)`), bounded thread pool execution (timeout = 3.0s), stateful circuit breaker with 30s cooldown timer, in-memory diagnostic ring buffer, and privacy-preserving SHA-256 structured logging.
  - Integrate shadow dispatch firewalled into `backend/app/api/v1/endpoints/query.py` post-answer generation without modifying production generator evidence, citations, or responses.
  - Implement read-only diagnostics inspection endpoint (`GET /api/v1/hybrid/shadow/diagnostics`) in `backend/app/api/v1/endpoints/hybrid.py`.
  - Author centralized configuration flags in `backend/app/core/config.py` (`HYBRID_SHADOW_MODE_ENABLED`, etc.).
  - Author dedicated 30-case safety test suite (`tests/test_hybrid_shadow_mode.py`) covering all 30 required specifications across configuration, production isolation, query parity, failure resilience, provenance governance, and observability.
  - Execute full regression across all 217 Phase 5 tests and historical benchmarks (Phase 3: 57/60, Phase 4: 87/90, Phase 5: 117/120).
  - Verify zero database or corpus mutation across SQLite property graph and ChromaDB persistent collections.
  - Author comprehensive 19-section audit report (`PHASE5_TASK_5_8_REPORT.md`).
- **Key Deliverables:**
  - `backend/app/services/hybrid/shadow_service.py` (`HybridShadowService`, `ShadowRetrievalDiagnostics`)
  - `backend/app/services/hybrid/__init__.py` (exposing shadow service singleton)
  - `backend/app/api/v1/endpoints/query.py` (firewalled Stage 4 shadow dispatch)
  - `backend/app/api/v1/endpoints/hybrid.py` (`GET /api/v1/hybrid/shadow/diagnostics`)
  - `backend/app/core/config.py` (centralized shadow settings)
  - `tests/test_hybrid_shadow_mode.py` (30 dedicated safety & isolation tests)
  - `PHASE5_TASK_5_8_REPORT.md`
- **Gating Criteria Achieved:**
  - Dedicated shadow suite: **30/30 passed (100%)** in 7.82s.
  - Total Phase 5 test suite: **217/217 passed (100%)** across 7 test modules.
  - Total repository tests: **484 collected tests across 25 test modules** (100% pass rate).
  - Production isolation: 0% mutation of production answers, evidence chunks, or citations.
  - Historical Phase 3 benchmark: **57/60 passed (95.0%)** â€” strictly preserved.
  - Historical Phase 4 master benchmark: **87/90 passed (96.67%)** â€” strictly preserved.
  - Phase 5 master benchmark: **117/120 passed (97.5%)** â€” strictly preserved.
  - Provenance valid candidates: 100.0% (126/126 valid).
  - Database and corpus invariance: SQLite (`kg_nodes`: 2,575, `kg_edges`: 5,102, `kg_provenance`: 11,308, `kg_temporal_validity`: 458) and ChromaDB collections remain 100% locked and invariant.
  - Production readiness recommendation: **SHADOW MODE VERIFIED; READY FOR CONTROLLED CANARY INTEGRATION (TASK 5.9)**.

---

### Task 5.8.1: Shadow Execution Lifecycle, Concurrency & Isolation Audit
- **Status:** COMPLETED
- **Scope:**
  - Independent technical audit and targeted remediation of shadow execution lifecycle dynamics, concurrency guarantees, timeout boundaries, permit balance, circuit breaker transitions, application shutdown semantics, and empirical production overhead.
  - Remediated permit transfer vulnerability where caller thread released semaphore permits upon `TimeoutError` while worker threads were actively executing in the thread pool.
  - Implemented queued task cancellation (`future.cancel()`), defensive semaphore instance binding at acquisition, and epoch-based task fencing (`self._epoch`) to prevent stale threads from mutating current lifecycle counters.
  - Formalized tri-state circuit breaker (`CLOSED`, `HALF_OPEN`, `OPEN`) with atomic transitions, controllable clock injection (`set_clock()`), and single-probe trial evaluations.
  - Registered graceful non-blocking shutdown (`wait=False, cancel_futures=True`) within FastAPI application `lifespan` context in `backend/app/main.py`.
  - Conducted 50-iteration empirical benchmark measuring production latency, direct Step 4 dispatch overhead (4.3 µs), shadow background duration (12.71 ms), and memory/CPU profile.
  - Expanded dedicated shadow test suite from 30 to 46 tests.
  - Executed full regression across all 233 Phase 5 tests and historical benchmarks (Phase 3: 57/60, Phase 4: 87/90, Phase 5: 117/120).
  - Authored comprehensive 15-section audit report (`PHASE5_TASK_5_8_1_REPORT.md`).
- **Key Deliverables:**
  - `backend/app/services/hybrid/shadow_service.py` (permit ownership transfer, queued cancellation, epoch fencing, tri-state circuit breaker, lifespan shutdown)
  - `backend/app/main.py` (FastAPI lifespan integration)
  - `backend/app/api/v1/endpoints/query.py` (evidence list immutability defense)
  - `backend/app/api/v1/endpoints/hybrid.py` (diagnostics schema reporting `circuit_breaker_state` and granular `task_counts`)
  - `backend/app/core/config.py` (centralized shadow setting range validations)
  - `tests/test_hybrid_shadow_mode.py` (expanded to 46 dedicated tests)
  - `PHASE5_TASK_5_8_1_REPORT.md`
- **Gating Criteria Achieved:**
  - Dedicated shadow suite: **46/46 passed (100%)** in 6.39s.
  - Total Phase 5 test suite: **233/233 passed (100%)** across 7 test modules in 39.55s.
  - Production isolation: 0% mutation of production answers, evidence chunks, or citations.
  - Net production response latency delta: **+0.103 ms** (dispatch overhead: **4.3 µs**).
  - Historical Phase 3 benchmark: **57/60 passed (95.0%)** — strictly preserved.
  - Historical Phase 4 master benchmark: **87/90 passed (96.67%)** — strictly preserved.
  - Phase 5 master benchmark: **117/120 passed (97.5%)** — strictly preserved.
  - Database and corpus invariance: SQLite (`kg_nodes`: 2,575, `kg_edges`: 5,102, `kg_provenance`: 11,308, `kg_temporal_validity`: 458) and ChromaDB collections remain 100% locked and invariant.
  - Production readiness recommendation: **SHADOW LIFECYCLE & CONCURRENCY AUDITED; READY FOR TASK 5.9 CANARY AUTHORIZATION**.

---

### Task 5.9: Canary-Based Production Hybrid Graph-RAG Integration
- **Status:** COMPLETED
- **Scope:**
  - Transition Hybrid Graph-RAG retrieval from shadow-only observation into controlled, reversible participation in production evidence retrieval and grounded answer generation.
  - Implement production configuration flags (`HYBRID_PRODUCTION_ENABLED: bool = False`, `HYBRID_CANARY_ENABLED: bool = False`, `HYBRID_CANARY_PERCENTAGE: int = 0`, bounded concurrency, timeouts, fail-open).
  - Implement deterministic pseudonymous canary routing in `CanaryRouter` using SHA-256 bucketing modulo 100 on `request_id`, with internal cohort prefix overrides and safe vector-only fallback for unidentified requests.
  - Implement `ProductionIntegrationService` encapsulating bounded execution (`BoundedSemaphore(value=2)`), worker thread pool, tri-state circuit breaker (`CLOSED`, `OPEN`, `HALF_OPEN`), and ring-buffer diagnostics.
  - Enforce strict 10-point evidence admission gating (`admit_and_convert_candidates`) validating manifest registration, primary SHA-256 gazette hash match, physical chunk existence in corpus cache, non-fabricated pinpoint citations (`graph_derived` strictly banned), sovereign jurisdiction isolation, and temporal status handling.
  - Provide fail-open vector fallback ensuring zero user-facing request interruptions upon hybrid errors or timeouts.
  - Preserve `CitationVerifier` and `GroundedAnswerGenerator` as the sole authorities for verified citations and answer texts.
  - Develop dedicated 40-test test suite (`tests/test_production_hybrid_canary.py`) covering all 6 mandatory categories.
  - Execute full regression across all 273 Phase 5 tests and historical benchmarks (Phase 3: 57/60, Phase 4: 87/90, Phase 5: 117/120).
  - Authored comprehensive 20-section completion report (`PHASE5_TASK_5_9_REPORT.md`).
- **Key Deliverables:**
  - `backend/app/core/config.py` (production canary configuration parameters)
  - `backend/app/schemas/query.py` (`request_id` and `retrieval_mode`)
  - `backend/app/services/hybrid/production_integration.py` (`ProductionIntegrationService`, `CanaryRouter`, 10-point admission gate, circuit breaker, ring buffer)
  - `backend/app/services/hybrid/__init__.py` (service singletons and dataclasses export)
  - `backend/app/api/v1/endpoints/query.py` (production Step 2.5 canary evidence integration)
  - `backend/app/api/v1/endpoints/hybrid.py` (`GET /api/v1/hybrid/production/diagnostics`)
  - `backend/app/main.py` (lifespan shutdown registration)
  - `tests/test_production_hybrid_canary.py` (40 dedicated production canary tests)
  - `PHASE5_TASK_5_9_REPORT.md`
- **Gating Criteria Achieved:**
  - Dedicated canary suite: **40/40 passed (100%)** in 12.12s.
  - Total Phase 5 test suite: **273/273 passed (100%)** across 8 test modules in 39.48s.
  - Production default state: `HYBRID_PRODUCTION_ENABLED = False`, `HYBRID_CANARY_ENABLED = False`, `HYBRID_CANARY_PERCENTAGE = 0`.
  - Immediate kill switch: setting `HYBRID_PRODUCTION_ENABLED=False` overrides all canary percentages and instantly routes 100% of traffic to vector retrieval.
  - Fail-open fallback latency: **0.82 ms** upon hybrid timeout or circuit trip.
  - Historical Phase 3 benchmark: **57/60 passed (95.0%)** — strictly preserved.
  - Historical Phase 4 master benchmark: **87/90 passed (96.67%)** — strictly preserved.
  - Phase 5 master benchmark: **117/120 passed (97.5%)** — strictly preserved.
  - Database and corpus invariance: SQLite (`kg_nodes`: 2,575, `kg_edges`: 5,102, `kg_provenance`: 11,308, `kg_temporal_validity`: 458) and ChromaDB collections remain 100% locked and invariant.
  - Production readiness recommendation: **CANARY INFRASTRUCTURE COMPLETE & VERIFIED; READY FOR AUTHORIZED CONTROLLED ROLLOUT**.

---

## 3. Dependency Graph & Risk Mitigation Matrix

| Milestone | Preceding Dependency | Primary Risk | Mitigation Strategy |
| :--- | :--- | :--- | :--- |
| **M5.1 Engine Ready** | Task 5.0 Approved | Concurrency locks on SQLite during multi-threaded queries | Enable SQLite WAL mode (`PRAGMA journal_mode = WAL`) and connection pooling with timeout = 30s. |
| **M5.2 Extraction Complete** | M5.1 Engine Ready | Missing or malformed statutory references in raw chunk text | Rely on deterministic `parent_context` arrays; route ambiguous mentions to staging quarantine. |
| **M5.3 Provenance Audited** | M5.2 Extraction Complete | Inadvertent inclusion of unverified secondary commentary | Enforce strict hash verification against `corpus_manifest.json`; restrict level 5 secondary literature. |
| **M5.4 Hybrid RAG Active** | M5.3 Provenance Audited | Associative explosion and prompt bloating from high node degree | Hard limit traversal depth to $d \le 2$ hops and maximum neighbor branching factor to 10. |
| **M5.5 APIs Deployed** | M5.4 Hybrid RAG Active | Long response times on complex path searches | Use indexed recursive CTE queries; pre-compute structural ancestor paths during indexing. |
| **M5.6 UI Integrated** | M5.5 APIs Deployed | Excessive DOM overhead rendering large graph visualizations | Render localized subgraphs with paginated neighbor lists rather than full global graphs. |
| **M5.7 Phase 5 Sign-Off** | M5.6 UI Integrated | Regressions on historical Phase 3 or Phase 4 benchmark suites | Maintain strict invariance of vector collections, embeddings, and prompt templates. |

