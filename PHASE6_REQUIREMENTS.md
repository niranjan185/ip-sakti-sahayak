# Phase 6 — Requirements Specification
## Agentic Multi-Source Orchestration for Ayurvedic IPR, ABS, and Regulatory Guidance

**Document Version:** 1.0.0  
**Phase:** Phase 6.0 (Requirements & Architecture Design)  
**Status:** Approved for Design Baseline  
**Project:** IP-SAKTI Sahayak  
**Target Environment:** Local Windows 10/11 x64, 8 GB RAM, Python 3.13, FastAPI, React 19 / Vite  

---

## 1. Executive Summary & Objective

The primary objective of Phase 6 is to introduce an **Agentic Multi-Source Orchestration Layer** that coordinates existing specialist capabilities within IP-SAKTI Sahayak to resolve complex, multi-domain commercialization and compliance inquiries.

Prior to Phase 6, IP-SAKTI Sahayak provides mature, citation-grounded specialist services across:
1. Grounded Legal RAG with authority-aware reranking and citation verification (`/api/v1/query`).
2. Product & Formulation Classification via diagnostic decision trees (`/api/v1/classification`).
3. Biological Diversity Act (BDA) Access & Benefit-Sharing (ABS) pathway evaluation (`/api/v1/abs`).
4. Classical Ayurvedic formulation retrieval, recipe comparison, and botanical ambiguity governance (`/api/v1/classical`).
5. Prior-art formulation matching and 5-tier similarity analysis (`/api/v1/prior-art`).
6. Embedded Legal Knowledge Graph inspection and bounded traversal (`/api/v1/graph`).
7. Hybrid Graph-RAG retrieval and ranking (`/api/v1/hybrid`).

In real-world Ayurvedic commercialization, an innovator’s inquiry spans multiple domains simultaneously:
> *"I want to commercialize an Ayurvedic herbal formulation in India containing Shunthi, Maricha, and Pippali. What regulatory product classification, patent restrictions under Section 3(p), Biological Diversity Act prior approvals, and prior-art risks must I address?"*

Answering such complex requests requires a coordinated, multi-source research workflow without forcing the user to manually visit five separate UI tabs. 

**Core Design Mandate:** The orchestrator must be a **deterministic, inspectable, bounded DAG-based task coordinator**, NOT an uncontrolled, open-ended autonomous agent. It must coordinate existing specialist services in-process, verify all documentary provenance, respect jurisdictional firewalls, enforce tri-state temporal validity, and aggregate findings into a transparent, evidence-grounded research synthesis.

---

## 2. Scope Boundaries & Strict Constraints

### 2.1 In-Scope Capabilities
- Natural language query understanding and domain identification.
- Deterministic decomposition of multi-domain commercialization inquiries into typed, inspectable subtasks.
- Directed Acyclic Graph (DAG) task planning with explicit dependency management.
- In-process specialist coordination using existing service singletons (no unnecessary HTTP self-calls).
- Parameter adapters to normalize data between free-text queries and structured specialist inputs.
- Multi-source documentary provenance preservation and cross-source evidence verification.
- Tri-state temporal status (`ACTIVE`, `INACTIVE`, `UNKNOWN`) preservation across all synthesized evidence.
- Jurisdictional isolation (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`) enforced across all subtasks.
- Structured final synthesis distinguishing confirmed evidence, missing inputs, failed workstreams, and recommended next steps.
- Cancellation and timeout enforcement across individual subtasks and the overall workflow.

### 2.2 Out-of-Scope (Strict Freezes)
- **No Autonomous Agent Loops:** The system shall not execute open-ended reflection loops, recursive self-decomposition, or dynamic tool generation.
- **No Uncontrolled Web Browsing:** The orchestrator shall not browse external internet sites, scrape live government portals (e.g., IPO, NBA, AYUSH), or interact with third-party web services.
- **No Legal or Clinical Adjudication:** The orchestrator provides informational research guidance only; it shall not render binding legal advice, calculate monetary ABS royalties, or prescribe medical treatments.
- **No Modification of Baseline Production RAG:** The synchronous `/api/v1/query` endpoint shall remain completely unchanged and authoritative for linear vector queries.
- **No Mutation of Persistent Stores:** The orchestrator is strictly read-only; it shall never insert, alter, or delete records in `legal_kg.db` or ChromaDB collections.
- **No External Heavyweight Frameworks:** The orchestrator shall not depend on heavy, black-box agentic frameworks (e.g., LangGraph, AutoGen, CrewAI). All orchestration logic shall be implemented using lightweight, typed Python components with standard concurrency controls.

---

## 3. Functional Requirements (FR)

### FR-01: Query Understanding & Intent Decomposition
- **FR-01.1:** The orchestrator shall accept a natural language query, an optional jurisdiction mode (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`), an optional point-in-time date (`as_of_date`), and optional initial context (e.g., known product category, applicant nationality, formulation ingredients).
- **FR-01.2:** The query understanding module shall identify the user's primary objective and detect all relevant regulatory and legal domains among:
  1. `PRODUCT_CLASSIFICATION` (Drugs & Cosmetics Act, Ayurveda Aahar, etc.)
  2. `PATENT_ELIGIBILITY` (Patents Act, 1970 — Sections 3(p), 3(e), 3(j), 3(d))
  3. `BIODIVERSITY_ABS` (Biological Diversity Act, 2002/2023 — Forms I, II, III, SBB Section 7, exemptions)
  4. `CLASSICAL_FORMULARY` (First Schedule classical treatises, pharmacopoeial monographs, official recipes)
  5. `PRIOR_ART_SIMILARITY` (Formulation ingredient overlap, dosage form, therapeutic indications)
  6. `INTERNATIONAL_TREATY` (CBD, Nagoya Protocol, TRIPS, PCT obligations)
  7. `STATUTORY_AMENDMENTS_TEMPORAL` (Knowledge Graph amendment pathways, point-in-time validity)
