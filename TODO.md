# IP-SAKTI Sahayak: Project Task Tracker (TODO)

## Phase 0: Project Foundation and Documentation (Current)
- [x] Create project context documentation (`PROJECT.md`)
- [x] Define architectural framework and RAG pipeline (`ARCHITECTURE.md`)
- [x] Record initial architectural decision records (`DECISIONS.md`)
- [x] Establish phased task tracker (`TODO.md`)
- [x] Initialize version change log (`CHANGELOG.md`)
- [x] Author comprehensive project overview (`README.md`)
- [x] Align with project lead on Phase 1 technology stack decisions (Backend, Vector DB, Embeddings, LLM, Web UI)
- [x] Establish initial backend application foundation (FastAPI app, status/health endpoints, modular package architecture)

---

## Phase 1: Citation-Grounded RAG MVP (India-Focused)
### 1.1 Knowledge Corpus Collection & Curation
- [ ] Define initial seed corpus list for India:
  - [ ] Indian Patents Act, 1970 (key sections: 3(b), 3(c), 3(d), 3(e), 3(h), 3(i), 3(j), 3(p)) & Patent Rules
  - [ ] Biological Diversity Act, 2002 & Biological Diversity (Amendment) Act, 2023 & ABS Regulations
  - [ ] Drugs & Cosmetics Act, 1940 & Rules, 1945 (Chapter IV-A: ASU Drugs, First Schedule)
  - [ ] FSSAI (Ayurveda Aahar) Regulations, 2022
  - [ ] IPO Guidelines for Patent Applications relating to Traditional Knowledge and Biological Material
- [x] Create corpus inventory manifest for raw PDFs (`data/corpus_manifest.json`)
- [ ] Verify source document provenance, URLs, and official status
- [ ] Establish raw document repository layout (`data/raw/`)

### 1.2 Document Ingestion & Structural Chunking
- [x] Implement PDF page-by-page text extraction and OCR detection engine (`LegalDocumentParser`)
- [x] Store initial page-extracted documents in `data/processed/`
- [x] Build parser for legal Acts and Rules respecting sections, sub-sections, clauses, and provisos (`StructuralLegalChunker`)
- [x] Implement metadata extractor applying the established 16-field schema (`ARCHITECTURE.md`)
- [x] Store processed structural chunks (`data/processed/structural_chunks/`)
- [x] Validate chunk integrity, parent context inheritance, page references, and metadata parity (`tests/test_chunker.py`)

### 1.3 Embeddings & Vector Retrieval
- [x] Select and configure embedding model suitable for legal/Indic terminology (`intfloat/multilingual-e5-small`)
- [x] Implement persistent ChromaDB vector store indexing pipeline (`VectorStoreService`, `CorpusIndexer`)
- [x] Implement semantic similarity search with metadata filtering (`jurisdiction="INDIA"`) (`LegalRetriever`)
- [x] Verify retrieval response structure, deterministic IDs, safe reruns, and persistence (`tests/test_retrieval.py`)
- [ ] Set up relevance score thresholding to prevent retrieval of spurious chunks (integrated with Task 1.4 safe abstention)

### 1.4 Generation, Citation Verification & Safe Abstention
- [x] Implement deterministic Query Entity Framing layer (`QueryFramer`, `QueryCategory`)
- [x] Implement Authority-Aware Reranker with legal hierarchy, institutional bonus, and regression surfacing (`AuthorityAwareReranker`)
- [x] Implement post-generation Citation Verification module enforcing exact provenance parity without URL fabrication (`CitationVerifier`)
- [x] Implement Claim-to-Evidence Alignment verification evaluating atomic propositions and explicit statutory contradictions (`ClaimAlignmentVerifier`)
- [x] Implement multi-factor Safe Abstention service (`SafeAbstentionService`)
- [x] Implement grounded generation engine with pluggable, safe unconfigured LLM interface (`LLMService`, `GroundedAnswerGenerator`)
- [x] Inject mandatory non-legal-advice disclaimer and evidence indicators into all responses
- [x] Register end-to-end `/api/v1/query` endpoint with full validation and test suite (`tests/test_task_1_4.py`)

### 1.5 Web Chat Interface
- [x] Scaffold React + Vite application with professional legal styling (`frontend/`)
- [x] Develop clean, responsive web chat UI with example prompt chips (`App.jsx`, `Header.jsx`, `ExamplePrompts.jsx`, `ChatInput.jsx`)
- [x] Render interactive verified statutory citations with drawer viewing of document provenance (`CitationCard.jsx`)
- [x] Render evidence indicator badges (`High`, `Medium`, `Low`, `Abstain`) and jurisdiction indicator
- [x] Clearly distinguish safe abstentions with dedicated warning banners (`MessageItem.jsx`)
- [x] Prominently display mandatory statutory legal disclaimer banner
- [x] Verify end-to-end browser execution, CORS handling, and build validation (`npm run build`)

