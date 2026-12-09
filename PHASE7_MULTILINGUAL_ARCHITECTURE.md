# IP-SAKTI Sahayak — Multilingual Indic Architecture Specification
## Architectural Blueprint for Cross-Lingual Legal Retrieval, Indic Language Understanding & Verifiable Synthesis

**Project:** IP-SAKTI Sahayak  
**Document Identifier:** PHASE7-ARCH-001  
**Milestone:** Phase 7.0 — Multilingual Indic Architecture Assessment  
**Architectural Authority:** ADR-015, ADR-009, ADR-014  
**Date:** 2026-11-08  
**Status:** DRAFT / PENDING ARCHITECTURAL APPROVAL  

---

## 1. Architectural Vision & Principles

The primary design principle of Phase 7 is **statutory grounding with vernacular accessibility**:
1. **Statutory Primacy**: The legal corpus remains anchored in the authoritative English statutory enactments (5,946 chunks in ChromaDB). Unofficial translations are informational guidance, never authoritative enactments.
2. **Dual-Representation Cross-Lingual Retrieval**: Direct multilingual dense embedding via `intfloat/multilingual-e5-small` is augmented by a deterministic statutory entity projection layer, preventing cross-lingual retrieval drift.
3. **Deterministic Core with Optional Cloud Enhancement**: The core system operates 100% offline using deterministic bilingual synthesis templates. Cloud LLMs (e.g. Gemini 2.5 Flash) provide optional narrative fluidity, subject to strict post-generation verification.
4. **Bilingual Dual-Panel UI**: The user interface renders fluent Indic guidance alongside verbatim, citation-pinned English statutory excerpts.
5. **Zero Resource Blowup (ADR-015)**: The complete multilingual architecture stays within the **1,800 MB (1.8 GB) RAM container limit** on an 8 GB RAM laptop host, loading zero multi-gigabyte models locally.

---

## 2. End-to-End System Topology

```mermaid
flowchart TD
    subgraph UI ["Frontend Interface (React / Vite)"]
        UI_LANG["Language Selector (en, hi, te, ta, kn, ml)"]
        UI_INP["Query Input (Text / Speech)"]
        UI_OUT["Bilingual Response View<br/>(Indic Narrative + English Source Pinpoints)"]
    end

    subgraph API ["FastAPI Gateway & Hardening (Phase 8.3)"]
        AUTH["Principal Auth Guard (get_current_principal)"]
        RATE["RateLimiter & SizeLimit (64 KB JSON / 2 MB Audio)"]
    end

    subgraph NLU ["Indic Language Understanding Subsystem (Task 7.1)"]
        LANG_DET["LanguageDetector (Script Check + Statistical)"]
        NORM["QueryNormalizer (Unicode NFKC, Sanitizer)"]
        XLIT["TransliterationHandler (IndicXlit / Phonetic Rules)"]
        GLOSS["ProtectedLegalGlossary (Statutory Section Lock)"]
        BOT["BotanicalSynonymService (Vernacular to Scientific)"]
        PROJ["BilingualQueryProjector (Dual Query Generation)"]
    end

    subgraph RET ["Cross-Lingual Retrieval Engine (Task 7.2)"]
        EMBED["EmbeddingService (multilingual-e5-small)"]
        CHROMA[("Persistent ChromaDB<br/>ayurveda_legal_corpus<br/>(5,946 Chunks)")]
        GUARD["Fail-Closed Boundary Guard (INDIA / INTL)"]
        RERANK["AuthorityAwareReranker (Statute Hierarchy & Sections)"]
    end

    subgraph GEN ["Multilingual Generation & Verification (Task 7.3)"]
        SYNTH_ROUTE{"LLM Configured?"}
        DET_SYNTH["Deterministic Bilingual Synthesizer (Offline Baseline)"]
        LLM_SYNTH["Cloud LLM Generator (Gemini 2.5 Flash / Constrained)"]
        VERIF["Two-Tier Verification Engine<br/>• ClaimAlignmentVerifier<br/>• CitationVerifier (100% Match)<br/>• SafeAbstentionService"]
    end

    UI_LANG --> API
    UI_INP --> API
    API --> AUTH --> RATE --> NLU
    NLU --> PROJ
    PROJ --> RET
    RET --> GEN
    GEN --> VERIF
    VERIF --> UI_OUT
```

