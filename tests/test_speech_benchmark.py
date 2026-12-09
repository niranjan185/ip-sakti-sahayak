"""Phase 7 Task 7.4.5 — Speech Benchmark, Metrics, and Governance Test Suite.

Validates:
1. 36-Scenario dataset schema, invariant declarations, and language coverage.
2. Audio asset container verification and metadata integrity.
3. Missing audio and corrupted audio detection.
4. Language-aware WER and CER calculation accuracy.
5. Indic script tokenization across Devanagari, Telugu, Tamil, Kannada, and Malayalam.
6. Statutory pinpoint recognition accuracy (SPRA) with incomplete/missing detection.
7. Negation and exception reversal detection.
8. Provider credential guarding (preventing silent fallback to mock).
9. Mock/live provider separation and audit transparency.
10. Domain-aware spoken disclaimer notices and review status tracking.
"""

import json
from pathlib import Path
import pytest

from backend.app.schemas.multilingual import LanguageCode
from backend.app.services.speech.audio_validator import AudioValidator
from backend.app.services.speech.exceptions import AudioValidationError
from backend.app.services.speech.mock_provider import MockSpeechToTextProvider
from backend.app.services.speech.spoken_disclaimers import SpokenDisclaimerService
from scripts.benchmark_speech_pipeline import (
    REPO_ROOT,
    SpeechBenchmarkRunner,
    calculate_cer,
    calculate_wer,
    evaluate_negations_and_exceptions,
    evaluate_statutory_pinpoints,
    extract_characters,
    levenshtein_distance,
    normalize_text_for_eval,
    run_coro,
    tokenize_words,
)

DATASET_PATH = REPO_ROOT / "data/eval/speech/phase7_speech_benchmark_v1.json"


# ==============================================================================
# 1. Dataset Schema & Invariant Tests
# ==============================================================================

def test_benchmark_dataset_schema_and_scenario_count():
    """Verify that dataset contains exactly 36 scenarios across 6 languages with all required fields."""
    assert DATASET_PATH.exists(), f"Benchmark dataset missing at {DATASET_PATH}"

    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data["benchmark_id"] == "phase7_speech_benchmark_v1"
    assert data["total_scenarios"] == 36
    scenarios = data["scenarios"]
    assert len(scenarios) == 36

    expected_langs = ["en", "hi", "te", "ta", "kn", "ml"]
    lang_counts = {l: 0 for l in expected_langs}

    required_keys = {
        "scenario_id",
        "language",
        "script",
        "scenario_category",
        "natural_spoken_query",
        "reference_transcript",
        "expected_normalized_transcript",
        "expected_legal_concepts",
        "expected_statutory_references",
        "expected_botanical_names",
        "expected_jurisdiction",
        "expected_abstention_behavior",
        "audio_asset_reference",
        "audio_metadata",
        "evaluation_notes",
    }

    seen_ids = set()
    for sc in scenarios:
        sc_id = sc["scenario_id"]
        assert sc_id not in seen_ids, f"Duplicate scenario ID: {sc_id}"
        seen_ids.add(sc_id)

        lang = sc["language"]
        assert lang in lang_counts, f"Unexpected language: {lang}"
        lang_counts[lang] += 1

        for key in required_keys:
            assert key in sc, f"Missing key '{key}' in scenario {sc_id}"

        # Check audio metadata keys
        meta = sc["audio_metadata"]
        assert meta["sampling_rate"] == 16000
        assert meta["format"] == "wav"
        assert meta["audio_type"] == "synthetic"
        assert meta["human_verified"] is False
        assert meta["status"] == "AUDIO_EVALUATION_NOT_VERIFIED"

    for lang, count in lang_counts.items():
        assert count == 6, f"Language {lang} has {count} scenarios, expected 6."


def test_audio_assets_exist_and_validate():
    """Verify that all 36 audio assets exist and pass deep WAV container validation."""
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    validator = AudioValidator()
    for sc in data["scenarios"]:
        audio_path = REPO_ROOT / sc["audio_asset_reference"]
        assert audio_path.exists(), f"Audio asset file missing: {audio_path}"

        audio_bytes = audio_path.read_bytes()
        assert len(audio_bytes) > 44, f"Audio file too small: {audio_path}"

        mime, duration = validator.validate_audio(audio_bytes, declared_mime_type="audio/wav")
        assert mime == "audio/wav"
        assert duration is not None
        assert 2.0 <= duration <= 10.0


