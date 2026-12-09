# Phase 6 — Architecture Design Document
## Agentic Multi-Source Orchestration Architecture

**Document Version:** 1.0.0  
**Phase:** Phase 6.0 (Architecture Design Baseline)  
**Project:** IP-SAKTI Sahayak  
**Target Environment:** Local Windows 10/11 x64, 8 GB RAM, Python 3.13, FastAPI, React 19 / Vite  

---

## 1. High-Level Architecture Overview

The Phase 6 Agentic Multi-Source Orchestration architecture introduces a deterministic, inspectable coordination layer that integrates all specialist capabilities developed across Phases 1 through 5.

Rather than relying on an open-ended autonomous agent that freely loops, browses, or invents execution steps, the IP-SAKTI Sahayak Orchestrator is designed as a **Bounded Directed Acyclic Graph (DAG) Task Orchestrator**. It translates high-level multi-domain user goals into a verified dependency graph of specialist research subtasks, executes them in-process with strict concurrency and timeout controls, validates documentary evidence against underlying provenance records, and compiles a comprehensive, citation-grounded research synthesis.

```
                           +-------------------------------------------------+
                           |               User Multi-Domain Inquiry         |
                           +-------------------------------------------------+
                                                   |
                                                   v
                           +-------------------------------------------------+
                           |         Query Understanding & Decomposition     |
                           |       (Domain Detection, Entity Extraction)     |
                           +-------------------------------------------------+
                                                   |
                                                   v
                           +-------------------------------------------------+
                           |             Deterministic Task Planner          |
                           |       (DAG Generation, Cycle Check, Bounds)     |
                           +-------------------------------------------------+
                                                   |
                                                   v
                           +-------------------------------------------------+
                           |        Specialist Service Coordinator           |
                           |     (In-Process Invocations via Adapters)       |
                           +-------------------------------------------------+
                              /         |           |          \         \
                             v          v           v           v         v
                     +------------+ +--------+ +---------+ +---------+ +-------+
                     | Classifier | |  ABS   | |Classical| |Prior-Art| | Legal |
                     |   Engine   | | Engine | |Retriever| | Matcher | |  RAG  |
                     +------------+ +--------+ +---------+ +---------+ +-------+
                             \          |           |          /         /
                              v         v           v         v         v
                           +-------------------------------------------------+
                           |      Multi-Source Evidence Verification         |
                           |     (Provenance Check, Citation Validation,     |
                           |      Jurisdiction & Temporal Guarding)          |
                           +-------------------------------------------------+
                                                   |
                                                   v
                           +-------------------------------------------------+
                           |       Structured Synthesis & Aggregator         |
                           |     (13-Section Research Synthesis Report)      |
                           +-------------------------------------------------+
```

---

## 2. Existing Capability Inventory

A rigorous audit of the existing codebase confirms the following inventory of implemented, reusable specialist capabilities and explicit limitations:

| Existing Capability | Actual Implementation Class / Module | Input Model | Output Model | Reusable in Phase 6? | Actual Limitations & Boundaries |
| :--- | :--- | :--- | :--- | :---: | :--- |
| **Product Classification** | `DiagnosticDecisionTreeEngine`<br>(`backend.app.services.classification.decision_tree`) | `DiagnosticSubmissionRequest`<br>(4 question answers) | `DiagnosticResponse`<br>(Category, basis, conditions) | **Yes** (In-process direct call) | Requires structured answers to 4 questions. Cannot classify free-form text directly without parameter adaptation. |
| **Product Taxonomy** | `ProductTaxonomyService`<br>(`backend.app.services.classification.taxonomy`) | Category ID or empty | `ProductTaxonomy`<br>(6 categories) | **Yes** (In-process direct call) | Read-only static statutory taxonomy reference. |
| **ABS Statutory Pathways** | `ABSDecisionEngine`<br>(`backend.app.services.abs.decision_engine`) | `ABSAssessmentRequest`<br>(Applicant, resources, activities) | `ABSAssessmentResponse`<br>(Forms I-IV, SBB, exemptions) | **Yes** (In-process direct call) | Enforces Non-Calculation Invariant (zero monetary ABS calculations). Requires applicant nationality. |
| **Botanical Ambiguity Governance** | `BotanicalEntityGovernanceService`<br>(`backend.app.services.botanical.entity_governance`) | Sanskrit name, vernacular, or scientific binomial | `List[BotanicalEntity]`, ambiguity status | **Yes** (In-process direct call) | Cataloged entities only (`data/taxonomy/botanical_entities.json`). Never resolves multi-species plants silently. |
| **Classical Formulation Retrieval** | `ClassicalRetrievalService`<br>(`backend.app.services.classical_retrieval.classical_retrieval_service`) | `ClassicalRetrievalRequest`<br>(Formulation name, ingredients) | `ClassicalRetrievalResponse`<br>(Monographs, recipes, citations) | **Yes** (In-process direct call) | Limited to 7 verified monographs in `ayurveda_classical_formulary_corpus`. TKDL strictly excluded. |
| **Classical Formulation Comparison**| `FormulationComparator`<br>(`backend.app.services.classical_retrieval.formulation_comparator`) | `FormulationComparisonRequest`<br>(2+ formulation IDs) | `FormulationComparisonResponse`<br>(Ingredient composition diff) | **Yes** (In-process direct call) | Recipe and ingredient diffing only; strictly does not infer clinical superiority or bioequivalence. |
| **Prior-Art Evidentiary Matcher** | `PriorArtRetrievalService`<br>(`backend.app.services.prior_art.prior_art_retrieval_service`) | `PriorArtMatchRequest`<br>(Formulation composition, indications) | `PriorArtMatchResponse`<br>(5-tier overlap classification) | **Yes** (In-process direct call) | Matches against published classical monographs. Strictly does not adjudicate legal novelty under Patents Act. |
| **Statutory Legal RAG (Vector)** | `LegalRetriever`<br>(`backend.app.services.retrieval.retriever`) | `RetrievalRequest`<br>(Query, jurisdiction, top_k) | `RetrievalResponse`<br>(List of `RetrievedChunk`) | **Yes** (In-process direct call) | Semantic search over 5,946 chunks in ChromaDB. Pure vector search does not resolve relational statutory hops. |
| **Authority-Aware Reranking** | `AuthorityAwareReranker`<br>(`backend.app.services.retrieval.reranker`) | Chunks, query category, product category | Reranked `List[RetrievedChunk]` | **Yes** (In-process direct call) | In-memory scoring based on document hierarchy and category bonuses. |
| **Grounded Answer Generator** | `GroundedAnswerGenerator`<br>(`backend.app.services.generation.generator`) | Query, chunks, jurisdiction, product category | `QueryResponse`<br>(Grounded answer, citations) | **Yes** (In-process direct call) | Constrained text generation; falls back to deterministic structured summary when LLM is unconfigured. |
| **Citation Verification** | `CitationVerifier`<br>(`backend.app.services.verification.citation`) | Emitted text + retrieved chunk metadata | `CitationVerificationResult` | **Yes** (In-process direct call) | Verifies provenance identity (`document_id`, `section_ref`). Rejects fabricated citation tags. |
| **Claim-Evidence Alignment** | `ClaimAlignmentVerifier`<br>(`backend.app.services.verification.claim_alignment`) | Claims, evidence chunks | Alignment status, supported claims | **Yes** (In-process direct call) | Evaluates atomic propositions against chunk text; detects direct statutory contradictions. |
| **Safe Abstention Service** | `SafeAbstentionService`<br>(`backend.app.services.verification.abstention`) | Query, chunks, jurisdiction, claims | `AbstentionDecision` | **Yes** (In-process direct call) | Triggers safe abstention on missing jurisdiction, empty corpus match, or out-of-domain inquiries. |
| **Legal Knowledge Graph Engine** | `GraphEngine`<br>(`backend.app.services.graph.engine`) | Entity ID, traversal parameters | `TraversalResult`, nodes, edges, temporal status | **Yes** (In-process direct call) | Persistent SQLite3 embedded database. Strictly enforces bounded traversal ($\le 2$ hops). |
| **Graph Traversal Service** | `GraphTraversalService`<br>(`backend.app.services.graph.traversal`) | Node ID, relationship types, direction | 1-hop neighbors, paths | **Yes** (In-process direct call) | Traverses verified edges only. Rejects depth $> 2$ hops. |
| **Entity Linker** | `EntityLinker`<br>(`backend.app.services.hybrid.entity_linker`) | Free-text query or passage | `EntityLinkingResult`<br>(Linked, ambiguous, unresolved) | **Yes** (In-process direct call) | Links free text to canonical graph nodes using aliases and parent instrument context. Never forces ambiguous links. |
| **Hybrid Graph-RAG Retrieval** | `HybridRetriever`<br>(`backend.app.services.hybrid.hybrid_retriever`) | `HybridRetrievalRequest` | `HybridRetrievalResponse` | **Yes** (Diagnostic mode only) | Fuses vector and graph candidates with multi-factor scoring. Live production traffic remains disabled by default. |
| **External Government Portals** | **None** (Intentionally not implemented) | N/A | N/A | **NO (Unavailable)** | Scraping external portals (IPO, NBA) is intentionally not implemented to avoid brittle dependencies and bot gates. |

---

## 3. Core Component Architecture

The orchestration subsystem resides within `backend/app/services/orchestration/` and consists of six tightly integrated components:

