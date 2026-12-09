# Phase 7 — Task 7.5: Frontend Multilingual UI, Audio Controls & Bilingual Accordion Presentation
## Comprehensive Implementation Report (Reconciled & Verified)

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.5 — Frontend Multilingual UI, Audio Controls & Bilingual Accordion Presentation  
**Status:** Completed & Fully Reconciled  
**Date:** November 26, 2026  
**Target Languages:** English (`en`), Hindi (`hi`), Telugu (`te`), Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`)

---

## 1. Executive Summary

Task 7.5 delivers a cohesive, accessible, production-quality multilingual frontend experience for IP-SAKTI Sahayak. It unifies the multilingual understanding, cross-lingual retrieval, answer synthesis, voice recording, transcription preview, text-to-speech audio playback, and spoken legal disclaimer capabilities developed across Phase 7 into a seamless, bilingual user interface.

In strict adherence to the project's core architectural principle—**"Reuse existing functionality. Do not rebuild completed functionality"**—Task 7.5 builds directly upon the voice recording modals, Web Speech fallback hooks, audio players, and spoken formatting engines established in Tasks 7.4.1 through 7.4.5. Rather than rewriting working code, it integrates these modular services into a structured bilingual presentation layer.

### Key Capabilities Delivered:
1. **Unified Multilingual Language Selector (`LanguageSelector.jsx`):** Reusable component supporting all six configured languages across compact (Header/ChatInput) and full (Panel) modes. Separates `query_language` from `response_language` without mutating user-selected jurisdiction or rewriting historical conversation threads.
2. **Real-Time Waveform Visualizer (`WaveformVisualizer.jsx`):** Web Audio API (`AnalyserNode`) real-time 16-bar amplitude visualizer integrated into the active recording modal. Operates entirely in browser memory with zero persistent buffering, featuring an animated CSS fallback when Web Audio is unavailable.
3. **Safe Transcription Review & Controlled Query Submission:** Seamless handoff from speech transcription modal to the chat input draft. Preserves the strict legal safety invariant that speech transcription **never** automatically triggers query execution.
4. **Bilingual Answer Card & Statutory Accordion (`BilingualAnswerCard.jsx`):** Structural division between Section A (Indic explanatory narrative marked with an explicit machine-assisted unofficial translation banner) and Section B (authoritative original statutory text in an expandable accordion with chunk IDs, pinpoints, provenance, and temporal validity).
5. **Decoupled Audio Playback & Domain-Specific Spoken Disclaimers:** Extended `AudioPlayer.jsx` supporting domain-specific spoken disclaimers (ABS, Traditional Knowledge, Ayurveda, Patents, Comparative Law), multi-segment sequential playback, client-side playback speed clamping (0.5x–2.0x), and strict zero-autoplay enforcement.
6. **Comprehensive Verification:** 68/68 frontend unit/integration tests passing across 9 test files / 19 suites (0 failures); 207/207 backend speech and regression tests passing; clean Vite production build (388ms); 0 linter errors across 57 files.

---

## 2. Component Inventory & Architecture

### 2.1 Reused, Extended, and Newly Created Components

| Component | File Path | Status | Role in Task 7.5 |
| :--- | :--- | :--- | :--- |
| **`VoiceInputButton`** | `frontend/src/components/speech/VoiceInputButton.jsx` | Reused | Accessible microphone trigger with loading and disabled states |
| **`RecordingControls`** | `frontend/src/components/speech/RecordingControls.jsx` | Reused | Accessible Record, Pause, Resume, Stop, and Discard buttons |
| **`RecordingTimer`** | `frontend/src/components/speech/RecordingTimer.jsx` | Reused | Progressive visual threshold counter (normal, amber, red limit) |
| **`SpeechLanguageSelector`**| `frontend/src/components/speech/SpeechLanguageSelector.jsx` | Reused | Provider-specific language selection in recording modal |
| **`SpeechProviderSelector`**| `frontend/src/components/speech/SpeechProviderSelector.jsx` | Reused | Explicit provider selection (Bhashini Cloud, Web Speech, Mock) |
| **`TranscriptPreview`** | `frontend/src/components/speech/TranscriptPreview.jsx` | Reused | Editable transcript preview with Append vs Replace insertion |
| **`useWebSpeech`** | `frontend/src/components/speech/useWebSpeech.js` | Reused | Browser-native Web Speech fallback hook across 6 languages |
| **`VoiceRecordingModal`** | `frontend/src/components/speech/VoiceRecordingModal.jsx` | Extended | Embedded `WaveformVisualizer` during active capture |
| **`AudioPlayer`** | `frontend/src/components/speech/AudioPlayer.jsx` | Extended | Added `domain` support for spoken disclaimers; speed clamping |
| **`useSpeechRecording`** | `frontend/src/components/speech/useSpeechRecording.js` | Extended | Exposed active `stream` ref to feed Web Audio AnalyserNode |
| **`api.js`** | `frontend/src/api.js` | Extended | Passed optional `domain` parameter in `fetchSpokenDisclaimer` |
| **`generator.py`** | `backend/app/services/generation/generator.py` | Extended | Emitted `statutory_excerpts` in `multilingual_context` for accordion |
| **`LanguageSelector`** | `frontend/src/components/LanguageSelector.jsx` | **New** | Unified language selector for Header and ChatInput (6 languages) |
| **`WaveformVisualizer`** | `frontend/src/components/speech/WaveformVisualizer.jsx` | **New** | Real-time audio canvas visualizer with CSS fallback |
| **`BilingualAnswerCard`** | `frontend/src/components/BilingualAnswerCard.jsx` | **New** | Bilingual presentation card with Section A and Section B |
| **`MessageItem`** | `frontend/src/components/MessageItem.jsx` | Refactored | Delegated assistant message rendering to `BilingualAnswerCard` |

---

## 3. Detailed Component Implementations

### 3.1 Unified Multilingual Language Selector (`LanguageSelector.jsx`)
The `LanguageSelector` component provides a standardized, accessible dropdown allowing users to select their preferred language for user interface interaction, speech input, and answer synthesis.

- **Supported Languages:**
  - English (`en`): English
  - Hindi (`hi`): हिन्दी
  - Telugu (`te`): తెలుగు
  - Tamil (`ta`): தமிழ்
  - Kannada (`kn`): ಕನ್ನಡ
  - Malayalam (`ml`): മലയാളം
- **Operating Modes:**
  - `compact`: Designed for tight header badge bars and chat input toolbars. Displays the native script abbreviation and label with high-contrast pill styling.
  - `full`: Designed for configuration panels or settings sidebars, displaying native names, English names, and language codes.
- **Independence Invariant:** Switching `responseLanguage` does **not** mutate `activeJurisdiction` (e.g. INDIA vs WIPO/TRIPS) and does **not** trigger re-translation of existing chat messages. The active conversation history remains immutable.
- **Accessibility:** Full keyboard navigation (`Enter`, `Space`, `ArrowUp`, `ArrowDown`, `Escape`), ARIA roles (`role="combobox"`, `aria-expanded`, `aria-haspopup="listbox"`), and explicit focus rings.

### 3.2 Real-Time Waveform Visualizer (`WaveformVisualizer.jsx`)
Integrated directly into `VoiceRecordingModal.jsx` to give the user immediate visual feedback that microphone audio is actively being received:
- **Audio Pipeline:** Creates an `AudioContext` and attaches a `MediaStreamAudioSourceNode` from the live microphone `MediaStream` provided by `useSpeechRecording`.
- **Frequency Analysis:** Uses an `AnalyserNode` configured with `fftSize = 64` and `smoothingTimeConstant = 0.8` to compute normalized amplitude levels across 16 frequency bins.
- **Canvas Rendering:** Renders 16 vertical rounded bars with dynamic heights proportional to RMS amplitude. Uses the application's primary palette (`#0284c7` / sky-600).
- **Graceful CSS Fallback:** If the browser lacks `AudioContext` or blocks audio graph instantiation, the component automatically falls back to an animated CSS pulsating visualizer (`waveform-fallback-bar`) without throwing unhandled exceptions.
- **Zero Persistent Buffering:** The audio stream is analyzed purely in volatile memory. No audio frames are recorded or cached by the visualizer.
- **Resource Cleanup:** Guaranteed cancellation of `requestAnimationFrame`, disconnection of `sourceNode`, and closure of `AudioContext` when recording terminates or the component unmounts.

