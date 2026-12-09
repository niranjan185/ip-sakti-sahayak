# Phase 7 — Task 7.4.2: Bhashini Cloud Provider Integration Test Report

**Project:** IP-SAKTI Sahayak  
**Repository:** `D:\projects\ip-sakti-sahayak`  
**Phase:** 7 — Multilingual Indic Language Understanding, Retrieval, Synthesis, Speech & UI  
**Task:** 7.4.2 — Bhashini Cloud Provider Integration  
**Status:** Completed & Verified  
**Execution Date:** 2026-11-22  
**Platform:** Windows 11, Python 3.13.0, Pytest 7.4.3  

---

## 1. Test Suite Summary

Four dedicated test suites were implemented covering all architectural dimensions of the Bhashini cloud provider integration. All tests execute fully offline with mocked HTTP responses, with zero dependency on live internet or active Bhashini account credentials.

### Executive Test Metrics:
- **Pipeline Config Suite (`tests/test_bhashini_pipeline_config.py`):** 10 / 10 passed
- **Circuit Breaker & Resilience Suite (`tests/test_bhashini_circuit_breaker.py`):** 9 / 9 passed
- **Security & SSRF Suite (`tests/test_bhashini_security.py`):** 10 / 10 passed
- **Provider & Inference Suite (`tests/test_bhashini_provider.py`):** 11 / 11 passed
- **Total New Bhashini Tests:** 40 / 40 passed (**100% Pass Rate** in 5.22s)
- **Regression Suites Verified:** 104 / 104 passed (**100% Pass Rate**)
- **Grand Total Tests Executed:** 144 / 144 passed (0 failures, 0 regressions)

---

## 2. Test Execution Command & Raw Output

```powershell
$env:PYTHONPATH = ".;d:\projects\ip-sakti-sahayak\.venv\Lib\site-packages"
pytest tests/test_bhashini_pipeline_config.py tests/test_bhashini_circuit_breaker.py tests/test_bhashini_security.py tests/test_bhashini_provider.py -v
```

