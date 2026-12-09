"""Comprehensive test suite for Phase 7 — Task 7.1: Indic Language Understanding,
Safe Normalization, Protected Legal Glossaries, and Legal Reference Extraction.

Adheres strictly to ADR-011, ADR-009, and ADR-015 constraints.
"""

import pytest
from backend.app.schemas.multilingual import (
    GlossaryCategory,
    LanguageCode,
    LanguageUnderstandingResult,
    LegalProvisionKind,
    ScriptType,
)
from backend.app.services.multilingual.botanical_recognizer import BotanicalTerminologyRecognizer
from backend.app.services.multilingual.facade import IndicLanguageUnderstandingSubsystem
from backend.app.services.multilingual.glossary import ProtectedLegalGlossaryService
from backend.app.services.multilingual.language_detector import LanguageDetectionService
from backend.app.services.multilingual.legal_reference_extractor import LegalReferenceExtractor
from backend.app.services.multilingual.normalizer import QueryNormalizationService


# =============================================================================
# 1. LANGUAGE DETECTION TESTS
# =============================================================================

class TestLanguageDetection:
    """Verifies language and script identification across all 6 languages and edge cases."""

    @pytest.fixture
    def detector(self):
        return LanguageDetectionService()

    def test_detect_english(self, detector):
        query = "Is Ashwagandha extract patentable under Section 3(p) of the Patents Act?"
        lang, conf, scripts, primary, mixed = detector.detect_language(query)
        assert lang == LanguageCode.ENGLISH
        assert conf >= 0.90
        assert ScriptType.LATIN.value in scripts
        assert primary == ScriptType.LATIN.value
        assert mixed is False

    def test_detect_hindi(self, detector):
        query = "क्या अश्वगंधा अर्क धारा 3(p) के तहत पेटेंट योग्य है?"
        lang, conf, scripts, primary, mixed = detector.detect_language(query)
        assert lang == LanguageCode.HINDI
        assert conf >= 0.85
        assert ScriptType.DEVANAGARI.value in scripts
        assert primary == ScriptType.DEVANAGARI.value

    def test_detect_telugu(self, detector):
        query = "అశ్వగంధ సారం సెక్షన్ 3(p) కింద పేటెంట్ పొందగలదా?"
        lang, conf, scripts, primary, mixed = detector.detect_language(query)
        assert lang == LanguageCode.TELUGU
        assert conf >= 0.85
        assert ScriptType.TELUGU.value in scripts
        assert primary == ScriptType.TELUGU.value

    def test_detect_tamil(self, detector):
        query = "அஸ்வகந்தா சாறு பிரிவு 3(p) இன் கீழ் காப்புரிமை பெற முடியுமா?"
        lang, conf, scripts, primary, mixed = detector.detect_language(query)
        assert lang == LanguageCode.TAMIL
        assert conf >= 0.85
        assert ScriptType.TAMIL.value in scripts
        assert primary == ScriptType.TAMIL.value

    def test_detect_kannada(self, detector):
        query = "ಅಶ್ವಗಂಧ ಸಾರವು ಕಲಂ 3(p) ಅಡಿಯಲ್ಲಿ ಪೇಟೆಂಟ್ ಪಡೆಯಬಹುದೇ?"
        lang, conf, scripts, primary, mixed = detector.detect_language(query)
        assert lang == LanguageCode.KANNADA
        assert conf >= 0.85
        assert ScriptType.KANNADA.value in scripts
        assert primary == ScriptType.KANNADA.value

    def test_detect_malayalam(self, detector):
        query = "അശ്വഗന്ധ സത്ത് വകുപ്പ് 3(p) പ്രകാരം പേറ്റന്റ് ചെയ്യാൻ കഴിയുമോ?"
        lang, conf, scripts, primary, mixed = detector.detect_language(query)
        assert lang == LanguageCode.MALAYALAM
        assert conf >= 0.85
        assert ScriptType.MALAYALAM.value in scripts
        assert primary == ScriptType.MALAYALAM.value

    def test_detect_short_query(self, detector):
        # Very short single letter or token
        lang, conf, _, _, _ = detector.detect_language("hi")
        assert lang == LanguageCode.ENGLISH
        assert conf <= 0.70  # Calibrated lower confidence on tiny inputs

    def test_detect_empty_and_whitespace(self, detector):
        lang, conf, scripts, _, _ = detector.detect_language("   \t\n  ")
        assert lang == LanguageCode.UNKNOWN
        assert conf == 0.0
        assert len(scripts) == 0

    def test_detect_punctuation_only(self, detector):
        lang, conf, scripts, _, _ = detector.detect_language("??? ... !!!")
        assert lang == LanguageCode.UNKNOWN
        assert conf == 0.0

    def test_detect_mixed_code_switching(self, detector):
        # Native Indic script mixed with English legal pinpoint
        query = "आयुर्वेद आहार FSSAI regulations के अंतर्गत Section 3(p) का क्या नियम है?"
        lang, conf, scripts, primary, mixed = detector.detect_language(query)
        assert lang == LanguageCode.HINDI
        assert mixed is True
        assert ScriptType.DEVANAGARI.value in scripts
        assert ScriptType.LATIN.value in scripts

    def test_detect_transliterated_hinglish(self, detector):
        query = "kya ashwagandha par patent mil sakta hai aur kaise apply karein?"
        lang, conf, scripts, primary, mixed = detector.detect_language(query)
        assert lang == LanguageCode.HINDI
        assert conf >= 0.75
        assert primary == ScriptType.LATIN.value
        assert mixed is True

    def test_detect_unsupported_script(self, detector):
        # Cyrillic query
        query = "Патент на традиционные знания в Индии"
        lang, conf, scripts, _, _ = detector.detect_language(query)
        assert lang == LanguageCode.UNSUPPORTED
        assert "UnsupportedScript" in scripts

    def test_explicit_language_override(self, detector):
        # Query written in English, but user explicitly set override to Telugu
        query = "Can traditional knowledge be patented?"
        lang, conf, _, _, _ = detector.detect_language(query, language_override="te")
        assert lang == LanguageCode.TELUGU
        assert conf == 1.0


