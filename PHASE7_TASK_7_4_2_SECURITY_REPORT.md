# Phase 7 — Task 7.4.2: Bhashini Cloud Provider Security Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.2 — Bhashini Cloud Provider Integration  
**Status:** Completed & Verified  
**Date:** 2026-11-22  

---

## 1. Threat Modeling & Attack Surface Analysis

Connecting the application to external cloud speech APIs (MeitY Bhashini ULCA / Dhruva) introduces several attack vectors and trust boundary crossings that differ fundamentally from internal retrieval operations:

```
[Untrusted Client Request] 
      │
      ▼  [Trust Boundary 1: Rate Limiting & Route Size Limiting]
[FastAPI Speech Route]
      │
      ▼  [Trust Boundary 2: Deep Container Inspection & Validation]
[AudioValidator & SpeechService]
      │
      ▼  [Trust Boundary 3: SSRF Barrier & Host Allowlist Validation]
[BhashiniConfigClient & SSRFValidator]
      │
      ▼  [Trust Boundary 4: Circuit Breaker & Non-Billable Retry Protection]
[BhashiniHttpClient & Dhruva Compute] ──► [External MeitY Bhashini Cloud API]
```

### Threat Scenarios Evaluated:
1. **Server-Side Request Forgery (SSRF) via Malicious Configuration Callbacks:** A compromised or spoofed configuration endpoint returns a `callbackUrl` pointing to `http://169.254.169.254` (cloud metadata service) or `http://localhost:8000` (internal service loopback).
2. **Credential Exfiltration in Logs or Error Payloads:** `BHASHINI_ULCA_API_KEY`, `BHASHINI_USER_ID`, or inference authorization bearer tokens leaking into console stdout, application logs, or user-facing HTTP 500 error responses.
3. **Runaway Billing & DoS through Careless Retries:** Retrying non-transient 4xx errors (e.g. invalid credentials or unprocessable payloads) or looping indefinitely on asynchronous jobs.
4. **Decompression & Memory Exhaustion Bombs:** Returning oversized (>15 MB) payloads or corrupt Base64 buffers from external endpoints to crash the application runtime on 8 GB RAM infrastructure.
5. **Privacy Breaches under DPDPA 2023:** Storing raw voice audio files or sensitive transcripts on disk without explicit consent.
6. **Hallucinatory Legal Query Ingestion:** Automatically routing unreviewed speech transcripts directly into the legal query engine.

---

## 2. Defensive Controls Implemented & Verified

### 2.1 SSRF Barrier & Host Allowlist (`BhashiniSSRFValidator`)
- **HTTPS Enforcement:** Any URL with an unencrypted `http://` scheme is rejected immediately with `SSRFValidationError`.
- **Approved Host Allowlist:** Only hostnames explicitly declared in `BHASHINI_ALLOWED_HOSTS` are permitted:
  - `meity-auth.ulcacontrib.org`
  - `dhruva-api.bhashini.gov.in`
  - `bhashini.gov.in`
  - `ulcacontrib.org`
- **Private & Loopback IP Rejection:** Direct IP literals (e.g. `127.0.0.1`, `10.0.0.1`, `192.168.1.1`, `172.16.0.1`, `169.254.169.254`, `::1`) and local hostnames (`localhost`, `.local`, `.internal`) are rejected unconditionally.
- **Port Restriction:** Only standard HTTPS port 443 is permitted; non-standard ports (e.g., 8080, 8443) are rejected.
- **No Automatic Redirection:** `BhashiniHttpClient` is configured with `follow_redirects=False` to prevent open-redirect SSRF bypasses.

### 2.2 Server-Side Credential Protection & Redaction
- **No Credential Logging:** In `BhashiniHttpClient`, sensitive headers (`Authorization`, `ulcaApiKey`, `userID`) are masked with `***` prior to emitting debug logs.
- **No Credential Exposure in Capabilities:** The `GET /api/v1/speech/capabilities` endpoint reports boolean configuration status (`bhashini_configured: bool`), but never returns secret keys or tokens.
- **Server-Side Isolation:** Secrets reside solely in server environment variables and are never transmitted to frontend clients.

