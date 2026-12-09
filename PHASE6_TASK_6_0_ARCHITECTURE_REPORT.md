# Phase 6.0 Architecture & Design Report
## Agentic Multi-Source Orchestration: Requirements, Architecture & Execution Governance

**Document Version:** 1.0.0  
**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Task Classification:** Architecture, Requirements & Governance Design Baseline  
**Execution Timestamp:** 2026-11-07T21:20:00+05:30  
**Status:** Complete — Ready for Architectural Review  

---

## 1. Repository Inspection Summary

A comprehensive reconnaissance of the IP-SAKTI Sahayak codebase was performed prior to architectural synthesis. The inspection verified:

1. **Backend Application (`backend/app/`):**
   - ASGI application in `backend/app/main.py` exposes FastAPI routes with CORS and lifespan event managers.
   - Core API v1 router in `backend/app/api/v1/router.py` aggregates endpoints for `query`, `retrieval`, `classification`, `abs`, `classical`, `prior_art`, `graph`, `hybrid`, and `health`.
   - Configuration in `backend/app/core/config.py` enforces strict default flags: `HYBRID_PRODUCTION_ENABLED = False`, `HYBRID_CANARY_ENABLED = False`, `HYBRID_CANARY_PERCENTAGE = 0`.
2. **Specialist Services Subsystems (`backend/app/services/`):**
   - **Classification (`classification/`):** `DiagnosticDecisionTreeEngine` provides deterministic 4-question classification into 6 statutory categories (`taxonomy.py`).
   - **ABS Decision Engine (`abs/`):** `ABSDecisionEngine` evaluates applicant legal personality under Section 3(2) vs Section 7 of BDA 2002/2023, NBA Forms I–IV, and statutory exemptions while enforcing the Non-Calculation Invariant.
   - **Classical Formulary Retrieval (`classical_retrieval/`):** `ClassicalRetrievalService` retrieves recipes, compositions, and treatise citations from `ayurveda_classical_formulary_corpus` (7 verified monographs) with strict TKDL exclusion.
   - **Botanical Entity Governance (`botanical/`):** `BotanicalEntityGovernanceService` disambiguates Ayurvedic botanical nomenclature against PCIM&H and BSI standards (`data/taxonomy/botanical_entities.json`).
   - **Prior-Art Evidentiary Matcher (`prior_art/`):** `PriorArtRetrievalService` calculates ingredient overlap and classifies formulation similarity into 5 tiers with non-adjudication disclaimers.
   - **Legal RAG (`retrieval/` & `generation/`):** `LegalRetriever` searches 5,946 chunks with `intfloat/multilingual-e5-small`; `AuthorityAwareReranker` boosts primary legislation; `GroundedAnswerGenerator` synthesizes text; `CitationVerifier`, `ClaimAlignmentVerifier`, and `SafeAbstentionService` prevent hallucination.
   - **Legal Knowledge Graph (`graph/`):** `GraphEngine` manages an embedded SQLite3 property graph (`data/graph/legal_kg.db`) with 2,575 nodes, 5,102 edges, 11,308 provenance records, and 458 temporal records; `GraphTraversalService` enforces bounded traversal ($\le 2$ hops).
3. **Frontend Application (`frontend/`):**
   - React 19.3.1 / Vite 8.3.5 single-page application with modular components for legal chat, classification wizard, ABS wizard, classical explorer, prior-art matcher, and interactive knowledge graph explorer.
4. **Historical Benchmark Stability:**
   - Phase 3 Benchmark: 57/60 passed (95.0%).
   - Phase 4 Master Benchmark: 87/90 passed (96.67%).
   - Phase 5 Master Benchmark: 117/120 passed (97.5%).
   - Data invariants are 100% intact across SQLite and ChromaDB.

---

## 2. Actual Existing Capability Inventory

