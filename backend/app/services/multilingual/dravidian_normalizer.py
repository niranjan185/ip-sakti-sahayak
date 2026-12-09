"""Dravidian Morphological Normalization Service.

Post-Phase 7 — Task RQ-1.2: Boundary-aware, token-aware morphological normalization
for agglutinative Dravidian legal inquiries (Telugu and Kannada), preserving legal invariants,
Section pinpoints, Latin botanical binomials, negation, and original user text.

Adheres strictly to:
- ADR-015: Single-host, zero-external-daemon, CPU/memory efficient (<8 GB RAM).
- ADR-011: Preservation of multi-species botanical ambiguity.
- ADR-009: Citation provenance and immutable original query preservation.
"""

import logging
import re
from typing import Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)

# Protected statutory section pattern: never alter section numbers, parenthesized clauses
STATUTORY_PROTECTED_PATTERN = re.compile(
    r"(?:\b(?:section|sec\.?|rule|art\.?|article|కలo|విభాగం|సెక్షన్|నియమం|ರೂಲ್|ಕಲಂ|ವಿಭಾಗ|ಸೆಕ್ಷನ್|ನಿಯಮ|വകുപ്പ്|റൂൾ|അനുച്ഛേദം)\s*\d+[A-Za-z]?(?:\s*\([A-Za-z0-9]+\))*|"
    r"\b\d+[A-Za-z]?(?:\s*\([A-Za-z0-9]+\))+|"
    r"\bSection\s+3\(p\)|\bRule\s+158B|\bArticle\s+27(?:\(3\)\(b\))?)",
    re.IGNORECASE,
)

# Protected Latin binomials (ADR-011 and medicinal flora)
LATIN_BINOMIAL_PATTERN = re.compile(
    r"\b(?:Bacopa\s+monnieri|Centella\s+asiatica|Withania\s+somnifera|Curcuma\s+longa|"
    r"Ocimum\s+tenuiflorum|Azadirachta\s+indica|Tinospora\s+cordifolia|"
    r"Commiphora\s+mukul|Terminalia\s+chebula|Piper\s+longum)\b",
    re.IGNORECASE,
)

# Protected negation particles that must NEVER be stripped or weakened
NEGATION_PARTICLES = {
    # Telugu
    "కాదు", "లేదు", "రాదు", "వద్దు", "నిషేధం", "మినహాయింపు",
    # Kannada
    "ಅಲ್ಲ", "ಇಲ್ಲ", "ಬಾರದು", "ಬೇಡ", "ನಿಷೇಧ", "ವಿನಾಯಿತಿ",
    # Malayalam
    "അല്ല", "ഇല്ല", "പാടില്ല", "വേണ്ട", "നിരോധനം", "ഒഴിവാക്കൽ",
}