# =============================================================================
# 2. QUERY NORMALIZATION TESTS
# =============================================================================

class TestQueryNormalization:
    """Verifies non-destructive Unicode normalization and legal punctuation preservation."""

    @pytest.fixture
    def normalizer(self):
        return QueryNormalizationService()

    def test_whitespace_normalization(self, normalizer):
        query = "   Is   Ashwagandha    extract  \t\t patentable?   "
        normalized, warnings = normalizer.normalize_query(query)
        assert normalized == "Is Ashwagandha extract patentable?"

    def test_unicode_nfc_normalization(self, normalizer):
        # Decomposed e + acute vs composed é
        decomposed = "patente\u0301"
        normalized, _ = normalizer.normalize_query(decomposed)
        assert normalized == "patenté"

    def test_preserve_legal_punctuation(self, normalizer):
        query = "Section 3(p), Rule 158B, and Chapter IV-A [The Patents Act, 1970]."
        normalized, _ = normalizer.normalize_query(query)
        assert "Section 3(p)" in normalized
        assert "Rule 158B" in normalized
        assert "Chapter IV-A" in normalized
        assert "[The Patents Act, 1970]" in normalized

    def test_preserve_latin_binomials(self, normalizer):
        query = "Does Withania somnifera (L.) Dunal qualify as a biological resource?"
        normalized, _ = normalizer.normalize_query(query)
        assert "Withania somnifera (L.) Dunal" in normalized

    def test_preserve_sanskrit_iast_diacritics(self, normalizer):
        query = "Is Aśvagandhā or Haridrā described as a Rasāyana in Caraka Saṃhitā?"
        normalized, _ = normalizer.normalize_query(query)
        assert "Aśvagandhā" in normalized
        assert "Haridrā" in normalized
        assert "Rasāyana" in normalized
        assert "Caraka Saṃhitā" in normalized

    def test_indic_digits_normalization_devanagari(self, normalizer):
        query = "धारा ३(p) पेटेंट अधिनियम १९७०"
        normalized, warnings = normalizer.normalize_query(query)
        assert "धारा 3(p)" in normalized
        assert "1970" in normalized
        assert len(warnings) > 0

    def test_indic_digits_normalization_telugu(self, normalizer):
        query = "సెక్షన్ ౩(p) పేటెంట్ చట్టం ౧౯౭౦"
        normalized, warnings = normalizer.normalize_query(query)
        assert "సెక్షన్ 3(p)" in normalized
        assert "1970" in normalized
        assert len(warnings) > 0

    def test_indic_digits_normalization_kannada(self, normalizer):
        query = "ಕಲಂ ೩(p) ಕಾಯ್ದೆ ೧೯೭೦"
        normalized, warnings = normalizer.normalize_query(query)
        assert "ಕಲಂ 3(p)" in normalized
        assert "1970" in normalized

    def test_indic_digits_normalization_malayalam(self, normalizer):
        query = "വകുപ്പ് ൩(p) നിയമം ൧൯൭൦"
        normalized, warnings = normalizer.normalize_query(query)
        assert "വകുപ്പ് 3(p)" in normalized
        assert "1970" in normalized

    def test_collapse_repetitive_punctuation(self, normalizer):
        query = "Is this patentable???? Really!!!!"
        normalized, _ = normalizer.normalize_query(query)
        assert normalized == "Is this patentable? Really!"