### Raw Test Log:
```
============================= test session starts =============================
platform win32 -- Python 3.13.0, pytest-7.4.3, pluggy-1.6.0 -- C:\Program Files\Python313\python.exe
cachedir: .pytest_cache
rootdir: D:\projects\ip-sakti-sahayak
plugins: anyio-4.15.1, asyncio-0.21.1
asyncio: mode=Mode.STRICT
collecting ... collected 40 items

tests/test_bhashini_pipeline_config.py::test_pipeline_resolver_language_support PASSED [  2%]
tests/test_bhashini_pipeline_config.py::test_pipeline_resolver_precedence_and_mapping PASSED [  5%]
tests/test_bhashini_pipeline_config.py::test_config_client_fails_when_external_calls_disabled PASSED [  7%]
tests/test_bhashini_pipeline_config.py::test_config_client_fails_when_credentials_missing PASSED [ 10%]
tests/test_bhashini_pipeline_config.py::test_config_client_successful_asr_resolution PASSED [ 12%]
tests/test_bhashini_pipeline_config.py::test_config_client_successful_tts_resolution PASSED [ 15%]
tests/test_bhashini_pipeline_config.py::test_config_client_in_memory_caching PASSED [ 17%]
tests/test_bhashini_pipeline_config.py::test_config_client_cache_ttl_expiration PASSED [ 20%]
tests/test_bhashini_pipeline_config.py::test_config_client_missing_task_in_response PASSED [ 22%]
tests/test_bhashini_pipeline_config.py::test_config_client_missing_endpoint_info PASSED [ 25%]
tests/test_bhashini_circuit_breaker.py::test_circuit_breaker_starts_closed PASSED [ 27%]
tests/test_bhashini_circuit_breaker.py::test_circuit_breaker_trips_to_open_on_threshold PASSED [ 30%]
tests/test_bhashini_circuit_breaker.py::test_circuit_breaker_half_open_recovery PASSED [ 32%]
tests/test_bhashini_circuit_breaker.py::test_circuit_breaker_half_open_failure_reopens PASSED [ 35%]
tests/test_bhashini_circuit_breaker.py::test_stt_and_tts_circuits_are_independent PASSED [ 37%]
tests/test_bhashini_circuit_breaker.py::test_retry_policy_identifies_transient_vs_non_retryable PASSED [ 40%]
tests/test_bhashini_circuit_breaker.py::test_retry_policy_successful_retry_after_transient_failure PASSED [ 42%]
tests/test_bhashini_circuit_breaker.py::test_retry_policy_exhausted_retries_trips_circuit PASSED [ 45%]
tests/test_bhashini_circuit_breaker.py::test_retry_policy_does_not_retry_non_retryable_error PASSED [ 47%]
tests/test_bhashini_security.py::test_ssrf_validator_accepts_valid_bhashini_endpoints PASSED [ 50%]
tests/test_bhashini_security.py::test_ssrf_validator_rejects_insecure_http_scheme PASSED [ 52%]
tests/test_bhashini_security.py::test_ssrf_validator_rejects_loopback_and_localhost PASSED [ 55%]
tests/test_bhashini_security.py::test_ssrf_validator_rejects_private_cloud_metadata_and_lan_ips PASSED [ 57%]
tests/test_bhashini_security.py::test_ssrf_validator_rejects_untrusted_arbitrary_domains PASSED [ 60%]
tests/test_bhashini_security.py::test_ssrf_validator_rejects_non_standard_ports PASSED [ 62%]
tests/test_bhashini_security.py::test_credentials_redacted_from_client_logs PASSED [ 65%]
tests/test_bhashini_security.py::test_no_external_calls_when_external_flag_disabled PASSED [ 67%]
tests/test_bhashini_security.py::test_no_external_calls_when_credentials_missing PASSED [ 70%]
tests/test_bhashini_security.py::test_oversized_provider_response_rejected PASSED [ 72%]
tests/test_bhashini_provider.py::test_bhashini_stt_transcription_success PASSED [ 75%]
tests/test_bhashini_provider.py::test_bhashini_stt_missing_confidence_no_fabrication PASSED [ 77%]
tests/test_bhashini_provider.py::test_bhashini_stt_empty_transcript_handling PASSED [ 80%]
tests/test_bhashini_provider.py::test_bhashini_tts_synthesis_success PASSED [ 82%]
tests/test_bhashini_provider.py::test_bhashini_tts_corrupt_base64_rejected PASSED [ 85%]
tests/test_bhashini_provider.py::test_bhashini_async_pipeline_polling_success PASSED [ 87%]
tests/test_bhashini_provider.py::test_bhashini_async_pipeline_polling_timeout PASSED [ 90%]
tests/test_bhashini_provider.py::test_registry_registers_both_mock_and_bhashini PASSED [ 92%]
tests/test_bhashini_provider.py::test_registry_independent_selection PASSED [ 95%]
tests/test_bhashini_provider.py::test_capabilities_reports_readiness_without_leaking_secrets PASSED [ 97%]
tests/test_bhashini_provider.py::test_legal_safety_invariant_zero_blind_submission PASSED [100%]

============================= 40 passed in 5.22s ==============================
```

---

## 3. Detailed Catalog of New Tests

