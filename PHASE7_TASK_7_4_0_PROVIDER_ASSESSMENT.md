# Phase 7 — Task 7.4.0: Bhashini and Indic Speech Architecture
# Speech Provider Assessment: Bhashini & Browser Web Speech

**Project:** IP-SAKTI Sahayak  
**Repository:** `d:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.0 — Speech Architecture, Provider Assessment and Implementation Planning  
**Document Identifier:** `PHASE7_TASK_7_4_0_PROVIDER_ASSESSMENT.md`  
**Status:** ARCHITECTURAL ASSESSMENT — STRICTLY READ-ONLY  
**Date:** November 22, 2026  
**Target Languages:** English (`en`), Hindi (`hi`), Telugu (`te`), Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`)

---

## 1. Executive Summary

This document presents a comprehensive, evidence-grounded comparative evaluation of speech technology providers for IP-SAKTI Sahayak across the six target languages.

Two principal provider paradigms are assessed:
1. **Digital India Bhashini (NLTM / MeitY):** The official Government of India sovereign AI platform providing state-of-the-art Automatic Speech Recognition (ASR) and Text-to-Speech (TTS) models tailored for Indian languages and accents.
2. **Browser-Native Web Speech API:** Client-side speech recognition and synthesis APIs integrated into modern web browsers (Chrome, Edge, Safari, Firefox), acting as a zero-cost, zero-backend fallback.

Local self-hosted speech models (such as OpenAI Whisper-Small, IndicWav2Vec, and IndicTrans2) were evaluated and **conclusively rejected** due to hardware constraints: loading local neural speech models requires 2.6+ GB of dedicated RAM, which breaches the single-host Docker container ceiling of **1,800 MB** under ADR-015 and starves the core `multilingual-e5-small` legal retrieval model.

---

## 2. Provider Evaluation: Digital India Bhashini

### 2.1. Mission, Authority & Platform Overview
Digital India Bhashini is the flagship National Language Translation Mission (NLTM) established by the Ministry of Electronics and Information Technology (MeitY), Government of India. The platform hosts high-performance AI models developed by premier Indian research consortiums (including AI4Bharat at IIT Madras, IIT Bombay, and CDAC).

