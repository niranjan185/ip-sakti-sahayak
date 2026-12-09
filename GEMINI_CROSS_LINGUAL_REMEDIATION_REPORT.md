# Gemini Cross-Lingual Response Language Enforcement — Remediation Report

**Project:** IP-SAKTI Sahayak  
**Scope:** Targeted remediation of cross-lingual response-language mismatch in grounded Gemini generation  
**Model Verified:** `gemini-3.5-flash-lite` (`google-genai`)  
**Default Feature Flags:** `LLM_ENABLED=False`, `LLM_PRODUCTION_ENABLED=False`, `HYBRID_*`/`SPEECH_*` unchanged

---

## 1. Root Cause Summary

Before remediation (observed during live verification Case `3b`: `query_language="hi"`, `response_language="en"`):

1. `GroundedAnswerGenerator.generate()` collapsed `response_language` and `query_language` into a single `target_lang`, losing distinction between input query language and desired output language.
2. `build_grounding_prompt()` did not instruct the LLM with explicit separation between `QUERY LANGUAGE`, `MANDATORY RESPONSE LANGUAGE`, and `CITATION LANGUAGE`.
3. Cross-lingual Indic outputs (e.g., `en -> hi`, `en -> te`) bypassed Gemini unconditionally when `target_lang != en`, while English-target cross-lingual queries (`hi -> en`, `te -> en`) received no language constraint or validation.
4. `_validate_external_draft()` verified citations, jurisdiction, claim alignment, temporal markers, and patentability non-determination, but did not check whether the generated explanatory prose matched `response_language`, allowing Hindi prose with valid English `[Ref: ...]` tags to pass `gemini_validated`.

---

## 2. Changes Implemented

