# Phase 7 — Task 7.4.2: Bhashini Cloud Provider Integration Implementation Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.2 — Bhashini Cloud Provider Integration  
**Status:** Completed & Verified  
**Author:** AI Systems Architect & Multilingual NLP Engineer  
**Date:** 2026-11-22  

---

## 1. Executive Summary

Phase 7 Task 7.4.2 delivers the production-grade integration of the **Digital India Bhashini (MeitY / NLTM) ULCA & Dhruva cloud services** into IP-SAKTI Sahayak's modular speech subsystem. 

Building directly upon the foundational provider interfaces established in Task 7.4.1, this implementation introduces dynamic pipeline discovery, asynchronous inference capability, SSRF-hardened endpoint routing, independent STT/TTS circuit breakers with bounded exponential retries, deep container validation, and strict ephemeral in-memory privacy controls across all six scheduled Indic languages:
- **English (`en`)**
- **Hindi (`hi`)**
- **Telugu (`te`)**
- **Tamil (`ta`)**
- **Kannada (`kn`)**
- **Malayalam (`ml`)**

The existing deterministic offline mock provider remains completely intact and serves as the development, CI/CD, and offline fallback. Crucially, the core legal safety invariant is preserved: **transcription outputs are returned exclusively to the client for human inspection and editing, with guaranteed zero automatic submission to the legal retrieval or query orchestrator.**

---

## 2. Architectural Blueprint

The Bhashini integration is organized as a dedicated provider package under `backend/app/services/speech/providers/bhashini/`:

```
backend/app/services/speech/
├── base.py                            # SpeechToTextProvider & TextToSpeechProvider protocols
├── schemas.py                         # AudioPayload, TranscriptionResponse, SynthesisResponse
├── registry.py                        # SpeechProviderRegistry (mock + bhashini registration)
├── capabilities.py                    # SpeechCapabilityService (dynamic readiness reconciliation)
├── audio_validator.py                 # Deep container verification, sample rate, codec checks
├── service.py                         # SpeechService orchestrator (in-memory lifecycle guard)
├── mock_provider.py                   # Offline deterministic double
└── providers/
    └── bhashini/
        ├── ssrf_validator.py          # Strict HTTPS, host allowlist, loopback/private IP barrier
        ├── client.py                  # Bounded async HTTPX client with credential masking & limits
        ├── circuit_breaker.py         # Independent STT/TTS circuit breakers (CLOSED, OPEN, HALF_OPEN)
        ├── retry_policy.py            # Bounded exponential backoff with jitter and Retry-After
        ├── pipeline_resolver.py       # Language-to-Pipeline ID mapping & fallback resolver
        ├── config_client.py           # Dynamic ULCA getModelsPipeline discovery with bounded TTL cache
        ├── response_parser.py         # Dhruva ASR/TTS response parser (genuine confidence, no fabrication)
        ├── inference_client.py        # Dhruva compute dispatcher with bounded async polling
        └── provider.py                # BhashiniSpeechToTextProvider & BhashiniTextToSpeechProvider
```

---

## 3. Subsystem Components & Responsibilities

| Component | File Path | Core Architectural Responsibility |
|---|---|---|
| `BhashiniSSRFValidator` | `ssrf_validator.py` | Enforces HTTPS-only scheme, port 443 constraint, approved host allowlist (`meity-auth.ulcacontrib.org`, `dhruva-api.bhashini.gov.in`, `bhashini.gov.in`, `ulcacontrib.org`), and blocks loopback (127.0.0.1, localhost) and private IP ranges (10.x, 172.16.x, 192.168.x, 169.254.x). |
| `BhashiniHttpClient` | `client.py` | Asynchronous connection-pooled `httpx.AsyncClient` with TLS certificate validation, size bounds (15 MB), connection/read timeouts, and automatic credential masking in debug logs. |
| `BhashiniCircuitBreaker` | `circuit_breaker.py` | State machine (`CLOSED`, `OPEN`, `HALF_OPEN`) with configurable failure threshold (default 5) and reset timeout (default 30s). STT and TTS circuits operate completely independently. |
| `BhashiniRetryPolicy` | `retry_policy.py` | Executes transient network failure retries (default max 1) with jittered exponential backoff and `Retry-After` adherence. Never retries fatal errors (400, 401, 403, 422). |
| `BhashiniPipelineResolver` | `pipeline_resolver.py` | Resolves per-language pipeline IDs from `BHASHINI_STT_PIPELINES` and `BHASHINI_TTS_PIPELINES` with fallback to `BHASHINI_PIPELINE_ID`. Validates target language is in the 6 Indic language set. |
| `BhashiniConfigClient` | `config_client.py` | Discovers dynamic inference endpoints, auth headers, and model service IDs via `getModelsPipeline`. Employs bounded in-memory cache with 3600s TTL. Never caches secret keys to disk. |
| `BhashiniResponseParser` | `response_parser.py` | Extracts recognized transcript from `pipelineResponse[0].output[0].source`; extracts genuine confidence without fabrication (returns `None` if omitted); decodes and validates synthesized Base64 WAV/MP3 payloads. |
| `BhashiniInferenceClient` | `inference_client.py` | Dispatches compute inference payloads to Dhruva gateways. Features bounded polling loop with operation deadline (default 30s) for asynchronous pipeline configurations. |
| `BhashiniSpeechToTextProvider` | `provider.py` | Implements `SpeechToTextProvider`. Provider ID `"bhashini"`, `is_mock = False`. Enforces immediate in-memory audio cleanup (`del`, `gc.collect()`). |
| `BhashiniTextToSpeechProvider` | `provider.py` | Implements `TextToSpeechProvider`. Provider ID `"bhashini"`, `is_mock = False`. Synthesizes text to validated audio buffer. |
| `SpeechProviderRegistry` | `registry.py` | Pre-registers both `mock` and `bhashini` providers for STT and TTS. Enables independent runtime selection (`set_active_stt_provider`, `set_active_tts_provider`). |
| `AudioValidator` | `audio_validator.py` | Upgraded with deep container verification: sample rate (8kHz to 48kHz), mono/stereo channels, PCM format validation, truncated chunk detection, and duration computation. |