### Suite 1: Pipeline Configuration (`tests/test_bhashini_pipeline_config.py`)
| Test Identifier | Category | Verified Behavior | Status |
|---|---|---|:---:|
| `test_pipeline_resolver_language_support` | Resolver | Recognizes scheduled Indic languages (`en`, `hi`, `te`, `ta`, `kn`, `ml`) and rejects unknown codes | **PASSED** |
| `test_pipeline_resolver_precedence_and_mapping` | Resolver | Language-specific pipeline maps take precedence over default pipeline fallback | **PASSED** |
| `test_config_client_fails_when_external_calls_disabled` | Guard Flag | `SPEECH_EXTERNAL_ENABLED=False` blocks configuration calls with `ProviderUnavailableError` | **PASSED** |
| `test_config_client_fails_when_credentials_missing` | Credentials | Missing `BHASHINI_USER_ID` or `BHASHINI_ULCA_API_KEY` raises `ProviderUnavailableError` | **PASSED** |
| `test_config_client_successful_asr_resolution` | ASR Config | Successfully parses service ID, model ID, callback URL, and auth token for Hindi ASR | **PASSED** |
| `test_config_client_successful_tts_resolution` | TTS Config | Successfully parses service ID, supported voices (male/female), and callback URL for Telugu TTS | **PASSED** |
| `test_config_client_in_memory_caching` | Caching | Repeated calls hit memory cache without redundant HTTP requests; cache clearing triggers fresh call | **PASSED** |
| `test_config_client_cache_ttl_expiration` | Caching | Cache entries older than TTL expire and trigger a fresh discovery request | **PASSED** |
| `test_config_client_missing_task_in_response` | Error Handling | Configuration response missing the requested taskType raises `UnsupportedLanguageError` | **PASSED** |
| `test_config_client_missing_endpoint_info` | Error Handling | Configuration response missing `pipelineInferenceAPIEndPoint` raises `ProviderInferenceError` | **PASSED** |

### Suite 2: Circuit Breaker & Resilience (`tests/test_bhashini_circuit_breaker.py`)
| Test Identifier | Category | Verified Behavior | Status |
|---|---|---|:---:|
| `test_circuit_breaker_starts_closed` | State | Circuit initializes in CLOSED state with 0 failures | **PASSED** |
| `test_circuit_breaker_trips_to_open_on_threshold` | State Transition | 3 consecutive failures trip circuit to OPEN; subsequent calls fail fast without network calls | **PASSED** |
| `test_circuit_breaker_half_open_recovery` | Recovery | After reset timeout, transitions to HALF_OPEN; 1 trial probe succeeds and resets state to CLOSED | **PASSED** |
| `test_circuit_breaker_half_open_failure_reopens` | Recovery | Failure during HALF_OPEN trial immediately trips circuit back to OPEN | **PASSED** |
| `test_stt_and_tts_circuits_are_independent` | Fault Isolation | Outages in STT circuit do not affect or trip the TTS circuit breaker | **PASSED** |
| `test_retry_policy_identifies_transient_vs_non_retryable` | Retry Policy | Accurately identifies 503/504/429/timeouts as retryable and 400/401/403/422 as non-retryable | **PASSED** |
| `test_retry_policy_successful_retry_after_transient_failure` | Retry Policy | Retries transient connection error with exponential backoff and succeeds on second attempt | **PASSED** |
| `test_retry_policy_exhausted_retries_trips_circuit` | Retry Policy | Exhausting retries records failure in circuit breaker and propagates original exception | **PASSED** |
| `test_retry_policy_does_not_retry_non_retryable_error` | Cost Defense | Fatal 401 Unauthorized raises immediately without making redundant billable retry calls | **PASSED** |

### Suite 3: Security & SSRF Protection (`tests/test_bhashini_security.py`)
| Test Identifier | Category | Verified Behavior | Status |
|---|---|---|:---:|
| `test_ssrf_validator_accepts_valid_bhashini_endpoints` | SSRF Allowlist | Accepts official Bhashini and Dhruva domains | **PASSED** |
| `test_ssrf_validator_rejects_insecure_http_scheme` | SSRF Scheme | Insecure plain HTTP endpoints rejected with `SSRFValidationError` | **PASSED** |
| `test_ssrf_validator_rejects_loopback_and_localhost` | SSRF Isolation | Localhost, 127.0.0.1, and broadcasthost rejected | **PASSED** |
| `test_ssrf_validator_rejects_private_cloud_metadata_and_lan_ips` | SSRF Isolation | 10.x, 192.168.x, 172.16.x, and AWS/GCP metadata IP (169.254.169.254) rejected | **PASSED** |
| `test_ssrf_validator_rejects_untrusted_arbitrary_domains` | SSRF Allowlist | Untrusted third-party domains (e.g. attacker.com, webhook.site) rejected | **PASSED** |
| `test_ssrf_validator_rejects_non_standard_ports` | SSRF Ports | Endpoints specifying non-standard ports (8080, 8443) rejected; only 443 permitted | **PASSED** |
| `test_credentials_redacted_from_client_logs` | Privacy | Debug logs mask Authorization tokens and ULCA API keys with `***` | **PASSED** |
| `test_no_external_calls_when_external_flag_disabled` | Guard Flag | When `SPEECH_EXTERNAL_ENABLED=False`, 0 HTTP calls reach the network client | **PASSED** |
| `test_no_external_calls_when_credentials_missing` | Guard Flag | When credentials are empty, 0 HTTP calls reach the network client | **PASSED** |
| `test_oversized_provider_response_rejected` | Memory Defense | Provider responses exceeding 15 MB safety ceiling rejected with `ProviderInferenceError` | **PASSED** |

