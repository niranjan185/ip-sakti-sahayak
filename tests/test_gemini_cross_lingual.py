"""Tests for cross-lingual Gemini response-language enforcement, citation preservation, and fallback."""

from datetime import date
from typing import List
from unittest.mock import MagicMock

from backend.app.core.constants import (
    DocumentType,
    Jurisdiction,
    JurisdictionMode,
    LegalStatus,
)
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.generation.language_policy import ResponseLanguageValidator
from backend.app.services.generation.llm_service import LLMGenerationMetadata


def _make_tk_chunk() -> RetrievedChunk:
    meta = LegalDocumentChunkMetadata(
        document_id="doc-patents-1970",
        version_id="v1",
        title="The Patents Act, 1970",
        authority="Controller General of Patents",
        jurisdiction=Jurisdiction.INDIA,
        document_type=DocumentType.STATUTE,
        section_ref="Section 3(p)",
        effective_from=date(1972, 4, 20),
        status=LegalStatus.ACTIVE,
        retrieval_date=date(2026, 12, 6),
    )
    return RetrievedChunk(
        chunk_id="doc-patents-1970-sec-3-p",
        content=(
            "Section 3(p) states that an invention which, in effect, is traditional knowledge "
            "or which is an aggregation or duplication of known properties of traditionally known "
            "components is not an invention and is excluded from patentability."
        ),
        parent_context="[The Patents Act, 1970 > Section 3(p)]",
        structure_type="Section",
        page_start=12,
        page_end=12,
        score=0.92,
        distance=0.08,
        metadata=meta,
    )


def _make_stub_llm(responses: List[str | None]) -> MagicMock:
    stub = MagicMock()
    stub.is_configured = True
    stub.last_metadata = LLMGenerationMetadata(
        status="ok",
        model_name="gemini-3.5-flash-lite",
        latency_ms=420.0,
        prompt_tokens=150,
        completion_tokens=45,
        total_tokens=195,
    )
    stub.generate_text.side_effect = list(responses)
    return stub


def test_hi_to_en_cross_lingual_enforces_english_response():
    """Case 1: hi -> en passes explicit language separation constraints and returns validated English."""
    stub_llm = _make_stub_llm([
        "Under Section 3(p) of The Patents Act, 1970, an invention that is effectively "
        "traditional knowledge is excluded from patentability [Ref: doc-patents-1970 | Section 3(p) | v1]."
    ])
    generator = GroundedAnswerGenerator(llm_service=stub_llm)
    chunks = [_make_tk_chunk()]

    resp = generator.generate(
        query="क्या पारंपरिक ज्ञान भारतीय पेटेंट अधिनियम के तहत पेटेंट योग्य है?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="hi",
        response_language="en",
    )

    assert not resp.is_abstention
    assert stub_llm.generate_text.call_count == 1
    prompt_sent = stub_llm.generate_text.call_args[0][0]
    assert "QUERY LANGUAGE: Hindi in Devanagari script (hi)" in prompt_sent
    assert "MANDATORY RESPONSE LANGUAGE: English (en)" in prompt_sent
    assert "CITATION LANGUAGE: English (en)" in prompt_sent

    assert "Section 3(p)" in resp.answer
    assert "doc-patents-1970" in resp.citations[0].document_id
    ctx = resp.multilingual_context
    assert ctx["query_language"] == "hi"
    assert ctx["response_language"] == "en"
    assert ctx["citation_language"] == "en"
    assert ctx["synthesis_mode"] == "gemini_validated"
    assert ctx["generation_metadata"]["synthesis_mode"] == "gemini_validated"
    assert ResponseLanguageValidator().validate(resp.answer, LanguageCode.ENGLISH).is_valid