### 2.3 Circuit Breaker & Cost-Conscious Retry Defense
- **Circuit Breaker Isolation:** Independent state machines (`CLOSED`, `OPEN`, `HALF_OPEN`) protect STT and TTS services. If Bhashini experiences an outage (5 consecutive failures), the circuit trips to `OPEN`, immediately fast-failing subsequent calls without consuming outbound network bandwidth.
- **Non-Billable Error Gating:** In `BhashiniRetryPolicy`, HTTP 400 (Bad Request), 401/403 (Invalid Auth), and 422 (Unprocessable) are explicitly classified as non-retryable. They raise immediately without second attempts, preventing redundant, billable upstream API requests.
- **Bounded Async Polling:** Asynchronous jobs enforce a strict 30-second operation deadline (`BHASHINI_TOTAL_TIMEOUT_SECONDS`) with minimum 0.5s polling intervals, eliminating infinite polling loops.

### 2.4 Deep Container Verification & Memory Limits
- **Deep WAV Inspection:** `AudioValidator` verifies:
  - Channels (must be 1 mono or 2 stereo).
  - Sample rate (bounded between 8 kHz and 48 kHz).
  - Bit width (8, 16, 24, 32-bit PCM).
  - Container length fields against actual byte length, rejecting truncated files and trailing binary debris.
- **Max Payload Size Bounding:** Incoming requests are bounded to 10 MB (`RequestSizeLimitMiddleware`), while outgoing provider responses are bounded to 15 MB (`MAX_RESPONSE_BYTES`).

### 2.5 Ephemeral In-Memory Privacy (DPDPA 2023)
- **Zero Disk Persistence:** No audio files or temporary clips are written to disk. Audio exists solely in transient in-memory buffers (`io.BytesIO`).
- **Guaranteed Cleanup:** `BhashiniSpeechToTextProvider.transcribe()` and `SpeechService.transcribe()` invoke explicit `del audio_bytes` and `gc.collect()` within mandatory `finally:` blocks.
- **Zero Transcript Logging:** User speech transcripts are not written to application log files.

### 2.6 Strict Legal Safety Invariant
- **Human-in-the-Loop Review:** Transcription output (`TranscriptionResponse`) returns exclusively the recognized text and confidence score for user inspection.
- **Zero Auto-Submission:** The backend does not pipe speech output to `/api/v1/query`, the Legal Knowledge Graph, or the orchestration engine. Complete review and submission control remains with the legal researcher.

---

## 3. Security Verification Matrix

| Security Control | Test Identifier | Verification Result |
|---|---|:---:|
| HTTPS-only scheme enforcement | `test_ssrf_validator_rejects_insecure_http_scheme` | **VERIFIED** |
| Localhost / loopback rejection | `test_ssrf_validator_rejects_loopback_and_localhost` | **VERIFIED** |
| Private IP & Cloud metadata rejection | `test_ssrf_validator_rejects_private_cloud_metadata_and_lan_ips` | **VERIFIED** |
| Arbitrary domain rejection | `test_ssrf_validator_rejects_untrusted_arbitrary_domains` | **VERIFIED** |
| Non-standard port rejection | `test_ssrf_validator_rejects_non_standard_ports` | **VERIFIED** |
| Credential masking in client logs | `test_credentials_redacted_from_client_logs` | **VERIFIED** |
| Zero network calls when external calls disabled | `test_no_external_calls_when_external_flag_disabled` | **VERIFIED** |
| Zero network calls when credentials missing | `test_no_external_calls_when_credentials_missing` | **VERIFIED** |
| Oversized provider response rejection (>15 MB) | `test_oversized_provider_response_rejected` | **VERIFIED** |
| Circuit breaker fast-failure when OPEN | `test_circuit_breaker_trips_to_open_on_threshold` | **VERIFIED** |
| Non-retryable 401 fails without second attempt | `test_retry_policy_does_not_retry_non_retryable_error` | **VERIFIED** |
| Safe capabilities reporting without secret leakage | `test_capabilities_reports_readiness_without_leaking_secrets` | **VERIFIED** |
| Zero automated query submission | `test_legal_safety_invariant_zero_blind_submission` | **VERIFIED** |

---

## 4. Residual Risks & Next Steps (Task 7.4.3)

1. **User Credential Provisioning:** When configuring live credentials in `.env`, the user must supply valid Bhashini credentials (`BHASHINI_USER_ID`, `BHASHINI_ULCA_API_KEY`) and set `SPEECH_EXTERNAL_ENABLED=true`.
2. **Frontend Microphone Consent (Task 7.4.3):** The frontend audio recording component must present an explicit Privacy & Consent notice before requesting browser microphone permissions.
