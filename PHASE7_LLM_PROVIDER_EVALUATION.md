# IP-SAKTI Sahayak — LLM Provider Evaluation
## Comparative Assessment of Cloud & Local Large Language Models for Multilingual Indic Legal Synthesis

**Project:** IP-SAKTI Sahayak  
**Document Identifier:** PHASE7-EVAL-LLM-001  
**Milestone:** Phase 7.0 — Multilingual Indic Architecture Assessment  
**Date:** 2026-11-08  
**Status:** DRAFT / PENDING ARCHITECTURAL APPROVAL  

---

## 1. Executive Summary & Evaluation Scope

In IP-SAKTI Sahayak, the Large Language Model acts strictly as a **linguistic synthesizer and vernacular communicator**, never as the source of legal authority. The authoritative baseline is established by retrieved English statutory chunks from ChromaDB and the Legal Knowledge Graph.

This document presents a comparative evaluation of **5 candidate LLM options** across the 6 target languages (English, Hindi, Telugu, Tamil, Kannada, Malayalam):
1. **Google Gemini 2.5 Flash** (Current design baseline in `backend/app/core/config.py`)
2. **Anthropic Claude 3.5 Sonnet & Haiku**
3. **OpenAI GPT-4o & GPT-4o-mini**
4. **Meta Llama 3.1 / 3.3 70B** (Self-hosted or hosted inference)
5. **Specialized Indic LLMs** (Sarvam AI, AI4Bharat Airavata, Krutrim)

### Architectural Recommendation:
**Option C: Pluggable Provider Abstraction with Gemini 2.5 Flash as the reference cloud implementation and Deterministic Structured Synthesis as the immutable offline fallback.**

---

## 2. Multi-Candidate Evaluation Matrix

| Evaluation Criteria | 1. Google Gemini 2.5 Flash (Baseline) | 2. Anthropic Claude 3.5 Sonnet / Haiku | 3. OpenAI GPT-4o / GPT-4o-mini | 4. Meta Llama 3.1 / 3.3 70B (Open-Weights) | 5. Indic-Specialized (Sarvam / Airavata) |
|---|---|---|---|---|---|
| **Indic Quality: Hindi (`hi`)** | **Excellent** (Native script fluency, natural legal phrasing) | **Excellent** | **Excellent** | **Good** | **Outstanding** |
| **Indic Quality: Dravidian (`te`, `ta`, `kn`, `ml`)** | **Very High** (High accuracy on script and morphology) | **Very High** | **Very High** | **Moderate** (Lacks vocabulary depth on technical terms) | **High** in Telugu/Tamil; Variable in Kannada/Malayalam |
| **Legal Instruction Following** | **Very Strong** (Strict citation tag formatting adherence) | **Exceptional** (Top-tier instruction adherence) | **Very Strong** | **Strong** (Occasional drift on negative constraints) | **Moderate** (Prone to over-answering beyond context) |
| **Context Window** | **1,000,000+ tokens** (Massive headroom) | 200,000 tokens | 128,000 tokens | 128,000 tokens | 8,000 – 32,000 tokens |
| **Median TTFT & Latency** | **Fast** (~400 ms TTFT, ~1.2s total) | Fast (Haiku) / Moderate (Sonnet) | Fast (4o-mini) / Moderate (4o) | Fast on Groq / Slow on local CPU | Moderate (~1.5s total) |
| **Structured Output (JSON)** | **Native** (`response_schema` via Pydantic) | **Native** (Tool calling / JSON) | **Native** (`response_format` JSON schema) | Native on vLLM / Ollama | Limited / Prompt-dependent |
| **Local 8 GB RAM Feasibility** | **Zero host RAM** (Pure cloud API) | **Zero host RAM** | **Zero host RAM** | **Infeasible** locally on 8 GB RAM (Requires 40+ GB GPU) | Infeasible locally for 7B+ models within 1.8 GB container |
| **API Integration Complexity** | **Low** (`LLMService` already drafted in `generator.py`) | **Low** (`anthropic` SDK) | **Low** (`openai` SDK) | **Medium-High** (Host vLLM or Groq API) | **Medium** (Proprietary REST endpoints) |
| **DPDPA 2023 & Data Residency** | Google Cloud India region available (Mumbai / Delhi) | US-hosted primarily | US/EU-hosted primarily | 100% on-premise if self-hosted | India-hosted data centers |
| **Cost Profile** | **Extremely Low** (~$0.075 / 1M input tokens) | Low (Haiku) to Moderate (Sonnet) | Low (4o-mini) to Moderate (4o) | High hardware capex / Low API | Moderate |

---

## 3. Deep-Dive Candidate Assessments

### 3.1. Google Gemini 2.5 Flash (Recommended Reference Cloud Provider)
- **Strengths**:
  - Already configured as the target schema in `backend/app/core/config.py` (`LLM_PROVIDER = "gemini"`, `LLM_MODEL_NAME = "gemini-2.5-flash"`).
  - Outstanding Indic language capabilities across all 5 scheduled Indic target languages (Hindi, Telugu, Tamil, Kannada, Malayalam).
  - Native Pydantic schema enforcement via `response_schema`, ensuring the model outputs structured JSON matching `GroundedResearchReport` or `QueryResponse`.
  - Highly economical pricing ($0.075 / 1M input tokens), enabling thousands of research queries for under $1.00.
  - Zero local RAM consumption: Fits seamlessly alongside the 730 MB baseline in the 1.8 GB container.
