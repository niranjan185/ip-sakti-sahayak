# Phase 7 — Task 7.4.0: Bhashini and Indic Speech Architecture
# Speech Privacy, Security & Audio Governance

**Project:** IP-SAKTI Sahayak  
**Repository:** `d:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.0 — Speech Architecture, Provider Assessment and Implementation Planning  
**Document Identifier:** `PHASE7_TASK_7_4_0_PRIVACY_AND_SECURITY.md`  
**Status:** SECURITY & PRIVACY SPECIFICATION — STRICTLY READ-ONLY  
**Date:** November 22, 2026  
**Compliance Standard:** Digital Personal Data Protection Act (DPDPA), 2023 (India)

---

## 1. Executive Summary & Threat Model

Integrating speech capabilities into a legal research assistant dealing with Ayurvedic patents, traditional formulations, and biological diversity introduces distinct privacy and security risks:
1. **Acoustic Data Leakage:** Voice recordings carry acoustic metadata, biometric pitch, health markers, and environmental background noise (such as clinic consultations or hospital wards).
2. **Traditional Knowledge Misappropriation:** Traditional healers (*Vaidyas*) may speak undisclosed, community-held herbal formulations or trade secrets. Transmitting raw voice data to unverified commercial clouds risks illicit data harvesting.
3. **Denial of Service & Buffer Overflow:** Audio payloads are orders of magnitude larger than JSON text queries, exposing endpoints to memory exhaustion and buffer inflation attacks.
4. **Phonetic Hallucination of Statutory Authority:** Accidental misrecognition of section numbers (e.g., Section 3(p) misheard as Section 3(b)) could lead users to rely on incorrect statutory advice.

This document establishes the security boundaries, data flow controls, audio upload ceilings, and DPDPA 2023 compliance invariants for the speech subsystem.

---

## 2. Threat Modeling & Attack Surface Analysis (STRIDE)

| Threat Category (STRIDE) | Attack Vector / Risk | Architectural Mitigation |
|---|---|---|
| **Spoofing** | Unauthorized audio submission masquerading as legitimate user. | Endpoints require active session JWT authentication (`get_current_principal`). |
| **Tampering** | Man-in-the-middle interception or manipulation of audio streams. | Strict TLS 1.3 encryption in transit for both client-to-backend and backend-to-Bhashini connections. |
| **Repudiation** | User denies submitting a spoken query or claims system misrecognized. | Mandatory editable preview card requires explicit click confirmation; confirmed text is logged without audio. |
| **Information Disclosure** | Exposure of voice biometrics, raw audio files, or background conversations. | **Zero-retention policy:** Audio processed strictly in-memory (`io.BytesIO`); zero disk storage; zero audio logging. |
| **Denial of Service** | Uploading massive multi-gigabyte audio files to exhaust container RAM. | Bounded **2.0 MB** upload limit; **30-second** audio duration cap; sliding-window rate limiting. |
| **Elevation of Privilege** | Code execution via malformed audio container headers (e.g., WAV buffer overflow). | Multi-stage byte inspection with `wave` / `soundfile` safe headers parsing before memory expansion. |

---

## 3. Data Flow & Zero-Retention Architecture

```
[User Microphone]
       │
       ▼ (Raw Audio Stream)
[Browser MediaRecorder]
       │
       ▼ (HTTPS POST: Max 2.0 MB / 30s)
[SecurityHeadersMiddleware]
       │
       ▼
[RequestSizeLimitMiddleware] ──(> 2.0 MB?)──► [HTTP 413: Payload Too Large]
       │
       ▼ (Passes byte check)
[AudioValidator] ─────────────(Corrupt / Spoofed?)──► [HTTP 415: Unsupported Media Type]
       │
       ▼ (Safe in-memory BytesIO)
[BhashiniClient (Backend)] ───► [MeitY Bhashini Secure Endpoint]
       │                                     │
       ▼                                     ▼
[Normalized Text Only] ◄────── [Inference Response]
       │
       ▼
