# IP-SAKTI Sahayak — Phase 7 Implementation Roadmap
## Engineering Roadmap: Multilingual Indic Architecture, Cross-Lingual Retrieval & Voice Interface

**Project:** IP-SAKTI Sahayak  
**Document Identifier:** PHASE7-ROADMAP-001  
**Milestone:** Phase 7.0 — Multilingual Indic Architecture Assessment  
**Architectural Authority:** ADR-015, ADR-009, ADR-014  
**Date:** 2026-11-08  
**Status:** DRAFT / PENDING ARCHITECTURAL APPROVAL  

---

## 1. Roadmap Overview & Phasing Principles

Phase 7 implements multilingual Indic capabilities and voice accessibility across **6 target languages** (English, Hindi, Telugu, Tamil, Kannada, Malayalam).

The implementation strictly follows the established engineering standards:
1. **Incremental Bounded Tasks**: Decomposed into 6 independent tasks (7.1 through 7.6).
2. **Preservation of Baselines**: The production-hardened single-query endpoint (`POST /api/v1/query`), multi-source orchestrator (`/api/v1/orchestrator/`), SQLite WAL persistence, authentication, and security middleware remain 100% operational at every step.
3. **Fail-Open & Fallback Design**: If multilingual services fail, timeout, or encounter unsupported languages, the system gracefully falls back to the English deterministic baseline without crashing.
4. **Zero Local Memory Spikes (ADR-015)**: The complete Phase 7 footprint is bounded under $\le 200\text{ MB}$ additional RAM, preserving the 1.8 GB container ceiling on an 8 GB RAM laptop host.

---

## 2. Master Implementation Gantt / Dependency Sequence

```mermaid
flowchart TD
    T70["Task 7.0: Architecture Assessment<br/>(COMPLETED)"] --> T71["Task 7.1: Language Understanding,<br/>Normalization & Glossaries<br/>(COMPLETED)"]
    T71 --> T72["Task 7.2: Cross-Lingual Retrieval &<br/>Bilingual Query Projection"]
    T72 --> T73["Task 7.3: Multilingual Synthesis,<br/>Claim Alignment & Verification"]
    T71 --> T74["Task 7.4: Speech Interface &<br/>Bhashini / Web Speech Adapter"]
    T73 --> T75["Task 7.5: React Bilingual UI &<br/>Dual-Panel Accordion Display"]
    T74 --> T75
    T75 --> T76["Task 7.6: E2E Benchmarking,<br/>Human Review & Acceptance Sign-Off"]
```

---

## 3. Granular Task Specifications

### Task 7.1: Indic Language Understanding, Normalization & Protected Legal Glossaries (COMPLETED)
- **Objective**: Implement core linguistic utilities for script identification, Unicode sanitization, transliteration, protected statutory glossaries, and botanical taxonomies.
- **Implemented Components**:
  - `backend/app/schemas/multilingual.py`: Pydantic models and enums for multilingual NLU contracts.
  - `backend/app/services/multilingual/language_detector.py`: Unicode script checking + statistical dominance + Hinglish marker detection.
  - `backend/app/services/multilingual/normalizer.py`: NFC normalization, Indic digit translation, repeating punctuation collapse.
  - `backend/app/services/multilingual/glossary.py`: Immutable 10-category (A-J) protected legal ontology across 6 languages.
  - `backend/app/services/multilingual/legal_reference_extractor.py`: Multilingual regex extractor for Section, Rule, Article, and Schedule citations.
  - `backend/app/services/multilingual/botanical_recognizer.py`: Vernacular mapping across 6 languages with ADR-011 multi-species ambiguity preservation.
  - `backend/app/services/multilingual/facade.py`: Unified `IndicLanguageUnderstandingSubsystem` master facade.
- **Verification Suite**: `tests/test_multilingual_nlu.py` (57 unit and integration tests passing in 2.37s, 100%).
- **Acceptance Gate**: 100% detection accuracy on clean Indic text, zero distortion of statutory section references, zero regressions on existing suites.

---

### Task 7.2: Cross-Lingual Retrieval Optimization & Bilingual Query Projection (COMPLETED)
- **Objective**: Prevent semantic drift in `intfloat/multilingual-e5-small` by implementing the **Bilingual Query Projector** and expanding the `AuthorityAwareReranker` to recognize Indic statutory expressions.
- **Components to Implement**:
  - `backend/app/services/multilingual/query_projector.py`: Appends canonical English statutory anchors to native Indic queries.
  - Upgrade `backend/app/services/retrieval/query_framing.py`: Recognize section references in Devanagari, Telugu, Tamil, Kannada, and Malayalam.
  - Upgrade `backend/app/services/retrieval/reranker.py`: Adapt section pinpoint matching rules to support multilingual section tokens.