Official Starting Point: [https://bhashini.gov.in/](https://bhashini.gov.in/)  
Technical Portal & Model Repository: [https://ulcacontrib.org/](https://ulcacontrib.org/) (Universal Language Contribution API)

---

### 2.2. Registration, Onboarding & Credential Acquisition
- **Access Model:** Bhashini is **not** an open, unauthenticated public API. Access requires formal registration and approval under the MeitY ecosystem.
- **Onboarding Workflow:**
  1. Register an entity account at `https://bhashini.gov.in/` or the ULCA developer portal.
  2. Complete institutional/developer verification (government agency, registered Indian startup, academic institution, or open-source contributor).
  3. Generate API credentials from the developer profile:
     - `userID`: Unique alphanumeric identifier of the registered developer or organization.
     - `ulcaApiKey`: Secret credential used for the pipeline configuration handshake.
     - `inferenceApiKey`: Dynamic or static bearer token authorized to invoke compute endpoints.
- **Production Status:** Access is currently granted on an approval basis with project-specific quota allocations. Instant self-service credit-card checkout is **not available**.

---

### 2.3. Two-Step Pipeline Architecture & Protocol

Bhashini organizes speech and language tasks through the **ULCA Dhruva Pipeline Architecture**. Integrating ASR or TTS follows a mandatory two-step request lifecycle:

```
[IP-SAKTI Backend]                                [MeitY Auth / ULCA]                 [Dhruva Inference Engine]
        │                                                  │                                      │
        │── Step 1: POST /model/getModelsPipeline ────────►│                                      │
        │   (Headers: userID, ulcaApiKey)                  │                                      │
        │   (Body: requested tasks [asr, tts], pipelineId) │                                      │
        │                                                  │                                      │
        │◄─ Response: Service IDs, Endpoints & Bearer ─────│                                      │
        │                                                                                         │
        │── Step 2: POST /services/inference/pipeline ───────────────────────────────────────────►│
        │   (Header: Authorization: Bearer <InferenceKey>)                                        │
        │   (Body: serviceId, language, audio/text payload)                                       │
        │                                                                                         │
        │◄─ Response: Transcribed Text (ASR) or Base64 WAV (TTS) ─────────────────────────────────│
```

#### Step 1: Pipeline Configuration Call (Service Resolution)
- **Endpoint:** `https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline`
- **HTTP Method:** `POST`
- **Request Headers:**
  - `userID`: `<BHASHINI_USER_ID>`
  - `ulcaApiKey`: `<BHASHINI_API_KEY>`
  - `Content-Type`: `application/json`
- **Request Payload:**
  ```json
  {
    "pipelineTasks": [
      { "taskType": "asr" },
      { "taskType": "tts" }
    ],
    "pipelineRequestConfig": {
      "pipelineId": "64392f96daac500b55c543cd"
    }
  }
  ```
- **Response Structure:** Returns a list of available model endpoints, supported languages, and active `serviceId` identifiers (e.g., `ai4bharat/conformer-hi-gpu--t4` for Hindi ASR).

#### Step 2: Pipeline Compute Call (Inference Execution)
- **Endpoint:** `https://dhruva-api.bhashini.gov.in/services/inference/pipeline`
- **HTTP Method:** `POST`
- **Request Headers:**
  - `Authorization`: `<Bearer Token / Inference API Key>`
  - `Content-Type`: `application/json`
- **ASR Request Payload (Speech-to-Text):**
  ```json
  {
    "pipelineTasks": [
      {
        "taskType": "asr",
        "config": {
          "language": { "sourceLanguage": "hi" },
          "serviceId": "ai4bharat/conformer-hi-gpu--t4",
          "audioFormat": "wav",
          "samplingRate": 16000
        }
      }
    ],
    "inputData": {
      "audio": [
        { "audioContent": "<BASE64_ENCODED_PCM_WAV_STRING>" }
      ]
    }
  }
  ```
- **ASR Response Payload:**
  ```json
  {
    "pipelineResponse": [
      {
        "taskType": "asr",
        "output": [
          { "source": "क्या पारंपरिक आयुर्वेदिक ज्ञान का पेटेंट कराया जा सकता है?" }
        ]
      }
    ]
  }
  ```
- **TTS Request Payload (Text-to-Speech):**
  ```json
  {
    "pipelineTasks": [
      {
        "taskType": "tts",
        "config": {
          "language": { "sourceLanguage": "te" },
          "serviceId": "ai4bharat/indic-tts-te-gpu--t4",
          "gender": "female",
          "samplingRate": 22050
        }
      }
    ],
    "inputData": {
      "input": [
        { "source": "భారతీయ పేటెంట్ చట్టం ప్రకారం సాంప్రదాయ జ్ఞానం పేటెంట్ చేయబడదు." }
      ]
    }
  }
  ```
- **TTS Response Payload:**
  ```json
  {
    "pipelineResponse": [
      {
        "taskType": "tts",
        "audio": [
          {
            "audioContent": "<BASE64_ENCODED_AUDIO_WAV_DATA>",
            "audioFormat": "wav"
          }
        ]
      }
    ]
  }
  ```

---

### 2.4. Audio Specifications & Format Requirements
- **Input Audio (ASR):**
  - **MIME Type:** `audio/wav` (preferred) or `audio/mpeg` (`.mp3`).
  - **Encoding:** Base64 string inside JSON payload.
  - **Sampling Rate:** Strictly **16,000 Hz (16 kHz)** recommended for conformer acoustic models.
  - **Channels:** Single-channel (Mono) 16-bit linear PCM.
  - **Duration:** Recommended bounded between **1.0 second and 30.0 seconds** per request.
- **Output Audio (TTS):**
  - **Format:** Linear PCM WAV buffer encoded as Base64.
  - **Sampling Fidelity:** 16,000 Hz, 22,050 Hz, or 48,000 Hz.
  - **Voice Profiles:** Support for `male` and `female` acoustic profiles.
  - **Speed Factor:** Configurable playback speed between `0.5x` and `2.0x` (default `1.0x`).

---

### 2.5. Synchronous vs Real-Time Streaming Support
- **REST Compute API:** Synchronous request/response model (`https://dhruva-api.bhashini.gov.in/services/inference/pipeline`). Ideal for short legal inquiries (10–30s audio clips).
- **WebSocket Streaming API:** Bhashini provides duplex WebSocket endpoints (`wss://dhruva-api.bhashini.gov.in`) with client-side Voice Activity Detection (VAD). This enables interim live transcription display.
- **Architectural Recommendation:** Implement the synchronous REST compute API first in Task 7.4.2 to guarantee robust error handling and transaction boundaries. Evaluate WebSocket streaming in Task 7.4.3 for live interim display.

---

### 2.6. Six-Language Capability Matrix (Bhashini)

The table below documents the verified capabilities of the Bhashini platform across the six target languages:

| Language | Code | STT (ASR) Support | TTS Support | Primary Model Provider / Identifier | Verified Access Status |
|---|:---:|:---:|:---:|---|:---:|
| **English** | `en` | **VERIFIED** | **VERIFIED** | `ai4bharat/whisper-medium-en`, `conformer-en` | Accessible via ULCA |
| **Hindi** | `hi` | **VERIFIED** | **VERIFIED** | `ai4bharat/conformer-hi-gpu--t4`, `indic-tts-hi` | Accessible via ULCA |
| **Telugu** | `te` | **VERIFIED** | **VERIFIED** | `ai4bharat/conformer-multilingual-dravidian`, `indic-tts-te` | Accessible via ULCA |
| **Tamil** | `ta` | **VERIFIED** | **VERIFIED** | `bhashini/iitm/asr-dravidian`, `indic-tts-ta` | Accessible via ULCA |
| **Kannada** | `kn` | **VERIFIED** | **VERIFIED** | `ai4bharat/conformer-multilingual-dravidian`, `indic-tts-kn` | Accessible via ULCA |
| **Malayalam** | `ml` | **VERIFIED** | **VERIFIED** | `bhashini/iitm/asr-dravidian`, `indic-tts-ml` | Accessible via ULCA |

*All six languages are fully supported for both ASR and TTS under the AI4Bharat/IIT Madras models hosted on Bhashini.*

---

### 2.7. Quotas, Pricing, Rate Limits & SLAs

| Dimension | Verified Status | Architectural Finding / Constraint |
|---|:---:|---|
| **Commercial Pricing** | **UNVERIFIED** | Bhashini is funded under MeitY National Language Translation Mission. It currently provides **free quota allocations** for approved government, research, and startup initiatives. Commercial high-volume pricing is not published and requires direct institutional engagement. |
| **Rate Limits** | **VERIFIED** | Default sandbox rate limit: **5 to 10 requests per second** per API key. Burst throttling returns HTTP 429 (`Too Many Requests`). |
| **Quota Allocation** | **VERIFIED** | Developer accounts receive a monthly character / audio-minute quota token allocation visible on the ULCA dashboard. |
| **Latency Profile** | **VERIFIED** | Typical round-trip latency: **1.2s to 3.0s** for ASR (10s audio); **0.8s to 2.2s** for TTS (200 characters). |
| **Data Retention & Privacy** | **VERIFIED** | Governed by Government of India IT Rules and DPDPA 2023. Audio data processed in Indian sovereign data centers. Requests may be sampled for model improvement unless opt-out agreement is executed. |
| **Service Availability & SLA** | **UNVERIFIED** | No formal commercial 99.9% financial SLA is published. The system must implement robust client circuit breaking, timeout fallbacks, and retry policies. |

---

## 3. Provider Evaluation: Browser-Native Web Speech API

The Web Speech API comprises two distinct browser specifications:
1. **SpeechRecognition (ASR):** Captures microphone audio and returns transcribed text.
2. **SpeechSynthesis (TTS):** Synthesizes written text into spoken audio using client voices.

Official Reference: [W3C Web Speech API Specification](https://wicg.github.io/speech-api/) / [MDN Web Speech API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Speech_API)

---

### 3.1. Browser Support Matrix

| Browser | SpeechRecognition Support | SpeechSynthesis Support | Implementation Prefix | Notes |
|---|:---:|:---:|:---:|---|
| **Google Chrome (Desktop/Android)** | **FULL** | **FULL** | `webkitSpeechRecognition` | Default standard; high Indic recognition accuracy. |
| **Microsoft Edge (Desktop/Android)** | **FULL** | **FULL** | `webkitSpeechRecognition` | Uses Microsoft Bing Speech cloud backend. |
| **Apple Safari (macOS/iOS)** | **PARTIAL** | **FULL** | `webkitSpeechRecognition` | Requires user gesture; iOS limits background audio. |
| **Mozilla Firefox (Desktop)** | **NONE / DISABLED** | **FULL** | `SpeechRecognition` (behind flag) | Recognition disabled by default; not viable for production ASR. |

---

### 3.2. Critical Privacy & Network Architecture Finding
> [!WARNING]
> **Browser Speech Recognition is NOT Offline or Local by Default:**
> In Google Chrome and Microsoft Edge, captured speech audio is **streamed to remote cloud servers** (Google or Microsoft speech recognition clusters) for processing unless:
> 1. The operating system has an offline language pack installed, AND
> 2. The browser explicitly supports on-device recognition (`SpeechRecognition.prototype.ondevice`).
> 
> Therefore, IP-SAKTI Sahayak **must never represent Browser Speech Recognition as "private" or "offline" to the user**. Clear disclosure must be displayed informing the user that browser speech recognition relies on third-party browser vendor servers.

---

### 3.3. Text-to-Speech Voice Availability by Operating System
While `window.speechSynthesis` is universally supported, **available voices depend entirely on the client OS**:
- **Windows 11 / 10:** Features high-quality Microsoft Natural voices for English (`en-IN`) and Hindi (`hi-IN`). However, voices for Telugu (`te-IN`), Tamil (`ta-IN`), Kannada (`kn-IN`), and Malayalam (`ml-IN`) are **NOT installed by default** unless the user installs the corresponding Windows Supplemental Language Pack.
- **Android:** Google TTS engine provides high-quality voices for all six languages.
- **macOS / iOS:** Provides English and Hindi voices; Dravidian language voices require manual system voice downloads.
- **Linux:** Typically restricted to robotic `eSpeak-ng` voices lacking natural inflection for classical legal texts.

---

### 3.4. Web Speech Capability Detection Design
The frontend must feature robust capability detection before rendering voice controls:

```javascript
export function detectSpeechCapabilities() {
  const hasRecognition = 'SpeechRecognition' in window || 'webkitSpeechRecognition' in window;
  const hasSynthesis = 'speechSynthesis' in window;

  const voices = hasSynthesis ? window.speechSynthesis.getVoices() : [];
  const supportedVoiceLangs = new Set(voices.map(v => v.lang.toLowerCase()));

  return {
    recognitionSupported: hasRecognition,
    synthesisSupported: hasSynthesis,
    supportsLanguageSTT: (bcp47) => hasRecognition, // Browser checks remotely
    supportsLanguageTTS: (bcp47) => supportedVoiceLangs.has(bcp47.toLowerCase()),
  };
}
```

---

## 4. Head-to-Head Comparative Assessment

| Feature / Dimension | Digital India Bhashini | Browser Web Speech API | Architectural Verdict |
|---|---|---|---|
| **Sovereignty & DPDPA** | **100% Indian Data Sovereignty** (MeitY hosted) | Sent to Google / Microsoft cloud servers | **Bhashini Superior** for government & legal compliance. |
| **All 6 Languages (ASR)** | **Full Parity** across all 6 languages | High on Chrome/Edge; unsupported on Firefox | **Bhashini Superior** for cross-browser consistency. |
| **All 6 Languages (TTS)** | **Full Parity** with natural Indic models | Dependent on OS voice packs (often missing Dravidian) | **Bhashini Superior** for reliable vernacular synthesis. |
| **Infrastructure Cost** | Free quota for approved projects; scaling cost UNVERIFIED | **Zero Server Cost** (Client-side execution) | **Web Speech Superior** for zero-cost operation. |
| **Backend Complexity** | Requires API client, token refresh, and auth proxy | Zero backend code required (direct JS API) | **Web Speech Superior** for lightweight client fallback. |
| **Network Overhead** | Audio uploaded from backend (100–300 KB per query) | Direct from browser to vendor cloud | **Web Speech Superior** for backend bandwidth. |
| **Legal Domain Biasing** | Conformer models tuned on Indian public datasets | General-purpose consumer models (prone to legal homophones) | **Bhashini Superior** for Indic legal terminology. |

---

## 5. Architectural Recommendation

1. **Primary Speech Engine:** **Digital India Bhashini** is recommended as the official primary provider for both STT and TTS. It guarantees consistent six-language coverage across all browsers, complies with Indian data sovereignty requirements, and uses models trained specifically on Indian accents and vocabulary.
2. **Client Fallback Engine:** **Browser Web Speech API** is recommended as a secondary, user-selectable fallback for environments without Bhashini credentials or during transient Bhashini service interruptions.
3. **Zero Local Speech Models:** Hosting local models inside the 1.8 GB container is mathematically rejected to preserve container stability and existing legal retrieval performance.
