# Phase 7 — Task 7.1: Implementation Report
# Indic Language Understanding, Normalization & Protected Legal Glossaries

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 7 — Task 7.1  
**Architectural Baseline:** ADR-015, ADR-011, Phase 7 Architecture Roadmap  
**Status:** COMPLETE (100% Tests Passing, Zero Regressions)  
**Date:** November 2026  

---

## 1. Executive Summary

Phase 7 Task 7.1 has successfully implemented and verified the modular **Indic Language Understanding Subsystem** (`IndicLanguageUnderstandingSubsystem`) for IP-SAKTI Sahayak.

The subsystem equips the platform with native linguistic handling across 6 target languages:
1. **English (`en`)**
2. **Hindi (`hi`)**
3. **Telugu (`te`)**
4. **Tamil (`ta`)**
5. **Kannada (`kn`)**
6. **Malayalam (`ml`)**

The design strictly obeys the single-host, zero-external-daemon requirements of **ADR-015** (no external translation APIs, no Bhashini cloud calls, no neural parameter bloat) and preserves the botanical multi-species integrity mandate of **ADR-011**.

All 57 unit and integration tests passed in 2.37s. All 87 existing regression tests (retrieval, persistence, API security, and lifecycle) passed with 100% fidelity.

---

## 2. Implemented Codebase Artifacts

The following new and modified components constitute the Task 7.1 delivery:

### 2.1 Pydantic Data Contracts (`backend/app/schemas/multilingual.py`)
- **`LanguageCode`**: Enum covering `en`, `hi`, `te`, `ta`, `kn`, `ml`, and `unknown`.
- **`ScriptType`**: Enum covering `latin`, `devanagari`, `telugu`, `tamil`, `kannada`, `malayalam`, and `unknown`.
- **`GlossaryCategory`**: Enums for Categories A through J.
- **`LegalProvisionKind`**: Provision classification (`section`, `rule`, `article`, `schedule`, `order`).
- **`LegalReferenceCandidate`**: Precise data contract containing surface text, canonical normalized reference, provision number, subclause pinpoint, instrument hint, verification status, and ambiguity flags.
- **`BotanicalEntityMatch`**: Vernacular botanical extraction contract linking to standard taxonomic binomials, authority bodies (PCIM&H, BSI), and preserving ADR-011 candidate species lists.
- **`ProtectedTermMatch`**: Statutory ontology match contract linking surface tokens to controlled legal glossaries.
- **`LanguageUnderstandingResult`**: Unified analysis payload holding original input, normalized text, detected language/script, confidence, extracted references, botanical entities, protected terms, and advisory warnings.

### 2.2 Language & Script Detection (`backend/app/services/multilingual/language_detector.py`)
- In-memory script analyzer using exact Unicode codepoint frequencies.
- Evaluates script dominance ratio ($N_{\text{dom}} / N_{\text{total}}$).
- Flags mixed-script and code-switching queries (`is_mixed_language = True`).
- Detects transliterated Romanized Indic queries (e.g., Hinglish) via compiled phonetic marker dictionaries.
- Respects client-supplied `query_language` overrides with confidence scoring calibration.
- Rejects empty, punctuation-only, or unsupported scripts with `LanguageCode.UNKNOWN` and zero confidence.

### 2.3 Safe Query Normalization (`backend/app/services/multilingual/normalizer.py`)
- Applies Unicode NFC normalization to resolve canonical equivalence across all Indic scripts.
- Strips excess whitespace, leading/trailing blanks, and non-printable control characters.
- Translates Indic numerals (`०-९`, `౦-౯`, `௧-௯`, `೦-೯`, `൦-൯`) to standard ASCII digits while strictly preserving statutory punctuation.
- Collapses repetitive punctuation bursts (`???`, `!!!`) while explicitly retaining valid 3-dot ellipses (`...`).
- Strictly preserves Latin binomial nomenclature (*Withania somnifera*), Sanskrit IAST diacritics (*Śuśruta*, *Bheṣaja*), and statutory parentheses (`Section 3(p)`).

### 2.4 Protected Legal Glossary (`backend/app/services/multilingual/glossary.py`)
- Houses 10 protected legal and regulatory categories (A through J).
- Prevents semantic loss or dangerous translation of statutory provisions, regulatory forms, classical formulary treatises, and core Ayurvedic pharmacological concepts.
- Cross-indexes vernacular representations in Hindi, Telugu, Tamil, Kannada, and Malayalam against canonical English statutory nomenclature.
- Versioned as immutable ontology `v1.0.0`.

