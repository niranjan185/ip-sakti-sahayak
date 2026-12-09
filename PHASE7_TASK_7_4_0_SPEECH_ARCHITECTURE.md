# Phase 7 — Task 7.4.0: Bhashini and Indic Speech Architecture
# Speech Architecture & System Design

**Project:** IP-SAKTI Sahayak  
**Repository:** `d:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.0 — Speech Architecture, Provider Assessment and Implementation Planning  
**Document Identifier:** `PHASE7_TASK_7_4_0_SPEECH_ARCHITECTURE.md`  
**Status:** ARCHITECTURAL SPECIFICATION — STRICTLY READ-ONLY  
**Date:** November 22, 2026  
**Target Languages:** English (`en`), Hindi (`hi`), Telugu (`te`), Tamil (`ta`), Kannada (`kn`), Malayalam (`ml`)

---

## 1. Architectural Vision & Scope

The objective of the speech subsystem in IP-SAKTI Sahayak is to provide **voice accessibility** for traditional Ayurvedic practitioners (*Vaidyas*), researchers, grassroots innovators, and community knowledge holders across six scheduled languages without sacrificing statutory accuracy, citation grounding, or data sovereignty.

### Core Architectural Principles
1. **Accessibility Presentation Layer Only:** Speech input (Speech-to-Text / STT) and speech output (Text-to-Speech / TTS) serve strictly as accessibility adapters. The written legal analysis, verified statutory citations, and provenance records remain the sole authoritative legal conclusions.
2. **Mandatory Human-in-the-Loop Transcription Preview:** Recognized speech is **never automatically submitted** to the legal retrieval or synthesis pipeline. The system populates an editable interface and mandates explicit user confirmation before initiating legal research.
3. **Provider Independence & Pluggability:** The backend defines abstract, provider-agnostic interfaces. Neither the FastAPI domain logic nor the React frontend is coupled to specific cloud providers or proprietary APIs.
4. **Dual-Provider Tiering:** 
   - **Primary Backend Provider:** Digital India Bhashini (National Language Translation Mission under MeitY / Government of India) providing sovereign, domestic Indic ASR and TTS.
   - **Client Fallback Provider:** Browser-native Web Speech API (`SpeechRecognition` and `SpeechSynthesis`) providing zero-cost, zero-server-overhead fallback when configured or when offline.
   - **Local Mock Provider:** Deterministic mock provider for automated testing and CI/CD without external network or daemon requirements.
5. **Strict ADR-015 Resource Envelope:** The system strictly rejects loading heavy local neural speech models (such as Whisper-Small or IndicTrans2) into the single-host container, preserving the **1,800 MB container RAM ceiling** and the existing PyTorch `multilingual-e5-small` baseline.

---

## 2. Existing Architecture Inspection & Integration Points

The existing IP-SAKTI Sahayak application features a mature, production-hardened multilingual retrieval and synthesis pipeline. The speech subsystem integrates cleanly into these existing layers without duplicating logic or modifying core retrieval invariants:

```
[User Speech Input] 
        │
        ▼
[Audio Capture: React MediaRecorder / Web Speech]
        │
        ├── (Mode A: Backend Bhashini) ──► POST /api/v1/speech/transcribe ──► [Bhashini ASR Pipeline]
        │                                                                            │
        └── (Mode B: Browser Web Speech) ──► Local SpeechRecognition ────────────────┘
                                                                                     │
                                                                                     ▼
                                                                     [Editable Transcription Box]
                                                                     [User Reviews & Confirms]
                                                                                     │
                                                                                     ▼
                                                                      POST /api/v1/query (Existing)
                                                                                     │
                                                  ┌──────────────────────────────────┴──────────────────────────────────┐
                                                  ▼                                                                     ▼
                                       [Multilingual NLU]                                                    [Legal Reference Extractor]
                                                  │                                                                     │
                                                  └──────────────────────────────────┬──────────────────────────────────┘
                                                                                     ▼
                                                                        [Bilingual Query Projector]
                                                                                     │
                                                                                     ▼
                                                                          [Cross-Lingual Retriever]
                                                                                     │
                                                                                     ▼
                                                                       [Comparative Evidence Selector]
                                                                                     │
                                                                                     ▼
                                                                        [Multilingual Synthesizer]
                                                                                     │
                                                                                     ▼
                                                                     [Claim Verifier & Preserver]
                                                                                     │
                                                                                     ▼
                                                                      [Authoritative Written Answer]
                                                                                     │
                                                  ┌──────────────────────────────────┴──────────────────────────────────┐
                                                  ▼                                                                     ▼
                                        [Visual Answer Card]                                                [Spoken Audio Playback]
                                       (Citations, Badges, Tables)                                           (Accessibility Summary)
                                                                                                                        │
                                                                            POST /api/v1/speech/synthesize ◄────────────┤ (Backend Bhashini TTS)
                                                                            window.speechSynthesis ◄────────────────────┘ (Browser Fallback)