| Existing Capability | Actual Implementation Class / Module | Input Model | Output Model | Reusable in Phase 6? | Actual Limitations & Boundaries |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **Product Classification** | `DiagnosticDecisionTreeEngine`<br>(`services.classification.decision_tree`) | `DiagnosticSubmissionRequest` | `DiagnosticResponse` | **Yes** (In-process direct call) | Requires structured answers to 4 questions. Cannot parse raw natural language directly without adapter. |
| **Product Taxonomy** | `ProductTaxonomyService`<br>(`services.classification.taxonomy`) | Category ID or empty | `ProductTaxonomy` | **Yes** (In-process direct call) | Static read-only statutory reference catalog. |
| **ABS Statutory Pathways** | `ABSDecisionEngine`<br>(`services.abs.decision_engine`) | `ABSAssessmentRequest` | `ABSAssessmentResponse` | **Yes** (In-process direct call) | Enforces Non-Calculation Invariant (zero monetary figures). Requires applicant nationality parameters. |
| **Botanical Ambiguity Governance**| `BotanicalEntityGovernanceService`<br>(`services.botanical.entity_governance`) | Sanskrit name, vernacular, or binomial | `List[BotanicalEntity]`, ambiguity status | **Yes** (In-process direct call) | Cataloged entities only (`botanical_entities.json`). Never resolves multi-species plants silently. |
| **Classical Formulation Retrieval** | `ClassicalRetrievalService`<br>(`services.classical_retrieval`) | `ClassicalRetrievalRequest` | `ClassicalRetrievalResponse` | **Yes** (In-process direct call) | 7 reference monographs in `ayurveda_classical_formulary_corpus`. TKDL strictly excluded. |
| **Classical Recipe Comparison** | `FormulationComparator`<br>(`services.classical_retrieval.formulation_comparator`) | `FormulationComparisonRequest` | `FormulationComparisonResponse` | **Yes** (In-process direct call) | Textual bill-of-materials diff only; does NOT infer clinical bioequivalence or superiority. |
| **Prior-Art Evidentiary Matcher** | `PriorArtRetrievalService`<br>(`services.prior_art.prior_art_retrieval_service`) | `PriorArtMatchRequest` | `PriorArtMatchResponse` | **Yes** (In-process direct call) | 5-tier overlap classification against classical monographs. Does NOT adjudicate legal patent novelty. |
| **Statutory Legal RAG (Vector)** | `LegalRetriever`<br>(`services.retrieval.retriever`) | `RetrievalRequest` | `RetrievalResponse` | **Yes** (In-process direct call) | Pure dense vector search over 5,946 chunks. Does not expand relational multi-hop paths automatically. |
| **Authority-Aware Reranking** | `AuthorityAwareReranker`<br>(`services.retrieval.reranker`) | Chunks, category | Reranked `List[RetrievedChunk]` | **Yes** (In-process direct call) | In-memory scoring based on statutory hierarchy. |
| **Grounded Answer Generator** | `GroundedAnswerGenerator`<br>(`services.generation.generator`) | Chunks, query, jurisdiction | `QueryResponse` | **Yes** (In-process direct call) | Constrained synthesis; falls back to structured template if cloud LLM is unconfigured. |
| **Citation Verification** | `CitationVerifier`<br>(`services.verification.citation`) | Text, chunk metadata | `CitationVerificationResult` | **Yes** (In-process direct call) | Verifies provenance tags (`doc_id`, `section_ref`). Rejects ungrounded citations. |
| **Claim-Evidence Alignment** | `ClaimAlignmentVerifier`<br>(`services.verification.claim_alignment`) | Claims, evidence chunks | Alignment status, supported claims | **Yes** (In-process direct call) | Verifies atomic propositions against source chunks; catches direct statutory contradictions. |
| **Safe Abstention Service** | `SafeAbstentionService`<br>(`services.verification.abstention`) | Query, chunks, jurisdiction | `AbstentionDecision` | **Yes** (In-process direct call) | Abstains on missing jurisdiction, empty corpus match, or out-of-domain inquiries. |
| **Legal Knowledge Graph Engine** | `GraphEngine`<br>(`services.graph.engine`) | Entity ID, traversal params | `TraversalResult`, nodes, edges | **Yes** (In-process direct call) | Embedded SQLite3 database (`legal_kg.db`). Strictly bounded depth $\le 2$ hops. |
| **Entity Linker** | `EntityLinker`<br>(`services.hybrid.entity_linker`) | Query text or passage | `EntityLinkingResult` | **Yes** (In-process direct call) | Links free text to canonical graph entities. Never forces ambiguous resolutions. |
| **Hybrid Graph-RAG Retrieval** | `HybridRetriever`<br>(`services.hybrid.hybrid_retriever`) | `HybridRetrievalRequest` | `HybridRetrievalResponse` | **Yes** (Diagnostic mode only) | Gated by canary flags (`HYBRID_PRODUCTION_ENABLED = False`). Usable for internal diagnostic checks. |
| **External Government Portals** | **None** (Intentionally not implemented) | N/A | N/A | **NO (Unavailable)** | Scraping external portals (IPO, NBA) is intentionally not implemented to avoid brittle dependencies and bot gates. |