def test_en_to_hi_cross_lingual_invokes_gemini_with_hindi_constraint():
    """Case 2: en -> hi invokes Gemini with Hindi output constraint and canonical English citation."""
    stub_llm = _make_stub_llm([
        "भारतीय पेटेंट अधिनियम (The Patents Act, 1970) की Section 3(p) के अंतर्गत पारंपरिक ज्ञान पर आधारित "
        "आविष्कार पेटेंट योग्य नहीं हैं और इन्हें पेटेंट से बाहर रखा गया है [Ref: doc-patents-1970 | Section 3(p) | v1]।"
    ])
    generator = GroundedAnswerGenerator(llm_service=stub_llm)
    chunks = [_make_tk_chunk()]

    resp = generator.generate(
        query="Is traditional knowledge patentable under Indian law?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="en",
        response_language="hi",
    )

    assert not resp.is_abstention
    assert stub_llm.generate_text.call_count == 1
    prompt_sent = stub_llm.generate_text.call_args[0][0]
    assert "QUERY LANGUAGE: English (en)" in prompt_sent
    assert "MANDATORY RESPONSE LANGUAGE: Hindi in Devanagari script (hi)" in prompt_sent

    assert "पारंपरिक ज्ञान" in resp.answer
    assert "[Ref: doc-patents-1970 | Section 3(p) | v1]" in resp.answer
    assert len(resp.citations) == 1
    assert resp.citations[0].document_id == "doc-patents-1970"
    ctx = resp.multilingual_context
    assert ctx["query_language"] == "en"
    assert ctx["response_language"] == "hi"
    assert ctx["citation_language"] == "en"
    assert ctx["synthesis_mode"] == "gemini_validated"
    assert ResponseLanguageValidator().validate(resp.answer, LanguageCode.HINDI).is_valid


def test_te_to_en_cross_lingual_enforces_english_response():
    """Case 3: te -> en produces validated English response preserving query_language='te'."""
    stub_llm = _make_stub_llm([
        "Under Section 3(p), traditional knowledge is not an invention and cannot be patented "
        "[Ref: doc-patents-1970 | Section 3(p) | v1]."
    ])
    generator = GroundedAnswerGenerator(llm_service=stub_llm)
    chunks = [_make_tk_chunk()]

    resp = generator.generate(
        query="భారతీయ పేటెంట్ చట్టం ప్రకారం సాంప్రదాయ జ్ఞానానికి పేటెంట్ పొందవచ్చా?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="te",
        response_language="en",
    )

    assert not resp.is_abstention
    assert stub_llm.generate_text.call_count == 1
    prompt_sent = stub_llm.generate_text.call_args[0][0]
    assert "QUERY LANGUAGE: Telugu in Telugu script (te)" in prompt_sent
    assert "MANDATORY RESPONSE LANGUAGE: English (en)" in prompt_sent

    ctx = resp.multilingual_context
    assert ctx["query_language"] == "te"
    assert ctx["response_language"] == "en"
    assert ctx["citation_language"] == "en"
    assert ctx["synthesis_mode"] == "gemini_validated"


def test_en_to_te_cross_lingual_invokes_gemini_with_telugu_constraint():
    """Case 4: en -> te validates Telugu explanation while keeping canonical English citations."""
    stub_llm = _make_stub_llm([
        "The Patents Act, 1970 లోని Section 3(p) ప్రకారం, సాంప్రదాయ జ్ఞానం ఆధారిత ఆవిష్కరణలు "
        "పేటెంట్ పరిధిలోకి రావు మరియు పేటెంట్‌కు అర్హం కాదు [Ref: doc-patents-1970 | Section 3(p) | v1]."
    ])
    generator = GroundedAnswerGenerator(llm_service=stub_llm)
    chunks = [_make_tk_chunk()]

    resp = generator.generate(
        query="Is traditional knowledge patentable under Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="en",
        response_language="te",
    )

    assert not resp.is_abstention
    assert stub_llm.generate_text.call_count == 1
    prompt_sent = stub_llm.generate_text.call_args[0][0]
    assert "QUERY LANGUAGE: English (en)" in prompt_sent
    assert "MANDATORY RESPONSE LANGUAGE: Telugu in Telugu script (te)" in prompt_sent

    assert "సాంప్రదాయ జ్ఞానం" in resp.answer
    assert "[Ref: doc-patents-1970 | Section 3(p) | v1]" in resp.answer
    ctx = resp.multilingual_context
    assert ctx["query_language"] == "en"
    assert ctx["response_language"] == "te"
    assert ctx["citation_language"] == "en"
    assert ctx["synthesis_mode"] == "gemini_validated"


