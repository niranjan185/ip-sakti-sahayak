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

### 2.4 Formulation Classification Workflow & Guidance Generation
- [x] Implement interactive step-by-step diagnostic classification wizard in React frontend (`ClassificationWizard.jsx`)
- [x] Present 4 non-technical questions with option descriptions, unsure fallbacks, back/revise navigation, and progress tracking
- [x] Display structured preliminary classification outcomes (Classified, Ambiguous, Contradiction, Clarification, Insufficient Info)
- [x] Transparently display confidence levels, governing statutes, licensing bodies, and corpus gap notices
- [x] Implement persistent active formulation category context bar with change/clear controls and category-tailored prompt chips
- [x] Wire classification outcome into `/api/v1/query` pipeline preserving soft boosts without overriding statutory evidence
- [x] Author comprehensive unit and integration test suite covering all 10 workflow scenarios (`tests/test_classification_workflow.py`, 10 tests passing; 91 repository tests total)
- [x] Benchmark evaluation verified maintaining 93.75% pass rate (30/32), 100% citation accuracy, and 100% true positive abstention

### 2.5 Milestone Review & Phase 2 Sign-Off
- [x] Comprehensive audit of Phase 2 architecture and deliverables (Tasks 2.1 through 2.4)
- [x] Verification of benchmark reproducibility (30/32 passed, 93.75%) and documented analysis of BM-06 and BM-15 failures
- [x] Corpus gap review and honest tracking of unindexed instruments (FSSAI 2022, Cosmetics Rules 2020)
- [x] Formalize Phase 2 sign-off and Phase 3 readiness via ADR-007 in `DECISIONS.md`
- [x] Define comprehensive acceptance criteria and jurisdictional isolation requirements for Phase 3

---

## Phase 3: India vs. International Jurisdiction Routing
### 3.1 International Legal Corpus Collection & Ingestion
- [x] Curate international seed corpus (TRIPS, CBD, Nagoya Protocol, WIPO GRATK Treaty; explicit gap tracking for US FDA Botanical Guidance and EU Directive 2004/24/EC)
- [x] Verify source document provenance, official treaty registries, and cryptographic SHA-256 hashes (`data/corpus_manifest.json`, 23 documents cataloged with distinct `legal_context` tags)
- [x] Ingest, structurally chunk, and attach 16-field legal metadata with `jurisdiction="INTERNATIONAL"` (210 structural chunks in `data/processed/structural_chunks/`)
- [x] Index international chunks into persistent ChromaDB storage (5,946 total chunks, preserving all 5,736 India chunks intact)
- [x] Implement comprehensive automated unit and integration tests (`tests/test_international_ingestion.py`, 13 tests passing; 97 repository tests passing)
- [x] Verify zero regression on 32-query live benchmark (93.75% pass rate, 100% citation provenance, 100% true positive abstention)

### 3.2 Jurisdictional Retrieval Routing & Boundary Guards
- [x] Implement explicit tri-state jurisdictional routing semantics (`JurisdictionMode`: `INDIA`, `INTERNATIONAL`, `COMPARATIVE`) in `backend/app/core/constants.py` and query/retrieval schemas
- [x] Implement strict fail-closed boundary guards in `LegalRetriever.enforce_boundary_guard` and `VectorStoreService` (dropping missing, corrupt, or contrary jurisdiction metadata)
- [x] Prevent cross-jurisdiction evidence contamination at the vector filter, reranker, and synthesis layers (immunity to prompt injection or query text overrides)
- [x] Implement coordinated dual-retrieval architecture for `COMPARATIVE` mode, retrieving and reranking domestic and international candidate sets independently without displacement
- [x] Extend `AuthorityAwareReranker` with international treaty hierarchy weighting (+0.05 for binding multilateral treaties, +0.02 for draft instruments, +0.08 for article specificity) and strict isolation from Indian product category soft boosts
- [x] Implement structured comparative synthesis with partitioned domestic/international sections, explicit evidentiary gap reporting for missing sides, and safe abstention when both sides lack grounding
- [x] Extend `Citation` schema with `jurisdiction` and `legal_context` provenance fields
- [x] Author comprehensive automated unit and integration test suite covering all 13 boundary, routing, and comparative criteria (`tests/test_jurisdiction_routing.py`, 13 tests passing; 110 repository tests total)
- [x] Verify zero regression against live 32-query benchmark (93.75% pass rate, 30/32 passed, 100% citation provenance, 100% true positive abstention, 0% false abstention)
- [x] Record architectural decisions and boundary invariants in `DECISIONS.md` (ADR-008) and update `ARCHITECTURE.md`

### 3.3 International Citation Verification & Comparative Claim Alignment
- [x] Extend `CitationVerifier` with structural pinpoint validation for treaty articles, paragraphs, and clauses (TRIPS, CBD, Nagoya Protocol, WIPO GRATK)
- [x] Implement substring collision prevention in citation pinpoints (e.g., Article 2 vs Article 27, Section 3 vs Section 33) and detect non-existent pinpoints
- [x] Implement document identity, explicit jurisdiction tag, and malformed metadata verification in `CitationVerifier` with structured mismatch audits
- [x] Extend `ClaimAlignmentVerifier` with generalizable cross-jurisdictional contradiction guards (statutory territoriality, treaty non-self-execution, foreign regulatory confinement, treaty non-displacement)
- [x] Implement partitioned claim-evidence alignment for `COMPARATIVE` mode, segregating domestic Indian claims from international treaty claims and flagging incomplete comparisons
- [x] Extend `SafeAbstentionService` with detailed citation verification failure reporting and cross-jurisdictional contradiction triggers
- [x] Author comprehensive automated unit and integration test suite covering all 13 international citation and claim alignment criteria (`tests/test_international_verification.py`, 13 tests passing; 123 repository tests total)
- [x] Verify zero regression against live 32-query benchmark (93.75% pass rate, 30/32 passed, 100% citation provenance, 100% true positive abstention, 0% false abstention)
- [x] Record architectural decisions and distinction between citation verification, claim alignment, and legal correctness in `DECISIONS.md` (ADR-009) and update `ARCHITECTURE.md`

### 3.4 Multi-Jurisdiction Web UI & Switcher
- [x] Implement explicit tri-state jurisdiction switcher in the UI (`India`, `International`, `Comparative`) with accessible keyboard navigation (`role="radiogroup"`, `aria-checked`), descriptive boundary subtext, and visually distinct states (`JurisdictionSelector.jsx`)
- [x] Integrate jurisdiction-conditioned prompt suggestions (`ExamplePrompts.jsx`) offering dedicated prompts for Indian statutes, multilateral treaties (TRIPS, CBD, Nagoya, WIPO), and comparative cross-cutting inquiries
- [x] Delineate 3-part partitioned comparative guidance (Domestic Position, International Frameworks, Boundary Synthesis) with dual-retrieval chunk metrics and prominent evidentiary gap callouts (`MessageItem.jsx`)
- [x] Display multi-jurisdiction citation provenance cards (`CitationCard.jsx`) with explicit origin tags (`INDIA` vs `INTERNATIONAL`), legal context descriptors, and canonical external source links
- [x] Implement per-message historical jurisdiction tracking and boundary change toast notifications (`App.jsx`)
- [x] Preserve formulation classification workflow (`ClassificationWizard.jsx`) and category-conditioned retrieval soft boosts
- [x] Author automated frontend-backend contract integration test suite (`tests/test_frontend_jurisdiction.py`, 6 tests passing; 129 repository tests total)
- [x] Validate production build (`vite build` in 225ms) and static analysis (`oxlint` with 0 warnings and 0 errors)

### 3.5 Evaluation & Multi-Jurisdictional Benchmarking
- [x] Curate 28 international and comparative evaluation test cases, expanding the benchmark to 60 total queries (32 India, 16 International, 12 Comparative) in `data/eval/benchmark_dataset.json`
- [x] Extend `BenchmarkEvaluator` to measure Recall@1, Recall@5, Recall@10, Mean Reciprocal Rank (MRR), and dual-partition comparative coverage
- [x] Implement automated cross-jurisdiction contamination tracking and citation jurisdiction purity verification (0 contamination events detected, 0.0% rate)
- [x] Benchmark multi-jurisdictional retrieval quality: 95.0% overall pass rate, 82.22% Recall@1, 93.33% Recall@5, 0.8778 MRR, 100.0% citation provenance, 100.0% true positive abstention, 0.0% false abstention error
- [x] Verify baseline invariance on 32 India MVP queries (93.75% pass rate, 0 new regressions, BM-06 and BM-15 confirmed as stable known bounds)
- [x] Provide reproducible benchmark runner script (`run_benchmark.py`) and CLI integration (`python -m backend.app.cli evaluate`)
- [x] Author comprehensive unit and contract test suite for multi-jurisdiction evaluation math and contamination checks (`tests/test_evaluation.py`, 5 tests passing; full repository test suite expanded to 139 tests)
- [x] Author formal publication-grade evaluation report (`data/eval/EVALUATION_REPORT_PHASE3.md`) with exit-criteria recommendation

### 3.6 Milestone Review & Phase 3 Sign-Off
- [x] Comprehensive audit of Phase 3 architecture and deliverables (Tasks 3.1 through 3.5)
- [x] Verification of empirical benchmark results against actual artifacts (60 queries, 95.0% pass rate, 100% citation provenance, 100% TP abstention, 0 contamination events)
- [x] Complete India baseline invariance confirmed (30/32 passed, 93.75%, exactly 0 regressions on BM-01 to BM-32)
- [x] Transparent preservation of known limitations (BM-06, BM-15, BM-COMP-09, US FDA & EU Directive gaps, empirical contamination qualification, citation provenance vs. legal advice)
- [x] Formal sign-off and Phase 4 readiness recorded via ADR-010 in `DECISIONS.md`
- [x] Full automated test suite verification (139 passed out of 139 tests across 13 test suites in 64.67s)
- [x] Phase 4 readiness planning defined with pre-implementation boundary conditions (NBA Forms I–IV, TKDL access boundaries, classical text disclosure schemas)

---

## Phase 4: ABS, Traditional Knowledge & Prior-Art Assistance
### 4.0 Requirements, Scope Definition & Architecture Planning
- [x] Comprehensive requirements specification authored (`PHASE4_REQUIREMENTS.md`) covering Workstream A (ABS Assistance & NBA Form I–IV mapping), Workstream B (Traditional Knowledge Assistance & public classical boundaries), and Workstream C (Prior-Art Assistance & 5 similarity tiers)
- [x] Source governance matrix and corpus strategy authored (`PHASE4_SOURCE_GOVERNANCE.md`) establishing official public legal sources, pharmacopoeial monograph status, classical First Schedule text licensing, strict TKDL exclusion pledge, and uncodified tribal knowledge protection
- [x] Architecture proposal authored (`PHASE4_ARCHITECTURE_PROPOSAL.md`) evaluating monolithic vs disjoint vs hybrid architectures, selecting Option C (Hybrid Partitioned Architecture with dedicated classical formulary collection), and designing extended metadata schemas, reranking plugins, and verification guards
- [x] Evaluation plan authored (`PHASE4_EVALUATION_PLAN.md`) detailing benchmark expansion to 90 queries (adding 30 ABS/TK/Prior-art queries), acceptance targets, botanical entity resolution metrics, false positive/negative analysis, and human expert validation protocols
- [x] Formally approved Phase 4 architecture, source governance hierarchy, and prior-art boundaries recorded via ADR-011 in `DECISIONS.md`
- [x] Verified zero code, vector store, or UI modifications during Phase 4.0 planning

### 4.1 Source Verification, Pharmacopoeia Ingestion & Botanical Entity Governance
- [x] Source verification for PCIM&H API Parts I & II and AFI Parts I–III official editions and gazetted amendment notifications (verified titles, dates, authorities, and SHA-256 in `data/corpus_manifest.json`)
- [x] Controlled staging pipeline, 5-stage quality audit review gates, and quarantine isolation for low-confidence OCR and misaligned tables (`ClassicalFormularyStagingService`)
- [x] Construct inspectable botanical taxonomy and canonical governance service with multi-species ambiguity handling for Brahmi, Shankhapushpi, Daruharidra, Vidanga, and Pashanabheda (`data/taxonomy/botanical_entities.json`, `BotanicalEntityGovernanceService`)
- [x] Strict non-negotiable TKDL exclusion policy and uncodified tribal knowledge protection enforced across quality audit gates
- [x] Implement and test dedicated `ayurveda_classical_formulary_corpus` ChromaDB partition while preserving `ayurveda_legal_corpus` 5,946 chunks intact (`ClassicalFormularyIndexer`)
- [x] Author comprehensive 14-test suite (`tests/test_botanical_and_formulary.py`) verifying manifest integrity, normalization, ambiguity detection, staging gates, quarantine, and partition isolation
- [x] Verify zero regressions on 60-query benchmark (95.0% pass rate maintained) and full passing repository test suite (153 passed)

### 4.2 Access and Benefit-Sharing (ABS) Decision Engine & Form Selector
- [x] Implement deterministic `ABSDecisionEngine` evaluating applicant entity status under Section 3(2) vs Section 7 of the Biological Diversity Act, 2002 (`backend/app/services/abs/decision_engine.py`)
- [x] Implement decision tree logic for NBA Forms I, II, III (Form 7), IV, Form 8 (Section 6(1A) registration), Form 9 (Section 6(1B) commercialisation approval), and SBB Section 7 prior intimation with grounded statutory citations and timing provisos
- [x] Integrate statutory exemption evaluations: Cultivated medicinal plants (Section 7(2) & Rule 19 Certificate of Origin Form 12), registered AYUSH practitioners (Section 7 proviso), Section 40 normally traded commodities (NTAC), and collaborative research projects (Section 5)
- [x] Enforce non-calculation guard prohibiting generation or calculation of arbitrary monetary benefit-sharing percentages (citing Section 21 and Rule 20)
- [x] Integrate BotanicalEntityGovernanceService for botanical ambiguity detection (e.g. Brahmi species disambiguation)
- [x] Create typed request/response schemas (`backend/app/schemas/abs.py`) and FastAPI endpoints (`/api/v1/abs/assess`, `/api/v1/abs/overview`)
- [x] Author comprehensive test suite expanded to 32 tests (`tests/test_abs_decision_engine.py`) covering Section 3(2) classifications, form pathways, exemptions, ambiguity triggers, monetary query guards, endpoint contracts, and CitationVerifier integration
- [x] Perform independent audit (`TASK_4_2_INDEPENDENT_AUDIT.md`) and complete remediation (`TASK_4_2_REMEDIATION_REPORT.md`):
  - [x] Fixed canonical citation document ID to `doc-the_biological_diversity_act_with_amendment_2023`, verified against real `CitationVerifier`
  - [x] Corrected Section 3(2)(c)(ii) applicant classification to enforce Companies Act, 2013 Section 2(27) statutory control test under Act 10 of 2023
  - [x] Implemented amended Section 6 dual patent pathways: Form 7 prior approval for Section 3(2) entities vs Form 8 registration (Section 6(1A)) and Form 9 commercialisation approval (Section 6(1B)) for Section 7 domestic entities under 2024 Rule 16
- [x] Full test suite expanded to 185 passing tests (100% pass rate) with zero benchmark regressions (95.0% on 60 queries)