---

## 4. Two-Step Dhruva ULCA Workflow

```
[Client / Audio Upload]
           │
           ▼
[AudioValidator & RequestSizeLimitMiddleware (10 MB limit)]
           │
           ▼
[SpeechService.transcribe / synthesize]
           │
           ▼
[BhashiniPipelineResolver: Resolve pipelineId for Language]
           │
           ▼
[BhashiniConfigClient] ── (Cache Miss) ──► POST https://meity-auth.ulcacontrib.org/.../getModelsPipeline
           │                                 Headers: userID, ulcaApiKey
           │                                 Body: pipelineTasks: [{taskType, config: {language}}]
           ▼
[BhashiniSSRFValidator: Validate callbackUrl against Allowlist & Private IP blocks]
           │
           ▼
[BhashiniCircuitBreaker: Check STT/TTS circuit state (can_execute?)]
           │
           ▼
[BhashiniInferenceClient] ───────────────► POST https://dhruva-api.bhashini.gov.in/.../pipeline
           │                                 Headers: inferenceApiKey.name: inferenceApiKey.value
           │                                 Body: inputData: {audio: [{audioContent: base64}]}
           ▼
[BhashiniResponseParser: Extract transcript & genuine confidence]
           │
           ▼
[SpeechService: Explicit Memory Cleanup (del audio_bytes; gc.collect())]
           │
           ▼
[Return TranscriptionResponse to Frontend Client for User Review]
  (Zero automated dispatch to legal query pipeline)
```

---

## 5. Configuration & Safe Defaults

Added settings to [backend/app/core/config.py](file:///d:/projects/ip-sakti-sahayak/backend/app/core/config.py) and [.env.example](file:///d:/projects/ip-sakti-sahayak/.env.example):

```env
# Master toggles (Preserved safe defaults)
SPEECH_ENABLED=False
SPEECH_PROVIDER=mock
SPEECH_EXTERNAL_ENABLED=False
SPEECH_MAX_UPLOAD_MB=10
SPEECH_MAX_DURATION_SECONDS=60

# Bhashini ULCA / Dhruva Cloud Configuration
BHASHINI_USER_ID=
BHASHINI_ULCA_API_KEY=
BHASHINI_PIPELINE_ID=
BHASHINI_STT_PIPELINES={}
BHASHINI_TTS_PIPELINES={}
BHASHINI_CONFIG_URL=https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline
BHASHINI_ALLOWED_HOSTS=meity-auth.ulcacontrib.org,dhruva-api.bhashini.gov.in,bhashini.gov.in,ulcacontrib.org
BHASHINI_CONNECT_TIMEOUT_SECONDS=5.0
BHASHINI_READ_TIMEOUT_SECONDS=20.0
BHASHINI_TOTAL_TIMEOUT_SECONDS=30.0
BHASHINI_MAX_RETRIES=1
BHASHINI_CIRCUIT_FAILURE_THRESHOLD=5
BHASHINI_CIRCUIT_RESET_SECONDS=30.0
```

### Safety Guarantees When Credentials Are Missing:
1. Application startup succeeds unconditionally.
2. The mock provider remains available as default.
3. Bhashini reports `bhashini_configured = False` through `GET /api/v1/speech/capabilities`.
4. Outbound HTTP requests are blocked before network socket creation if credentials are missing or `SPEECH_EXTERNAL_ENABLED=False`.
5. Secrets are never printed in logs, exception strings, or API responses.

---

## 6. Privacy & In-Memory Ephemerality (DPDPA 2023)

In compliance with India's Digital Personal Data Protection Act (DPDPA) 2023:
1. **Zero Disk Storage:** Audio payloads are processed strictly in volatile RAM (`io.BytesIO`). No temporary files are written to `/tmp`, Windows temporary paths, or application directories.
2. **Deterministic Cleanup:** `SpeechService.transcribe()` and `BhashiniSpeechToTextProvider.transcribe()` invoke explicit `del audio_bytes` and `gc.collect()` within mandatory `finally:` blocks.
3. **No Audio or Transcript Logging:** Audio bytes, Base64 strings, and raw transcripts are omitted from application logs.
4. **Server-Side Credential Isolation:** Bhashini API keys and Dhruva inference tokens are kept strictly server-side and never returned in `GET /api/v1/speech/capabilities` or error responses.

---

## 7. Status & Sign-Off

All components for Task 7.4.2 are implemented, unit tested, and verified with mocked HTTP responses across 40 new test cases and 104 existing regression test cases. Live integration verification is documented in `PHASE7_TASK_7_4_2_LIVE_INTEGRATION_REPORT.md` as `NOT VERIFIED — credentials unavailable` pending provisioning of user Bhashini credentials.