### 3.1 Query Understanding & Intent Decomposition Engine (`QueryUnderstandingEngine`)
- **Role:** Analyzes the raw multi-domain user query to extract semantic entities, identify relevant statutory and technical domains, determine target jurisdiction, and extract implicit formulation or applicant parameters.
- **Mechanism:** Combines deterministic regex/keyword pattern extractors with the existing `EntityLinker` to resolve known legal acts, sections, and botanical entities.
- **Decomposition Logic:** Maps the detected domains into discrete workstream specifications. If the query mentions a classical formulation (e.g., "Trikatu Churna"), it schedules formulation lookup and ingredient extraction. If it mentions manufacturing or sale, it schedules product classification and patent exclusion analysis.
- **Output:** `DecomposedQuery` containing primary intent, target jurisdiction, extracted entities, detected domains, and candidate subtasks.

### 3.2 DAG Task Planner & Validator (`TaskPlanner`)
- **Role:** Transforms candidate subtasks into a formal Directed Acyclic Graph (DAG) with explicit dependency edges.
- **Planning Rules:**
  - `PRODUCT_CLASSIFICATION` executes first if product nature is uncertain, as its outcome conditions downstream ABS exemptions.
  - `CLASSICAL_FORMULARY` retrieval executes early if a formulation name is provided, as extracted ingredients feed directly into `PRIOR_ART_SIMILARITY` and `BOTANICAL_GOVERNANCE`.
  - `PATENT_ELIGIBILITY` and `BIODIVERSITY_ABS` execute in parallel once upstream classification and botanical identities are resolved.
- **Validation Guards:**
  - Enforces hard task limit ($N \le 8$).
  - Enforces dependency depth limit ($D \le 3$).
  - Executes topological sort via Kahn's algorithm; rejects circular dependencies immediately.
- **Output:** `ExecutionPlan` containing topologically ordered, typed `TaskNode` objects.

### 3.3 Specialist Service Coordinator (`SpecialistCoordinator`)
- **Role:** Manages the lifecycle of tasks within the DAG, dispatching ready tasks to specialized adapters.
- **Execution Model:** Utilizes a bounded `concurrent.futures.ThreadPoolExecutor` with `max_workers = 2`.
- **State Machine:** Governs transitions across `PENDING -> READY -> RUNNING -> COMPLETED / FAILED / SKIPPED / NEEDS_CLARIFICATION`.
- **Failure Isolation:** Each task executes inside a protective `try/except` boundary. If an individual specialist throws an unhandled exception or times out, the task transitions to `FAILED` with a logged error; downstream tasks dependent on it transition to `SKIPPED`, while independent tasks continue executing normally.

### 3.4 Specialist Adapters (`backend/app/services/orchestration/adapters/`)
To preserve clean interfaces and eliminate boilerplate, dedicated adapter classes normalize generic task context into specialist request payloads:
1. `ClassificationAdapter`: Extracts question signals from query text to invoke `DiagnosticDecisionTreeEngine.diagnose()`.
2. `ABSAdapter`: Maps applicant nationality and botanical entities to invoke `ABSDecisionEngine.assess()`.
3. `ClassicalAdapter`: Invokes `ClassicalRetrievalService.retrieve()` and `compare()`.
4. `PriorArtAdapter`: Normalizes formulation bill of materials to invoke `PriorArtRetrievalService.match_prior_art()`.
5. `LegalRAGAdapter`: Invokes `LegalRetriever.retrieve()` and `GroundedAnswerGenerator.generate()` for specific statutory provisions (e.g., Section 3(p)).
6. `GraphAdapter`: Invokes `GraphEngine.traverse()` or `get_amendments()` for relational and temporal pathway checks.

### 3.5 Multi-Source Evidence Verification Coordinator (`EvidenceVerificationCoordinator`)
- **Role:** Collects all intermediate outputs from specialist adapters and applies strict evidence hygiene.
- **Validation Pipeline:**
  1. *Provenance Verification:* Cross-checks every emitted citation against the indexed corpus or knowledge graph; invalid or ungrounded citations are stripped.
  2. *Jurisdictional Segregation:* Verifies that domestic Indian statutory citations and international treaty articles are segregated into distinct evidence containers.
  3. *Temporal State Preservation:* Validates that provisions marked `UNKNOWN` in `kg_temporal_validity` are retained as `UNKNOWN` rather than collapsed to `ACTIVE`.
  4. *Corroboration Normalization:* Ensures that multiple citations pointing to the same underlying chunk ID are merged into a single evidence card to prevent artificial consensus inflation.