[Ephemeral Memory GC] ──► (Audio buffer immediately unlinked / zeroed from RAM)
```

### 3.1. Zero-Retention Invariant
1. **No Persistent Disk Storage:** Audio buffers received at `/api/v1/speech/transcribe` are processed exclusively in volatile memory (`io.BytesIO`). Audio files are **never** written to permanent storage, databases, or S3/object stores.
2. **Zero Audio in Logs:** Application logs strictly record metadata only (e.g., `duration_seconds: 4.2`, `language: 'hi'`, `provider: 'bhashini'`). Raw audio bytes, Base64 strings, and voice waveforms are excluded from application logs.
3. **No Voice Biometrics or Profiling:** The system neither generates nor extracts voiceprints, speaker embeddings, pitch profiles, or acoustic biometrics.
4. **Immediate Garbage Collection:** Audio buffers are unlinked and released immediately upon completion of the inference request within a standard Python `finally:` block:
   ```python
   try:
       audio_buffer = await request.body()
       result = await stt_provider.transcribe(audio_buffer)
       return result
   finally:
       del audio_buffer
       gc.collect()
   ```

---

## 4. Audio Ingestion Boundaries & Security Limits

To protect the container environment from memory exhaustion, the following strict bounds are enforced:

### 4.1. Payload Size & Duration Limits
- **Maximum Audio Duration:** **30 seconds** (sufficient for complex statutory inquiries; prevents podcast-style abuse).
- **Maximum Audio Body Size:** **2,097,152 bytes (2.0 MB)**.
- **Minimum Audio Duration:** **0.5 seconds** (filters accidental clicks and noise bursts).
- **MIME Type Whitelist:**
  - `audio/wav` (`audio/x-wav`)
  - `audio/webm` (`audio/webm;codecs=opus`)
  - `audio/ogg` (`audio/ogg;codecs=opus`)
  - `audio/mpeg` (`audio/mp3`)
- **Accepted Codecs & Sampling:**
  - 16,000 Hz, 16-bit linear PCM mono (preferred).
  - Automated client-side downsampling from 44.1/48 kHz to 16 kHz before upload.

---

### 4.2. Request Size Limit Middleware Architectural Adjustment
In Phase 8.3, `RequestSizeLimitMiddleware` established a global **64 KB request body limit** for JSON endpoints under `/api/v1/`.

> [!IMPORTANT]
> **Preservation of Existing 64 KB JSON Cap:**
> The global 64 KB limit must **not** be raised for existing JSON endpoints (`/api/v1/query`, `/api/v1/auth/*`).
> Instead, `RequestSizeLimitMiddleware` must implement **route-conditioned size boundaries**:
> ```python
> if path.startswith("/api/v1/speech/"):
>     max_allowed = settings.MAX_AUDIO_UPLOAD_SIZE_BYTES  # 2.0 MB (2,097,152 bytes)
> else:
>     max_allowed = settings.MAX_REQUEST_BODY_SIZE_BYTES  # 64 KB (65,536 bytes)
> ```
> This preserves defense-in-depth for text endpoints while accommodating bounded audio payloads.

---

### 4.3. Rate Limiting & Resource Protection
- **Speech Endpoints Rate Limit:** Maximum **10 requests per minute per authenticated principal** (enforced by the existing sliding-window `RateLimitingMiddleware`).
- **Concurrent Speech Requests:** Maximum **2 concurrent speech operations per user**.
- **Backend Timeouts:**
  - Handshake / Config call: **5.0 seconds**.
  - Inference compute call: **10.0 seconds** (fails with HTTP 504 Gateway Timeout if Bhashini is unresponsive).
- **Circuit Breaker:** If Bhashini fails 3 consecutive times within 30 seconds, the circuit breaker opens for 60 seconds, immediately directing frontend requests to the Web Speech fallback.

---

## 5. Compliance with Digital Personal Data Protection Act (DPDPA), 2023

As an Indian legal research system, IP-SAKTI Sahayak complies with the provisions of DPDPA 2023:

### 5.1. Informed Consent & Transparent Disclosure
Before microphone recording is activated, the user is presented with a **Speech Privacy Notice**:
> *"When voice input is enabled, your audio is processed solely to generate your text inquiry. Audio is never stored, sold, or used for voice biometrics. Processing is performed using Government of India Bhashini infrastructure. A text-only option is always available."*

### 5.2. Notice of Third-Party Processing
If the user selects the **Browser Web Speech fallback**, an explicit warning is displayed:
> *"Warning: You have selected Browser Web Speech. Your browser may transmit audio to external servers (Google/Microsoft) according to your browser vendor's privacy policy. To keep audio within sovereign Indian infrastructure, select Digital India Bhashini."*

### 5.3. Purpose Limitation & Data Minimization
- Audio is used **only** for real-time transcription.
- Transcripts are **only** processed for the immediate legal inquiry.
- Users can clear, edit, or delete the transcript before it is submitted to the retrieval engine.

---

## 6. Protection of Indigenous & Community Knowledge

Traditional medicine systems (Ayurveda, Siddha, Unani) contain traditional oral formulations. The speech architecture guarantees that:
1. Unnotified community knowledge spoken by a practitioner is not indexed, harvested, or leaked.
2. The system does not share raw voice data with global advertising or foundation model scraping networks.
3. In accordance with Section 3(p) of the Patents Act and Section 6 of the Biological Diversity Act, traditional knowledge inquiries are evaluated with strict provenance safeguards.