### 2.5 Cross-Lingual Legal Reference Extractor (`backend/app/services/multilingual/legal_reference_extractor.py`)
- Regex-based pinpoint extraction for Sections, Rules, Articles, and Schedules across all 6 languages:
  - English: `Section 3(p)`, `Rule 158B`, `Article 27`
  - Hindi: `धारा 3(p)`, `नियम 158B`, `अनुच्छेद 27`
  - Telugu: `సెక్షన్ 3(p)`, `రూల్ 158B`, `ఆర్టికల్ 27`
  - Tamil: `பிரிவு 3(p)`, `விதி 158B`, `பிரிவு 27`
  - Kannada: `ಕಲಂ 3(p)`, `ನಿಯಮ 158B`, `ಆರ್ಟಿಕಲ್ 27`
  - Malayalam: `വകുപ്പ് 3(p)`, `ചട്ടം 158B`, `ആർട്ടിക്കിൾ 27`
- Infers instrument hints (Patents Act 1970, Biological Diversity Act 2002, Drugs and Cosmetics Rules 1945, TRIPS Agreement 1994).
- Implements statutory punctuation preservation preventing truncation of clause brackets.
- Detects incomplete statutory references (e.g. standalone `"धारा"` lacking a provision number) and flags them with `is_ambiguous = True`.

### 2.6 Botanical Entity Recognizer (`backend/app/services/multilingual/botanical_recognizer.py`)
- Maps vernacular botanical names in all target languages to scientific binomials.
- Enforces ADR-011 compliance: explicitly flags multi-species vernacular entities (*Brahmi* $\rightarrow$ *Bacopa monnieri* / *Centella asiatica*; *Shankhapushpi* $\rightarrow$ *Convolvulus pluricaulis* / *Evolvulus alsinoides* / *Clitoria ternatea*) with `is_ambiguous = True` and attaches candidate species.

### 2.7 Unified Subsystem Facade (`backend/app/services/multilingual/facade.py`)
- `IndicLanguageUnderstandingSubsystem.analyze_query(query, language_override)`:
  - Preserves exact byte-level `original_query`.
  - Executes normalization pipeline.
  - Runs language and script detection.
  - Extracts legal reference candidates and evaluates statutory ambiguity.
  - Recognizes botanical entities and preserves multi-species ambiguity.
  - Cross-references protected legal terms against the 10-category glossary.
  - Assembles comprehensive advisory warnings.

### 2.8 Backward-Compatible Query Schemas (`backend/app/schemas/query.py`)
- Extended `QueryRequest` with non-breaking optional fields:
  - `query_language: Optional[LanguageCode] = None`
  - `response_language: Optional[LanguageCode] = None`
- Extended `QueryResponse` with non-breaking optional field:
  - `multilingual_context: Optional[Dict[str, Any]] = None`

---

## 3. Test & Verification Summary

The test execution suite confirmed complete functional correctness:

```
tests/test_multilingual_nlu.py::TestLanguageDetection (13 tests) .................... PASSED
tests/test_multilingual_nlu.py::TestQueryNormalization (10 tests) ................... PASSED
tests/test_multilingual_nlu.py::TestLegalReferenceExtraction (11 tests) ............. PASSED
tests/test_multilingual_nlu.py::TestBotanicalTerminologyRecognition (7 tests) ....... PASSED
tests/test_multilingual_nlu.py::TestProtectedLegalGlossary (7 tests) ................. PASSED
tests/test_multilingual_nlu.py::TestIndicLanguageUnderstandingSubsystem (9 tests) ... PASSED
============================= 57 passed in 2.37s =============================
```

### Regression Verification:
- `tests/test_retrieval.py`: 12 passed in 4.59s.
- `tests/test_orchestrator_persistence.py`: 20 passed in 4.07s.
- `tests/test_api_security.py`: 30 passed in 14.15s.
- `tests/test_application_lifecycle.py`: 25 passed in 71.43s.
- **Zero regressions detected.**

---

## 4. Architectural Boundaries Preserved

1. **No External Network Calls**: Zero calls made to external translation APIs or cloud endpoints.
2. **No Model Weight Inflation**: Zero additional parameters loaded into memory; RAM usage remains well below the ADR-015 1.8 GB container boundary.
3. **Task Scope Protection**: Task 7.2 (Bilingual Query Projection and ChromaDB retrieval modifications) was NOT initiated, remaining cleanly decoupled for the next milestone.
4. **Database Immutability**: `workflows.db`, `legal_kg.db` (2,575 nodes, 5,102 edges), and `chroma_db` (5,946 chunks) remained strictly untouched.