### 3.6 Structured Result Aggregator & Synthesizer (`ResultSynthesizer`)
- **Role:** Compiles validated evidence and specialist findings into the final 13-section research synthesis report.
- **Synthesis Principles:**
  - Explicit transparency: Lists all completed, skipped, and failed workstreams.
  - Multi-domain cross-referencing: Connects classification status with ABS obligations (e.g., "Because your formulation is classified as a Classical Ayurvedic Medicine manufactured by an Indian citizen, Section 7 prior intimation applies rather than Section 3 prior approval, with potential exemption under Section 7(2) for cultivated raw materials.").
  - Safe abstention and non-adjudication disclosures: Injects mandatory legal, medical, and ABS non-calculation disclaimers.

---

## 4. Hardware Sizing & Memory Budget (8 GB RAM Host)

IP-SAKTI Sahayak operates on a single developer/evaluator host machine under the following hardware constraints:
- **Host OS:** Windows 10/11 x64.
- **Physical RAM:** 8 GB total.
- **Coexisting Workloads:** FastAPI backend (`uvicorn`), React/Vite development server (`node.exe`), ChromaDB persistent vector database (holding 5,946 legal chunks and 7 classical monographs), and sentence-transformers embedding model (`intfloat/multilingual-e5-small`).

### Detailed Memory Budget:

| Subsystem / Process | Baseline RAM Allocation | Phase 6 Orchestration Peak Allocation | Net Margin |
| :--- | :---: | :---: | :---: |
| Windows OS & Background Services | 2,500 MB | 2,500 MB | Neutral |
| React / Vite Development Server | 350 MB | 350 MB | Neutral |
| Python / FastAPI Base Process | 300 MB | 300 MB | Neutral |
| ChromaDB & Embeddings Model (CPU) | 1,400 MB | 1,400 MB | Neutral |
| SQLite Legal Knowledge Graph (`legal_kg.db`) | 45 MB | 65 MB (Peak traversal) | +20 MB |
| Orchestration Engine (DAG, Adapters, ThreadPool) | 0 MB | 85 MB (Peak context & threads) | +85 MB |
| Evidence & Synthesis Buffers | 0 MB | 30 MB | +30 MB |
| Free Headroom / Safety Buffer | 3,405 MB | 3,270 MB | **Comfortable** |

### Concurrency & Thread Budget:
- **Worker Concurrency:** Hard limit of **2 concurrent threads** (`max_workers = 2`).
- **Rationale:** Embedding inference and reranking are CPU-bound. Limiting orchestration concurrency to 2 prevents CPU core saturation, ensures low OS scheduling jitter, and keeps peak RSS memory strictly bounded below 200 MB for the entire orchestration layer.

---

## 5. Integration Boundaries & Isolation Guarantees

1. **Isolation from Baseline Production RAG (`/api/v1/query`):**
   - The existing synchronous `/api/v1/query` pipeline remains 100% authoritative for direct, single-turn legal inquiries.
   - The Orchestration Engine does NOT modify, wrap, or intercept `/api/v1/query`.
   - Orchestration is exposed through a completely independent API router prefix: `/api/v1/orchestrator/`.
2. **Zero Mutation of Persistent Stores:**
   - The Orchestrator operates strictly in read-only mode across both `data/graph/legal_kg.db` and `./data/chroma_db`.
   - Zero `INSERT`, `UPDATE`, or `DELETE` SQL operations are permitted.
   - Zero ChromaDB upserts or deletions are permitted.
3. **Canary & Hybrid Production Flag Preservation:**
   - Production hybrid flags remain disabled by default:
     ```python
     HYBRID_PRODUCTION_ENABLED = False
     HYBRID_CANARY_ENABLED = False
     HYBRID_CANARY_PERCENTAGE = 0
     ```
   - When the orchestrator queries statutory provisions, it invokes `LegalRetriever` in baseline vector mode or `HybridRetriever` in diagnostic evaluation mode without enabling live canary flags for end-users.

---

## 6. Architecture Decision Summary

| Aspect | Evaluated Alternative | Recommended Architecture | Reason for Recommendation |
| :--- | :--- | :--- | :--- |
| **Orchestration Pattern** | Autonomous ReAct / Agent Loop | **Bounded DAG Task Planning** | Predictable execution, zero infinite loops, fully inspectable state, strict resource bounds. |
| **Service Integration** | HTTP REST Loopbacks | **Direct In-Process Python Invocations** | Zero network/port friction, no serialization overhead, 10x faster execution, shared memory. |
| **Task Concurrency** | Asyncio Task Groups vs. Threads | **Bounded ThreadPoolExecutor (max=2)** | Existing specialist services are synchronous; thread pool cleanly manages blocking vector and SQLite operations. |
| **Evidence Validation** | LLM-based Evaluation | **Rule-Based Deterministic Provenance Matching** | Eliminates hallucinated verifications; guarantees exact match against indexed document hashes and chunk IDs. |
| **State Inspection** | Ephemeral In-Memory State | **In-Memory Registry with JSON Serialization** | Supports real-time UI polling, post-mortem debugging, and reproducible evaluation without database write overhead. |

