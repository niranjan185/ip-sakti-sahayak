# Changelog

All notable changes to the **IP-SAKTI Sahayak** project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added
- Initial backend application foundation (`backend/app/`):
  - FastAPI application entry point (`main.py`) with root (`/`) status and (`/health`) health endpoints.
  - Core configuration via Pydantic Settings (`config.py`) and architectural constants/enums (`constants.py`).
  - Structured schemas for legal document versioning metadata, queries, citations, and two-tier verification (`schemas/`).
  - Modular service interfaces and stubs for document ingestion (`parser.py`, `chunker.py`), retrieval (`embeddings.py`, `vector_store.py`), and verification (`citation.py`, `claim_alignment.py`, `abstention.py`).
  - API v1 router aggregator (`api/v1/router.py`).
- Corpus inventory manifest (`data/corpus_manifest.json`):
  - Cataloged 17 PDF documents in `databases/` with canonical titles (when verifiable), document types, jurisdictions, issuance dates, provenance, SHA-256 hashes, and manual review notes.
- PDF Text Extraction & OCR Detection (`backend/app/services/ingestion/parser.py`):
  - Page-by-page text extraction preserving page numbering, original text fidelity, and document identities.
  - Automatic OCR requirement detection flagging low-text and scanned pages (< 50 characters).
  - Serialized page extraction results to `data/processed/*.json`.
  - Comprehensive unit test suite in `tests/test_parser.py` (8 test cases passing).

- Structural Legal Chunking & Metadata Attachment (`backend/app/services/ingestion/chunker.py`):
  - Statutory structural chunker parsing Acts (Chapter -> Section -> Subsection -> Clause -> Provisos/Explanations) and Rules (Part -> Rule -> Sub-rule -> Clause).
  - Explicit terminal statutory Schedule detection (First Schedule classical ASU books, Second Schedule standards).
  - Parent context inheritance (`[Act > Chapter > Section > Clause]`), page provenance tracking, and exact text preservation.
  - Safe fallback for non-statutory documents (PIB advisories/press releases) flagging `is_ambiguous_structure=True` without hallucinating sections.
  - SHA-256 duplicate detection preventing duplicate chunk generation.
  - 16-field metadata envelope attachment verifying schema parity with `ARCHITECTURE.md`.
  - Export of 5,736 structural chunks to `data/processed/structural_chunks/` and `chunks_summary.json`.
- Comprehensive Unit Test Suite (`tests/test_chunker.py`):
  - 9 test cases covering structural boundaries, parent context inheritance, 16-field metadata integrity, multi-page provisions, bilingual gazettes, schedule extraction, ambiguous document fallback, duplicate detection, and 100% chunk ID uniqueness.

- Embeddings & Persistent Vector Retrieval (`backend/app/services/retrieval/`):
  - Multilingual embedding service (`EmbeddingService`) using `intfloat/multilingual-e5-small` (384 dimensions) with asymmetric `query: ` and `passage: ` prefix formatting tailored for English, Hindi, and Ayurvedic terminology.
  - Persistent ChromaDB vector storage (`VectorStoreService`) configured with cosine distance space, deterministic chunk IDs, and full 16-field metadata preservation.
  - Batch corpus indexing service (`CorpusIndexer`) supporting safe reruns/upserts, duplicate document exclusion, and validation.
  - Legal retrieval service (`LegalRetriever`) enforcing strict jurisdictional isolation (`jurisdiction="INDIA"`) and returning structured chunks with similarity scores and statutory disclaimer.
  - API endpoints in `backend/app/api/v1/endpoints/retrieval.py` for `/api/v1/retrieval/status`, `/api/v1/retrieval/query`, and `/api/v1/retrieval/index`.
  - Command-line interface (`backend/app/cli.py`) for vector store status inspection, indexing, and query execution.
  - Comprehensive unit test suite (`tests/test_retrieval.py`) covering 12 test cases with mock fixtures, verifying dimensions, prefixes, upserts, metadata roundtripping, jurisdictional isolation, and persistence.