def test_hi_to_hi_same_language_indic_bypasses_gemini():
    """Case 5: hi -> hi preserves existing deterministic bypass of Gemini."""
    stub_llm = _make_stub_llm(["SHOULD NOT BE CALLED"])
    generator = GroundedAnswerGenerator(llm_service=stub_llm)
    chunks = [_make_tk_chunk()]

    resp = generator.generate(
        query="क्या पारंपरिक ज्ञान पेटेंट योग्य है?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="hi",
        response_language="hi",
    )

    assert not resp.is_abstention
    assert stub_llm.generate_text.call_count == 0
    ctx = resp.multilingual_context
    assert ctx["query_language"] == "hi"
    assert ctx["response_language"] == "hi"
    assert ctx["citation_language"] == "en"
    assert ctx["synthesis_mode"] == "deterministic"
    assert len(resp.citations) >= 1


def test_en_to_en_standard_gemini_flow_preserved():
    """Case 6: en -> en standard Gemini synthesis and validation flow remains intact."""
    stub_llm = _make_stub_llm([
        "Traditional knowledge is excluded from patentability under Section 3(p) "
        "[Ref: doc-patents-1970 | Section 3(p) | v1]."
    ])
    generator = GroundedAnswerGenerator(llm_service=stub_llm)
    chunks = [_make_tk_chunk()]

    resp = generator.generate(
        query="Is traditional knowledge patentable?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="en",
        response_language="en",
    )

    assert not resp.is_abstention
    assert stub_llm.generate_text.call_count == 1
    ctx = resp.multilingual_context
    assert ctx["query_language"] == "en"
    assert ctx["response_language"] == "en"
    assert ctx["citation_language"] == "en"
    assert ctx["synthesis_mode"] == "gemini_validated"


def test_mixed_indic_and_english_legal_botanical_terminology_allowed():
    """Case 7: Mixed Indic prose + English Act names, Section refs, and Latin binomials pass without false positives."""
    validator = ResponseLanguageValidator()

    hindi_mixed = (
        "The Patents Act, 1970 की Section 3(p) और Biological Diversity Act, 2002 के तहत "
        "पारंपरिक ज्ञान तथा Bacopa monnieri और Centella asiatica से संबंधित उपयोग "
        "वैधानिक अनुपालन के अधीन हैं [Ref: doc-patents-1970 | Section 3(p) | v1]।"
    )
    hi_res = validator.validate(hindi_mixed, LanguageCode.HINDI)
    assert hi_res.is_valid, hi_res.reason

    english_with_latin = (
        "Under The Patents Act, 1970 (Section 3(p)), uses involving Bacopa monnieri and "
        "Centella asiatica derived from traditional knowledge are excluded from patentability "
        "[Ref: doc-patents-1970 | Section 3(p) | v1]."
    )
    en_res = validator.validate(english_with_latin, LanguageCode.ENGLISH)
    assert en_res.is_valid, en_res.reason


def test_citation_preservation_across_translation_and_rejection_of_translated_tags():
    """Case 8: Translated or altered citation tags are rejected and deterministic fallback restores canonical tags."""
    # Gemini translates citation tag instead of keeping [Ref: doc-patents-1970 | Section 3(p) | v1]
    stub_llm = _make_stub_llm([
        "पारंपरिक ज्ञान भारतीय कानून के अंतर्गत पेटेंट योग्य नहीं है "
        "[दस्तावेज़: doc-patents-1970 | अनुभाग 3(p) | v1]।"
    ])
    generator = GroundedAnswerGenerator(llm_service=stub_llm)
    chunks = [_make_tk_chunk()]

    resp = generator.generate(
        query="Is traditional knowledge patentable?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="en",
        response_language="hi",
    )

    assert not resp.is_abstention
    assert stub_llm.generate_text.call_count == 1
    ctx = resp.multilingual_context
    assert ctx["synthesis_mode"] == "deterministic_fallback"
    assert ctx["generation_metadata"]["fallback_reason"] == "gemini_validation_rejected"
    assert "[Ref: doc-patents-1970 | Section 3(p) | v1]" in resp.answer
    assert resp.citations[0].document_id == "doc-patents-1970"


