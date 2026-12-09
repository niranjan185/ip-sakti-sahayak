# Phase 7 — Task 7.4.0: Bhashini and Indic Speech Architecture
# Speech Subsystem Implementation Roadmap (Tasks 7.4.1 – 7.4.5)

**Project:** IP-SAKTI Sahayak  
**Repository:** `d:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.0 — Speech Architecture, Provider Assessment and Implementation Planning  
**Document Identifier:** `PHASE7_TASK_7_4_0_IMPLEMENTATION_ROADMAP.md`  
**Status:** IMPLEMENTATION ROADMAP — STRICTLY READ-ONLY  
**Date:** November 22, 2026  
**Target Languages:** English (`en`), Hindi (`hi`), Telugu (`te`), Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`)

---

## 1. Executive Summary & Phased Decomposition

To integrate Indic speech capabilities safely without disrupting existing legal RAG invariants or degrading single-host container performance, the implementation is decomposed into **five bounded, sequential engineering tasks**:

```
[Task 7.4.0: Assessment & Architecture] (Current - Read-Only)
                    │
                    ▼
[Task 7.4.1: Backend Abstraction, Schemas & Mock Services] (Zero-Cloud Baseline)
                    │
                    ▼
[Task 7.4.2: Bhashini Cloud Provider Integration] (Requires User MeitY Credentials)
                    │
                    ▼
[Task 7.4.3: Frontend Audio Capture, Preview Modal & Web Speech Fallback]
                    │
                    ▼
[Task 7.4.4: Text-to-Speech Synthesis, Audio Player & Spoken Disclaimers]
                    │
                    ▼
[Task 7.4.5: End-to-End Evaluation, 36-Scenario Benchmark & Sign-Off]
```

Each task is strictly isolated, defines verifiable exit criteria, maintains rollback safety, and preserves `HYBRID_PRODUCTION_ENABLED = False` and `HYBRID_CANARY_ENABLED = False`.

---

## 2. Detailed Task Breakdown

### Task 7.4.1: Backend Abstraction, Schemas, Validation & Mock Services
- **Goal:** Implement the complete backend provider abstraction, Pydantic schemas, audio validation rules, route-conditioned size limits, and deterministic mock providers for offline testing.
- **Dependencies:** None. Completely local and executable on the 8 GB development laptop without external network calls.
- **Deliverables:**
  1. `backend/app/schemas/speech.py`: Typed schemas for `AudioPayload`, `TranscriptionRequest`, `TranscriptionResult`, `SynthesisRequest`, `SynthesisResult`, `SpeechCapabilityDeclaration`.
  2. `backend/app/services/speech/base.py`: Protocols `SpeechToTextProvider` and `TextToSpeechProvider`.
  3. `backend/app/services/speech/registry.py`: `SpeechProviderRegistry` with thread-safe provider selection.
  4. `backend/app/services/speech/validator.py`: `AudioValidator` enforcing MIME whitelist, 2.0 MB size cap, and header verification.
  5. `backend/app/services/speech/mock/mock_provider.py`: Deterministic mock provider returning pre-scripted legal transcripts and sine-wave WAV audio.
  6. `backend/app/middleware/request_size.py`: Update to allow route-specific 2.0 MB body limit for `/api/v1/speech/*` while preserving 64 KB globally.
  7. `backend/app/api/v1/endpoints/speech.py`: Register `GET /capabilities`, `POST /transcribe`, and `POST /synthesize`.
  8. `tests/test_speech_abstraction.py`: Dedicated test suite (minimum 25 tests) verifying schemas, validation, rate limits, and mock execution.
- **Exit Criteria:** All 25+ unit tests pass; 100% offline; zero external calls; zero container RAM regression.

---

### Task 7.4.2: Bhashini Cloud Provider Integration
- **Goal:** Implement the production client for Digital India Bhashini (NLTM / MeitY) connecting to the Dhruva ULCA pipeline.
- **User Action Dependency:** **User must provide valid Bhashini credentials** (`BHASHINI_USER_ID`, `BHASHINI_API_KEY`, and `BHASHINI_PIPELINE_ID`) in their local `.env`.
- **Deliverables:**
  1. `backend/app/services/speech/bhashini/client.py`: Async HTTP client (`httpx`) implementing the two-step handshake:
     - Config call: `POST /ulca/apis/v0/model/getModelsPipeline`.
     - Compute call: `POST /services/inference/pipeline`.
  2. Dynamic `serviceId` resolution and in-memory TTL caching (1-hour cache of model endpoints).
  3. Base64 audio encoder / decoder for 16 kHz 16-bit PCM WAV.
  4. Resilience: Circuit breaker (3 failures $\rightarrow$ 60s cooldown), exponential backoff retries, and timeout handling (5s config / 10s compute).
  5. `backend/app/services/speech/bhashini/stt_provider.py`: `BhashiniSTTProvider` implementing `SpeechToTextProvider`.
  6. `backend/app/services/speech/bhashini/tts_provider.py`: `BhashiniTTSProvider` implementing `TextToSpeechProvider`.
  7. `tests/test_bhashini_integration.py`: Integration test suite with mocked network responses and live opt-in smoke tests.
- **Exit Criteria:** Clean two-step handshake; graceful error recovery on invalid credentials; circuit breaker trip on timeout; zero secret leakage in logs.

---