### 4.3 Classical Formulation & Traditional Knowledge Retrieval Service
- [x] Implement `IngredientMatcher` and botanical governance integration (`BotanicalEntityGovernanceService`) for synonym normalization and multi-species classical name disambiguation (*Brahmi*, *Shankhapushpi*, *Daruharidra*, *Vidanga*, *Pashanabheda*)
- [x] Implement controlled classical formulation retrieval querying the `ayurveda_classical_formulary_corpus` partition with API Part-II and AFI monograph citations (`backend/app/services/classical_retrieval/classical_retrieval_service.py`)
- [x] Implement deterministic `FormulationComparator` comparing formulations on ingredients, botanical identities, plant parts, and proportions with mandatory non-clinical and non-equivalence disclaimers
- [x] Implement `ClassicalCitationFormatter` generating and verifying official pharmacopoeial citations (`[Ref: API Part-II, Vol. I | Monograph | 2007]`) with exact volume, monograph, and page references
- [x] Implement `ClassicalRetrievalGuard` enforcing strict non-negotiable TKDL exclusion, uncodified oral tribal knowledge protection, clinical medical advice safe abstention, and statutory legal partition isolation
- [x] Create typed request/response schemas (`backend/app/schemas/classical_retrieval.py`) and FastAPI endpoints (`/api/v1/classical/retrieve`, `/api/v1/classical/compare`, `/api/v1/classical/overview`)
- [x] Author dedicated 22-query classical evaluation benchmark dataset (`data/eval/classical_retrieval_eval_dataset.json`) and runner (`run_classical_eval.py`) achieving 100.0% pass rate (22/22) and 100.0% citation provenance
- [x] Author comprehensive 26-test suite (`tests/test_classical_retrieval.py`) covering formulation lookups, ingredient queries, botanical synonyms, multi-species ambiguities, composition, comparisons, citation verification, TKDL exclusion, and API contracts
- [x] Expand full repository test suite to 211 passing tests across 16 test suites with zero benchmark regressions

### 4.4 Prior-Art Evidentiary Matcher & Novelty Research Assistant
- [x] Implement multi-tier formulation matcher classifying candidate formulations across 5 similarity tiers (`EXACT_FORMULATION_MATCH`, `INGREDIENT_OVERLAP`, `SIMILAR_FORMULATION_MODALITY`, `SIMILAR_THERAPEUTIC_INDICATION`, `CONTEXTUAL_PRIOR_ART_RELEVANCE`) (`backend/app/services/prior_art/similarity_tier_classifier.py`)
- [x] Implement composition comparison matrix and directional ingredient overlap ratio calculation $S(A, B) = \frac{|I_A \cap I_B|}{|I_A|}$ with itemized common, candidate-only, reference-only, and unresolved ingredients (`backend/app/services/prior_art/ingredient_overlap_scorer.py`)
- [x] Implement `NoveltySafetyGuard` enforcing strict non-adjudication invariant (refusing to determine legal novelty, patentability, inventive step, FTO, or infringement), TKDL exclusion, clinical safety, and mandatory disclaimers (`backend/app/services/prior_art/novelty_safety_guard.py`)
- [x] Implement botanical identity normalizer resolving binomials, plant parts, and modalities via `BotanicalEntityGovernanceService` with multi-species ambiguity warnings and provisional scoring (`backend/app/services/prior_art/formulation_normalizer.py`)
- [x] Implement `PriorArtEvidenceFormatter` attaching canonical PCIM&H citations and mapping statutory patent provisions (Section 3(p), 3(e), 3(d), IPO Guidelines)
- [x] Create typed request/response schemas (`backend/app/schemas/prior_art.py`) and FastAPI endpoints (`/api/v1/prior-art/match`, `/api/v1/prior-art/compare`, `/api/v1/prior-art/overview`)
- [x] Author dedicated 30-case evaluation benchmark dataset (`data/eval/prior_art_eval_dataset.json`) and runner (`run_prior_art_eval.py`) achieving 100.0% pass rate (30/30) and 100.0% citation provenance
- [x] Author comprehensive 26-test suite (`tests/test_prior_art_matcher.py`) covering all 5 similarity tiers, overlap scoring, ambiguity flags, verdict refusal, TKDL exclusion, threshold filtering, and API contracts
- [x] Expand full repository test suite to 237 passing tests across 17 test suites (100% pass rate) with zero benchmark regressions (Phase 3 60-query benchmark maintained at 95.0%, Task 4.3 benchmark maintained at 100.0%)

### 4.5 ABS, Traditional Knowledge & Prior-Art Web UI Integration
- [x] Implement interactive step-by-step ABS Regulatory Pathway Assessment Wizard in React frontend (`frontend/src/components/ABSWizard.jsx`) with Companies Act Section 2(27) foreign control evaluation, provenance, multiple activity selection, NBA Forms I–IV, Form 8, Form 9, and SBB Section 7 pathway rendering, and mandatory non-calculation notice
- [x] Implement Classical Formulation Explorer and Botanical Synonym Viewer (`frontend/src/components/ClassicalExplorer.jsx`) with 3 tabs: Browse verified monographs (with full BOM modal), Search with botanical disambiguation (`BotanicalAmbiguityWarning.jsx`), and multi-formulation comparator with clinical non-equivalence notice
- [x] Implement Prior-Art Evidentiary Match Report (`frontend/src/components/PriorArtReport.jsx`) with dynamic formulation builder, quick-fill presets, 5 similarity tier badges, directional overlap ratio calculation $S(A, B) = \frac{|I_A \cap I_B|}{|I_A|}$, composition overlap matrix table, Indian Patents Act 1970 Sections 3(p), 3(e), 3(d) context, and mandatory non-adjudication disclaimer banner
- [x] Build shared safety and UI component library (`BotanicalAmbiguityWarning.jsx`, `AbstentionNotice.jsx`, `LegalDisclaimer.jsx`, `LoadingState.jsx`, `ApiErrorState.jsx`, and enhanced `CitationCard.jsx` supporting classical pharmacopoeial citations)
- [x] Integrate 5 navigation tabs (`chat`, `classify`, `abs`, `classical`, `prior-art`) and 4 workflow entry cards in `Header.jsx`, `App.jsx`, and `App.css` with responsive design and accessibility focus rings
- [x] Author comprehensive 30-test suite (`tests/test_frontend_phase4.py`) passing 100% (30/30 in 1.71s), zero linter errors (`oxlint`), and clean Vite production build (327 kB JS)
- [x] Expand full repository test suite to 267 passing tests across 18 test suites (0 failures, 121.87s) with zero benchmark regressions (Phase 3 maintained at 95.0%, Task 4.3 at 100.0%, Task 4.4 at 100.0%, corpus chunk counts invariant)

### 4.6 Evaluation, Benchmarking & Phase 4 Sign-Off
- [x] Curate 30 specialized test cases expanding the benchmark dataset to 90 queries (`data/eval/benchmark_dataset_v3.json` v3.0.0) covering 10 ABS, 10 Classical/TK, and 10 Prior-Art cases
- [x] Measure ABS form selection accuracy (100.0%), classical citation provenance (100.0%), prior-art match classification accuracy (100.0%), and synonym resolution (100.0%) across all 90 cases
- [x] Verify zero regressions on the 60 existing Phase 1–3 benchmark queries (maintained at 57/60, 95.0%, with 0 contamination events)
- [x] Establish structured human expert review protocol (`PHASE4_HUMAN_REVIEW_TEMPLATE.md`), execute 10 browser workflow verifications (10/10 PASS), and formally document external specialist reviews as PENDING
- [x] Establish active 10-item Phase 4 Risk Register (`PHASE4_RISK_REGISTER.md`) retaining unresolved corpus coverage and review requirements
- [x] Author comprehensive Phase 4 Final Evaluation Report (`PHASE4_FINAL_EVALUATION_REPORT.md`) recording CONDITIONAL PASS verdict for Phase 4 sign-off

---

## Phase 5: Legal Knowledge Graph

### 5.0 Architecture, Ontology & Implementation Planning
- [x] Conduct repository and architecture audit of existing 5,946 structural chunks, 7 classical monographs, 21+ botanical entities, and Phase 3/4 benchmarks
- [x] Author formal system requirements specification (`PHASE5_REQUIREMENTS.md`) covering 17 node types, 20 relationship types, temporal validity, Graph-RAG retrieval, and 8 GB RAM hardware limits
- [x] Formalize version 1.0.0 Legal Knowledge Graph ontology (`PHASE5_ONTOLOGY_DESIGN.md`) specifying 17 node types, 20 directional relationships, domain/range constraints, and documentary evidence rules
- [x] Perform graph storage technology evaluation and architecture proposal (`PHASE5_ARCHITECTURE_PROPOSAL.md`), recommending SQLite-backed embedded property graph (`data/graph/legal_kg.db`) with recursive CTE traversals and $<50$ MB RAM footprint
- [x] Author source governance and provenance specification (`PHASE5_SOURCE_GOVERNANCE.md`) establishing 5-level evidence hierarchy, 16-field provenance schema, staging/quarantine lifecycle, and anti-hallucination invariants
- [x] Author comprehensive evaluation and benchmark plan (`PHASE5_EVALUATION_PLAN.md`) expanding evaluation to 120 cases (preserving 60-case Phase 3 and 90-case Phase 4 baselines) with 11 adversarial test scenarios
- [x] Author phased implementation roadmap (`PHASE5_IMPLEMENTATION_ROADMAP.md`) detailing Tasks 5.1 through 5.7, milestones, and risk mitigations
- [x] Record Architectural Decision Records in `DECISIONS.md`: ADR-012 (SQLite Property Graph Architecture) and ADR-013 (Ontology, Temporal Validity, and Hybrid Graph-RAG Architecture)
- [x] Update core project documentation (`PROJECT.md`, `ARCHITECTURE.md`, `TODO.md`, `CHANGELOG.md`) with zero corpus or runtime code modifications

### 5.1 Embedded SQLite Property Graph Engine & DDL Implementation
- [x] Implement embedded SQLite graph engine (`backend/app/services/graph/engine.py`) and schema DDL (`kg_schema_version`, `kg_nodes`, `kg_edges`, `kg_provenance`, `kg_temporal_validity`) with WAL mode, foreign keys, and indexes
- [x] Implement typed Pydantic models, domain/range constraints, and 18 custom exceptions (`backend/app/services/graph/models.py`, `backend/app/services/graph/exceptions.py`)
- [x] Implement structural cycle detection for hierarchical DAG relationships (`HAS_SECTION`, `HAS_RULE`, `SUPERSEDES`, etc.) via recursive SQL queries
- [x] Implement documentary provenance enforcement requiring verified evidence for `VERIFIED` relationships
- [x] Implement point-in-time temporal validity checking (`is_active_as_of`) distinguishing publication vs. commencement and supersession
- [x] Implement bounded multi-hop traversals ($\le 2$ hops default) via recursive Common Table Expressions (`WITH RECURSIVE`) with cycle prevention
- [x] Author comprehensive 37-test suite (`tests/test_graph_engine.py`) passing 100% (37/37 in 0.97s) on temporary databases
- [x] Expand full repository test suite to 304 passing tests across 19 test suites (0 failures, 73.21s) with zero regressions
- [x] Benchmark engine performance across 100, 1,000, and 10,000 synthetic nodes (`benchmark_graph_engine.py`), demonstrating $> 6,100$ nodes/s insert throughput, $0.45$ ms 2-hop traversal latency, and $22.1$ MB peak RAM
- [x] Author Task 5.1 Implementation Report (`PHASE5_TASK_5_1_REPORT.md`) confirming zero corpus modifications and invariant vector counts (5,946 legal, 7 classical)

### 5.1.1 Graph Ontology Consistency & Integrity Refinement
- [x] Resolve `EFFECTIVE_FROM` modeling inconsistency by removing it from graph relationship taxonomy and storing statutory dates exclusively in `kg_temporal_validity`
- [x] Clarify and implement `is_active_as_of` temporal lifecycle semantics across all 9 statutory scenarios (uncommenced, future commencement, amended sections with active parent, substituted sections, superseded rules, repealed provisions, unknown commencement, historical queries, and conflicting/incomplete evidence)
- [x] Enforce canonical amendment direction with `AMENDS` as single stored relationship and virtual inverse query traversal for `AMENDED_BY` (eliminating reciprocal edge duplicates)
- [x] Strengthen polymorphic provenance referential integrity (`kg_provenance` validation against `kg_nodes`/`kg_edges`, atomic edge+provenance co-insertion, and cascading deletes)
- [x] Implement schema migration v1 $\to$ v2 (`_migrate_v1_to_v2`) in `GraphEngine` and update DDL CHECK constraints
- [x] Author comprehensive 31-test suite (`tests/test_graph_engine.py`) passing 100% in 1.04s, preserving full repository test suite (298 passing tests)
- [x] Verify zero regression across historical benchmarks: Phase 3 benchmark (57/60, 95.0%) and Phase 4 master benchmark (87/90, 96.67%), with invariant vector collection counts (5,946 legal, 7 classical)
- [x] Author Task 5.1.1 Implementation & Refinement Report (`PHASE5_TASK_5_1_1_REPORT.md`) and update ontology specifications

### 5.1.2 Temporal Tri-State Semantics, Migration Integrity & Regression Audit
- [x] Implement explicit temporal evaluation outcomes (`evaluate_temporal_status`) returning typed `ACTIVE`, `INACTIVE`, and `UNKNOWN` tri-state results
- [x] Preserve `is_active_as_of` as a documented compatibility wrapper that prevents legal answer synthesis from converting `UNKNOWN` into a legal conclusion
- [x] Audit schema v1 $\to$ v2 migration: verify provenance repointing to canonical `AMENDS`, duplicate canonical edge handling, obsolete `EFFECTIVE_FROM` edge cleanup with valid temporal preservation, and transactional rollback
- [x] Investigate and reconcile test-count discrepancy: restored 12 missing validators/tests from Task 5.1, bringing dedicated graph engine tests to 54 and repository tests to 321
- [x] Verify virtual `AMENDED_BY` inverse traversal across `get_neighbors()`, `traverse()`, `find_path()`, and `get_amendments()`, verifying zero false paths and proper multi-amendment support
- [x] Verify zero regression across historical baselines: Phase 3 benchmark (57/60, 95.0%), Phase 4 master benchmark (87/90, 96.67%), and ChromaDB collections (5,946 legal, 7 classical)
- [x] Author Task 5.1.2 Audit and Verification Report (`PHASE5_TASK_5_1_2_REPORT.md`)

### 5.2 Deterministic Structural Extraction Pipeline
- [x] Implement deterministic structural parser and entity resolver (`backend/app/services/graph/extractor.py`, `structural_parser.py`, `entity_resolver.py`, `relationship_extractor.py`, `extraction_models.py`)
- [x] Extract Acts, Sections, Rules, Sub-rules, Clauses, Schedules, prescribed Forms, and Governing Bodies across 5,946 legal chunks with canonical ID resolution
- [x] Extract classical formulation monographs, recognized treatises, and botanical entities preserving 5 multi-species ambiguity flags (*Brahmi*, *Shankhapushpi*, *Daruharidra*, *Vidanga*, *Pashanabheda*)
- [x] Extract explicit statutory `AMENDS` relationships from verbatim amending clauses while enforcing domain/range firewalls and virtual `AMENDED_BY` inverse queries
- [x] Extract tri-state temporal validity candidates (`ACTIVE`, `INACTIVE`, `UNKNOWN`) preserving missing evidence as `UNKNOWN`
- [x] Emit byte-for-byte deterministic staging artifacts to `data/graph/staging/extraction/` (2,575 entities, 5,102 candidate edges, 746 temporal candidates, 3,690 collision merges, 41 unresolved candidates)
- [x] Enforce critical governance boundary: strictly zero writes to `data/graph/legal_kg.db` and zero modifications to ChromaDB collections
- [x] Author comprehensive test suite (`tests/test_graph_extractor.py`) passing 22/22 tests; full repository test suite expanded to 343 passing tests (0 failures)
- [x] Verify zero regression across historical baselines: Phase 3 benchmark (57/60, 95.0%) and Phase 4 master benchmark (87/90, 96.67%)
- [x] Author Task 5.2 Verification Report (`PHASE5_TASK_5_2_REPORT.md`)