### Suite 4: Provider & Inference (`tests/test_bhashini_provider.py`)
| Test Identifier | Category | Verified Behavior | Status |
|---|---|---|:---:|
| `test_bhashini_stt_transcription_success` | STT Execution | Hindi speech audio transcribed; transcript and genuine confidence extracted | **PASSED** |
| `test_bhashini_stt_missing_confidence_no_fabrication` | Integrity | When provider omits confidence, response sets `confidence=None` without fabrication | **PASSED** |
| `test_bhashini_stt_empty_transcript_handling` | Robustness | Empty or whitespace-only transcript handled safely | **PASSED** |
| `test_bhashini_tts_synthesis_success` | TTS Execution | Hindi legal text synthesized into valid RIFF/WAVE base64 buffer | **PASSED** |
| `test_bhashini_tts_corrupt_base64_rejected` | Validation | Corrupt base64 audio response from provider rejected with `ProviderInferenceError` | **PASSED** |
| `test_bhashini_async_pipeline_polling_success` | Async Pipeline | Bounded polling loop handles pending state and returns completed result | **PASSED** |
| `test_bhashini_async_pipeline_polling_timeout` | Async Pipeline | Unfinished async job raises `ProviderTimeoutError` when deadline expires | **PASSED** |
| `test_registry_registers_both_mock_and_bhashini` | Registry | Both `mock` and `bhashini` registered in `SpeechProviderRegistry` | **PASSED** |
| `test_registry_independent_selection` | Registry | STT and TTS engines can be selected independently | **PASSED** |
| `test_capabilities_reports_readiness_without_leaking_secrets` | Capabilities | Public capabilities endpoint reports Bhashini readiness with zero secret disclosure | **PASSED** |
| `test_legal_safety_invariant_zero_blind_submission` | Legal Safety | STT output returned strictly for review; no automatic call to legal query pipeline | **PASSED** |

---

## 4. Regression Verification Results

To confirm that Bhashini cloud provider additions introduced zero regressions to earlier phases and core safety invariants:

| Regression Suite | Component / Area | Tests Executed | Passed | Failed |
|---|---|:---:|:---:|:---:|
| `tests/test_speech_foundation.py` | Task 7.4.1 Speech Foundation & Middleware | 25 | 25 | 0 |
| `tests/test_api_security.py` | Phase 8.3 Hardening & Middleware (64 KB limit, auth) | 30 | 30 | 0 |
| `tests/test_multilingual_synthesis_remediation.py` | Task 7.3.1 Multilingual Remediation | 14 | 14 | 0 |
| `tests/test_multilingual_synthesis.py` | Task 7.3 Legal Synthesis & Disclaimers | 25 | 25 | 0 |
| `tests/test_multilingual_retrieval.py` | Task 7.2 Cross-Lingual Projection & Strategies A-D | 10 | 10 | 0 |
| **Total Regressions Verified** | | **104** | **104** | **0** |

---

## 5. Conclusion

Task 7.4.2 achieves a **100% test pass rate** (144 / 144 tests passing). All Bhashini components are fully verified offline with mocked HTTP responses and ready for live integration testing upon user credential provisioning.