### Task 7.4.3: Frontend Audio Capture, Preview Modal & Web Speech Fallback
- **Goal:** Develop the voice user interface in React 19, including microphone recording, Web Speech fallback, and the mandatory Editable Transcription Preview Card.
- **Deliverables:**
  1. `frontend/src/hooks/useAudioRecorder.js`: Custom hook managing `navigator.mediaDevices.getUserMedia`, `MediaRecorder`, audio level monitoring, and 30-second auto-stop.
  2. `frontend/src/hooks/useWebSpeech.js`: Custom hook providing client-side `webkitSpeechRecognition` fallback.
  3. `frontend/src/components/VoiceRecordButton.jsx`: Microphone toggle button with visual recording states (idle, listening with pulsing ring, transcribing).
  4. `frontend/src/components/TranscriptionPreviewModal.jsx`: **Mandatory human-in-the-loop preview box** displaying recognized text, detected language badge, inline text editing textarea, "Clear", "Re-record", and "Confirm & Submit" actions.
  5. `frontend/src/components/SpeechPrivacyModal.jsx`: Consent and transparency disclosure informing the user of the active provider and data flow.
  6. Integration into `ChatInput.jsx`: Positioning the microphone button, handling transcription handoff, and ensuring zero auto-submission.
  7. `tests/frontend/VoiceInput.test.jsx`: Component tests verifying recording state transitions and confirmation flow.
- **Exit Criteria:** Zero blind submissions; successful microphone recording on Chrome/Edge; graceful permission-denied state; smooth editable preview handoff.

---

### Task 7.4.4: Text-to-Speech Synthesis, Audio Player & Spoken Legal Policies
- **Goal:** Implement speech output for synthesized legal answers, including audio player controls, spoken disclaimer injection, and legal content formatting.
- **Deliverables:**
  1. Spoken Legal Formatting Service: Converts markdown tables, citation tags (`[Ref: ...]`), and statutory abbreviations (`sec.`, `art.`, `§`) into fluent, clear spoken prose.
  2. Localized Spoken Disclaimers: Prefixes synthesized audio with the mandatory notice in all 6 languages.
  3. `frontend/src/components/AudioPlayer.jsx`: Audio player component rendered in `MessageItem.jsx` featuring:
     - "Listen to Legal Analysis" action button (`🔊`).
     - Play / Pause / Stop controls.
     - Playback speed selector (`0.75x`, `1.0x`, `1.25x`).
     - Progress scrubber and elapsed time indicator.
     - Spoken disclaimer visual indicator.
  4. Client Fallback TTS: Fallback to `window.speechSynthesis` when backend TTS is unconfigured or disabled.
- **Exit Criteria:** Natural playback of answers across supported languages; 100% spoken disclaimer presence; markdown cleanly sanitized for speech.

---

### Task 7.4.5: End-to-End Evaluation, 36-Scenario Benchmark & Acceptance Sign-Off
- **Goal:** Execute the full 36-scenario legal speech benchmark across all six languages, measure acoustic and legal precision metrics, conduct human panel review, and publish final acceptance reports.
- **Deliverables:**
  1. `data/eval/speech/`: Directory containing 36 reference legal audio recordings and ground-truth transcript JSON files.
  2. `scripts/benchmark_speech_pipeline.py`: Automated evaluation script measuring WER, CER, Statutory Pinpoint Accuracy (SPRA), and latency.
  3. `data/eval/phase7_speech_benchmark_results.json`: Comprehensive machine-readable evaluation output.
  4. Human panel review of TTS naturalness and pronunciation (1–5 Likert scale across 6 languages).
  5. Technical Reports:
     - `PHASE7_TASK_7_4_IMPLEMENTATION_REPORT.md`
     - `PHASE7_TASK_7_4_EVALUATION_REPORT.md`
     - `PHASE7_TASK_7_4_TEST_REPORT.md`
- **Exit Criteria:** Statutory Pinpoint Accuracy $\ge$ 95.0%; Zero blind submissions; Mean ASR latency < 2,500 ms; Steady-state RSS < 1,300 MB; Formal acceptance sign-off.

---

## 3. Implementation Sequence & Dependency Matrix

| Stage | Task | Focus | Pre-requisites | Requires User Action? |
|:---:|---|---|---|:---:|
| **1** | **Task 7.4.0** | Speech Architecture Assessment | None | **No** (Completed) |
| **2** | **Task 7.4.1** | Backend Abstraction & Mock Provider | Task 7.4.0 | **No** (Local execution) |
| **3** | **Task 7.4.2** | Bhashini Cloud Integration | Task 7.4.1 | **YES: Bhashini API Key** |
| **4** | **Task 7.4.3** | Frontend Recording & Preview Modal | Task 7.4.1 | **No** (Can test with Mock/Web Speech) |
| **5** | **Task 7.4.4** | Text-to-Speech Output & Audio Player | Task 7.4.2 / 7.4.3 | **No** |
| **6** | **Task 7.4.5** | 36-Scenario Benchmark & Acceptance | Task 7.4.4 | **No** |

---

## 4. Rollback & Fault-Isolation Strategy

To ensure zero risk to existing production capabilities:
1. **Feature Flag Isolation:** Speech features are gated behind `SPEECH_ENABLED: bool = False` in `backend/app/core/config.py`. When `False`, speech endpoints return HTTP 503 (`Speech service is currently disabled`), and frontend microphone icons are hidden.
2. **Provider Fail-Safe Fallback:** If Bhashini fails or times out, the backend immediately returns a structured provider error that prompts the frontend to offer the local Web Speech fallback or direct text input.
3. **Zero Retrieval Mutation:** Speech processing terminates once the user confirms the text in the preview box. From that point forward, the standard, regression-tested retrieval and synthesis pipeline handles the query.
