# Phase 7 — Task 7.4.1: Backend Speech Foundation Security Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.1 — Backend Speech Foundation  
**Status:** Completed & Verified  
**Date:** 2026-11-22  

---

## 1. Threat Model & Security Posture Overview

The introduction of audio processing endpoints (`/api/v1/speech/transcribe` and `/api/v1/speech/synthesize`) introduces distinct attack surfaces and operational risks compared to standard JSON API endpoints:

1. **Denial of Service (DoS) via Oversized Buffers:** Audio payloads can easily consume excessive network bandwidth and server RAM.
2. **Decompression & Memory Exhaustion Bombs:** Maliciously crafted container headers declaring misleading lengths or infinite stream chunks.
3. **MIME Spoofing / Polyglot Executables:** Files masquerading as WAV/WebM while containing malicious payloads.
4. **Data Privacy & Surveillance Concerns (DPDPA 2023):** Persistent storage of user voice recordings or biometric patterns.
5. **Unauthorized Upstream API Abuse:** Abuse of speech synthesis or transcription endpoints to trigger costly upstream cloud API fees.
6. **Silent / Corrupt Audio Abuse:** Submission of blank audio, null bytes, or corrupt headers to degrade server thread efficiency.
7. **Hallucinatory Query Execution:** Automated submission of unreviewed phonetic transcripts into the legal query engine.

---

## 2. Defensive Controls Implemented

### 2.1 Route-Conditioned Upload Size Limits (`RequestSizeLimitMiddleware`)
- **Vulnerability Mitigated:** Blanket expansion of request size limits to 10 MB would expose the entire application (including `/api/v1/query`, `/api/v1/auth`, `/api/v1/graph`) to memory exhaustion attacks.
- **Control:** Route-conditioned bounding:
  - Any request targeting `/api/v1/speech/*` is permitted up to `SPEECH_MAX_UPLOAD_MB` (10 MB).
  - All other API endpoints retain their strict 64 KB (`MAX_REQUEST_SIZE_BYTES`) limit.
- **Verification:** Verified by `test_api_route_conditioned_size_limit_preserves_global_64kb`, ensuring `/api/v1/query` with 70 KB payload receives HTTP 413, while `/api/v1/speech/transcribe` processes 128 KB audio buffers safely.

### 2.2 Content-Type Filtering & Exemption Isolation
- **Control:** `RequestSizeLimitMiddleware` previously rejected any mutating request body whose `Content-Type` was not `application/json`.
- **Mitigation:** The JSON-only requirement is retained application-wide and exempted exclusively for `/api/v1/speech/*`. Speech routes accept `multipart/form-data` and `application/json` (for base64-encoded audio payloads).

### 2.3 Strict Audio Container & Magic Bytes Inspection
- **Vulnerability Mitigated:** MIME-type spoofing (e.g., uploading an executable or PDF renamed as `.wav`).
- **Control:** `AudioValidator` inspects the initial byte headers (magic numbers):
  - **WAV:** Requires `RIFF` prefix at bytes 0-4 and `WAVE` format at bytes 8-12.
  - **WebM / MKV:** Requires EBML header signature `0x1A 0x45 0xDF 0xA3`.
  - **OGG:** Requires `OggS` container header at bytes 0-4.
  - **MP3:** Requires ID3 header (`ID3`) or MPEG frame sync word `0xFF 0xFB/F3/F2`.
  - **MP4 / M4A:** Requires `ftyp` box at bytes 4-8.
- Payloads failing magic byte validation are rejected immediately with `AudioValidationError` (HTTP 400) without invoking audio decoders.

### 2.4 Silence & Null-Byte Defense
- **Vulnerability Mitigated:** Denial-of-service by flooding the server with zeroed buffers (null bytes).
- **Control:** `AudioValidator` examines byte entropy; buffers where all non-header samples equal `0x00` are rejected as invalid silence/blank buffers.