def test_original_statutory_quotation_preserved_in_indic_response():
    """Case 9: Quoted English statutory excerpts inside Indic explanations do not trigger language mismatch."""
    quoted_hindi = (
        "भारतीय पेटेंट अधिनियम की Section 3(p) के अनुसार पारंपरिक ज्ञान पर आधारित आविष्कार पेटेंट योग्य नहीं हैं। "
        'मूल वैधानिक पाठ (Original Source — en): "an invention which, in effect, is traditional knowledge '
        'or which is an aggregation or duplication of known properties of traditionally known components is not an invention" '
        "[Ref: doc-patents-1970 | Section 3(p) | v1]।"
    )
    stub_llm = _make_stub_llm([quoted_hindi])
    generator = GroundedAnswerGenerator(llm_service=stub_llm)
    chunks = [_make_tk_chunk()]

    resp = generator.generate(
        query="What does Section 3(p) state about traditional knowledge and patentability?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="en",
        response_language="hi",
    )

    assert not resp.is_abstention
    assert resp.multilingual_context["synthesis_mode"] == "gemini_validated"
    assert '"an invention which, in effect, is traditional knowledge' in resp.answer


def test_language_mismatch_triggers_deterministic_fallback_both_directions():
    """Case 10: Language mismatch (hi->en returning Hindi; en->hi returning English/Telugu) triggers deterministic fallback."""
    chunks = [_make_tk_chunk()]

    # 10a. hi -> en where Gemini mistakenly returns Hindi prose (exact live defect reproduced)
    stub_hi_mismatch = _make_stub_llm([
        "भारतीय पेटेंट अधिनियम, 1970 के तहत, Section 3(p) के अनुसार पारंपरिक ज्ञान को पेटेंट से बाहर रखा गया है "
        "[Ref: doc-patents-1970 | Section 3(p) | v1]।"
    ])
    gen_en = GroundedAnswerGenerator(llm_service=stub_hi_mismatch)
    resp_en = gen_en.generate(
        query="क्या पारंपरिक ज्ञान भारतीय पेटेंट अधिनियम के तहत पेटेंट योग्य है?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="hi",
        response_language="en",
    )
    assert not resp_en.is_abstention
    assert resp_en.multilingual_context["synthesis_mode"] == "deterministic_fallback"
    assert resp_en.multilingual_context["generation_metadata"]["fallback_reason"] == "response_language_mismatch"
    assert resp_en.multilingual_context["response_language"] == "en"
    assert ResponseLanguageValidator().validate(resp_en.answer, LanguageCode.ENGLISH).is_valid

    # 10b. en -> hi where Gemini mistakenly replies in English
    stub_en_mismatch = _make_stub_llm([
        "Traditional knowledge is excluded from patentability under Section 3(p) "
        "[Ref: doc-patents-1970 | Section 3(p) | v1]."
    ])
    gen_hi = GroundedAnswerGenerator(llm_service=stub_en_mismatch)
    resp_hi = gen_hi.generate(
        query="Is traditional knowledge patentable under Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="en",
        response_language="hi",
    )
    assert not resp_hi.is_abstention
    assert resp_hi.multilingual_context["synthesis_mode"] == "deterministic_fallback"
    assert resp_hi.multilingual_context["generation_metadata"]["fallback_reason"] == "response_language_mismatch"
    assert resp_hi.multilingual_context["response_language"] == "hi"
    assert ResponseLanguageValidator().validate(resp_hi.answer, LanguageCode.HINDI).is_valid

    # 10c. en -> te where Gemini mistakenly replies in Hindi Devanagari
    stub_script_mismatch = _make_stub_llm([
        "भारतीय पेटेंट अधिनियम की Section 3(p) के तहत पारंपरिक ज्ञान पेटेंट योग्य नहीं है "
        "[Ref: doc-patents-1970 | Section 3(p) | v1]।"
    ])
    gen_te = GroundedAnswerGenerator(llm_service=stub_script_mismatch)
    resp_te = gen_te.generate(
        query="Is traditional knowledge patentable under Section 3(p)?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=chunks,
        query_language="en",
        response_language="te",
    )
    assert not resp_te.is_abstention
    assert resp_te.multilingual_context["synthesis_mode"] == "deterministic_fallback"
    assert resp_te.multilingual_context["generation_metadata"]["fallback_reason"] == "response_language_mismatch"
    assert resp_te.multilingual_context["response_language"] == "te"
    assert ResponseLanguageValidator().validate(resp_te.answer, LanguageCode.TELUGU).is_valid
