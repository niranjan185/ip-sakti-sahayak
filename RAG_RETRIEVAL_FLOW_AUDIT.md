# IP-SAKTI Sahayak — Technical Audit: RAG Ingestion & Retrieval Pipeline
## End-to-End Technical Audit of Document Ingestion, Semantic Retrieval & Answer Synthesis

**Project:** IP-SAKTI Sahayak  
**Audit Milestone:** Post-Phase 8 Production Readiness Technical Audit  
**Audit Scope:** Read-Only Verification of Ingestion, Vector Storage, Retrieval & Answer Generation  
**Audit Date:** 2026-11-08  
**Classification:** Technical Architecture Audit & Data Flow Analysis  

---

## 1. Executive Summary

This report delivers a granular, code-verified audit of the complete Retrieval-Augmented Generation (RAG) architecture in **IP-SAKTI Sahayak**, tracing the lifecycle of legal documents from raw gazette and statutory PDFs through hierarchical chunking, vector indexing, multi-stage retrieval, authority-aware reranking, graph augmentation boundaries, and claim-level verification.

### Key Metrics & Architecture Summary:
- **Total Indexed Legal Chunks**: **5,946 chunks** in collection `ayurveda_legal_corpus`.
- **Classical Formulary Chunks**: **7 chunks** in collection `ayurveda_classical_formulary_corpus`.
- **Embedding Model**: `intfloat/multilingual-e5-small` (384-dimensional dense vectors, PyTorch CPU inference).
- **Vector Space & Metric**: ChromaDB persistent HNSW index configured with **cosine distance** (`hnsw:space: cosine`).
- **Metadata Envelope**: 16-field typed legal provenance schema (`LegalDocumentChunkMetadata`) serialized into flattened scalar attributes.
- **Retrieval Pipeline**: Query framing $\rightarrow$ Query embedding with `"query: "` prefix $\rightarrow$ ChromaDB semantic search with strict jurisdictional metadata filtering $\rightarrow$ Post-retrieval fail-closed boundary guard $\rightarrow$ Authority-aware reranking.
- **Jurisdiction Partitioning**: Hard sovereign separation between Indian domestic statutory acts (`INDIA`) and international treaties (`INTERNATIONAL`), with dual-retrieval coordination in `COMPARATIVE` mode.

---

## 2. Document Ingestion Pipeline Trace

The document ingestion pipeline processes legal PDFs without silent skipping or unverified text loss:

```mermaid
flowchart TD
    PDF["1. Raw Official PDFs<br/>(./databases/*.pdf)"] --> PARSER["2. PyMuPDF Parser<br/>(LegalDocumentParser)"]
    PARSER --> HASH["3. SHA-256 Provenance<br/>& Page Text Extraction"]
    HASH --> MANIFEST["4. Corpus Manifest Lookup<br/>(corpus_manifest.json)"]
    MANIFEST --> CHUNKER["5. Structural Legal Chunker<br/>(StructuralLegalChunker)"]
    CHUNKER --> META["6. 16-Field Metadata Envelope<br/>(LegalDocumentChunkMetadata)"]
    META --> EMBED["7. Passage Embedding Service<br/>(intfloat/multilingual-e5-small)"]
    EMBED --> CHROMA["8. Persistent ChromaDB<br/>(ayurveda_legal_corpus)"]
```