### 1.6 Evaluation & Benchmarking
- [x] Formulate 30+ curated evaluation test cases (Ayurvedic patentability, Section 3(p), ABS triggers, Ayurveda Aahar, out-of-domain abstention tests)
- [x] Benchmark retrieval precision, citation accuracy, and hallucination rate

### 1.7 Milestone Review & Phase 1 Sign-Off
- [x] Comprehensive audit of Phase 1 architecture and deliverables (Tasks 1.0 - 1.6)
- [x] Verification of benchmark reproducibility and analysis of failure cases (BM-06, BM-14, BM-15, BM-32)
- [x] Comprehensive review of known limitations (OCR-pending, missing instruments, unconfigured LLM, retrieval trade-offs)
- [x] Definition of Phase 1 sign-off acceptance criteria and prioritized Phase 2 roadmap
- [x] Update project documentation with milestone review and sign-off recommendation

---

## Phase 2: Product & Formulation Classification

### 2.1 Product Classification Taxonomy
- [x] Define structured Pydantic schema for product taxonomy (`ProductCategory`, `ProductTaxonomy`, `RegulatoryContext`, `LegalSourceReference`, `EvidenceStatus`)
- [x] Ground 5 initial product categories in current corpus (`classical_generic_asu`, `patent_proprietary_asu`, `phytopharmaceutical`, `ayurveda_aahar`, `asu_cosmetic`)
- [x] Transparently flag verified vs. absent/unverified legal provisions (`data/taxonomy/product_taxonomy.json`)
- [x] Implement taxonomy inspection service (`ProductTaxonomyService`)
- [x] Author unit test suite covering schema, evidence status, and serialization (`tests/test_taxonomy.py`)

### 2.2 Minimal-Question Diagnostic Decision Tree
- [x] Design 4 non-technical diagnostic questions with explicit options and "unsure" fallbacks (`DiagnosticQuestion`)
- [x] Implement deterministic decision tree engine (`DiagnosticDecisionTreeEngine`) covering 5 categories
- [x] Handle edge cases: parenteral contradiction, food with disease claims contradiction, cosmetic with disease claims contradiction
- [x] Handle ambiguous formulations (oral wellness dual-route: Balya/Poshak vs. Ayurveda Aahara) and incomplete answers
- [x] Add versioned REST API endpoints (`GET /api/v1/classification/questions`, `POST /api/v1/classification/diagnose`, `GET /api/v1/classification/taxonomy`, `GET /api/v1/classification/categories/{id}`)
- [x] Author comprehensive unit and integration test suite (`tests/test_decision_tree.py`, 21 tests passing)

### 2.3 Category-Conditioned Retrieval Routing
- [x] Route retrieval dynamically based on classified product category (soft boosts for 5 established categories)
- [x] Expand pre-retrieval candidate window for dense rule compilations (`candidate_k = max(request.top_k * 40, 200)`)
- [x] Backward-compatible API integration (`product_category` in `QueryRequest`, `applied_category` in `QueryResponse`)
- [x] Preserved cross-cutting primary legal authorities (Patents Act Section 3(p), Section 25, Section 73, Biological Diversity Act)
- [x] Comprehensive unit and integration test suite (`tests/test_category_routing.py`, 10 tests passing; 81 repository tests total)
- [x] Benchmark re-evaluation: Overall pass rate increased from 87.5% to 93.75% (+6.25%), Recall@1 from 68.18% to 81.82% (+13.64%), Recall@5 from 81.82% to 90.91% (+9.09%)

---

## Phase 3: India vs. International Jurisdiction Routing
- [ ] Curate international corpus (TRIPS, Nagoya Protocol, CBD, WIPO IGC, US FDA Botanical Guidance, EMA Herbal Directives)
- [ ] Implement explicit jurisdiction switcher in the UI (`India`, `International`, `Comparative`)
- [ ] Implement strict jurisdictional boundary guards in query routing

---

## Phase 4: ABS, Traditional Knowledge & Prior-Art Assistance
- [ ] Create specialized National Biodiversity Authority (NBA) approval and Form I–IV guidance workflow
- [ ] Ingest TKDL reference summaries and Section 3(p) prior-art assessment guidelines
- [ ] Build prior-art check assistant for classical text disclosure requirements

---

## Phase 5: Legal Knowledge Graph
- [ ] Extract ontology connecting Acts, Sections, Rules, Schedules, Governing Bodies, and Classical Texts
- [ ] Deploy graph-augmented retrieval to link parent Acts to enacting Rules and Notifications

---

## Phase 6: Agentic Multi-Source Orchestration
- [ ] Implement multi-step query decomposition for complex commercialization workflows
- [ ] Coordinate multi-source verification across statutory registries without unbounded loops

---

## Phase 7: Multilingual Support & Bhashini Voice Interface
- [ ] Integrate Indic language translation layers (Hindi, Sanskrit terms, regional languages)
- [ ] Integrate Bhashini API / open-source speech models for voice-based queries and responses

---

## Phase 8: Deployment, Security, Hardening & Final Evaluation
- [ ] Security audit for prompt injection and corpus tampering
- [ ] Deploy production containerized setup
- [ ] Conduct final academic thesis benchmark evaluation
