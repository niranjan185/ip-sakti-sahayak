"""Language identification service for Indic and English legal queries.

Phase 7 — Task 7.1: Lightweight, deterministic script analysis and linguistic heuristics.
Adheres to ADR-015 (zero large models, <1ms latency, 0 MB additional RAM).
"""

import re
from typing import Dict, List, Optional, Set, Tuple
from backend.app.schemas.multilingual import LanguageCode, ScriptType


class LanguageDetectionService:
    """Lightweight deterministic language and script identification service."""

    # Unicode codepoint ranges for targeted scripts
    SCRIPT_RANGES = {
        ScriptType.DEVANAGARI: (0x0900, 0x097F),
        ScriptType.TELUGU: (0x0C00, 0x0C7F),
        ScriptType.TAMIL: (0x0B80, 0x0BFF),
        ScriptType.KANNADA: (0x0C80, 0x0CFF),
        ScriptType.MALAYALAM: (0x0D00, 0x0D7F),
        ScriptType.LATIN: [
            (0x0041, 0x005A),  # A-Z
            (0x0061, 0x007A),  # a-z
            (0x0100, 0x024F),  # Latin Extended-A / Extended-B (IAST diacritics)
            (0x1E00, 0x1EFF),  # Latin Extended Additional (Sanskrit transliteration marks)
        ],
    }

    # Unsupported script ranges to explicitly flag without misclassifying as English
    UNSUPPORTED_RANGES = [
        ("Cyrillic", (0x0400, 0x04FF)),
        ("Arabic", (0x0600, 0x06FF)),
        ("CJK", (0x4E00, 0x9FFF)),
        ("Thai", (0x0E00, 0x0E7F)),
        ("Hebrew", (0x0590, 0x05FF)),
        ("Greek", (0x0370, 0x03FF)),
        ("Bengali", (0x0980, 0x09FF)),
        ("Gurmukhi", (0x0A00, 0x0A7F)),
        ("Gujarati", (0x0A80, 0x0AFF)),
        ("Odia", (0x0B00, 0x0B7F)),
    ]

    # Script-to-Language 1:1 mapping for native Indic scripts in our domain
    SCRIPT_TO_LANGUAGE = {
        ScriptType.DEVANAGARI: LanguageCode.HINDI,
        ScriptType.TELUGU: LanguageCode.TELUGU,
        ScriptType.TAMIL: LanguageCode.TAMIL,
        ScriptType.KANNADA: LanguageCode.KANNADA,
        ScriptType.MALAYALAM: LanguageCode.MALAYALAM,
    }

    # Linguistic stopwords / grammatical markers for Latin-script Indic transliterations
    TRANSLITERATION_MARKERS = {
        LanguageCode.HINDI: {
            "kya", "hai", "hain", "ke", "ki", "ka", "ko", "se", "mein", "par",
            "kaise", "karen", "chahiye", "sakte", "sakta", "sakti", "mil", "hoga",
            "aur", "nahi", "nahin", "nhi", "liye", "bhi", "wala", "wali"
        },
        LanguageCode.TELUGU: {
            "enti", "undi", "unnadi", "lo", "ki", "ku", "ledu", "ela", "chesukovali",
            "ravacha", "vastunda", "gurinchi", "mariyu", "kani", "kuda", "avunu"
        },
        LanguageCode.TAMIL: {
            "enna", "epadi", "eppadi", "irukku", "illai", "poduma", "seyyalaam",
            "patri", "matrum", "aanaal", "kooda", "venduma", "kidaikuma"
        },
        LanguageCode.KANNADA: {
            "enu", "ide", "alli", "hege", "madabahudu", "illa", "bagge", "mattu",
            "adare", "kuda", "beku", "sigutha"
        },
        LanguageCode.MALAYALAM: {
            "enthanu", "undo", "aanu", "cheyyam", "kittumo", "pattumo", "patti",
            "koodi", "ennaal", "undu", "illa", "engane"
        },
    }

    def _get_script_for_char(self, char: str) -> Optional[ScriptType]:
        """Identify which script family a single character belongs to."""
        cp = ord(char)

        # Check Latin and IAST
        latin_ranges = self.SCRIPT_RANGES[ScriptType.LATIN]
        for start, end in latin_ranges:
            if start <= cp <= end:
                return ScriptType.LATIN

        # Check Indic scripts
        for script in [
            ScriptType.DEVANAGARI,
            ScriptType.TELUGU,
            ScriptType.TAMIL,
            ScriptType.KANNADA,
            ScriptType.MALAYALAM,
        ]:
            start, end = self.SCRIPT_RANGES[script]
            if start <= cp <= end:
                return script

        return None

    def _is_unsupported_script_char(self, char: str) -> bool:
        """Check if character belongs to a known unsupported script family."""
        cp = ord(char)
        for _, (start, end) in self.UNSUPPORTED_RANGES:
            if start <= cp <= end:
                return True
        return False

    def detect_language(
        self,
        query: str,
        language_override: Optional[str] = None,
    ) -> Tuple[LanguageCode, float, List[str], str, bool]:
        """Detect language and script metadata for an input query.

        Args:
            query: Raw user query string.
            language_override: Optional explicit language preference from user.

        Returns:
            Tuple of:
                - detected_language (LanguageCode)
                - confidence (float between 0.0 and 1.0)
                - detected_scripts (List of script names)
                - primary_script (Dominant script name)
                - mixed_language (bool)
        """
        raw_text = query or ""
        stripped = raw_text.strip()

        # Handle empty or whitespace-only input
        if not stripped:
            return LanguageCode.UNKNOWN, 0.0, [], ScriptType.OTHER.value, False

        # Character script counting
        script_counts: Dict[ScriptType, int] = {
            ScriptType.LATIN: 0,
            ScriptType.DEVANAGARI: 0,
            ScriptType.TELUGU: 0,
            ScriptType.TAMIL: 0,
            ScriptType.KANNADA: 0,
            ScriptType.MALAYALAM: 0,
        }
        unsupported_count = 0
        total_alphabetic = 0

        for char in stripped:
            if char.isalpha():
                total_alphabetic += 1
                script = self._get_script_for_char(char)
                if script:
                    script_counts[script] += 1
                elif self._is_unsupported_script_char(char):
                    unsupported_count += 1

        # If no alphabetic characters found (e.g. only numbers or punctuation)
        if total_alphabetic == 0:
            return LanguageCode.UNKNOWN, 0.0, [], ScriptType.OTHER.value, False

        # Compute script presence
        detected_scripts = [
            script.value for script, count in script_counts.items() if count > 0
        ]
        if unsupported_count > 0:
            detected_scripts.append("UnsupportedScript")

        # Check for dominating unsupported script
        if unsupported_count / total_alphabetic > 0.30:
            return (
                LanguageCode.UNSUPPORTED,
                0.95,
                detected_scripts,
                ScriptType.OTHER.value,
                False,
            )

        # Handle explicit language override if supplied
        if language_override:
            clean_override = language_override.strip().lower()
            valid_codes = {lang.value for lang in LanguageCode if lang not in [LanguageCode.UNKNOWN, LanguageCode.UNSUPPORTED]}
            if clean_override in valid_codes:
                selected_lang = LanguageCode(clean_override)
                # Primary script determined by counts
                primary = max(script_counts.items(), key=lambda x: x[1])[0] if script_counts else ScriptType.LATIN
                mixed = len(detected_scripts) > 1
                return selected_lang, 1.0, detected_scripts, primary.value, mixed

        # Find the dominant Indic script if any exists
        indic_scripts = [
            ScriptType.DEVANAGARI,
            ScriptType.TELUGU,
            ScriptType.TAMIL,
            ScriptType.KANNADA,
            ScriptType.MALAYALAM,
        ]
        best_indic_script, best_indic_count = max(
            ((s, script_counts[s]) for s in indic_scripts), key=lambda x: x[1]
        )

        # Rule 1: Native Indic Script Present
        # If an Indic script has at least 3 characters or represents >= 15% of the text,
        # it is the primary linguistic vehicle, even if English statutory terms (e.g. "Section 3(p)") are embedded.
        if best_indic_count >= 3 or (best_indic_count > 0 and (best_indic_count / total_alphabetic) >= 0.15):
            target_lang = self.SCRIPT_TO_LANGUAGE[best_indic_script]
            indic_ratio = best_indic_count / total_alphabetic
            mixed = (script_counts[ScriptType.LATIN] > 0) or (len([s for s in indic_scripts if script_counts[s] > 0]) > 1)

            # High confidence for pure native script, calibrated for mixed
            if not mixed:
                confidence = round(min(1.0, 0.95 + (indic_ratio * 0.05)), 2)
            else:
                confidence = round(min(0.98, max(0.70, indic_ratio + 0.20)), 2)

            return target_lang, confidence, detected_scripts, best_indic_script.value, mixed

        # Rule 2: Latin Script Dominant (English vs. Romanized Transliterations)
        latin_count = script_counts[ScriptType.LATIN]
        if latin_count > 0 and (latin_count / total_alphabetic) >= 0.70:
            words = [w.lower() for w in re.findall(r"[a-zA-Z]+", stripped)]

            # Check for Romanized Indic transliteration markers (Hinglish, Tenglish, etc.)
            best_marker_lang: Optional[LanguageCode] = None
            max_markers = 0

            for lang, marker_set in self.TRANSLITERATION_MARKERS.items():
                matches = sum(1 for w in words if w in marker_set)
                if matches > max_markers:
                    max_markers = matches
                    best_marker_lang = lang

            # If 2 or more distinct transliteration stopwords matched, classify as that Indic language
            if best_marker_lang and max_markers >= 2:
                # Transliterated Indic in Latin script
                return (
                    best_marker_lang,
                    0.85,
                    [ScriptType.LATIN.value],
                    ScriptType.LATIN.value,
                    True,  # Code-mixed Latin transliteration
                )
            elif best_marker_lang and max_markers == 1 and len(words) <= 4:
                # Short query with strong transliteration signal (e.g. "patent mil sakta hai?")
                return (
                    best_marker_lang,
                    0.75,
                    [ScriptType.LATIN.value],
                    ScriptType.LATIN.value,
                    True,
                )

            # Standard English inquiry
            # Short English queries (e.g., "b") receive lower confidence than full legal inquiries
            if len(words) == 1 and len(words[0]) <= 2:
                return (
                    LanguageCode.ENGLISH,
                    0.60,
                    [ScriptType.LATIN.value],
                    ScriptType.LATIN.value,
                    False,
                )

            return (
                LanguageCode.ENGLISH,
                0.95,
                [ScriptType.LATIN.value],
                ScriptType.LATIN.value,
                False,
            )

        # Ambiguous / Mixed boundary fallback
        dominant_script = max(script_counts.items(), key=lambda x: x[1])[0]
        return (
            LanguageCode.UNKNOWN,
            0.40,
            detected_scripts,
            dominant_script.value,
            True,
        )