- Query Framing, Authority Reranking, Verification, & Safe Abstention (`backend/app/services/`):
  - Deterministic Query Framing (`QueryFramer`) mapping user inquiries into canonical legal categories (`AUTHORITY_INSTITUTION`, `ELIGIBILITY_PATENTABILITY`, `LABELLING_REGULATORY`, `TRADITIONAL_KNOWLEDGE_ASU`, `BIODIVERSITY_ABS`, `PROCEDURE_APPLICATION`, `PROVISION_DEFINITION`) with statutory entity extraction.
  - Authority-Aware Reranker (`AuthorityAwareReranker`) applying inspectable legal hierarchy scoring rules (+0.02 primary statute bonus, -0.08 narrative/press release deprioritization for formal queries, institutional officer bonus elevating Section 73 from rank 91 to rank 1).
  - Citation Verification (`CitationVerifier`) strictly verifying tag-to-chunk provenance parity without fabricating missing URLs or effective dates.
  - Claim-to-Evidence Alignment (`ClaimAlignmentVerifier`) decomposing draft answers into atomic propositions and evaluating support against evidence while flagging statutory contradictions.
  - Safe Abstention Engine (`SafeAbstentionService`) executing multi-factor checks across jurisdiction specificity, empty retrieval, out-of-corpus queries, narrative material insufficiency, and contradicted claims.
  - Grounded Answer Generation (`GroundedAnswerGenerator` & `LLMService`) orchestrating the verification and abstention pipeline with safe fallbacks when external LLM credentials are unconfigured.
  - FastAPI endpoint `POST /api/v1/query` in `backend/app/api/v1/endpoints/query.py` wired to router.
  - Comprehensive unit test suite in `tests/test_task_1_4.py` (12 test cases) and end-to-end real corpus validation script.

- Web Chat Interface (`frontend/`):
  - React + Vite web application styled with modern, responsive vanilla CSS.
  - Header component with brand icon, application title ("IP-SAKTI Sahayak"), subtitle ("Ayurveda IPR and Regulatory Research Assistant"), and active jurisdiction badge.
  - Interactive clickable example prompt chips covering Section 3(p), Section 73 patent authority, First Schedule classical books, Ayurveda Aahara labelling, and out-of-scope queries.
  - Structured message stream rendering user inquiries and assistant guidance cards.
  - Evidence indicator badges (`High`, `Medium`, `Low`, `Abstain`) and active jurisdiction tag (`INDIA`).
  - Prominent safe abstention alert banner when the assistant withholds substantive assertion due to missing or inadequate evidence.
  - Interactive verified statutory citations drawer (`CitationCard.jsx`) displaying Act title, section reference, issuing authority, document ID, version ID, and canonical citation tag.
  - Prominent statutory legal disclaimer footer on every guidance response.
  - Clean error banner and loading indicator with stage details.
  - Connected to backend `POST /api/v1/query` via configurable `VITE_API_BASE_URL`.
  - Production build verified with `npm run build` (0 errors).

- Evaluation & Benchmarking Framework (`backend/app/services/evaluation/`):
  - Curated 32-query ground-truth benchmark dataset (`data/eval/benchmark_dataset.json`) spanning 8 core legal evaluation dimensions:
    1. Patents Act statutory exclusions & Section 3(p) traditional knowledge patentability
    2. Patent authorities (Controller General, Patent Offices under Section 73 & 74)
    3. Ayurveda classical authoritative texts (First Schedule of Drugs & Cosmetics Act)
    4. Biological Diversity Act & Rules (Sections 3, 6, 8, Rules 13, 14, 15, and 2025 Rule 19 Certificate of Origin)
    5. Ayurveda Aahara regulatory/labelling (intentional abstention on secondary narrative press releases)
    6. Unindexed/missing-corpus legal regimes (Geographical Indications, PPV&FR, Copyright)
    7. Out-of-domain inquiries (foreign property, corporate taxation, traffic laws)
    8. Incorrect-premise questions (challenging false legal presuppositions without hallucinating)
  - Reproducible evaluation engine (`BenchmarkEvaluator`) measuring Retrieval Recall@1, Recall@5, citation provenance correctness, true positive abstention rate, and false abstention rate.
  - CLI integration: `python -m backend.app.cli evaluate --dataset ... --output ...`.
  - Comprehensive unit test suite in `tests/test_evaluation.py` (all 43 tests passing).
  - Executed benchmark on live ChromaDB vector index (5,736 chunks) achieving 100.0% citation provenance accuracy, 100.0% true positive abstention rate, and 0.0% false abstention error.