---

## 3. Current Architecture and Integration Boundaries

- **Preservation of Baseline RAG:** The synchronous `/api/v1/query` endpoint is the production standard for linear single-turn queries. Phase 6 does NOT alter, intercept, or wrap this endpoint.
- **Dedicated Orchestration Prefix:** All Phase 6 capabilities are routed under `/api/v1/orchestrator/`.
- **In-Process Communication:** Specialist capabilities are invoked in-process via direct Python method calls on singleton instances rather than HTTP network loopbacks, eliminating socket overhead and connection pool exhaustion.
- **Strict Read-Only Data Operations:** The orchestrator operates as a pure reader across `data/graph/legal_kg.db` and `./data/chroma_db`. Zero writes or mutations are permitted.

---

## 4. Recommended Orchestration Architecture

**Recommendation: Bounded Deterministic DAG-Based Task Planning with Intent Decomposition.**  
(Formally approved as **ADR-014** in `DECISIONS.md`).

Rather than adopting an open-ended autonomous agent loop (e.g., LangGraph, AutoGen, CrewAI), IP-SAKTI Sahayak utilizes a **two-phase architecture**:
1. **Planning Phase (Deterministic & Bounded):** The query is analyzed to extract semantic parameters and domains. A Directed Acyclic Graph (DAG) of typed tasks ($N \le 8$, Depth $\le 3$) is constructed and validated for cycles using Kahn's algorithm.
2. **Execution Phase (In-Process & Concurrent):** Tasks are dispatched via `ThreadPoolExecutor(max_workers=2)` as their upstream dependencies complete. Outputs pass through an Evidence Verification Coordinator before structured aggregation into a 13-section research report.

---

## 5. Component Responsibilities

1. **`QueryUnderstandingEngine`:** Extracts domain intents (`PRODUCT_CLASSIFICATION`, `PATENT_ELIGIBILITY`, `BIODIVERSITY_ABS`, `CLASSICAL_FORMULARY`, `PRIOR_ART_SIMILARITY`, `INTERNATIONAL_TREATY`), applicant nationality, and botanical names from user input.
2. **`TaskPlanner`:** Generates the typed `TaskNode` dependency graph, checks for cycles, bounds depth to $\le 3$, and orders tasks topologically.
3. **`SpecialistCoordinator`:** Coordinates task lifecycle (`PENDING` $\rightarrow$ `READY` $\rightarrow$ `RUNNING` $\rightarrow$ `COMPLETED` / `FAILED` / `SKIPPED` / `NEEDS_CLARIFICATION`) across a 2-worker thread pool.
4. **Specialist Adapters:** Translates generic task inputs into validated Pydantic models for `ABSDecisionEngine`, `DiagnosticDecisionTreeEngine`, `ClassicalRetrievalService`, `PriorArtRetrievalService`, `LegalRetriever`, and `GraphEngine`.
5. **`EvidenceVerificationCoordinator`:** Cross-checks all emitted citations and chunk hashes against the local corpus, enforces jurisdictional firewalls, and validates tri-state temporal records.
6. **`ResultSynthesizer`:** Combines verified evidence into the mandatory 13-section report, highlighting missing context, failed tasks, and legal/medical disclaimers.

---

## 6. Query Decomposition Design

When a user submits a complex commercialization query:
> *"I am an Indian entrepreneur planning to commercialize an Ayurvedic formulation based on Trikatu Churna with added honey in India. What product classification, patent restrictions under Section 3(p), Biological Diversity Act approvals, and prior-art similarities should I evaluate?"*