### 5.2.1 Extraction Reconciliation & Semantic Integrity Audit
- [x] Reconcile relationship count discrepancy (5,127 reported vs 5,130 records in staging): identify 3 documentary `REFERENCES` edges from First Schedule DCA 1940 to classical treatises omitted from report draft
- [x] Reconcile statutory entity count discrepancy (2,543 in report summary vs 2,544 sum of statutory entity types: 1503 Rules + 444 Sections + 431 Clauses + 138 Forms + 11 Instruments + 8 Bodies + 4 Acts + 3 Jurisdictions + 2 Schedules)
- [x] Conduct legal relationship semantic audit of `GOVERNED_BY`: disentangle statutory definition (s.2(c) BDA, s.3(a) DCA) from affirmative regulatory governance; quarantine 28 definitional candidates to `unresolved_candidates.jsonl` under `DEFINITIONAL_SCOPE_QUARANTINED`
- [x] Audit all 746 temporal candidates: add missing commencement dates for BD Amendment Rules 2025 (2025-11-01), categorize PIB advisory release as `UNKNOWN`, eliminate all ACTIVE candidates with missing `effective_from` (100% of 722 ACTIVE candidates now carry ISO dates)
- [x] Audit provenance across all staging records: verify 100% document ID manifest fidelity, 100% SHA-256 hash fidelity, 100% authentic corpus chunk ID mapping for administrative relationships
- [x] Verify 100% byte-for-byte determinism across consecutive pipeline executions across all 5 JSONL/JSON staging files
- [x] Expand dedicated extractor tests in `tests/test_graph_extractor.py` to 22/22 passed; verify full repo test suite at 343/343 passed
- [x] Author Task 5.2.1 Audit & Reconciliation Report (`PHASE5_TASK_5_2_1_REPORT.md`) and update Task 5.2 report

### 5.3 Graph Population, Verification & Multi-Hop Traversal Layer
- [x] Implement multi-stage governance pipeline (`backend/app/services/graph/governance.py`) enforcing automated rule-based candidate review, cryptographic manifest verification, and quarantine management
- [x] Author cryptographically sealed governance authorization manifest (`governance_manifest.json`) authorizing production insert (`production_insert_authorized = True`)
- [x] Implement atomic, idempotent production populator (`backend/app/services/graph/populator.py`) with pre-population backup, transactional rollback, and SQLite foreign key enforcement
- [x] Populate production knowledge graph database (`data/graph/legal_kg.db`): 2,575 nodes, 5,102 edges, 11,308 provenance records, 458 temporal validity records (41 quarantined records excluded)
- [x] Verify SQLite `PRAGMA integrity_check` ("ok") and `PRAGMA foreign_key_check` (0 violations)
- [x] Implement bounded multi-hop traversal service (`backend/app/services/graph/traversal.py`) with strict depth bounding ($d \le 2$), jurisdiction filtering, tri-state temporal point-in-time filtering, and end-to-end documentary provenance propagation
- [x] Successfully demonstrate all 5 canonical statutory traversal scenarios:
  1. BDA Amendment Path: BDA 2002 -> Section 3 -> incoming `AMENDS` (virtual `AMENDED_BY`) -> BDA Amendment Act 2023
  2. Delegated Legislation Prescribing Form Path: BD Rules 2024 -> Rule 13 -> `PRESCRIBES_FORM` -> Form 1
  3. Classical Lineage Path: Sarangadhara Samhita -> `CONTAINS_FORMULATION` -> Sitopaladi Churna -> `CONTAINS_BOTANICAL_ENTITY` -> Pippali
  4. Governing Body Administration Path: Patents Act 1970 -> `ADMINISTERED_BY` -> CGPDTM
  5. Schedule Reference Path: DCA 1940 First Schedule -> `REFERENCES` -> Ashtanga Hridaya
- [x] Author comprehensive test suite (`tests/test_graph_governance_and_population.py`) passing 23/23 tests; expand full repository test suite to 366 passing tests (0 failures, 0 errors)
- [x] Verify zero regression across historical benchmarks: Phase 3 benchmark (57/60, 95.0%) and Phase 4 master benchmark (87/90, 96.67%)
- [x] Verify ChromaDB collections remain locked and invariant (5,946 legal chunks, 7 classical formulary chunks)
- [x] Author Task 5.3 Implementation & Verification Report (`PHASE5_TASK_5_3_REPORT.md`)

### 5.4 Hybrid Graph-RAG Retrieval & Entity Linking Service
- [x] Implement entity linker (`EntityLinker` in `backend/app/services/hybrid/entity_linker.py`) mapping queries and retrieved vector chunks to canonical graph node IDs with exact match, official names, registered aliases, contextual provision disambiguation, botanical multi-species ambiguity preservation, and $O(1)$ provenance lookup
- [x] Implement semantic query analyzer (`QueryAnalyzer` in `backend/app/services/hybrid/query_analyzer.py`) extracting jurisdiction mode, query intent, and explicit historical as-of dates
- [x] Implement evidence-grounded graph retriever (`GraphRetriever` in `backend/app/services/hybrid/graph_retriever.py`) strictly enforcing traversal depth $d \le 2$, filtering non-substantive edges, resolving incoming `AMENDS` as virtual `AMENDED_BY`, and evaluating temporal validity
- [x] Implement hybrid candidate fusion, deduplication, and transparent multi-factor ranking (`HybridRanker`, `HybridRetriever`) with origin tracking (`VECTOR`, `GRAPH`, `BOTH`) and granular score breakdown
- [x] Implement fail-closed boundary firewalls: strict jurisdictional isolation, temporal tri-state preservation, botanical multi-species ambiguity retention, and graceful fallback on graph failure
- [x] Author comprehensive unit test suite (`tests/test_hybrid_graph_rag.py`) passing 28/28 tests; full repository test suite expanded to 394 passing tests (0 failures, 0 errors)
- [x] Execute comparative evaluation benchmark (`run_hybrid_eval.py`): Vector Recall@1 0.80 -> Hybrid 0.90 (+12.5%), Vector MRR 0.80 -> Hybrid 0.90 (+12.5%), 92.73% provenance coverage, 0 jurisdiction violations, 100% botanical ambiguity preservation
- [x] Verify zero regression across historical benchmarks: Phase 3 benchmark (57/60, 95.0%) and Phase 4 master benchmark (87/90, 96.67%)
- [x] Verify ChromaDB collections remain invariant (5,946 legal chunks, 7 classical formulary chunks)
- [x] Author Task 5.4 Implementation & Verification Report (`PHASE5_TASK_5_4_REPORT.md`)

### 5.4.1 Provenance Integrity & Hybrid Retrieval Evaluation Audit
- [x] Audit and resolve reported 92.73% provenance coverage: confirmed 100.0% of graph-derived candidates in `legal_kg.db` possess verified provenance; implemented authentic `kg_provenance` lookup in `EntityLinker` for statutory chunks lacking ChromaDB metadata
- [x] Implement 10-point strict provenance validation (`validate_relationship_provenance()`) in `GraphRetriever`, enforcing verification status, 64-char SHA-256 hex format, non-empty pinpoint citations, non-empty supporting text excerpts, and valid document references
- [x] Implement strict candidate exclusion with structured diagnostic logging (`HybridRetrievalResponse.excluded_graph_candidates`) and eliminated all synthetic citation generation
- [x] Correct latency measurement methodology by isolating one-time CPU model cold-start overhead via an upfront warm-up query, and evaluating steady-state latency over 3 repeated trials per query
- [x] Expand comparative evaluation to 20 queries (10 Baseline + 10 Expanded Audit) across Vector-only, Graph-only, and Hybrid modes: Hybrid Recall@1 85.0%, Hybrid Recall@5 90.0%, Hybrid MRR 0.8750, 100.0% graph-derived provenance coverage, 100.0% total candidate provenance coverage
- [x] Author dedicated audit test suite (`tests/test_hybrid_graph_rag.py` expanded to 44 tests, all passing); repository test suite expanded to 410 passing tests (0 failures, 0 errors)
- [x] Author Task 5.4.1 Audit & Benchmark Report (`PHASE5_TASK_5_4_1_REPORT.md`)

### 5.5 FastAPI Endpoints & Graph Traversal APIs
- [x] Implement request and response schemas in `backend/app/schemas/graph_api.py` with strict Pydantic bounds, pagination limits (limit <= 200), and traversal depth enforcement (`max_depth <= 2`)
- [x] Implement FastAPI router `backend/app/api/v1/endpoints/graph.py` exposing:
  - [x] `GET /api/v1/graph/health`: Graph database availability, schema version, counts, readiness, with zero secret or path leaks
  - [x] `GET /api/v1/graph/entities/{entity_id}`: Canonical entity metadata, attributes, verified provenance, and temporal validity
  - [x] `POST /api/v1/graph/entities/resolve`: Entity resolution using `EntityLinker`, preserving provision and botanical multi-species ambiguities
  - [x] `GET /api/v1/graph/entities/{entity_id}/relationships`: Filtered and paginated verified 1-hop relationships with edge provenance
  - [x] `POST /api/v1/graph/traverse`: Bounded multi-hop traversal strictly enforcing `max_depth <= 2` (HTTP 422 on violation) with per-edge provenance
  - [x] `GET /api/v1/graph/entities/{entity_id}/amendments`: Canonical AMENDS and virtual AMENDED_BY discovery with temporal metadata
  - [x] `GET /api/v1/graph/entities/{entity_id}/temporal-status`: Tri-state point-in-time status (`ACTIVE`, `INACTIVE`, `UNKNOWN` preserved)
- [x] Implement FastAPI router `backend/app/api/v1/endpoints/hybrid.py`:
  - [x] `POST /api/v1/hybrid/retrieve`: Hybrid Graph-RAG retrieval preserving Task 5.4.1 provenance firewalls and vector fallback
- [x] Register modular routers in `backend/app/api/v1/router.py` (`graph.router` and `hybrid.router`)
- [x] Author comprehensive dedicated test suite `tests/test_graph_api.py` covering all 24 required specifications (24/24 passed in 56.5s)
- [x] Verify full regression across repository test suite (434/434 passed, 100%) and historical benchmarks (57/60 Phase 3, 87/90 Phase 4)
- [x] Author Task 5.5 Implementation & Verification Report (`PHASE5_TASK_5_5_REPORT.md`)

### 5.6 React Web UI Graph Explorer & Interactive Visualizer
- [x] Design zero-dependency custom SVG interactive visualizer (`GraphVisualizer.jsx`) avoiding heavy 3rd-party graph libraries (Cytoscape/Vis.js/React Flow) to maintain compatibility with React 19 and 8 GB RAM environment
- [x] Implement centralized API services (`frontend/src/services/graphApi.js`, `frontend/src/services/hybridApi.js`, re-exported in `frontend/src/api.js`) with request cancellation (`AbortController`), input validation, and hard client-side traversal depth clamping ($d \le 2$)
- [x] Implement Knowledge Graph Explorer container (`KnowledgeGraphExplorer.jsx`) with operational health indicator strip, sub-tab navigation, and synchronized entity selection
- [x] Implement interactive SVG graph visualizer (`GraphVisualizer.jsx`) with localized radial layout, pan/zoom matrix transformations, node dragging, category color coding, edge markers, and legend
- [x] Implement Entity Search & Resolution (`EntitySearch.jsx`) with quick preset chips and multi-species botanical (*Brahmi*, *Shankhapushpi*) and cross-instrument provision ambiguity preservation alert cards
- [x] Implement Entity Details Panel (`EntityDetailsPanel.jsx`) displaying canonical ID, display name, jurisdiction, attributes table, temporal lifecycle status, and connected relationships
- [x] Implement Relationship Explorer (`RelationshipExplorer.jsx`) with paginated verified 1-hop relationship cards, directional flow diagrams, predicate/direction filters, and documentary evidence links
- [x] Implement Amendment Explorer (`AmendmentExplorer.jsx`) with legislative history flow diagram distinguishing canonical `AMENDS` from virtual `AMENDED_BY`, and distinguishing Gazette publication dates from statutory commencement dates
- [x] Implement Temporal Status Explorer (`TemporalStatusExplorer.jsx`) with point-in-time statutory evaluation, date picker, milestone presets, and prominent tri-state indicators (`ACTIVE`, `INACTIVE`, `UNKNOWN` preserved)
- [x] Implement Hybrid Retrieval Panel (`HybridRetrievalPanel.jsx`) supporting query input, jurisdiction modes (`INDIA`, `INTERNATIONAL`, `COMPARATIVE`), as-of date selection, top-k tuning, intent analysis display, origin attribution badges (`VECTOR`, `GRAPH`, `BOTH`), score breakdown accordions, quarantined `excluded_graph_candidates` diagnostic table, and statutory disclaimer
- [x] Implement Evidence & Citation Modal (`EvidenceModal.jsx`) displaying source document ID, chunk ID, pinpoint citation, verbatim supporting text excerpt, verification status, and cryptographic SHA-256 hash
- [x] Integrate Knowledge Graph into main navigation (`Header.jsx` with `🕸️ Knowledge Graph` tab) and welcome workflow cards (`App.jsx`, `App.css`)
- [x] Verify production build (`npm run build`, 44 modules in 160 ms) and code linting (`npm run lint`, 0 oxlint errors)
- [x] Author comprehensive dedicated frontend contract test suite (`tests/test_frontend_graph.py`, 20/20 passed in 22.67s)
- [x] Verify full regression across repository test suite (expanded to 454/454 passing tests, 100%) and historical benchmarks (57/60 Phase 3, 87/90 Phase 4)
- [x] Verify production database (`data/graph/legal_kg.db`) and ChromaDB collections (`ayurveda_legal_corpus`: 5,946 chunks, `ayurveda_classical_formulary_corpus`: 7 chunks) remain strictly locked and invariant
- [x] Author Task 5.6 Implementation & Verification Report (`PHASE5_TASK_5_6_REPORT.md`)

