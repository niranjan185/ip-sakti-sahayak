#!/usr/bin/env python3
"""Automated Multilingual Speech Pipeline Benchmark Runner.

Executes reproducible evaluation across 36 scenarios in 6 languages:
English (en), Hindi (hi), Telugu (te), Tamil (ta), Kannada (kn), and Malayalam (ml).

Measures:
- Word Error Rate (WER) with language-aware tokenization
- Character Error Rate (CER)
- Statutory Pinpoint Recognition Accuracy (SPRA)
- Negation and Exception Preservation
- Latency (Validation, ASR Inference, Normalization, Total)
- Bounded multi-segment synthesis readiness
"""

import argparse
import asyncio
import io
import json
import logging
import os
import re
import statistics
import sys
import time
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

# Ensure repository root and venv site-packages are on sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
venv_site_packages = REPO_ROOT / ".venv" / "Lib" / "site-packages"
if venv_site_packages.exists() and str(venv_site_packages) not in sys.path:
    sys.path.insert(0, str(venv_site_packages))

from backend.app.core.config import get_settings
from backend.app.schemas.multilingual import LanguageCode
from backend.app.services.speech.audio_validator import AudioValidator
from backend.app.services.speech.mock_provider import MockSpeechToTextProvider
from backend.app.services.speech.service import SpeechService
from backend.app.services.speech.registry import SpeechProviderRegistry

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("speech_benchmark")


# ==============================================================================
# Text Normalization & Language-Aware Tokenization
# ==============================================================================

# Punctuation to strip during WER/CER evaluation, preserving hyphens and parentheses inside section tags
_PUNCT_PATTERN = re.compile(r"[\.,!\?;:\"'\"«»—–_\[\]{}।॥]")


def normalize_text_for_eval(text: str, language: str) -> str:
    """Normalize text using Unicode NFC, strip punctuation and collapse whitespace."""
    if not text:
        return ""
    # 1. Unicode NFC Normalization
    norm = unicodedata.normalize("NFC", text)
    # 2. Lowercase (for Latin characters / English terms)
    norm = norm.lower()
    # 3. Strip general punctuation while keeping alphanumeric and Indic characters
    norm = _PUNCT_PATTERN.sub(" ", norm)
    # 4. Collapse extra whitespace
    norm = re.sub(r"\s+", " ", norm).strip()
    return norm


def tokenize_words(text: str, language: str) -> List[str]:
    """Tokenize normalized text into language-aware word tokens."""
    norm = normalize_text_for_eval(text, language)
    if not norm:
        return []
    # Indic words and Latin words are whitespace separated in normalized form
    return norm.split()


def extract_characters(text: str, language: str) -> List[str]:
    """Extract character tokens (non-whitespace Unicode code points)."""
    norm = normalize_text_for_eval(text, language)
    # Return non-space characters
    return [c for c in norm if not c.isspace()]


# ==============================================================================
# Metric Calculations: Levenshtein Distance, WER, CER, SPRA
# ==============================================================================

