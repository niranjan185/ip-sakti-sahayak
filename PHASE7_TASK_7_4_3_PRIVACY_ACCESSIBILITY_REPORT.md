# Phase 7 — Task 7.4.3: Frontend Audio Recording, Transcript Preview & Web Speech Fallback
## Privacy, Consent & Accessibility Technical Assessment Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.3 — Frontend Voice Experience  
**Standards & Benchmarks Evaluated:** Technical Privacy Controls (informed by DPDPA 2023 principles), WCAG 2.1 Level AA Accessibility  
**Date:** November 22, 2026

---

## 1. Technical Privacy Controls & Data Minimization Safeguards

The voice subsystem was built following privacy-by-design technical principles, emphasizing zero unauthorized capture, non-retention of biometric audio in persistent storage, and clear disclosures regarding remote processing. 

> [!NOTE]
> **Regulatory Notice on DPDPA 2023:** The implemented software controls (transient memory handling, immediate track termination, transparent UI disclosures) represent technical privacy safeguards. These technical measures alone do not constitute comprehensive legal compliance with the Digital Personal Data Protection Act (DPDPA 2023). Full DPDPA compliance also entails organizational data protection policies, formal vendor data processing agreements (DPAs) with Bhashini/cloud providers, access control governance, and administrative oversight.

### 1.1 Ephemeral In-Memory Audio Lifecycle
1. **Explicit Consent & User Initiation:**
   - Microphone hardware is **never** accessed automatically on page load or component mount.
   - Access is requested strictly via `navigator.mediaDevices.getUserMedia` following an explicit user gesture (clicking "Start Recording").
2. **Zero Persistent Storage:**
   - Audio chunks, Blobs, and Object URLs exist strictly in transient browser memory during the active recording turn.
   - Recordings and transcripts are **never** stored in `localStorage`, `sessionStorage`, `IndexedDB`, or client-side caching stores.
3. **Guaranteed Stream Cleanup:**
   - Every active `MediaStreamTrack` receives `.stop()` when recording finishes, is discarded, when the modal is closed, or when components unmount. This ensures the operating system's microphone indicator turns off immediately, preventing persistent recording states.
   - Temporary Blob URLs are revoked via `URL.revokeObjectURL(url)` immediately upon audio discard or unmount.

### 1.2 Provider Transparency & Processing Disclosures
1. **Bhashini Cloud Provider Disclosure:**
   - When configured in development/test mode, the provider is visibly badged as `🛠️ Mock Dev Provider` with the note: *"Backend is operating in offline mock mode. Returns simulated Indic legal transcripts for development and testing."* This eliminates the risk of misrepresenting mock outputs as live cloud processing.
   - When external cloud calls are enabled, users are notified that audio will be transmitted over TLS 1.3 to the Government of India Bhashini ULCA platform for acoustic inference.
2. **Browser Web Speech API Disclosure (Not Guaranteed Offline / Not Zero-Upload):**
   - Browser Web Speech recognition does **not** guarantee offline processing or zero external transmission.
   - In most contemporary browsers (e.g., Google Chrome, Microsoft Edge, Apple Safari), the `SpeechRecognition` / `webkitSpeechRecognition` engine streams captured acoustic data to vendor cloud infrastructure (such as Google or Apple speech services) to execute acoustic decoding and language modeling.
   - In Firefox or environments without native SpeechRecognition implementations, the capability is unavailable.
   - The UI includes a persistent disclosure card whenever Web Speech is selected:
     > **Privacy Disclosure:** *Browser speech recognition processes audio through services provided by your browser or operating system vendor (e.g. Google or Apple). Audio processing behavior depends on your browser configuration and may involve remote recognition services. Audio is not retained or transmitted to our backend server.*
   - Web Speech fallback is never activated silently; the user must actively select the provider.

### 1.3 Data Minimization & Logging Hygiene
- Client-side `console.log` statements do **not** output raw PCM byte arrays, base64 audio strings, full transcript text, or bearer authentication tokens.
- Error banners sanitize server exception details to prevent leaking internal backend paths, secrets, or API keys to the browser.

---

## 2. Accessibility Audit (WCAG 2.1 Level AA Compliance)

The frontend voice subsystem was engineered to ensure full accessibility for users utilizing screen readers, keyboard-only navigation, and high-contrast assistive technologies.

### 2.1 Keyboard Navigation & Focus Management
| Component | Key Bindings | Behavioral Guarantee |
|---|---|---|
| `VoiceInputButton` | `Tab`, `Enter`, `Space` | Fully keyboard focusable with high-contrast blue focus ring (`outline: 2px solid #3b82f6; outline-offset: 1px`). |
| `VoiceRecordingModal` | `Escape`, `Tab`, `Shift+Tab` | Opens as a true modal dialog. Pressing `Escape` cancels recording, stops audio tracks, and closes the dialog. Tab order cycles cleanly within the modal. Focus returns to the query textarea upon close. |
| `RecordingControls` | `Tab`, `Enter`, `Space` | Start, Pause, Resume, Stop, and Discard buttons are native `<button>` elements with accessible text labels and icons. |
| `TranscriptPreview` | `Tab`, `Enter` | The recognized text is rendered inside an accessible `<textarea id="transcript-textarea">` with standard keyboard cursor navigation and text editing. |
| `AudioPlayer` | `Tab`, `Enter`, `Space` | Play/pause toggle, stop button, and speed selection pills (`0.75x`, `1.0x`, `1.25x`, `1.5x`) are fully operable via keyboard. |