### 5.7 Comprehensive 120-Case Benchmark Evaluation & Sign-Off
- [x] Curate comprehensive 120-case master benchmark dataset (`data/eval/phase5_benchmark_120.json`) incorporating 90 historical Phase 4 cases and 30 new deterministic graph cases
- [x] Implement master 120-case benchmark evaluation runner (`run_phase5_benchmark.py`) orchestrating Phase 3 Legal RAG, Phase 4 ABS, TK, Prior Art, and Phase 5 Hybrid Graph-RAG
- [x] Execute tri-mode retrieval evaluation (Vector-Only vs Graph-Only vs Hybrid) measuring Recall@1, Recall@5, MRR, and steady-state latency distributions
- [x] Verify 100% provenance integrity (126/126 valid), 0.0% jurisdiction contamination, 100% temporal UNKNOWN preservation, 100% botanical ambiguity retention, and 100% safe abstention accuracy
- [x] Execute historical Phase 3 regression benchmark (`run_benchmark.py`: 57/60 passed, 95.0%) and Phase 4 master benchmark (`run_master_benchmark.py`: 87/90 passed, 96.67%) with zero regressions
- [x] Verify full repository test suite (454/454 passing tests across 24 test suites) and database invariance (SQLite kg_nodes=2,575, kg_edges=5,102, kg_provenance=11,308, kg_temporal_validity=458; ChromaDB legal=5,946, classical=7)
- [x] Author comprehensive 20-section Phase 5 Final Evaluation Report (`PHASE5_TASK_5_7_REPORT.md`) classifying production readiness as **READY FOR CONTROLLED INTEGRATION (WITH DOCUMENTED LIMITATIONS)**

### 5.8 Shadow-Mode Hybrid Graph-RAG Integration & Safety Validation
- [x] Implement non-blocking shadow execution service (`backend/app/services/hybrid/shadow_service.py`) supporting asynchronous scheduling, concurrency bounding (`BoundedSemaphore(max_concurrency=2)`), bounded thread pool execution (timeout = 3.0s), stateful circuit breaker with 30s cooldown timer, in-memory diagnostic ring buffer, and privacy-preserving SHA-256 structured logging
- [x] Integrate shadow dispatch firewalled into `backend/app/api/v1/endpoints/query.py` post-answer generation without modifying production generator evidence, citations, or responses
- [x] Implement read-only diagnostics inspection endpoint (`GET /api/v1/hybrid/shadow/diagnostics`) in `backend/app/api/v1/endpoints/hybrid.py`
- [x] Author centralized configuration flags in `backend/app/core/config.py` (`HYBRID_SHADOW_MODE_ENABLED`, etc.)
- [x] Author dedicated 30-case safety test suite (`tests/test_hybrid_shadow_mode.py`) covering all 30 required specifications across configuration, production isolation, query parity, failure resilience, provenance governance, and observability (30/30 passed)
- [x] Verify full regression across all 217 Phase 5 tests (100% passed) and historical benchmarks (Phase 3: 57/60 95.0%, Phase 4: 87/90 96.67%, Phase 5: 117/120 97.5%)
- [x] Verify zero database or corpus mutation across SQLite property graph (2,575 nodes, 5,102 edges, 11,308 provenance, 458 temporal) and ChromaDB persistent collections (5,946 legal chunks, 7 classical chunks)
- [x] Author comprehensive 19-section audit report (`PHASE5_TASK_5_8_REPORT.md`) classifying status as **SHADOW MODE VERIFIED; READY FOR CONTROLLED CANARY INTEGRATION (TASK 5.9)**

### 5.8.1 Shadow Execution Lifecycle, Concurrency & Isolation Audit
- [x] Remediate caller timeout permit leakage by transferring permit ownership to background worker threads in `backend/app/services/hybrid/shadow_service.py`
- [x] Implement queued unstarted future cancellation (`future.cancel()`) on caller timeout with immediate permit cleanup
- [x] Capture defensive semaphore binding at acquisition time (`sem = self._semaphore`) to eliminate instance replacement race conditions during service resets
- [x] Implement epoch-based task fencing (`self._epoch`) to prevent stale background worker threads from polluting active lifecycle counters
- [x] Formalize tri-state circuit breaker (`CLOSED`, `HALF_OPEN`, `OPEN`) with atomic transitions, controllable clock injection (`set_clock()`), single-probe trial, and failure re-trip
- [x] Register graceful non-blocking shutdown (`wait=False, cancel_futures=True`) in FastAPI application `lifespan` context (`backend/app/main.py`)
- [x] Implement evidence list immutability defense (`v_chunks_copy = list(retrieval_resp.chunks)`) in `backend/app/api/v1/endpoints/query.py`
- [x] Conduct 50-iteration empirical benchmark measuring production latency, direct Step 4 dispatch overhead (4.3 µs), shadow background duration (12.71 ms), and memory/CPU profile
- [x] Expand dedicated test suite `tests/test_hybrid_shadow_mode.py` from 30 to 46 tests (46/46 passed)
- [x] Verify full regression across all 233 Phase 5 tests (100% passed) and historical benchmarks (Phase 3: 57/60 95.0%, Phase 4: 87/90 96.67%, Phase 5: 117/120 97.5%)
- [x] Verify database and corpus invariants (SQLite: 2,575 nodes, 5,102 edges, 11,308 provenance, 458 temporal; ChromaDB: 5,946 legal, 7 formulary)
- [x] Author comprehensive 15-section audit report (`PHASE5_TASK_5_8_1_REPORT.md`)
- [x] Enforce strict stop condition: await explicit user review and authorization before proceeding to Task 5.9

### 5.9 Canary-Based Production Hybrid Graph-RAG Integration
- [x] Declare production canary configuration parameters in `backend/app/core/config.py` (`HYBRID_PRODUCTION_ENABLED: bool = False`, `HYBRID_CANARY_ENABLED: bool = False`, `HYBRID_CANARY_PERCENTAGE: int = 0`, bounded concurrency, timeouts, fail-open)
- [x] Implement deterministic pseudonymous canary routing in `CanaryRouter` using SHA-256 bucketing modulo 100 on `request_id`, with internal cohort prefix overrides and safe vector-only fallback
- [x] Implement `ProductionIntegrationService` in `backend/app/services/hybrid/production_integration.py` encapsulating bounded execution (`BoundedSemaphore(value=2)`), worker thread pool, tri-state circuit breaker (`CLOSED`, `OPEN`, `HALF_OPEN`), and ring-buffer diagnostics
- [x] Enforce strict 10-point evidence admission gating (`admit_and_convert_candidates`) validating manifest registration, primary SHA-256 gazette hash match, physical chunk existence in corpus cache, non-fabricated pinpoint citations (`graph_derived` strictly banned), sovereign jurisdiction isolation, and temporal status handling
- [x] Integrate Step 2.5 production hybrid routing and fallback into `backend/app/api/v1/endpoints/query.py` with immediate fail-open vector fallback
- [x] Expose production diagnostics endpoint (`GET /api/v1/hybrid/production/diagnostics`) in `backend/app/api/v1/endpoints/hybrid.py`
- [x] Connect production service shutdown hook into FastAPI application lifespan in `backend/app/main.py`
- [x] Author dedicated 40-test production canary test suite in `tests/test_production_hybrid_canary.py` (40/40 passed)
- [x] Verify full regression across all 273 Phase 5 tests (273/273 passed, 100%) and historical benchmarks (Phase 3: 57/60 95.0%, Phase 4: 87/90 96.67%, Phase 5: 117/120 97.5%)
- [x] Verify database and corpus invariants (SQLite: 2,575 nodes, 5,102 edges, 11,308 provenance, 458 temporal; ChromaDB: 5,946 legal, 7 formulary)
- [x] Author comprehensive 20-section completion report (`PHASE5_TASK_5_9_REPORT.md`)
- [x] Enforce strict stop condition: await explicit user review and authorization before proceeding to live rollout or Task 5.10

### 5.9.1 Production Security, Reliability & Answer-Quality Audit
- [x] Conduct independent security and reliability audit of Canary-Based Production Hybrid Graph-RAG across 7 audit domains (A-G)
- [x] Harden CanaryRouter against client manipulation and pre-computation via secret salting (`HYBRID_CANARY_SALT`) and enforce authentication (`X-Canary-Auth-Token`) for internal cohort overrides (`HYBRID_CANARY_AUTH_TOKEN`)
- [x] Fix potential deadlock in `get_summary_metrics()` by adopting `threading.RLock()` for thread-safe telemetry introspection
- [x] Enforce candidate deduplication by chunk ID in `admit_and_convert_candidates()`, retaining maximum hybrid score while eliminating duplicate context injection
- [x] Enforce cross-jurisdiction metadata parity guard, rejecting conflicts between candidate claim and physical chunk metadata (`JURISDICTION_METADATA_CONFLICT`)
- [x] Verify authoritative text enforcement, ensuring converted evidence uses authoritative `LegalChunk.content` from corpus cache rather than candidate text
- [x] Sanitize internal filesystem paths (`[REDACTED_PATH]`) in diagnostic ring buffer and error payloads
- [x] Author dedicated 40-test production readiness audit test suite (`tests/test_production_hybrid_readiness.py`) covering all 7 audit areas (40/40 passed, 100%)
- [x] Conduct empirical 25-case side-by-side answer-quality benchmark (`evaluate_production_answer_quality.py`) comparing Vector Baseline vs. Hybrid Canary on citations, evidence grounding, jurisdiction isolation, and latency (`data/eval/production_hybrid_answer_quality_audit.json`)
- [x] Verify full regression across all 313 Phase 5 tests (313/313 passed, 100%)
- [x] Verify historical benchmark stability: Phase 3 (57/60 passed, 95.0%), Phase 4 (87/90 passed, 96.67%), Phase 5 120-case master benchmark (117/120 passed, 97.5%)
- [x] Verify database and corpus invariants (SQLite: 2,575 nodes, 5,102 edges, 11,308 provenance, 458 temporal; ChromaDB: 5,946 legal, 7 formulary)
- [x] Author comprehensive 20-section readiness audit report (`PHASE5_TASK_5_9_1_READINESS_AUDIT_REPORT.md`)
- [x] Enforce strict stop condition: provide conditional pass recommendation for internal canary evaluation, keeping `HYBRID_PRODUCTION_ENABLED=False` and `HYBRID_CANARY_ENABLED=False` pending explicit user authorization

### 5.9.1.1 Canary Security & Answer-Quality Evidence Verification
- [x] Eliminate hardcoded canary salt (`HYBRID_CANARY_SALT`) from `backend/app/core/config.py`; configure dynamic environment variable loading (`Optional[str] = None`) with safe vector fallback (`MISSING_CANARY_SECRET`)
- [x] Implement cryptographically secure HMAC-SHA256 deterministic cohort assignment (`hmac.new(salt, trusted_id, hashlib.sha256)`) with uniform distribution across 100 buckets
- [x] Enforce constant-time internal canary token comparison (`hmac.compare_digest`) against `X-Canary-Auth-Token` and close unauthenticated prefix bypass vulnerability (`UNAUTHORIZED_INTERNAL_CANARY_ATTEMPT`)
- [x] Verify Stage 1 isolated routing architecture (`HYBRID_PRODUCTION_ENABLED=True`, `HYBRID_CANARY_ENABLED=True`, `HYBRID_CANARY_PERCENTAGE=0`) routing 100% of public traffic to `VECTOR_ONLY`
- [x] Deep dive into 25-case production answer-quality evaluation (`data/eval/production_hybrid_answer_quality_audit.json`); classify every case as IMPROVED (2, 8%), EQUIVALENT (18, 72%), REGRESSED (2, 8%), or INDETERMINATE (3, 12%)
- [x] Audit evaluation methodology in `evaluate_production_answer_quality.py`; document limitations of substring grounding, binary abstention scoring, and sample size constraints
- [x] Verify diagnostics and telemetry privacy: confirmed zero leakage of secrets, auth tokens, raw queries (when `LOG_QUERY_TEXT=False`), or filesystem paths (`[REDACTED_PATH]`)
- [x] Author dedicated 28-test security verification suite (`tests/test_production_hybrid_security_verification.py`, 28/28 passed, 100%)
- [x] Verify joint production hybrid test suite (108/108 passed, 100%) and full regression suite (341/341 passed, 100%)
- [x] Verify historical benchmark stability: Phase 3 (57/60 passed, 95.0%), Phase 4 (87/90 passed, 96.67%), Phase 5 120-case master benchmark (117/120 passed, 97.5%)
- [x] Verify database and corpus invariants (SQLite: 2,575 nodes, 5,102 edges, 11,308 provenance, 458 temporal; ChromaDB: 5,946 legal, 7 formulary)
- [x] Author comprehensive 20-section verification report (`PHASE5_TASK_5_9_1_1_SECURITY_EVALUATION_VERIFICATION_REPORT.md`)
- [x] Enforce strict stop condition: keep production feature flags disabled (`HYBRID_PRODUCTION_ENABLED=False`, `HYBRID_CANARY_ENABLED=False`, `HYBRID_CANARY_PERCENTAGE=0`) and await explicit user authorization before Stage 1 rollout

### 5.9.1.2 Answer-Quality Regression Remediation & Trusted Identity Verification
- [x] Remediate AQ-01: Generalized statutory constituent matching in `HybridRanker._compute_entity_score`, aligned dual-origin depth-2 proximity score (0.85), and implemented pinpoint specificity bonus (0.05); Section 3(p) successfully restored to Rank #1 over generic ontology hubs
- [x] Remediate AQ-21: Preserved independently verified vector evidence score floor in `ProductionIntegrationService.admit_and_convert_candidates` and implemented evidence completeness supplementation in `integrate_evidence`; eliminated artificial score depression below 0.65 and prevented false early abstention on Rule 13
- [x] Implement Trusted Request Identity: Decoupled client request ID from canary routing in `backend/app/api/v1/endpoints/query.py`; public requests generate unforgeable server ID (`srv-...`), preventing public cohort manipulation; internal QA routing requires valid `X-Canary-Auth-Token`
- [x] Process-level ChromaDB client caching: Added `_SHARED_CHROMA_CLIENTS` cache in `VectorStoreService` to prevent SQLite connection locks and RustBindingsAPI race conditions across multi-suite test runs
- [x] Author dedicated 10-test answer-quality remediation suite (`tests/test_answer_quality_remediation.py`, 10/10 passed, 100%)
- [x] Verify joint production hybrid test suite: 118 / 118 passed (100.0%) across security, canary, readiness, and remediation modules
- [x] Verify full Phase 5 core test suite: 223 / 223 passed (100.0%) across graph engine, extractor, governance, API, hybrid RAG, and shadow mode
- [x] Re-run empirical 25-case answer-quality evaluation: achieved 5 IMPROVED (20.0%), 20 EQUIVALENT (80.0%), 0 REGRESSED (0.0%), with 100% clean citations, 100% jurisdiction isolation, and 96.0% abstention accuracy
- [x] Verify historical benchmark stability: Phase 3 (57/60, 95.0%), Phase 4 (87/90, 96.67%), Phase 5 120-case master benchmark (117/120, 97.5%)
- [x] Verify database and corpus invariants (SQLite: 2,575 nodes, 5,102 edges, 11,308 provenance, 458 temporal; ChromaDB: 5,946 legal, 7 formulary)
- [x] Author comprehensive 20-section remediation report (`PHASE5_TASK_5_9_1_2_REGRESSION_REMEDIATION_REPORT.md`)
- [x] Enforce strict stop condition: production flags remain locked (`HYBRID_PRODUCTION_ENABLED=False`, `HYBRID_CANARY_ENABLED=False`, `HYBRID_CANARY_PERCENTAGE=0`); awaiting explicit user review and authorization