# =============================================================================
# 3. LEGAL REFERENCE EXTRACTION TESTS
# =============================================================================

class TestLegalReferenceExtraction:
    """Verifies cross-lingual legal pinpoint extraction across all 6 target languages."""

    @pytest.fixture
    def extractor(self):
        return LegalReferenceExtractor()

    def test_extract_english_section(self, extractor):
        query = "Is formulation patentable under Section 3(p) of the Patents Act?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 1
        assert refs[0].canonical_reference == "Section 3(p)"
        assert refs[0].provision_kind == LegalProvisionKind.SECTION
        assert refs[0].primary_number == "3"
        assert refs[0].sub_pinpoint == "p"
        assert refs[0].instrument_hint == "The Patents Act, 1970"
        assert refs[0].is_ambiguous is False

    def test_extract_hindi_section(self, extractor):
        query = "क्या धारा 3(p) के तहत पारंपरिक ज्ञान पेटेंट से बाहर है?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 1
        assert refs[0].canonical_reference == "Section 3(p)"
        assert refs[0].provision_kind == LegalProvisionKind.SECTION
        assert refs[0].surface_text == "धारा 3(p)"
        assert refs[0].instrument_hint == "The Patents Act, 1970"

    def test_extract_telugu_section(self, extractor):
        query = "సెక్షన్ 3(p) కింద అశ్వగంధకు పేటెంట్ లభిస్తుందా?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 1
        assert refs[0].canonical_reference == "Section 3(p)"
        assert refs[0].surface_text == "సెక్షన్ 3(p)"

    def test_extract_tamil_section(self, extractor):
        query = "பிரிவு 3(p) இன் கீழ் காப்புரிமை பெற இயலுமா?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 1
        assert refs[0].canonical_reference == "Section 3(p)"
        assert refs[0].surface_text == "பிரிவு 3(p)"

    def test_extract_kannada_section(self, extractor):
        query = "ಕಲಂ 3(p) ಅಡಿಯಲ್ಲಿ ಪೇಟೆಂಟ್ ಅರ್ಜಿ ಸಲ್ಲಿಸಬಹುದೇ?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 1
        assert refs[0].canonical_reference == "Section 3(p)"
        assert refs[0].surface_text == "ಕಲಂ 3(p)"

    def test_extract_malayalam_section(self, extractor):
        query = "വകുപ്പ് 3(p) പ്രകാരം പരമ്പരാഗത അറിവ് പേറ്റന്റ് ചെയ്യാൻ കഴിയുമോ?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 1
        assert refs[0].canonical_reference == "Section 3(p)"
        assert refs[0].surface_text == "വകുപ്പ് 3(p)"

    def test_extract_rule_reference(self, extractor):
        query = "What safety evidence is required under Rule 158B for classical drugs?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 1
        assert refs[0].canonical_reference == "Rule 158B"
        assert refs[0].provision_kind == LegalProvisionKind.RULE
        assert refs[0].instrument_hint == "The Drugs and Cosmetics Act, 1940"

    def test_extract_article_reference(self, extractor):
        query = "How does Article 27 of the TRIPS agreement apply to biodiversity?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 1
        assert refs[0].canonical_reference == "Article 27"
        assert refs[0].provision_kind == LegalProvisionKind.ARTICLE
        assert refs[0].instrument_hint == "WTO TRIPS Agreement"

    def test_extract_schedule_reference(self, extractor):
        query = "Are classical books listed in the First Schedule of the DCA?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 1
        assert refs[0].canonical_reference == "The First Schedule"
        assert refs[0].provision_kind == LegalProvisionKind.SCHEDULE

    def test_incomplete_standalone_section_flagged_ambiguous(self, extractor):
        query = "What does the section say regarding traditional knowledge?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 1
        assert refs[0].is_ambiguous is True
        assert refs[0].is_verified_format is False
        assert "Incomplete" in refs[0].notes

    def test_no_false_positive_on_plain_text(self, extractor):
        query = "How to cultivate Ashwagandha and harvest its roots?"
        refs = extractor.extract_legal_references(query)
        assert len(refs) == 0