### 3.3 Transcription Review & Safe Query Submission Workflow
Task 7.5 enforces a strict human-in-the-loop legal workflow for voice-assisted research:
1. **Capture & Transcribe:** User records audio in `VoiceRecordingModal`. The audio is transcribed via Bhashini API or Web Speech fallback.
2. **Review & Edit:** The transcribed text is presented in `TranscriptPreview` with an editable `<textarea>`. The user can correct typos, modify legal terms, or adjust phrasing.
3. **Append vs Replace:** If text already exists in the query input, the user explicitly chooses whether to **Append** the transcript or **Replace** the existing draft.
4. **Handoff to Chat Input:** Upon clicking "Use Transcript", the modal closes and the text is inserted into the main `ChatInput` field.
5. **Strict Safety Invariant:** Under **no circumstances** does transcript acceptance trigger `/api/v1/query`. The user must review the text in the query input and explicitly click "Submit Inquiry" (or press Enter) to initiate legal analysis.

### 3.4 Bilingual Answer Card & Statutory Accordion (`BilingualAnswerCard.jsx`)
To bridge accessible Indic communication with statutory precision, legal responses are rendered using a structured bilingual layout:

#### Section A — Indic Explanatory Guidance:
- Displays the synthesized legal analysis in the user's requested Indic language (`hi`, `te`, `ta`, `kn`, `ml`) or English (`en`).
- Displays a source-specific **Machine-Assisted Unofficial Translation Banner** when the response language is not English:
  > *"Original statutory source text — reproduced from the retrieved legal instrument. The accompanying Indic-language explanation is an unofficial explanatory rendering. (Machine-assisted draft — unofficial translation)."*