### Phase 5 Finalization — Task F1: Application Stabilization & End-to-End Functional Verification
- [x] Backend startup verification: FastAPI `/`, `/health`, `/api/v1/health`, and `/api/v1/graph/health` operational with zero startup errors
- [x] Frontend build & lint verification: React 19 / Vite production build succeeded in 320ms (`dist/index.html`, `dist/assets/index-BESWLoC2.css`, `dist/assets/index-BNrpDuSE.js`), 0 lint errors
- [x] Database invariant audit: Confirmed 100% preservation across SQLite `legal_kg.db` (2,575 nodes, 5,102 edges, 11,308 provenance, 458 temporal) and ChromaDB `./data/chroma_db` (5,946 legal chunks, 7 classical monographs)
- [x] End-to-End Functional Scenarios: Executed 5 canonical scenarios (A: Patents Act Section 3(p), B: BDA Section 3 foreign entities, C: TRIPS Article 27.3(b), D: BD Rules 2024 Rule 13, E: Trikatu Churna formulary monograph); 100% passed with verified citations and jurisdiction isolation
- [x] Graph Explorer Workflows: Verified all 8 Graph Explorer workflows (entity resolution, details lookup, 1-hop relationships, bounded 2-hop traversal with strict depth guard, provenance inspection, amendment tracking, tri-state temporal evaluation, and 404 safe handling)
- [x] Regression testing: Confirmed 10/10 passed on `test_answer_quality_remediation.py`, 24/24 passed on `test_graph_api.py`, 20/20 passed on `test_frontend_graph.py`, 10/10 passed on `test_category_routing.py`
- [x] Author comprehensive 13-section stabilization report (`PHASE5_FINALIZATION_TASK_F1_REPORT.md`); classified final readiness as **READY**
- [x] Strict freeze preserved: Production hybrid flags locked (`HYBRID_PRODUCTION_ENABLED=False`, `HYBRID_CANARY_ENABLED=False`, `HYBRID_CANARY_PERCENTAGE=0`); zero live mutations; stop and await user evaluation

---

## Phase 6: Agentic Multi-Source Orchestration
### 6.0 Requirements, Architecture & Execution Governance (Current)
- [x] Comprehensive repository reconnaissance: audited all existing services, schemas, endpoints, and data invariants
- [x] Authored `PHASE6_REQUIREMENTS.md`: functional, non-functional, resource, and safety requirements
- [x] Authored `PHASE6_ARCHITECTURE_DESIGN.md`: high-level DAG architecture, capability inventory, adapters, 8 GB RAM memory budget
- [x] Authored `PHASE6_ORCHESTRATION_WORKFLOW.md`: query understanding, decomposition rules, Kahn's algorithm cycle check, finite state machine, 13-section report structure
- [x] Authored `PHASE6_EXECUTION_GOVERNANCE.md`: strict configurable bounds (max 8 tasks, depth 3, concurrency 2, 5s subtask timeout, 20s workflow timeout), circuit breakers, LRU cache
- [x] Authored `PHASE6_API_CONTRACTS.md`: proposed REST endpoints (`/api/v1/orchestrator/`), Pydantic models, SSE streaming interface, and non-deceptive frontend workflow
- [x] Authored `PHASE6_EVALUATION_PLAN.md`: 15 canonical evaluation scenarios, target metrics ($\ge 95\%$ accuracy, 100% provenance integrity), and frozen historical benchmarks
- [x] Authored `PHASE6_IMPLEMENTATION_ROADMAP.md`: phased execution plan from Task 6.1 to Task 6.7
- [x] Recorded ADR-014 in `DECISIONS.md`: Bounded Deterministic DAG-Based Orchestration Over Autonomous Agent Frameworks
- [x] Authored comprehensive 20-section report: `PHASE6_TASK_6_0_ARCHITECTURE_REPORT.md`
- [x] Enforced strict design freeze: zero implementation code, zero database mutations, zero live canary changes; stop for user authorization

### 6.1 Query Understanding, Intent Decomposition & Specialist Adapters
- [x] Configure centralized orchestration execution governance settings in `backend/app/core/config.py` (`MAX_TASKS=8`, `MAX_DAG_DEPTH=3`, `INITIAL_WORKERS=1`, `MAX_WORKERS=2`, `TASK_TIMEOUT=5.0s`, `WORKFLOW_TIMEOUT=20.0s`)
- [x] Implement Pydantic data models for orchestration in `backend/app/schemas/orchestrator.py` (`TaskType`, `TaskStatus`, `SpecialistServiceId`, `ConditionalBranch`, `ABSConditionalContext`, `TaskNode`, `TaskPlan`, `QueryUnderstandingResult`)
- [x] Implement base and typed specialist adapters in `backend/app/services/orchestration/adapters/` (`BaseSpecialistAdapter`, `ClassificationAdapter`, `ABSAdapter`, `ClassicalAdapter`, `PriorArtAdapter`, `LegalRAGAdapter`, `BotanicalAdapter`, `GraphAdapter`)
- [x] Implement canonical `SpecialistAdapterRegistry` mapping task types to validated adapters with fail-closed rejection
- [x] Implement deterministic `IntentClassifier` detecting specialist domain capabilities from natural-language queries
- [x] Implement `QueryUnderstandingService` extracting user objectives, sovereign jurisdictions, applicant constraints (without assumed facts), formulation contexts, temporal dates, and botanical multi-species ambiguities
- [x] Implement `QueryDecomposer` generating typed subtask DAG nodes with conditional ABS branching and comparative partition isolation
- [x] Implement `DependencyPlanner` executing Kahn's algorithm cycle detection, topological sorting, and DAG depth calculation
- [x] Implement `PlanValidator` enforcing task count bounds, DAG depth limits, specialist registry verification, and sovereign jurisdiction partition hygiene
- [x] Implement top-level `OrchestrationPlannerService` coordinating planning without executing specialist subtasks
- [x] Author comprehensive 16-test suite in `tests/test_orchestrator_planner.py` covering all required planning scenarios, cycles, edge cases, and adapter contracts (16/16 PASS)
- [x] Authored comprehensive implementation report: `PHASE6_TASK_6_1_IMPLEMENTATION_REPORT.md`

### 6.2 Deterministic DAG Task Execution Engine, State Machine & Lifecycle Governance
- [x] Implement `ExecutionEngine` with deterministic DAG task scheduling, thread pool worker dispatching, and failure isolation
- [x] Implement `TaskStateMachine` with formal transition validation and immutable terminal states (`COMPLETED`, `FAILED`, `SKIPPED`, `NEEDS_CLARIFICATION`)
- [x] Implement `TaskExecutor` with context propagation, transient error categorization, and retry governance (hard limit: 1 retry)
- [x] Implement cooperative cancellation (`CancellationToken`, `WorkflowCancelledError`) and timeout enforcement (per-task & overall workflow deadline)
- [x] Implement `ResultValidator` for structural output schema validation and evidence extraction across all specialist domains
- [x] Implement `WorkflowStateRegistry` with bounded LRU caching (capacity 50) and active workflow protection (`WorkflowCapacityExhaustedError`)
- [x] Implement `ExecutionEventBus` and structured execution events (`ExecutionEventType`) for real-time observability and future SSE streaming
- [x] Implement concrete `execute()` methods and lazy service injection across all specialist adapters
- [x] Author comprehensive 25-scenario unit and integration test suite in `tests/test_orchestrator_execution.py` covering all governance scenarios (25/25 PASS)
- [x] Authored comprehensive implementation report: `PHASE6_TASK_6_2_IMPLEMENTATION_REPORT.md`

### 6.3 Domain Evidence Aggregator & Cross-Source Reconciliation
- [x] Implement typed evidence schemas in `backend/app/schemas/evidence.py` (`EvidenceRecord`, `SpecialistFinding`, `EvidenceClaimMapping`, `EvidenceConflictRecord`, `JurisdictionPartition`, `ConditionalBranchRecord`, `AggregatedEvidencePackage`)
- [x] Implement `EvidenceExtractor` extracting structured evidence records and specialist findings across all domains with deterministic task ordering and per-task capping (max 5 items)
- [x] Implement `ProvenanceValidator` enforcing corpus manifest existence (`data/corpus_manifest.json`), SHA-256 cryptographic parity, chunk document ownership, structural pinpoint grounding (reusing `CitationVerifier`), sovereign jurisdiction parity, and fabricated citation tag rejection
- [x] Implement `TemporalValidator` with tri-state status (`ACTIVE`, `INACTIVE`, `UNKNOWN`), preserving `UNKNOWN` for missing dates, and integrating with `GraphEngine` temporal records
- [x] Implement `EvidenceDeduplicator` utilizing authoritative identity tuples (`("chunk", doc_id, chunk_id)` or `("provision", doc_id, legal_provision)`), consolidating all referencing task IDs, and preserving distinct statutes with similar wording
- [x] Implement `ConflictDetector` detecting cross-source divergences (`DOCUMENT_VERSION`, `METADATA_DISCREPANCY`, `TEMPORAL_VALIDITY`, `SPECIALIST_FINDING_DISAGREEMENT`, `CONDITIONAL_BRANCH_ASYMMETRY`) while preserving both sides
- [x] Implement `EvidenceClaimAligner` mapping findings to evidence and detecting contradictions using `ClaimAlignmentVerifier.CONTRADICTION_PATTERNS`
- [x] Implement `EvidenceAggregator` coordinating the 10-step pipeline, enforcing sovereign jurisdiction partitions (`INDIA`, `INTERNATIONAL`), global evidence caps (max 20), and producing `AggregatedEvidencePackage`
- [x] Author comprehensive 30-scenario test suite in `tests/test_orchestrator_aggregation.py` (30/30 PASS)
- [x] Authored comprehensive implementation report: `PHASE6_TASK_6_3_IMPLEMENTATION_REPORT.md`

### 6.4 Synthesis, Citation Integration & Natural-Language Research Report Generator
- [x] Implement canonical report and claim schemas in `backend/app/schemas/report.py` (`GroundedResearchReport`, `GroundedClaim`, `ConditionalScenarioReport`, `ConflictReportItem`, `TemporalUncertaintyItem`, `FailedWorkstreamReport`)
- [x] Implement `ClaimSelector` mapping specialist findings to verified evidence, evaluating entailment support levels, and distinguishing recommendations
- [x] Implement `CitationIntegrator` extracting verified citations, enforcing deduplication, and rejecting fabricated or unverified tags
- [x] Implement `UncertaintyHandler` managing conditional scenarios, cross-source conflict reports, and temporal validity disclosures
- [x] Implement `ReportComposer` providing deterministic Markdown composition across all 13 canonical sections without hallucination
- [x] Implement `SynthesisValidator` auditing claim-evidence linkages, citation authenticity, jurisdiction boundaries, prose citation tags, and bounded report size (50k chars)
- [x] Implement `SynthesisEngine` coordinating report synthesis, workstream auditing, optional LLM enhancement, deterministic fallback, and validation
- [x] Author comprehensive 35-scenario test suite in `tests/test_orchestrator_synthesis.py` (35/35 PASS; 106/106 cumulative Phase 6 tests passing)
- [x] Authored comprehensive implementation report: `PHASE6_TASK_6_4_IMPLEMENTATION_REPORT.md`

### 6.5 FastAPI Orchestration Endpoints & Streaming Interface
- [x] Implement `/api/v1/orchestrator/` endpoints: `POST /workflows`, `GET /workflows/{id}`, `GET /workflows/{id}/plan`, `GET /workflows/{id}/tasks`, `GET /workflows/{id}/report`, `POST /workflows/{id}/cancel`
- [x] Implement Server-Sent Events (SSE) streaming endpoint `GET /workflows/{id}/events` with heartbeat, event replay, and disconnect handling
- [x] Implement `WorkflowCoordinator` master service facade with threadpool execution, LRU state caching, capacity limits (50 max), and event bus dispatch
- [x] Build React orchestration interface (`OrchestratorView.jsx`, `OrchestratorView.css`, `api.js`, `Header.jsx`, `App.jsx`) with live progress, DAG status, event stream, report viewer, and localStorage recovery
- [x] Ensure existing `/api/v1/query` remains completely unaffected and production hybrid flags stay False
- [x] Author comprehensive 38-scenario test suite in `tests/test_orchestrator_api.py` (38/38 PASS; 144/144 cumulative Phase 6 tests passing)
- [x] Authored comprehensive implementation report: `PHASE6_TASK_6_5_IMPLEMENTATION_REPORT.md`

### 6.6 End-to-End Orchestration Evaluation, Performance Benchmarking & Phase 6 Acceptance
- [x] Create canonical evaluation dataset in `data/eval/phase6_orchestration_eval_dataset.json` with 20 canonical scenarios across Development (8), Validation (6), and Held-Out (6) partitions
- [x] Implement comprehensive 22-test E2E acceptance suite in `tests/test_orchestrator_e2e.py` covering all 20 canonical scenarios, timeout/cancellation governance, citation traceability, and dataset integrity (22/22 PASS)
- [x] Conduct automated performance benchmarking in `scratch/benchmark_orchestrator.py` and record empirical data in `data/eval/phase6_orchestration_benchmark_results.json`
- [x] Verify planning latency (<1ms), aggregation latency (<1ms), synthesis latency (<0.2ms), and warm workflow execution (~21ms)
- [x] Measure memory consumption and CPU utilization using `psutil` (initial 97MB, peak 1,147MB post-PyTorch load, zero net leak)
- [x] Verify React frontend production build (`npm run build` in 222ms) and UI session recovery
- [x] Verify 100% preservation of all database invariants (SQLite: 2,575 nodes, 5,102 edges, 11,308 provenance, 458 temporal; ChromaDB: 5,946 legal chunks, 7 classical monographs)
- [x] Verify production guard flags remain strictly disabled (`HYBRID_PRODUCTION_ENABLED = False`, `HYBRID_CANARY_ENABLED = False`, `HYBRID_CANARY_PERCENTAGE = 0`)
- [x] Execute all 6 Phase 6 test suites concurrently: 166 / 166 tests passing in 22.80s (100%)
- [x] Author comprehensive 23-section evaluation and acceptance report: `PHASE6_TASK_6_6_E2E_EVALUATION_REPORT.md`
- [x] Phase 6 Multi-Source Agentic Orchestration is officially complete and accepted

---

## Phase 7: Multilingual Support & Bhashini Voice Interface
### 7.0 Multilingual Indic Architecture Assessment & Benchmarking (Completed)
- [x] Conduct read-only technical audit of existing baseline: Ingestion, ChromaDB (5,946 legal chunks), multilingual-e5-small, and deterministic synthesis
- [x] Execute empirical tokenization profiling across 6 target languages (English, Hindi, Telugu, Tamil, Kannada, Malayalam)
- [x] Benchmark cross-lingual semantic drift between native Indic queries and English statutory chunks
- [x] Investigate and mathematically reconcile previous benchmark metrics (cosine distance vs. similarity score vs. rerank score, cold start decomposition, warm latency overhead)
- [x] Author `PHASE7_REQUIREMENTS.md` establishing functional, legal, linguistic, privacy (DPDPA 2023), and resource requirements
- [x] Author `PHASE7_MULTILINGUAL_ARCHITECTURE.md` specifying bilingual query projection, dual-representation retrieval, and bilingual accordion UI
- [x] Author `PHASE7_LANGUAGE_SUPPORT_MATRIX.md` detailing 6-language typography, tokenization profiles, and protected statutory mappings
- [x] Author `PHASE7_LLM_PROVIDER_EVALUATION.md` evaluating Gemini 2.5 Flash, Claude 3.5, GPT-4o, Llama 3.1 70B, and recommending Option C (Pluggable Provider Abstraction)
- [x] Author `PHASE7_BHASHINI_EVALUATION.md` analyzing Digital India Bhashini APIs, local model feasibility vs. 1.8 GB container cap, and human-in-the-loop preview
- [x] Author `PHASE7_EVALUATION_FRAMEWORK.md` establishing 60-scenario bilingual benchmark dataset and human review protocols
- [x] Author `PHASE7_IMPLEMENTATION_ROADMAP.md` decomposing Phase 7 into bounded engineering Tasks 7.1 through 7.6
- [x] Author `PHASE7_TASK_7_0_ASSESSMENT_REPORT.md` completing Task 7.0 architecture assessment

