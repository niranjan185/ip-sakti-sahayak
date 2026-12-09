# IP-SAKTI Sahayak — Bhashini & Speech Interface Evaluation
## Feasibility, Architecture & Resource Assessment for Digital India Bhashini & Open-Source Speech Services

**Project:** IP-SAKTI Sahayak  
**Document Identifier:** PHASE7-EVAL-SPEECH-001  
**Milestone:** Phase 7.0 — Multilingual Indic Architecture Assessment  
**Date:** 2026-11-08  
**Status:** DRAFT / PENDING ARCHITECTURAL APPROVAL  

---

## 1. Executive Summary

To make Ayurvedic intellectual property and regulatory guidance accessible to grassroots healers (*Vaidyas*, traditional practitioners, farmers, and community innovators), **speech input and audio output** are critical capabilities.

This evaluation examines:
1. **Digital India Bhashini** (National Language Translation Mission under MeitY / Government of India).
2. **Open-Source Local Speech & Translation Models** (OpenAI Whisper, AI4Bharat IndicTrans2, IndicWav2Vec, IndicTTS, Piper).
3. **Browser-Native Web Speech APIs** (Client-side speech synthesis and recognition).

### Key Architectural Conclusion:
- **Local Speech Models are Infeasible in an 8 GB RAM / 1.8 GB Container**: Running Whisper (even `small.en` or `small` = 1.0–1.5 GB RAM) and IndicTrans2 (1B params = 4.0+ GB RAM) simultaneously would immediately breach the ADR-015 1.8 GB container cap and cause host memory thrashing.
- **Recommended Strategy**: Implement **provider-independent service abstractions** (`SpeechToTextService`, `TextToSpeechService`, `TranslationService`). In production/cloud environments, connect to **Digital India Bhashini APIs**; in offline or zero-cost development, leverage **Browser-Native Web Speech API** with audio file uploads processed through lightweight cloud endpoints.

---

## 2. Digital India Bhashini Evaluation

### 2.1. Mission & Service Capabilities
Digital India Bhashini (ULCA / MeitY) provides state-of-the-art AI models specifically developed for Indian languages:
- **ASR (Automatic Speech Recognition)**: Speech-to-text in 22 scheduled Indian languages.
- **NMT (Neural Machine Translation)**: Bi-directional translation across Indian language pairs and English.
- **TTS (Text-to-Speech)**: High-fidelity natural voice synthesis in Indian accents and vernacular languages.
- **LID (Language Identification)**: Audio and text language classification.

### 2.2. Language Availability for IP-SAKTI Sahayak Target Languages

| Capability | English (`en`) | Hindi (`hi`) | Telugu (`te`) | Tamil (`ta`) | Kannada (`kn`) | Malayalam (`ml`) |
|---|---|---|---|---|---|---|
| **ASR (Speech-to-Text)** | Yes | Yes | Yes | Yes | Yes | Yes |
| **NMT (to/from English)** | Baseline | High Fidelity | High Fidelity | High Fidelity | High Fidelity | High Fidelity |
| **TTS (Speech Synthesis)** | Yes | Yes (Male/Female) | Yes (Male/Female) | Yes (Male/Female) | Yes (Male/Female) | Yes (Male/Female) |

### 2.3. Bhashini Integration & API Architecture
- **Authentication**: Requires MeitY API credentials:
  - `BHASHINI_USER_ID`: Registered developer / institutional identifier.
  - `BHASHINI_API_KEY`: Secret API access token.
  - `BHASHINI_PIPELINE_ID`: Task-specific pipeline identifier (e.g. ASR + MT + TTS pipeline).
- **Protocol**:
  - Two-stage handshake: First queries `/ulca/apis/v0/model/getModelsPipeline` to retrieve active inference service endpoints and dynamic bearer tokens.
  - Second stage dispatches audio / text to the resolved inference endpoint (e.g. `/ulca/apis/asr/v1/model/compute`).
- **Audio Payload Format**: Base64-encoded audio (16 kHz, 16-bit PCM WAV or MP3).

### 2.4. Critical Trade-Offs & Constraints
1. **Access Restrictions & Onboarding**: Bhashini APIs are gated behind government approval and API key issuance for accredited research institutions, government departments, and registered Indian startups. It is not an instant self-serve public API.
2. **Data Residency & DPDPA 2023**: Because Bhashini servers are hosted in India under MeitY governance, it provides the **highest data sovereignty and legal compliance** for Indian public sector deployments.
3. **Latency**: Round-trip latency for ASR + MT typically spans **1.5s to 3.5s**, depending on network conditions.
4. **Availability & SLA**: As an evolving public digital infrastructure, occasional maintenance windows or rate throttling must be buffered with reliable client-side retries and fallbacks.

---

## 3. Local Open-Source Alternatives vs. ADR-015 Resource Constraints

We evaluated hosting open-source Indic speech and translation models locally inside the single-host Docker container:

| Model | Purpose | Parameter Count | Disk Size | RAM Consumption (CPU) | Viability in 1.8 GB Container |
|---|---|---|---|---|---|
| **Whisper-Tiny / Base** | ASR | 39M – 74M | 150 – 300 MB | 450 – 700 MB | **Marginal** (Poor Indic accuracy) |
| **Whisper-Small** | ASR | 244M | 960 MB | **1.2 – 1.6 GB** | **Infeasible** (Triggers OOM with E5) |
| **IndicWav2Vec (AI4Bharat)** | Indic ASR | 315M | 1.2 GB | **1.4 – 1.8 GB** | **Infeasible** (Breaches container cap) |
| **IndicTrans2-en-indic-1B** | NMT | 1 Billion | 4.1 GB | **4.5 – 6.0 GB** | **Completely Infeasible** on 8 GB Host |
| **IndicTrans2-Indic-en-200M** | NMT | 200M | 850 MB | **1.1 – 1.4 GB** | **Infeasible** alongside ChromaDB |
| **Piper TTS (Fast / CPU)** | TTS | 15M – 50M | 60 – 120 MB | **150 – 250 MB** | **Feasible** (Limited Indic voices) |

> [!WARNING]
> **Definitive Hardware Conclusion:**
> Loading both a competent local ASR model (Whisper-Small: ~1.4 GB) and a competent local NMT model (IndicTrans2-200M: ~1.2 GB) requires **at least 2.6 GB of dedicated RAM**, which instantly shatters our production container limit (**1,800 MB**) and starves the PyTorch `multilingual-e5-small` embedding baseline (730 MB).
> **Local multi-model hosting is mathematically rejected** under the 8 GB laptop host constraint.

---

## 4. Provider-Independent Service Architecture

To prevent vendor lock-in and enable seamless switching between Bhashini, cloud APIs, and browser-native capabilities, the backend defines abstract service interfaces:

```mermaid
classDiagram
    class SpeechToTextService {
        <<interface>>
        +transcribe(audio_bytes: bytes, language: str) TranscriptionResult
    }
    class TextToSpeechService {
        <<interface>>
        +synthesize(text: str, language: str) AudioResult
    }
    class TranslationService {
        <<interface>>
        +translate(text: str, source_lang: str, target_lang: str) TranslationResult
    }

    class BhashiniSpeechService {
        -api_key: str
        -pipeline_id: str
        +transcribe()
        +synthesize()
    }
    class BhashiniTranslationService {
        -api_key: str
        +translate()
    }
    class MockOfflineSpeechService {
        +transcribe()
        +synthesize()
    }

    SpeechToTextService <|.. BhashiniSpeechService
    SpeechToTextService <|.. MockOfflineSpeechService
    TextToSpeechService <|.. BhashiniSpeechService
    TextToSpeechService <|.. MockOfflineSpeechService
    TranslationService <|.. BhashiniTranslationService
```

### 4.1. Core Service Contracts (`backend/app/schemas/speech.py`)

```python
class TranscriptionResult(BaseModel):
    text: str
    detected_language: str
    confidence: float
    duration_seconds: float

class AudioResult(BaseModel):
    audio_bytes: bytes
    mime_type: str = "audio/wav"
    sampling_rate: int = 16000
    duration_seconds: float
```

### 4.2. Transcription Preview & User Correction Flow
Speech recognition in legal and technical domains (such as Ayurveda) inevitably encounters phonetic ambiguities (e.g. *Ashwagandha* heard as *Ashwa-Gandhi*, *Kasa* heard as *Casa*).

The architecture implements a **Human-in-the-Loop Transcription Preview**:
1. User clicks microphone button in frontend $\rightarrow$ Records audio.
2. Frontend dispatches audio to `POST /api/v1/speech/transcribe`.
3. Backend returns transcribed text and detected language.
4. **The query is NOT immediately dispatched to retrieval**.
5. The frontend displays an **Editable Transcription Box**:
   ```
   [ 🎙️ Audio Transcribed (Hindi): ]
   [ "क्या अश्वगंधा अर्क पर पेटेंट मिल सकता है?"              ]
   [  ✏️ Edit / Correct Text  ]    [  🚀 Submit Research Query  ]
   ```
6. The user may correct botanical spellings or section references before initiating legal RAG retrieval.

---

## 5. Security & DPDPA Compliance Safeguards

1. **Strict Audio Ephemerality**: Audio buffers are processed in-memory (`io.BytesIO`). Temporary files, if created, are written to volatile scratch directories (`/tmp/audio_XXXX`) and unlinked in a `finally:` block.
2. **Audio Upload Boundary**: Endpoint `POST /api/v1/speech/transcribe` enforces:
   - Max body size: **2.0 MB** (HTTP 413 if exceeded).
   - Accepted MIME types: `audio/wav`, `audio/webm`, `audio/ogg`, `audio/mpeg` (HTTP 415 if unsupported).
   - Rate limit: **5 requests per minute per authenticated principal** (HTTP 429).
3. **No Voice Biometrics Storage**: The application neither performs nor stores voice biometrics, speaker identification, or audio fingerprints.

