"""Query intent classification and entity extraction for classical retrieval.

Extracts candidate classical formulation names, ingredient terms, and botanical references,
and classifies inquiries into deterministic intent categories.
"""

import re
from typing import Dict, List, Optional, Set, Tuple

from backend.app.schemas.classical_retrieval import ClassicalQueryIntent
from backend.app.services.classical_retrieval.retrieval_guard import ClassicalRetrievalGuard


# Canonical list of known formulation aliases in the classical corpus
FORMULATION_NAME_ALIASES: Dict[str, str] = {
    # Trikatu
    "trikatu": "form-trikatu-churna",
    "trikatu churna": "form-trikatu-churna",
    "trikatu curna": "form-trikatu-churna",
    "trikatuchurna": "form-trikatu-churna",
    # Triphala
    "triphala": "form-triphala-churna",
    "triphala churna": "form-triphala-churna",
    "triphala curna": "form-triphala-churna",
    "triphalachurna": "form-triphala-churna",
    # Hingwashtaka
    "hingwashtaka": "form-hingwashtaka-churna",
    "hingwashtaka churna": "form-hingwashtaka-churna",
    "hingwashtak": "form-hingwashtaka-churna",
    "hingvastaka curna": "form-hingwashtaka-churna",
    "hingvashtaka churna": "form-hingwashtaka-churna",
    # Brahmi Ghrita
    "brahmi ghrita": "form-brahmi-ghrita",
    "brahmi ghrta": "form-brahmi-ghrita",
    "brahmighrita": "form-brahmi-ghrita",
    # Sitopaladi
    "sitopaladi": "form-sitopaladi-churna",
    "sitopaladi churna": "form-sitopaladi-churna",
    "sitopaladi curna": "form-sitopaladi-churna",
    # Sudarshana
    "sudarshana": "form-sudarshana-churna",
    "sudarshana churna": "form-sudarshana-churna",
    "sudarsana curna": "form-sudarshana-churna",
    "sudharshan": "form-sudarshana-churna",
    # Pashanabhedadi
    "pashanabhedadi": "form-pashanabhedadi-churna",
    "pashanabhedadi churna": "form-pashanabhedadi-churna",
    "pasanabhedadi curna": "form-pashanabhedadi-churna",
}