def test_missing_audio_asset_raises_clear_error():
    """Verify that the runner raises FileNotFoundError when an audio file is missing."""
    runner = SpeechBenchmarkRunner(
        dataset_path=DATASET_PATH,
        output_dir=REPO_ROOT / "data/eval/speech/results",
        provider_name="mock",
        fail_on_missing_audio=True,
    )
    fake_scenario = {
        "scenario_id": "SP-FAKE-01",
        "language": "en",
        "audio_asset_reference": "data/eval/speech/audio/non_existent_audio.wav",
    }
    with pytest.raises(FileNotFoundError, match="Audio file missing"):
        run_coro(runner.run_scenario(fake_scenario))


def test_corrupt_audio_raises_validation_error():
    """Verify that corrupt or all-null audio payloads are caught by the audio validator."""
    validator = AudioValidator()
    # Payload of all null bytes
    null_bytes = b"\x00" * 1024
    with pytest.raises(AudioValidationError, match="contains only null bytes"):
        validator.validate_audio(null_bytes, declared_mime_type="audio/wav")


# ==============================================================================
# 2. Evaluation Metrics Tests (WER, CER, SPRA, Negations)
# ==============================================================================

def test_wer_calculation_exact_match():
    """WER should be exactly 0.0% when reference equals hypothesis."""
    ref = "Section 3(p) of the Patents Act excludes traditional knowledge"
    hyp = "Section 3(p) of the Patents Act excludes traditional knowledge"
    res = calculate_wer(ref, hyp, "en")
    assert res["wer"] == 0.0
    assert res["substitutions"] == 0
    assert res["deletions"] == 0
    assert res["insertions"] == 0


def test_wer_calculation_with_substitutions_deletions_insertions():
    """Test known edit distance scenarios for WER."""
    # 1. One substitution out of 4 words: 1 / 4 = 25%
    ref = "one two three four"
    hyp = "one two ten four"
    res = calculate_wer(ref, hyp, "en")
    assert res["wer"] == 25.0
    assert res["substitutions"] == 1

    # 2. One deletion out of 4 words: 1 / 4 = 25%
    hyp_del = "one two four"
    res_del = calculate_wer(ref, hyp_del, "en")
    assert res_del["wer"] == 25.0
    assert res_del["deletions"] == 1

    # 3. One insertion: 1 / 4 = 25%
    hyp_ins = "one two extra three four"
    res_ins = calculate_wer(ref, hyp_ins, "en")
    assert res_ins["wer"] == 25.0
    assert res_ins["insertions"] == 1


def test_cer_calculation():
    """Test Character Error Rate calculation across Indic and English."""
    ref_en = "Section 3(p)"
    hyp_en = "Section 3(a)"
    cer_res = calculate_cer(ref_en, hyp_en, "en")
    assert cer_res["substitutions"] == 1
    assert cer_res["cer"] > 0.0

    ref_hi = "अश्वगंधा"
    hyp_hi = "अश्वगंधा"
    cer_hi = calculate_cer(ref_hi, hyp_hi, "hi")
    assert cer_hi["cer"] == 0.0


def test_indic_tokenization_across_scripts():
    """Verify language-aware tokenization across Hindi, Telugu, Tamil, Kannada, and Malayalam."""
    scripts = {
        "hi": "पेटेंट अधिनियम की धारा 3(p) पारंपरिक ज्ञान को बाहर रखती है।",
        "te": "పేటెంట్ చట్టం సెక్షన్ 3(p) సాంప్రదాయ పరిజ్ఞానాన్ని రక్షిస్తుంది.",
        "ta": "காப்புரிமைச் சட்டம் பிரிவு 3(p) பாரம்பரிய அறிவை விலக்குகிறது.",
        "kn": "ಪೇಟೆಂಟ್ ಕಾಯ್ದೆಯ ಸೆಕ್ಷನ್ 3(p) ಸಾಂಪ್ರದಾಯಿಕ ಜ್ಞಾನವನ್ನು ರಕ್ಷಿಸುತ್ತದೆ.",
        "ml": "പേറ്റന്റ് നിയമത്തിലെ സെക്ഷൻ 3(p) പരമ്പരാഗത അറിവിനെ സംരക്ഷിക്കുന്നു.",
    }

    for lang, text in scripts.items():
        tokens = tokenize_words(text, lang)
        assert len(tokens) >= 5, f"Failed tokenization for {lang}: {tokens}"
        # Ensure Indic danda or periods are stripped from individual tokens
        for tok in tokens:
            assert "।" not in tok
            assert "." not in tok


