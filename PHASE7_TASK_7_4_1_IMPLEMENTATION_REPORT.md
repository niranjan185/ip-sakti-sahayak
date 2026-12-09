# Phase 7 — Task 7.4.1: Backend Speech Foundation Implementation Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.1 — Backend Speech Foundation  
**Status:** Completed  
**Author:** AI Systems Architect & Multilingual NLP Engineer  
**Date:** 2026-11-22  

---

## 1. Executive Summary

Phase 7 Task 7.4.1 establishes the production-grade backend speech subsystem foundation for IP-SAKTI Sahayak. This foundation enables offline-deterministic Speech-to-Text (STT) and Text-to-Speech (TTS) capabilities across all six scheduled Indic languages:
- **English (`en`)**
- **Hindi (`hi`)**
- **Telugu (`te`)**
- **Tamil (`ta`)**
- **Kannada (`kn`)**
- **Malayalam (`ml`)**

The architecture introduces a modular, provider-agnostic service layer under `backend/app/services/speech/`, robust container and audio validation, ephemeral in-memory buffer handling with zero persistent disk storage, route-conditioned upload size limits in security middleware, and authenticated FastAPI endpoints under `/api/v1/speech`.

Crucially, this foundation enforces the strict legal safety invariant: **Speech transcription output is returned solely to the client application for user inspection, editing, and confirmation. It is NEVER automatically submitted to the legal query pipeline (`/api/v1/query`).**

---

## 2. Architectural Blueprint

The speech subsystem is decoupled from provider implementations, retrieval services, and vector storage:

```
                          ┌─────────────────────────────────────┐
                          │     FastAPI Endpoints Layer         │
                          │   /api/v1/speech/{capabilities,     │
                          │        transcribe, synthesize}      │
                          └──────────────────┬──────────────────┘
                                             │
                          ┌──────────────────▼──────────────────┐
                          │            SpeechService            │
                          │   (Orchestrator & Memory Guard)     │
                          └──────┬───────────┬───────────┬──────┘
                                 │           │           │
       ┌─────────────────────────┘           │           └─────────────────────────┐
       ▼                                     ▼                                     ▼
┌──────────────┐                  ┌────────────────────┐                ┌─────────────────────┐
│AudioValidator│                  │SpeechCapabilitySvc │                │SpeechProviderRegistry│
│- MIME check  │                  │- 6-language matrix │                │- Thread-safe registry│
│- Magic bytes │                  │- Provider reconcile│                │- Independent STT/TTS │
│- Duration/Sz │                  │- Upload constraints│                │  selection           │
└──────────────┘                  └────────────────────┘                └──────────┬──────────┘
                                                                                   │
                                                         ┌─────────────────────────┴──────────┐
                                                         ▼                                    ▼
                                             ┌──────────────────────┐             ┌──────────────────────┐
                                             │MockSpeechToTextProv  │             │MockTextToSpeechProv  │
                                             │- Deterministic Indic │             │- Valid WAV Tone      │
                                             │- Simulated Timeouts  │             │- Simulated Timeouts  │
                                             │- Simulated Failures  │             │- Simulated Failures  │
                                             └──────────────────────┘             └──────────────────────┘
```

---

## 3. Subsystem Components & Responsibilities

| File Path | Component | Responsibility |
|---|---|---|
| `backend/app/core/config.py` | `Settings` | Added `SPEECH_ENABLED=False`, `SPEECH_PROVIDER="mock"`, `SPEECH_EXTERNAL_ENABLED=False`, `SPEECH_MAX_UPLOAD_MB=10`, `SPEECH_MAX_DURATION_SECONDS=60`, `RATE_LIMIT_SPEECH_PER_MINUTE=10`, `SPEECH_ALLOWED_MIME_TYPES`. |
| `backend/app/schemas/speech.py` | Pydantic Schemas | Defined `AudioMimeType`, `VoiceGender`, `SpeechProcessingStatus`, `AudioPayload`, `TranscriptionRequest`, `TranscriptionResponse`, `SynthesisRequest`, `SynthesisResponse`, `LanguageCapability`, `SpeechCapabilitiesResponse`. |
| `backend/app/services/speech/base.py` | `SpeechToTextProvider`, `TextToSpeechProvider` | Abstract base classes defining asynchronous provider contracts (`transcribe`, `synthesize`, `get_capabilities`). |
| `backend/app/services/speech/exceptions.py` | Custom Exceptions | Typed hierarchy: `SpeechError`, `AudioValidationError`, `UnsupportedLanguageError`, `ProviderUnavailableError`, `ProviderTimeoutError`, `ProviderInferenceError`, `SpeechServiceDisabledError`. |
| `backend/app/services/speech/audio_validator.py` | `AudioValidator` | Enforces MIME whitelist, max upload size (10 MB), max duration (60s), magic byte container signatures (WAV, WebM, OGG, MP3, MP4), null-byte blank rejection, and empty buffer checks. |
| `backend/app/services/speech/capabilities.py` | `SpeechCapabilityService` | Declares independent STT and TTS support across all 6 languages (`en`, `hi`, `te`, `ta`, `kn`, `ml`) and reconciles them with active provider status. |
| `backend/app/services/speech/mock_provider.py` | `MockSpeechToTextProvider`, `MockTextToSpeechProvider` | Offline, deterministic mock providers. Returns domain-authentic legal queries in all 6 Indic languages; generates valid 16kHz PCM WAV tone; supports fault injection (timeout, error). |
| `backend/app/services/speech/registry.py` | `SpeechProviderRegistry` | Thread-safe singleton registry allowing independent selection of active STT and TTS engines. |
| `backend/app/services/speech/service.py` | `SpeechService` | High-level orchestrator. Coordinates validation, provider dispatch, ephemeral in-memory cleanup (`del`, `gc.collect()`), and human review return. |
| `backend/app/api/v1/endpoints/speech.py` | FastAPI Router | Implements `GET /capabilities`, `POST /transcribe` (supporting both multipart file uploads and JSON Base64 payloads), and `POST /synthesize`. |
| `backend/app/middleware/request_size.py` | `RequestSizeLimitMiddleware` | Implements route conditioning: `/api/v1/speech/*` allows bounded 10 MB uploads, while existing endpoints strictly retain the 64 KB limit. Exempts speech routes from JSON-only Content-Type rejection. |
| `backend/app/middleware/rate_limit.py` | `RateLimitingMiddleware` | Added dedicated rate limit bucket for speech endpoints (`RATE_LIMIT_SPEECH_PER_MINUTE = 10`). |

