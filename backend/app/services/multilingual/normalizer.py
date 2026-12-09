"""Safe query normalization service for Indic and multilingual legal queries.

Phase 7 — Task 7.1: Safe Unicode normalization, script-aware punctuation preservation,
and Indic-to-ASCII numeral normalization without lossy translation.
"""

import re
import unicodedata
from typing import List, Optional, Tuple

from backend.app.services.multilingual.dravidian_normalizer import (
    DravidianMorphologicalNormalizer,
)


class QueryNormalizationService:
    """Safe, non-destructive normalization for Indic, English, and multilingual legal queries."""

    def __init__(
        self,
        dravidian_normalizer: Optional[DravidianMorphologicalNormalizer] = None,
    ) -> None:
        self.dravidian_normalizer = dravidian_normalizer or DravidianMorphologicalNormalizer()

    # Indic-to-ASCII digit mapping dictionaries
    INDIC_DIGIT_MAP = str.maketrans({
        # Devanagari (0x0966 - 0x096F)
        "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
        "५": "5", "६": "6", "७": "7", "८": "8", "९": "9",
        # Telugu (0x0C66 - 0x0C6F)
        "౦": "0", "౧": "1", "౨": "2", "౩": "3", "౪": "4",
        "౫": "5", "౬": "6", "౭": "7", "౮": "8", "౯": "9",
        # Tamil (0x0BE6 - 0x0BEF)
        "௦": "0", "௧": "1", "௨": "2", "௩": "3", "௪": "4",
        "௫": "5", "௬": "6", "௭": "7", "௮": "8", "௯": "9",
        # Kannada (0x0CE6 - 0x0CEF)
        "೦": "0", "೧": "1", "೨": "2", "೩": "3", "೪": "4",
        "೫": "5", "೬": "6", "೭": "7", "೮": "8", "೯": "9",
        # Malayalam (0x0D66 - 0x0D6F)
        "൦": "0", "൧": "1", "൨": "2", "൩": "3", "൪": "4",
        "൫": "5", "൬": "6", "൭": "7", "൮": "8", "൯": "9",
    })

    # Regex identifying native Indic digits
    INDIC_DIGITS_REGEX = re.compile(r"[\u0966-\u096F\u0C66-\u0C6F\u0BE6-\u0BEF\u0CE6-\u0CEF\u0D66-\u0D6F]")

    # Redundant consecutive whitespace regex
    MULTI_WHITESPACE_REGEX = re.compile(r"[ \t\r\f\v\u00A0\u2000-\u200B]+")

    # Excessive repeating question/exclamation marks
    REPEATING_EXCL_REGEX = re.compile(r"([?!]){3,}")

    # Excessive repeating dots (collapse 4+ dots to standard 3-dot ellipsis ...)
    REPEATING_DOTS_REGEX = re.compile(r"\.{4,}")

    def normalize_query(self, query: str) -> Tuple[str, List[str]]:
        """Safely normalize query text while rigorously preserving legal and botanical invariants.

        Invariants Enforced:
        1. Unicode NFC normalization (composing accents, preserving IAST Sanskrit characters).
        2. Preservation of legal punctuation: (), [], -, . (e.g. 'Section 3(p)', 'Rule 158B').
        3. Preservation of Latin scientific names (e.g. 'Withania somnifera').
        4. Conversion of native Indic digits to ASCII digits for statutory indexing alignment.
        5. Whitespace consolidation.
        6. Zero lossy semantic translation.

        Args:
            query: Raw user query string.

        Returns:
            Tuple of (normalized_query: str, warnings: List[str]).
        """
        if not query:
            return "", []

        warnings: List[str] = []
        text = query

        # 1. Unicode NFC Normalization (preserves precomposed characters, IAST diacritics)
        text = unicodedata.normalize("NFC", text)

        # 2. Check for native Indic digits and normalize to standard ASCII digits
        if self.INDIC_DIGITS_REGEX.search(text):
            text = text.translate(self.INDIC_DIGIT_MAP)
            warnings.append("Normalized native Indic numerals to standard ASCII digits for statutory alignment.")

        # 3. Clean non-breaking and multi-whitespace characters
        text = self.MULTI_WHITESPACE_REGEX.sub(" ", text)

        # 4. Collapse noisy repetitive punctuation while preserving single legal punctuation and standard ellipsis
        text = self.REPEATING_EXCL_REGEX.sub(r"\1", text)
        text = self.REPEATING_DOTS_REGEX.sub("...", text)

        # 5. Clean extraneous zero-width characters at string boundaries
        text = text.strip(" \t\n\r\u200c\u200d\ufeff")

        return text, warnings

    def normalize_for_retrieval(
        self,
        query: str,
        language: str,
    ) -> Tuple[str, List[str]]:
        """Produce a separate normalized Indic query for retrieval with validated morphological decomposition.

        INVARIANT: Does not mutate the original query. Returns separate retrieval query representation.
        """
        # First ensure NFC normalization and whitespace cleanup
        clean_text, warnings = self.normalize_query(query)
        # Apply token-aware Dravidian morphological normalization for Telugu/Kannada
        retrieval_query, decompositions = self.dravidian_normalizer.normalize_query_for_retrieval(
            query=clean_text,
            language=language,
        )
        all_warnings = warnings + [f"Dravidian morphological decomposition: {d}" for d in decompositions]
        return retrieval_query, all_warnings