```

### Exact Integration Boundaries
1. **NLU & Query Processing:** The confirmed transcript is passed directly to the existing `POST /api/v1/query` endpoint. It enters `MultilingualNLUService`, `LanguageDetectionService`, `QueryNormalizationService`, and `BilingualQueryProjector` exactly like a typed text query.
2. **Language Code Alignment:** The speech subsystem strictly adheres to the established `LanguageCode` enum (`en`, `hi`, `te`, `ta`, `kn`, `ml`, `unknown`). Bhashini language tags (`en`, `hi`, `te`, `ta`, `kn`, `ml`) and BCP 47 browser tags (`en-IN`, `hi-IN`, `te-IN`, `ta-IN`, `kn-IN`, `ml-IN`) are mapped bi-directionally through a centralized adapter.
3. **Security Middleware Alignment:** Speech endpoints are hosted under `/api/v1/speech/*`. The global 64 KB JSON body limit in `RequestSizeLimitMiddleware` is preserved for all existing routes, while `/api/v1/speech/transcribe` enforces its own route-specific 2.0 MB audio payload ceiling.
4. **Authentication & Multi-Tenancy:** Speech endpoints leverage the existing `get_current_principal` dependency, enforcing per-user rate limits and workflow ownership.

---

## 3. Backend Provider Abstraction Layer

The backend defines a clean, modular object-oriented architecture in `backend/app/services/speech/`:

```
backend/app/
├── schemas/
│   └── speech.py                      # Pydantic schemas for requests, responses, and capabilities
└── services/
    └── speech/
        ├── __init__.py                # Exported service interfaces
        ├── base.py                    # SpeechToTextProvider & TextToSpeechProvider protocols
        ├── registry.py                # SpeechProviderRegistry (dynamic provider registration)
        ├── capabilities.py            # SpeechCapabilityService (per-language declaration)
        ├── validator.py               # AudioValidator & SpeechRequestValidator
        ├── bhashini/
        │   ├── __init__.py
        │   ├── client.py              # BhashiniDhruvaClient (two-step handshake)
        │   ├── stt_provider.py        # BhashiniSTTProvider
        │   └── tts_provider.py        # BhashiniTTSProvider
        └── mock/
            ├── __init__.py
            └── mock_provider.py       # Deterministic MockSpeechProvider (CI/CD)
```

### 3.1. Core Service Protocols (`backend/app/services/speech/base.py`)

```python
from abc import ABC, abstractmethod
from typing import Optional
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.speech import (
    AudioPayload,
    SpeechCapabilityDeclaration,
    SynthesisRequest,
    SynthesisResult,
    TranscriptionRequest,
    TranscriptionResult,
)


class SpeechToTextProvider(ABC):
    """Abstract interface for Speech-to-Text (ASR) providers."""

    @property
    @abstractmethod
    def provider_id(self) -> str:
        """Unique identifier of the provider (e.g., 'bhashini', 'mock')."""
        pass

    @abstractmethod
    async def get_capabilities(self) -> SpeechCapabilityDeclaration:
        """Return supported languages, audio formats, and features for STT."""
        pass

    @abstractmethod
    async def transcribe(
        self,
        request: TranscriptionRequest,
    ) -> TranscriptionResult:
        """Transcribe speech audio into normalized text in the target language."""
        pass


class TextToSpeechProvider(ABC):
    """Abstract interface for Text-to-Speech (TTS) providers."""

    @property
    @abstractmethod
    def provider_id(self) -> str:
        """Unique identifier of the provider (e.g., 'bhashini', 'mock')."""
        pass

    @abstractmethod
    async def get_capabilities(self) -> SpeechCapabilityDeclaration:
        """Return supported languages, voice genders, and sample rates for TTS."""
        pass

    @abstractmethod
    async def synthesize(
        self,
        request: SynthesisRequest,
    ) -> SynthesisResult:
        """Synthesize written text into spoken audio buffer."""
        pass
```

---

### 3.2. Data Contracts & Pydantic Schemas (`backend/app/schemas/speech.py`)

```python
from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field
from backend.app.schemas.multilingual import LanguageCode


class AudioContainerFormat(str, Enum):
    WAV = "audio/wav"
    WEBM = "audio/webm"
    OGG = "audio/ogg"
    MP3 = "audio/mpeg"
    M4A = "audio/mp4"


class VoiceGender(str, Enum):
    FEMALE = "female"
    MALE = "male"


class SpeechProviderType(str, Enum):
    BHASHINI = "bhashini"
    BROWSER = "browser"
    MOCK = "mock"


class AudioPayload(BaseModel):
    """Container for incoming or outgoing audio data."""
    audio_base64: str = Field(..., description="Base64-encoded audio bytes")
    mime_type: AudioContainerFormat = Field(default=AudioContainerFormat.WAV)
    sampling_rate: int = Field(default=16000, description="Sampling rate in Hz")
    channels: int = Field(default=1, ge=1, le=2, description="Channel count (1=mono, 2=stereo)")
    duration_seconds: Optional[float] = Field(None, ge=0.0, le=60.0)


class TranscriptionRequest(BaseModel):
    """Request payload for audio transcription."""
    audio: AudioPayload
    language: LanguageCode = Field(default=LanguageCode.ENGLISH)
    enable_punctuation: bool = Field(default=True)
    legal_domain_bias: bool = Field(default=True, description="Enable legal terminology biasing")


class TranscriptionResult(BaseModel):
    """Result of speech-to-text processing."""
    transcript: str = Field(..., description="Recognized text transcript")
    language: LanguageCode = Field(..., description="Language of recognized speech")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    provider_id: str
    duration_seconds: float
    is_provisional: bool = Field(default=False, description="True for streaming interim results")


class SynthesisRequest(BaseModel):
    """Request payload for text-to-speech synthesis."""
    text: str = Field(..., max_length=2000, description="Text to synthesize into speech")
    language: LanguageCode = Field(..., description="Target spoken language")
    voice_gender: VoiceGender = Field(default=VoiceGender.FEMALE)
    speed_factor: float = Field(default=1.0, ge=0.5, le=2.0)
    include_disclaimer: bool = Field(default=True, description="Prefix with spoken legal disclaimer")


class SynthesisResult(BaseModel):
    """Result of text-to-speech processing."""
    audio: AudioPayload
    provider_id: str
    character_count: int
    duration_seconds: float


class LanguageSpeechCapability(BaseModel):
    """Granular per-language speech support declaration."""
    language: LanguageCode
    language_name: str
    stt_supported: bool
    stt_models: List[str]
    tts_supported: bool
    tts_voices: List[VoiceGender]
    streaming_supported: bool


class SpeechCapabilityDeclaration(BaseModel):
    """System-wide capability status returned to frontend."""
    active_stt_provider: SpeechProviderType
    active_tts_provider: SpeechProviderType
    languages: Dict[str, LanguageSpeechCapability]
    max_audio_duration_seconds: int = 30
    max_audio_size_bytes: int = 2097152  # 2.0 MB
    client_fallback_available: bool = True
```

---

### 3.3. Speech Provider Registry & Selection (`backend/app/services/speech/registry.py`)

The `SpeechProviderRegistry` manages provider lifecycle and enables **independent provider selection** for STT and TTS:

```python
class SpeechProviderRegistry:
    """Thread-safe registry managing STT and TTS providers."""

    def __init__(self):
        self._stt_providers: Dict[str, SpeechToTextProvider] = {}
        self._tts_providers: Dict[str, TextToSpeechProvider] = {}
        self._active_stt_id: str = "mock"
        self._active_tts_id: str = "mock"

    def register_stt_provider(self, provider: SpeechToTextProvider) -> None:
        self._stt_providers[provider.provider_id] = provider

    def register_tts_provider(self, provider: TextToSpeechProvider) -> None:
        self._tts_providers[provider.provider_id] = provider

    def set_active_stt_provider(self, provider_id: str) -> None:
        if provider_id not in self._stt_providers:
            raise ValueError(f"STT provider '{provider_id}' is not registered.")
        self._active_stt_id = provider_id

    def set_active_tts_provider(self, provider_id: str) -> None:
        if provider_id not in self._tts_providers:
            raise ValueError(f"TTS provider '{provider_id}' is not registered.")
        self._active_tts_id = provider_id

    def get_stt_provider(self) -> SpeechToTextProvider:
        return self._stt_providers[self._active_stt_id]

    def get_tts_provider(self) -> TextToSpeechProvider:
        return self._tts_providers[self._active_tts_id]
```

This ensures that if Bhashini is selected for STT, but browser Web Speech is preferred for TTS, or if Bhashini supports STT for Kannada but TTS is temporarily unavailable, the registry handles this discrepancy without system failure.

---

## 4. API Endpoints Specification

The backend surfaces three dedicated endpoints under `/api/v1/speech/`:

### 4.1. `GET /api/v1/speech/capabilities`
- **Purpose:** Inform the frontend of available speech features, active providers, and per-language capabilities before recording.
- **Auth:** Optional / Public probe.
- **Response:** `SpeechCapabilityDeclaration`.
- **Latency Target:** < 10 ms (cached in-memory).

### 4.2. `POST /api/v1/speech/transcribe`
- **Purpose:** Transcribe uploaded audio buffer into text.
- **Auth:** Required (`get_current_principal`).
- **Request Body:** Multipart Form-Data or JSON (`TranscriptionRequest`).
  - Size Limit: **2.0 MB** strictly enforced by `AudioValidator`.
  - Duration Cap: **30 seconds** maximum audio length.
- **Rate Limit:** **10 requests / minute per user** (sliding window).
- **Processing Flow:**
  1. Validate content length, MIME type, and audio header.
  2. In-memory conversion / decoding to 16 kHz 16-bit PCM WAV (no persistent disk storage).
  3. Dispatch to active STT provider (e.g., Bhashini Dhruva ASR).
  4. Normalize transcript using `QueryNormalizationService`.
  5. Return `TranscriptionResult` to frontend.
- **Latency SLA:** < 2,500 ms (for 10s audio utterance).

### 4.3. `POST /api/v1/speech/synthesize`
- **Purpose:** Convert verified legal answer text into spoken audio buffer.
- **Auth:** Required (`get_current_principal`).
- **Request Body:** JSON (`SynthesisRequest`).
  - Text Length Cap: **2,000 characters** maximum.
- **Rate Limit:** **10 requests / minute per user**.
- **Processing Flow:**
  1. Sanitize input text: remove markdown formatting, convert table columns to descriptive spoken sentences, expand statutory symbols (`§` $\rightarrow$ "Section").
  2. Prefix with localized legal disclaimer ("This audio is an accessibility presentation...").
  3. Dispatch to active TTS provider.
  4. Return `SynthesisResult` containing Base64-encoded WAV buffer.
- **Latency SLA:** < 3,000 ms.

---

## 5. Frontend Voice UX Architecture

The user interface integrates speech controls smoothly into the existing React 19 chat layout without disrupting text workflows:

```
┌────────────────────────────────────────────────────────────────────────┐
│  💬 Ask IP-SAKTI Sahayak                                               │
├────────────────────────────────────────────────────────────────────────┤
│  [ Language: [ Hindi (हिन्दी) ▼ ] ]  [ Jurisdiction: [ INDIA ▼ ] ]     │
│                                                                        │
│  ┌──────────────────────────────────────────────────────────────────┐  │
│  │ 🎙️ [Editable Transcription Preview]                               │  │
│  │ "क्या पारंपरिक आयुर्वेदिक ज्ञान का पेटेंट कराया जा सकता है?"     │  │
│  │                                                                  │  │
│  │ [ ✏️ Edit Text ]    [ 🔄 Re-record ]    [ 🚀 Confirm & Submit ]   │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│                                                                        │
│  [ Type your inquiry or click microphone...                  ] [ 🎙️ ]   │
└────────────────────────────────────────────────────────────────────────┘
```

### 5.1. UX State Machine
The voice interface operates through eight distinct visual states:
1. `IDLE`: Default state. Microphone button is visible and active.
2. `LISTENING`: Recording active. Pulsing red/amber indicator and duration timer (00:00 - 00:30) displayed.
3. `TRANSCRIBING`: Audio sent to backend or Web Speech processing. Non-blocking spinner displayed.
4. `PREVIEW_READY`: Transcribed text loaded into the **Editable Transcription Preview Card**. Input area remains editable.
5. `CONFIRMED`: User clicks "Confirm & Submit". Query is dispatched to `/api/v1/query`.
6. `PLAYING_AUDIO`: TTS audio streaming or playing via HTML5 Audio element. Pause/resume/stop buttons active.
7. `PERMISSION_DENIED`: Microphone access blocked by browser. Display friendly explanation with text fallback.
8. `PROVIDER_ERROR`: Service unavailable or rate limit reached. Fallback to Web Speech or manual typing offered.

### 5.2. Mandatory UI Safeguards
- **Zero Auto-Submission:** The application **never** submits a query directly from speech recognition. The user must explicitly press Enter or click "Confirm & Submit".
- **Visual Distinction:** Speech-generated queries are visually tagged in the chat message history with a discrete badge (`🎙️ Spoken Inquiry`) to differentiate them from typed inquiries in session logs.

---

## 6. Text-to-Speech Spoken Legal Content Policy

A legal RAG assistant cannot treat text-to-speech as a simple string-to-audio conversion. Spoken legal information has distinct comprehension hazards:
1. **Auditory Loss of Punctuation & Quotes:** Quotation marks around claims and statutory caveats can be missed in audio.
2. **Table Comprehension:** Tabular comparative analyses cannot be understood if read cell-by-cell without context.
3. **Statutory Anchors & Section Numbers:** `Section 3(p)` must be pronounced clearly as *"Section three clause p"*, not *"Section three p"*.
4. **Preservation of Mandatory Disclaimers:** Every synthesized audio track must include a brief, authoritative spoken disclaimer:
   > *"Notice: This audio is an automated accessibility presentation. Official legal guidance requires referring to the authoritative written text and gazette records."*
5. **Handling Latin Binomials:** Latin botanical names (e.g., *Bacopa monnieri*) in Indic text must be pronounced using phonetic approximations that match regional practitioner understanding.

---

## 7. Architecture Decision Summary

| Concern | Architectural Decision | Rationale |
|---|---|---|
| **Local vs Cloud Speech Models** | **Cloud APIs / Browser Web Speech only** | Local Whisper/IndicTrans models require 2.6+ GB RAM, violating the 1,800 MB container ceiling. |
| **Primary Backend Provider** | **Digital India Bhashini (MeitY)** | Sovereign Indian infrastructure, DPDPA 2023 compliance, native Indic language fidelity. |
| **Fallback Provider** | **Browser Web Speech API** | Zero latency, zero server cost, immediate local capability when available. |
| **Legal Submission Safeguard** | **Mandatory Editable Preview** | Eliminates statutory section number phonetic errors (e.g., Section 3(p) vs 3(2)). |
| **Audio Storage** | **Strictly Ephemeral (In-Memory)** | Zero persistent audio files, zero voice biometrics, complete DPDPA compliance. |
| **Request Size Limits** | **Route-specific 2.0 MB cap** | Preserves global 64 KB JSON cap while allowing bounded 30s audio uploads. |