# =============================================================================
# 4. BOTANICAL AND AYURVEDA TERMINOLOGY RECOGNITION TESTS
# =============================================================================

class TestBotanicalTerminologyRecognition:
    """Verifies botanical entity recognition and ADR-011 ambiguity preservation."""

    @pytest.fixture
    def recognizer(self):
        return BotanicalTerminologyRecognizer()

    def test_unambiguous_ashwagandha_recognition(self, recognizer):
        query = "Is Ashwagandha extract patentable?"
        matches = recognizer.recognize_botanical_entities(query)
        assert len(matches) == 1
        match = matches[0]
        assert match.entity_id == "bot-ashwagandha"
        assert match.sanskrit_name == "Ashwagandha"
        assert match.accepted_binomial == "Withania somnifera"
        assert match.is_ambiguous is False
        assert match.ambiguity_status == "UNAMBIGUOUS"

    def test_unambiguous_ashwagandha_hindi(self, recognizer):
        query = "क्या अश्वगंधा की खेती के लिए एनबीए अनुमति आवश्यक है?"
        matches = recognizer.recognize_botanical_entities(query)
        assert len(matches) == 1
        assert matches[0].entity_id == "bot-ashwagandha"

    def test_unambiguous_ashwagandha_telugu(self, recognizer):
        query = "పెన్నేరు వేర్ల ఎగుమతికి నిబంధనలు ఏమిటి?"
        matches = recognizer.recognize_botanical_entities(query)
        assert len(matches) == 1
        assert matches[0].entity_id == "bot-ashwagandha"

    def test_unambiguous_ashwagandha_tamil(self, recognizer):
        query = "அமுக்கரா கிழங்கு ஏற்றுமதிக்கு அனுமதி தேவையா?"
        matches = recognizer.recognize_botanical_entities(query)
        assert len(matches) == 1
        assert matches[0].entity_id == "bot-ashwagandha"

    def test_brahmi_adr011_multi_species_ambiguity_preservation(self, recognizer):
        query = "Can Brahmi oil be patented as a hair treatment?"
        matches = recognizer.recognize_botanical_entities(query)
        assert len(matches) == 1
        match = matches[0]
        assert match.entity_id == "bot-brahmi"
        # ADR-011 Mandate: Ambiguity must NOT be silently resolved
        assert match.is_ambiguous is True
        assert match.ambiguity_status == "MULTI_SPECIES_AMBIGUOUS"
        assert match.accepted_binomial is None  # Must remain None when ambiguous
        assert len(match.candidate_species) == 2

        binomials = [c.binomial for c in match.candidate_species]
        assert "Bacopa monnieri" in binomials
        assert "Centella asiatica" in binomials
        assert match.clarification_prompt is not None

    def test_shankhapushpi_adr011_multi_species_ambiguity_preservation(self, recognizer):
        query = "क्या शंखपुष्पी सीरप का पेटेंट संभव है?"
        matches = recognizer.recognize_botanical_entities(query)
        assert len(matches) == 1
        match = matches[0]
        assert match.entity_id == "bot-shankhapushpi"
        assert match.is_ambiguous is True
        assert match.ambiguity_status == "MULTI_SPECIES_AMBIGUOUS"
        assert len(match.candidate_species) >= 3

        binomials = [c.binomial for c in match.candidate_species]
        assert "Convolvulus pluricaulis" in binomials
        assert "Evolvulus alsinoides" in binomials
        assert "Clitoria ternatea" in binomials

    def test_unknown_botanical_term_does_not_invent_entity(self, recognizer):
        query = "Is lavender extract patentable in India?"
        matches = recognizer.recognize_botanical_entities(query)
        # Lavender is not an Ayurvedic canonical entity in the registered PCIM&H taxonomy
        assert len(matches) == 0