### 7.1 Indic Language Understanding, Normalization & Protected Legal Glossaries (Completed)
- [x] Implement `LanguageDetectionService` with hybrid Unicode script block checking, code-switching detection, transliterated Hinglish detection, and explicit override support
- [x] Implement `QueryNormalizationService` with Unicode NFC normalization, Indic digit translation, repeating punctuation collapse, and strict preservation of Latin binomials, Sanskrit IAST diacritics, and statutory parentheses
- [x] Implement `ProtectedLegalGlossaryService` enforcing immutable mapping of 10 protected legal and Ayurvedic categories (A through J) across 6 languages
- [x] Implement `LegalReferenceExtractor` with multilingual regexes for Section, Rule, Article, and Schedule references, instrument hint inference, and statutory ambiguity detection
- [x] Implement `BotanicalTerminologyRecognizer` linking vernacular plant names across regional languages to classical terms and botanical binomials while strictly preserving ADR-011 multi-species ambiguity
- [x] Implement unified `IndicLanguageUnderstandingSubsystem` master facade returning typed `LanguageUnderstandingResult`
- [x] Add backward-compatible optional fields (`query_language`, `response_language`, `multilingual_context`) to `QueryRequest` and `QueryResponse` schemas
- [x] Author dedicated 57-scenario unit & integration test suite `tests/test_multilingual_nlu.py` (57/57 passed in 2.37s)
- [x] Author technical deliverables: `PHASE7_TASK_7_1_IMPLEMENTATION_REPORT.md`, `PHASE7_TASK_7_1_LANGUAGE_DETECTION.md`, `PHASE7_TASK_7_1_GLOSSARY_SCHEMA.md`, and `PHASE7_TASK_7_1_TEST_REPORT.md`

### 7.2 Cross-Lingual Retrieval Optimization & Bilingual Query Projection (Completed)
- [x] Implement `BilingualQueryProjector` augmenting native Indic queries with canonical English statutory anchors
- [x] Upgrade `QueryFramer` and `AuthorityAwareReranker` to recognize Indic statutory expressions and section numbers
- [x] Benchmark cross-lingual Recall@1, Recall@5, and MRR against the 60-scenario benchmark dataset
- [x] Author dedicated test suite `tests/test_multilingual_retrieval.py`
- [x] Author technical deliverables: `PHASE7_TASK_7_2_IMPLEMENTATION_REPORT.md`, `PHASE7_TASK_7_2_BILINGUAL_PROJECTION.md`, `PHASE7_TASK_7_2_RETRIEVAL_BENCHMARK.md`, and `PHASE7_TASK_7_2_TEST_REPORT.md`

### 7.3 Multilingual Answer Synthesis, Verification & Claim Alignment (Completed)
- [x] Implement `MultilingualAnswerSynthesisService` with legally vetted structured templates for the 6 languages (en, hi, te, ta, kn, ml)
- [x] Implement pluggable `BaseLLMProvider` abstraction supporting unconfigured zero-cloud local execution and future Gemini expansion
- [x] Implement `MultilingualClaimEvidenceVerifier` and `MultilingualContradictionDetector` with Section 3(p), ABS, and territoriality rules
- [x] Upgrade `MultilingualCitationPreserver` ensuring 100% provenance verification for citation tags within Indic text
- [x] Author dedicated test suite `tests/test_multilingual_synthesis.py` (25/25 passed)
- [x] Author technical deliverables: `PHASE7_TASK_7_3_IMPLEMENTATION_REPORT.md` and `PHASE7_TASK_7_3_FINAL_QUALITY_RECONCILIATION.md`

### 7.3.1 Multilingual Retrieval & Comparative Evidence Remediation (Completed)
- [x] Remediation A (Benchmark Corrections): Generate version 2.0.0 benchmark dataset `data/eval/phase7_multilingual_synthesis_benchmark_v2.json` correcting Scenario 06 (PIB Delhi Page 1) and Scenario 09 (temporal UNKNOWN status) with 0% mutation of historical v1 dataset; author `PHASE7_TASK_7_3_1_DATASET_CORRECTIONS.md`
- [x] Remediation B (Cross-Lingual Retrieval): Enhance `LegalReferenceExtractor` (Kannada ಸೆಕ್ಷನ್, Malayalam സെക്ഷൻ, Kannada ವಿಧಿ, Indic CBD acronyms), `ProtectedLegalGlossaryService` (TK variants, Controller General Section 73, NBA Section 3(2), Ayurveda Aahar), `BilingualQueryProjector` (subclause regex fix, vernacular article disambiguation, concept-only anchor projection), and `AuthorityAwareReranker` (Ayurveda Aahar regulatory boost, Section 3 word-boundary fix, BDA Chapter II boost, Section 21 equitable benefit sharing pinpoint boost)
- [x] Remediation C (Comparative-Mode Selection): Implement `ComparativeEvidenceSelector` enforcing balanced 2 domestic + 2 international + 1 next-best chunk selection policy with explainability audit records; integrate into cross-lingual retrieval and multi-part comparative synthesis
- [x] Author dedicated 14-scenario remediation test suite `tests/test_multilingual_synthesis_remediation.py` (14/14 passed) and verify all 147 existing regression tests (161/161 passed)
- [x] Execute versioned v2 benchmark runner `scripts/benchmark_multilingual_synthesis_v2.py`: 100.0% Citation Preservation (54/54), 100.0% Concept Match Rate (54/54), 100.0% Safe Abstention (6/6), 100.0% Comparative Coverage (6/6), 326.94 ms mean latency, 1,231.78 MB steady-state RSS (<1,800 MB ceiling)
- [x] Author technical deliverables: `PHASE7_TASK_7_3_1_IMPLEMENTATION_REPORT.md`, `PHASE7_TASK_7_3_1_EVALUATION_REPORT.md`, and `PHASE7_TASK_7_3_1_TEST_REPORT.md`

### 7.4 Speech Interface & Bhashini / Web Speech Integration
#### 7.4.0 Speech Architecture, Provider Assessment & Implementation Planning (Completed)
- [x] Inspect existing FastAPI backend, React 19 frontend, NLU, retrieval, synthesis, API security middleware, and ADR-015 resource limits
- [x] Conduct provider assessment of Digital India Bhashini (MeitY/NLTM) across registration, two-step Dhruva ULCA pipeline API, audio formats, rate limits, and 6-language capability matrix
- [x] Conduct provider assessment of Browser Web Speech API (`SpeechRecognition`, `SpeechSynthesis`), identifying cloud processing transmission risks, OS voice dependencies, and capability-detection design
- [x] Design provider-independent backend abstraction (`SpeechToTextProvider`, `TextToSpeechProvider`, `SpeechProviderRegistry`, `AudioValidator`) with route-specific 2.0 MB body limits
- [x] Establish 10 mandatory legal-safety invariants, including zero blind submissions and mandatory Editable Transcription Preview Card
- [x] Design DPDPA 2023 privacy governance, zero-retention in-memory audio processing, and explicit user consent notices
- [x] Author 36-scenario six-language evaluation plan (`PHASE7_TASK_7_4_0_EVALUATION_PLAN.md`) with legal pinpoint precision metrics (SPRA, LERR, BTP)
- [x] Author technical deliverables: `PHASE7_TASK_7_4_0_SPEECH_ARCHITECTURE.md`, `PHASE7_TASK_7_4_0_PROVIDER_ASSESSMENT.md`, `PHASE7_TASK_7_4_0_PRIVACY_AND_SECURITY.md`, `PHASE7_TASK_7_4_0_EVALUATION_PLAN.md`, `PHASE7_TASK_7_4_0_IMPLEMENTATION_ROADMAP.md`, and `PHASE7_TASK_7_4_0_ASSESSMENT_REPORT.md`

#### 7.4.1 Backend Abstraction, Schemas, Validation & Mock Services (Completed)
- [x] Implement typed Pydantic schemas in `backend/app/schemas/speech.py` and `backend/app/services/speech/schemas.py`
- [x] Implement `SpeechToTextProvider` and `TextToSpeechProvider` abstract base classes in `backend/app/services/speech/base.py`
- [x] Implement thread-safe `SpeechProviderRegistry` with independent STT/TTS provider selection in `backend/app/services/speech/registry.py`
- [x] Implement `AudioValidator` in `backend/app/services/speech/audio_validator.py` and route-conditioned 10 MB limit in `RequestSizeLimitMiddleware`
- [x] Implement `MockSpeechToTextProvider` and `MockTextToSpeechProvider` in `backend/app/services/speech/mock_provider.py` for deterministic offline testing across all 6 Indic languages
- [x] Implement `SpeechCapabilityService` and `SpeechService` orchestrator with ephemeral in-memory cleanup and zero auto-submission invariant
- [x] Register `/api/v1/speech/*` authenticated endpoints (`GET /capabilities`, `POST /transcribe`, `POST /synthesize`) in `backend/app/api/v1/endpoints/speech.py`
- [x] Author dedicated 25-scenario test suite in `tests/test_speech_foundation.py` (25/25 passed in 4.43s) and verify zero regressions in `tests/test_api_security.py` (30/30 passed)
- [x] Author technical deliverables: `PHASE7_TASK_7_4_1_IMPLEMENTATION_REPORT.md`, `PHASE7_TASK_7_4_1_TEST_REPORT.md`, and `PHASE7_TASK_7_4_1_SECURITY_REPORT.md`

#### 7.4.2 Bhashini Cloud Provider Integration (Completed)
- [x] Implement Bhashini package under `backend/app/services/speech/providers/bhashini/` (`client.py`, `config_client.py`, `inference_client.py`, `pipeline_resolver.py`, `response_parser.py`, `circuit_breaker.py`, `retry_policy.py`, `ssrf_validator.py`, `provider.py`)
- [x] Implement dynamic two-step ULCA `getModelsPipeline` configuration discovery with bounded in-memory caching (3600s TTL)
- [x] Implement mandatory SSRF protection (`BhashiniSSRFValidator`) with HTTPS enforcement, host allowlist, loopback/private IP blocking, and port 443 restriction
- [x] Implement independent `BhashiniCircuitBreaker` instances for STT and TTS (`CLOSED`, `OPEN`, `HALF_OPEN`) with fast-failure
- [x] Implement `BhashiniRetryPolicy` with jittered exponential backoff and non-retryable 4xx gating to prevent redundant billable provider charges
- [x] Implement `BhashiniSpeechToTextProvider` and `BhashiniTextToSpeechProvider` implementing standard interfaces and register in `SpeechProviderRegistry`
- [x] Implement Dhruva inference client with bounded polling deadline (30s) for asynchronous pipeline configurations
- [x] Enhance `AudioValidator` with deep container verification, PCM format validation, sampling rate and channel checks
- [x] Author 4 dedicated test suites across 40 test scenarios: `tests/test_bhashini_pipeline_config.py` (10/10), `tests/test_bhashini_circuit_breaker.py` (9/9), `tests/test_bhashini_security.py` (10/10), `tests/test_bhashini_provider.py` (11/11) — all 40/40 passed (100%)
- [x] Verify zero regressions across 104 existing tests in `test_speech_foundation.py`, `test_api_security.py`, `test_multilingual_synthesis_remediation.py`, `test_multilingual_synthesis.py`, and `test_multilingual_retrieval.py`
- [x] Author technical deliverables: `PHASE7_TASK_7_4_2_IMPLEMENTATION_REPORT.md`, `PHASE7_TASK_7_4_2_TEST_REPORT.md`, `PHASE7_TASK_7_4_2_SECURITY_REPORT.md`, and `PHASE7_TASK_7_4_2_LIVE_INTEGRATION_REPORT.md` (marked `NOT VERIFIED — credentials unavailable`)

#### 7.4.3 Frontend Audio Recording, Preview Modal & Web Speech Fallback (Completed)
- [x] Implement `useSpeechRecording` hook with MediaRecorder, 60s auto-stop, 10 MB payload guard, dynamic MIME detection, and guaranteed track termination
- [x] Implement `useWebSpeech` hook for client-side fallback across all 6 Indic languages (`en-IN`, `hi-IN`, `te-IN`, `ta-IN`, `kn-IN`, `ml-IN`)
- [x] Implement `VoiceInputButton` with visual recording state indicator, accessible ARIA labels, and responsive mobile design
- [x] Implement `VoiceRecordingModal` orchestrating deterministic finite state machine (`IDLE`, `REQUESTING_PERMISSION`, `READY`, `RECORDING`, `PAUSED`, `PROCESSING`, `TRANSCRIPT_READY`, `ERROR`, `CANCELLED`)
- [x] Implement `SpeechProviderSelector` with transparent distinction between Bhashini cloud, Browser Web Speech, and simulated offline mock development mode
- [x] Implement `SpeechLanguageSelector` covering the 6 target languages with native script names
- [x] Implement `RecordingTimer` with progressive warning thresholds (45s warning, 55s critical auto-stop)
- [x] Implement `TranscriptPreview` with editable textarea, character/word counts, confidence score, explicit collision handling (Append vs Replace), and strict legal safety invariant (never triggers a query automatically)
- [x] Implement `AudioPlayer` for Text-to-Speech playback in `MessageItem.jsx` with play/pause/stop/speed controls and object URL cleanup
- [x] Ephemeral in-memory audio handling with zero persistent storage (no localStorage/IndexedDB/database audio retention)
- [x] Author comprehensive 51-test suite in `frontend/test/` (51/51 passed, 100%) and verify Vite production build (0 errors)
- [x] Verify zero regression across 161 backend tests in pytest (161/161 passed)
- [x] Author technical deliverables: `PHASE7_TASK_7_4_3_IMPLEMENTATION_REPORT.md`, `PHASE7_TASK_7_4_3_TEST_REPORT.md`, and `PHASE7_TASK_7_4_3_PRIVACY_ACCESSIBILITY_REPORT.md`

#### 7.4.4 Text-to-Speech Output, Audio Player & Spoken Disclaimers (Completed)
- [x] Implement spoken legal formatting service (markdown/table sanitization, statutory reference masking, bounded segmentation <= 1200 chars)
- [x] Implement localized spoken legal disclaimers in all 6 languages with 5-point semantic compliance and domain-specific notices
- [x] Implement `AudioPlayer` in `MessageItem.jsx` with dual-mode playback, sequential segment progression, and client speed decoupling