### 2.1. Stage 1: PDF Extraction (`LegalDocumentParser`)
- **Module**: [`backend/app/services/ingestion/parser.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/ingestion/parser.py)
- **Library**: `pymupdf` (MuPDF C-engine binding)
- **Functions**:
  - `calculate_sha256(file_path)` generates a deterministic cryptographic hash for document provenance.
  - `generate_document_id(file_path)` formats a stable canonical identifier (e.g. `doc-the_biological_diversity_act_with_amendment_2023`).
  - Extracts text page-by-page while preserving exact 1-indexed page bounds (`page_start`, `page_end`).
  - Evaluates character counts against `min_chars_threshold = 50` to flag unreadable scanned pages for OCR without silent failure.

### 2.2. Stage 2: Statutory Structural Chunking (`StructuralLegalChunker`)
- **Module**: [`backend/app/services/ingestion/chunker.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/ingestion/chunker.py)
- **Boundary Splitting Rules**:
  - **Statutory Acts**: `Chapter` $\rightarrow$ `Section` $\rightarrow$ `Subsection` $\rightarrow$ `Clause` $\rightarrow$ `Proviso` $\rightarrow$ `Explanation`.
  - **Subordinate Rules**: `Part` $\rightarrow$ `Rule` $\rightarrow$ `Sub-rule` $\rightarrow$ `Clause`.
  - **Schedules & Forms**: Dedicated regular expressions for Schedules (e.g., Drugs & Cosmetics First Schedule) and Forms (e.g., Form A, Form I).
  - **International Instruments**: `Part` / `Section` $\rightarrow$ `Article` $\rightarrow$ `Paragraph`.
- **Text Bounds**: Maximum chunk length `max_chunk_chars = 2500`, overlap `overlap_chars = 150`.
- **Inherited Context**: Every chunk records a `parent_context` breadcrumb (e.g., `[The Patents Act, 1970 > CHAPTER II > Section 3]`), preventing semantic disorientation during isolated retrieval.