# =============================================================================
# 5. PROTECTED LEGAL GLOSSARY TESTS
# =============================================================================

class TestProtectedLegalGlossary:
    """Verifies glossary schema completeness across Categories A-J and versioning."""

    @pytest.fixture
    def glossary(self):
        return ProtectedLegalGlossaryService()

    def test_glossary_version(self, glossary):
        assert glossary.VERSION == "1.0.0"

    def test_find_statutory_terms_english(self, glossary):
        query = "Does the Traditional Knowledge Exclusion apply to patent claims?"
        matches = glossary.find_protected_terms(query, language=LanguageCode.ENGLISH)
        terms = [m.canonical_term for m in matches]
        assert "Traditional Knowledge Exclusion" in terms

    def test_find_statutory_terms_hindi(self, glossary):
        query = "क्या जैविक विविधता अधिनियम के तहत पहुंच और लाभ साझाकरण आवश्यक है?"
        matches = glossary.find_protected_terms(query, language=LanguageCode.HINDI)
        terms = [m.canonical_term for m in matches]
        assert "The Biological Diversity Act, 2002" in terms
        assert "Access and Benefit Sharing" in terms

    def test_find_legal_references(self, glossary):
        query = "Compliance under Rule 158B of Drugs and Cosmetics Rules."
        matches = glossary.find_protected_terms(query)
        terms = [m.canonical_term for m in matches]
        assert "Rule 158B" in terms
        assert "The Drugs and Cosmetics Act, 1940" in terms

    def test_find_international_treaties(self, glossary):
        query = "Obligations under the WTO TRIPS Agreement and Nagoya Protocol on ABS."
        matches = glossary.find_protected_terms(query)
        terms = [m.canonical_term for m in matches]
        assert "WTO TRIPS Agreement" in terms
        assert "Nagoya Protocol on ABS" in terms

    def test_find_ayurveda_terminology(self, glossary):
        query = "Labelling standards for Ayurveda Aahar products under FSSAI."
        matches = glossary.find_protected_terms(query)
        terms = [m.canonical_term for m in matches]
        assert "Ayurveda Aahar" in terms

    def test_get_entries_by_category(self, glossary):
        stat_entries = glossary.get_entries_by_category(GlossaryCategory.STATUTORY_TERMINOLOGY)
        assert len(stat_entries) >= 5
        treaty_entries = glossary.get_entries_by_category(GlossaryCategory.INTERNATIONAL_TREATIES)
        assert len(treaty_entries) >= 3


# =============================================================================
# 6. MASTER INDIC LANGUAGE UNDERSTANDING SUBSYSTEM INTEGRATION
# =============================================================================