#### 7.4.5 End-to-End Evaluation, 36-Scenario Benchmark & Acceptance Sign-Off (Conditionally Accepted)
- [x] Create 36-scenario legal speech evaluation dataset (`data/eval/speech/phase7_speech_benchmark_v1.json`) with 6 categories per language
- [x] Implement automated benchmark script `scripts/benchmark_speech_pipeline.py` with credential guard, Indic tokenization, and Levenshtein DP
- [x] Measure WER (0.0%), CER (0.0%), SPRA (100.0% - 19/19 pinpoints), Negations (100.0% - 25/25), and latency (median 53.54 ms) under `MOCK_FUNCTIONAL_BASELINE` (software pipeline verification baseline using predefined scenario reference transcripts)
- [x] Complete targeted verification corrections:
  - [x] Relabeled benchmark metrics as `MOCK_FUNCTIONAL_BASELINE` with explicit notice that mock results do not establish physical acoustic accuracy
  - [x] Corrected Section 3(p) spoken disclaimers across all 6 languages: Section 3(p) is strictly a patentability exclusion; Biological Diversity Act governs Prior Informed Consent (PIC) and Access & Benefit-Sharing (ABS); TKDL is defensive prior art evidence rather than community consent
  - [x] Refined privacy terminology: distinguished "no intentional persistent storage on disk", "release of application references" (`del audio_bytes`), and "runtime GC heap reclamation" (`gc.collect()`) from cryptographic memory erasure
  - [x] Reconciled test counts: 96 regressions (25 auth, 57 NLU, 14 remediation) + 111 backend speech (including new statutory attribution test) + 49 frontend = 256 total passing tests (100%)
- [x] Establish human evaluation protocol and scoring rubric in `PHASE7_TASK_7_4_5_HUMAN_EVALUATION_REPORT.md` (formal external advocate review pending)
- [x] Author comprehensive implementation, benchmark, privacy, and final acceptance reports (`PHASE7_TASK_7_4_5_FINAL_ACCEPTANCE_REPORT.md`: CONDITIONALLY ACCEPTED)

### 7.5 Frontend Multilingual UI, Audio Controls & Bilingual Accordion Presentation (Completed & Reconciled)
- [x] Implement reusable `LanguageSelector` dropdown supporting 6 languages (en, hi, te, ta, kn, ml) in compact and full modes across Header and query bar
- [x] Implement `WaveformVisualizer` real-time audio amplitude capture using Web Audio API (`AnalyserNode`) with graceful animated CSS fallback and zero persistent storage
- [x] Wire `useSpeechRecording` active MediaStream to `WaveformVisualizer` in `VoiceRecordingModal`
- [x] Enforce strict transcription preview and review workflow in `TranscriptPreviewModal` ensuring zero automatic query submission upon transcript acceptance
- [x] Implement `BilingualAnswerCard` separating Section A (Indic explanatory narrative with source-specific unofficial translation notice) and Section B (Original statutory source text in an expandable accordion with chunk IDs, section pinpoints, and temporal validity)
- [x] Integrate `AudioPlayer` for text-to-speech audio playback with pause, multi-segment sequential playback, domain-specific spoken disclaimers (ABS, TK, Ayurveda, Patents, Comparative), client-side speed clamping (0.5x–2.0x), and strict zero autoplay
- [x] Reconcile and author comprehensive verification suites in `frontend/test/` (68/68 frontend tests passed across 9 files / 19 `describe()` suites; 207/207 backend regression tests passed; Vite build succeeded; Oxlint clean with 0 errors)
- [x] Author technical deliverables: `PHASE7_TASK_7_5_IMPLEMENTATION_REPORT.md`, `PHASE7_TASK_7_5_TEST_REPORT.md`, `PHASE7_TASK_7_5_ACCESSIBILITY_REPORT.md`, `PHASE7_TASK_7_5_PRIVACY_AND_SAFETY_REPORT.md`, and `PHASE7_TASK_7_5_FINAL_VERIFICATION_CORRECTIONS.md`

### 7.6 End-to-End Multilingual Evaluation, Quality Benchmarking & Acceptance Sign-Off
- [x] Author `PHASE7_TASK_7_6_INITIAL_AUDIT.md` documenting pre-implementation baseline, known retrieval weaknesses, and governance rules
- [x] Refactor and execute automated evaluation runner `scripts/benchmark_multilingual_retrieval.py` against 60-scenario v2 dataset (`data/eval/phase7_multilingual_synthesis_benchmark_v2.json`)
- [x] Record empirical results in `data/eval/multilingual/results/phase7_task_7_6_results.json` and `phase7_task_7_6_summary.md` (Citation Preservation: 54/54 [100%], Concept Match: 54/54 [100%], Recall@1: 27/54 [50%], Recall@5: 33/54 [61.11% historical baseline], Section 3(p) Contradictions: 0, Safe Abstention: 6/6 [100%], Botanical Ambiguity: 6/6 [100%], Temporal UNKNOWN: 6/6 [100%], Latency: 312 ms mean / 633 ms P95, RSS: 1,312 MB)
- [x] Establish formal qualitative human legal & linguistic evaluation protocol in `PHASE7_HUMAN_EVALUATION_REPORT.md` (8 dimensions, 1-5 Likert scale, 4 specialist reviewer profiles, external review marked PENDING)
- [x] Implement comprehensive end-to-end integration test suite `tests/test_multilingual_end_to_end_pipeline.py` (15/15 passed)
- [x] Author technical benchmark report `PHASE7_TASK_7_6_BENCHMARK_REPORT.md` with diagnostic root-cause analysis of 21 Recall@5 misses across 5 categories
- [x] Execute full regression test suites (222/222 backend tests passed, 68/68 frontend tests passed, 290 tests total, 100% passing)
- [x] Author `PHASE7_TASK_7_6_FINAL_ACCEPTANCE_REPORT.md` with final classification: `CONDITIONALLY ACCEPTED`

---

## Post-Phase 7: Retrieval Quality Remediation (Task RQ-0 / Proposed RQ-1)
### RQ-0 Retrieval Quality Assessment & Architecture Proposal (Completed - Read-Only)
- [x] Author `POST_PHASE7_RQ0_BASELINE_AND_FAILURE_ANALYSIS.md` documenting preserved baselines (Recall@5 68.75% evaluable, 61.11% historical) and root-cause analysis of 15 genuine misses across 4 categories
- [x] Author `POST_PHASE7_RQ0_RETRIEVAL_PIPELINE_AUDIT.md` tracing complete dataflow, candidate pools, and identifying English comparative fast-path bypass
- [x] Author `POST_PHASE7_RQ0_CLAIM_ENTAILMENT_RECONCILIATION.md` detailing exact status distribution of 667 claims (213 supported / 454 unsupported) and 5 investigation questions
- [x] Author `POST_PHASE7_RQ0_REMEDIATION_OPTIONS.md` comparing Option 1 (Metadata Authority & Morphology), Option 2 (Hybrid Sparse-Dense), and Option 3 (Neural Cross-Encoder)
- [x] Author `POST_PHASE7_RQ0_HELDOUT_EVALUATION_DESIGN.md` defining 4-tier benchmark suite (Regression 36, Diagnostic 60, Dev/Tuning 60, Sealed Held-Out 120) with separated denominators
- [x] Author `POST_PHASE7_RQ0_RECOMMENDATION_AND_ROADMAP.md` establishing 5-step phased implementation roadmap and rollback strategy

### RQ-1 Retrieval Quality Remediation Implementation (In Progress)
- [x] Task RQ-1.1: Statutory Authority & Intent-Aware Reranking (Completed)
  - [x] Defined 6-intent taxonomy (`SUBSTANTIVE_STATUTORY_MANDATE`, `PROCEDURAL_REQUIREMENT`, `FEES_AND_SCHEDULES`, `RULE_SPECIFIC_QUERY`, `SECTION_SPECIFIC_QUERY`, `GENERAL_LEGAL_QUERY`) in `query_framing.py` across 6 Indic languages
  - [x] Implemented robust instrument classification (`PRIMARY_ACT`, `SUBORDINATE_RULE`, `FEE_SCHEDULE`, `TREATY`, `SECONDARY_NARRATIVE`, `UNKNOWN`) in `reranker.py`
  - [x] Recalibrated authority scoring: Substantive mandate prioritizes primary Acts (+0.12) and discounts procedural rules (-0.06); procedural queries prioritize rules (+0.12); fee queries prioritize schedules (+0.18); exact anchors preserved (+0.20)
  - [x] Augmented `RerankedChunk` with transparent diagnostics (`semantic_score`, `statutory_intent`, `authority_score`, `intent_score`, `anchor_score`, `procedural_score`, `authority_delta`, `rerank_score`, `rationale`)
  - [x] Implemented deterministic tie-breaking on `(-unbounded_score, -authority_delta, -raw_score, chunk_id)`
  - [x] Resolved all 6 `SYN-*-03` biodiversity access scenarios to Rank 1 (100% precision)
  - [x] Improved statutory Recall@1 to 59.26% (32/54) and Recall@5 to 70.37% (38/54); evaluable Recall@5 reached 79.17% (38/48) with MRR 0.7090
  - [x] Authored targeted 12-test unit suite (`tests/test_rq1_1_statutory_reranker.py`) — 12/12 passed (3 ms)
  - [x] Executed full regression suite: 235 backend tests and 68 frontend tests passed with 0 failures
  - [x] Authored deliverables: `POST_PHASE7_RQ1_1_IMPLEMENTATION_REPORT.md`, `POST_PHASE7_RQ1_1_TEST_REPORT.md`, and `POST_PHASE7_RQ1_1_RANKING_COMPARISON.md`
- [x] Task RQ-1.2: Implement Dravidian agglutinative case-postposition de-inflection (Telugu `-లో`, `-కి`, `-తో`; Kannada `-ನಲ್ಲಿ`, `-ಗೆ`, `-ದ`) for clean Schedule pinpoint matching (Completed)
  - [x] Implemented token-aware `DravidianMorphologicalNormalizer` (`backend/app/services/multilingual/dravidian_normalizer.py`) for Telugu and Kannada postposition decomposition
  - [x] Maintained original query immutability invariant; added separate `normalized_retrieval_query` representation across `LanguageUnderstandingResult` and `BilingualProjectionResult`
  - [x] Upgraded `SCHEDULE_REGEX` in `legal_reference_extractor.py` with Unicode-aware lookarounds and inflected Dravidian statutory terms (`అనుಸೂಚಿ`, `ಷೆಡ್ಯೂಲ್`)
  - [x] Expanded `INSTRUMENT_HINTS` and canonical glossary with multilingual terms for *The Drugs and Cosmetics Act, 1940* across Telugu, Tamil, Kannada, and Malayalam
  - [x] Resolved Malayalam Ayurvedic Aahar intent regression (`SYN-ML-06`) across `reranker.py`, `query_framing.py`, and `glossary.py` without food/medicine false positives
  - [x] Resolved target scenarios: `SYN-TE-02` (Rank 0 -> 1), `SYN-KN-02` (Rank 0 -> 1), `SYN-ML-06` (Rank 0 -> 1)
  - [x] Improved evaluable Recall@1 to 72.92% (35/48) and evaluable Recall@5 to 85.42% (41/48) with MRR 0.7715 (+16.67 percentage points over Phase 7 baseline); all Indic languages achieved 87.50% Recall@5
  - [x] Authored 16-test targeted unit suite (`tests/test_rq1_2_indic_morphological_normalization.py`) — 16/16 passed in 2.73s
  - [x] Executed full regression suite: 185 backend tests and 68 frontend tests passed with 0 regressions (253 total verified)
  - [x] Authored deliverables: `POST_PHASE7_RQ1_2_IMPLEMENTATION_REPORT.md`, `POST_PHASE7_RQ1_2_TEST_REPORT.md`, and `POST_PHASE7_RQ1_2_BENCHMARK_COMPARISON.md`
- [x] Task RQ-1.3: Eliminate English comparative fast-path bypass and route all comparative retrieval through `ComparativeEvidenceSelector` (2 Domestic + 2 International + 1 Balance) (Completed)
  - [x] Scoped English fast-path strictly to single-jurisdiction queries (`active_mode != JurisdictionMode.COMPARATIVE`) in `retrieval.py`
  - [x] Routed English comparative queries to dual-partition retrieval and `ComparativeEvidenceSelector`
  - [x] Implemented relevance thresholding (`min_relevance_threshold`) and structured evidentiary gaps in `comparative_selector.py`
  - [x] Resolved `SYN-EN-07` (Rank 7 -> Rank 3/4, 100% Hit in Top 5)
  - [x] Achieved 87.50% Recall@5 (42/48 evaluable) and 0.7785 MRR across all 6 languages
  - [x] Authored 10-test targeted unit suite (`tests/test_rq1_3_english_comparative_retrieval.py`) — 10/10 passed in 32.25s
  - [x] Executed full regression suite: 195 backend tests and 68 frontend tests passed with 0 regressions (263 total verified)
  - [x] Authored deliverables: `POST_PHASE7_RQ1_3_INITIAL_INSPECTION.md`, `POST_PHASE7_RQ1_3_IMPLEMENTATION_REPORT.md`, `POST_PHASE7_RQ1_3_TEST_REPORT.md`, `POST_PHASE7_RQ1_3_BENCHMARK_COMPARISON.md`, and `POST_PHASE7_RQ1_3_FINAL_RECONCILIATION.md`
- [ ] Task RQ-1.4: Augment botanical query projection with pharmacopoeial monograph anchors and configure monograph-priority reranking rules
- [ ] Task RQ-1.5: Author 60-scenario development set and 120-scenario held-out evaluation set, execute 4-tier benchmark validation, and verify >= 90% Recall@5 acceptance gate

---

## Phase 8: Deployment, Security, Hardening & Final Evaluation
### 8.0 Production Readiness Assessment & Security Architecture (Completed Baseline)
- [x] Author `PHASE8_REQUIREMENTS.md` defining production objectives, constraints, functional, security, privacy (DPDPA 2023), and reliability requirements
- [x] Author `PHASE8_SECURITY_THREAT_MODEL.md` establishing STRIDE threat model, asset classification, trust boundaries, CVSS/DREAD risk prioritization, and mitigations
- [x] Author `PHASE8_PRODUCTION_READINESS_AUDIT.md` with 5-status Traceability Matrix, audit of 7 lifecycle concerns, latency reality check, and 8 GB RAM mathematical proof
- [x] Author `PHASE8_DEPLOYMENT_ARCHITECTURE.md` specifying Nginx reverse proxy, multi-stage Docker containerization, lifespan model pre-warming, health probes, and backup strategy
- [x] Author `PHASE8_IMPLEMENTATION_ROADMAP.md` decomposing Phase 8 into bounded Tasks 8.1 through 8.6
- [x] Record ADR-015 in `DECISIONS.md`: *Production Hardening, SQLite-Backed Workflow Persistence & Lightweight Security Architecture*
- [x] Author comprehensive assessment report in `PHASE8_TASK_8_0_ASSESSMENT_REPORT.md`
- [x] Verify data invariants and production guard flags (`HYBRID_PRODUCTION_ENABLED = False`)

### 8.1 SQLite-Backed Workflow & Event Persistence (Completed)
- [x] Implement `SQLiteWorkflowStateStore` (`data/orchestration/workflows.db`) in Write-Ahead Logging (WAL) mode with 5,000 ms busy timeout
- [x] Create persistent relational tables: `workflows`, `workflow_tasks`, `workflow_events`, `idempotency_records`, and `schema_migrations` with performance indexes
- [x] Refactor `WorkflowStateRegistry` to use write-through SQLite persistence with in-memory LRU read cache (capacity 50)
- [x] Implement durable SSE event replay supporting `Last-Event-ID` header and `last_event_id` query parameter offset negotiation
- [x] Implement startup interrupted workflow recovery (`recover_interrupted_workflows`) and automated 7-day TTL pruning (`prune_expired_workflows`)
- [x] Author dedicated 20-scenario test suite in `tests/test_orchestrator_persistence.py` (20/20 passed)
- [x] Author comprehensive completion report in `PHASE8_TASK_8_1_PERSISTENCE_REPORT.md`