- **Verification Suite**: `tests/test_multilingual_retrieval.py` (Verify cross-lingual Recall@5 $\ge 90\%$ on 60 benchmark queries).
- **Acceptance Gate**: When queried in Hindi, Telugu, Tamil, Kannada, or Malayalam, the primary statutory chunk (e.g. Section 3 Patents Act) must rank in the top 3.

---

### Task 7.3: Multilingual Answer Synthesis, Verification & Claim Alignment
- **Objective**: Implement deterministic multilingual synthesis templates and optional cloud LLM grounding with strict post-generation verification.
- **Components to Implement**:
  - `backend/app/services/multilingual/synthesis_templates.py`: Legally vetted bilingual templates for statutory guidance, patent exclusions, and ABS.
  - Update `GroundedAnswerGenerator`: Add `response_language` routing and fail-open LLM handling.
  - Update `backend/app/services/verification/claim_alignment.py`: Multilingual contradiction patterns (Section 3(p) patentability exclusion, territoriality limits, ABS mandates).
  - Update `backend/app/services/verification/citation.py`: Verify that citation tags inside Indic text maintain exact provenance parity.
- **Verification Suite**: `tests/test_multilingual_generation.py` (Deterministic template fidelity, citation verification, safe abstention on unverified claims).
- **Acceptance Gate**: 100% citation verification rate, zero contradiction rate on Section 3(p) exclusion.

---

### Task 7.4: Speech Interface & Bhashini / Web Speech Integration
- **Objective**: Build provider-independent speech services for voice input (ASR) and audio output (TTS) without loading heavy models locally.
- **Components to Implement**:
  - `backend/app/services/speech/base.py`: `SpeechToTextService` and `TextToSpeechService` interfaces.
  - `backend/app/services/speech/bhashini_service.py`: ULCA/Bhashini API client with credential fallback.
  - `backend/app/services/speech/mock_service.py`: Offline mock implementation for local test environments.
  - `backend/app/api/v1/endpoints/speech.py`: `POST /api/v1/speech/transcribe` and `POST /api/v1/speech/synthesize`.
  - API hardening: 2.0 MB audio body limit, 5 requests/min rate limit per principal.
- **Verification Suite**: `tests/test_speech_api.py` (Audio validation, size limits, ephemeral memory cleanup, transcription preview).
- **Acceptance Gate**: Zero audio data persisted to disk or databases; ephemeral in-memory processing.

---

### Task 7.5: Frontend Multilingual UI, Audio Controls & Bilingual Accordion Presentation
- **Objective**: Upgrade the React frontend to support language selection, voice recording, transcription preview, and bilingual dual-card presentation.
- **Components to Implement**:
  - `frontend/src/components/LanguageSelector.jsx`: Header dropdown for 6 languages.
  - `frontend/src/components/VoiceRecorder.jsx`: Web Audio API / MediaRecorder capture with waveform visualizer.
  - `frontend/src/components/TranscriptionPreviewModal.jsx`: Editable preview box before query dispatch.
  - `frontend/src/components/BilingualAnswerCard.jsx`: Dual-panel presentation rendering fluid Indic explanation alongside authoritative English statutory excerpts.
  - `frontend/src/components/AudioPlayer.jsx`: In-app TTS playback with pause and speed controls.
- **Verification Suite**: Vite production build (`npm run build`), responsiveness, accessibility.
- **Acceptance Gate**: Flawless rendering of Indic complex scripts (ligatures, conjuncts) without font clipping.

---

### Task 7.6: End-to-End Multilingual Evaluation, Quality Benchmarking & Acceptance
- **Objective**: Execute the complete evaluation framework across all 60 scenarios, verify memory bounds, conduct human review, and grant final sign-off.
- **Execution Deliverables**:
  - Automated benchmark script: `scripts/benchmark_multilingual_retrieval.py`.
  - Dataset: `data/eval/phase7_multilingual_benchmark.json`.
  - Measure Recall@1, Recall@5, MRR, latency, and memory consumption.
  - Human review audit report: `PHASE7_HUMAN_EVALUATION_REPORT.md`.
  - Final acceptance report: `PHASE7_TASK_7_6_FINAL_ACCEPTANCE_REPORT.md`.
- **Acceptance Gate**: All 6 languages pass $\ge 85\%$ Recall@5, 100% citation verification, zero Section 3(p) contradictions, and memory stays strictly within 1.8 GB container bounds.

---

## 4. Rollback & Fail-Safe Contingency

If any task encounters blocking issues or model degradation:
1. **Retrieval Degradation**: If bilingual query projection causes regressions on English queries, `BilingualQueryProjector` is bypassed when `query_language == "en"`.
2. **Cloud Service Outage**: If Bhashini or external LLM endpoints experience network downtime or rate limits, the system automatically routes to local deterministic synthesis and browser-native speech synthesis.
3. **Zero Data Disruption**: No database schemas or ChromaDB collection indices are mutated during Phase 7. The rollback mechanism is purely code-level.