class TestIndicLanguageUnderstandingSubsystem:
    """Verifies end-to-end integration across Hindi, Telugu, Tamil, Kannada, Malayalam, and English."""

    @pytest.fixture
    def subsystem(self):
        return IndicLanguageUnderstandingSubsystem()

    def test_end_to_end_english_query(self, subsystem):
        query = "Is Ashwagandha root extract patentable under Section 3(p) of the Patents Act?"
        result = subsystem.analyze_query(query)
        assert isinstance(result, LanguageUnderstandingResult)
        assert result.original_query == query
        assert result.detected_language == LanguageCode.ENGLISH
        assert result.language_confidence >= 0.90
        assert len(result.legal_references) == 1
        assert result.legal_references[0].canonical_reference == "Section 3(p)"
        assert len(result.botanical_entities) == 1
        assert result.botanical_entities[0].entity_id == "bot-ashwagandha"
        assert result.botanical_entities[0].is_ambiguous is False
        assert len(result.unresolved_terms) == 0

    def test_end_to_end_hindi_query(self, subsystem):
        query = "क्या अश्वगंधा अर्क धारा ३(p) के तहत पेटेंट योग्य है?"
        result = subsystem.analyze_query(query)
        assert result.detected_language == LanguageCode.HINDI
        assert result.language_confidence >= 0.85
        assert "धारा 3(p)" in result.normalized_query  # Indic numeral normalized
        assert len(result.legal_references) == 1
        assert result.legal_references[0].canonical_reference == "Section 3(p)"
        assert len(result.botanical_entities) == 1
        assert result.botanical_entities[0].entity_id == "bot-ashwagandha"

    def test_end_to_end_telugu_query(self, subsystem):
        query = "అశ్వగంధ సారం సెక్షన్ 3(p) కింద పేటెంట్ పొందగలదా?"
        result = subsystem.analyze_query(query)
        assert result.detected_language == LanguageCode.TELUGU
        assert result.language_confidence >= 0.85
        assert len(result.legal_references) == 1
        assert result.legal_references[0].canonical_reference == "Section 3(p)"
        assert len(result.botanical_entities) == 1
        assert result.botanical_entities[0].entity_id == "bot-ashwagandha"

    def test_end_to_end_tamil_query(self, subsystem):
        query = "அஸ்வகந்தா சாறு பிரிவு 3(p) இன் கீழ் காப்புரிமை பெற முடியுமா?"
        result = subsystem.analyze_query(query)
        assert result.detected_language == LanguageCode.TAMIL
        assert result.language_confidence >= 0.85
        assert len(result.legal_references) == 1
        assert result.legal_references[0].canonical_reference == "Section 3(p)"
        assert len(result.botanical_entities) == 1

    def test_end_to_end_kannada_query(self, subsystem):
        query = "ಅಶ್ವಗಂಧ ಸಾರವು ಕಲಂ 3(p) ಅಡಿಯಲ್ಲಿ ಪೇಟೆಂಟ್ ಪಡೆಯಬಹುದೇ?"
        result = subsystem.analyze_query(query)
        assert result.detected_language == LanguageCode.KANNADA
        assert result.language_confidence >= 0.85
        assert len(result.legal_references) == 1
        assert result.legal_references[0].canonical_reference == "Section 3(p)"
        assert len(result.botanical_entities) == 1

    def test_end_to_end_malayalam_query(self, subsystem):
        query = "അശ്വഗന്ധ സത്ത് വകുപ്പ് 3(p) പ്രകാരം പേറ്റന്റ് ചെയ്യാൻ കഴിയുമോ?"
        result = subsystem.analyze_query(query)
        assert result.detected_language == LanguageCode.MALAYALAM
        assert result.language_confidence >= 0.85
        assert len(result.legal_references) == 1
        assert result.legal_references[0].canonical_reference == "Section 3(p)"
        assert len(result.botanical_entities) == 1

    def test_end_to_end_brahmi_ambiguity_warning(self, subsystem):
        query = "Can Brahmi extract be patented under Section 3(e)?"
        result = subsystem.analyze_query(query)
        assert len(result.botanical_entities) == 1
        assert result.botanical_entities[0].is_ambiguous is True
        assert len(result.unresolved_terms) == 1
        assert "Ambiguous botanical taxon" in result.unresolved_terms[0]

    def test_end_to_end_incomplete_section_warning(self, subsystem):
        query = "What does the section say about patentability exclusions?"
        result = subsystem.analyze_query(query)
        assert len(result.legal_references) == 1
        assert result.legal_references[0].is_ambiguous is True
        assert any("Incomplete legal reference" in term for term in result.unresolved_terms)

    def test_original_query_preserved_strictly(self, subsystem):
        query = "   धारा  ३(p)   के   तहत...   "
        result = subsystem.analyze_query(query)
        # Proof that original query is NOT overwritten
        assert result.original_query == query
        assert result.normalized_query == "धारा 3(p) के तहत..."