- Milestone Review & Phase 1 Sign-Off (Task 1.7):
  - Audited and verified all Phase 1 deliverables (Tasks 1.0 through 1.6) across backend, frontend, corpus extraction, vector storage, and benchmarking.
  - Formally resolved all Phase 0 pending technical decisions via ADR-006 in `DECISIONS.md`.
  - Confirmed 100% reproducibility across all 43 automated unit/integration tests and live benchmark evaluation.
  - Documented known limitations (OCR requirements, missing legal instruments, dense vector retrieval trade-offs).
  - Outlined prioritized roadmap and acceptance criteria for Phase 2 (Product & Formulation Classification).
- Product Classification Taxonomy (Task 2.1):
  - Defined Pydantic schema in `backend/app/schemas/product_classification.py` (`ProductCategory`, `ProductTaxonomy`, `RegulatoryContext`, `LegalSourceReference`, `EvidenceStatus`).
  - Cataloged 5 initial product categories grounded in the legal corpus (`data/taxonomy/product_taxonomy.json`):
    1. `classical_generic_asu`: Supported by Drugs & Cosmetics Act Section 3(a), Chapter IV-A, First Schedule, and Drugs Rules Rule 158B.I.(A).
    2. `patent_proprietary_asu`: Supported by Drugs & Cosmetics Act Section 3(h), Section 33EB, and Drugs Rules Rule 158B.I.(B) / Table II.(B).
    3. `phytopharmaceutical`: Supported by Drugs Rules Rule 2(eb), Rule 122E(a), and Schedule M Part VI.
    4. `ayurveda_aahar`: Partially supported via PIB Delhi 2022-07-29 narrative release; primary FSSAI 2022 gazette flagged as unverified/absent gap.
    5. `asu_cosmetic`: Partially supported via Drugs Rules Rule 158B.I.(B)(iii) & Rule 158B.IV (*Saundarya Prasadak*); modern standalone Cosmetics Rules 2020 flagged as absent gap.
  - Implemented `ProductTaxonomyService` in `backend/app/services/classification/taxonomy.py`.
  - Authored unit test suite in `tests/test_taxonomy.py` (7 tests passing, total test suite at 50 tests).
  - Explicit non-legal-advice disclaimer attached to all taxonomy outputs.

- Diagnostic Decision Tree Engine (Task 2.2):
  - Designed 4 non-technical diagnostic questions (`q_primary_purpose`, `q_classical_composition`, `q_ingredient_standardization`, `q_claims_and_route`) with explicit choices and "I don't know / Unsure" fallbacks.
  - Implemented deterministic decision tree engine (`DiagnosticDecisionTreeEngine` in `backend/app/services/classification/decision_tree.py`) evaluating statutory boundaries without using an LLM.
  - Handled strict regulatory contradictions:
    - Barred parenteral/injection route under Section 3(h) / Rule 2(eb).
    - Barred food products claiming medical disease treatment under FSSAI regulations.
    - Barred cosmetic products claiming medical disease cure under Chapter IV-A / Rule 158B.
  - Handled ambiguous formulations (dual-pathway oral wellness: Balya/Poshak vs. Ayurveda Aahara) and incomplete answers triggering `needs_clarification` or `insufficient_information`.
  - Added FastAPI REST API endpoints in `backend/app/api/v1/endpoints/classification.py`:
    - `GET /api/v1/classification/questions`: returns the diagnostic question sequence.
    - `POST /api/v1/classification/diagnose`: evaluates answers and returns preliminary classification with confidence and statutory explanation.
    - `GET /api/v1/classification/taxonomy`: returns the complete grounded product taxonomy.
    - `GET /api/v1/classification/categories/{category_id}`: returns a specific category by ID.
  - Authored comprehensive test suite in `tests/test_decision_tree.py` (21 tests passing, bringing full test suite to 71 tests).
  - Explicit non-legal-advice disclaimer attached to all diagnostic outcomes.

