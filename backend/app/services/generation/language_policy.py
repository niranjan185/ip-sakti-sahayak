"""Deterministic response-language policy validation for cross-lingual grounded generation.

Validates that external LLM explanatory prose matches the requested `response_language`
while preserving canonical English citation tags, statutory references, quoted original
source excerpts, and botanical Latin binomials without false-positive mismatches.
"""

import re
from typing import Dict, Optional
from pydantic import BaseModel, Field

from backend.app.schemas.multilingual import LanguageCode, ScriptType
from backend.app.services.multilingual.language_detector import LanguageDetectionService


class LanguagePolicyValidationResult(BaseModel):
    """Structured result of deterministic output language-policy evaluation."""

    is_valid: bool
    expected_language: str
    reason: Optional[str] = None
    prose_alpha_count: int = 0
    expected_script_count: int = 0
    latin_count: int = 0
    indic_counts: Dict[str, int] = Field(default_factory=dict)


class ResponseLanguageValidator:
    """Deterministic script and linguistic guard for cross-lingual LLM outputs."""

    TARGET_SCRIPT_MAP = {
        LanguageCode.HINDI: ScriptType.DEVANAGARI,
        LanguageCode.TELUGU: ScriptType.TELUGU,
        LanguageCode.TAMIL: ScriptType.TAMIL,
        LanguageCode.KANNADA: ScriptType.KANNADA,
        LanguageCode.MALAYALAM: ScriptType.MALAYALAM,
    }

    _CITATION_TAG_RE = re.compile(r"\[Ref:\s*[^\]]+\]", re.IGNORECASE)
    _RENDERED_CIT_RE = re.compile(r"\[[^—\]]+—\s*[^\]]+\]")
    _QUOTED_EXCERPT_RE = re.compile(r'(?:"[^"\n]{6,}"|“[^”\n]{6,}”)')
    _STATUTORY_REF_RE = re.compile(
        r"\b(?:Section|Sec\.?|Rule|Article|Art\.?|Chapter|Clause|Sub-section|"
        r"(?:First|Second|Third|Fourth)\s+Schedule|Schedule|Act\s+\d+\s+of\s+\d+|"
        r"G\.S\.R\.?\s*\d+\([A-Z]\))\s*[0-9A-Za-z\(\)\.\-]*",
        re.IGNORECASE,
    )
    _LEGAL_PROPER_NOUNS_RE = re.compile(
        r"\b(?:The\s+)?(?:Patents\s+Act(?:,\s*1970)?|Biological\s+Diversity(?:\s+\(Amendment\))?\s+Act"
        r"(?:,\s*2002|,\s*2023)?|Drugs\s+and\s+Cosmetics\s+Act(?:,\s*1940)?|Drugs\s+Rules(?:,\s*1945)?|"
        r"Ayurvedic\s+Pharmacopoeia\s+of\s+India|API\s+Part-I|Nagoya\s+Protocol|Convention\s+on\s+"
        r"Biological\s+Diversity|Controller\s+General|National\s+Biodiversity\s+Authority|"
        r"State\s+Biodiversity\s+Board|Original\s+Source|Traditional\s+Knowledge|"
        r"PCIM&H|NBA|FSSAI|CDSCO|AYUSH|CBD|TRIPS|WIPO|GRATK|ADR-\d+|"
        r"INDIA|INTERNATIONAL|COMPARATIVE|ACTIVE|INACTIVE|UNKNOWN|PENDING)\b",
        re.IGNORECASE,
    )
    _BOTANICAL_LATIN_RE = re.compile(
        r"\b(?:Bacopa\s+monnieri|Centella\s+asiatica|Herpestis\s+monnieria|"
        r"Hydrocotyle\s+asiatica|Withania\s+somnifera|Tinospora\s+cordifolia|"
        r"Phyllanthus\s+emblica|Terminalia\s+chebula|Convolvulus\s+pluricaulis|"
        r"Evolvulus\s+alsinoides|Clitoria\s+ternatea|Scrophulariaceae|"
        r"Apiaceae|Plantaginaceae|Mandukaparni|Brahmi)\b",
        re.IGNORECASE,
    )

    def __init__(self, detector: LanguageDetectionService | None = None) -> None:
        self.detector = detector or LanguageDetectionService()

    def strip_protected_spans(self, text: str) -> str:
        """Remove canonical citations, quoted statutory excerpts, legal terms, and Latin binomials."""
        cleaned = self._CITATION_TAG_RE.sub(" ", text)
        cleaned = self._RENDERED_CIT_RE.sub(" ", cleaned)
        cleaned = self._QUOTED_EXCERPT_RE.sub(" ", cleaned)
        cleaned = self._STATUTORY_REF_RE.sub(" ", cleaned)
        cleaned = self._LEGAL_PROPER_NOUNS_RE.sub(" ", cleaned)
        cleaned = self._BOTANICAL_LATIN_RE.sub(" ", cleaned)
        return cleaned

    def validate(self, text: str, expected_language: LanguageCode) -> LanguagePolicyValidationResult:
        """Verify explanatory prose matches expected_language without false positives on legal/Latin tokens."""
        if not isinstance(text, str) or not text.strip():
            return LanguagePolicyValidationResult(
                is_valid=False,
                expected_language=expected_language.value,
                reason="Empty response text",
            )

        prose_only = self.strip_protected_spans(text)

        counts: Dict[ScriptType, int] = {
            ScriptType.LATIN: 0,
            ScriptType.DEVANAGARI: 0,
            ScriptType.TELUGU: 0,
            ScriptType.TAMIL: 0,
            ScriptType.KANNADA: 0,
            ScriptType.MALAYALAM: 0,
        }
        unsupported = 0
        total_alpha = 0

        for ch in prose_only:
            if ch.isalpha():
                total_alpha += 1
                sc = self.detector._get_script_for_char(ch)
                if sc in counts:
                    counts[sc] += 1
                elif self.detector._is_unsupported_script_char(ch):
                    unsupported += 1

        indic_breakdown = {
            s.value: counts[s]
            for s in (
                ScriptType.DEVANAGARI,
                ScriptType.TELUGU,
                ScriptType.TAMIL,
                ScriptType.KANNADA,
                ScriptType.MALAYALAM,
            )
            if counts[s] > 0
        }

        if total_alpha < 8:
            return LanguagePolicyValidationResult(
                is_valid=False,
                expected_language=expected_language.value,
                reason="Insufficient explanatory prose outside citations and quoted excerpts",
                prose_alpha_count=total_alpha,
                latin_count=counts[ScriptType.LATIN],
                indic_counts=indic_breakdown,
            )

        if expected_language == LanguageCode.ENGLISH:
            indic_total = sum(
                counts[s]
                for s in (
                    ScriptType.DEVANAGARI,
                    ScriptType.TELUGU,
                    ScriptType.TAMIL,
                    ScriptType.KANNADA,
                    ScriptType.MALAYALAM,
                )
            )
            non_latin = indic_total + unsupported
            latin_ratio = counts[ScriptType.LATIN] / total_alpha

            if non_latin >= 6 or (non_latin / total_alpha) > 0.15 or latin_ratio < 0.85:
                return LanguagePolicyValidationResult(
                    is_valid=False,
                    expected_language="en",
                    reason=(
                        f"Expected English prose but detected non-English script "
                        f"(indic={indic_total}, unsupported={unsupported}, latin_ratio={latin_ratio:.2f})"
                    ),
                    prose_alpha_count=total_alpha,
                    expected_script_count=counts[ScriptType.LATIN],
                    latin_count=counts[ScriptType.LATIN],
                    indic_counts=indic_breakdown,
                )

            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", prose_only)]
            for lang_code, marker_set in self.detector.TRANSLITERATION_MARKERS.items():
                if sum(1 for w in words if w in marker_set) >= 3:
                    return LanguagePolicyValidationResult(
                        is_valid=False,
                        expected_language="en",
                        reason=f"Detected Romanized {lang_code.value} transliteration markers instead of English prose",
                        prose_alpha_count=total_alpha,
                        expected_script_count=counts[ScriptType.LATIN],
                        latin_count=counts[ScriptType.LATIN],
                        indic_counts=indic_breakdown,
                    )

            return LanguagePolicyValidationResult(
                is_valid=True,
                expected_language="en",
                prose_alpha_count=total_alpha,
                expected_script_count=counts[ScriptType.LATIN],
                latin_count=counts[ScriptType.LATIN],
                indic_counts=indic_breakdown,
            )

        target_script = self.TARGET_SCRIPT_MAP.get(expected_language)
        if target_script is None:
            return LanguagePolicyValidationResult(
                is_valid=False,
                expected_language=expected_language.value,
                reason=f"Unsupported target language for language policy validation: {expected_language.value}",
                prose_alpha_count=total_alpha,
                latin_count=counts[ScriptType.LATIN],
                indic_counts=indic_breakdown,
            )

        target_cnt = counts[target_script]
        target_ratio = target_cnt / total_alpha
        other_indic = sum(
            counts[s]
            for s in (
                ScriptType.DEVANAGARI,
                ScriptType.TELUGU,
                ScriptType.TAMIL,
                ScriptType.KANNADA,
                ScriptType.MALAYALAM,
            )
            if s != target_script
        ) + unsupported

        if target_cnt < 12 or target_ratio < 0.45 or other_indic >= 4:
            return LanguagePolicyValidationResult(
                is_valid=False,
                expected_language=expected_language.value,
                reason=(
                    f"Expected {expected_language.value} ({target_script.value}) prose; "
                    f"got target_chars={target_cnt} ({target_ratio:.2f}), other_indic={other_indic}"
                ),
                prose_alpha_count=total_alpha,
                expected_script_count=target_cnt,
                latin_count=counts[ScriptType.LATIN],
                indic_counts=indic_breakdown,
            )

        return LanguagePolicyValidationResult(
            is_valid=True,
            expected_language=expected_language.value,
            prose_alpha_count=total_alpha,
            expected_script_count=target_cnt,
            latin_count=counts[ScriptType.LATIN],
            indic_counts=indic_breakdown,
        )
