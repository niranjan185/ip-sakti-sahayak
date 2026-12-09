# Phase 7 — Task 7.4.5: Privacy & Safety Report
## Audio Data Lifecycle, Ephemerality, DPDPA Posture & Security Safeguards

**Project:** IP-SAKTI Sahayak  
**Repository:** `d:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.5 — End-to-End Evaluation, 36-Scenario Speech Benchmark & Acceptance Sign-Off  
**Date:** 2026-11-26  
**Status:** VERIFIED & HARDENED  

---

## 1. Executive Summary

This report establishes the privacy architecture, security controls, and statutory compliance posture of the multilingual speech subsystem in IP-SAKTI Sahayak.

Voice input introduces distinct privacy considerations under India's **Digital Personal Data Protection Act, 2023 (DPDPA 2023)** and international standards:
1. Acoustic voiceprints and spoken recordings can constitute personal and biometric identifiers.
2. Spoken legal queries may reference proprietary formulations, commercial trade secrets, or sacred community-held traditional knowledge.
3. Third-party cloud processing (e.g., Bhashini ULCA / Dhruva or browser-managed Web Speech) requires transparent boundary disclosures and explicit affirmative consent.

The implementation enforces **no intentional persistent storage on disk**, **immediate release of application references in memory with runtime garbage collection triggering**, **strict rate and upload boundaries**, **SSRF protections**, and **redaction of sensitive spoken queries from system logs**.

---

## 2. Audio Data Lifecycle & Ephemerality Architecture

The end-to-end lifecycle of audio data strictly enforces non-persistence:

```
[Browser Microphone]
        |
        | 1. User records audio via MediaRecorder (WAV/WebM)
        v
[Browser Memory (Blob)]
        |
        | 2. Explicit User Action: "Transcribe Recording"
        |    (Multipart POST to /api/v1/speech/transcribe with Bearer JWT)
        v
[FastAPI Request Handler]
        |
        | 3. Read into ephemeral in-memory bytes (in-RAM only; no tempfile on disk)
        v
[AudioValidator]
        |
        | 4. Validate size (<=10 MB), duration (<=60s), magic signatures, sample rate
        v
[Active STT Provider]
        |
        | 5. Process audio in-memory (Mock offline double or Bhashini inference)
        v
[Finally Block Enforcement]
        |
        | 6. del audio_bytes; gc.collect()  <-- REFERENCE RELEASE & HEAP RECLAMATION
        v
[JSON Response: {transcript, confidence, provider_id}]
        |
        v
[Frontend Transcript Editor]
        | 7. User inspects, edits, or discards text
        |    CRITICAL INVARIANT: Zero automatic legal query dispatch