---

## 4. Language Support & Capability Declarations

Capabilities are declared independently for STT and TTS to accommodate asymmetric provider capabilities:

| Language Code | Language Name | STT Supported (Mock) | TTS Supported (Mock) | Domain Bias Default |
|---|---|:---:|:---:|---|
| `en` | English | Yes | Yes | `legal_ayurveda` |
| `hi` | Hindi (हिन्दी) | Yes | Yes | `legal_ayurveda` |
| `te` | Telugu (తెలుగు) | Yes | Yes | `legal_ayurveda` |
| `ta` | Tamil (தமிழ்) | Yes | Yes | `legal_ayurveda` |
| `kn` | Kannada (ಕನ್ನಡ) | Yes | Yes | `legal_ayurveda` |
| `ml` | Malayalam (മലയാളം) | Yes | Yes | `legal_ayurveda` |

---

## 5. Middleware Route-Conditioning Defense

The original `RequestSizeLimitMiddleware` enforced a strict global 64 KB ceiling and required `Content-Type: application/json` for all mutating requests. 

To permit 10 MB audio uploads without degrading defense-in-depth across the rest of the application:
1. **Route-Conditioned Size Limits:**
   ```python
   # backend/app/middleware/request_size.py
   is_speech_route = path.startswith("/api/v1/speech/")
   max_allowed_bytes = (
       settings.SPEECH_MAX_UPLOAD_MB * 1024 * 1024
       if is_speech_route
       else settings.MAX_REQUEST_SIZE_BYTES  # 64 KB
   )
   ```
2. **Content-Type Filter Route Exemption:**
   The JSON-only Content-Type check is retained for all standard endpoints, but exempted for speech routes (`and not is_speech_route`), allowing `multipart/form-data` and `audio/*` uploads.
3. **Verification:** Verified by `test_api_route_conditioned_size_limit_preserves_global_64kb`, which proves that `/api/v1/query` rejects a 70 KB payload with HTTP 413 while `/api/v1/speech/transcribe` accepts a 128 KB audio file with HTTP 200.

---

## 6. Ephemeral Audio Processing & Privacy (DPDPA 2023)

In accordance with India's Digital Personal Data Protection Act (DPDPA) 2023 and ADR safety constraints:
- Voice biometrics and audio recordings are **never written to physical disk or temporary directories**.
- Audio is validated and decoded exclusively in volatile memory (`io.BytesIO` / in-memory byte buffers).
- Immediate cleanup is enforced in `finally:` blocks within `SpeechService`:
  ```python
  finally:
      del audio_bytes
      gc.collect()
  ```
- No audio logs or raw voice buffers are persisted in log files or audit state stores.

---

## 7. Strict Legal Safety Invariant

**Invariant:** Speech transcription output is returned strictly to the client application for user inspection, editing, and confirmation. It is **NEVER** automatically submitted to the legal query pipeline (`/api/v1/query`).

- `TranscriptionResponse` returns exclusively: `transcript`, `language`, `confidence`, `duration_seconds`, `provider_id`, and `is_mock`.
- It does **not** invoke `QueryUnderstandingService`, `LegalKnowledgeGraph`, or `VectorStore`.
- This ensures the legal researcher has complete oversight to correct phonetic misinterpretations (e.g., distinguishing *Bacopa monnieri* from *Centella asiatica* or *Section 3(p)* from *Section 3(d)*) prior to legal retrieval and synthesis.

---

## 8. Completion Sign-Off

All Task 7.4.1 deliverables are complete, verified by 25/25 speech foundation unit tests and 30/30 API security regression tests with zero failures. External Bhashini cloud calls remain disabled (`SPEECH_EXTERNAL_ENABLED=False`) pending Task 7.4.2 authorization.