### 2.3. Stage 3: Typed 16-Field Metadata Schema
Every chunk is validated against `LegalDocumentChunkMetadata` in [`backend/app/schemas/legal_document.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/schemas/legal_document.py):

| Field Name | Type | Description |
|---|---|---|
| `document_id` | `str` | Canonical identifier across all amendments (e.g., `doc-patents-1970`). |
| `version_id` | `str` | Amendment/enactment state identifier (e.g., `patents-act-1970-v2024`). |
| `parent_version_id` | `Optional[str]` | Immediate ancestor version identifier establishing statutory lineage. |
| `title` | `str` | Official legal title of the instrument. |
| `authority` | `str` | Issuing statutory authority (e.g., `Parliament of India`, `NBA`, `CDSCO`). |
| `jurisdiction` | `Jurisdiction` | Strict sovereign jurisdiction (`INDIA` or `INTERNATIONAL`). |
| `document_type` | `DocumentType` | Statutory classification (`Statute`, `Rule`, `Treaty`, `Regulation`). |
| `section_ref` | `str` | Specific pinpoint reference (e.g., `Section 3(p)`, `Rule 158B`, `Article 27.1`). |
| `effective_from` | `Optional[date]` | Enactment / coming into force date. |
| `effective_until` | `Optional[date]` | Repeal or amendment date (`null` if active). |
| `status` | `LegalStatus` | Enactment status (`ACTIVE`, `AMENDED`, `REPEALED`, `SUPERSEDED`). |
| `source_url` | `Optional[str]` | Canonical government publication URI. |
| `source_snapshot` | `Optional[str]` | Path to archived gazette PDF. |
| `snapshot_hash` | `Optional[str]` | SHA-256 hash of the archived source PDF. |
| `retrieval_date` | `date` | Timestamp of ingestion archival. |
| `applicable_domain` | `List[str]` | Sub-domain tags (e.g., `["IPR", "Traditional Knowledge", "Patents"]`). |

### 2.4. Stage 4: Passage Embedding & Vector Store Upsert
- **Module**: [`backend/app/services/retrieval/indexer.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/retrieval/indexer.py) & [`vector_store.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/retrieval/vector_store.py)
- **Model**: `intfloat/multilingual-e5-small`
- **Embedding Prefix**: Passages are prefixed with `"passage: "` per E5 specification.
- **Batch Size**: 32 chunks per batch.
- **Metadata Flattening**: Nested models are flattened into Chroma-compatible scalar values (strings, integers, floats) in `VectorStoreService.chunk_to_chroma_metadata()`.

### 2.5. Source Documents & Corpus Distribution
Inspection of `data/corpus_manifest.json` reveals **23 managed primary source instruments**:

| Document Scope | Canonical Source Files / Instruments |
|---|---|
| **Primary Indian Statutes** | The Patents Act, 1970; The Biological Diversity Act, 2002; The Biological Diversity (Amendment) Act, 2023; The Drugs and Cosmetics Act, 1940. |
| **Subordinate Rules & Gazettes** | Patent Rules, 2003; Patent (Amendment) Rules, 2024; Patent (Second Amendment) Rules, 2024; Biological Diversity Rules, 2004; Biological Diversity (Amendment) Rules; Drugs and Cosmetics Rules, 1945 (as amended up to 2024). |
| **Pharmacopoeias & Regulations** | Ayurvedic Pharmacopoeia of India (API Parts I & II); Ayurvedic Formulary of India (AFI Parts I–III); FSSAI Ayurveda Aahar Product Regulations, 2022. |
| **International Treaties** | WTO TRIPS Agreement, 1994; Convention on Biological Diversity (CBD), 1992; Nagoya Protocol on ABS, 2010; WIPO Treaty on Intellectual Property, Genetic Resources and Associated Traditional Knowledge (GRATK), 2024. |
| **Foreign Regulatory Guidance** | US FDA Botanical Drug Development Guidance, 2016; EU Directive 2004/24/EC on Traditional Herbal Medicinal Products. |

---

## 3. Semantic Retrieval Pipeline Trace

Tracing a representative query through the live system:
**Query:** `"Is Ashwagandha extract patentable under Section 3(p) of the Indian Patents Act?"`

```mermaid
flowchart TD
    Q["1. User Query & Scope<br/>(jurisdiction=INDIA, top_k=5)"] --> QF["2. Query Framer<br/>(Entities, Category, Section Identification)"]
    QF --> QE["3. Query Embedding<br/>('query: ...' via E5-small)"]
    QE --> CR["4. ChromaDB HNSW Search<br/>(where={'jurisdiction': 'INDIA'}, candidate_k=200)"]
    CR --> BG["5. Fail-Closed Boundary Guard<br/>(Drop non-INDIA chunks)"]
    BG --> RR["6. Authority-Aware Reranker<br/>(Statutory hierarchy + Section 3(p) matching)"]
    RR --> GA{"7. Production Canary Flag<br/>(HYBRID_PRODUCTION_ENABLED)"}
    GA -- "False (Production Baseline)" --> VE["8. Vector-Only Admitted Evidence<br/>(Top 5 Chunks)"]
    GA -- "True (Canary)" --> HE["Graph-Augmented Evidence"]
    VE --> GEN["9. Grounded Answer Synthesis & Verification"]
```

### 3.1. Stage-by-Stage Trace

#### Step 1: Query Framing (`QueryFramer`)
- **Module**: [`backend/app/services/retrieval/query_framing.py`](file:///d:/projects/ip-sakti-sahayak/backend/app/services/retrieval/query_framing.py)
- Decomposes the user query into:
  - **Category**: `ELIGIBILITY_PATENTABILITY` & `TRADITIONAL_KNOWLEDGE_ASU`.
  - **Extracted Section**: `Section 3(p)`.
  - **Extracted Entity**: `Ashwagandha extract`.
  - **Statute Reference**: `The Patents Act, 1970`.

#### Step 2: Query Embedding (`EmbeddingService`)
- Formats input with `"query: "` prefix:
  `"query: Is Ashwagandha extract patentable under Section 3(p) of the Indian Patents Act?"`
- Generates 384-dimensional normalized float vector.

#### Step 3: ChromaDB Retrieval (`VectorStoreService`)
- **Collection**: `ayurveda_legal_corpus`.
- **Query Filter**: `where = {"jurisdiction": "INDIA"}`.
- **Candidate Pool**: Retrieves `candidate_k = max(top_k * 40, 200) = 200` candidate chunks.
- **Distance Metric**: Computes HNSW cosine distance $d \in [0, 2]$. Converts distance to similarity score:
  $$\text{score} = \max(0.0, \min(1.0, 1.0 - d))$$

#### Step 4: Fail-Closed Boundary Guard (`enforce_boundary_guard`)
- Inspects every candidate chunk. Drops any chunk where `metadata.jurisdiction` is missing or does not strictly equal `INDIA`.

#### Step 5: Authority-Aware Reranking (`AuthorityAwareReranker`)
- Evaluates the 200 candidates against legal authority rules:
  1. **Statutory Baseline**: Primary statutory Acts receive $+0.03$ boost.
  2. **Direct Section Pinpoint**: Chunks matching `Section 3` or `Section 3(p)` receive up to $+0.08$ boost.
  3. **Narrative Deprioritization**: Unstructured gazette preambles or press releases receive $-0.08$ penalty.
  4. **Product Category Match**: ASU proprietary and classical formulations receive category alignment weights.
- Sorts descending by final rerank score and slices top $k=5$.

#### Step 6: Graph Augmentation Gate
- In single-query production endpoints (`query.py`), `HYBRID_PRODUCTION_ENABLED` and `HYBRID_CANARY_ENABLED` are set to `False`.
- The system bypasses graph integration and returns the pure vector-retrieved chunks as `VECTOR_ONLY`.
- In multi-source orchestration (`execution_engine.py`), if the planner generates a graph task, `GraphAdapter` queries `data/graph/legal_kg.db` via `GraphEngine.traverse(max_depth=2)`.

---

## 4. Answer Generation & Two-Tier Verification

Answer synthesis guarantees that emitted legal assertions are grounded in retrieved chunks:

### 4.1. Grounding Prompt Construction (`build_grounding_prompt`)
When external LLM is configured, the system builds an immutable grounding prompt:
- Injects authoritative citation tags: `[Ref: document_id | section_ref | version_id]`.
- Formats each source chunk with statutory authority, document title, section pinpoint, hierarchy, and content.
- Enforces strict rules:
  - Answer using ONLY the provided Source Chunks.
  - Every substantive assertion must be immediately followed by the exact Citation Tag.
  - Distinguish primary legislation from subordinate rules.
  - Never invent section numbers or effective dates.
  - Never provide legal advice.

### 4.2. Deterministic Grounded Synthesis (`generate_deterministic_synthesis`)
When LLM credentials are not configured (active baseline):
- **Premise Correction**: Detects queries mistakenly presuming traditional knowledge is patentable, explicitly inserting statutory clarification that Section 3(p) excludes traditional knowledge.
- **Verbatim Provisions**: Directly extracts provision texts from the top-ranked retrieved chunks.
- **Exact Citation Pinpointing**: Appends the corresponding `[Ref: doc_id | section_ref | version_id]` tag to each sentence.

### 4.3. Post-Generation Verification Pipeline
1. **Atomic Claim Extraction (`ClaimAlignmentVerifier`)**: Decomposes answer into individual propositional statements using punctuation and citation-preserving regex.
2. **Claim-Evidence Alignment**: Verifies semantic entailment against retrieved chunk content. Tests contradiction patterns:
   - Traditional knowledge patentability exclusion (Section 3(p)).
   - Prior approval for biological resource access (Section 3 BDA).
   - Territoriality boundaries (Indian statutes do not govern USPTO/EPO).
   - Treaty non-self-execution (TRIPS/CBD do not grant national patents).
   - Foreign regulatory boundaries (FDA/EMA do not govern domestic Indian ASU licensing).
3. **Citation Verification (`CitationVerifier`)**: Extracts all `[Ref: ...]` tags, parses document IDs, section pinpoints, and versions, and confirms exact provenance parity with retrieved chunks.
4. **Safe Abstention Gate (`SafeAbstentionService`)**: If claims are unsupported, citations unverified, domain out-of-scope, or jurisdiction ambiguous, the system safely abstains (`is_abstention = True`).

---

## 5. Audit Conclusion

The RAG retrieval and ingestion architecture in **IP-SAKTI Sahayak** is rigorous, deterministic, and citation-faithful:
1. **Zero Text Loss**: Structural statutory chunking preserves section hierarchy and 16-field provenance.
2. **Strict Sovereign Partitioning**: Domestic and international provisions cannot contaminate each other.
3. **Fail-Closed Verification**: Generated answers cannot reach users without passing claim alignment and citation verification.

