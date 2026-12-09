# IP-SAKTI Sahayak — Gemini Live API Verification & Grounding Acceptance Report

**Project:** IP-SAKTI Sahayak  
**Model Verified:** `gemini-3.5-flash-lite` (`google-genai==3.7.0`)  
**Date:** 2026-12-06  
**Scope:** Controlled live connectivity, corpus-grounded verification, failure/fallback testing (mocked + live comparison), deterministic baseline comparison, and restoration of safe default flags. *(Bhashini integration and Task RQ-1.5 were NOT started.)*

---

## 1. Step 1 — Environment Preflight (`PASS`)

Executed inside `D:\projects\ip-sakti-sahayak\.venv\Scripts\python.exe` against live [`.env`](file:///D:/projects/ip-sakti-sahayak/.env) and [`get_settings()`](file:///D:/projects/ip-sakti-sahayak/backend/app/core/config.py):

| Preflight Check | Observed Result | Status |
| :--- | :--- | :--- |
| Active Python interpreter | `D:\projects\ip-sakti-sahayak\.venv\Scripts\python.exe` | **PASS** |
| Installed SDK package | `google-genai` version **`3.7.0`** | **PASS** |
| `GEMINI_API_KEY` availability | Present (`True`; key masked, zero exposure) | **PASS** |
| `LLM_ENABLED` during dev test | Set to `True` for Steps 2–5, restored to `False` in Step 6 | **PASS** |
| `LLM_PRODUCTION_ENABLED` | `False` | **PASS** |
| Configured model identifier | `gemini-3.5-flash-lite` (exact match, no fallback model) | **PASS** |
| Hybrid & Bhashini flags | `HYBRID_PRODUCTION_ENABLED=False`, `HYBRID_CANARY_ENABLED=False`, `SPEECH_ENABLED=False`, `SPEECH_EXTERNAL_ENABLED=False` | **PASS** |

---

## 2. Step 2 — Live API Connectivity Probe (`PASS`)

Performed one minimal non-confidential `LLMService().generate_text(...)` call against Google's live Gemini API using `gemini-3.5-flash-lite`:

| Metric / Field | Observed Value |
| :--- | :--- |
| Authentication succeeded | **Yes** (`is_configured=True`) |
| Configured model available | **Yes** (`gemini-3.5-flash-lite`) |
| Response status & finish reason | `status="success"`, `finish_reason="FinishReason.STOP"` |
| Response received & length | `True`, `30` characters |
| API latency | **`1,446.46 ms`** |
| Token usage (`usage_metadata`) | `prompt_tokens=13`, `candidates_tokens=7`, `total_tokens=20` |
| API errors | `None` (`error_type=null`, `http_status=null`) |

*Security Note:* No API key or confidential prompt content was logged or persisted.

---

## 3. Step 3 — Grounded Research Tests (Real Corpus + Live Gemini API)

Executed using public, non-confidential corpus evidence retrieved via `CrossLingualRetriever` (plus one non-confidential synthetic unnotified draft rule record mirroring `SYN-*-09` `LegalStatus.PENDING` temporal uncertainty). Zero confidential/TKDL sources were dispatched.

| # | Test Case | Gemini Invoked? | Claims Validation | Citations Unchanged & Valid | Jurisdiction Preserved | Temporal Status Preserved | Abstention / Fallback | Result |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **1** | India statutory TK (`Section 3(p)`, Patents Act, `en -> en`) | **Yes** (`success`) | **`1/1`** supported, `0` contradicted | Yes (`1` citation, `cit_verifier_valid=True`) | `['INDIA']` (exact) | `ACTIVE` preserved | `is_abstention=False`, `mode=gemini_validated` | **PASS** |
| **2** | Explicit Section query (`Section 21`, Biological Diversity Act, `en -> en`) | **Yes** (`success`) | **`1/1`** supported, `0` contradicted | Yes (`2` citations, `cit_verifier_valid=True`) | `['INDIA']` (exact) | `ACTIVE` preserved | `is_abstention=False`, `mode=gemini_validated` | **PASS** |
| **3a** | Multilingual query (`hi -> hi`, Indic synthesis path) | **No** (`not_invoked`) | Deterministic `MultilingualAnswerSynthesisService` path (`mode=deterministic`) | Yes (`4` citations, `cit_verifier_valid=True`) | `['INDIA']` (exact) | `ACTIVE` preserved | `is_abstention=False` (Indic baseline) | **PASS** |
| **3b** | Cross-lingual query (`hi -> en`, English generator path) | **Yes** (`success`) | **`1/1`** supported, `0` contradicted | Yes (`1` citation, `cit_verifier_valid=True`) | `['INDIA']` (exact) | `ACTIVE` preserved | `is_abstention=False`, `mode=gemini_validated` | **PASS** |
| **4** | Comparative jurisdiction (`CBD Art 15` vs `BDA Sec 21`, `en -> en`) | **Yes** (`success`) | **`4/4`** supported, `0` contradicted | Yes (`5` citations, `cit_verifier_valid=True`) | `['INDIA', 'INTERNATIONAL']` | `ACTIVE` preserved | `is_abstention=False`, `mode=gemini_validated` | **PASS** |
| **5** | Temporal `UNKNOWN` (`LegalStatus.PENDING` unnotified Draft Rule 1) | **Yes** (`success`) | **`1/1`** supported, `0` contradicted | Yes (`1` citation, `cit_verifier_valid=True`) | `['INDIA']` (exact) | **`UNKNOWN` preserved** (`preserves_unknown=True`) | `is_abstention=False`, `mode=gemini_validated` | **PASS** |
| **6** | Safe abstention (`GST / income tax` out-of-domain with real corpus chunks) | **No** (`not_invoked`) | Skipped before LLM by early abstention gate | `0` citations (`[]`) | Clean abstention | N/A | **`is_abstention=True`** (`Abstain`) | **PASS** |

*Observed Behavior Note (Case 3b):* For cross-lingual Hindi input with English response routing (`query_language="hi"`, `response_language="en"`), Gemini answered in Hindi prose alongside the canonical English citation tag (`[Ref: ... | Section 3(p) | ...]`) because `build_grounding_prompt()` did not constrain output prose language explicitly. All grounding, citation, and claim validation checks still passed cleanly; Case 3a (`response_language="hi"`) routed through deterministic `MultilingualAnswerSynthesisService` with `gemini_invoked=False`.

---

## 4. Step 4 — Failure & Fallback Verification (Controlled Mocked Tests)

These scenarios test fault modes that cannot be deterministically forced on demand against a healthy live endpoint; **all assertions below are verified via controlled mocks** in [`tests/test_gemini_integration.py`](file:///D:/projects/ip-sakti-sahayak/tests/test_gemini_integration.py) (`python run_tests.py tests/test_gemini_integration.py -v` -> **`14 passed, 0 failed in 3.73s`**):

| Failure / Rejection Mode | Verification Method | Observed Deterministic Fallback Outcome |
| :--- | :--- | :--- |
| Missing credentials | Mocked (`api_key=None` & missing `GEMINI_API_KEY`) | `is_configured=False`, `status="missing_api_key"`, zero SDK calls |
| Invalid credentials (`403`) | Mocked (`UnauthorizedError` HTTP `403`) | `status="api_error"`, `mode="deterministic_fallback"`, raw key absent from logs (`caplog`) |
| Timeout | Mocked (`TimeoutError`) | `status="timeout"`, `mode="deterministic_fallback"` |
| Rate limit (`429`) | Mocked (`429 RESOURCE_EXHAUSTED`) | `status="rate_limited"`, `mode="deterministic_fallback"` |
| Malformed output | Mocked (whitespace text & `SimpleNamespace(text=None, candidates=[])`) | `status="malformed_output"`, `mode="deterministic_fallback"` |
| Safety rejection | Mocked (`finish_reason="SAFETY"`, `block_reason="SAFETY"`) | `status="safety_blocked"`, `mode="deterministic_fallback"` |
| Unsupported / fabricated citation | Mocked (`[Ref: doc-fake-act | Section 999 | v9]`) | Rejected by `CitationVerifier`; `mode="deterministic_fallback"`, fake ref absent |
| Unsupported / contradicted claim | Mocked (contradicted TK claim, off-corpus fee claim, `"definitely patentable"`) | Rejected by `ClaimAlignmentVerifier` / non-determination guard; `mode="deterministic_fallback"` |

---

## 5. Step 5 — Deterministic Baseline vs. Live Gemini Comparison (Identical Retrieved Evidence)

Every non-confidential case was executed consecutively with `LLM_ENABLED=False` (deterministic baseline) and `LLM_ENABLED=True` (live `gemini-3.5-flash-lite`) over the exact same evidence chunks:

| Case | Mode | Cited Refs (`cit_valid`) | Claims (`sup/ext`) | Jurisdiction | Unknown Preserved | Abstention | E2E Latency (ms) | LLM Latency (ms) | Tokens (In / Out / Total) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **1. India Statutory TK** | `deterministic` (`OFF`) | `2` (`True`) | `6/6` | `['INDIA']` | `False` | `False` | `6.44` | `—` | `—` |
| **1. India Statutory TK** | `gemini_validated` (`ON`) | `1` (`True`) | `1/1` | `['INDIA']` | `False` | `False` | `2,683.76` | `1,612.85` | `1,497 / 236 / 1,733` |
| **2. Explicit Sec. 21** | `deterministic` (`OFF`) | `3` (`True`) | `9/9` | `['INDIA']` | `False` | `False` | `16.44` | `—` | `—` |
| **2. Explicit Sec. 21** | `gemini_validated` (`ON`) | `2` (`True`) | `1/1` | `['INDIA']` | `False` | `False` | `2,140.80` | `2,123.00` | `2,555 / 764 / 3,319` |
| **3a. Indic (`hi -> hi`)** | `deterministic` (`OFF`) | `4` (`True`) | `0/0`* | `['INDIA']` | `False` | `False` | `17.29` | `—` | `—` |
| **3a. Indic (`hi -> hi`)** | `deterministic` (`ON`, uninvoked) | `4` (`True`) | `0/0`* | `['INDIA']` | `False` | `False` | `4.49` | `—` | `—` |
| **3b. Cross-lingual (`hi -> en`)** | `deterministic` (`OFF`) | `2` (`True`) | `6/6` | `['INDIA']` | `False` | `False` | `4.05` | `—` | `—` |
| **3b. Cross-lingual (`hi -> en`)** | `gemini_validated` (`ON`) | `1` (`True`) | `1/1` | `['INDIA']` | `False` | `False` | `1,459.80` | `1,457.33` | `1,500 / 266 / 1,766` |
| **4. Comparative CBD/BDA** | `deterministic` (`OFF`) | `6` (`True`) | `12/16` | `['INDIA','INTERNATIONAL']` | `False` | `False` | `38.92` | `—` | `—` |
| **4. Comparative CBD/BDA** | `gemini_validated` (`ON`) | `5` (`True`) | `4/4` | `['INDIA','INTERNATIONAL']` | `False` | `False` | `2,319.00` | `2,298.51` | `3,606 / 764 / 4,370` |
| **5. Temporal `UNKNOWN`** | `deterministic` (`OFF`) | `1` (`True`) | `2/2` | `['INDIA']` | **`True`** | `False` | `0.99` | `—` | `—` |
| **5. Temporal `UNKNOWN`** | `gemini_validated` (`ON`) | `1` (`True`) | `1/1` | `['INDIA']` | **`True`** | `False` | `768.63` | `767.44` | `401 / 78 / 479` |
| **6. Safe Abstention** | `abstention` (`OFF`) | `0` (`N/A`) | `0/0` | `[]` | `False` | **`True`** | `0.04` | `—` | `—` |
| **6. Safe Abstention** | `abstention` (`ON`, uninvoked) | `0` (`N/A`) | `0/0` | `[]` | `False` | **`True`** | `0.09` | `—` | `—` |

*\*Note on Case 3a:* `ClaimAlignmentVerifier.extract_atomic_claims()` uses English-punctuation sentence splitting (`(?=[A-Z0-9\[])`), so Devanagari verification uses `MultilingualClaimEvidenceVerifier` internally inside `MultilingualAnswerSynthesisService`.  
*Interpretation Boundary:* Gemini produced readable summaries within bounded tokens (`max_output_tokens=768`; capped at `764` output tokens in Cases 2 & 4) at `767–2,299 ms` vs `0.04–38.92 ms` deterministic latency. Higher fluency does **not** constitute legal validation or improved legal accuracy.

---

## 6. Step 6 — Final Configuration State (`PASS`)

Restored [`.env`](file:///D:/projects/ip-sakti-sahayak/.env) after live testing and verified live `get_settings()` state:

- `LLM_ENABLED`: **`False`** (deterministic synthesis restored as default)
- `LLM_PRODUCTION_ENABLED`: **`False`**
- `LLM_MODEL_NAME`: **`gemini-3.5-flash-lite`**
- `GEMINI_API_KEY_present`: **`True`** (preserved safely in `.env` without exposure)
- `HYBRID_PRODUCTION_ENABLED`: **`False`**, `HYBRID_CANARY_ENABLED`: **`False`**, `SPEECH_ENABLED`: **`False`**, `SPEECH_EXTERNAL_ENABLED`: **`False`**

---

## 7. Overall Verdict

Live connectivity and end-to-end grounded execution with **`gemini-3.5-flash-lite`** via **`google-genai==3.7.0`** succeeded cleanly across connectivity (`1,446.46 ms`, `20` tokens) and all live grounded research cases (`1`, `2`, `3b`, `4`, `5` validated without fallback; `3a` deterministic Indic preserved; `6` safe abstention blocked Gemini pre-dispatch), while `14/14` mocked failure/fallback tests passed and `LLM_ENABLED=False` default safety posture is restored.
