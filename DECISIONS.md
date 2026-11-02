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

## Technical Decisions Log Summary

All initial Phase 0 technical decisions have been resolved and accepted. No pending technical decisions remain for Phase 1.
