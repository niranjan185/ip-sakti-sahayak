# IP-SAKTI Sahayak — Gemini Flash Integration Completion Report

**Project:** IP-SAKTI Sahayak  
**Task:** Controlled Google Gemini Flash Integration (`gemini-3.5-flash-lite`)  
**Date:** 2026-12-06  
**Scope Boundary:** Reuses existing `LLMService`, `GroundedAnswerGenerator`, `SynthesisEngine` / `ReportComposer` (`GroundedResearchReport`), `ClaimAlignmentVerifier`, `CitationVerifier`, and `SafeAbstentionService` without redesigning RAG retrieval, knowledge graph, ChromaDB, Bhashini, or RQ-1.5.

---

## 1. Files Changed & Added

| File | Change Summary | Link |
| :--- | :--- | :--- |
| `backend/app/core/config.py` | Added `LLM_ENABLED`, `LLM_PRODUCTION_ENABLED`, `GEMINI_API_KEY`, `LLM_ALLOWED_MODELS`, `LLM_TIMEOUT_SECONDS`, `LLM_MAX_OUTPUT_TOKENS`, `LLM_TEMPERATURE`, `get_gemini_api_key()`, and set `LLM_MODEL_NAME="gemini-3.5-flash-lite"` | [config.py](file:///D:/projects/ip-sakti-sahayak/backend/app/core/config.py) |
| `backend/app/services/generation/llm_service.py` | Upgraded `LLMService` to use official `google-genai` SDK (`genai.Client` + `HttpOptions` ms timeout + `GenerateContentConfig`), strict `GEMINI_API_KEY`-only loading, explicit model gating without silent switching, safety-block/malformed-output/timeout/429 handling, and redacted `LLMGenerationMetadata` telemetry | [llm_service.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/generation/llm_service.py) |
| `backend/app/services/generation/generator.py` | Enhanced `build_grounding_prompt()` with temporal distinctions (`ACTIVE`/`INACTIVE`/`UNKNOWN`) and single-jurisdiction chunk filtering; added `_contains_restricted_evidence()` privacy guard and `_validate_external_draft()` enforcing citations, claims, jurisdiction, temporal preservation, non-determination, and safe abstention with deterministic fallback; scoped `generate_deterministic_synthesis()` partitions | [generator.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/generation/generator.py) |
| `backend/app/services/orchestration/synthesis_engine.py` | Added `_contains_restricted_evidence()` guard before optional LLM enhancement; enforced strict rejection of enhancements causing validation errors, `downgraded_claims`, or missing temporal `UNKNOWN`/`INACTIVE` markers (preserving `ReportComposer.compose_report()` deterministic baseline) | [synthesis_engine.py](file:///D:/projects/ip-sakti-sahayak/backend/app/services/orchestration/synthesis_engine.py) |
| `backend/requirements.txt` | Added `google-genai>=1.0.0` | [requirements.txt](file:///D:/projects/ip-sakti-sahayak/backend/requirements.txt) |
| `.env.example`, `.env`, `docker-compose.yml` | Added `LLM_ENABLED=False`, `LLM_PRODUCTION_ENABLED=False`, `GEMINI_API_KEY`, `LLM_MODEL_NAME=gemini-3.5-flash-lite`, timeout/token/temperature settings | [.env.example](file:///D:/projects/ip-sakti-sahayak/.env.example), [docker-compose.yml](file:///D:/projects/ip-sakti-sahayak/docker-compose.yml) |
| `tests/test_gemini_integration.py` | Authored `14` mocked unit & integration tests covering flags, SDK bounds, error modes, validation gates, privacy guards, and deterministic fallback | [test_gemini_integration.py](file:///D:/projects/ip-sakti-sahayak/tests/test_gemini_integration.py) |

---

## 2. Dependencies Added

- **`google-genai>=1.0.0`** added to [requirements.txt](file:///D:/projects/ip-sakti-sahayak/backend/requirements.txt#L7).
- Installed into `.venv`: **`google-genai==3.7.0`** (alongside transitive dependencies `google-auth==2.63.3`, `cryptography==51.0.1`, `distro==1.9.0`, `sniffio==1.3.1`, `tenacity==9.1.4`).
- Deprecated `google-generativeai` was **not** installed or retained.

---

## 3. Configuration Variables & Model Identifier

- **Model Identifier:** **`gemini-3.5-flash-lite`** (enforced via `LLM_ALLOWED_MODELS = ["gemini-3.5-flash-lite"]`; any other model fails closed via `is_model_supported == False` and `status = "unsupported_model"` without silent switching).

| Environment Variable | Default Value | Purpose |
| :--- | :--- | :--- |
| `LLM_ENABLED` | `False` | Master development toggle; must be `True` to allow Gemini calls |
| `LLM_PRODUCTION_ENABLED` | `False` | Production gate; blocks Gemini when `ENVIRONMENT=production` unless explicitly enabled |
| `LLM_PROVIDER` | `"gemini"` | Provider selector checked by `LLMService` |
| `GEMINI_API_KEY` | `None` (empty in `.env`) | API credential read exclusively from backend environment configuration (`Settings`) |
| `LLM_MODEL_NAME` | `"gemini-3.5-flash-lite"` | Exact target Gemini model identifier |
| `LLM_ALLOWED_MODELS` | `["gemini-3.5-flash-lite"]` | Allowlist preventing unapproved or silent model substitution |
| `LLM_TIMEOUT_SECONDS` | `15.0` (bounds `1.0–60.0`) | Passed as `HttpOptions(timeout=int(timeout_seconds * 1000))` to `google-genai` `Client` |
| `LLM_MAX_OUTPUT_TOKENS` | `768` (bounds `64–2048`) | Passed in `GenerateContentConfig.max_output_tokens` |
| `LLM_TEMPERATURE` | `0.1` (bounds `0.0–0.5`) | Low sampling temperature for grounded synthesis |

*Preserved Flags:* `SPEECH_ENABLED=False`, `SPEECH_EXTERNAL_ENABLED=False`, `HYBRID_PRODUCTION_ENABLED=False`, and `HYBRID_CANARY_ENABLED=False` remain untouched.

---

## 4. Architecture & Execution Flow

Gemini is strictly a bounded narrative reformulation layer positioned **after** corpus retrieval/reranking and **before** mandatory post-generation verification:

1. **Pre-Generation Gate:** `GroundedAnswerGenerator.generate()` executes `SafeAbstentionService.evaluate_abstention()` (jurisdiction check, out-of-domain filter, empty evidence, unindexed regimes, score threshold `<0.65`, term overlap, narrative-only guard) **before** touching `LLMService`. If triggered, Safe Abstention returns immediately with zero external calls.
2. **Privacy & Feature Gate:** Calls proceed only when `LLMService.is_configured` is `True` (`LLM_ENABLED=True`, allowed environment, valid model in `LLM_ALLOWED_MODELS`, non-empty `GEMINI_API_KEY`) **and** `_contains_restricted_evidence()` finds no `"tkdl"`, `"confidential"`, or `"unverified"` provenance markers.
3. **Bounded Prompt Dispatch:** `build_grounding_prompt()` supplies only retrieved, jurisdiction-filtered chunks with explicit `[Ref: document_id | section_ref | version_id]` tags and `ACTIVE`/`INACTIVE`/`UNKNOWN` temporal annotations. `LLMService.generate_text()` enforces `MAX_PROMPT_CHARACTERS=32000`, `timeout_seconds`, and `max_output_tokens`.
4. **Orchestration Path (`SynthesisEngine`):** `ReportComposer.compose_report()` always composes the full deterministic `GroundedResearchReport` baseline first; `SynthesisEngine._attempt_llm_enhancement()` only refines `executive_summary` from verified `GroundedClaim`s and `Citation`s when enabled and unrestricted.

---

## 5. Mandatory Validation & Fallback Behavior

Every non-empty Gemini response undergoes strict validation before acceptance (`_validate_external_draft` in `GroundedAnswerGenerator`; `SynthesisValidator.validate_report` + temporal check in `SynthesisEngine`):

1. **Claim-Evidence Alignment (`ClaimAlignmentVerifier`):** Rejects Gemini output if zero atomic claims extract or if **any** claim is `CONTRADICTED` or `UNSUPPORTED`.
2. **Citation Verification (`CitationVerifier`):** Rejects output with fabricated, altered, pinpoint-mismatched, or missing citation tags (`not citation_result.is_valid` or `len(citation_result.citations) == 0`).
3. **Jurisdiction & Temporal Integrity:** Rejects single-jurisdiction leaks (`INTERNATIONAL` citations under `INDIA`, or vice-versa), collapsed `COMPARATIVE` partitions, independent patentability/approval determinations, or omitted `UNKNOWN`/`INACTIVE` temporal qualifiers.
4. **Safe Abstention Gate (`SafeAbstentionService`):** Evaluates post-generation triggers.
5. **Deterministic Fallback:** On **any** validation rejection, malformed output, safety block (`prompt_feedback.block_reason` / `SAFETY` finish reason), timeout, HTTP `429` rate limit, invalid API key (`401`/`403`), or SDK error, execution immediately falls back to deterministic synthesis (`GroundedAnswerGenerator.generate_deterministic_synthesis()` or `ReportComposer.compose_report()` deterministic report) and sets `generation_metadata["synthesis_mode"] = "deterministic_fallback"`.

---

## 6. Test Results (Automated Mocked Verification vs. Live API)

> [!IMPORTANT]
> **Strict Separation:** All automated tests below used **mocked `google.genai.Client` responses** or offline disabled configurations. **No live Google Gemini API calls were executed.**

### 6.1 Automated Mocked & Regression Test Census (Executed Post-Final-Edit)

Executed via `python run_tests.py`:

| Command / Suite | Executed | Passed | Failed | Skipped | Focus |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `tests/test_gemini_integration.py` | 14 | **14** | 0 | 0 | All Gemini integration, SDK bounds, errors, validation rejections, privacy, and fallback invariants |
| `tests/test_task_1_4.py` | 12 | **12** | 0 | 0 | Framing, reranking, claim alignment, citation verification, abstention, offline generator |
| `tests/test_orchestrator_synthesis.py` | 35 | **35** | 0 | 0 | `ReportComposer`, `SynthesisEngine`, `SynthesisValidator`, `GroundedResearchReport` |
| `tests/test_multilingual_synthesis.py` | 25 | **25** | 0 | 0 | Indic synthesis, botanical ambiguity, temporal UNKNOWN preservation |
| `tests/test_multilingual_synthesis_remediation.py` | 14 | **14** | 0 | 0 | Comparative selector and v2 benchmark integrity |
| `tests/test_multilingual_end_to_end_pipeline.py` | 16 | **16** | 0 | 0 | End-to-end multilingual pipeline invariants |
| `tests/test_api_security.py` | 30 | **30** | 0 | 0 | API hardening, CORS, rate limits, auth & credential non-disclosure |
| **Batch 1 Subtotal (`15.16s`)** | **146** | **146** | **0** | **0** | |
| `tests/test_bhashini_security.py` | 10 | **10** | 0 | 0 | Bhashini SSRF & external-call gating preserved |
| `tests/test_bhashini_pipeline_config.py` | 10 | **10** | 0 | 0 | Bhashini pipeline configuration preserved |
| `tests/test_production_hybrid_security_verification.py` | 28 | **28** | 0 | 0 | Production hybrid/canary kill switches (`False`/`0%`) preserved |
| **Batch 2 Subtotal (`4.19s`)** | **48** | **48** | **0** | **0** | |
| **Total Unique Executed** | **194** | **194** | **0** | **0** | Zero skipped, zero failures |

### 6.2 Live API Test Results, Latency & Token Usage

- **Live Gemini API Verification:** **NOT PERFORMED** (`GEMINI_API_KEY` is empty/unconfigured in `.env` and `LLM_ENABLED=False` by default; no live API call was triggered).
- **Latency & Token Usage:** Instrumentation in `LLMGenerationMetadata` (`latency_ms`, `prompt_token_count`, `candidates_token_count`, `total_token_count`) was verified via mocked SDK `usage_metadata` in `test_gemini_successful_response_and_sdk_bounds`; **live network latency and real billing token counts are NOT MEASURED** until a controlled dev run is explicitly enabled with a valid `GEMINI_API_KEY`.

---

## 7. Security & Privacy Observations

1. **Zero Credential Exposure:** `GEMINI_API_KEY` is read solely on the backend (`Settings.get_gemini_api_key()`), never sent to React frontend or returned in `QueryResponse`, and excluded from `LLMService.__repr__()`, `LLMGenerationMetadata`, and exception warning logs (`test_gemini_invalid_api_key_timeout_rate_limit_and_fallback` verifies the raw secret never appears in `caplog.text`).
2. **Legacy Credential Isolation:** Removed fallback to `LLM_API_KEY` and `os.environ.get("GEMINI_API_KEY")` ad-hoc lookups inside `LLMService` in favor of unified backend `Settings.GEMINI_API_KEY`.
3. **Confidential / Restricted Source Guard:** Prompts containing `"tkdl"`, `"confidential"`, or `"unverified"` markers are blocked locally by `_contains_restricted_evidence()` before external dispatch (`fallback_reason="restricted_evidence_local_only"`).
4. **Prompt/Content Logging:** Raw user queries, retrieved statutory text, and draft prompts are never logged by `LLMService`.
5. **Scope Note:** Technical safeguards mitigate key leakage and hallucinated citations, but do **not** establish formal regulatory certification or replace external legal specialist review.

---

## 8. Known Limitations

1. **Indic Multilingual Pipeline (`target_lang != ENGLISH`):** `GroundedAnswerGenerator.generate()` routes Indic queries (`hi`, `te`, `ta`, `kn`, `ml`) through deterministic `MultilingualAnswerSynthesisService`; only English RAG answers (`GroundedAnswerGenerator`) and report executive summaries (`SynthesisEngine`) dispatch to `LLMService` when enabled.
2. **Live Model Endpoint Availability (`gemini-3.5-flash-lite`):** Real HTTP responses, quotas, safety filters, and live latency for `gemini-3.5-flash-lite` on Google's API remain unverified until `LLM_ENABLED=True` and a valid `GEMINI_API_KEY` are supplied in a controlled environment.
3. **In-Process Config Caching:** `get_settings()` uses `@lru_cache()`; changing `.env` requires restarting the FastAPI process.