The `QueryUnderstandingEngine` decomposes this into 5 distinct subtasks:
1. `task-01-classical-lookup`: Retrieve official monograph for *Trikatu Churna* from First Schedule treatises via `ClassicalRetrievalService`.
2. `task-02-botanical-disambiguation`: Verify botanical identities of ingredients (*Zingiber officinale*, *Piper nigrum*, *Piper longum*) via `BotanicalEntityGovernanceService`.
3. `task-03-product-classification`: Evaluate additive (honey) against DCA Section 3(h) to establish proprietary vs classical status via `DiagnosticDecisionTreeEngine`.
4. `task-04-prior-art-matching`: Calculate ingredient overlap against classical monographs via `PriorArtRetrievalService`.
5. `task-05-abs-assessment`: Assess applicant nationality and formulation nature against BDA Sections 3, 7, and 7(2) via `ABSDecisionEngine`.
6. `task-06-patent-section-3p`: Retrieve Section 3(p) and Section 3(e) statutory bars via `LegalRetriever`.

Single-domain queries (e.g., *"What is Section 3(p)?"*) bypass multi-task planning and generate exactly 1 subtask.

---

## 7. Task Dependency Model (DAG)

- **Dependency Representation:** Explicit `dependencies: List[str]` on each `TaskNode`.
- **Topological Sorting:** Executed via Kahn’s algorithm. If unvisited nodes remain after draining in-degree 0 nodes, a `CyclicDependencyError` is raised immediately.
- **Maximum Depth Guard:** Longest path length is capped at $D = 3$. Any plan exceeding depth 3 is rejected or flattened.
- **Inter-Task Context Passing:** Output from upstream completed tasks is published to `WorkflowContext` and selectively injected into dependent tasks prior to execution.

---

## 8. Execution Limits and Resource Assumptions

Sized specifically for an **8 GB RAM Windows laptop**:
- **Max Subtasks ($N$):** 8 subtasks per workflow.
- **Max Dependency Depth ($D$):** 3 levels.
- **Max Concurrency ($C$):** 2 worker threads in `ThreadPoolExecutor`.
- **Subtask Timeout ($T_t$):** 5.0 seconds (hard max 10.0 s).
- **Workflow Timeout ($T_w$):** 20.0 seconds (hard max 30.0 s).
- **Max Evidence per Subtask ($E_t$):** 5 items.
- **Max Total Evidence ($E_{total}$):** 20 items.
- **Max Planning Steps:** Strictly 1 (no dynamic replanning loops).
- **State Registry Cache:** 50 completed workflows with LRU eviction ($< 25$ MB RAM).
- **Peak RAM Allocation:** Bounded to $< 100$ MB additional RSS during peak orchestration.

---

## 9. Evidence Verification Model

All specialist outputs pass through the `EvidenceVerificationCoordinator` prior to synthesis:
1. **Document Identity & Hash Parity:** Citations must match indexed document IDs and SHA-256 chunk hashes in `data/corpus_manifest.json` or `legal_kg.db`.
2. **Jurisdiction Isolation:** Indian domestic statutory citations are strictly segregated from international treaty articles.
3. **Temporal Validity Preservation:** Provisions marked `UNKNOWN` in `kg_temporal_validity` are explicitly labeled as `UNKNOWN` rather than collapsed to `ACTIVE`.
4. **Anti-Corroboration Normalization:** Multiple retrieval hits from the same underlying statutory chunk are consolidated to prevent artificial consensus inflation.

---

## 10. Failure, Timeout, and Cancellation Behavior

1. **Failure Isolation:** Each task runs inside an isolated `try/except` boundary. An unhandled exception in one specialist adapter transitions that task to `FAILED`, triggers `SKIPPED` on dependent tasks, and allows independent tasks to finish.
2. **Deterministic Timeouts:** Tasks exceeding 5.0 s are aborted. The workflow produces a `PARTIALLY_COMPLETED` report accounting for timed-out workstreams.
3. **Cooperative Cancellation:** `DELETE /api/v1/orchestrator/workflows/{id}` sets a `threading.Event` cancellation token; worker threads terminate within $\le 500$ ms.
4. **Circuit Breakers:** 3 consecutive failures within 60 s trips the circuit breaker for that specialist for a 30 s cooldown, fast-failing subsequent calls without thread stalls.