def test_statutory_pinpoint_accuracy_exact_incomplete_missing():
    """Test SPRA detection of exact, incomplete, and missing citations."""
    expected = ["Section 3(p)", "Section 3(2)"]

    # 1. Exact match for both
    hyp_exact = "The examiner raised objections under Section 3(p) and Section 3(2)."
    res_exact = evaluate_statutory_pinpoints(expected, hyp_exact)
    assert res_exact["spra"] == 100.0
    assert res_exact["exact_matches"] == 2
    assert res_exact["status"] == "PASSED"

    # 2. Incomplete match: Section 3 without clause (p)
    hyp_incomplete = "The examiner raised an objection under Section 3 only."
    res_incomplete = evaluate_statutory_pinpoints(["Section 3(p)"], hyp_incomplete)
    assert res_incomplete["spra"] == 0.0
    assert res_incomplete["incomplete_matches"] == 1
    assert res_incomplete["exact_matches"] == 0
    assert res_incomplete["status"] == "FAILED"

    # 3. Missing pinpoint
    hyp_missing = "No specific section was cited by the examiner."
    res_missing = evaluate_statutory_pinpoints(["Section 73"], hyp_missing)
    assert res_missing["spra"] == 0.0
    assert res_missing["missing_matches"] == 1


def test_negation_reversal_detection():
    """Verify that dropping critical negation words triggers reversal detection."""
    expected_negations = ["cannot", "without", "unless"]

    # 1. All negations preserved
    hyp_safe = "An applicant cannot file without approval unless an exemption applies."
    res_safe = evaluate_negations_and_exceptions(expected_negations, hyp_safe)
    assert res_safe["preservation_rate"] == 100.0
    assert res_safe["negation_reversal_detected"] is False
    assert res_safe["status"] == "PASSED"

    # 2. Negation dropped: 'cannot' omitted -> reversals legal meaning
    hyp_reversed = "An applicant can file without approval unless an exemption applies."
    res_reversed = evaluate_negations_and_exceptions(expected_negations, hyp_reversed)
    assert res_reversed["preservation_rate"] < 100.0
    assert res_reversed["negation_reversal_detected"] is True
    assert "cannot" in res_reversed["missing_terms"]
    assert res_reversed["status"] == "REVERSED"


# ==============================================================================
# 3. Provider & Governance Integrity Tests
# ==============================================================================

def test_bhashini_provider_fails_clearly_without_credentials():
    """Verify runner fails with clear RuntimeError when Bhashini is requested without credentials."""
    runner = SpeechBenchmarkRunner(
        dataset_path=DATASET_PATH,
        output_dir=REPO_ROOT / "data/eval/speech/results",
        provider_name="bhashini",
    )
    with pytest.raises(RuntimeError, match="Bhashini cloud provider requested but credentials"):
        runner.validate_provider_configuration()


def test_mock_provider_is_clearly_identified():
    """Verify mock provider is transparently tagged in runner results."""
    stt = MockSpeechToTextProvider()
    assert stt.is_mock is True
    assert stt.provider_id == "mock"


def test_disclaimer_domain_awareness_and_notices():
    """Verify SpokenDisclaimerService returns domain-specific notices across domains and languages."""
    service = SpokenDisclaimerService()

    domains = [
        "abs_biodiversity",
        "traditional_knowledge",
        "ayurveda_regulatory",
        "patents_prior_art",
        "international_comparative",
    ]

    for dom in domains:
        for lang in [LanguageCode.ENGLISH, LanguageCode.HINDI, LanguageCode.TELUGU, LanguageCode.TAMIL, LanguageCode.KANNADA, LanguageCode.MALAYALAM]:
            res = service.get_disclaimer(language=lang, domain=dom)
            assert res.domain == dom
            assert res.domain_notice is not None
            assert len(res.domain_notice) > 20
            # Ensure all 5 core semantic elements remain verified
            assert len(res.semantic_points) == 5


def test_disclaimer_review_status_governance():
    """Verify English baseline is verified and Indic disclaimers are marked pending review."""
    service = SpokenDisclaimerService()

    # English: Human-reviewed statutory baseline
    res_en = service.get_disclaimer(LanguageCode.ENGLISH)
    assert res_en.human_reviewed is True
    assert res_en.review_status == "canonical_english_statutory_baseline_verified"

    # Indic: Marked pending formal human advocate review
    for lang in [LanguageCode.HINDI, LanguageCode.TELUGU, LanguageCode.TAMIL, LanguageCode.KANNADA, LanguageCode.MALAYALAM]:
        res_indic = service.get_disclaimer(lang)
        assert res_indic.human_reviewed is False
        assert res_indic.review_status == "indic_machine_assisted_legal_draft_pending_formal_human_advocate_review"