### 8.2 Authentication, Authorization & Workflow Ownership Governance (Completed)
- [x] Implement pluggable FastAPI authentication dependencies (`get_current_principal`, `require_admin`) with HMAC-SHA256 JWT & bcrypt
- [x] Enforce database query-level workflow ownership (`owner_id = ?`) with non-disclosing 404 Not Found policy
- [x] Enforce authentication on SSE progress streaming via `fetch()` + `ReadableStream` with Bearer auth and `Last-Event-ID`
- [x] Scope request idempotency cache to composite tuple `(owner_id, request_id)` preventing cross-tenant collisions
- [x] Implement frontend authentication state, `AuthModal`, user badge in `Header.jsx`, and token headers in `api.js`
- [x] Author dedicated 25-scenario security & ownership test suite in `tests/test_orchestrator_auth.py` (25/25 passed)
- [x] Author `PHASE8_AUTHENTICATION_ARCHITECTURE.md` and `PHASE8_TASK_8_2_AUTHENTICATION_REPORT.md`

### 8.3 API Hardening, Middleware & Defense-in-Depth (Completed)
- [x] Restrict CORS in `main.py` using explicit `CORS_ALLOWED_ORIGINS` (strictly forbid wildcard `*` with credentials enabled)
- [x] Implement custom ASGI `SecurityHeadersMiddleware` (CSP, nosniff, DENY, permissions & referrer policy, conditional HSTS on HTTPS)
- [x] Implement `RequestSizeLimitMiddleware` capping request bodies at 64 KB (HTTP 413), enforcing Content-Type (HTTP 415), and capping JSON nesting depth <= 20 (HTTP 400)
- [x] Implement thread-safe sliding-window `RateLimitingMiddleware` with per-principal isolation, trusted proxy resolution, memory cleanup, and HTTP 429 with `Retry-After`
- [x] Implement demo account production safeguards in `account_service.py` and frontend production build hiding in `AuthModal.jsx`
- [x] Implement global unhandled 500 exception handler returning sanitized JSON without leaking stack traces or internal paths
- [x] Implement structured security audit logging with credentials, tokens, and password hash masking (`security_logging.py`)
- [x] Author dedicated 30-scenario test suite in `tests/test_api_security.py` (30/30 passed in 14.14s)
- [x] Author `PHASE8_API_SECURITY_CONFIGURATION.md` and `PHASE8_TASK_8_3_API_HARDENING_REPORT.md`

### 8.4 Lifespan Model Pre-Warming, Health Probes & Graceful Shutdown
- [x] Pre-load SentenceTransformer and execute dummy inference during FastAPI `lifespan` startup (cold load 24.5s eliminated; warm-up 129ms; initial query latency reduced from 21.4s to 30.11ms, ~710x speedup)
- [x] Implement standardized `GET /health/live` (liveness) and `GET /health/ready` (readiness) probes with 5-subsystem status checks, backward compatibility with `/health`, and zero secret/path disclosure
- [x] Implement graceful `SIGTERM` / `SIGINT` shutdown handler with cooperative workflow cancellation (`CancellationToken`), new workflow submission rejection (HTTP 503), terminal state immutability, and 5.0s worker thread draining
- [x] Flush SQLite WAL checkpoints cleanly on shutdown via `PRAGMA wal_checkpoint(PASSIVE)`
- [x] Implement deterministic next-startup crash recovery for interrupted workflows
- [x] Author dedicated 25-scenario test suite in `tests/test_application_lifecycle.py` (25/25 passed in 28.13s)
- [x] Author architectural documentation: `PHASE8_MODEL_PREWARMING.md`, `PHASE8_HEALTH_PROBES.md`, `PHASE8_GRACEFUL_SHUTDOWN.md`, and `PHASE8_TASK_8_4_LIFECYCLE_REPORT.md`

### 8.5 Lightweight Docker Containerization & Single-Host Deployment
- [x] Author production multi-stage `backend/Dockerfile` (`python:3.13-slim`, CPU PyTorch, non-root user `appuser:appgroup`, single Uvicorn worker with 5s graceful shutdown)
- [x] Author production multi-stage `frontend/Dockerfile` (`node:20-alpine` Vite build + `nginx:1.27-alpine` runtime)
- [x] Author hardened Nginx reverse proxy configuration (`frontend/nginx.conf` and `docker/nginx/nginx.conf`) with dedicated SSE unbuffered streaming (`proxy_buffering off`), 64 KB client body limit, and SPA routing
- [x] Author production `docker-compose.yml` with strict single-host resource limits (1.8 GB RAM cap for backend within 8 GB laptop host envelope), internal bridge network, and named persistent volumes (`orchestration_data`, `graph_data`, `chroma_data`, `model_cache`)
- [x] Author context-isolation `.dockerignore` files (`.dockerignore`, `backend/.dockerignore`, `frontend/.dockerignore`) preventing secret and live data leakage
- [x] Author production configuration template `.env.example` with cryptographically secure placeholders and instructions
- [x] Author transaction-safe online SQLite Backup & Recovery utilities (`scripts/backup_databases.py` and `scripts/restore_databases.py`) using SQLite Backup API
- [x] Author deployment validation suite in `scripts/validate_docker_deployment.py` (51 passed, 0 failed, 1 skipped)
- [x] Author deployment architectural manuals: `PHASE8_DOCKER_ARCHITECTURE.md`, `PHASE8_DEPLOYMENT_GUIDE.md`, `PHASE8_BACKUP_RESTORE_GUIDE.md`, and `PHASE8_TASK_8_5_DOCKER_DEPLOYMENT_REPORT.md`

### 8.6 Final Production Verification, Security Audit & Benchmark Sign-Off
- [x] Conduct automated OWASP API security, adversarial input, and penetration testing (`tests/test_security_audit_extended.py`, `tests/test_api_security.py`, `tests/test_orchestrator_auth.py` — 62 security tests passed)
- [x] Execute sustained multi-user performance benchmark verifying latency and memory stability within 1.8 GB container cap (peak RSS: 730.16 MB, 59.44% headroom, >6.8 GB host RAM free, median query embedding: 29.26 ms, median DAG workflow: 513.19 ms) (`scripts/measure_production_performance.py`)
- [x] Verify 100% preservation of database invariants: Legal KG (2,575 nodes, 5,102 edges, 11,308 prov, 458 temp), ChromaDB (5,946 legal chunks, 7 formulary chunks), and production guard flags (`False`/`0%`)
- [x] Execute all cumulative unit, integration, and E2E test suites across Phases 1–8 (535 tests and architectural checks passed with 100% success rate)
- [x] Execute SQLite `PRAGMA integrity_check` and `PRAGMA foreign_key_check` on all databases (`scripts/verify_database_integrity.py`)
- [x] Author comprehensive production documentation: `PHASE8_SECURITY_FINAL_AUDIT.md`, `PHASE8_PERFORMANCE_FINAL_BENCHMARK.md`, `PHASE8_DEPLOYMENT_ACCEPTANCE_CHECKLIST.md`, and `PHASE8_TASK_8_6_PRODUCTION_ACCEPTANCE_REPORT.md`

---

## Post-Phase 7: Retrieval Quality Remediation (RQ)
### Task RQ-0: Retrieval Quality Assessment & Improvement Architecture
- [x] Audit the 15 genuine retrieval misses from Phase 7 Task 7.6 benchmark
- [x] Classify failures into root causes: Statutory Authority/Intent (5), Dravidian morphology (3), English comparative routing (1), Botanical monographs (6)
- [x] Author `POST_PHASE7_RQ0_BASELINE_AND_FAILURE_ANALYSIS.md`

### Task RQ-1.1: Statutory Authority & Intent-Aware Reranking
- [x] Implement `StatutoryIntent` query taxonomy in `query_framing.py` across 6 languages
- [x] Recalibrate authority scoring in `reranker.py` with intent-aware bonuses and transparent diagnostics
- [x] Implement deterministic tie-breaking on `(-unbounded_score, -authority_delta, -raw_score, chunk_id)`
- [x] Author dedicated 12-test suite in `tests/test_rq1_1_statutory_reranker.py`
- [x] Verify Recall@1 (+5 scenarios to 59.26%) and Recall@5 (+5 scenarios to 70.37%)
- [x] Author `POST_PHASE7_RQ1_1_IMPLEMENTATION_REPORT.md`, `POST_PHASE7_RQ1_1_TEST_REPORT.md`, `POST_PHASE7_RQ1_1_RANKING_COMPARISON.md`, and reconciliation reports

### Task RQ-1.2: Dravidian Morphological Normalization & Indic Retrieval Optimization
- [x] Implement `DravidianMorphologicalNormalizer` in `dravidian_normalizer.py` for Telugu (-లో, -కి/-కు, -తో) and Kannada (-ನಲ್ಲಿ/-ಯಲ್ಲಿ, -ಗೆ/-ಕ್ಕೆ, -ದ/-ಯ, -ಅಡಿ/-ನಡಿ)
- [x] Upgrade statutory Schedule extraction with Unicode lookarounds and Kannada/Telugu terms
- [x] Expand multilingual terms for *The Drugs and Cosmetics Act, 1940* in `glossary.py` and `projector.py`
- [x] Restore Malayalam Ayurvedic Aahar intent classification in `reranker.py` and `query_framing.py`
- [x] Author dedicated 16-test suite in `tests/test_rq1_2_indic_morphological_normalization.py` (16/16 passed in 2.73s)
- [x] Resolve `SYN-TE-02` (Rank 1), `SYN-KN-02` (Rank 1), and `SYN-ML-06` (Rank 1)
- [x] Author `POST_PHASE7_RQ1_2_IMPLEMENTATION_REPORT.md`, `POST_PHASE7_RQ1_2_TEST_REPORT.md`, and `POST_PHASE7_RQ1_2_BENCHMARK_COMPARISON.md`

### Task RQ-1.3: English Comparative Fast-Path Elimination & Routing Remediation
- [x] Inspect English comparative retrieval path and document root cause in `POST_PHASE7_RQ1_3_INITIAL_INSPECTION.md`
- [x] Restrict English fast-path in `retrieval.py` to single-jurisdiction modes (`INDIA` and `INTERNATIONAL`)
- [x] Route English comparative queries through coordinated dual-retrieval and `ComparativeEvidenceSelector`
- [x] Implement relevance-aware filtering (`min_relevance_threshold`) and structured evidentiary gaps in `comparative_selector.py`
- [x] Author dedicated 10-test suite in `tests/test_rq1_3_english_comparative_retrieval.py` (10/10 passed in 32.25s)
- [x] Verify full regression suites (263 unique tests passing: 195 backend, 68 frontend)
- [x] Execute 60-scenario benchmark verification: resolve `SYN-EN-07` from Rank 7 (miss) to Rank 3/4 (hit in Top 5)
- [x] Verify exact parity at 87.50% Recall@5 (42/48 evaluable hits) across all 6 languages
- [x] Author `POST_PHASE7_RQ1_3_IMPLEMENTATION_REPORT.md`, `POST_PHASE7_RQ1_3_TEST_REPORT.md`, and `POST_PHASE7_RQ1_3_BENCHMARK_COMPARISON.md`

### Task RQ-1.4: Ayurvedic Botanical Monograph Ingestion & Chunk Indexing
- [x] Ingest official CDSCO Drugs Rules Rule 158B and PCIM&H API botanical monographs for multi-species ambiguous taxa (*Bacopa monnieri* vs *Centella asiatica*)
- [x] Fix regex boundary in `chunker.py` (`RULE_HEADER_PATTERN`) to support gazetted footnote numbers (`729[158B.`)
- [x] Index 3 structural chunks into `ayurveda_legal_corpus` (Rule 158B, API Vol. II *Bacopa*, API Vol. IV *Centella*) with 16-field schema and ADR-011 metadata
- [x] Expand Malayalam botanical recognition in `botanical_recognizer.py` and `botanical_entities.json` for `"ബ്രാഹ്മി"`
- [x] Refine `projector.py` to preserve ADR-011 dual-taxa projection on generic inquiries while specializing explicit binomial queries
- [x] Preserve `projection.projected_query` during botanical reranking in `retrieval.py` and calibrate botanical intent scoring in `reranker.py`
- [x] Author dedicated 19-test suite in `tests/test_rq1_4_botanical_monograph_retrieval.py` (19/19 passed in 26.23s)
- [x] Verify full regression census: 282 unique tests passing across 4 concentric suites with zero failures
- [x] Execute 60-scenario benchmark verification: resolve all 6 botanical misses (`SYN-*-08`) to Rank 1 (100% Hit in Top 5)
- [x] Achieve 100.00% Evaluable Recall@5 (48/48) and 88.89% Statutory Recall@5 (48/54); Evaluable MRR reaches 0.9035
- [x] Author `POST_PHASE7_RQ1_4_INITIAL_INSPECTION.md`, `POST_PHASE7_RQ1_4_IMPLEMENTATION_REPORT.md`, `POST_PHASE7_RQ1_4_TEST_REPORT.md`, and `POST_PHASE7_RQ1_4_BENCHMARK_COMPARISON.md`

### Task RQ-1.4.1: Provenance Correction & Structural Integrity Recovery
- [x] Audit RQ-1.4 provenance & chunking defects (`POST_PHASE7_RQ1_4_FINAL_PROVENANCE_RECONCILIATION.md`)
- [x] Fix `RULE_HEADER_PATTERN`, add `FOOTNOTE_ENTRY_PATTERN` and Rules-mode footnote/table guards in `chunker.py` (`19/19` chunker+parser tests passing)
- [x] Rebuild `en-rule-158` (`177–178`, Form 25D/25E intact) and `rule-158-b` (`178–181`, `effective_from=2010-08-10`, zero `158C` / synthetic `[ADR-011]`) from verified Drugs Rules PDF
- [x] Archive official Dept. of AYUSH `API-Part-I-Vol-2.pdf` (*Bacopa monnieri*, printed `pp. 25–27`, PDF `37–39`) and `API-Part-I-Vol-4.pdf` (*Centella asiatica*, printed `pp. 61–63`, PDF `81–83`); enforce Vol. VIII `NOT VERIFIED` status
- [x] Update `corpus_manifest.json` (`23 -> 25`), `botanical_entities.json` (`pp. 61–63`), `projector.py` licensing-scoped `Rule 158B`, and `reranker.py` / `retrieval.py` `original_query` single-taxon non-conflation
- [x] Upsert only the 4 repaired chunks to ChromaDB (`5,949 -> 5,949`, net delta `0`, `formulary=7` unchanged, `legal_kg.db` consistent)
- [x] Create provenance-corrected `data/eval/phase7_multilingual_synthesis_benchmark_v3.json` while preserving `v2` unmodified (`41/48 = 85.42%` Recall@1, `48/48 = 100.0%` Recall@5, `0.9035` MRR; `6/6` `SYN-*-08` Rank 1+2 monographs)
- [x] Author `POST_PHASE7_RQ1_4_1_PROVENANCE_RECOVERY_REPORT.md`

### Task RQ-1.5: Held-Out Multilingual Generalization Benchmark
- [ ] Design and execute held-out 60-scenario benchmark evaluating cross-lingual generalization on un-tuned queries
- [ ] Final retrieval quality remediation sign-off and closure
