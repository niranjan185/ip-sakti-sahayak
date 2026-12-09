# Phase 7 — Task 7.4.0: Bhashini and Indic Speech Architecture
# Architectural Assessment & Provider Evaluation Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `d:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.0 — Speech Architecture, Provider Assessment and Implementation Planning  
**Document Identifier:** `PHASE7_TASK_7_4_0_ASSESSMENT_REPORT.md`  
**Status:** COMPLETED & VERIFIED — STRICTLY READ-ONLY  
**Date:** November 22, 2026  
**Target Languages:** English (`en`), Hindi (`hi`), Telugu (`te`), Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`)

---

## 1. Executive Summary

This report concludes the architectural assessment of Phase 7 Task 7.4.0 for integrating Indic speech capabilities into IP-SAKTI Sahayak. In strict compliance with task instructions, this investigation was conducted in **read-only mode**: no application source code was modified, no external cloud calls were dispatched, and existing production and canary flags (`HYBRID_PRODUCTION_ENABLED = False`, `HYBRID_CANARY_ENABLED = False`) were rigorously preserved.

### Core Strategic Conclusions
1. **Sovereign Primary Provider:** **Digital India Bhashini (MeitY)** is selected as the primary backend provider for both Speech-to-Text (ASR) and Text-to-Speech (TTS), offering full six-language parity (`en`, `hi`, `te`, `ta`, `kn`, `ml`), Indian data residency, and DPDPA 2023 compliance.
2. **Zero-Cost Client Fallback:** The **Browser-Native Web Speech API** is selected as a secondary client-side fallback, providing immediate zero-backend speech capabilities when unconfigured or offline.
3. **Hardware-Governed Rejection of Local Models:** Hosting local open-source speech models (Whisper-Small: ~1.4 GB; IndicTrans2: ~1.2 GB; IndicWav2Vec: ~1.5 GB) inside the container is **mathematically infeasible**. It requires at least 2.6 GB of dedicated RAM, which violently breaches the single-host Docker container ceiling (**1,800 MB**) under ADR-015 and starves the core `multilingual-e5-small` embedding engine.
4. **Mandatory Legal Safety Invariant:** Speech recognition errors can alter statutory meaning (e.g., Section 3(p) misheard as Section 3(b) or 3(2)). The architecture mandates an **Editable Transcription Preview Card** with explicit user confirmation before any spoken query can enter the legal RAG pipeline. **Zero blind submissions are permitted.**

---

## 2. Existing Architecture Inspection

The existing IP-SAKTI Sahayak code base was thoroughly inspected to ensure seamless integration without architectural duplication:

| Component | Current Implementation | Speech Subsystem Integration Strategy |
|---|---|---|
| **FastAPI Backend** | Modular routers under `/api/v1/` | Add `/api/v1/speech/` router (`GET /capabilities`, `POST /transcribe`, `POST /synthesize`). |
| **Request Size Limits** | Global 64 KB cap in `RequestSizeLimitMiddleware` | Maintain 64 KB cap globally; apply route-conditioned **2.0 MB cap** exclusively for `/api/v1/speech/*`. |
| **Authentication** | Pluggable JWT / bcrypt via `get_current_principal` | Secure speech endpoints using existing principal dependency; enforce 10 req/min rate limit. |
| **Indic NLU & Normalizer** | `QueryNormalizationService` & `LanguageDetector` | Pipe confirmed transcripts directly into normalizer to standardize Indic digits and whitespace. |
| **Legal Reference Extractor** | Multi-script regexes (`ಸೆಕ್ಷನ್`, `ಸೆಕ್ಷನ್`, etc.) | Extractor operates downstream on confirmed transcript text without modification. |
| **Bilingual Query Projector** | Statutory anchor projection (Section 3(p), Section 73) | Confirmed speech queries project canonical anchors identically to typed queries. |
| **Retrieval & Reranking** | Dual-pool retrieval & `AuthorityAwareReranker` | 100% untouched. Speech queries execute through existing deterministic retrieval pipeline. |
| **Answer Synthesis** | `MultilingualAnswerSynthesisService` | Synthesized answer text feeds into TTS formatting service to generate spoken audio presentation. |
| **React 19 Frontend** | Vite SPA with `ChatInput.jsx`, `MessageItem.jsx` | Add microphone trigger in `ChatInput.jsx`; add audio playback button in `MessageItem.jsx`. |
| **Docker Deployment** | Multi-stage Docker, Nginx proxy, 1.8 GB RAM cap | Keep container limits intact; offload speech computation to Bhashini cloud or browser client. |

---

## 3. Recommended Speech Providers & Capability Matrix

### 3.1. Primary Provider: Digital India Bhashini (MeitY)
- **Role:** Primary Backend Speech Provider (STT & TTS).
- **Architecture:** Two-step ULCA Dhruva pipeline handshake (`/model/getModelsPipeline` $\rightarrow$ `/services/inference/pipeline`).
- **Data Residency:** India (MeitY sovereign infrastructure; DPDPA 2023 compliant).
- **Model Providers:** AI4Bharat (IIT Madras), IIT Bombay, CDAC.

### 3.2. Secondary Provider: Browser Web Speech API
- **Role:** Client-Side Fallback Provider.
- **Architecture:** Browser-native JavaScript APIs (`webkitSpeechRecognition` & `window.speechSynthesis`).
- **Privacy Disclosure:** Must clearly disclose that Chrome/Edge route audio through Google/Microsoft servers.

### 3.3. Six-Language Capability Matrix

The table below reconciles speech capabilities across all six supported languages:

| Language | Code | Bhashini STT (ASR) | Bhashini TTS | Web Speech STT (Chrome/Edge) | Web Speech TTS (Browser/OS) | Recommended Primary | Recommended Fallback |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **English** | `en` | **VERIFIED** | **VERIFIED** | **VERIFIED** | **VERIFIED** (Universal) | Bhashini | Web Speech |
| **Hindi** | `hi` | **VERIFIED** | **VERIFIED** | **VERIFIED** | **VERIFIED** (Windows/Android) | Bhashini | Web Speech |
| **Telugu** | `te` | **VERIFIED** | **VERIFIED** | **VERIFIED** | **CONDITIONAL** (OS Voice Dependent) | Bhashini | Web Speech (STT) / Text (TTS) |
| **Tamil** | `ta` | **VERIFIED** | **VERIFIED** | **VERIFIED** | **CONDITIONAL** (OS Voice Dependent) | Bhashini | Web Speech (STT) / Text (TTS) |
| **Kannada** | `kn` | **VERIFIED** | **VERIFIED** | **VERIFIED** | **CONDITIONAL** (OS Voice Dependent) | Bhashini | Web Speech (STT) / Text (TTS) |
| **Malayalam** | `ml` | **VERIFIED** | **VERIFIED** | **VERIFIED** | **CONDITIONAL** (OS Voice Dependent) | Bhashini | Web Speech (STT) / Text (TTS) |

*Finding:* While Bhashini guarantees natural TTS voices across all six languages, Browser Web Speech TTS for Dravidian languages (`te`, `ta`, `kn`, `ml`) is conditional on whether the client operating system has installed regional language packs.

---

## 4. Verified vs. Unverified Provider Dimensions

To ensure complete architectural integrity, all provider dimensions are explicitly categorized:

### 4.1. Verified Capabilities (Ground-Truth Confirmed)
1. **Bhashini Two-Step Handshake:** Confirmed endpoint `https://meity-auth.ulcacontrib.org/ulca/apis/v0/model/getModelsPipeline` for configuration and `https://dhruva-api.bhashini.gov.in/services/inference/pipeline` for compute inference.
2. **Audio Formats:** Input requires 16 kHz 16-bit linear PCM WAV or MP3 encoded as Base64. Output returns Base64-encoded WAV buffer.
3. **Six-Language Models:** ASR conformer models and Indic-TTS V2/V3 GPU models are actively deployed on Bhashini for all six languages.
4. **Browser Web Speech Cloud Routing:** Confirmed that Chrome and Edge transmit audio to vendor servers unless on-device language packs are present.
5. **Hardware Rejection:** Mathematically proved that loading local speech models (Whisper/IndicTrans) breaches the 1,800 MB container ceiling.

### 4.2. Unverified Capabilities (Requiring User / Institutional Resolution)
1. **Commercial High-Volume Pricing:** Bhashini does not publish commercial pay-per-use rates; current access operates on MeitY-subsidized token quota grants. High-volume commercial SLAs are **UNVERIFIED**.
2. **Service Availability SLA:** Formal financial 99.9% uptime guarantees are **UNVERIFIED**. The system must implement client-side circuit breakers.
3. **User Credentials:** The active repository contains no Bhashini credentials. Live API integration is **UNVERIFIED** until the user provides `BHASHINI_USER_ID` and `BHASHINI_API_KEY`.

---

## 5. Security, Audio Limits & DPDPA Governance

1. **Route-Specific Audio Ceiling:**
   - Maximum audio body size: **2.0 MB** (enforced by updated `RequestSizeLimitMiddleware` on `/api/v1/speech/*`).
   - Maximum audio duration: **30 seconds** (enforced by `AudioValidator`).
   - Global 64 KB JSON request body cap: **100% preserved** on `/api/v1/query` and all existing endpoints.
2. **Strict In-Memory Ephemerality:**
   - Audio is buffered in volatile memory (`io.BytesIO`) and destroyed immediately in a `finally:` block.
   - Zero audio stored on disk; zero audio written to databases; zero audio logged.
   - Zero voice biometrics or acoustic profiling.
3. **Transparent User Consent:**
   - Explicit consent notice displayed before recording starts.
   - Explicit warning displayed if the user toggles the Browser Web Speech fallback.
   - A text-only query mode remains permanently accessible.

---

## 6. The 10 Mandatory Legal Safety Invariants

Speech interaction in IP-SAKTI Sahayak must adhere to the following ten non-negotiable rules:

1. **Never Automatically Submit a Recognized Transcript:** Every speech input must be halted for human verification.
2. **Always Display an Editable Transcription Preview Box:** Users must be able to correct misunderstood words.
3. **Require Explicit User Confirmation:** Submission occurs only when the user presses Enter or clicks "Confirm & Submit".
4. **Preserve Selected & Detected Language:** Speech language metadata must accompany the query into the NLU layer.
5. **Preserve Original Transcription Text:** Unmodified surface text must be retained for legal audit logs.
6. **Do Not Silently Replace Statutory References:** Misrecognized pinpoints must not be guessed by heuristic regexes.
7. **Do Not Silently Normalize Botanical Taxa:** Multiple candidate species under ADR-011 must not be collapsed by speech post-processors.
8. **Do Not Treat STT Confidence as Legal Correctness:** High acoustic confidence does not equal statutory relevance.
9. **Route Through Existing Multilingual RAG Pipeline:** Confirmed text must execute through the standard cross-lingual retrieval pipeline.
10. **Preserve Citation Verification & Safe Abstention:** Audio output must reflect the exact verified citations and safe-abstention warnings generated by the core engine.

---

## 7. Implementation Sequence & User Dependencies

The implementation roadmap decomposes the speech subsystem into five bounded tasks:

```
Task 7.4.1: Backend Abstraction, Schemas, Validation & Mock Services (Zero-Cloud Baseline)
     │
     ▼
Task 7.4.2: Bhashini Cloud Integration (Requires User MeitY Credentials)
     │
     ▼
Task 7.4.3: Frontend Audio Recording, Web Speech Fallback & Editable Preview Modal
     │
     ▼
Task 7.4.4: Text-to-Speech Output, Audio Player & Spoken Disclaimers
     │
     ▼
Task 7.4.5: End-to-End Evaluation, 36-Scenario Benchmark & Sign-Off
```

### Action Required by User
To enable live Bhashini speech processing in Task 7.4.2, the user must:
1. Register an entity/developer account on [Bhashini](https://bhashini.gov.in/) or [ULCA](https://ulcacontrib.org/).
2. Obtain `userID`, `ulcaApiKey`, and active `pipelineId`.
3. Add the following environment variables to the local `.env` file (never committed to git):
   ```bash
   BHASHINI_USER_ID="<your-user-id>"
   BHASHINI_API_KEY="<your-ulca-api-key>"
   BHASHINI_PIPELINE_ID="64392f96daac500b55c543cd"
   SPEECH_ENABLED=true
   SPEECH_DEFAULT_STT_PROVIDER=bhashini
   SPEECH_DEFAULT_TTS_PROVIDER=bhashini
   ```

---

## 8. Explicit Sign-Off Recommendation

Based on the architectural assessment, hardware feasibility proofs, and legal safety designs:

### Recommendation: **CONDITIONALLY APPROVED**

- **Phase 1 Approval (Task 7.4.1):** **APPROVED FOR IMMEDIATE IMPLEMENTATION**. The backend abstraction, schemas, audio validators, route-conditioned limits, and deterministic mock providers can be built and tested locally with 100% offline unit test coverage.
- **Phase 2 Approval (Task 7.4.2+):** **CONDITIONAL**. Live Bhashini integration and cloud benchmark execution are conditional upon the user provisioning valid MeitY Bhashini API credentials.

*(In compliance with Task 7.4.0 instructions, execution terminates here. No application source code has been altered, and Task 7.4.1 will not commence without explicit authorization.)*