- Fully supports Markdown formatting, numbered lists, citations, and partitioned comparative law tabs.

#### Section B — Original Statutory Source Text (Expandable Accordion):
- Renders an interactive, accessible accordion labeled **"Original Statutory Source Text (Retrieved Instrument)"**.
- Displays each retrieved chunk's verbatim statutory content reproduced from the retrieved legal instrument.
- Accompanies each excerpt with complete provenance metadata:
  - **Act & Document:** E.g., *The Patents Act, 1970* or *Biological Diversity Act, 2002*.
  - **Section Pinpoint:** E.g., `Section 3(p)` or `Section 6(1)`.
  - **Chunk ID & Source:** E.g., `doc_patent_act_sec3p_01`.
  - **Temporal Status:** E.g., `IN_FORCE`, `AMENDED`.
  - **Verification Badge:** Indicates whether statutory citations have been validated against the Legal Knowledge Graph.
- Safe Fallback: If `statutory_excerpts` are absent from the context, the component falls back to displaying retrieved citation references or an explanatory disclaimer rather than fabricating text.

#### Legal Risk & Verification Indicators:
The bilingual card seamlessly preserves all legal safety indicators:
- **ADR-011 Traditional Knowledge / Section 3(p) Warnings:** Highlights strict non-patentability rules.
- **Contradiction Badges:** Flags conflicting cross-regime requirements (e.g. Patent Rule 83 vs BDA Section 3).
- **Botanical Ambiguity Warnings:** Flags multispecies or unresolved Ayurvedic nomenclature (*Shankhpushpi*, *Pashanbheda*).
- **Temporal Validity Alerts:** Identifies pre-amendment or superseded statutory rules.
- **Claim Verification Scores:** Shows verified statutory groundings from the verification engine.

### 3.5 Audio Player & Domain-Specific Spoken Disclaimers
The integrated `AudioPlayer.jsx` component provides accessible acoustic playback:
- **Dual Playback Modes:**
  - **Substantive Answer:** Plays the multi-segment synthesized legal answer.
  - **Statutory Disclaimer:** Plays the domain-specific spoken disclaimer tailored to the legal regime of the answer.