```

### Technical Retention Controls:
- **No Intentional Persistent Storage on Disk:** No temporary `.wav` or `.webm` files are written to the host filesystem during `/transcribe` or `/synthesize` requests. Audio payloads exist purely as short-lived byte arrays in application process memory.
- **Release of Application References:** Every provider call is wrapped in a `try...finally` block that explicitly deletes the local variable reference (`del audio_bytes`).
- **Runtime Heap Reclamation:** An explicit call to `gc.collect()` requests the Python interpreter garbage collector to reclaim unreferenced memory blocks on the heap immediately following transcription.
- **Precision Regarding Memory Reclamation vs. Cryptographic Erasure:**
  > [!IMPORTANT]
  > **Technical Precision on Memory Handling:** The Python runtime garbage collector operates on managed heap abstractions and does **not** provide hardware-level or operating-system-level cryptographic zeroing (such as `SecureZeroMemory` or C11 `memset_s`). While the application releases all references and triggers garbage collection, freed memory may temporarily linger in unallocated virtual memory pages until reused by the process or reclaimed by the OS. It is therefore accurately characterized as *reference release and heap reclamation*, not *secure cryptographic memory erasure*.
- **Frontend Blob Lifecycle:** In the React frontend ([AudioPlayer.jsx](file:///d:/projects/ip-sakti-sahayak/frontend/src/components/speech/AudioPlayer.jsx)), generated Object URLs (`URL.createObjectURL(blob)`) are tracked and revoked via `URL.revokeObjectURL()` on component unmount, audio close, or new track playback, preventing client-side memory leakage.

---

## 3. Logging, Redaction & Audit Boundaries

To prevent accidental data leakage into log aggregation pipelines:
1. **No Raw Audio in Logs:** Binary audio buffers are never logged, serialized, or emitted in error traces.
2. **Transcript Masking:** Structured server logs record operational telemetry only:
   `provider_id`, `language_code`, `byte_size`, and `duration_seconds`.
   Raw transcribed query text is omitted from server log outputs.
3. **No Internal Stack Leaks:** Unhandled exceptions in the speech endpoints are caught by `GlobalExceptionHandler` and returned as sanitized JSON error payloads (HTTP 500) without exposing internal file paths, thread IDs, or dependency traces.

---

## 4. API Security & Defense-in-Depth

The speech subsystem adheres to the Phase 8 API hardening and security baseline:

| Security Domain | Control Implemented | Verification Status |
|:---|:---|:---:|
| **Authentication** | All speech routes (`/transcribe`, `/synthesize`, `/disclaimer`, `/compose`) require valid HMAC-SHA256 JWT Bearer authentication. | **Verified** |
| **Payload Size Capping** | Capped at 10 MB (`SPEECH_MAX_UPLOAD_MB`). Payloads exceeding 10 MB are rejected with HTTP 413. | **Verified** |
| **Duration Enforcement** | Audio duration is capped at 60 seconds (`SPEECH_MAX_DURATION_SECONDS`). Container inspection validates PCM frame bounds. | **Verified** |
| **Container Signature Check** | Magic byte inspection validates true container signatures (RIFF for WAV, EBML for WebM, OggS for OGG, ID3 for MP3, ftyp for MP4). | **Verified** |
| **Null-Byte Anti-Tampering** | Payloads composed entirely of null bytes are rejected immediately as corrupted or malicious dummy files. | **Verified** |
| **SSRF Mitigation** | External Bhashini pipeline requests validate destination hostnames against `BHASHINI_ALLOWED_HOSTS` allowlist (`meity-auth.ulcacontrib.org`, `dhruva-api.bhashini.gov.in`). | **Verified** |
| **Rate Limiting** | Speech endpoints are throttled under `RATE_LIMIT_SPEECH_PER_MINUTE` (default 10 requests/minute per principal) with `Retry-After` headers. | **Verified** |

---

## 5. Third-Party Provider & Web Speech Disclosures

### 5.1 Browser-Native Web Speech Recognition
- **Architecture:** The frontend offers an optional browser Web Speech fallback (`SpeechRecognition` / `webkitSpeechRecognition`).
- **Processing Reality Disclosure:** The application documentation and UI explicitly disclose that browser-native Web Speech recognition is **not universally offline**. Depending on the browser implementation (e.g., Google Chrome, Microsoft Edge, Safari), audio may be streamed to browser vendor cloud services for recognition.
- **User Disclosure:** Users are alerted to this external processing behavior before activating browser-native speech recognition.

### 5.2 Bhashini ULCA / Dhruva Cloud Provider
- **National Cloud Infrastructure:** Bhashini is an Indian government (MeitY) digital public infrastructure project hosted on National Informatics Centre (NIC) and government cloud infrastructure.
- **Credential Governance:** External requests to Bhashini are strictly gated behind `SPEECH_EXTERNAL_ENABLED=True` and require valid user credentials (`BHASHINI_USER_ID`, `BHASHINI_ULCA_API_KEY`).
- **Offline Integrity:** When credentials are absent, the application remains strictly offline using deterministic mock doubles. The benchmark runner refuses to silently submit requests without explicit configuration.

### 5.3 Confidential & Traditional Knowledge Governance
- Spoken queries regarding secret formulation processes, undisclosed community heritage, or sacred traditional knowledge must **never be routed to external cloud ASR engines** without sovereign community consent.
- Users researching sensitive matters are advised to use offline text entry or local self-hosted speech models.

---

## 6. DPDPA 2023 & GDPR Statutory Posture

> [!WARNING]
> **Legal Compliance Disclaimer:**  
> The technical controls implemented in IP-SAKTI Sahayak (ephemeral memory handling, zero disk retention, audio sanitization, and encryption in transit) provide robust engineering safeguards for audio data.  
> 
> However, these technical safeguards **do not alone establish turnkey compliance with the Digital Personal Data Protection Act, 2023 (DPDPA) or the General Data Protection Regulation (GDPR)**.  
> 
> Formal statutory compliance requires organizational governance, including:
> 1. Executed Data Protection Agreements (DPAs) with external speech service providers (e.g., MeitY / Bhashini).
> 2. Documented Data Protection Impact Assessments (DPIA) for biometric and voice data collection.
> 3. User consent notices compliant with Section 5 and Section 6 of DPDPA 2023.
> 4. Established grievance redressal mechanisms and Data Protection Officer (DPO) oversight under Section 8 of DPDPA 2023.

---

## 7. Operational Status & Pending External Evaluations

- **Live Bhashini Evaluation:** **PENDING** — Gated behind `SPEECH_EXTERNAL_ENABLED=False` and unconfigured cloud credentials; live transmission risks are strictly avoided in offline development.
- **Human Panel Review:** **PENDING** — Formal privacy and user experience assessments by external legal advocates and linguists remain pending formal panel execution.