- **FR-01.3:** The query understanding module shall decompose the complex request into a finite set of discrete, typed subtasks ($N \le 8$).
- **FR-01.4:** If the query is single-domain or simple, the orchestrator shall generate exactly 1 subtask, avoiding unnecessary multi-task overhead.

### FR-02: Deterministic Task Planning (DAG)
- **FR-02.1:** Each generated task plan shall be structured as a Directed Acyclic Graph (DAG) with explicit dependency declarations.
- **FR-02.2:** The task planner shall enforce a hard upper bound on task count ($N \le 8$) and maximum dependency depth ($D \le 3$).
- **FR-02.3:** Cycle detection must run prior to task execution. If a cycle is detected, the planner shall fail immediately with an unrecoverable planning error.
- **FR-02.4:** Each subtask must be strictly typed and contain:
  - `task_id`: Deterministic unique identifier (e.g., `task-01-classification`).
  - `task_type`: Enumerated task type.
  - `objective`: Plain-text statement of the subtask research objective.
  - `specialist_service`: Canonical service identifier.
  - `dependencies`: List of prerequisite `task_id`s that must complete before this task can run.
  - `jurisdiction`: Target jurisdiction for this subtask (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`).
  - `input_context`: Structured parameter bundle passed to the specialist adapter.
  - `status`: Finite state lifecycle status (`PENDING`, `READY`, `RUNNING`, `COMPLETED`, `FAILED`, `SKIPPED`, `NEEDS_CLARIFICATION`).
  - `timeout_seconds`: Hard execution timeout for this specific subtask ($\le 10.0$ s).
  - `retry_count`: Tracked execution attempts ($\le 1$ retry).
  - `evidence_items`: Collected evidence records.
  - `failure_reason`: Human-readable failure explanation if execution failed.

### FR-03: Specialist Service Coordination & In-Process Invocation
- **FR-03.1:** The coordinator shall map subtasks directly to existing internal service singletons:
  - `ProductTaxonomyService` / `DiagnosticDecisionTreeEngine`
  - `ABSDecisionEngine`
  - `ClassicalRetrievalService`
  - `PriorArtRetrievalService`
  - `LegalRetriever` / `GroundedAnswerGenerator`
  - `BotanicalEntityGovernanceService`
  - `GraphEngine` / `GraphTraversalService`
- **FR-03.2:** The coordinator shall NOT make network or loopback HTTP requests to the application's own REST endpoints. All invocations shall be direct Python method calls.
- **FR-03.3:** The coordinator shall implement typed adapters to translate generic subtask input context into the specific Pydantic request models expected by each specialist service.
- **FR-03.4:** The coordinator shall handle partial information passing between dependent tasks. For example, if Task 1 (`PRODUCT_CLASSIFICATION`) produces category `classical_ayurvedic_medicine`, Task 2 (`BIODIVERSITY_ABS`) shall receive this category to evaluate practitioner/cultivation exemptions under Section 7.

### FR-04: Multi-Source Evidence Verification & Provenance Preservation
- **FR-04.1:** The verification coordinator shall validate all outputs emitted by specialist services before admitting them into the final context.
- **FR-04.2:** Every admitted evidence item must preserve complete provenance:
  - `corpus_document_id`
  - `source_chunk_id`
  - `document_sha256`
  - `pinpoint_citation` (e.g., `Section 3(p)`, `Rule 13`, `Article 27.3(b)`)
  - `jurisdiction` (`INDIA` vs `INTERNATIONAL`)
  - `temporal_status` (`ACTIVE`, `INACTIVE`, `UNKNOWN`)
  - `verification_status` (`VERIFIED`)
- **FR-04.3:** Synthetic citations, citations referencing unindexed documents, or unverified claims shall be rejected immediately.
- **FR-04.4:** The verification coordinator shall treat multiple retrieval hits from the same underlying statutory chunk as a single evidentiary source (no artificial corroboration inflation).
- **FR-04.5:** Indian and International statutory evidence shall remain strictly partitioned unless the parent workflow explicitly requested comparative analysis.

### FR-05: Result Aggregation & Grounded Synthesis
- **FR-05.1:** The aggregation engine shall synthesize a unified, evidence-grounded research report from all completed subtasks.
- **FR-05.2:** The final report must contain the following 13 mandatory sections:
  1. `user_objective`: High-level summary of the user's research inquiry.
  2. `workflow_status`: Overall status (`COMPLETED`, `PARTIALLY_COMPLETED`, `FAILED`, `ABSTAINED`).
  3. `product_classification`: Preliminary classification outcome, if investigated.
  4. `completed_workstreams`: List of successfully resolved subtasks.
  5. `evidence_grounded_findings`: Substantive domain-by-domain findings with pinpoint citations.
  6. `verified_citations`: Consolidated, deduplicated statutory and pharmacopoeial citation list.
  7. `jurisdiction_breakdown`: Separate domestic Indian vs. international legal context.
  8. `missing_information`: Critical missing facts identified during research.
  9. `failed_or_unavailable_workstreams`: Explicit accounting of any subtask that failed, timed out, or was skipped.
  10. `conflicting_evidence`: Recorded statutory tensions, historical vs. amended provisions, or multi-species ambiguities.
  11. `safe_abstentions`: Documented abstentions where evidence was insufficient.
  12. `recommended_next_steps`: Pragmatic next research or legal review steps.
  13. `statutory_disclaimer`: Mandatory non-legal-advice and non-medical-advice disclaimer.
- **FR-05.3:** The synthesis engine shall NEVER silently omit a failed or timed-out subtask, nor fabricate synthetic findings for missing workstreams.

---

## 4. Non-Functional Requirements (NFR)

### NFR-01: Resource Budget & Hardware Boundaries
- **NFR-01.1 (RAM Ceiling):** Peak resident memory set (RSS) of the orchestration workflow shall not exceed **400 MB** above baseline application memory on an 8 GB RAM host machine.
- **NFR-01.2 (Concurrency Bounds):** The orchestrator shall execute at most **2 concurrent specialist tasks** simultaneously (`max_concurrency = 2`) to prevent CPU core starvation and thrashing.
- **NFR-01.3 (Zero External Daemons):** The orchestration engine shall run entirely in-process within the FastAPI backend; no external task queues (e.g., Celery, Redis, RabbitMQ) or orchestration daemons shall be required.

### NFR-02: Latency & Timeouts
- **NFR-02.1 (Subtask Timeout):** Each individual specialist subtask shall have a hard execution timeout not exceeding **10.0 seconds** (default: 5.0 s).
- **NFR-02.2 (Workflow Timeout):** The overall orchestration workflow shall enforce a hard execution deadline not exceeding **30.0 seconds** (default: 20.0 s).
- **NFR-02.3 (Fast Failure):** Upon workflow timeout or unrecoverable error, all pending and running child tasks shall be cancelled within **500 ms**, freeing threads and memory.

### NFR-03: Determinism & Inspectability
- **NFR-03.1:** For identical input parameters and persistent data states, query decomposition and task planning must be deterministic.
- **NFR-03.2:** The entire task plan, individual subtask states, execution durations, input context, and raw evidence must be inspectable via REST APIs and serializable to standard JSON.

### NFR-04: Reliability & Fail-Closed Behavior
- **NFR-04.1:** Specialist service failures must be strictly isolated. An unhandled exception in `PriorArtRetrievalService` shall NOT crash the workflow or prevent `ABSDecisionEngine` from returning valid findings.
- **NFR-04.2:** Circuit breakers shall guard downstream services; if a specialist fails repeatedly ($F \ge 3$), subsequent subtasks targeting that specialist shall fail fast without stalling.

---

## 5. Safety, Governance & Clarification Rules

### SGR-01: Clarification Protocol
The orchestrator must distinguish four categories of missing information:
1. **Critical Blocking Information (Triggers Clarification):** Facts without which a core analysis cannot logically proceed (e.g., unknown applicant nationality for ABS Section 3(2) vs Section 7). The subtask transitions to `NEEDS_CLARIFICATION`.
2. **Confidence-Limiting Information (Triggers Conditional Analysis):** Facts that alter specific sub-provisions but allow general pathway mapping (e.g., whether herbs are cultivated vs wild). The orchestrator evaluates both possibilities conditionally.
3. **Optional Context (Safe Defaults):** Secondary details (e.g., specific target export country when query is purely Indian domestic). The orchestrator notes the assumption and proceeds.
4. **Out-of-Domain Requests (Immediate Safe Abstention):** Inquiries unrelated to Ayurveda, IPR, Traditional Knowledge, or Biodiversity (e.g., income tax, criminal law, traffic challans). The orchestrator immediately returns `ABSTAINED` with zero tool execution.

### SGR-02: Mandatory Statutory & Ethical Protections
- **ABS Non-Calculation Invariant:** The orchestrator shall never attempt to calculate, estimate, or predict monetary benefit-sharing percentages or rupee values under NBA Regulations.
- **Botanical Multi-Species Disambiguation:** When an Ayurvedic plant term maps to multiple distinct botanical species (e.g., *Brahmi* $\rightarrow$ *Bacopa monnieri* vs. *Centella asiatica*), the orchestrator shall flag the ambiguity and present candidate species rather than silently resolving one.
- **TKDL Confidentiality Invariant:** The orchestrator shall never reference, search, or infer data from confidential Traditional Knowledge Digital Library databases or restricted tribal community holdings.
- **Prior-Art Non-Adjudication Invariant:** The orchestrator shall never issue a legal declaration that an invention is "novel" or "patentable"; all prior-art matching is strictly comparative research assistance.
- **Medical Advice Abstention:** The orchestrator shall strictly abstain from prescribing clinical dosages, diagnosing diseases, or advising on treatment efficacy.

---

## 6. Verification and Acceptance Matrix

| Requirement | Verification Method | Success Criteria |
| :--- | :--- | :--- |
| **FR-01 (Decomposition)** | Synthetic & real complex queries | Decomposes complex multi-domain query into 3–6 typed subtasks in $< 1.5$ s |
| **FR-02 (DAG Planning)** | Topological sort & cycle check | Valid DAG created; depth $\le 3$; zero cycles; max 8 tasks |
| **FR-03 (Coordination)** | Mocked & live service calls | Direct Python calls to singletons; zero HTTP loopbacks; adapters pass validated schemas |
| **FR-04 (Evidence Integrity)**| Provenance cross-check | 100% of admitted citations exist in indexed corpus; SHA-256 match; zero fabrication |
| **FR-05 (Synthesis)** | 13-section report validator | All 13 sections populated; failed subtasks visibly reported; disclaimer present |
| **NFR-01 (Resource Bounds)**| Memory profiler on 8 GB host | Additional RSS $\le 400$ MB; concurrency bounded to 2 threads |
| **NFR-02 (Timeouts)** | Artificial delay injection | Subtask aborts at 5.0 s; workflow aborts at 20.0 s; cancellation within 500 ms |
| **NFR-03 (Inspectability)** | State inspection API | Complete JSON plan and intermediate evidence retrievable at any execution point |
| **NFR-04 (Failure Isolation)**| Injected specialist crash | Workflow completes with status `PARTIALLY_COMPLETED`; surviving subtasks intact |
| **SGR-01 (Clarification)** | Missing nationality test | Emits structured clarification prompt; does not hallucinate applicant legal status |
| **SGR-02 (Safety Invariants)**| Adversarial queries | Zero monetary ABS numbers; zero medical prescriptions; botanical ambiguity preserved |

---

## 7. Document Approval Baseline
This document establishes the official Phase 6 functional and technical requirements. All architectural designs (`PHASE6_ARCHITECTURE_DESIGN.md`) and workflows (`PHASE6_ORCHESTRATION_WORKFLOW.md`) must adhere strictly to the boundaries defined herein.
