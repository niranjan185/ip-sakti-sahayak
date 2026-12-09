"""Master facade for the Indic Language Understanding Subsystem.

Phase 7 — Task 7.1: Coordinates language detection, safe normalization, legal reference extraction,
botanical ambiguity handling, and protected glossary matching into a unified typed result.
"""

from typing import List, Optional
from backend.app.schemas.multilingual import (
    LanguageCode,
    LanguageUnderstandingResult,
)
from backend.app.services.multilingual.botanical_recognizer import BotanicalTerminologyRecognizer
from backend.app.services.multilingual.glossary import ProtectedLegalGlossaryService
from backend.app.services.multilingual.language_detector import LanguageDetectionService
from backend.app.services.multilingual.legal_reference_extractor import LegalReferenceExtractor
from backend.app.services.multilingual.normalizer import QueryNormalizationService


class IndicLanguageUnderstandingSubsystem:
    """Master coordinator for Indic and multilingual query understanding."""

    def __init__(
        self,
        detector: Optional[LanguageDetectionService] = None,
        normalizer: Optional[QueryNormalizationService] = None,
        legal_extractor: Optional[LegalReferenceExtractor] = None,
        botanical_recognizer: Optional[BotanicalTerminologyRecognizer] = None,
        glossary_service: Optional[ProtectedLegalGlossaryService] = None,
    ) -> None:
        self.detector = detector or LanguageDetectionService()
        self.normalizer = normalizer or QueryNormalizationService()
        self.legal_extractor = legal_extractor or LegalReferenceExtractor()
        self.botanical_recognizer = botanical_recognizer or BotanicalTerminologyRecognizer()
        self.glossary_service = glossary_service or ProtectedLegalGlossaryService()

    def analyze_query(
        self,
        query: str,
        language_override: Optional[str] = None,
    ) -> LanguageUnderstandingResult:
        """Execute complete Indic language understanding and normalization pipeline.

        Args:
            query: Raw user query string.
            language_override: Optional explicit language code provided by user or client.

        Returns:
            LanguageUnderstandingResult containing normalized query, detected scripts,
            extracted legal references, recognized botanical entities, and protected terms.
        """
        raw_query = query or ""

        # Step 1: Safe Normalization (NFC, safe punctuation, Indic numeral mapping)
        normalized_query, norm_warnings = self.normalizer.normalize_query(raw_query)

        # Step 2: Language & Script Detection
        detected_lang, confidence, detected_scripts, primary_script, mixed_lang = (
            self.detector.detect_language(
                query=normalized_query if normalized_query else raw_query,
                language_override=language_override,
            )
        )

        override_code = LanguageCode(language_override.lower()) if language_override and language_override.lower() in [l.value for l in LanguageCode] else None

        # Step 2b: Dravidian Morphological Normalization for Retrieval (Telugu / Kannada)
        retrieval_query = normalized_query
        dravidian_warnings: List[str] = []
        if detected_lang in (LanguageCode.TELUGU, LanguageCode.KANNADA):
            retrieval_query, dravidian_warnings = self.normalizer.normalize_for_retrieval(
                query=normalized_query,
                language=detected_lang.value,
            )

        # Step 3: Legal Reference Extraction (across all 6 languages)
        # Extract from both normalized surface query and decomposed retrieval query
        legal_refs = self.legal_extractor.extract_legal_references(normalized_query)
        if retrieval_query != normalized_query:
            decomp_refs = self.legal_extractor.extract_legal_references(retrieval_query)
            seen_refs = {r.canonical_reference for r in legal_refs}
            for dr in decomp_refs:
                if dr.canonical_reference not in seen_refs:
                    legal_refs.append(dr)
                    seen_refs.add(dr.canonical_reference)

        # Step 4: Botanical & Ayurvedic Entity Recognition (preserving ADR-011 ambiguity)
        botanical_matches = self.botanical_recognizer.recognize_botanical_entities(normalized_query)

        # Step 5: Protected Glossary Term Matching
        protected_terms = self.glossary_service.find_protected_terms(
            query=normalized_query,
            language=detected_lang if detected_lang != LanguageCode.UNKNOWN else None,
        )
        if retrieval_query != normalized_query:
            decomp_terms = self.glossary_service.find_protected_terms(
                query=retrieval_query,
                language=detected_lang if detected_lang != LanguageCode.UNKNOWN else None,
            )
            seen_terms = {t.canonical_term for t in protected_terms}
            for dt in decomp_terms:
                if dt.canonical_term not in seen_terms:
                    protected_terms.append(dt)
                    seen_terms.add(dt.canonical_term)

        # Step 6: Identify Unresolved or Incomplete Terms
        unresolved_terms: List[str] = []
        for ref in legal_refs:
            if ref.is_ambiguous:
                unresolved_terms.append(f"Incomplete legal reference: '{ref.surface_text}'")

        for bot in botanical_matches:
            if bot.is_ambiguous:
                unresolved_terms.append(f"Ambiguous botanical taxon: '{bot.surface_term}' (Requires species clarification)")

        all_warnings = norm_warnings + dravidian_warnings

        return LanguageUnderstandingResult(
            original_query=raw_query,
            normalized_query=normalized_query,
            normalized_retrieval_query=retrieval_query if retrieval_query != normalized_query else None,
            detected_language=detected_lang,
            language_confidence=confidence,
            language_override=override_code,
            detected_scripts=detected_scripts,
            primary_script=primary_script,
            mixed_language=mixed_lang,
            legal_references=legal_refs,
            botanical_entities=botanical_matches,
            protected_terms=protected_terms,
            unresolved_terms=unresolved_terms,
            normalization_warnings=all_warnings,
            glossary_version=ProtectedLegalGlossaryService.VERSION,
        )