### A. Deterministic Language Policy Guard
**Created:** [`backend/app/services/generation/language_policy.py`](file:///D:/projects/ip-sakti-sahayak/backend/app/services/generation/language_policy.py)

- Added `LanguagePolicyValidationResult` and `ResponseLanguageValidator` reusing `LanguageDetectionService` script ranges and transliteration markers (`en`, `hi`, `te`, `ta`, `kn`, `ml`).
- Strips canonical `[Ref: ...]` tags, rendered `[Title — Section]` references, quoted statutory excerpts (`"..."` / `“...”`), statutory section/rule/article identifiers, English Act/Treaty proper nouns, and botanical Latin binomials (e.g., *Bacopa monnieri*, *Centella asiatica*) before script-ratio evaluation so mixed Indic + English legal/botanical prose does not trigger false positives.
- Rejects:
  - English-target (`en`) prose containing `>= 6` Indic/unsupported script characters, `> 15%` non-Latin prose letters, `< 85%` Latin ratio, or Romanized Indic transliteration markers (`>= 3` hits).
  - Indic-target (`hi`, `te`, `ta`, `kn`, `ml`) prose with `< 12` expected-script characters, `< 45%` expected-script ratio, or `>= 4` mismatched Indic script characters.

### B. Generator Language Separation, Routing, Validation & Deterministic Fallback
**Modified:** [`backend/app/services/generation/generator.py`](file:///D:/projects/ip-sakti-sahayak/backend/app/services/generation/generator.py)

- Added `_resolve_languages()` to resolve `query_language` independently from `response_language` (and fallback detection only when `query_language` is unspecified/unknown).
- Updated `build_grounding_prompt()` to emit an explicit `LANGUAGE SEPARATION POLICY` block specifying:
  - `QUERY LANGUAGE`: user question language (`en`, `hi`, `te`, `ta`, `kn`, `ml`).
  - `MANDATORY RESPONSE LANGUAGE`: required explanatory prose language.
  - `CITATION LANGUAGE: English (en) — Canonical Source Language` (forbids translating `[Ref: ...]`, statutory pinpoints, Act/Treaty titles, botanical Latin names, and verbatim quoted excerpts).
- Updated `_validate_external_draft()` (English target) and added `_validate_external_multilingual_draft()` (Indic cross-lingual target reusing `MultilingualCitationPreserver`, `MultilingualClaimExtractor`, `MultilingualClaimEvidenceVerifier`, and `MultilingualContradictionDetector`):
  - Enforces `ResponseLanguageValidator.validate(stripped, target_lang)` before accepting external output; language mismatches record `fallback_reason="response_language_mismatch"`.
- Preserved deterministic bypass of Gemini for same-language Indic requests (`hi -> hi`, `te -> te`, etc. route directly through `MultilingualAnswerSynthesisService.synthesize()` with `gemini_invoked=0`).
- Enabled cross-lingual Indic requests (`en -> hi`, `en -> te`, etc.) to invoke Gemini only when configured and non-restricted, falling back automatically to deterministic `MultilingualAnswerSynthesisService` on rejection or error (`synthesis_mode="deterministic_fallback"`).
- Recorded distinct `query_language`, `response_language`, `citation_language="en"`, and `generation_metadata` in `multilingual_context`.

### C. Targeted Cross-Lingual Test Coverage
**Created:** [`tests/test_gemini_cross_lingual.py`](file:///D:/projects/ip-sakti-sahayak/tests/test_gemini_cross_lingual.py)

Covers all 10 required scenarios:
1. `hi -> en` cross-lingual prompt enforcement and validated English output.
2. `en -> hi` cross-lingual prompt enforcement and validated Hindi output.
3. `te -> en` cross-lingual prompt enforcement and validated English output.
4. `en -> te` cross-lingual prompt enforcement and validated Telugu output.
5. `hi -> hi` same-language Indic bypass (`generate_text.call_count == 0`, deterministic synthesis).
6. `en -> en` standard Gemini synthesis & validation flow preserved.
7. Mixed Indic + English statutory terminology & botanical binomials (*Bacopa monnieri*, *Centella asiatica*) accepted without false positives.
8. Citation preservation across translation + rejection & deterministic fallback when `[Ref: ...]` tags are translated/altered.
9. Original quoted English statutory excerpts preserved inside Hindi prose without triggering script mismatch.
10. Language mismatches (`hi -> en` returning Hindi; `en -> hi` returning English; `en -> te` returning Devanagari) rejected with `fallback_reason="response_language_mismatch"` and recovered cleanly via deterministic fallback.

---

## 3. Verification Results

### A. Automated Test Suites (`pytest` via `run_tests.py`)
Executed after final code and test edits:

```text
python run_tests.py tests/test_gemini_cross_lingual.py tests/test_gemini_integration.py tests/test_multilingual_synthesis.py tests/test_multilingual_synthesis_remediation.py tests/test_multilingual_nlu.py tests/test_multilingual_end_to_end_pipeline.py tests/test_task_1_4.py tests/test_orchestrator_synthesis.py -v
```

- **Result:** **`183 passed in 6.23s`** (`0 failed`, `0 skipped`).

### B. Live `gemini-3.5-flash-lite` Verification (`before` vs `after`)
Executed against live `gemini-3.5-flash-lite` via in-memory `LLMService(enabled=True)` (without altering `.env`) on public non-confidential statutory provision `The Patents Act, 1970` (`Section 3(p)`):

| Scenario | Before Remediation | After Remediation | Policy Valid | Citations (`cit_lang`) | Latency (`llm_ms` / `e2e_ms`) |
| :--- | :--- | :--- | :---: | :---: | :---: |
| **`hi -> en`** (`क्या पारंपरिक ज्ञान भारतीय पेटेंट अधिनियम के तहत पेटेंट योग्य है?`) | Hindi Devanagari prose with `[Ref: ...]` tag (`llm_ms=1457.33`) | English prose: *"Under Indian patent law, traditional knowledge is explicitly excluded from patentability `[Ref: doc-patents-1970 \| Section 3(p) \| v1]`..."* (`mode=gemini_validated`) | **True** | `1` (`en`) | `1293.98` / `2725.43` (`683` tok) |
| **`en -> hi`** (`Is traditional knowledge patentable under Section 3(p) of The Patents Act, 1970?`) | Always bypassed Gemini to static deterministic template | Hindi Devanagari prose with canonical `[Ref: doc-patents-1970 \| Section 3(p) \| v1]` (`mode=gemini_validated`) | **True** | `1` (`en`) | `1302.26` / `1314.88` (`792` tok) |
| **`hi -> hi`** (same-language Indic) | Deterministic `MultilingualAnswerSynthesisService` (`gemini_invoked=False`) | Deterministic `MultilingualAnswerSynthesisService` (`mode=deterministic`, `llm_ms=None`) | **True** | `1` (`en`) | `—` / `4.67` |

### C. Environment & Flag Verification
Checked via `get_settings()` during live spot-check:
- `LLM_ENABLED=False`
- `LLM_PRODUCTION_ENABLED=False`
- `LLM_MODEL_NAME=gemini-3.5-flash-lite`
- `GEMINI_API_KEY` present in backend `.env` (`True`), never logged or exposed.
- No ChromaDB, `legal_kg.db`, benchmark files, production flags, or `SPEECH_*` / `HYBRID_*` flags were modified.