class DravidianMorphologicalNormalizer:
    """Safe, token-aware morphological normalizer for Telugu and Kannada statutory queries."""

    # =========================================================================
    # Telugu Morphological Decompositions
    # =========================================================================
    # 1. Locative suffix: -లో / -లో ని / -్లో (e.g. షెడ్యూల్లో -> షెడ్యూల్, చట్టంలోని -> చట్టం, మొదటి షెడ్యూల్‌లో -> మొదటి షెడ్యూల్)
    # 2. Dative suffix: -కు / -కి (e.g. నియమాలకు -> నియమాలు, చట్టానికి -> చట్టం)
    # 3. Instrumental/Associative suffix: -తో (e.g. నిబంధనలతో -> నిబంధనలు, చట్టంతో -> చట్టం)
    TELUGU_RULES: List[Tuple[re.Pattern, str, str]] = [
        # షెడ్యూల్లో (geminated l-lo) -> షెడ్యూల్
        (re.compile(r"([\u0C05-\u0C39]+)్లో$", re.UNICODE), r"\1్", "telugu_locative_geminate_lo"),
        # షెడ్యూల్‌లో / షెడ్యూల్ లో (virama + optional ZWNJ/space + lo) -> షెడ్యూల్
        (re.compile(r"([\u0C05-\u0C39]+్)[\u200c\u200d\s]*లో$", re.UNICODE), r"\1", "telugu_locative_virama_lo"),
        # చట్టంలోని / పుస్తకంలోని (-లోని after stem) -> -ం (చట్టం)
        (re.compile(r"([\u0C05-\u0C39]{2,})ంలోని$", re.UNICODE), r"\1ం", "telugu_locative_am_loni"),
        # చట్టంలో (-ంలో after stem) -> -ం (చట్టం)
        (re.compile(r"([\u0C05-\u0C39]{2,})ంలో$", re.UNICODE), r"\1ం", "telugu_locative_am_lo"),
        # పదంలో / చట్టంలో / సాధారణ -లో suffix where base ends in vowel (stem >= 3 chars)
        (re.compile(r"([\u0C05-\u0C39]{3,})లో$", re.UNICODE), r"\1", "telugu_locative_general_lo"),
        # నియమాలకు / సంస్థలకు (-లకు dative plural -> -లు plural)
        (re.compile(r"([\u0C05-\u0C39]+ల)కు$", re.UNICODE), r"\1ు", "telugu_dative_plural_ku"),
        # చట్టానికి / ప్రభుత్వానికి (-నికి after -ం base -> -ం)
        (re.compile(r"([\u0C05-\u0C39]{2,})ానికి$", re.UNICODE), r"\1ం", "telugu_dative_am_niki"),
        # సాధారణ -కు / -కి (dative) where stem is sufficiently long (>= 3 chars)
        (re.compile(r"([\u0C05-\u0C39]{3,})[కికు]$", re.UNICODE), r"\1", "telugu_dative_general"),
        # నిబంధనలతో / నియమాలతో (-లతో instrumental plural -> -లు plural)
        (re.compile(r"([\u0C05-\u0C39]+ల)తో$", re.UNICODE), r"\1ు", "telugu_instrumental_plural_to"),
        # చట్టంతో / ఉద్దేశంతో (-ంతో -> -ం)
        (re.compile(r"([\u0C05-\u0C39]{2,})ంతో$", re.UNICODE), r"\1ం", "telugu_instrumental_am_to"),
        # సాధారణ -తో (instrumental) where stem >= 3 chars
        (re.compile(r"([\u0C05-\u0C39]{3,})తో$", re.UNICODE), r"\1", "telugu_instrumental_general_to"),
    ]

    # Specific validated Telugu legal term compound overrides
    TELUGU_LEXICAL_MAPPINGS: Dict[str, str] = {
        "షెడ్యూల్లో": "షెడ్యూల్",
        "షెడ్యూల్‌లో": "షెడ్యూల్",
        "షెడ్యూలులో": "షెడ్యూల్",
        "షెడ్యూలు": "షెడ్యూల్",
        "చట్టంలోని": "చట్టం",
        "చట్టంలో": "చట్టం",
        "చట్టానికి": "చట్టం",
        "చట్టంతో": "చట్టం",
        "నియమాలకు": "నియమాలు",
        "నియమాలతో": "నియమాలు",
        "నిబంధనలతో": "నిబంధనలు",
        "నిబంధనలకు": "నిబంధనలు",
        "సెక్షన్లోని": "సెక్షన్",
        "సెక్షన్లో": "సెక్షన్",
        "విభాగంలోని": "విభాగం",
        "విభాగంలో": "విభాగం",
    }

    # =========================================================================
    # Kannada Morphological Decompositions
    # =========================================================================
    # 1. Locative suffix: -ನಲ್ಲಿ / -ಯಲ್ಲಿ / -ದಲ್ಲಿ (e.g. ಮೊದಲ ಅನುಸೂಚಿಯಲ್ಲಿ -> ಮೊದಲ ಅನುಸೂಚಿ, ಸೆಕ್ಷನ್ನಲ್ಲಿ -> ಸೆಕ್ಷನ್, ವೇಳಾಪಟ್ಟಿಯಲ್ಲಿ -> ವೇಳಾಪಟ್ಟಿ)
    # 2. Dative suffix: -ಗೆ / -ಕ್ಕೆ / -ಗಳಿಗೆ (e.g. ನಿಯಮಗಳಿಗೆ -> ನಿಯಮಗಳು, ಕಾಯ್ದೆಗೆ -> ಕಾಯ್ದೆ)
    # 3. Genitive suffix: -ಯ / -ದ / -ಇನ (e.g. ಅನುಸೂಚಿಯ -> ಅನುಸೂಚಿ, ಕಾಯ್ದೆಯ -> ಕಾಯ್ದೆ, ಕಾನೂನಿನ -> ಕಾನೂನು)
    # 4. Subordinate suffix: -ಅಡಿ / -ನಡಿ (e.g. ಕಾನೂನಿನಡಿ -> ಕಾನೂನು, ಸೆಕ್ಷನ್ನಡಿ -> ಸೆಕ್ಷನ್)
    KANNADA_RULES: List[Tuple[re.Pattern, str, str]] = [
        # ಅನುಸೂಚಿಯಲ್ಲಿ / ವೇಳಾಪಟ್ಟಿಯಲ್ಲಿ (-ಯಲ್ಲಿ locative after i/e/ai ending stem -> stem)
        (re.compile(r"([\u0C85-\u0CB9]+)ಯಲ್ಲಿ$", re.UNICODE), r"\1", "kannada_locative_yalli"),
        # ಸೆಕ್ಷನ್ನಲ್ಲಿ / ಕಲಂನಲ್ಲಿ (-ನಲ್ಲಿ / -ನ್ನಲ್ಲಿ locative after consonant stem -> stem + ನ್)
        (re.compile(r"([\u0C85-\u0CB9]+)ನ್ನಲ್ಲಿ$", re.UNICODE), r"\1ನ್", "kannada_locative_geminate_nalli"),
        (re.compile(r"([\u0C85-\u0CB9]+)ನಲ್ಲಿ$", re.UNICODE), r"\1", "kannada_locative_nalli"),
        # ನಿಯಮದಲ್ಲಿ / ಕಾಯ್ದೆಯಲ್ಲಿ (-ದಲ್ಲಿ locative after neuter stem -> stem)
        (re.compile(r"([\u0C85-\u0CB9]{2,})ದಲ್ಲಿ$", re.UNICODE), r"\1", "kannada_locative_dalli"),
        # ನಿಯಮಗಳಿಗೆ / ಸಂಸ್ಥೆಗಳಿಗೆ (-ಗಳಿಗೆ dative plural -> -ಗಳು plural)
        (re.compile(r"([\u0C85-\u0CB9]+ಗಳ)ಿಗೆ$", re.UNICODE), r"\1ು", "kannada_dative_plural_galige"),
        # ಕಾಯ್ದೆಗೆ / ಸೆಕ್ಷನ್‌ಗೆ (-ಗೆ / -ಕ್ಕೆ dative -> stem)
        (re.compile(r"([\u0C85-\u0CB9]{2,})(?:ಗೆ|ಕ್ಕೆ)$", re.UNICODE), r"\1", "kannada_dative_ge_kke"),
        # ಅನುಸೂಚಿಯ / ಕಾಯ್ದೆಯ (-ಯ genitive after i/e ending stem -> stem)
        (re.compile(r"([\u0C85-\u0CB9]{2,})ಯ$", re.UNICODE), r"\1", "kannada_genitive_ya"),
        # ಪುಸ್ತಕದ / ಹಕ್ಕಿನ (-ದ genitive -> stem)
        (re.compile(r"([\u0C85-\u0CB9]{2,})ದ$", re.UNICODE), r"\1", "kannada_genitive_da"),
        # ಕಾನೂನಿನ (-ಇನ / -ಿನ genitive after u-ending stem -> stem + ು)
        (re.compile(r"([\u0C85-\u0CB9]{2,})ಿನ$", re.UNICODE), r"\1ು", "kannada_genitive_ina"),
        # ಕಾನೂನಿನಡಿ / ಕಾಯ್ದೆಯಡಿ (-ಅಡಿ / -ನಡಿ / -ಿನಡಿ subordinate -> stem + ು or stem)
        (re.compile(r"([\u0C85-\u0CB9]{2,})ಿನಡಿ$", re.UNICODE), r"\1ು", "kannada_subordinate_inadi"),
        (re.compile(r"([\u0C85-\u0CB9]{2,})ಯಡಿ$", re.UNICODE), r"\1", "kannada_subordinate_yadi"),
        (re.compile(r"([\u0C85-\u0CB9]+)ನ್ನಡಿ$", re.UNICODE), r"\1ನ್", "kannada_subordinate_geminate_nadi"),
    ]

    # Specific validated Kannada legal term compound overrides
    KANNADA_LEXICAL_MAPPINGS: Dict[str, str] = {
        "ಅನುಸೂಚಿಯಲ್ಲಿ": "ಅನುಸೂಚಿ",
        "ಅನುಸೂಚಿಯ": "ಅನುಸೂಚಿ",
        "ಅನುಸೂಚಿಗೆ": "ಅನುಸೂಚಿ",
        "ವೇಳಾಪಟ್ಟಿಯಲ್ಲಿ": "ವೇಳಾಪಟ್ಟಿ",
        "ವೇಳಾಪಟ್ಟಿಯ": "ವೇಳಾಪಟ್ಟಿ",
        "ಕಾಯ್ದೆಯ": "ಕಾಯ್ದೆ",
        "ಕಾಯ್ದೆಯಲ್ಲಿ": "ಕಾಯ್ದೆ",
        "ಕಾಯ್ದೆಗೆ": "ಕಾಯ್ದೆ",
        "ಸೆಕ್ಷನ್ನಲ್ಲಿ": "ಸೆಕ್ಷನ್",
        "ಸೆಕ್ಷನ್‌ನಲ್ಲಿ": "ಸೆಕ್ಷನ್",
        "ಸೆಕ್ಷನ್ನಡಿ": "ಸೆಕ್ಷನ್",
        "ಸೆಕ್ಷನ್‌ಗೆ": "ಸೆಕ್ಷನ್",
        "ನಿಯಮಗಳಿಗೆ": "ನಿಯಮಗಳು",
        "ನಿಯಮದಲ್ಲಿ": "ನಿಯಮ",
        "ಕಾನೂನಿನಡಿ": "ಕಾನೂನು",
        "ಕಾನೂನಿನ": "ಕಾನೂನು",
        "ಕಾನೂನಿನಲ್ಲಿ": "ಕಾನೂನು",
    }

    def normalize_telugu_token(self, token: str) -> Tuple[str, Optional[str]]:
        """Normalize a single Telugu token, preserving short stems and statutory invariants."""
        clean = token.strip(" \t\n\r,;:?!\"'()[]{}")
        if not clean or len(clean) < 3 or clean in NEGATION_PARTICLES:
            return token, None

        # Check direct lexical override first
        if clean in self.TELUGU_LEXICAL_MAPPINGS:
            return self.TELUGU_LEXICAL_MAPPINGS[clean], "telugu_lexical_override"

        # Apply rule-based decomposition
        for pattern, replacement, rule_id in self.TELUGU_RULES:
            if pattern.search(clean):
                decomposed = pattern.sub(replacement, clean)
                # Safeguard: Never produce an empty or 1-character remnant
                if len(decomposed) >= 2 and decomposed != clean:
                    return decomposed, rule_id

        return token, None

    def normalize_kannada_token(self, token: str) -> Tuple[str, Optional[str]]:
        """Normalize a single Kannada token, preserving short stems and statutory invariants."""
        clean = token.strip(" \t\n\r,;:?!\"'()[]{}")
        if not clean or len(clean) < 3 or clean in NEGATION_PARTICLES:
            return token, None

        # Check direct lexical override first
        if clean in self.KANNADA_LEXICAL_MAPPINGS:
            return self.KANNADA_LEXICAL_MAPPINGS[clean], "kannada_lexical_override"

        # Apply rule-based decomposition
        for pattern, replacement, rule_id in self.KANNADA_RULES:
            if pattern.search(clean):
                decomposed = pattern.sub(replacement, clean)
                # Safeguard: Never produce an empty or 1-character remnant
                if len(decomposed) >= 2 and decomposed != clean:
                    return decomposed, rule_id

        return token, None

    def normalize_query_for_retrieval(
        self,
        query: str,
        language: str,
    ) -> Tuple[str, List[str]]:
        """Generate a separate normalized Indic query representation for retrieval.

        FUNDAMENTAL INVARIANT:
        This does NOT replace or mutate original_query. It produces a separate
        `normalized_retrieval_query` string used alongside the original query.

        Args:
            query: Input query (may be original or NFC normalized).
            language: Detected or overridden language code ('te', 'kn', 'hi', 'ta', 'ml', 'en').

        Returns:
            Tuple of (normalized_retrieval_query, list_of_applied_decompositions).
        """
        if not query or not query.strip():
            return "", []

        lang_code = language.lower()
        if lang_code not in ("te", "kn"):
            # Passthrough non-Dravidian queries unchanged
            return query, []

        applied_decompositions: List[str] = []

        # Tokenize by whitespace, preserving punctuation attachment for reassembly
        tokens = query.split()
        normalized_tokens: List[str] = []

        for tok in tokens:
            # Check protected statutory references or Latin binomials
            if STATUTORY_PROTECTED_PATTERN.search(tok) or LATIN_BINOMIAL_PATTERN.search(tok):
                normalized_tokens.append(tok)
                continue

            # Preserve punctuation wrappers
            leading_punct = ""
            trailing_punct = ""
            core = tok

            m_lead = re.match(r"^([\s,;:({\[\"']+)", core)
            if m_lead:
                leading_punct = m_lead.group(1)
                core = core[len(leading_punct):]

            m_trail = re.search(r"([\s,;:?!)}\]\.'\"]+)$", core)
            if m_trail:
                trailing_punct = m_trail.group(1)
                core = core[:-len(trailing_punct)]

            if not core:
                normalized_tokens.append(tok)
                continue

            norm_word = core
            rule_id = None

            if lang_code == "te":
                norm_word, rule_id = self.normalize_telugu_token(core)
            elif lang_code == "kn":
                norm_word, rule_id = self.normalize_kannada_token(core)

            if rule_id and norm_word != core:
                applied_decompositions.append(f"{core} -> {norm_word} ({rule_id})")
                normalized_tokens.append(f"{leading_punct}{norm_word}{trailing_punct}")
            else:
                normalized_tokens.append(tok)

        recomposed = " ".join(normalized_tokens)
        return recomposed, applied_decompositions
