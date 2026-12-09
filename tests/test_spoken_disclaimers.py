"""Unit tests for Localized Spoken Legal Disclaimer Service.

Validates:
- All six supported languages (en, hi, te, ta, kn, ml) return non-empty deterministic disclaimers.
- Verification that all 5 required semantic elements are tracked and verified in each language.
- Audit of review status: English baseline is human-reviewed; Indic languages are strictly marked
  as machine-assisted drafts pending qualified advocate review.
- Verification that native Indic scripts are returned (no accidental fallback to English).
- Handling of unsupported language codes.
"""

import pytest
from backend.app.schemas.multilingual import LanguageCode
from backend.app.services.speech.exceptions import UnsupportedLanguageError
from backend.app.services.speech.spoken_disclaimers import SpokenDisclaimerService


@pytest.fixture
def disclaimer_service() -> SpokenDisclaimerService:
    return SpokenDisclaimerService()


def test_all_six_languages_supported(disclaimer_service: SpokenDisclaimerService):
    supported = disclaimer_service.list_supported_languages()
    expected = [
        LanguageCode.ENGLISH,
        LanguageCode.HINDI,
        LanguageCode.TELUGU,
        LanguageCode.TAMIL,
        LanguageCode.KANNADA,
        LanguageCode.MALAYALAM,
    ]
    for lang in expected:
        assert lang in supported
        resp = disclaimer_service.get_disclaimer(lang)
        assert resp.language == lang
        assert len(resp.disclaimer_text) > 50
        assert len(resp.semantic_points) == 5


def test_five_required_semantic_elements(disclaimer_service: SpokenDisclaimerService):
    for lang in disclaimer_service.list_supported_languages():
        verification = disclaimer_service.verify_semantic_elements(lang)
        assert len(verification) == 5
        assert verification["informational_research_assistance"] is True
        assert verification["non_substitute_for_qualified_advice"] is True
        assert verification["verification_against_official_sources"] is True
        assert verification["authority_of_canonical_text"] is True
        assert verification["professional_consultation_required"] is True


def test_review_status_governance(disclaimer_service: SpokenDisclaimerService):
    # English baseline MUST be human_reviewed=True
    en_resp = disclaimer_service.get_disclaimer(LanguageCode.ENGLISH)
    assert en_resp.human_reviewed is True
    assert "verified" in en_resp.review_status

    # All Indic languages MUST be clearly flagged as pending advocate review
    indic_langs = [
        LanguageCode.HINDI,
        LanguageCode.TELUGU,
        LanguageCode.TAMIL,
        LanguageCode.KANNADA,
        LanguageCode.MALAYALAM,
    ]
    for lang in indic_langs:
        resp = disclaimer_service.get_disclaimer(lang)
        assert resp.human_reviewed is False
        assert "pending_formal_human_advocate_review" in resp.review_status


def test_no_accidental_english_fallback(disclaimer_service: SpokenDisclaimerService):
    # Hindi disclaimer must contain Devanagari script (\u0900-\u097F)
    hi_text = disclaimer_service.get_disclaimer(LanguageCode.HINDI).disclaimer_text
    assert any("\u0900" <= c <= "\u097F" for c in hi_text)

    # Telugu disclaimer must contain Telugu script (\u0C00-\u0C7F)
    te_text = disclaimer_service.get_disclaimer(LanguageCode.TELUGU).disclaimer_text
    assert any("\u0C00" <= c <= "\u0C7F" for c in te_text)

    # Tamil disclaimer must contain Tamil script (\u0B80-\u0BFF)
    ta_text = disclaimer_service.get_disclaimer(LanguageCode.TAMIL).disclaimer_text
    assert any("\u0B80" <= c <= "\u0BFF" for c in ta_text)

    # Kannada disclaimer must contain Kannada script (\u0C80-\u0CFF)
    kn_text = disclaimer_service.get_disclaimer(LanguageCode.KANNADA).disclaimer_text
    assert any("\u0C80" <= c <= "\u0CFF" for c in kn_text)

    # Malayalam disclaimer must contain Malayalam script (\u0D00-\u0D7F)
    ml_text = disclaimer_service.get_disclaimer(LanguageCode.MALAYALAM).disclaimer_text
    assert any("\u0D00" <= c <= "\u0D7F" for c in ml_text)


def test_unsupported_language_handling(disclaimer_service: SpokenDisclaimerService):
    # Passing an unsupported language code should raise UnsupportedLanguageError
    # We test with a dummy LanguageCode or cast if enum allows
    with pytest.raises(UnsupportedLanguageError):
        # Create an object or mock that is not in the supported list
        disclaimer_service.get_disclaimer("fr")  # type: ignore

    with pytest.raises(UnsupportedLanguageError):
        disclaimer_service.verify_semantic_elements("de")  # type: ignore


def test_traditional_knowledge_statutory_attribution_distinction(disclaimer_service: SpokenDisclaimerService):
    """Verify Section 3(p) is strictly patentability exclusion, Biological Diversity Act governs PIC/ABS, and TKDL is defensive prior art."""
    resp = disclaimer_service.get_disclaimer(LanguageCode.ENGLISH, domain="traditional_knowledge")
    notice = resp.domain_notice
    assert notice is not None

    # 1. Section 3(p) is described as a patentability exclusion under Patents Act 1970
    assert "patentability exclusion under Section 3(p) of the Patents Act, 1970" in notice

    # 2. Access, PIC and benefit-sharing are governed by Biological Diversity Act (NOT attributed to Section 3(p))
    assert "governed by the Biological Diversity Act" in notice
    assert "prior informed consent and benefit-sharing" in notice

    # 3. TKDL is defensive prior art evidence, not substitute for statutory approvals or community consent
    assert "defensive prior art evidence" in notice
    assert "does not substitute for statutory approvals or community consent" in notice