class ClassicalQueryClassifier:
    """Classifies user inquiries and extracts classical entity references."""

    @classmethod
    def classify_intent(cls, query: str) -> Tuple[ClassicalQueryIntent, Optional[str]]:
        """Classify query intent and check boundary/safety constraints.

        Returns (intent, rejection_or_abstention_reason).
        """
        clean = query.strip()

        # Check 1: TKDL Boundary
        is_tkdl, tkdl_reason = ClassicalRetrievalGuard.check_tkdl_boundary(clean)
        if is_tkdl:
            return ClassicalQueryIntent.TKDL_RESTRICTED_REJECTED, tkdl_reason

        # Check 2: Clinical Advice Safety Guard
        is_clinical, clinical_reason = ClassicalRetrievalGuard.check_clinical_safety(clean)
        if is_clinical:
            return ClassicalQueryIntent.MEDICAL_ADVICE_REJECTED, clinical_reason

        # Check 3: Out of Scope
        is_oos, oos_reason = ClassicalRetrievalGuard.check_out_of_scope(clean)
        if is_oos:
            return ClassicalQueryIntent.UNKNOWN_OR_OUT_OF_SCOPE, oos_reason

        # Check 3b: Statutory Legal Boundary (Inquiries regarding legal Acts belong to ayurveda_legal_corpus)
        extracted_forms = cls.extract_formulation_identifiers(clean)
        if not extracted_forms:
            is_legal, legal_reason = ClassicalRetrievalGuard.check_statutory_legal_boundary(clean)
            if is_legal:
                return ClassicalQueryIntent.UNKNOWN_OR_OUT_OF_SCOPE, legal_reason

        # Check 4: Formulation Comparison
        if re.search(r"\b(compare|comparison|versus|\bvs\b|difference\s+between|common\s+ingredients)\b", clean, re.IGNORECASE):
            return ClassicalQueryIntent.FORMULATION_COMPARISON, None

        # Check 5: Ingredient Search (Checked before composition so "Which formulations contain X in their composition" is an ingredient search)
        if re.search(r"\b(contain(?:ing|s)?|find\s+formulations?|which\s+(?:available\s+)?formulations?\s+(?:have|use|include|contain)|which\s+classical\s+formulations?\s+contain|ingredient\s+search|search\s+by\s+ingredient)\b", clean, re.IGNORECASE):
            return ClassicalQueryIntent.INGREDIENT_SEARCH, None

        # Check 6: Classical Source / Monograph Lookup
        if re.search(r"\b(source\s+document|treatise|first\s+schedule|which\s+(?:classical\s+)?(?:text|book|treatise|monograph)|(?:monograph\s+)?reference\s+and\s+volume|volume|edition|page\s+of)\b", clean, re.IGNORECASE):
            return ClassicalQueryIntent.CLASSICAL_SOURCE_LOOKUP, None

        # Check 7: Composition Retrieval
        if re.search(r"\b(composition|recipe|proportions?|parts?|quantit(?:y|ies)|ratio|preparation\s+method|how\s+is\s+it\s+prepared|ingredients\s+with)\b", clean, re.IGNORECASE):
            return ClassicalQueryIntent.COMPOSITION_RETRIEVAL, None

        # Check 8: Formulation Lookup (default if mentioning a formulation)
        extracted_forms = cls.extract_formulation_identifiers(clean)
        if extracted_forms:
            return ClassicalQueryIntent.FORMULATION_LOOKUP, None

        # Check if query asks "what is X" or similar general lookup
        if re.search(r"\b(what\s+is|tell\s+me\s+about|describe|overview\s+of)\b", clean, re.IGNORECASE):
            return ClassicalQueryIntent.FORMULATION_LOOKUP, None

        return ClassicalQueryIntent.FORMULATION_LOOKUP, None

    @classmethod
    def extract_formulation_identifiers(cls, text: str) -> List[str]:
        """Extract canonical monograph IDs of formulations mentioned in the text."""
        norm_text = text.lower()
        matched_ids: List[str] = []

        # Sort keys by length descending to match longest phrases first (e.g., 'triphala churna' before 'triphala')
        sorted_aliases = sorted(FORMULATION_NAME_ALIASES.keys(), key=len, reverse=True)
        found_ids: Set[str] = set()

        for alias in sorted_aliases:
            pattern = rf"\b{re.escape(alias)}\b"
            if re.search(pattern, norm_text):
                monograph_id = FORMULATION_NAME_ALIASES[alias]
                if monograph_id not in found_ids:
                    found_ids.add(monograph_id)
                    matched_ids.append(monograph_id)

        return matched_ids

    @classmethod
    def extract_candidate_formulation_name(cls, text: str) -> Optional[str]:
        """Extract candidate formulation name from natural language phrasing."""
        clean = text.strip()

        # Check for explicit dosage forms (e.g. "Chyawanprash Awaleha", "Yogaraj Guggulu")
        dosage_match = re.search(
            r"\b([A-Za-z]+(?:\s+[A-Za-z]+)?\s+(?:churna|curna|vati|bati|asava|arishta|taila|tailam|ghrita|ghrta|bhasma|kwatha|awaleha|leha|guggulu|modaka))\b",
            clean,
            re.IGNORECASE,
        )
        if dosage_match:
            candidate = dosage_match.group(1).strip()
            return candidate

        # Check for phrasing like "What is X?", "record for X"
        lookup_match = re.search(
            r"(?:what\s+is|tell\s+me\s+about|describe|record\s+for|composition\s+of)\s+([A-Za-z\s]+?)(?:\s+and\s+how|\s+according|\?|$)",
            clean,
            re.IGNORECASE,
        )
        if lookup_match:
            candidate = lookup_match.group(1).strip()
            if len(candidate) > 3 and candidate.lower() not in ("a", "the", "classical", "ayurveda", "traditional"):
                return candidate

        return None
