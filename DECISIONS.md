# IP-SAKTI Sahayak: Architecture Decision Records (ADR)

This document records key architectural and technical decisions, their context, options considered, and implications.

---

## Index of Decisions

- [ADR-001: Prioritize Citation-Grounded Linear RAG over Multi-Agent Frameworks for MVP](#adr-001-prioritize-citation-grounded-linear-rag-over-multi-agent-frameworks-for-mvp)
- [ADR-002: Strict Segregation of Indian Domestic and International Jurisdictions](#adr-002-strict-segregation-of-indian-domestic-and-international-jurisdictions)
- [ADR-003: Deterministic Safe Abstention and Evidence Scoring Over Ungrounded Generation](#adr-003-deterministic-safe-abstention-and-evidence-scoring-over-ungrounded-generation)
- [ADR-004: Structurally-Aware Chunking and Versioned Metadata Schema for Legal Documents](#adr-004-structurally-aware-chunking-and-versioned-metadata-schema-for-legal-documents)
- [ADR-005: Defer Product Formulation Classification Engine to Phase 2](#adr-005-defer-product-formulation-classification-engine-to-phase-2)
- [ADR-006: Phase 1 Architecture Resolution and Milestone Sign-Off](#adr-006-phase-1-architecture-resolution-and-milestone-sign-off)
- [ADR-007: Phase 2 Formulation Classification Milestone Sign-Off & Phase 3 Architecture](#adr-007-phase-2-formulation-classification-milestone-sign-off--phase-3-architecture)
- [ADR-008: Jurisdictional Retrieval Routing, Coordinated Comparative Mode, and Fail-Closed Boundary Guards](#adr-008-jurisdictional-retrieval-routing-coordinated-comparative-mode-and-fail-closed-boundary-guards)
- [ADR-009: International Citation Verification, Cross-Jurisdictional Claim Alignment, and Distinction from Legal Correctness](#adr-009-international-citation-verification-cross-jurisdictional-claim-alignment-and-distinction-from-legal-correctness)
- [ADR-010: Phase 3 Completion, Multi-Jurisdiction Evaluation, and Phase 4 Readiness](#adr-010-phase-3-completion-multi-jurisdiction-evaluation-and-phase-4-readiness)
- [ADR-011: Phase 4 Architecture Approval, Source Governance, and Prior-Art Boundaries](#adr-011-phase-4-architecture-approval-source-governance-and-prior-art-boundaries)
- [ADR-012: Selection of SQLite-Backed Embedded Property Graph Architecture for Local Legal Knowledge Graph](#adr-012-selection-of-sqlite-backed-embedded-property-graph-architecture-for-local-legal-knowledge-graph)
- [ADR-013: Legal Knowledge Graph Ontology, Temporal Validity Model, and Hybrid Graph-RAG Architecture](#adr-013-legal-knowledge-graph-ontology-temporal-validity-model-and-hybrid-graph-rag-architecture)
- [ADR-014: Selection of Bounded Deterministic DAG-Based Orchestration Over Autonomous Agent Frameworks for Multi-Source Ayurvedic Legal Guidance](#adr-014-selection-of-bounded-deterministic-dag-based-orchestration-over-autonomous-agent-frameworks-for-multi-source-ayurvedic-legal-guidance)
- [ADR-015: Production Hardening, SQLite-Backed Workflow Persistence & Lightweight Security Architecture](#adr-015-production-hardening-sqlite-backed-workflow-persistence--lightweight-security-architecture)

---

### ADR-001: Prioritize Citation-Grounded Linear RAG over Multi-Agent Frameworks for MVP

- **Status:** Accepted
- **Date:** 2026-10-02
- **Context:**
  The project domain (Ayurvedic IPR, ABS, regulatory compliance) requires high factual precision and zero hallucination of legal statutes. While agentic frameworks (e.g., multi-agent debate, autonomous tool execution) are popular, they introduce non-deterministic latency, debugging difficulty, prompt fragility, and risk of compounding hallucinations.
- **Decision:**
  Implement a linear, inspectable RAG pipeline for the Phase 1 MVP (Query Processing $\rightarrow$ Retrieval $\rightarrow$ Reranking $\rightarrow$ Context Construction $\rightarrow$ Generation $\rightarrow$ Citation Verification). Autonomous agentic workflows are strictly deferred to Phase 6.
- **Consequences:**
  - *Positive:* Predictable execution flow, straightforward citation tracing, lower token cost, faster debugging, and clear evaluation metrics.
  - *Negative:* Multi-step complex legal reasoning across completely disjoint registries is limited in the initial version.

---

### ADR-002: Strict Segregation of Indian Domestic and International Jurisdictions

- **Status:** Accepted
- **Date:** 2026-10-02
- **Context:**
  Indian domestic statutes (e.g., Patents Act Section 3(p), Biological Diversity Act Section 6, Drugs & Cosmetics Act Chapter IV-A) have fundamentally different legal effects, authorities, and compliance mechanisms compared to international treaties (e.g., CBD, Nagoya Protocol, TRIPS, PCT). Blending domestic compliance steps with general international obligations causes confusion for innovators.
- **Decision:**
  Enforce explicit jurisdictional isolation at the metadata and retrieval filter layer. Every document, chunk, and user query context must carry a jurisdiction tag (`INDIA` vs `INTERNATIONAL`). The system must not conflate these or pull foreign rules into an Indian compliance query unless explicitly requested in a comparative context.
- **Consequences:**
  - *Positive:* Prevents cross-jurisdiction legal errors; guarantees clarity for Indian MSMEs/startups.
  - *Negative:* Cross-border queries (e.g., exporting an Ayurvedic drug from India to the EU) require coordinated dual-retrieval handling.

---

### ADR-003: Deterministic Safe Abstention and Evidence Scoring Over Ungrounded Generation

- **Status:** Accepted
- **Date:** 2026-10-02
- **Context:**
  Standard conversational LLMs tend to generate plausible-sounding answers even when context is absent or conflicting. In legal, regulatory, and biodiversity domains, fabricated sections or rules can lead to severe non-compliance penalties for innovators.
- **Decision:**
  Implement deterministic safe abstention:
  1. If retrieved chunks fail to meet relevance thresholds, the system must refuse to answer.
  2. The system must report an evidence confidence indicator (`High`, `Medium`, `Low`).
  3. The system must state evidentiary gaps and advise consulting an authorized professional when queries fall outside the corpus or require individualized legal counsel.
- **Consequences:**
  - *Positive:* Eliminates ungrounded legal hallucinations; builds stakeholder trust; aligns with academic and regulatory standards.
  - *Negative:* May increase the abstention rate on edge-case or sparsely documented queries.

---

### ADR-004: Structurally-Aware Chunking and Versioned Metadata Schema for Legal Documents

- **Status:** Accepted
- **Date:** 2026-10-02
- **Context:**
  Naive text chunking (e.g., fixed 500-token windows with arbitrary overlap) fractures legal clauses, separates provisos from main sections, and severs statutory context from corresponding rules.
- **Decision:**
  Adopt structural legal chunking respecting hierarchical boundaries (Act $\rightarrow$ Chapter $\rightarrow$ Section $\rightarrow$ Sub-section $\rightarrow$ Proviso). Mandate an 11-field metadata schema for every chunk (`document_id`, `title`, `authority`, `jurisdiction`, `document_type`, `section_ref`, `publication_date`, `effective_date`, `version`, `source_url`, `status`, `applicable_domain`).
- **Consequences:**
  - *Positive:* Each retrieved chunk represents an intact legal unit with traceable citation metadata.
  - *Negative:* Ingestion pipeline requires customized parsing logic per document format (Acts vs. Gazettes vs. Rules).

---

### ADR-005: Defer Product Formulation Classification Engine to Phase 2

- **Status:** Accepted
- **Date:** 2026-10-02
- **Context:**
  Ayurvedic products span Classical ASU, Patent/Proprietary, Phytopharmaceutical, Ayurveda Aahar, and Cosmetics. Accurately classifying a user's formulation requires multi-turn diagnostic questions. Attempting to build this simultaneously with the initial RAG MVP risks diluting focus on core retrieval accuracy.
- **Decision:**
  Phase 1 MVP will rely on direct query context and optional user category selection. The dedicated, interactive product classification engine is scheduled for Phase 2.
- **Consequences:**
  - *Positive:* Keeps Phase 1 MVP tight, manageable, and measurable.
  - *Negative:* Users in Phase 1 must specify their product category manually if seeking category-specific regulatory advice.

---

### ADR-006: Phase 1 Architecture Resolution and Milestone Sign-Off

- **Status:** Accepted
- **Date:** 2026-11-01
- **Context:**
  With the completion of Tasks 1.0 through 1.6, all preliminary technical decisions listed during Phase 0 require formal architectural resolution. The Phase 1 MVP has undergone real-corpus indexing (5,736 chunks across 17 legal files), full unit/integration testing (43 tests passing), real-world browser query validation, and 32-query benchmark evaluation (87.5% pass rate, 100% citation provenance, 100% true positive abstention, 0% false abstention).
- **Decision:**
  Formally resolve the pending Phase 0 technical decisions as follows:
  1. **Backend Implementation Stack:** Python 3.12 with **FastAPI** and Uvicorn.
  2. **Vector Store & Indexing Engine:** Embedded **ChromaDB** with cosine similarity space, deterministic chunk IDs, and full 16-field metadata preservation.
  3. **Embedding Model Selection:** Hugging Face **`intfloat/multilingual-e5-small`** (384 dimensions) using asymmetric `query: ` and `passage: ` prefix formatting tailored for English, Hindi, and Sanskrit Ayurvedic legal terms.
  4. **Primary LLM Integration & Fallback Strategy:** Pluggable cloud LLM interface (`LLMService`) with deterministic, zero-hallucination grounded answer synthesis when API keys are unconfigured.
  5. **Frontend Web Chat Interface:** **React + Vite** with modern Vanilla CSS, responsive layout, drawer viewing of citation provenance, evidence confidence indicators (`High`, `Medium`, `Low`, `Abstain`), and mandatory non-legal-advice disclaimers.
  6. **Benchmark Failure Resolution Strategy:** The 4 benchmark edge cases (BM-06, BM-14, BM-15, BM-32) reflect natural dense embedding biases and compilation document bounds. They are documented as known limitations and deferred to Phase 2/Phase 5 (legal knowledge graph and hybrid lexical retrieval) rather than hacking fragile keyword overrides before formulation classification is introduced.
- **Consequences:**
  - *Positive:* Solid, inspectable, and reproducible foundation for Phase 2 without architectural debt or unverified dependencies.
  - *Negative:* Advanced graph linking and hybrid BM25 lexical fusion are deferred to subsequent milestones.

---

### ADR-007: Phase 2 Formulation Classification Milestone Sign-Off & Phase 3 Architecture

- **Status:** Accepted
- **Date:** 2026-11-02
- **Context:**
  Phase 2 introduced formulation-level classification and category-conditioned retrieval to contextualize legal advice across fragmented Ayurvedic product regimes (Classical ASU, Patent/Proprietary ASU, Phytopharmaceuticals, FSSAI Ayurveda Aahar, and ASU Cosmetics).
  With the completion of Tasks 2.1 through 2.4:
  1. **Task 2.1 (Taxonomy):** Grounded 5 product categories in current Indian statutes with explicit Pydantic schemas and transparent tracking of verified vs. absent/unverified legal provisions (`EvidenceStatus.SUPPORTED` vs `PARTIALLY_SUPPORTED`).
  2. **Task 2.2 (Decision Tree):** Implemented a 4-question deterministic `DiagnosticDecisionTreeEngine` with explicit contradiction handling (parenteral/injection route barred under Section 3(h) / Rule 2(eb), disease cure claims barred for food under FSSAI, cosmetic disease cure claims barred under Chapter IV-A) and ambiguous dual-pathways (Balya/Poshak ASU vs. Ayurveda Aahar food).
  3. **Task 2.3 (Category Routing):** Implemented soft category-conditioned retrieval boosts (+0.05 to +0.08) in `AuthorityAwareReranker` while preserving intent-based cross-cutting primary legal authorities (Patents Act Section 3(p), Section 25, Section 73, Biological Diversity Act Sections 3 & 6), expanded the pre-retrieval candidate window to `candidate_k = max(request.top_k * 40, 200)`, and improved the benchmark pass rate from 87.5% to 93.75%.
  4. **Task 2.4 (Workflow & Guidance Generation):** Built an end-to-end interactive frontend diagnostic wizard (`ClassificationWizard.jsx`), category-conditioned example prompts, persistent active category context bar, and applied category badges on guidance responses.
  5. **Verification & Testing:** Full test suite expanded to 91 automated tests (including 10 workflow tests in `tests/test_classification_workflow.py`), all passing. The 32-query benchmark achieved a 93.75% pass rate (30/32 passed), 81.82% Recall@1, 90.91% Recall@5, 100% citation provenance accuracy, 100% true positive abstention, and 0% false abstention error.

- **Decision:**
  1. **Formally Sign Off on Phase 2:** Formally accept and close Phase 2 as complete.
  2. **Deterministic Classification Over Generative Inferences:** Diagnostic classification logic remains strictly deterministic and rule-based within `DiagnosticDecisionTreeEngine`. The LLM is never permitted to autonomously classify or re-classify a formulation based on free text.
  3. **Non-Forcing of Ambiguous or Contradictory Diagnoses:** When answers are ambiguous, contradictory, or incomplete, `product_category` is strictly kept `None` so that no soft boosts distort retrieval, and users are presented with dual-path options or contradiction warnings.
  4. **Preservation of Mandatory Disclaimers:** All classification and guidance outputs are purely informational research aids and explicitly state that preliminary classification does not constitute statutory approval or legal advice.
  5. **Resolution Strategy for Remaining Failures (BM-06 & BM-15):** The two remaining benchmark retrieval failures (`BM-06`: Section 25 opposition grounds; `BM-15`: Rule 158B dense compilation bounds) are documented as known limitations of dense semantic retrieval over large consolidated gazette compilations; they are scheduled for resolution via hybrid lexical-dense retrieval (BM25) and legal knowledge graph linking in Phase 5.
  6. **Phase 3 Jurisdictional Isolation Architecture & Acceptance Criteria:**
     - **Strict Partitioning:** Maintain absolute jurisdictional isolation between `INDIA` domestic law and `INTERNATIONAL` frameworks (TRIPS, Nagoya Protocol, CBD, WIPO IGC, foreign botanical pathways).
     - **Tri-State Jurisdiction Switcher:** Implement an explicit UI switcher (`India`, `International`, `Comparative`).
     - **Context Boundary Guards:** Domestic Indian inquiries must never retrieve international treaties, and international patentability inquiries must never cite Indian domestic rules unless in explicit `Comparative` mode.
     - **International Corpus Curation:** Curate international treaties with cryptographic SHA-256 provenance in `data/corpus_manifest.json`.

- **Consequences:**
  - *Positive:* Predictable, reproducible formulation classification without prompt drift; transparent corpus gap tracking; strong boundary guards ready for multi-jurisdiction scaling.
  - *Negative:* Unindexed legal instruments (FSSAI 2022 gazette, modern Cosmetics Rules 2020) remain corpus gaps until dedicated gazette ingestion is performed.

---

### ADR-008: Jurisdictional Retrieval Routing, Coordinated Comparative Mode, and Fail-Closed Boundary Guards

- **Status:** Accepted
- **Date:** 2026-11-03
- **Context:**
  With the ingestion of initial authoritative international instruments (WTO TRIPS 1994, UN CBD 1992, Nagoya Protocol 2010, WIPO GRATK Treaty 2024) into the shared ChromaDB collection (5,946 total chunks: 5,736 India, 210 International) in Task 3.1, the system requires an explicit backend routing and boundary guard layer (Task 3.2).
  Indian domestic statutes (e.g. Patents Act Section 3(p), Biological Diversity Act Section 6) have fundamentally different enforcement bodies and legal effects than multilateral international instruments. Conflating domestic compliance with treaty standards or allowing evidence from one legal regime to leak into another introduces severe regulatory confusion.
- **Decision:**
  1. **Explicit Tri-State Routing Semantics (`JurisdictionMode`):**
     - Define `JurisdictionMode(str, Enum)` with `INDIA = "INDIA"`, `INTERNATIONAL = "INTERNATIONAL"`, and `COMPARATIVE = "COMPARATIVE"`.
     - Chunk metadata retains strict physical jurisdiction boundaries (`Jurisdiction.INDIA` or `Jurisdiction.INTERNATIONAL`). `COMPARATIVE` is an orchestration and dual-retrieval mode, never a physical document partition or merged corpus.
     - Requests omitting `jurisdiction` trigger safe clarification / abstention requiring the user to explicitly select a jurisdiction; the system never guesses or silently defaults to `COMPARATIVE`.
  2. **Fail-Closed Backend Boundary Guards:**
     - Implement `LegalRetriever.enforce_boundary_guard` across all retrieval and reranking paths.
     - Chunks with missing, null, unrecognized, or contrary jurisdiction metadata are rejected immediately.
     - Vector store queries apply hard metadata filters (`where={"jurisdiction": ...}`), guaranteeing that prompt text mentions (e.g. asking about TRIPS while in INDIA mode) can never breach jurisdictional isolation.
  3. **Coordinated Dual-Retrieval Architecture for `COMPARATIVE` Mode:**
     - `LegalRetriever` executes two isolated retrieval legs: Leg 1 for `INDIA` and Leg 2 for `INTERNATIONAL`.
     - Each leg retrieves candidates and runs independent reranking against its respective statutory/treaty hierarchy.
     - Candidate pools are never merged into an unlabelled ranking where domestic provisions could displace international evidence.
     - `RetrievalResponse` exposes partitioned fields (`india_chunks` and `international_chunks`) alongside the combined list.
  4. **International Authority Weighting & Category Isolation:**
     - In `AuthorityAwareReranker`:
       - Binding multilateral treaties (TRIPS, CBD, Nagoya Protocol) receive a baseline bonus (+0.05) over non-binding / diplomatic conference instruments (+0.02).
       - Direct article specificity matching (e.g. Article 27, Article 15, Article 8(j)) grants +0.08.
       - Intent alignment boosts are provided for ABS/biodiversity and patent standard/disclosure inquiries.
       - Indian product category soft boosts (`VALID_PRODUCT_CATEGORIES`) are strictly isolated to Indian chunks (`meta.jurisdiction == Jurisdiction.INDIA`) and never leak to international instruments.
  5. **Comparative Synthesis, Evidentiary Gap Reporting & Citation Provenance:**
     - In `GroundedAnswerGenerator`:
       - Structured comparative outputs delineate: "1. Indian Domestic Statutory Position", "2. International Legal Frameworks & Treaties", and "3. Comparative Observations & Jurisdictional Boundaries".
       - If one context yields 0 chunks, the response explicitly reports the evidentiary gap on that side rather than fabricating or substituting evidence.
       - If both contexts yield 0 chunks, the system safely abstains cleanly.
       - All citations in `Citation` preserve their origin `jurisdiction` and `legal_context`.
  6. **Automated Verification & Benchmark Stability:**
     - Authored 13 comprehensive automated tests in `tests/test_jurisdiction_routing.py` covering all boundary, routing, fail-closed, and comparative criteria.
     - Full automated test suite expanded to 110 tests, passing 100%.
     - Live 32-query benchmark confirmed at 93.75% pass rate (30/32 passed), 100% citation provenance, 100% true positive abstention, and 0% false abstention, with BM-06 and BM-15 remaining the only known limitations.
- **Consequences:**
  - *Positive:* Absolute jurisdictional isolation; deterministic dual-retrieval; fail-closed security against metadata corruption; full auditability for multi-jurisdiction legal analysis.
  - *Negative:* Access-restricted foreign regulatory documents (US FDA Guidance, EU Directive 2004/24/EC) remain corpus gaps until dedicated ingestion channels are unblocked.

---

### ADR-009: International Citation Verification, Cross-Jurisdictional Claim Alignment, and Distinction from Legal Correctness

- **Status:** Accepted
- **Date:** 2026-11-03
- **Context:**
  Following Task 3.2 (jurisdictional retrieval routing), Task 3.3 implements verification for international treaties (WTO TRIPS, UN CBD, Nagoya Protocol, WIPO GRATK Treaty) and comparative legal assertions.
  In legal AI systems, three distinct verification dimensions are frequently conflated:
  1. *Citation Provenance & Identity:* Confirming whether a cited document and pinpoint article/section exists in the active retrieved evidence.
  2. *Claim-Evidence Alignment:* Confirming whether an asserted proposition is semantically entailed by that retrieved text without logical or legal contradiction.
  3. *Statutory Legal Correctness:* Confirming whether a legal assertion represents valid, enforceable, and authoritative legal counsel in practice.
  Failing to explicitly partition these dimensions risks over-promising legal reliability or allowing cross-jurisdictional misattributions (e.g. claiming Indian Patents Act Section 3(p) binds foreign patent offices, or that TRIPS directly grants an Indian patent).
- **Decision:**
  1. **Structural Pinpoint & Metadata Citation Verification (`CitationVerifier`):**
     - Deconstruct citation references into structural kind (`article`, `section`, `rule`, `schedule`), primary number, and sub-pinpoint.
     - Prevent naive substring collisions (e.g., `Article 2` matching `Article 27`, or `Section 3` matching `Section 33`).
     - Validate specific paragraph/clause pinpoints (e.g., `Article 27(1)` or `Article 15.5`) against chunk metadata or textual presence within retrieved chunk content; non-existent pinpoints fail verification.
     - Verify document identity and explicit jurisdiction tags; contradictory tags (e.g. `act-patents-1970` labeled `INTERNATIONAL`) trigger `jurisdiction_mismatch` rejection.
  2. **Generalizable Cross-Jurisdiction Claim Alignment Rules (`ClaimAlignmentVerifier`):**
     - *Territoriality of Domestic Law:* Domestic Indian provisions (Patents Act Section 3(p), Biological Diversity Act Section 6) cannot govern foreign patent offices (USPTO, EPO, JPO) or foreign jurisdictions. Claims asserting foreign extraterritoriality are marked `CONTRADICTED`.
     - *Treaty Non-Self-Execution:* Multilateral treaties (TRIPS, CBD, Nagoya Protocol, WIPO) establish minimum standards for contracting states and cannot be claimed as directly granting national Indian patents or directly issuing domestic regulatory approvals. Claims violating this are marked `CONTRADICTED`.
     - *Treaty Non-Displacement:* Multilateral treaties do not automatically displace domestic ABS approval requirements under the Biological Diversity Act, 2002.
     - *Foreign Regulatory Confinement:* Foreign or regional regulatory guidance (US FDA botanical guidance, EU Directive 2004/24/EC) cannot be presented as mandatory domestic Indian law.
     - *Comparative Evidence Partitioning:* In `COMPARATIVE` mode, domestic claims are verified strictly against Indian chunks, and international claims against international chunks. Cross-regime evidence alone cannot support a claim in another legal regime.
  3. **Architectural Triad: Distinction Between Citation Verification, Claim Alignment, and Legal Correctness:**
     - *Citation Verification:* Strictly confirms metadata parity and pinpoint existence against active retrieved chunks.
     - *Claim-Evidence Alignment:* Evaluates whether propositional assertions are entailed by the text and free from explicit statutory contradictions.
     - *Legal Correctness:* Formal statutory validity requires authorized legal practitioners, gazetted statutory notifications, and judicial adjudication. IP-SAKTI Sahayak explicitly disclaims providing legal advice or guaranteed legal correctness; passing citation and alignment verification proves evidentiary provenance and textual entailment, NOT authoritative legal counsel.
  4. **Safe Abstention & Incomplete Comparative Grounding:**
     - When emitted citations fail verification or claims exhibit cross-jurisdictional contradictions, the system safely abstains cleanly.
     - In comparative mode, if evidence is available on only one side, the system preserves the supported side, explicitly reports the missing legal regime's evidentiary gap, and calibrates the evidence indicator to `Medium` or `Low`.
  5. **Automated Verification & Benchmark Stability:**
     - 13 dedicated unit/integration tests in `tests/test_international_verification.py` passing 100%.
     - Full test suite expanded to 123 tests passing 100%.
     - Live 32-query benchmark confirmed at 93.75% pass rate (30/32 passed), 100% citation provenance, 100% true positive abstention, and 0% false abstention.
- **Consequences:**
  - *Positive:* Mathematically auditable citation pinpoints; zero conflation of domestic and multilateral treaty authorities; transparent gap reporting for incomplete comparative questions.
  - *Negative:* Overbroad user prompts seeking automatic legal conclusions across jurisdictions will receive principled abstentions or partial comparative disclosures.

---

### ADR-010: Phase 3 Completion, Multi-Jurisdiction Evaluation, and Phase 4 Readiness

- **Status:** Accepted
- **Date:** 2026-11-04
- **Context:**
  Following the completion of Tasks 3.1 through 3.5, Phase 3 has expanded IP-SAKTI Sahayak from a single-jurisdiction (India) research assistant to a multi-jurisdictional system supporting `INDIA`, `INTERNATIONAL`, and `COMPARATIVE` legal research workflows.
  The primary technical and compliance challenge of Phase 3 was enabling multilateral treaties (WTO TRIPS, UN CBD, Nagoya Protocol, WIPO GRATK Treaty) and foreign regulatory frameworks to be queried independently and comparatively alongside Indian domestic law (Patents Act, Biological Diversity Act, Drugs & Cosmetics Act) without cross-jurisdictional legal contamination, without extraterritorial misattribution, without compromising safe abstention, and with complete preservation of the India MVP baseline.
  This record formally audits Phase 3 deliverables, verifies empirical evaluation evidence against repository artifacts, preserves cataloged limitations and boundaries, and establishes planning requirements for Phase 4.

- **Decision:**
  1. **Formal Sign-Off of Phase 3 Deliverables (Tasks 3.1–3.5):**
     - *Task 3.1 (International Legal Corpus Ingestion):* Ingested, verified, and structurally chunked multilateral treaties into persistent ChromaDB storage (5,946 total chunks: 5,736 India, 210 International). Verified cryptographic SHA-256 hashes and cataloged 23 documents across `INDIA` and `INTERNATIONAL` jurisdictions in `data/corpus_manifest.json`, with explicit tracking of unindexed foreign gaps (US FDA Botanical Guidance, EU Directive 2004/24/EC).
     - *Task 3.2 (Jurisdictional Retrieval Routing & Fail-Closed Boundary Guards):* Implemented tri-state routing (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`), fail-closed chunk filtering (`LegalRetriever.enforce_boundary_guard`), prompt-injection-immune vector metadata filtering (`where={"jurisdiction": ...}`), coordinated dual-retrieval for comparative queries, international treaty hierarchy reranking, and citation schema expansion with `jurisdiction` and `legal_context`.
     - *Task 3.3 (International Citation Verification & Comparative Claim Alignment):* Extended `CitationVerifier` with pinpoint validation across treaty articles and paragraphs, substring collision prevention, document identity verification, and malformed metadata rejection. Extended `ClaimAlignmentVerifier` with generalizable contradiction guards (statutory territoriality, treaty non-self-execution, foreign regulatory confinement, treaty non-displacement) and comparative evidence partitioning. Formally documented the architectural triad distinguishing citation verification (provenance), claim alignment (entailment), and legal correctness (adjudication).
     - *Task 3.4 (Multi-Jurisdiction Web UI & Switcher):* Implemented accessible tri-state jurisdiction switcher (`JurisdictionSelector.jsx`), contextual prompt suggestions (`ExamplePrompts.jsx`), per-message historical jurisdiction tracking, 3-part partitioned comparative guidance rendering (`MessageItem.jsx`) with chunk metrics and gap callouts, and multi-jurisdiction citation cards (`CitationCard.jsx`) while retaining the Phase 2 Formulation Classification wizard.
     - *Task 3.5 (Evaluation & Multi-Jurisdictional Benchmarking):* Curated 60 ground-truth benchmark queries in `data/eval/benchmark_dataset.json` (preserving original 32-query baseline in `data/eval/benchmark_dataset_india_mvp.json`). Extended `BenchmarkEvaluator` to compute Recall@1/5/10, MRR, dual-partition comparative coverage, and automated cross-jurisdiction contamination auditing. Published comprehensive evaluation report (`data/eval/EVALUATION_REPORT_PHASE3.md`) and reproducible runner (`run_benchmark.py`).

  2. **Empirical Evaluation Evidence (Verified Against System Artifacts):**
     - Total benchmark queries: 60 (45 supported, 15 abstention).
     - Overall pass rate: **95.0%** (57/60 passed).
     - India mode: **93.75%** (30/32 passed; Recall@1: 81.82%, Recall@5: 90.91%, Recall@10: 90.91%, MRR: 0.8561).
     - International mode: **100.0%** (16/16 passed; Recall@1: 92.31%, Recall@5: 100.0%, Recall@10: 100.0%, MRR: 0.9615).
     - Comparative mode: **91.67%** (11/12 passed; Recall@1: 70.0%, Recall@5: 90.0%, Recall@10: 90.0%, MRR: 0.8167, Dual-partition coverage: 90.0%).
     - Citation provenance rate: **100.0%** (60/60 queries; 0 fabricated citations or pinpoints).
     - True positive abstention rate: **100.0%** (15/15 queries correctly withheld guidance on out-of-domain topics, unindexed regimes, and cataloged corpus gaps).
     - False abstention rate: **0.0%** (0/45 supported queries improperly refused).
     - Cross-jurisdiction contamination: **0 events (0.0% rate)** across all single-jurisdiction and comparative queries.
     - India MVP baseline invariance: Exactly 0 regressions across the 32 India baseline queries; BM-06 and BM-15 confirmed as stable known bounds.
     - Automated test suite: **139 passed out of 139 tests** across 13 test suites in 64.67s.

  3. **Explicit Preservation of Known Limitations:**
     - *BM-06 (Section 25 Opposition Grounds):* Dense listing of opposition grounds in Indian Patents Act Section 25 ranks just outside top-5 in semantic vector similarity; preserved as a dense compilation retrieval boundary.
     - *BM-15 (Rule 158B Dense Compilation):* Licensing requirements under Rule 158B of Drugs Rules, 1945 embedded within monolithic schedule where generic Rule 158 chunks outrank it on dense embedding similarity; preserved as a known limitation.
     - *BM-COMP-09 (Comparative Rule 158B Retrieval):* Fails retrieval on the domestic Indian leg for the exact same underlying reason as BM-15, confirming that dense compilation retrieval boundaries behave predictably and uniformly across query framing modes.
     - *US FDA Guidance & EU Directive 2004/24/EC Access Gaps:* Blocked by upstream bot protection / WAF challenges; cataloged in manifest and verified to safely trigger principled abstention rather than synthetic substitution.
     - *Empirical Contamination Qualification:* Zero observed contamination across the 60 benchmark queries is an empirical verification on the current local index, not an absolute mathematical guarantee against underlying database failures.
     - *Citation Provenance vs. Legal Interpretation Correctness:* Citation provenance establishes text-to-chunk identity and pinpoint validity; it does NOT establish statutory validity, administrative enforceability, or legal advice correctness.
     - *Informational Disclaimer Invariant:* All system outputs remain research aids accompanied by non-legal-advice disclaimers; the system never claims statutory approval or practice authority.

  4. **Security and Jurisdiction-Isolation Considerations:**
     - Fail-closed boundary guards reject any chunk with missing, corrupt, or contrary jurisdiction metadata at both pre-reranking and post-reranking checkpoints.
     - Vector store queries apply hard metadata filters (`where={"jurisdiction": ...}`), guaranteeing immunity to prompt injection or query keyword overrides.
     - Territoriality and non-self-execution claim verification guards strictly prevent legal overreach or false extraterritorial equivalence.

  5. **Consequences & Trade-offs:**
     - *Positive:* Absolute territorial separation; auditable treaty pinpoints; transparent comparative gap disclosure; full benchmark reproducibility; complete India baseline invariance.
     - *Negative:* Access-restricted foreign regulatory documents (US FDA Guidance, EU Directive 2004/24/EC) remain corpus gaps until dedicated ingestion channels are unblocked; dense statutory compilations (BM-06, BM-15, BM-COMP-09) remain deferred to Phase 5 hybrid retrieval (BM25 + vector + graph).

  6. **Phase 4 Readiness & Boundary Conditions (Planning Only):**
     - *Proposed Phase 4 Focus:* Access & Benefit-Sharing (ABS), Traditional Knowledge assistance, Prior-Art assistance, and relevant biodiversity and traditional knowledge workflows.
     - *Strict Scoping Boundary:* No code, endpoints, database schemas, UI components, or datasets are implemented in this milestone sign-off.
     - *Pre-Conditions Required Prior to Phase 4 Coding:*
       a. *National Biodiversity Authority (NBA) Statutory Form Matrix:* Formalize selection criteria, entity classification (Section 3(2) non-Indian vs Section 7 Indian commercial entity), and Form I (biological resources research/commercial), Form II (transfer of research results), Form III (applying for IPR inside or outside India under Section 6), and Form IV (third-party transfer under Section 20).
       b. *TKDL Prior-Art Guidance Integration Boundaries:* Define exact access, citation, and non-disclosure boundaries for Traditional Knowledge Digital Library (TKDL) references and Indian Patent Office Guidelines for Examination of Patent Applications related to Traditional Knowledge, ensuring public-domain classical citations (API, AFI, Charaka, Sushruta) are cleanly distinguished from proprietary or confidential databases.
       c. *Classical Text Disclosure & Prior-Art Schema:* Define structural schemas for classical formulation disclosure checks against First Schedule texts and Section 3(p) novelty/inventive step standards.
       d. *ABS Safe Abstention Triggers:* Formalize abstention rules when state-level State Biodiversity Board (SBB) rules or specific benefit-sharing percentages are unindexed or require case-by-case NBA approval determination.

---

### ADR-011: Phase 4 Architecture Approval, Source Governance, and Prior-Art Boundaries

- **Status:** Accepted
- **Date:** 2026-11-04
- **Context:**
  Following the completion of Phase 4.0 requirements, scope definition, source governance, and architecture planning (recorded in `PHASE4_REQUIREMENTS.md`, `PHASE4_SOURCE_GOVERNANCE.md`, `PHASE4_ARCHITECTURE_PROPOSAL.md`, and `PHASE4_EVALUATION_PLAN.md`), the user has reviewed the planning deliverables and delegated technical design decisions to the assistant.
  Phase 4 expands IP-SAKTI Sahayak into three distinct technical and procedural workstreams:
  1. *Access & Benefit-Sharing (ABS) Assistance:* Guiding users through statutory approvals under the Biological Diversity Act, 2002 (as amended by Act No. 10 of 2023) and Biological Diversity Rules.
  2. *Traditional Knowledge Assistance:* Verifying and citing public classical Ayurveda literature (API, AFI, First Schedule treatises) while strictly protecting confidential and proprietary traditional knowledge.
  3. *Prior-Art Assistance:* Systematically evaluating candidate formulations against documented classical texts and Section 3(p) patent exclusions without conflating textual similarity with patent invalidity.
  This record establishes the formal architecture approval, source acquisition hierarchy, ABS procedural scope, botanical naming governance, TKDL exclusion policy, 5-tier prior-art similarity taxonomy, and evaluation regression invariants prior to commencing Task 4.1 implementation.

- **Decision:**

  1. **Architecture Decision: Hybrid Partitioned Architecture (Option C):**
     - Adopt Option C (Hybrid Partitioned Architecture) as detailed in `PHASE4_ARCHITECTURE_PROPOSAL.md`.
     - Retain shared system infrastructure (FastAPI backend, multilingual embedding models, API schemas, and test harnesses).
     - Maintain dedicated, partitioned vector evidence collections:
       a. `ayurveda_legal_corpus`: Preserved 5,946-chunk collection containing statutory enactments (Patents Act, BDA, Drugs & Cosmetics Act, Rules, Gazettes) and multilateral treaties (TRIPS, CBD, Nagoya Protocol, WIPO GRATK Treaty). All Phase 1–3 retrieval behavior, boundary guards, and benchmarks remain 100% invariant.
       b. `ayurveda_classical_formulary_corpus`: Proposed dedicated collection for verified public Ayurvedic Pharmacopoeia of India (API) and Ayurvedic Formulary of India (AFI) monographs, eligible public classical First Schedule references, and standardized botanical entity records.
     - Deploy coordinated dual-retrieval when inquiries require both statutory guidance (e.g. BDA Section 6 approval) and classical formulation prior art (API monograph status), leveraging the partitioned retrieval orchestrator proven in Comparative mode.
     - *Boundary Note:* This decision approves the architectural specification for Phase 4 planning; no vector collections or application code are created in this task.

  2. **API/AFI Source Acquisition Priority & Quality Gates:**
     - Establish a strict 6-stage source acquisition and verification hierarchy for pharmacopoeial assets:
       1. *Priority 1 (Official Machine-Readable Sources):* Locate and verify official machine-readable digital sources directly published by the responsible statutory authority (Pharmacopoeia Commission for Indian Medicine & Homoeopathy — PCIM&H, Ministry of AYUSH).
       2. *Priority 2 (Authenticity & Edition Verification):* Rigorously verify document authenticity, volume/edition numbers, official publication metadata, and completeness against the statutory Second Schedule of the Drugs & Cosmetics Act, 1940.
       3. *Priority 3 (Controlled OCR on Existing Scanned PDFs):* If official machine-readable digital copies are unavailable, utilize the existing local scanned PDFs cataloged in `data/corpus_manifest.json` (`doc-01012024_api_part_i_ii`, `doc-apipart1`, `doc-apipart2`, `doc-01012024_afi_part_i_to_iii`) under controlled, page-by-page OCR processing.
       4. *Priority 4 (Page-Level & Table-Level Quality Audits):* Enforce character-confidence thresholds and tabular alignment verification to prevent mangled recipe ingredients or transposed quantities.
       5. *Priority 5 (Human Verification of Critical Entities):* Manually cross-verify critical formulation titles, botanical binomials, Sanskrit ingredients, proportional quantities, and classical text citations against physical reference volumes.
       6. *Priority 6 (Quarantine Policy):* Reject or isolate low-confidence OCR output in a quarantine staging area; unverified OCR output shall **never** be automatically indexed into production vector collections.
     - Official sources shall **never** be replaced with unverified third-party digital transcriptions or unauthenticated web summaries.

  3. **ABS Scope & Procedural Invariants:**
     - Phase 4 ABS coverage is explicitly bounded to:
       - National Biodiversity Authority (NBA) Form I: Access to biological resources and associated traditional knowledge for research or commercial utilization (Section 19(1), Rule 14).
       - NBA Form II: Transfer of research results to foreign entities/individuals (Section 4, Rule 16).
       - NBA Form III: Application for intellectual property rights inside or outside India (Section 6(1), Rule 18).
       - NBA Form IV: Third-party transfer of accessed biological resources or knowledge (Section 20, Rule 19).
       - General Section 7 prior-intimation guidance to State Biodiversity Boards (SBBs) for Indian domestic commercial entities.
     - State-specific SBB procedural workflows and local state forms are deferred to a future development phase (Phase 5).
     - The ABS applicability engine shall evaluate applicant legal personality (Section 3(2) foreign-controlled vs. Section 7 Indian domestic entity), activity intent, biological resource provenance (wild vs. cultivated), statutory exemptions (registered AYUSH practitioners, cultivated plants, Section 40 NTAC commodities, approved collaborative research), and applicable enactment rules.
     - All statutory and procedural descriptions must be validated against current official gazette notifications (including the Biological Diversity (Amendment) Act, 2023) prior to implementation.
     - *Non-Calculation Invariant:* The system shall **NEVER** calculate, estimate, predict, or invent specific monetary benefit-sharing royalty amounts or negotiated percentage figures.

  4. **Botanical Naming Governance & Hybrid Source Hierarchy:**
     - Establish an authoritative hybrid source hierarchy for botanical and classical nomenclature:
       - *Primary Pharmacopoeial Authority:* Pharmacopoeia Commission for Indian Medicine & Homoeopathy (PCIM&H) — governing official Ayurvedic pharmacopoeial terminology, accepted formulation titles, classical indications (*Roga Rogadhikara*), and drug standards.
       - *Primary Botanical Taxonomy Authority:* Botanical Survey of India (BSI) — governing plant identity verification, accepted botanical binomials, family classifications, and botanical author citations.
       - *Secondary / Supplemental Sources:* May be consulted only when their statutory authority, institutional provenance, and suitability are formally documented and approved in source governance records.
     - Maintain partitioned, auditable data fields in botanical entity records:
       - Sanskrit / Classical Name (e.g., *Haritaki*).
       - Vernacular / Common Trade Name (e.g., *Harad*, *Black Myrobalan*).
       - Accepted Botanical Binomial (e.g., *Terminalia chebula* Retz.).
       - Recognized Botanical & Classical Synonyms.
       - Plant Part Used (e.g., *Phala* [fruit pericarp], *Twak* [bark], *Mula* [root]).
       - Source Authority & Pharmacopoeial Citation Reference.
       - Confidence & Multi-Species Ambiguity Status.
     - *Disambiguation Invariant:* The system shall **never** silently resolve ambiguous classical plant names that map to multiple distinct botanical species (e.g., *Brahmi* referring to *Bacopa monnieri* vs. *Centella asiatica*; *Shankhapushpi* referring to *Convolvulus pluricaulis* vs. *Evolvulus alsinoides*). The system must explicitly disclose the botanical divergence and prompt the user for clarification or safely abstain when evidence is insufficient.

  5. **Traditional Knowledge Protection & Strict TKDL Exclusion Policy:**
     - Reaffirm an absolute, non-negotiable TKDL exclusion policy:
       - **Zero Scraping:** The system shall never scrape or crawl public or private portals attempting to extract TKDL data.
       - **Zero Downloading & Indexing:** The system shall never download, mirror, ingest, or store confidential TKDL records.
       - **Zero Claims of Access:** The system shall never claim, imply, or simulate access to confidential TKDL databases.
     - Traditional Knowledge assistance is restricted exclusively to eligible, verified, publicly accessible classical literature (treatises listed in the First Schedule of the Drugs & Cosmetics Act, 1940, API, AFI) subject to copyright and licensing clearance.
     - Confidential, oral, or non-public community-held indigenous traditional knowledge is strictly excluded from ingestion to prevent biopiracy and unauthorized exploitation, unless lawful statutory authorization and community governance are formally established.

  6. **Prior-Art Assistance Boundaries & 5-Tier Similarity Taxonomy:**
     - Adopt the inspectable 5-tier similarity taxonomy defined in `PHASE4_REQUIREMENTS.md`:
       1. `EXACT_FORMULATION_MATCH`: Identical classical formulation name, ingredient composition, and processing method documented in official classical literature.
       2. `INGREDIENT_OVERLAP`: Formulation shares one or more active botanical/mineral ingredients with documented classical formulations, with distinct proportions, carriers (*Anupana*), or adjuncts.
       3. `SIMILAR_FORMULATION_MODALITY`: Classical herbal active components adapted to modern delivery systems (e.g., nano-emulsions, sustained-release tablets, standardized extracts).
       4. `SIMILAR_THERAPEUTIC_INDICATION`: Distinct herbal constituents targeting the same classical disease indication (*Roga Rogadhikara*).
       5. `CONTEXTUAL_PRIOR_ART_RELEVANCE`: Scientific or statutory literature discussing the known properties or synergistic efficacy of constituent herbs under Section 3(p) or Section 3(e).
     - *Evidence vs. Adjudication Principle:* Retrieved similarity constitutes factual evidence for further research, **NOT** a judicial or administrative legal determination.
     - *Non-Adjudication Invariant:* The system shall **NEVER** claim or imply that a formulation is definitively novel, non-novel, patentable, unpatentable, or granted freedom-to-operate (FTO) clearance. All outputs must display prominent informational disclaimers requiring consultation with registered patent attorneys and regulatory practitioners.

  7. **Evaluation and Regression Invariants:**
     - Preserve the 60-query Phase 3 benchmark dataset (`data/eval/benchmark_dataset.json`) and existing India baseline (`data/eval/benchmark_dataset_india_mvp.json`) without modification.
     - Maintain strict jurisdictional isolation, citation provenance verification, and safe abstention across all existing retrieval paths.
     - The primary acceptance target for Phase 4 is **zero new regressions** on all 60 existing benchmark queries.
     - All new Phase 4 benchmark test cases (30 proposed queries for ABS, TK, and Prior Art) must be constructed from verified gold statutory and pharmacopoeial evidence.
     - Incorporate dual blinded human expert review (registered Indian Patent Attorney and qualified Ayurvedic pharmacologist) on sample outputs before claiming operational readiness.

- **Consequences:**
  - *Positive:* Clear architectural blueprint; complete preservation of Phase 1–3 baselines; mathematically auditable prior-art similarity levels; absolute protection against TKDL confidentiality breaches; principled separation of evidence discovery from legal advice.
  - *Negative:* State-specific SBB procedural workflows deferred to Phase 5; unindexed pharmacopoeial volumes remain gated behind OCR and quality-assurance verification; manual review of OCR output introduces deliberate upfront labor to ensure zero erroneous formulation data enters the corpus.

---

### ADR-012: Selection of SQLite-Backed Embedded Property Graph Architecture for Local Legal Knowledge Graph

- **Status:** Accepted (Phase 5.0)
- **Date:** November 2026
- **Context:**
  Phase 5 introduces a Legal Knowledge Graph (LKG) to model hierarchical, statutory, administrative, and documentary relationships across legal enactments, subordinate rules, official notifications, governing bodies, classical treatises, and botanical entities.
  The operational environment for IP-SAKTI Sahayak imposes strict physical and platform boundaries:
  1. Development and target runtime environment: Windows 10/11 x64.
  2. Hardware constraints: Total system physical RAM is 8 GB.
  3. Concurrent workloads: FastAPI backend server, React/Vite development server, ChromaDB persistent vector database (holding 5,946 legal chunks and 7 classical formulary records), and Python test suites.
  4. Memory ceiling for knowledge graph storage and traversal operations: $\le 500$ MB RSS.
  5. Operational constraint: Daemonless, single-process, local file-based persistence without requiring background system services, Docker containers, or open network port bindings.

  We evaluated three candidate architectures:
  - **Option A (Neo4j Community Edition v5):** The industry-standard property graph with native Cypher query language. However, Neo4j requires a dedicated Java Virtual Machine (JVM) with a recommended minimum heap of 1.5–2.5 GB, runs as an independent Windows service/daemon, mandates TCP listening ports (7474/7687) creating sandbox firewall friction, and imposes severe memory contention in an 8 GB RAM developer environment.
  - **Option B (RDFLib / OWL / SPARQL Triplestore):** A pure-Python RDF library offering formal W3C ontology compliance and standard SPARQL querying. However, RDFLib operates primarily in-memory, incurring significant heap allocations and scaling latency during recursive graph traversals, while lacking robust embedded transactional disk indexing without complex third-party backends.
  - **Option C (SQLite-Backed Adjacency & Property Graph Architecture):** An embedded relational property graph utilizing Python's built-in `sqlite3` engine. Nodes, directional edges, temporal validity lifecycles, and provenance attributes are mapped to indexed relational tables (`kg_nodes`, `kg_edges`, `kg_temporal_validity`, `kg_provenance`). Multi-hop traversals ($\le 2$ hops) and path finding are executed via SQL-standard Recursive Common Table Expressions (`WITH RECURSIVE`).

- **Decision:**
  Adopt **Option C: SQLite-Backed Adjacency & Property Graph Architecture** as the primary storage engine for the IP-SAKTI Sahayak Legal Knowledge Graph (`data/graph/legal_kg.db`).
  Retain an exportable migration pathway: the engine will include automated serialization utilities to export the full graph to standard **JSON-LD** and **Neo4j Cypher scripts** (`LOAD CSV` or Cypher transaction files) should future enterprise multi-user deployment warrant migration to a distributed graph cluster.
  The knowledge graph will strictly coexist with ChromaDB without replacing or modifying existing vector collections (`ayurveda_legal_corpus` locked at 5,946 chunks and `ayurveda_classical_formulary_corpus` locked at 7 chunks).

- **Consequences:**
  - *Positive:*
    1. Zero external background daemon overhead; executes completely in-process within the FastAPI backend.
    2. Minimal memory consumption ($\sim 15$–$45$ MB RAM idle, $< 95$ MB peak), remaining well below the 500 MB budget and preserving stability on 8 GB RAM systems.
    3. Blazing traversal performance: 2-hop neighborhood expansion with temporal status filtering executes in $< 5$ ms via indexed recursive CTEs, easily surpassing the 25 ms latency budget.
    4. Full ACID compliance with Write-Ahead Logging (WAL) mode and foreign-key integrity enforcement.
    5. Clean portability and backup: the entire graph resides in a single portable file (`data/graph/legal_kg.db`), compatible with standard git tracking, testing fixtures, and local backups.
  - *Negative:*
    1. Graph query logic requires SQL CTE syntax rather than declarative Cypher; mitigated by encapsulating query patterns inside typed Python repository methods (`get_neighbors`, `traverse_k_hops`, `find_path`).
    2. Deep arbitrary-length path traversals ($> 5$ hops) are less computationally efficient than native pointer-chasing graph engines; however, legal and regulatory Graph-RAG strictly limits traversal depth to $\le 2$ hops to prevent associative semantic drift.

---

### ADR-013: Legal Knowledge Graph Ontology, Temporal Validity Model, and Hybrid Graph-RAG Architecture

- **Status:** Accepted (Phase 5.0)
- **Date:** November 2026
- **Context:**
  Navigating Indian intellectual property law, biodiversity regulations, and classical Ayurvedic knowledge requires capturing nuanced legal relationships that pure vector embeddings cannot reliably resolve:
  - Distinguishing primary parliamentary legislation from subordinate implementing rules (e.g., Section 3 of BDA 2002 vs. Rule 14 of Biological Diversity Rules, 2004).
  - Tracking amendments across time, ensuring that amending legislation (e.g., Biological Diversity (Amendment) Act, 2023) modifies statutory provisions without erasing historical wording needed for point-in-time assessments.
  - Linking classical Ayurvedic formulations (e.g., *Trikatu Churna*) to authoritative First Schedule treatises (e.g., *Sharngadhara Samhita*) and constituent botanical entities (e.g., *Piper nigrum*) without synthetic hallucinations or unauthorized ingestion of confidential TKDL data.
  - Augmenting the existing RAG pipeline so that retrieved dense chunks are systematically enriched with verified structural context.

- **Decision:**
  1. **Formal Ontology Schema (v1.0.0):**
     - Adopt the 17-node and 20-relationship strongly-typed ontology specified in `PHASE5_ONTOLOGY_DESIGN.md`.
     - Nodes: `LEGAL_INSTRUMENT`, `ACT`, `SECTION`, `SUBSECTION`, `CLAUSE`, `RULE`, `SUB_RULE`, `SCHEDULE`, `NOTIFICATION`, `GOVERNING_BODY`, `FORM`, `CLASSICAL_TEXT`, `CLASSICAL_CHAPTER`, `CLASSICAL_VERSE_OR_REFERENCE`, `FORMULATION`, `BOTANICAL_ENTITY`, `JURISDICTION`.
     - Relationships: `HAS_SECTION`, `HAS_SUBSECTION`, `HAS_CLAUSE`, `HAS_RULE`, `HAS_SUB_RULE`, `HAS_SCHEDULE`, `AMENDED_BY`, `AMENDS`, `IMPLEMENTED_BY`, `ISSUED_BY`, `GOVERNED_BY`, `ADMINISTERED_BY`, `PRESCRIBES_FORM`, `REFERENCES`, `BELONGS_TO_TEXT`, `CONTAINS_FORMULATION`, `CONTAINS_BOTANICAL_ENTITY`, `APPLIES_IN_JURISDICTION`, `EFFECTIVE_FROM`, `SUPERSEDES`.
     - All relationships must be directional, strongly typed, and categorized into *Statutory*, *Administrative*, *Documentary*, or *Contextual*.

  2. **Temporal Validity Modeling:**
     - Provisions must explicitly track their lifecycle state: `ENACTED`, `COMMENCED`, `ACTIVE`, `AMENDED`, `SUPERSEDED`, `REPEALED`, or `UNKNOWN`.
     - Distinguish publication date from commencement date: provisions whose commencement notification has not been indexed remain in `ENACTED` status.
     - Default queries evaluate current active law (`ACTIVE`, `AMENDED`). Point-in-time queries allow historical legal research by evaluating provisions applicable as of an explicit historical date (`as_of_date`).
     - A notification mentioning an Act shall not be treated as an `AMENDS` relationship unless express statutory amending language ("shall be substituted", "shall be inserted") is verified in the chunk text.

  3. **Strict Provenance & Anti-Hallucination Invariants:**
     - Every node and edge must store complete provenance metadata: `corpus_document_id`, `source_chunk_id`, `document_sha256`, `pinpoint_citation`, `extraction_method`, and `verification_status`.
     - Staging pipeline: Records must pass through `DISCOVERED -> EXTRACTED -> AUDITED -> VERIFIED` before indexing into production `data/graph/legal_kg.db`. Any record failing hash or pinpoint cross-check is routed to `QUARANTINED`.
     - Floating-point numeric confidence scores are strictly prohibited from serving as substitutes for documentary evidence.
     - TKDL data remains strictly excluded: classical formulation linkages are limited exclusively to public pharmacopoeial literature and First Schedule treatises.

  4. **Hybrid Graph-RAG Retrieval Pipeline:**
     - Vector search executes first against ChromaDB, retrieving top-$k$ ($k=5$) candidate structural chunks.
     - The Entity Linker identifies anchor canonical entities from the query and retrieved chunks.
     - Graph expansion performs constrained traversal to a maximum depth of **2 hops**, applying temporal validity and jurisdictional firewall filters.
     - Edge provenance is validated before context injection.
     - Fused context (chunk excerpts + verified relational triples) is synthesized and passed through `CitationVerifier` and `ClaimAlignmentVerifier`.
     - If a required relationship cannot be proven from indexed evidence, `SafeAbstentionService` triggers an explicit abstention response.

  5. **Historical Benchmark Invariance:**
     - The Phase 3 60-case benchmark (`data/eval/benchmark_dataset.json`, $\ge 95.0\%$ pass rate) and Phase 4 90-case master benchmark (`data/eval/benchmark_dataset_v3.json`, $\ge 96.67\%$ pass rate) remain strictly frozen and regression-tested.
     - Phase 5 adds 30 specialized graph test cases (`data/eval/graph_eval_dataset.json`) and 11 adversarial test scenarios, bringing the total evaluation corpus to 120 cases.

- **Consequences:**
  - *Positive:* Mathematically verifiable legal hierarchies; transparent parent-child statutory relationships; elimination of hallucinated subordinate rules; strict protection against applying superseded law; seamless backward compatibility with all Phase 1–4 capabilities.
  - *Negative:* High-stakes amendments require human-in-the-loop audit before promotion from staging; initial graph extraction requires rigorous deterministic parsing scripts for existing structural chunks.

---

### ADR-014: Selection of Bounded Deterministic DAG-Based Orchestration Over Autonomous Agent Frameworks for Multi-Source Ayurvedic Legal Guidance

- **Status:** Accepted (Phase 6.0)
- **Date:** November 2026
- **Context:**
  Phase 6 requires coordinating multi-domain Ayurvedic commercialization workflows across seven specialist capabilities developed in Phases 1–5 (Product Classification, ABS Pathways, Classical Formulary, Prior-Art Matching, Patent Section 3(p) Legal RAG, and Knowledge Graph Traversal).
  In legal and regulatory domains, system predictability, citation provenance, zero hallucination, and strict resource bounds are paramount.
  We evaluated three candidate orchestration architectures:
  1. **Option 1: Pure Deterministic Rule-Based Orchestration:**
     - Hardcoded decision trees and fixed subtask pipelines.
     - *Pros:* 100% deterministic, zero LLM overhead.
     - *Cons:* Extremely brittle; fails to capture nuanced natural language commercialization queries that mix legal regimes unpredictably.
  2. **Option 2: Fully Autonomous ReAct / Agentic Loop (e.g., LangGraph, AutoGen, CrewAI):**
     - LLM decides what tools to call dynamically in an iterative thought-action-observation loop.
     - *Pros:* Flexible for arbitrary queries.
     - *Cons:* Prone to infinite execution loops, compounding hallucinations, non-deterministic latency ($> 45$ s), heavy external dependencies, unpredictable memory consumption threatening an 8 GB RAM host, and severe difficulty in mathematical verification of legal provenance.
  3. **Option 3: Bounded Deterministic DAG-Based Task Planning with Intent Decomposition:**
     - Natural language query understanding maps user goals to typed subtasks.
     - Deterministic DAG planner constructs an inspectable dependency graph using Kahn's algorithm with strict bounds ($N \le 8$ tasks, $D \le 3$ depth, 1 planning step).
     - Execution is coordinated in-process via `ThreadPoolExecutor(max_workers=2)` with independent circuit breakers, cooperative cancellation ($\le 500$ ms), and strict timeouts ($5$ s per task, $20$ s workflow).
     - Multi-source evidence verification coordinator validates all chunk IDs and hashes against the local corpus before structured synthesis into a 13-section report.

- **Decision:**
  Adopt **Option 3: Bounded Deterministic DAG-Based Task Planning with Intent Decomposition**.
  Reject open-ended autonomous agent frameworks (LangGraph, CrewAI, AutoGen) and reject live web-browsing agents.
  Execute all specialist invocations in-process via direct Python method calls rather than REST HTTP loopbacks.
  Maintain absolute segregation of `/api/v1/query` (which remains untouched for linear single-turn queries) from `/api/v1/orchestrator/`.

- **Consequences:**
  - *Positive:*
    1. Complete auditability and reproducibility: the entire DAG is inspectable before and during execution.
    2. Guaranteed termination: Kahn's cycle checks and depth guards eliminate infinite loops.
    3. Strict resource containment: peak orchestration RAM is bounded to $< 100$ MB, keeping total system usage well within an 8 GB RAM budget.
    4. Fast, dependable execution: multi-domain workflows complete in $< 15$ seconds.
    5. Zero degradation of existing Phase 1–5 capabilities or historical benchmark scores.
  - *Negative:*
    1. Complex queries combining completely novel, unmodeled regulatory domains require adding a dedicated typed adapter rather than relying on emergent tool use.

---

### ADR-015: Production Hardening, SQLite-Backed Workflow Persistence & Lightweight Security Architecture

- **Status:** Accepted (Phase 8.0)
- **Date:** November 2026
- **Context:**
  Following the successful completion of Phase 6, IP-SAKTI Sahayak possesses a validated, deterministic DAG multi-source research engine. However, the system currently functions as an in-memory evaluation prototype:
  1. *State Ephemerality:* All workflow records, execution logs, and Server-Sent Events (SSE) live solely in Python RAM (`WorkflowStateRegistry._cache = OrderedDict()`). Terminating or restarting the backend process destroys 100% of workflow history, breaking client session recovery (`localStorage`) and returning HTTP 404.
  2. *Security Deficits:* Endpoints (`/api/v1/orchestrator/*`, `/api/v1/query`) lack authentication, user identity, and tenant isolation. Any client can inspect, stream, or cancel another user's research workflow by guessing or sniffing `workflow_id`.
  3. *CORS & Header Exposure:* `CORSMiddleware` is configured insecurely with `allow_origins=["*"]` and `allow_credentials=True`. Standard defensive headers (CSP, HSTS, X-Frame-Options) and request payload limits are missing.
  4. *Cold-Start Latency:* The SentenceTransformer embedding model (`intfloat/multilingual-e5-small`) loads lazily on the first query, inflicting a 17–21 second latency spike.
  5. *Resource Constraints:* The system is targeted for local or on-premises deployment on a standard 8 GB RAM laptop or edge workstation. Introducing heavy external daemons (PostgreSQL, Redis, Celery, RabbitMQ, Kafka) would consume 2.5–3.5 GB of RAM, causing memory pressure, swapping, and deployment complexity.

  We evaluated three candidate production hardening architectures:
  1. **Option 1: Enterprise Microservices Stack (PostgreSQL + Redis + Celery + OAuth2 Proxy):**
     - External PostgreSQL for workflow persistence, Redis for caching/events, and Celery for background workers.
     - *Pros:* High distributed scale; familiar enterprise pattern.
     - *Cons:* Violates the 8 GB RAM budget; requires managing 4 additional daemon processes; excessive operational overhead for single-node legal research.
  2. **Option 2: Process-Supervised In-Memory Ephemeral Architecture:**
     - Maintain in-memory state; use systemd or supervisord for auto-restart.
     - *Pros:* Zero code changes to state stores.
     - *Cons:* Complete state loss on restarts remains unsolved; breaks frontend session recovery; leaves multi-tenant security vulnerabilities unmitigated.
  3. **Option 3: Zero-Daemon Embedded SQLite WAL Persistence + Lightweight Security Middleware + Lifespan Pre-Warming:**
     - Implement embedded SQLite persistence (`data/orchestrator_state.db`) configured in Write-Ahead Logging (`WAL`) mode with `busy_timeout=5000` ms for workflow state, task logs, durable SSE event replay, and scoped idempotency.
     - Implement pluggable, stateless Bearer Token / API Key authentication with strict workflow ownership validation (`workflow.user_id == current_user.id`; returns HTTP 403 on unauthorized access).
     - Implement custom ASGI security middleware: strict CORS origin whitelisting, defensive HTTP headers (CSP, HSTS, X-Frame-Options, X-Content-Type-Options), 64 KB request payload capping, and sliding-window rate limiting.
     - Pre-warm the SentenceTransformer model during FastAPI `lifespan` startup, completely eliminating the 17–21s cold start.
     - Implement graceful shutdown with cooperative cancellation signal propagation and bounded worker thread draining (5.0s timeout).

- **Decision:**
  Adopt **Option 3: Zero-Daemon Embedded SQLite WAL Persistence + Lightweight Security Middleware + Lifespan Pre-Warming**.
  Reject external daemon databases and message brokers (PostgreSQL, Redis, Celery, Kafka).
  Maintain the embedded, lightweight architecture ensuring total backend RSS remains strictly $< 1.5$ GB.

- **Consequences:**
  - *Positive:*
    1. Zero external infrastructure dependencies; completely self-contained deployment.
    2. Durable state persistence: workflows, tasks, reports, and SSE event journals survive process restarts.
    3. Seamless frontend session recovery without HTTP 404 errors.
    4. Multi-tenant security: strict isolation of workflows and scoped idempotency keys per user.
    5. Elimination of cold-start latency: first query latency drops from 21s to $< 250$ ms.
    6. Guaranteed containment within an 8 GB RAM laptop envelope with $> 2.8$ GB remaining OS headroom.
    7. 100% preservation of all existing Phase 1–6 capabilities, schemas, and historical data invariants.
  - *Negative:*
    1. SQLite WAL mode supports high concurrent read throughput, but concurrent write throughput is serialized by SQLite's database lock (sufficient for up to 5 concurrent active workflows and 50 req/min).

---

## Technical Decisions Log Summary

All Phase 0 through Phase 8.0 architecture and production hardening decisions have been resolved and accepted (ADRs 001–015). Phase 8 Production Readiness Baseline, Security Architecture, Threat Model, and Implementation Roadmap are formally approved. Implementation work begins with Task 8.1 upon authorization.