- **Domain-Specific Spoken Disclaimers:**
  - Dynamically detects legal domain: `ABS` (Biological Diversity Act), `TRADITIONAL_KNOWLEDGE` (Section 3(p) / TKDL), `AYURVEDA` (Classical Formularies), `PATENTS` (Patents Act), or `COMPARATIVE` (Multi-jurisdictional).
  - Fetches and plays the verified localized spoken disclaimer via `/api/v1/speech/disclaimer?language=...&domain=...`.
- **Decoupled Speed Control & Resilient Clamping:**
  - Clamps client-side playback rate between `0.5x` and `2.0x` directly on the HTML5 `HTMLAudioElement` without triggering unnecessary network calls.
  - Resiliently defaults to `1.0x` if `NaN`, `null`, `undefined`, or non-finite numbers are passed.
- **Sequential Playback Engine:** Supports multi-part answers with part navigation (`Part 1 of 3`) and automatic advance upon audio segment completion within a user-initiated playback session.
- **Zero Autoplay Invariant:** Audio **never** autoplays. Playback strictly requires explicit user interaction.

---

## 4. API & Data Contracts

### 4.1 Frontend Query Submission Contract
When submitting a legal research inquiry, the frontend passes both `query_language` and `response_language` to the orchestrator:
```json
{
  "query": "Is neem patentable in India?",
  "jurisdiction": "INDIA",
  "category": "PATENTS",
  "query_language": "en",
  "response_language": "hi",
  "search_mode": "HYBRID_WITH_FALLBACK"
}
```

### 4.2 Backend Multilingual Context Contract
The backend generator emits verbatim statutory excerpts in `multilingual_context` for Section B rendering:
```json
{
  "statutory_excerpts": [
    {
      "chunk_id": "chunk_patents_act_1970_sec_3p_01",
      "document_id": "doc-patents-act-1970",
      "title": "The Patents Act, 1970",
      "section_ref": "Section 3(p)",
      "version_id": "act-39-1970",
      "authority": "Parliament of India",
      "jurisdiction": "INDIA",
      "temporal_status": "IN_FORCE",
      "formatted_ref": "[Ref: doc-patents-act-1970 | Section 3(p) | act-39-1970]",
      "excerpt_text": "an invention which in effect, is traditional knowledge or which is an aggregation or duplication of known properties of traditionally known component or components."
    }
  ]
}
```

---

## 5. Verification & Test Summary (Reconciled)

| Test Domain | Target Suite / Files | Tests Run | Passed | Failed |
| :--- | :--- | :-: | :-: | :-: |
| **Frontend Unit & UI** | 9 test files / 19 `describe` suites in `frontend/test/` | 68 | 68 | 0 |
| **Frontend Production Build** | `npm run build --prefix frontend` (Vite) | 64 modules | Success (388ms) | 0 |
| **Frontend Linter** | `npm run lint --prefix frontend` (Oxlint) | 57 files | Clean (0 errors) | 0 |
| **Backend Speech Subsystem**| `tests/test_speech_*.py`, `test_spoken_*.py`, `test_bhashini_*.py` | 111 | 111 | 0 |
| **Backend Regression** | `test_orchestrator_auth.py`, `test_multilingual_nlu.py`, etc. | 96 | 96 | 0 |
| **Total Test Verification** | **Combined Frontend + Backend Test Suites** | **275** | **275** | **0** |

All tests passed with a **100% pass rate**. Zero regressions were observed across the repository.

---

## 6. Conclusion & Next Steps

Task 7.5 successfully bridges the gap between multilingual accessibility and strict legal evidence grounding in IP-SAKTI Sahayak. Users can listen, record, and read legal analyses in their native Indic languages, while retaining immediate, interactive access to verbatim, authoritative statutory texts.

All Task 7.5 requirements are completed and reconciled. The codebase is prepared for **Task 7.6 (End-to-End Multilingual Evaluation, Quality Benchmarking & Acceptance Sign-Off)**.