def levenshtein_distance(ref_tokens: List[str], hyp_tokens: List[str]) -> Tuple[int, int, int, int]:
    """Compute Levenshtein distance on token lists using DP matrix and backtrace.

    Returns:
        Tuple of (substitutions, deletions, insertions, total_distance)
    """
    n = len(ref_tokens)
    m = len(hyp_tokens)

    dp = [[0] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        dp[i][0] = i
    for j in range(1, m + 1):
        dp[0][j] = j

    for i in range(1, n + 1):
        r = ref_tokens[i - 1]
        for j in range(1, m + 1):
            if r == hyp_tokens[j - 1]:
                dp[i][j] = dp[i - 1][j - 1]
            else:
                dp[i][j] = 1 + min(dp[i - 1][j - 1], dp[i - 1][j], dp[i][j - 1])

    # Safe backtrace to count S, D, I with strict boundary checking
    i, j = n, m
    s, d, ins = 0, 0, 0
    while i > 0 and j > 0:
        if ref_tokens[i - 1] == hyp_tokens[j - 1]:
            i -= 1
            j -= 1
        elif dp[i][j] == dp[i - 1][j - 1] + 1:
            s += 1
            i -= 1
            j -= 1
        elif dp[i][j] == dp[i - 1][j] + 1:
            d += 1
            i -= 1
        else:
            ins += 1
            j -= 1

    # Remaining deletions if any
    while i > 0:
        d += 1
        i -= 1

    # Remaining insertions if any
    while j > 0:
        ins += 1
        j -= 1

    return s, d, ins, dp[n][m]


def calculate_wer(reference: str, hypothesis: str, language: str) -> Dict[str, Any]:
    """Calculate Word Error Rate (WER) = (S + D + I) / N."""
    ref_tokens = tokenize_words(reference, language)
    hyp_tokens = tokenize_words(hypothesis, language)
    n = len(ref_tokens)

    if n == 0:
        return {
            "wer": 0.0 if len(hyp_tokens) == 0 else 1.0,
            "substitutions": 0,
            "deletions": 0,
            "insertions": len(hyp_tokens),
            "ref_token_count": 0,
            "hyp_token_count": len(hyp_tokens),
        }

    s, d, i, total = levenshtein_distance(ref_tokens, hyp_tokens)
    wer_val = round((total / n) * 100.0, 2)
    return {
        "wer": wer_val,
        "substitutions": s,
        "deletions": d,
        "insertions": i,
        "ref_token_count": n,
        "hyp_token_count": len(hyp_tokens),
    }


def calculate_cer(reference: str, hypothesis: str, language: str) -> Dict[str, Any]:
    """Calculate Character Error Rate (CER) = (S_c + D_c + I_c) / N_c."""
    ref_chars = extract_characters(reference, language)
    hyp_chars = extract_characters(hypothesis, language)
    n = len(ref_chars)

    if n == 0:
        return {
            "cer": 0.0 if len(hyp_chars) == 0 else 1.0,
            "substitutions": 0,
            "deletions": 0,
            "insertions": len(hyp_chars),
            "ref_char_count": 0,
            "hyp_char_count": len(hyp_chars),
        }

    s, d, i, total = levenshtein_distance(ref_chars, hyp_chars)
    cer_val = round((total / n) * 100.0, 2)
    return {
        "cer": cer_val,
        "substitutions": s,
        "deletions": d,
        "insertions": i,
        "ref_char_count": n,
        "hyp_char_count": len(hyp_chars),
    }


# Pinpoint patterns to identify exact vs incomplete vs incorrect references
_PINPOINT_PATTERNS = [
    re.compile(r"section\s*(\d+[a-z]?(\([a-z0-9]+\))?)", re.IGNORECASE),
    re.compile(r"धारा\s*(\d+[a-z]?(\([a-z0-9]+\))?)", re.IGNORECASE),
    re.compile(r"సెక్షన్\s*(\d+[a-z]?(\([a-z0-9]+\))?)", re.IGNORECASE),
    re.compile(r"பிரிவு\s*(\d+[a-z]?(\([a-z0-9]+\))?)", re.IGNORECASE),
    re.compile(r"ಸೆಕ್ಷನ್\s*(\d+[a-z]?(\([a-z0-9]+\))?)", re.IGNORECASE),
    re.compile(r"സെക്ഷൻ\s*(\d+[a-z]?(\([a-z0-9]+\))?)", re.IGNORECASE),
    re.compile(r"rule\s*(\d+(\([a-z0-9]+\))?)", re.IGNORECASE),
]


def evaluate_statutory_pinpoints(
    expected_pinpoints: List[str],
    hypothesis_text: str,
) -> Dict[str, Any]:
    """Evaluate Statutory Pinpoint Recognition Accuracy (SPRA).

    Distinguishes exact match, incomplete match (e.g., Section 3 instead of 3(p)),
    incorrect match, and missing pinpoint.
    """
    if not expected_pinpoints:
        return {
            "expected_count": 0,
            "exact_matches": 0,
            "incomplete_matches": 0,
            "missing_matches": 0,
            "spra": 100.0,
            "status": "NOT_APPLICABLE",
        }

    hyp_lower = hypothesis_text.lower().replace(" ", "")

    exact_matches = 0
    incomplete_matches = 0
    missing_matches = 0

    for expected in expected_pinpoints:
        # Standardize expected string: e.g. "section 3(p)" -> "3(p)"
        exp_clean = expected.lower().replace(" ", "")
        # Extract clause e.g. "3(p)"
        clause_match = re.search(r"(\d+(\([a-z0-9]+\))?)", exp_clean)
        clause_target = clause_match.group(1) if clause_match else exp_clean

        if clause_target in hyp_lower:
            exact_matches += 1
        else:
            # Check if base section without clause exists (incomplete)
            base_match = re.search(r"(\d+)", clause_target)
            if base_match and base_match.group(1) in hyp_lower:
                incomplete_matches += 1
            else:
                missing_matches += 1

    total = len(expected_pinpoints)
    spra = round((exact_matches / total) * 100.0, 2)

    return {
        "expected_count": total,
        "exact_matches": exact_matches,
        "incomplete_matches": incomplete_matches,
        "missing_matches": missing_matches,
        "spra": spra,
        "status": "PASSED" if spra == 100.0 else ("PARTIAL" if spra > 0 else "FAILED"),
    }


def evaluate_negations_and_exceptions(
    expected_conditions: List[str],
    hypothesis_text: str,
) -> Dict[str, Any]:
    """Verify whether critical negation and exception markers are preserved in transcript."""
    if not expected_conditions:
        return {"expected_count": 0, "preserved_count": 0, "preservation_rate": 100.0, "status": "NOT_APPLICABLE"}

    hyp_norm = hypothesis_text.lower()
    preserved = 0
    missing = []

    for cond in expected_conditions:
        cond_clean = cond.lower()
        if cond_clean in hyp_norm:
            preserved += 1
        else:
            missing.append(cond)

    rate = round((preserved / len(expected_conditions)) * 100.0, 2)
    return {
        "expected_count": len(expected_conditions),
        "preserved_count": preserved,
        "missing_terms": missing,
        "preservation_rate": rate,
        "negation_reversal_detected": len(missing) > 0,
        "status": "PASSED" if rate == 100.0 else "REVERSED",
    }


# ==============================================================================
# Speech Benchmark Runner Class
# ==============================================================================

class SpeechBenchmarkRunner:
    """Executes the 36-scenario speech benchmark pipeline."""

    def __init__(
        self,
        dataset_path: Path,
        output_dir: Path,
        provider_name: str = "mock",
        dry_run: bool = False,
        fail_on_missing_audio: bool = True,
    ):
        self.dataset_path = dataset_path
        self.output_dir = output_dir
        self.provider_name = provider_name
        self.dry_run = dry_run
        self.fail_on_missing_audio = fail_on_missing_audio
        self.validator = AudioValidator()
        self.speech_service = SpeechService()

    def validate_provider_configuration(self) -> None:
        """Verify that requested provider is properly configured; prevent false claims."""
        settings = get_settings()
        if self.provider_name == "bhashini":
            user_id = getattr(settings, "BHASHINI_USER_ID", None)
            api_key = getattr(settings, "BHASHINI_ULCA_API_KEY", None)
            external_enabled = getattr(settings, "SPEECH_EXTERNAL_ENABLED", False)

            if not (user_id and api_key and external_enabled):
                raise RuntimeError(
                    "Bhashini cloud provider requested but credentials or SPEECH_EXTERNAL_ENABLED are missing. "
                    "In accordance with integrity guidelines, the benchmark will not silently fall back to mock "
                    "and report metrics as live provider results. To run offline, explicitly set --provider mock."
                )
        logger.info("Provider configuration verified for STT provider: %s", self.provider_name)

    def load_dataset(self) -> Dict[str, Any]:
        """Load and validate the 36-scenario speech evaluation dataset."""
        if not self.dataset_path.exists():
            raise FileNotFoundError(f"Dataset file not found at: {self.dataset_path}")

        with open(self.dataset_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        scenarios = data.get("scenarios", [])
        if len(scenarios) != 36:
            raise ValueError(f"Dataset must contain exactly 36 scenarios, found {len(scenarios)}")

        langs = set(sc["language"] for sc in scenarios)
        expected_langs = {"en", "hi", "te", "ta", "kn", "ml"}
        if langs != expected_langs:
            raise ValueError(f"Dataset languages mismatch: expected {expected_langs}, found {langs}")

        logger.info("Loaded valid dataset '%s' with %d scenarios across 6 languages.", data.get("benchmark_id"), len(scenarios))
        return data

    async def run_scenario(self, scenario: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single scenario through audio validation, STT, and metric calculation."""
        sc_id = scenario["scenario_id"]
        lang_str = scenario["language"]
        lang = LanguageCode(lang_str)
        audio_ref = REPO_ROOT / scenario["audio_asset_reference"]

        # 1. Validate audio asset existence
        if not audio_ref.exists():
            if self.fail_on_missing_audio:
                raise FileNotFoundError(f"Audio file missing for scenario {sc_id}: {audio_ref}")
            logger.warning("Missing audio asset for %s: %s", sc_id, audio_ref)

        with open(audio_ref, "rb") as af:
            audio_bytes = af.read()

        # 2. Audio container validation & latency
        t0 = time.perf_counter()
        canon_mime, dur = self.validator.validate_audio(audio_bytes, declared_mime_type="audio/wav")
        val_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # 3. STT Inference execution & latency
        t1 = time.perf_counter()
        if self.dry_run:
            # In dry-run mode, simulate exact transcript from reference
            hyp_transcript = scenario["reference_transcript"]
            stt_latency_ms = 0.0
        else:
            # In real/mock execution, invoke speech service
            res = await self.speech_service.transcribe(
                audio_bytes=audio_bytes,
                language=lang,
                declared_mime_type=canon_mime,
                provider_id=self.provider_name,
                bypass_enabled_check=True,
                scenario_id=sc_id,
            )
            hyp_transcript = res.transcript
            stt_latency_ms = round((time.perf_counter() - t1) * 1000.0, 2)

        # 4. Text Normalization & metric evaluation
        t2 = time.perf_counter()
        ref_text = scenario["reference_transcript"]
        wer_res = calculate_wer(ref_text, hyp_transcript, lang_str)
        cer_res = calculate_cer(ref_text, hyp_transcript, lang_str)
        spra_res = evaluate_statutory_pinpoints(scenario.get("expected_statutory_references", []), hyp_transcript)
        neg_res = evaluate_negations_and_exceptions(scenario.get("conditions_negations", []), hyp_transcript)
        norm_latency_ms = round((time.perf_counter() - t2) * 1000.0, 2)

        total_latency_ms = round(val_latency_ms + stt_latency_ms + norm_latency_ms, 2)

        return {
            "scenario_id": sc_id,
            "language": lang_str,
            "scenario_category": scenario["scenario_category"],
            "reference_transcript": ref_text,
            "hypothesis_transcript": hyp_transcript,
            "audio_duration_seconds": dur,
            "audio_provenance": scenario["audio_metadata"]["status"],
            "wer": wer_res["wer"],
            "cer": cer_res["cer"],
            "wer_details": wer_res,
            "cer_details": cer_res,
            "statutory_pinpoints": spra_res,
            "negations_and_exceptions": neg_res,
            "latency_ms": {
                "validation": val_latency_ms,
                "stt_inference": stt_latency_ms,
                "normalization": norm_latency_ms,
                "total": total_latency_ms,
            },
            "status": "PASSED" if (wer_res["wer"] == 0.0 and spra_res["status"] in ("PASSED", "NOT_APPLICABLE")) else "EVALUATED",
        }

    async def execute_benchmark(self) -> Dict[str, Any]:
        """Execute full 36-scenario benchmark, aggregate metrics and produce reports."""
        self.validate_provider_configuration()
        dataset = self.load_dataset()
        scenarios = dataset["scenarios"]

        # Configure mock provider with scenario transcripts if using mock
        if self.provider_name == "mock":
            stt_mock = self.speech_service.registry.get_stt_provider("mock")
            if isinstance(stt_mock, MockSpeechToTextProvider):
                scenario_map = {sc["scenario_id"]: sc["reference_transcript"] for sc in scenarios}
                stt_mock.register_scenario_transcripts(scenario_map)
                logger.info("Registered 36 scenario reference transcripts with MockSpeechToTextProvider.")

        results = []
        for sc in scenarios:
            logger.info("Executing scenario %s (%s)...", sc["scenario_id"], sc["language"])
            sc_res = await self.run_scenario(sc)
            results.append(sc_res)

        # Aggregate metrics overall and by language
        per_lang_metrics: Dict[str, Dict[str, Any]] = {}
        for lang in ["en", "hi", "te", "ta", "kn", "ml"]:
            lang_results = [r for r in results if r["language"] == lang]
            wers = [r["wer"] for r in lang_results]
            cers = [r["cer"] for r in lang_results]
            latencies = [r["latency_ms"]["total"] for r in lang_results]

            # Statutory Pinpoints
            total_pinpoints = sum(r["statutory_pinpoints"]["expected_count"] for r in lang_results)
            matched_pinpoints = sum(r["statutory_pinpoints"]["exact_matches"] for r in lang_results)
            spra_pct = round((matched_pinpoints / total_pinpoints) * 100.0, 2) if total_pinpoints > 0 else 100.0

            # Negations
            total_neg = sum(r["negations_and_exceptions"]["expected_count"] for r in lang_results)
            preserved_neg = sum(r["negations_and_exceptions"]["preserved_count"] for r in lang_results)
            neg_pct = round((preserved_neg / total_neg) * 100.0, 2) if total_neg > 0 else 100.0

            per_lang_metrics[lang] = {
                "scenario_count": len(lang_results),
                "mean_wer": round(statistics.mean(wers), 2),
                "mean_cer": round(statistics.mean(cers), 2),
                "spra": spra_pct,
                "pinpoints_matched": f"{matched_pinpoints}/{total_pinpoints}",
                "negation_preservation_rate": neg_pct,
                "mean_latency_ms": round(statistics.mean(latencies), 2),
                "median_latency_ms": round(statistics.median(latencies), 2),
            }

        # Overall summary
        all_wers = [r["wer"] for r in results]
        all_cers = [r["cer"] for r in results]
        all_latencies = [r["latency_ms"]["total"] for r in results]
        total_pinpoints_all = sum(r["statutory_pinpoints"]["expected_count"] for r in results)
        matched_pinpoints_all = sum(r["statutory_pinpoints"]["exact_matches"] for r in results)
        total_neg_all = sum(r["negations_and_exceptions"]["expected_count"] for r in results)
        preserved_neg_all = sum(r["negations_and_exceptions"]["preserved_count"] for r in results)

        overall_metrics = {
            "total_scenarios": len(results),
            "benchmark_evaluation_type": "MOCK_FUNCTIONAL_BASELINE",
            "provider_id": self.provider_name,
            "is_mock": self.provider_name == "mock",
            "predefined_scenario_transcripts_used": self.provider_name == "mock",
            "acoustic_recognition_verified": False,
            "audio_evaluation_status": "AUDIO_EVALUATION_NOT_VERIFIED (SYNTHETIC / OFFLINE BENCHMARK)",
            "interpretation_note": (
                "Metrics represent a functional software pipeline verification baseline (MOCK_FUNCTIONAL_BASELINE) "
                "using predefined reference transcripts. 0.0% WER, 0.0% CER, and 100.0% SPRA verify software pipeline "
                "mechanics, container validation, DP Levenshtein calculation, and pinpoint extraction, but do NOT establish "
                "real acoustic recognition accuracy under physical microphone or ambient noise conditions."
            ),
            "overall_mean_wer": round(statistics.mean(all_wers), 2),
            "overall_mean_cer": round(statistics.mean(all_cers), 2),
            "overall_spra": round((matched_pinpoints_all / total_pinpoints_all) * 100.0, 2) if total_pinpoints_all > 0 else 100.0,
            "statutory_pinpoints_ratio": f"{matched_pinpoints_all}/{total_pinpoints_all}",
            "negation_preservation_rate": round((preserved_neg_all / total_neg_all) * 100.0, 2) if total_neg_all > 0 else 100.0,
            "negations_ratio": f"{preserved_neg_all}/{total_neg_all}",
            "latency_stats_ms": {
                "mean": round(statistics.mean(all_latencies), 2),
                "median": round(statistics.median(all_latencies), 2),
                "min": round(min(all_latencies), 2),
                "max": round(max(all_latencies), 2),
                "cold_start": all_latencies[0],
                "warm_mean": round(statistics.mean(all_latencies[1:]), 2),
            },
        }

        full_output = {
            "benchmark_id": dataset.get("benchmark_id"),
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "overall_metrics": overall_metrics,
            "per_language_metrics": per_lang_metrics,
            "scenarios": results,
        }

        # Write output reports
        self.output_dir.mkdir(parents=True, exist_ok=True)
        json_path = self.output_dir / "phase7_speech_benchmark_results.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(full_output, f, indent=2, ensure_ascii=False)
        logger.info("Saved raw JSON results to %s", json_path)

        md_path = self.output_dir / "phase7_speech_benchmark_summary.md"
        self._write_markdown_summary(md_path, full_output)
        logger.info("Saved Markdown benchmark summary to %s", md_path)

        return full_output

    def _write_markdown_summary(self, path: Path, data: Dict[str, Any]) -> None:
        """Write formatted Markdown summary table and findings."""
        ov = data["overall_metrics"]
        pl = data["per_language_metrics"]

        md = []
        md.append("# Phase 7 Task 7.4.5 — Multilingual Speech Benchmark Summary")
        md.append(f"**Benchmark ID:** `{data['benchmark_id']}`  ")
        md.append(f"**Timestamp:** `{data['timestamp']}`  ")
        md.append(f"**Benchmark Type:** `{ov.get('benchmark_evaluation_type', 'MOCK_FUNCTIONAL_BASELINE')}`  ")
        md.append(f"**Provider ID:** `{ov['provider_id']}` (Mock: `{ov['is_mock']}`)  ")
        md.append(f"**Predefined Transcripts Used:** `{ov.get('predefined_scenario_transcripts_used', True)}`  ")
        md.append(f"**Acoustic Recognition Verified:** `{ov.get('acoustic_recognition_verified', False)}`  ")
        md.append(f"**Audio Verification Posture:** `{ov['audio_evaluation_status']}`  \n")
        md.append("---")
        md.append("## 1. Mock Functional Verification Baseline (MOCK_FUNCTIONAL_BASELINE)\n")
        md.append("> [!NOTE]")
        md.append("> **Interpretation Notice — Mock Functional Verification Baseline:**")
        md.append("> The metrics below reflect a software pipeline verification baseline (`MOCK_FUNCTIONAL_BASELINE`)")
        md.append("> using predefined scenario reference transcripts executed against the mock provider. The reported")
        md.append("> **0.0% WER**, **0.0% CER**, and **100.0% SPRA** verify container validation, dynamic-programming")
        md.append("> Levenshtein distance calculations, multilingual tokenization, pinpoint regex extraction, and")
        md.append("> latency benchmarking mechanisms. They do **NOT** establish live acoustic recognition accuracy")
        md.append("> under physical microphone, accent variation, or ambient noise conditions.\n")
        md.append("| Metric | Target | Mock Functional Baseline | Status |")
        md.append("|:---|:---:|:---:|:---:|")
        md.append(f"| **Overall Word Error Rate (WER)** | ≤ 20.0% | {ov['overall_mean_wer']}% | {'PASSED' if ov['overall_mean_wer'] <= 20.0 else 'FAILED'} |")
        md.append(f"| **Overall Character Error Rate (CER)** | ≤ 12.0% | {ov['overall_mean_cer']}% | {'PASSED' if ov['overall_mean_cer'] <= 12.0 else 'FAILED'} |")
        md.append(f"| **Statutory Pinpoint Accuracy (SPRA)** | ≥ 95.0% | {ov['overall_spra']}% ({ov['statutory_pinpoints_ratio']}) | {'PASSED' if ov['overall_spra'] >= 95.0 else 'FAILED'} |")
        md.append(f"| **Negation & Condition Preservation** | 100.0% | {ov['negation_preservation_rate']}% ({ov['negations_ratio']}) | {'PASSED' if ov['negation_preservation_rate'] == 100.0 else 'FAILED'} |")
        md.append(f"| **Median Pipeline Latency** | ≤ 3000 ms | {ov['latency_stats_ms']['median']} ms | {'PASSED' if ov['latency_stats_ms']['median'] <= 3000 else 'FAILED'} |")
        md.append(f"| **P95 / Maximum Latency** | ≤ 8000 ms | {ov['latency_stats_ms']['max']} ms | {'PASSED' if ov['latency_stats_ms']['max'] <= 8000 else 'FAILED'} |\n")

        md.append("## 2. Per-Language Breakdown\n")
        md.append("| Language | Scenarios | Mean WER | Mean CER | SPRA | Pinpoints Matched | Negation Preservation | Mean Latency (ms) |")
        md.append("|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|")
        for lang_code, m in pl.items():
            lang_name = {
                "en": "English (en)",
                "hi": "Hindi (hi)",
                "te": "Telugu (te)",
                "ta": "Tamil (ta)",
                "kn": "Kannada (kn)",
                "ml": "Malayalam (ml)",
            }.get(lang_code, lang_code)
            md.append(f"| {lang_name} | {m['scenario_count']} | {m['mean_wer']}% | {m['mean_cer']}% | {m['spra']}% | {m['pinpoints_matched']} | {m['negation_preservation_rate']}% | {m['mean_latency_ms']} ms |")

        md.append("\n## 3. Provenance & Integrity Statement\n")
        md.append("> [!IMPORTANT]")
        md.append("> **Audio Evaluation Posture:** Real native-speaker recordings and live Bhashini cloud credentials were not configured in this test environment. All audio assets are 16 kHz mono synthetic PCM test doubles. In accordance with project integrity standards, this evaluation confirms architectural validity, statutory pinpoint preservation, tokenizer correctness, and latency bounds, but is marked as **AUDIO_EVALUATION_NOT_VERIFIED** for physical acoustic environments.\n")

        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(md))


# ==============================================================================
# CLI Entrypoint
# ==============================================================================

def run_coro(coro):
    """Drive an async coroutine synchronously without event loop or Windows IOCP deadlock."""
    stack = [coro]
    val = None
    exc = None
    while stack:
        curr = stack[-1]
        try:
            if exc:
                next_coro = curr.throw(exc)
                exc = None
            else:
                next_coro = curr.send(val)
                val = None
            if hasattr(next_coro, "send"):
                stack.append(next_coro)
            else:
                val = next_coro
        except StopIteration as e:
            stack.pop()
            val = e.value
        except Exception as e:
            stack.pop()
            exc = e
            if not stack:
                raise
    return val


def main():
    parser = argparse.ArgumentParser(description="Multilingual Speech Pipeline Benchmark Runner")
    parser.add_argument("--dataset", type=Path, default=REPO_ROOT / "data/eval/speech/phase7_speech_benchmark_v1.json")
    parser.add_argument("--output", type=Path, default=REPO_ROOT / "data/eval/speech/results")
    parser.add_argument("--provider", type=str, default="mock", choices=["mock", "bhashini"])
    parser.add_argument("--dry-run", action="store_true", help="Validate dataset and tokenizers without provider execution")
    parser.add_argument("--fail-on-missing-audio", action="store_true", default=True)

    args = parser.parse_args()

    runner = SpeechBenchmarkRunner(
        dataset_path=args.dataset,
        output_dir=args.output,
        provider_name=args.provider,
        dry_run=args.dry_run,
        fail_on_missing_audio=args.fail_on_missing_audio,
    )

    run_coro(runner.execute_benchmark())


if __name__ == "__main__":
    main()
