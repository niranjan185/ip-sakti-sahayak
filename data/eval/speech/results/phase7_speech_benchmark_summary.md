# Phase 7 Task 7.4.5 — Multilingual Speech Benchmark Summary
**Benchmark ID:** `phase7_speech_benchmark_v1`  
**Timestamp:** `2026-11-26T15:04:24Z`  
**Benchmark Type:** `MOCK_FUNCTIONAL_BASELINE`  
**Provider ID:** `mock` (Mock: `True`)  
**Predefined Transcripts Used:** `True`  
**Acoustic Recognition Verified:** `False`  
**Audio Verification Posture:** `AUDIO_EVALUATION_NOT_VERIFIED (SYNTHETIC / OFFLINE BENCHMARK)`  

---
## 1. Mock Functional Verification Baseline (MOCK_FUNCTIONAL_BASELINE)

> [!NOTE]
> **Interpretation Notice — Mock Functional Verification Baseline:**
> The metrics below reflect a software pipeline verification baseline (`MOCK_FUNCTIONAL_BASELINE`)
> using predefined scenario reference transcripts executed against the mock provider. The reported
> **0.0% WER**, **0.0% CER**, and **100.0% SPRA** verify container validation, dynamic-programming
> Levenshtein distance calculations, multilingual tokenization, pinpoint regex extraction, and
> latency benchmarking mechanisms. They do **NOT** establish live acoustic recognition accuracy
> under physical microphone, accent variation, or ambient noise conditions.

| Metric | Target | Mock Functional Baseline | Status |
|:---|:---:|:---:|:---:|
| **Overall Word Error Rate (WER)** | ≤ 20.0% | 0.0% | PASSED |
| **Overall Character Error Rate (CER)** | ≤ 12.0% | 0.0% | PASSED |
| **Statutory Pinpoint Accuracy (SPRA)** | ≥ 95.0% | 100.0% (19/19) | PASSED |
| **Negation & Condition Preservation** | 100.0% | 100.0% (25/25) | PASSED |
| **Median Pipeline Latency** | ≤ 3000 ms | 53.54 ms | PASSED |
| **P95 / Maximum Latency** | ≤ 8000 ms | 86.24 ms | PASSED |

## 2. Per-Language Breakdown

| Language | Scenarios | Mean WER | Mean CER | SPRA | Pinpoints Matched | Negation Preservation | Mean Latency (ms) |
|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| English (en) | 6 | 0.0% | 0.0% | 100.0% | 4/4 | 100.0% | 53.61 ms |
| Hindi (hi) | 6 | 0.0% | 0.0% | 100.0% | 3/3 | 100.0% | 50.19 ms |
| Telugu (te) | 6 | 0.0% | 0.0% | 100.0% | 3/3 | 100.0% | 63.1 ms |
| Tamil (ta) | 6 | 0.0% | 0.0% | 100.0% | 3/3 | 100.0% | 58.15 ms |
| Kannada (kn) | 6 | 0.0% | 0.0% | 100.0% | 3/3 | 100.0% | 50.66 ms |
| Malayalam (ml) | 6 | 0.0% | 0.0% | 100.0% | 3/3 | 100.0% | 49.48 ms |

## 3. Provenance & Integrity Statement

> [!IMPORTANT]
> **Audio Evaluation Posture:** Real native-speaker recordings and live Bhashini cloud credentials were not configured in this test environment. All audio assets are 16 kHz mono synthetic PCM test doubles. In accordance with project integrity standards, this evaluation confirms architectural validity, statutory pinpoint preservation, tokenizer correctness, and latency bounds, but is marked as **AUDIO_EVALUATION_NOT_VERIFIED** for physical acoustic environments.