### 2.2 Screen Reader Announcements (ARIA Semantics)
1. **Modal Role:** `VoiceRecordingModal` carries `role="dialog"`, `aria-modal="true"`, and `aria-labelledby="speech-modal-title"`.
2. **Live Status Announcer (`SpeechStatus.jsx`):**
   - Configured with `role="status"` and `aria-live="polite"`.
   - As recording transitions between states (`IDLE`, `REQUESTING_PERMISSION`, `RECORDING`, `PAUSED`, `PROCESSING`, `TRANSCRIPT_READY`, `ERROR`), screen readers announce the state change without interrupting active speech.
3. **Accessible Labels:**
   - `VoiceInputButton`: `aria-label="Start voice input"`.
   - `SpeechLanguageSelector`: `<select aria-label="Select spoken language for transcription">` with language names in both English and native scripts (e.g. "Hindi (हिन्दी)", "Telugu (తెలుగు)").
   - `RecordingTimer`: `<div role="timer" aria-label="Recording duration: X of 60 seconds maximum">`.
   - `AudioPlayer`: `<div role="region" aria-label="Spoken legal answer player">`.

### 2.3 Non-Color Dependent Status Indicators
- Recording state does not rely solely on color or animation:
  - Live recording is indicated by a pulsing dot, a digital countdown timer (`00:15 / 01:00`), a distinct status badge text ("Recording in Progress"), and clear button changes ("Stop & Finish").
  - Approaching limit states display text announcements: *"Nearing 60s duration limit"* at 45s, and *"Auto-stopping at 60s limit..."* at 55s.

### 2.4 Contrast & Visual Presentation
- All text elements satisfy WCAG AA contrast standards:
  - Dark slate headings (`#1e293b` on `#ffffff` = 12.6:1 contrast ratio).
  - Secondary text (`#64748b` on `#ffffff` = 4.6:1 contrast ratio).
  - Primary action buttons (`#2563eb` on `#ffffff` = 4.8:1 contrast ratio).
  - Stop button (`#dc2626` on `#ffffff` = 4.9:1 contrast ratio).
  - High-visibility focus indicators across all interactive elements.

### 2.5 Responsive Mobile Presentation
- Media query `@media (max-width: 640px)` adjusts layout for touch devices:
  - Modal card expands to 95vh with internal scrolling.
  - Recording controls wrap into full-width stacked touch targets with minimum 44px tap height.
  - Language and provider selection options scale cleanly for small screens.

---

## 3. Comprehensive Error Handling Matrix

The frontend voice interface implements user-friendly recovery for 16 distinct operational and network fault conditions:

| Scenario / Fault | Detection Mechanism | User-Facing Remediation |
|---|---|---|
| **Microphone Permission Denied** | `err.name === 'NotAllowedError'` in `getUserMedia` | "Microphone access denied. Please allow microphone permissions in your browser settings." |
| **Microphone Unavailable / In Use** | `err.name === 'NotReadableError'` | "Microphone is already in use by another application." |
| **No Microphone Device Found** | `err.name === 'NotFoundError'` | "No microphone device found on your system." |
| **Unsupported Recording MIME Type** | `getSupportedMimeType()` probe fails | Browser picks native fallback format or falls back to Web Speech API. |
| **Recording Exceeds 60 Seconds** | Interval timer reaches `60` | Recording stops automatically; audio up to 60s is preserved and processed. |
| **Recording Exceeds 10 MB** | Chunk size accumulator exceeds `10,485,760` bytes | Recording stops automatically; user alerted: "Maximum recording size of 10 MB reached. Recording stopped." |
| **Empty Audio Detected** | `audioChunks.length === 0` or 0 bytes | "Empty recording detected. Please speak clearly into the microphone." Session resets to IDLE. |
| **Network Failure** | `TypeError` in `fetch` / `SpeechRecognition.onerror === 'network'` | "Unable to connect to speech service at [URL]. Check your internet connection." |
| **Authentication Expiry (401)** | Backend returns HTTP 401 | "Authentication required for speech transcription. Please sign in." |
| **Unsupported Language (422)** | Backend returns HTTP 422 | "Language '[code]' is not supported for transcription: [detail]." |
| **Bhashini Service Unavailable (502/503)** | Backend returns HTTP 502/503 | "Speech transcription service unavailable. Please try again or switch to Browser Web Speech." |
| **Transcription Timeout (504)** | Backend returns HTTP 504 | "Transcription timed out. Please record a shorter audio query." |
| **User Cancellation / Modal Close** | User taps ✕, Discard, or ESC | `AbortController.abort()` cancels in-flight HTTP request; streams stopped. |
| **Browser Web Speech Unsupported** | Feature detection fails | Option disabled with badge `🚫 Unsupported`; explains browser requirement. |
| **No Speech Detected (Web Speech)** | `event.error === 'no-speech'` | "No speech detected. Please speak into your microphone." |
| **Duplicate Submission Attempt** | In-flight request lock | Buttons disabled during `isProcessingBackend = true`. |

---

## 4. Technical Verification Sign-Off

The Phase 7 Task 7.4.3 frontend voice implementation meets all functional and technical requirements specified in the project roadmap. Technical safeguards ensure that audio handling is strictly ephemeral, audio tracks are reliably terminated, provider boundaries and remote processing implications are transparently disclosed, and the critical legal safety invariant (zero automatic query execution) is comprehensively enforced and verified. These technical safeguards support robust privacy and accessibility hygiene, and provide the technical foundation required for institutional compliance reviews.