---

## 3. Subsystem Architectural Specifications

### 3.1. Indic Language Understanding Subsystem (ILUS)
Located in `backend/app/services/multilingual/`:

```
backend/app/services/multilingual/
├── __init__.py
├── language_detector.py        # Hybrid Unicode script + statistical detection
├── normalizer.py               # Unicode NFKC, ZWJ/ZWNJ cleanup, punctuation
├── transliteration.py          # Latin-to-Indic / Indic-to-Latin transliteration
├── glossary.py                 # Protected statutory terms & section regexes
├── botanical_synonyms.py       # Vernacular-to-binomial Sanskrit/Latin ontology
├── query_projector.py          # Bilingual query constructor for ChromaDB
└── models.py                   # Pydantic schemas for multilingual requests
```

#### A. Hybrid Language Detector (`LanguageDetector`)
- **Fast-Path Heuristic**: Inspects Unicode code point blocks:
  - Devanagari: `U+0900` to `U+097F` (Hindi, Sanskrit)
  - Telugu: `U+0C00` to `U+0C7F`
  - Tamil: `U+0B80` to `U+0BFF`
  - Kannada: `U+0C80` to `U+0CFF`
  - Malayalam: `U+0D00` to `U+0D7F`
  - Basic Latin: `U+0000` to `U+007F` (English, transliterated Indic)
- **Script Purity Metric**: Calculates proportion of script characters. If script purity $\ge 0.40$, assigns target Indic language deterministically with zero latency ($< 0.1\text{ ms}$, 0 MB RAM).
- **Statistical Fallback**: For ambiguous Latin-script queries (e.g. Hinglish or Tenglish), uses lightweight n-gram trigram frequency lookup.

#### B. Query Normalizer (`QueryNormalizer`)
- Executes Python `unicodedata.normalize('NFKC', text)`.
- Strips stray formatting characters, cleans redundant zero-width non-joiners (`\u200c`) and joiners (`\u200d`) that disrupt tokenization.
- Converts full-width numbers and punctuation into standard ASCII digits and punctuation.

#### C. Protected Legal Glossary (`ProtectedLegalGlossary`)
- Implements an immutable regex and lookup table of statutory anchors:
  - English: `Section 3(p)`, `Section 3(e)`, `Section 25`, `Section 73`, `The Patents Act, 1970`
  - Hindi: `धारा 3(p)`, `धारा 3(e)`, `पेटेंट अधिनियम, 1970`, `राष्ट्रीय जैव विविधता प्राधिकरण`
  - Telugu: `సెక్షన్ 3(p)`, `పేటెంట్ చట్టం, 1970`, `జాతీయ జీవవైవిధ్య ప్రాధికార సంస్థ`
  - Tamil: `பிரிவு 3(p)`, `காப்புரிமைச் சட்டம், 1970`, `தேசிய பல்லுயிர் ஆணையம்`
  - Kannada: `ಸೆಕ್ಷನ್ 3(p)`, `ಪೇಟೆಂಟ್ ಕಾಯ್ದೆ, 1970`, `ರಾಷ್ಟ್ರೀಯ ಜೀವವೈವಿಧ್ಯ ಪ್ರಾಧಿಕಾರ`
  - Malayalam: `സെക്ഷൻ 3(p)`, `പേറ്റന്റ് നിയമം, 1970`, `ദേശീയ ജൈവവൈവിധ്യ അതോറിറ്റി`
- **Locking Invariant**: When an Indic statutory expression is recognized, its canonical English statutory counterpart is locked and appended to the retrieval projection to guarantee retrieval precision.

#### D. Botanical & Ayurvedic Synonym Map (`BotanicalSynonymService`)
- Maps over 250 canonical Ayurvedic medicinal plants across the 6 languages:

| Classical Sanskrit | Binomial Botanical | Hindi | Telugu | Tamil | Kannada | Malayalam |
|---|---|---|---|---|---|---|
| *Ashwagandha* | *Withania somnifera* | Asgandh | Penneru | Amukkara | Asagaddi | Amukkuram |
| *Haridra* | *Curcuma longa* | Haldi | Pasupu | Manjal | Arisina | Manjal |
| *Brahmi* | *Bacopa monnieri* | Brahmi | Sambarenu | Neerbrahmi | Ondelaga | Brahmi |
| *Guduchi* | *Tinospora cordifolia* | Giloy | Tippatiga | Seenthil | Amrutha Balli | Chithramruthu |
| *Amalaki* | *Phyllanthus emblica* | Amla | Usiri | Nelli | Nellikai | Nellikka |

---

### 3.2. Cross-Lingual Dual-Representation Retrieval Strategy
As revealed by live empirical testing during Phase 7.0, zero-shot cross-lingual retrieval with `multilingual-e5-small` alone suffers from vocabulary fragmentation and semantic drift when specialized Indic legal terms query an English corpus.

The architecture solves this via **Bilingual Query Projection**:

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant QF as Query Understanding
    participant PROJ as BilingualQueryProjector
    participant ES as EmbeddingService (E5)
    participant VS as VectorStore (ChromaDB)
    participant RR as AuthorityAwareReranker

    User->>QF: "क्या अश्वगंधा अर्क धारा 3(p) के तहत पेटेंट योग्य है?"
    QF->>PROJ: Extract entities: Ashwagandha, Section 3(p), Patents Act
    PROJ->>ES: Formatted Query: "query: क्या अश्वगंधा अर्क धारा 3(p) के तहत पेटेंट योग्य है? (Withania somnifera, Section 3(p), The Patents Act, 1970)"
    ES->>VS: Query vector (384-d float) with where={'jurisdiction': 'INDIA'}
    VS-->>RR: 200 Candidate Chunks
    RR-->>User: Top-5 Verified Chunks (Section 3 Patents Act #1)
```

1. **Original Text Preservation**: The native Indic sentence is retained in the query string to capture nuances and linguistic context.
2. **Canonical Statutory Anchor Append**: The canonical English statutory terms (*Section 3(p)*, *The Patents Act, 1970*, *Withania somnifera*) are appended in parentheses.
3. **Preserved Reranking Rules**: The authority-aware reranker evaluates statutory hierarchy, section pinpoint matching, and product category boosts, producing 100% recall on the primary statute.

---

### 3.3. Multilingual Answer Synthesis Architecture

```mermaid
flowchart TD
    EVIDENCE["Admitted English Evidence Chunks<br/>(Top 5 Chunks with Citations)"] --> ROUTE{"LLMService.is_configured?"}
    
    ROUTE -- "False (Default / Zero-Cloud)" --> DET["Deterministic Bilingual Synthesizer<br/>(Template Engine with Exact Citation Tags)"]
    ROUTE -- "True (Cloud Enabled)" --> LLM["Google Gemini 2.5 Flash<br/>(Structured Grounding Prompt with Indic Instructions)"]
    
    DET --> POST["Post-Generation Pipeline"]
    LLM --> POST
    
    subgraph POST ["Strict Two-Tier Verification"]
        EXT["Claim Extraction (Propositional Statements)"]
        ALIGN["ClaimAlignmentVerifier (Cross-Lingual Guard)"]
        CIT["CitationVerifier (100% Provenance Parity)"]
        GATE{"Validation Passed?"}
        ABSTAIN["Safe Abstention Service<br/>(EvidenceLevel.ABSTAIN)"]
        ACCEPT["QueryResponse<br/>• Indic Narrative Explanation<br/>• Authoritative English Citations"]
        
        EXT --> ALIGN --> CIT --> GATE
        GATE -- "No" --> ABSTAIN
        GATE -- "Yes" --> ACCEPT
    end
```

#### Two Synthesis Modes:

##### Mode 1: Deterministic Structured Synthesis (Default Baseline)
- Operates with **zero external API calls** and **zero additional model RAM**.
- Utilizes pre-compiled, legally validated multilingual answer templates for:
  - Standard statutory guidance.
  - Section 3(p) traditional knowledge exclusions and premise corrections.
  - Section 3(e) synergistic combinations.
  - Biodiversity Act / NBA prior approval requirements.
  - Formulations under the Drugs & Cosmetics Act (Rule 158B).
  - Comparative cross-jurisdictional guidance (Indian law vs. TRIPS/CBD/Nagoya).
- Pairs each translated statutory finding directly with its English source excerpt and `[Ref: doc_id | section_ref | version_id]` tag.

##### Mode 2: Cloud LLM Synthesis (Optional / Configurable)
- Configured via `Settings.LLM_PROVIDER = "gemini"` and `Settings.LLM_MODEL_NAME = "gemini-2.5-flash"`.
- Uses a tightly constrained grounding prompt:
  ```text
  You are IP-SAKTI Sahayak, an AI research assistant specializing in Ayurvedic IPR.
  Synthesize the answer in {TARGET_LANGUAGE} strictly using the provided English statutory chunks.
  
  MANDATORY LEGAL RULES:
  1. Every substantive legal fact must immediately include its exact Citation Tag: [Ref: doc_id | section_ref | version_id].
  2. Do NOT invent legal provisions, section numbers, or notifications.
  3. Keep botanical names and official statutory titles in both {TARGET_LANGUAGE} and standard English.
  4. Provide an informational explanation, not legal advice.
  ```
- **Fail-Open Fallback**: If the remote LLM call times out (3.0s), raises an exception, or fails post-generation validation, the system **automatically drops back to Deterministic Synthesis** without user-facing error.

---

## 4. Frontend Dual-Language Presentation Design

The user interface (`frontend/src/`) is upgraded to present a **Bilingual Dual-Panel Accordion**:

```
┌────────────────────────────────────────────────────────────────────────┐
│  IP-SAKTI Sahayak — IPR & Regulatory Guidance for Ayurveda             │
│  [ Language: हिन्दी (Hindi) ▼ ]  [ Status: Ready ]  [ User: Demo ]     │
├────────────────────────────────────────────────────────────────────────┤
│  Query: क्या अश्वगंधा अर्क धारा 3(p) के तहत पेटेंट योग्य है?            │
├────────────────────────────────────────────────────────────────────────┤
│  ▼ 1. विधिक मार्गदर्शन (Hindi Legal Explanation)                       │
│  भारतीय पेटेंट अधिनियम, 1970 के अनुसार, पारंपरिक ज्ञान के रूप में ज्ञात  │
│  अश्वगंधा (Withania somnifera) के अर्क को सीधे पेटेंट नहीं कराया जा   │
│  सकता है। धारा 3(p) स्पष्ट रूप से पारंपरिक ज्ञान को आविष्कार मानने से   │
│  बाहर रखती है।                                                         │
│  [Ref: doc-73b5bf10_b04e_4f45_abef_87ff117315dc | Section 3 | v1]     │
│                                                                        │
│  ► प्रामाणिक अधिनियम स्रोत (Authoritative English Statutory Excerpt)   │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ The Patents Act, 1970 — Section 3(p)                             │  │
│  │ "What are not inventions.— The following are not inventions      │  │
│  │  within the meaning of this Act,— (p) an invention which in      │  │
│  │  effect is traditional knowledge or which is an aggregation or   │  │
│  │  duplication of known properties of traditionally known          │  │
│  │  component or components."                                       │  │
│  │  [Verified Citation: IPO Gazette / Central Act 39 of 1970]       │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                                                        │
│  Evidence Indicator: [ HIGH (Authoritative Primary Statute) ]          │
│  Disclaimer: Informational guidance only. Not formal legal advice.     │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 5. Architectural Invariant Preservation

| Production Invariant | Enforcement Mechanism in Multilingual Phase 7 |
|---|---|
| **Jurisdiction Segregation** | `enforce_boundary_guard` strictly drops non-matching chunks before Indic synthesis. |
| **Citation Authenticity** | `CitationVerifier` extracts all `[Ref: ...]` tags and verifies 100% provenance against ChromaDB metadata. |
| **Claim Alignment** | `ClaimAlignmentVerifier` tests Indic sentences against contradiction patterns for Section 3(p), ABS, and territoriality. |
| **Safe Abstention** | `SafeAbstentionService` activates if retrieval relevance $< 0.70$ or evidence is unverified. |
| **Resource Envelope** | Zero multi-gigabyte models loaded in host memory; memory budget capped at $\le 400\text{ MB}$ additional RAM. |
| **Single-Host Security** | Phase 8.3 middlewares (CORS, 64 KB body cap, JWT auth, rate limiting) protect all multilingual routes. |