---

## 11. Security and Privacy Boundaries

- **Air-Gapped Operation:** Zero outbound internet calls or live web scraping.
- **No Path or Secret Leakage:** Error responses redact absolute filesystem paths (`[REDACTED_PATH]`) and internal server tokens.
- **Safe Tool Dispatch:** Tasks are dispatched strictly via a hardcoded internal enum `TaskType`, never from untrusted model-generated strings or shell commands.

---

## 12. API Contracts Proposal

Exposed under `/api/v1/orchestrator/`:
1. `POST /workflows` $\rightarrow$ Submit query, returns `workflow_id` (HTTP 202).
2. `GET /workflows/{id}` $\rightarrow$ Poll execution progress and state metrics (HTTP 200).
3. `GET /workflows/{id}/plan` $\rightarrow$ Inspect the DAG task graph and node statuses (HTTP 200).
4. `GET /workflows/{id}/tasks/{task_id}` $\rightarrow$ Inspect task-level intermediate evidence (HTTP 200).
5. `GET /workflows/{id}/report` $\rightarrow$ Retrieve 13-section final synthesis report (HTTP 200 / 202).
6. `DELETE /workflows/{id}` $\rightarrow$ Cooperatively abort workflow ($\le 500$ ms).
7. `GET /workflows/{id}/events` $\rightarrow$ Server-Sent Events (SSE) streaming progress.

---

## 13. Frontend UI Workflow Proposal

Introduces a new navigation tab: `🧭 Research Orchestrator` (`Header.jsx`):
- **Intake Form:** Prompt textarea, jurisdiction selector, date picker, seed context.
- **DAG Visualizer:** Interactive SVG graph rendering task nodes color-coded by state (`PENDING` gray, `RUNNING` blue pulse, `COMPLETED` green, `FAILED` red, `SKIPPED` amber).
- **Live Timeline:** Elapsed execution timer, active subtasks, and progress bar.
- **Evidence Drawer:** Clickable task nodes display raw retrieved statutory chunks and citations in a slide-out drawer.
- **Synthesis Viewer:** Formatted 13-section report with collapsible domain cards and Markdown/PDF export.
- **Non-Deceptive Invariant:** Unfinished tasks never display green completion checkmarks.

---

## 14. Evaluation Plan Summary

Dedicated 15-scenario evaluation suite (`PHASE6_EVALUATION_PLAN.md`):
- Covers single-domain, multi-domain commercialization, inter-task dependencies, botanical ambiguities, comparative treaties, missing applicant info, single-service failure, multi-service failure, timeouts, cancellation, conflicting amendments, insufficient evidence abstention, out-of-domain queries, and adversarial unbounded decomposition.
- Enforces measurable thresholds: $\ge 95\%$ planning accuracy, $100\%$ provenance integrity, $100\%$ jurisdiction isolation, $100\%$ failure containment, $< 12.0$ s latency.
- Historical benchmarks (Phase 3: 57/60, Phase 4: 87/90, Phase 5: 117/120) remain frozen and regression-tested.

---

## 15. Alternatives Considered & Comparative Analysis