- Category-Conditioned Retrieval Routing (Task 2.3):
  - Implemented soft category-conditioned retrieval routing in `AuthorityAwareReranker` using Rule 5 soft authority boosts (+0.05 to +0.08) for the 5 canonical category IDs (`classical_generic_asu`, `patent_proprietary_asu`, `phytopharmaceutical`, `ayurveda_aahar`, `asu_cosmetic`).
  - Preserved cross-cutting primary legal authorities (Patents Act Section 3(p), Section 25, Section 73, Biological Diversity Act Section 3 / 6) by ensuring intent-based statutory rules maintain priority over soft category boosts.
  - Expanded pre-retrieval candidate window in `LegalRetriever` to `candidate_k = max(request.top_k * 40, 200)` to reliably capture dense subordinate regulations (Rule 158B, Section 73) within the candidate pool.
  - Enhanced procedural and institutional query intent alignment in `AuthorityAwareReranker` for patent opposition (Section 25), revocation (Section 64), Chapter IV-A introductory provisions, and Controller of Patents authority establishment (Section 73).
  - Updated API schemas and endpoints with full backward compatibility:
    - Added optional `product_category: Optional[str] = None` to `QueryRequest` and `RetrievalRequest`.
    - Added additive `applied_category: Optional[str] = None` to `QueryResponse`.
    - Safely ignored invalid or unverified categories without throwing runtime exceptions.
  - Authored comprehensive unit and integration test suite (`tests/test_category_routing.py`) covering all 10 required safety, routing, abstention, and regression scenarios (10 tests passing; 81 repository tests total).
  - Re-evaluated benchmark against real 5,736-chunk ChromaDB corpus (`data/eval/benchmark_dataset.json`):
    - Overall query pass rate: **93.75%** (30/32 passed, up +6.25% from 87.5% baseline).
    - Retrieval Recall@1: **81.82%** (up +13.64% from 68.18% baseline).
    - Retrieval Recall@5: **90.91%** (up +9.09% from 81.82% baseline).
    - Citation provenance accuracy: **100.0%** (maintained).
    - True positive abstention rate: **100.0%** (maintained).
    - False abstention rate (error): **0.0%** (maintained).

### Planned
- Task 2.4: Formulation Classification Workflow & Guidance Generation.

---

## [0.1.0] - 2026-10-02

### Added
- **Phase 0 Foundational Documentation:**
  - `PROJECT.md`: Comprehensive project background, objectives, core non-negotiable invariants, formulation hierarchy, jurisdictional scope, and phased roadmap.
  - `ARCHITECTURE.md`: High-level system architecture, controlled inspectable RAG pipeline, two-tier verification (claim-evidence alignment vs citation verification), document versioning schema, qualitative evidence/confidence indicators, and Section 3(p) vs TKDL conceptual separation.
  - `DECISIONS.md`: Architectural Decision Records (ADRs 001–005) establishing linear RAG over agents, jurisdictional isolation, deterministic safe abstention, structural chunking, and staged formulation classification; documented pending technical decisions.
  - `TODO.md`: Detailed phased task tracker spanning Phase 0 through Phase 8 with clear Phase 1 MVP breakdown.
  - `CHANGELOG.md`: Initialized project changelog following Keep a Changelog standards.
  - `README.md`: Master project overview, core pillars, disclaimer, repository navigation guide, and architectural summary.