- **Weaknesses**:
  - Cloud dependency: Requires internet egress and an active Google Cloud API key (`GEMINI_API_KEY`).
  - Strict privacy requirements under DPDPA 2023 mandate that enterprise deployments configure data residency in the India Google Cloud region (`asia-south1`).

### 3.2. Anthropic Claude 3.5 Sonnet / Haiku
- **Strengths**:
  - Claude 3.5 Sonnet exhibits the industry's highest instruction-following precision, adhering rigorously to negative legal constraints ("do NOT invent legal provisions", "do NOT provide litigation strategy").
  - Claude 3.5 Haiku offers exceptionally fast token generation at low cost.
- **Weaknesses**:
  - Dravidian language generation, while grammatically sound, is occasionally less colloquial than Gemini 2.5 Flash.
  - Requires additional third-party SDK dependencies.

### 3.3. OpenAI GPT-4o / GPT-4o-mini
- **Strengths**:
  - Proven enterprise reliability and robust strict JSON schema enforcement (`strict: true`).
  - Strong Hindi and Southern Indic performance.
- **Weaknesses**:
  - Slightly higher latency on Indic script generation compared to Gemini Flash.
  - Data residency in India is less configurable for standard API tiers.

### 3.4. Meta Llama 3.1 / 3.3 70B (Open-Weights Assessment)
- **Feasibility on 8 GB RAM Host**:
  - Running a 70B parameter model requires $\approx 40\text{ GB}$ of VRAM (4-bit quantization), which is **completely impossible on an 8 GB RAM laptop host**.
  - Even a quantized 8B model (Llama-3.1-8B-Instruct Q4) consumes **4.8 GB RAM**, which would instantly trigger an Out-Of-Memory (OOM) kill under our **1,800 MB (1.8 GB) container limit** (violating ADR-015).
  - Open-weights models are only viable via external hosted inference APIs (e.g., Groq, Together AI).

### 3.5. Indic-Specialized Models (Sarvam AI / AI4Bharat)
- **Strengths**:
  - Optimized for Indic cultural context, vernacular nuance, and code-mixed inputs (Hinglish, Tanglish).
  - Hosted natively in Indian data centers, directly addressing DPDPA 2023 domestic processing requirements.
- **Weaknesses**:
  - API ecosystems and SDK stabilities are newer and undergo frequent breaking changes.
  - Context windows are smaller, limiting their capacity to consume 5 lengthy statutory chunks simultaneously.

---

## 4. Synthesis Architecture Options

The prompt mandates evaluating three architectural approaches:

### Approach A: Deterministic Synthesis Only
- **Pros**: 100% offline, zero network latency, zero cloud costs, 100% immune to hallucination, zero credential management, perfect compliance with 1.8 GB container bounds.
- **Cons**: Explanations can feel rigid or repetitive across complex user queries.
- **Verdict**: **Essential as the foundation and fallback**, but limiting as the sole interface for conversational legal assistance.

### Approach B: Optional External LLM Enhancement Only
- **Pros**: High vernacular fluency and natural conversational phrasing.
- **Cons**: Complete vulnerability to network outages, API timeouts, quota exhaustion, or account suspension.
- **Verdict**: **Unacceptable as a single point of failure** for an authoritative legal assistant.

### Approach C: Pluggable Provider Abstraction with Deterministic Baseline (Recommended)
- **Architecture**:
  - Abstract base interface: `BaseLLMProvider`.
  - Concrete providers: `GeminiProvider`, `ClaudeProvider`, `OpenAIProvider`, `DeterministicFallbackProvider`.
  - **Dynamic Routing**:
    ```python
    if llm_provider.is_configured:
        try:
            answer = llm_provider.generate_grounded(prompt)
            if validation_service.validate(answer):
                return answer
        except Exception as e:
            logger.warning("LLM generation failed: %s; invoking deterministic fallback", e)
    
    return deterministic_synthesizer.synthesize(evidence_chunks, lang)
    ```
- **Verdict**: **Strongly Recommended**. Preserves 100% availability and safety while enabling optional fluid multilingual generation when configured.

---

## 5. Implementation Safeguards & Non-Negotiables

1. **Zero Unverified Claims**: Any candidate output produced by an external LLM must pass `ClaimAlignmentVerifier` and `CitationVerifier`. If any citation is unverified, the candidate is discarded, and the system falls back to the deterministic statutory excerpt.
2. **Statutory Text Inviolability**: The LLM prompt strictly forbids translating official statutory excerpts inside citation tags. Official English statutory text is transmitted alongside the translation.
3. **Graceful Timeout Policy**: External LLM calls are subject to a strict **3.0-second timeout** (`asyncio.wait_for(timeout=3.0)`). If exceeded, the request completes seamlessly via deterministic synthesis without user interruption.