| Evaluation Criterion | Option 1: Rule-Based Hardcoded | Option 2: Autonomous ReAct Loop | Option 3: Bounded DAG Planning (Selected) |
| :--- | :---: | :---: | :---: |
| **Reliability & Determinism** | High | Low (Compounding errors) | **High (Kahn's algorithm, typed DAG)** |
| **Traceability & Auditability** | High | Low (Opaque execution paths) | **High (Inspectable DAG states)** |
| **Resource Usage (8 GB RAM)** | Minimal | Unpredictable (OOM risk) | **Strictly Bounded ($< 100$ MB additional RAM)** |
| **Execution Latency** | $< 1.0$ s | $> 45.0$ s | **$< 15.0$ s (Bounded concurrency)** |
| **Infinite Loop Risk** | Zero | High (Runaway tool recursion) | **Zero (Acyclic depth guards)** |
| **Security & Privacy** | High | Low (Untrusted tool selection) | **High (Air-gapped, fixed enum dispatch)** |
| **Suitability for Legal Compliance**| Inflexible | Dangerous (Hallucinated law) | **Optimal (Citation-grounded, provenance-verified)**|

---

## 16. Known Limitations

1. **Unmodeled Regulatory Domains:** Complex inquiries involving domains not yet codified in the system (e.g., Clinical Trials Rules under New Drugs and Clinical Trials Rules 2019) will be identified as missing workstreams rather than dynamically hallucinated.
2. **External Portal Unavailability:** The orchestrator cannot check real-time trademark registers or live patent application statuses on the CGPDTM portal, as external scraping is disabled.
3. **Structured Context Extraction:** Free-text queries lacking applicant nationality cannot be fully resolved for ABS without user clarification.

---

## 17. Implementation Roadmap (Tasks 6.1 – 6.7)

- **Task 6.1:** Query Understanding, Intent Decomposition & Specialist Adapters.
- **Task 6.2:** Deterministic DAG Task Planner, Kahn's Validation & State Machine.
- **Task 6.3:** Specialist Coordinator, ThreadPool Concurrency & Circuit Breakers.
- **Task 6.4:** Multi-Source Evidence Verification Coordinator & Result Synthesizer.
- **Task 6.5:** FastAPI Orchestration Endpoints & SSE Streaming Interface.
- **Task 6.6:** React Web UI Research Orchestrator & DAG Visualizer.
- **Task 6.7:** Comprehensive 15-Scenario Evaluation, Benchmark Verification & Sign-Off.

---

## 18. Explicit List of Files Created or Modified

### Created Architecture Deliverables:
1. `PHASE6_REQUIREMENTS.md` (Functional, non-functional, resource, and safety requirements)
2. `PHASE6_ARCHITECTURE_DESIGN.md` (High-level DAG architecture, capability inventory, adapters, memory budget)
3. `PHASE6_ORCHESTRATION_WORKFLOW.md` (Query decomposition rules, commercialization workflow example, Kahn's cycle checks, finite state machine, 13-section report structure)
4. `PHASE6_EXECUTION_GOVERNANCE.md` (Configurable bounds, circuit breakers, LRU cache, hardware justification)
5. `PHASE6_API_CONTRACTS.md` (Proposed REST endpoints, Pydantic schemas, SSE streaming, frontend workflow)
6. `PHASE6_EVALUATION_PLAN.md` (15 canonical evaluation scenarios, measurable criteria, frozen benchmarks)
7. `PHASE6_IMPLEMENTATION_ROADMAP.md` (Phased task breakdown from Task 6.1 through Task 6.7)
8. `PHASE6_TASK_6_0_ARCHITECTURE_REPORT.md` (This 20-section comprehensive architecture report)

### Modified Documentation Files:
1. `DECISIONS.md` (Recorded ADR-014 approving Bounded Deterministic DAG-Based Orchestration)
2. `TODO.md` (Detailed Phase 6 subtask breakdown from 6.0 to 6.7)
3. `CHANGELOG.md` (Logged Phase 6.0 design baseline under `[Unreleased]`)

---

## 19. Confirmation of Zero Implementation & Data Mutations

We explicitly confirm that during Task 6.0:
- **Zero application code was implemented.** (No new Python services, routers, or React components were written).
- **Existing retrieval, generation, and `/api/v1/query` logic remain completely untouched.**
- **Production hybrid and canary flags remain strictly disabled (`False` / `0%`).**
- **SQLite Legal Knowledge Graph (`data/graph/legal_kg.db`) remains 100% intact** (2,575 nodes, 5,102 edges, 11,308 provenance records, 458 temporal records).
- **ChromaDB vector store (`./data/chroma_db`) remains 100% intact** (5,946 legal chunks, 7 classical monographs).
- **Historical benchmark datasets and labels remain 100% unchanged.**

---

## 20. Recommendation for Task 6.1

It is recommended to proceed to **Task 6.1: Core Query Understanding, Intent Decomposition & Specialist Adapters** upon explicit user review and authorization.

Task 6.1 will implement the foundational `QueryUnderstandingEngine` and the six specialist adapters (`ClassificationAdapter`, `ABSAdapter`, `ClassicalAdapter`, `PriorArtAdapter`, `LegalRAGAdapter`, and `GraphAdapter`) along with unit test validation, without altering existing specialist services.