### 2.5 Audio Duration Bounding
- **Vulnerability Mitigated:** Excessive audio duration causing provider thread starvation or cloud billing runaway.
- **Control:** For WAV audio, `AudioValidator` parses the `fmt ` chunk sample rate, channel count, and bit depth to compute exact duration. Audio exceeding `SPEECH_MAX_DURATION_SECONDS` (60s) is rejected with HTTP 400.

### 2.6 Ephemeral In-Memory Lifecycle (DPDPA 2023 Compliance)
- **Vulnerability Mitigated:** Storage of voice recordings violating India's Digital Personal Data Protection Act (DPDPA) 2023.
- **Control:**
  1. Audio is processed solely in volatile memory (`io.BytesIO` / byte slices).
  2. No temporary files are written to disk (`/tmp`, Windows `%TEMP%`, or project directory).
  3. `SpeechService` enforces explicit deletion (`del audio_bytes`) and triggers garbage collection (`gc.collect()`) within a mandatory `finally:` block.
  4. Audio payload content is never logged in application or security audit logs.

### 2.7 Mandatory JWT Authentication & Speech Rate Limiting
- **Authentication:** All speech transcription and synthesis endpoints require valid JWT Bearer authentication (`get_current_principal`). Unauthenticated calls are rejected with HTTP 401. Only `/api/v1/speech/capabilities` is public.
- **Dedicated Rate Limiter Bucket:** `RateLimitingMiddleware` assigns speech routes a dedicated bucket (`RATE_LIMIT_SPEECH_PER_MINUTE = 10` requests/min per IP/principal). This isolates speech consumption from standard query quotas.

### 2.8 Legal Safety Invariant: Human-in-the-Loop Review
- **Vulnerability Mitigated:** Phonetic ambiguity (e.g., homophones or misheard section numbers) silently contaminating legal research results.
- **Control:** Speech transcription returns a `TranscriptionResponse` object containing the raw transcript and confidence score. The transcript is presented in the user interface for editing and validation; **under no circumstances does the backend automatically pipe speech output into the retrieval orchestrator**.

---

## 3. Security Verification Checklist

| Security Control | Verification Test | Status |
|---|---|:---:|
| Safe disabled default (`SPEECH_ENABLED=False`) | `test_speech_configuration_safe_defaults` | **VERIFIED** |
| Service disabled guard (`SpeechServiceDisabledError`) | `test_speech_service_disabled_by_default` | **VERIFIED** |
| Unauthenticated access rejected (HTTP 401) | `test_api_transcribe_unauthenticated_rejected` | **VERIFIED** |
| Non-whitelisted MIME type rejection | `test_audio_validator_disallowed_mime_type` | **VERIFIED** |
| Container magic byte spoofing rejection | `test_audio_validator_malformed_container_signature` | **VERIFIED** |
| Empty / truncated payload rejection | `test_audio_validator_empty_payload` | **VERIFIED** |
| Null-byte silent buffer rejection | `test_audio_validator_null_bytes_rejection` | **VERIFIED** |
| Oversized payload rejection (>10 MB) | `test_audio_validator_oversized_payload` | **VERIFIED** |
| Excessive duration rejection (>60s) | `test_audio_validator_duration_exceeded` | **VERIFIED** |
| Route conditioning: speech allows 10MB, query retains 64KB | `test_api_route_conditioned_size_limit_preserves_global_64kb` | **VERIFIED** |
| Zero disk storage / Ephemeral memory cleanup | Code inspection (`SpeechService.transcribe`) | **VERIFIED** |
| No automated query dispatch | `test_transcription_not_automatically_submitted_to_query` | **VERIFIED** |

---

## 4. Residual Risks & Next Steps (Task 7.4.2)

- **External Network Isolation:** External Bhashini cloud calls remain disabled (`SPEECH_EXTERNAL_ENABLED=False`). All unit tests run against offline deterministic mocks.
- **Task 7.4.2 Preparation:** When integrating the live Bhashini API in Task 7.4.2, credential management will enforce vault/environment-variable storage (`BHASHINI_API_KEY`, `BHASHINI_USER_ID`) with egress timeouts and exponential backoff retry caps.
