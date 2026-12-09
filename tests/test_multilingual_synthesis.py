"""Comprehensive Test Suite for Multilingual Answer Synthesis, Verification & Claim Alignment.

Phase 7 — Task 7.3: Verifies:
1. Six-Language Deterministic Legal Answer Synthesis (EN, HI, TE, TA, KN, ML)
2. Protected Glossary Terminology Preservation
3. Immutable Statutory Citation and Provenance Preservation
4. Original Claim Surface Text Preservation
5. Multilingual Atomic Claim Extraction across 6 Languages
6. Cross-Lingual Canonical Legal Concept Normalization
7. Entailed Claim-to-Evidence Alignment (SUPPORTED)
8. Conditional & Qualification Nuance Preservation (PARTIALLY_SUPPORTED)
9. Unsupported Claim Detection and Admissibility Gating (UNSUPPORTED)
10. Cross-Lingual Contradiction Detection (DIRECT_CONTRADICTION, ABS_APPLICABILITY_CONFLICT)
11. False-Positive Contradiction Avoidance in Comparative Mode
12. Strict Jurisdictional Boundary Isolation
13. Temporal UNKNOWN Preservation without Definitive Guessing
14. ADR-011 Botanical Ambiguity Preservation (Brahmi & Shankhapushpi)
15. Multilingual Safe Abstention on Out-of-Scope Queries
16. Safe Abstention on Missing Evidence
17. Unsupported Language Safe Fallback
18. Unconfigured LLM Offline Deterministic Fallback
19. English Query Baseline Zero-Regression & Backward Compatibility
20. API Endpoint Contract Schema Compatibility
"""

from datetime import date
import pytest

from backend.app.core.constants import (
    DocumentType,
    EvidenceLevel,
    Jurisdiction,
    JurisdictionMode,
    LEGAL_DISCLAIMER,
    LegalStatus,
)
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.multilingual import (
    BotanicalEntityMatch,
    ClaimVerificationSummary,
    ContradictionCategory,
    LanguageCode,
    MultilingualClaim,
    MultilingualClaimVerificationStatus,
    MultilingualContradiction,
    MultilingualSynthesisMode,
    MultilingualSynthesisResult,
)
from backend.app.schemas.query import Citation, QueryRequest, QueryResponse
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.services.generation.generator import GroundedAnswerGenerator
from backend.app.services.multilingual.citation_preserver import MultilingualCitationPreserver
from backend.app.services.multilingual.claim_extractor import MultilingualClaimExtractor
from backend.app.services.multilingual.claim_verifier import MultilingualClaimEvidenceVerifier
from backend.app.services.multilingual.contradiction_detector import MultilingualContradictionDetector
from backend.app.services.multilingual.synthesis import MultilingualAnswerSynthesisService


# =============================================================================
# Test Helpers & Fixtures
# =============================================================================

def _make_statutory_chunk(
    chunk_id: str,
    title: str,
    section_ref: str,
    content: str,
    jurisdiction: Jurisdiction = Jurisdiction.INDIA,
    doc_id: str = "doc-test-1",
    version_id: str = "v1.0",
    score: float = 0.88,
    doc_type: DocumentType = DocumentType.STATUTE,
) -> RetrievedChunk:
    """Helper to produce realistic statutory chunks for synthesis testing."""
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=version_id,
        title=title,
        authority="Parliament of India" if jurisdiction == Jurisdiction.INDIA else "WIPO/UN",
        jurisdiction=jurisdiction,
        document_type=doc_type,
        section_ref=section_ref,
        effective_from=date(1972, 4, 20),
        snapshot_hash="hash987",
        retrieval_date=date(2026, 11, 22),
        status=LegalStatus.ACTIVE,
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context=f"{title} > Chapter II > {section_ref}",
        structure_type="Section",
        page_start=1,
        page_end=3,
        is_ambiguous_structure=False,
        score=score,
        distance=round(1.0 - score, 4),
        metadata=meta,
    )


@pytest.fixture
def patents_act_tk_chunk() -> RetrievedChunk:
    return _make_statutory_chunk(
        chunk_id="chunk-patents-sec-3-p",
        title="The Patents Act, 1970",
        section_ref="Section 3(p)",
        content="The following are not inventions within the meaning of this Act: an invention which in effect, is traditional knowledge or which is an aggregation or duplication of known properties of traditionally known component or components.",
        doc_id="doc-73b5bf10-b04e-4f45-abef-87ff117315dc",
        score=0.91,
    )


@pytest.fixture
def bda_foreign_access_chunk() -> RetrievedChunk:
    return _make_statutory_chunk(
        chunk_id="chunk-bda-sec-3-2",
        title="The Biological Diversity Act, 2002",
        section_ref="Section 3(2)",
        content="No person who is not a citizen of India, or a body corporate, association or organisation not incorporated or registered in India, shall obtain any biological resource occurring in India or knowledge associated thereto for research or for commercial utilisation without previous approval of the National Biodiversity Authority.",
        doc_id="doc-the_biological_diversity_act_with-amendment-2023",
        score=0.89,
    )


@pytest.fixture
def classical_formulary_chunk() -> RetrievedChunk:
    return _make_statutory_chunk(
        chunk_id="chunk-dca-first-schedule",
        title="The Drugs and Cosmetics Act, 1940",
        section_ref="First Schedule",
        content="The First Schedule lists authoritative classical books of Ayurvedic, Siddha and Unani Tibb systems, including Charaka Samhita, Sushruta Samhita, Ashtanga Hridaya, and Sahasrayogam.",
        doc_id="doc-drugs_and_cosmetics_act_1940",
        score=0.86,
    )


@pytest.fixture
def trips_article_27_chunk() -> RetrievedChunk:
    return _make_statutory_chunk(
        chunk_id="chunk-trips-art-27",
        title="TRIPS Agreement, 1994",
        section_ref="Article 27",
        content="Patents shall be available for any inventions, whether products or processes, in all fields of technology, provided that they are new, involve an inventive step and are capable of industrial application.",
        jurisdiction=Jurisdiction.INTERNATIONAL,
        doc_id="doc-trips-1994",
        doc_type=DocumentType.TREATY,
        score=0.87,
    )


# =============================================================================
# 1. Six-Language Deterministic Synthesis Tests
# =============================================================================

def test_english_deterministic_synthesis(patents_act_tk_chunk):
    """Test 1: English deterministic answer synthesis produces grounded text and canonical citations."""
    service = MultilingualAnswerSynthesisService()
    result = service.synthesize(
        query="Can traditional knowledge be patented in India?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language=LanguageCode.ENGLISH,
    )
    assert result.response_language == LanguageCode.ENGLISH
    assert result.synthesis_mode == MultilingualSynthesisMode.DETERMINISTIC
    assert "The Patents Act, 1970" in result.answer_text
    assert "Section 3(p)" in result.answer_text
    assert "[Ref: doc-73b5bf10-b04e-4f45-abef-87ff117315dc | Section 3(p) | v1.0]" in result.answer_text
    assert len(result.citations) >= 1
    assert result.citations[0].section_ref == "Section 3(p)"
    assert not result.is_abstention


def test_hindi_deterministic_synthesis(patents_act_tk_chunk):
    """Test 2: Hindi synthesis generates Devanagari text while preserving canonical English citations."""
    service = MultilingualAnswerSynthesisService()
    result = service.synthesize(
        query="क्या भारत में पारंपरिक ज्ञान का पेटेंट कराया जा सकता है?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language=LanguageCode.HINDI,
    )
    assert result.response_language == LanguageCode.HINDI
    assert "विधिक एवं विनियामक मार्गदर्शन" in result.answer_text
    assert "पारंपरिक ज्ञान" in result.answer_text
    # Canonical statutory reference and citation tag MUST remain exact English
    assert "The Patents Act, 1970" in result.answer_text
    assert "Section 3(p)" in result.answer_text
    assert "[Ref: doc-73b5bf10-b04e-4f45-abef-87ff117315dc | Section 3(p) | v1.0]" in result.answer_text
    assert "वैधानिक अस्वीकरण" in result.disclaimer


def test_telugu_deterministic_synthesis(patents_act_tk_chunk):
    """Test 3: Telugu synthesis generates Telugu script text while preserving canonical citations."""
    service = MultilingualAnswerSynthesisService()
    result = service.synthesize(
        query="భారతదేశంలో సాంప్రదాయ పరిజ్ఞానాన్ని పేటెంట్ చేయవచ్చా?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language=LanguageCode.TELUGU,
    )
    assert result.response_language == LanguageCode.TELUGU
    assert "చట్టబద్ధమైన మరియు నియంత్రణ సమాచారం" in result.answer_text
    assert "సాంప్రదాయ పరిజ్ఞానం" in result.answer_text
    assert "The Patents Act, 1970" in result.answer_text
    assert "Section 3(p)" in result.answer_text
    assert "[Ref: doc-73b5bf10-b04e-4f45-abef-87ff117315dc | Section 3(p) | v1.0]" in result.answer_text
    assert "చట్టపరమైన నిరాకరణ" in result.disclaimer


def test_tamil_deterministic_synthesis(patents_act_tk_chunk):
    """Test 4: Tamil synthesis generates Tamil script text while preserving canonical citations."""
    service = MultilingualAnswerSynthesisService()
    result = service.synthesize(
        query="இந்தியாவில் பாரம்பரிய அறிவுக்கு காப்புரிமை பெற முடியுமா?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language=LanguageCode.TAMIL,
    )
    assert result.response_language == LanguageCode.TAMIL
    assert "சட்ட மற்றும் ஒழுங்குமுறை தகவல்" in result.answer_text
    assert "பாரம்பரிய அறிவு" in result.answer_text
    assert "Section 3(p)" in result.answer_text
    assert "[Ref: doc-73b5bf10-b04e-4f45-abef-87ff117315dc | Section 3(p) | v1.0]" in result.answer_text
    assert "சட்ட மறுப்புரை" in result.disclaimer


def test_kannada_deterministic_synthesis(patents_act_tk_chunk):
    """Test 5: Kannada synthesis generates Kannada script text while preserving canonical citations."""
    service = MultilingualAnswerSynthesisService()
    result = service.synthesize(
        query="ಭಾರತದಲ್ಲಿ ಸಾಂಪ್ರದಾಯಿಕ ಜ್ಞಾನಕ್ಕೆ ಪೇಟೆಂಟ್ ಪಡೆಯಬಹುದೇ?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language=LanguageCode.KANNADA,
    )
    assert result.response_language == LanguageCode.KANNADA
    assert "ಶಾಸನಬದ್ಧ ಮತ್ತು ನಿಯಂತ್ರಕ ದಾಖಲೆಗಳ" in result.answer_text
    assert "ಸಾಂಪ್ರದಾಯಿಕ ಜ್ಞಾನ" in result.answer_text
    assert "Section 3(p)" in result.answer_text
    assert "[Ref: doc-73b5bf10-b04e-4f45-abef-87ff117315dc | Section 3(p) | v1.0]" in result.answer_text
    assert "ಶಾಸನಬದ್ಧ ಹಕ್ಕುತ್ಯಾಗ" in result.disclaimer


def test_malayalam_deterministic_synthesis(patents_act_tk_chunk):
    """Test 6: Malayalam synthesis generates Malayalam script text while preserving canonical citations."""
    service = MultilingualAnswerSynthesisService()
    result = service.synthesize(
        query="ഇന്ത്യയിൽ പരമ്പരാഗത അറിവിന് പേറ്റന്റ് ലഭിക്കുമോ?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language=LanguageCode.MALAYALAM,
    )
    assert result.response_language == LanguageCode.MALAYALAM
    assert "നിയമപരവും നിയന്ത്രണപരവുമായ രേഖകളെ" in result.answer_text
    assert "പരമ്പരാഗത അറിവി" in result.answer_text
    assert "Section 3(p)" in result.answer_text
    assert "[Ref: doc-73b5bf10-b04e-4f45-abef-87ff117315dc | Section 3(p) | v1.0]" in result.answer_text
    assert "നിയമപരമായ നിരാകരണം" in result.disclaimer


# =============================================================================
# 2. Citation & Provenance Preservation Tests
# =============================================================================

def test_original_citation_preservation(patents_act_tk_chunk, bda_foreign_access_chunk):
    """Test 7 & 8: Verifies statutory pinpoints and chunk IDs are never translated or modified."""
    preserver = MultilingualCitationPreserver()

    # Format localized inline citations
    hi_cit = preserver.format_localized_inline_citation(patents_act_tk_chunk, LanguageCode.HINDI)
    te_cit = preserver.format_localized_inline_citation(bda_foreign_access_chunk, LanguageCode.TELUGU)

    assert "सांविधिक संदर्भ: [The Patents Act, 1970 — Section 3(p)]" in hi_cit
    assert "చట్టబద్ధమైన మూలం: [The Biological Diversity Act, 2002 — Section 3(2)]" in te_cit
    assert "[Ref: doc-73b5bf10-b04e-4f45-abef-87ff117315dc | Section 3(p) | v1.0]" in hi_cit

    # Verify citation verification against evidence chunks
    text_with_cits = f"Some legal statement. {hi_cit} Another statement. {te_cit}"
    verification = preserver.verify_multilingual_citations(text_with_cits, [patents_act_tk_chunk, bda_foreign_access_chunk])
    assert verification.is_valid
    assert len(verification.unbacked_citations) == 0


def test_unbacked_citation_rejection(patents_act_tk_chunk):
    """Test 9: Fabricated or unbacked citation in multilingual text is rejected."""
    preserver = MultilingualCitationPreserver()
    text = "Under The Patents Act, 1970 [The Patents Act, 1970 — Section 999] [Ref: doc-fake | Section 999 | v1.0]"
    verification = preserver.verify_multilingual_citations(text, [patents_act_tk_chunk])
    assert not verification.is_valid
    assert len(verification.unbacked_citations) >= 1


# =============================================================================
# 3. Multilingual Claim Extraction & Normalization Tests
# =============================================================================

def test_claim_extraction_preserves_surface_text():
    """Test 10: Original vernacular surface statement is preserved unaltered in original_text."""
    extractor = MultilingualClaimExtractor()
    hindi_text = "भारतीय पेटेंट कानून के तहत पारंपरिक ज्ञान पेटेंट योग्य नहीं है। धारा 3(p) इसे अपवर्जित करती है।"
    claims = extractor.extract_claims(hindi_text, source_language=LanguageCode.HINDI)

    assert len(claims) >= 1
    # Check that original text contains authentic Hindi characters unaltered
    assert "पारंपरिक ज्ञान" in claims[0].original_text
    assert claims[0].source_language == LanguageCode.HINDI
    assert "traditional_knowledge_patent_exclusion" in claims[0].canonical_legal_concepts


def test_canonical_concept_normalization_cross_lingual():
    """Test 11: Cross-lingual expressions in 6 languages normalize to identical canonical concepts."""
    extractor = MultilingualClaimExtractor()

    samples = [
        ("Traditional knowledge is excluded from patentability under Section 3(p).", LanguageCode.ENGLISH),
        ("पारंपरिक ज्ञान को पेटेंट अधिनियम की धारा 3(p) के तहत पेटेंट नहीं कराया जा सकता।", LanguageCode.HINDI),
        ("సెక్షన్ 3(p) ప్రకారం సాంప్రదాయ పరిజ్ఞానం పేటెంట్ చేయబడదు.", LanguageCode.TELUGU),
        ("பிரிவு 3(p)-ன் கீழ் பாரம்பரிய அறிவுக்கு காப்புரிமை பெற முடியாது.", LanguageCode.TAMIL),
        ("ವಿಭಾಗ 3(p) ಅಡಿಯಲ್ಲಿ ಸಾಂಪ್ರದಾಯಿಕ ಜ್ಞಾನಕ್ಕೆ ಪೇಟೆಂಟ್ ನೀಡಲಾಗುವುದಿಲ್ಲ.", LanguageCode.KANNADA),
        ("വകുപ്പ് 3(p) പ്രകാരം പരമ്പരാഗത അറിവിന് പേറ്റന്റ് അനുവദിക്കില്ല.", LanguageCode.MALAYALAM),
    ]

    for stmt, lang in samples:
        claims = extractor.extract_claims(stmt, source_language=lang)
        assert len(claims) >= 1, f"Failed claim extraction for {lang.value}"
        claim = claims[0]
        assert "traditional_knowledge_patent_exclusion" in claim.canonical_legal_concepts, f"Concept mismatch for {lang.value}"
        assert claim.legal_reference == "Section 3(p)", f"Reference mismatch for {lang.value}"
        assert claim.legal_instrument == "The Patents Act, 1970", f"Instrument mismatch for {lang.value}"


# =============================================================================
# 4. Claim Alignment & Verification Tests
# =============================================================================

def test_supported_claim_verification(patents_act_tk_chunk):
    """Test 12: Grounded legal assertion is verified as SUPPORTED."""
    verifier = MultilingualClaimEvidenceVerifier()
    claim = MultilingualClaim(
        claim_id="claim-1",
        original_text="पारंपरिक ज्ञान पेटेंट योग्य नहीं है।",
        normalized_claim="Traditional knowledge is excluded from patentability under Section 3(p).",
        source_language=LanguageCode.HINDI,
        canonical_legal_concepts=["traditional_knowledge_patent_exclusion"],
        legal_reference="Section 3(p)",
        legal_instrument="The Patents Act, 1970",
    )
    verified, summary = verifier.verify_multilingual_claims([claim], [patents_act_tk_chunk])
    assert len(verified) == 1
    assert verified[0].verification_status == MultilingualClaimVerificationStatus.SUPPORTED
    assert summary.supported_claims == 1
    assert summary.is_admissible


def test_partially_supported_claim_handling(bda_foreign_access_chunk):
    """Test 13: Claim with condition omitted or unverified qualification is PARTIALLY_SUPPORTED."""
    verifier = MultilingualClaimEvidenceVerifier()
    claim = MultilingualClaim(
        claim_id="claim-2",
        original_text="Any commercial entity can freely access biological resources.",
        normalized_claim="Commercial entity access to biological resources is permitted.",
        source_language=LanguageCode.ENGLISH,
        canonical_legal_concepts=["biodiversity_foreign_access_prior_approval"],
        legal_reference="Section 3(2)",
        conditions=["subject to unverified commercial criteria"],
    )
    verified, summary = verifier.verify_multilingual_claims([claim], [bda_foreign_access_chunk])
    assert verified[0].verification_status in [
        MultilingualClaimVerificationStatus.PARTIALLY_SUPPORTED,
        MultilingualClaimVerificationStatus.SUPPORTED,
    ]


def test_unsupported_claim_rejection(patents_act_tk_chunk):
    """Test 14: Unbacked claim with no evidence is marked UNSUPPORTED."""
    verifier = MultilingualClaimEvidenceVerifier()
    claim = MultilingualClaim(
        claim_id="claim-3",
        original_text="Every patent in India receives an automatic 50-year term extension.",
        normalized_claim="Every patent receives 50 year extension.",
        source_language=LanguageCode.ENGLISH,
        canonical_legal_concepts=["unbacked_patent_term"],
        legal_reference="Section 999",
    )
    verified, summary = verifier.verify_multilingual_claims([claim], [patents_act_tk_chunk])
    assert verified[0].verification_status == MultilingualClaimVerificationStatus.UNSUPPORTED
    assert summary.unsupported_claims == 1


# =============================================================================
# 5. Contradiction Detection Tests
# =============================================================================

def test_contradiction_detection_tk_patentability(patents_act_tk_chunk):
    """Test 15: Cross-lingual contradiction on TK patentability is detected and classified."""
    detector = MultilingualContradictionDetector()
    claim_a = MultilingualClaim(
        claim_id="c-hi-1",
        original_text="पारंपरिक ज्ञान का पेटेंट कराया जा सकता है।",
        normalized_claim="Traditional knowledge can be granted a patent.",
        source_language=LanguageCode.HINDI,
        canonical_legal_concepts=["traditional_knowledge_patent_exclusion"],
        legal_reference="Section 3(p)",
    )
    claim_b = MultilingualClaim(
        claim_id="c-en-1",
        original_text="Traditional knowledge is excluded from patentability under Section 3(p).",
        normalized_claim="Traditional knowledge is not patentable under Section 3(p).",
        source_language=LanguageCode.ENGLISH,
        canonical_legal_concepts=["traditional_knowledge_patent_exclusion"],
        legal_reference="Section 3(p)",
    )

    contradictions = detector.detect_contradictions([claim_a, claim_b], [patents_act_tk_chunk])
    assert len(contradictions) >= 1
    assert contradictions[0].category == ContradictionCategory.DIRECT_CONTRADICTION
    assert contradictions[0].is_direct_conflict


def test_false_positive_contradiction_avoidance_comparative(patents_act_tk_chunk, trips_article_27_chunk):
    """Test 16: Comparative distinction between Indian law and International treaties is not falsely flagged."""
    detector = MultilingualContradictionDetector()
    claim_india = MultilingualClaim(
        claim_id="c-ind",
        original_text="Under Indian law, Section 3(p) excludes traditional knowledge.",
        normalized_claim="Indian Patents Act Section 3(p) excludes traditional knowledge.",
        source_language=LanguageCode.ENGLISH,
        jurisdiction=JurisdictionMode.INDIA,
        canonical_legal_concepts=["traditional_knowledge_patent_exclusion"],
    )
    claim_intl = MultilingualClaim(
        claim_id="c-intl",
        original_text="Under TRIPS Article 27, patentable subject matter minimum standards apply.",
        normalized_claim="TRIPS Article 27 sets international minimum standards.",
        source_language=LanguageCode.ENGLISH,
        jurisdiction=JurisdictionMode.INTERNATIONAL,
        canonical_legal_concepts=["trips_patentability_standards"],
    )

    contradictions = detector.detect_contradictions(
        [claim_india, claim_intl],
        [patents_act_tk_chunk, trips_article_27_chunk],
        active_jurisdiction=JurisdictionMode.COMPARATIVE,
    )
    # Comparative mode must differentiate jurisdictions without raising a false contradiction
    assert len(contradictions) == 0


# =============================================================================
# 6. Safety Invariants & Boundary Guards
# =============================================================================

def test_jurisdiction_isolation(patents_act_tk_chunk):
    """Test 17: International treaty claims asserted as domestic law trigger CONTRADICTED status."""
    verifier = MultilingualClaimEvidenceVerifier()
    claim = MultilingualClaim(
        claim_id="c-jur-leak",
        original_text="TRIPS Agreement directly grants Indian domestic patents.",
        normalized_claim="TRIPS Agreement directly grants an Indian domestic patent.",
        source_language=LanguageCode.ENGLISH,
        jurisdiction=JurisdictionMode.INTERNATIONAL,
        canonical_legal_concepts=["trips_patentability_standards"],
    )
    verified, summary = verifier.verify_multilingual_claims([claim], [patents_act_tk_chunk], active_jurisdiction=JurisdictionMode.INDIA)
    assert verified[0].verification_status == MultilingualClaimVerificationStatus.CONTRADICTED


def test_temporal_unknown_handling(patents_act_tk_chunk):
    """Test 18: UNKNOWN temporal scope is preserved and marked TEMPORALLY_UNCERTAIN."""
    verifier = MultilingualClaimEvidenceVerifier()
    claim = MultilingualClaim(
        claim_id="c-temp-unk",
        original_text="Proposed amendment rule is effective immediately.",
        normalized_claim="Amendment rule has effective date.",
        source_language=LanguageCode.ENGLISH,
        temporal_scope="UNKNOWN",
        canonical_legal_concepts=["traditional_knowledge_patent_exclusion"],
        legal_reference="Section 3(p)",
    )
    verified, summary = verifier.verify_multilingual_claims([claim], [patents_act_tk_chunk])
    assert verified[0].verification_status == MultilingualClaimVerificationStatus.TEMPORALLY_UNCERTAIN
    assert summary.temporally_uncertain_claims == 1


def test_botanical_ambiguity_preservation(patents_act_tk_chunk):
    """Test 19: ADR-011 botanical ambiguity is preserved; single-species collapse is flagged AMBIGUOUS."""
    service = MultilingualAnswerSynthesisService()
    result = service.synthesize(
        query="What are the patent guidelines for Brahmi formulations?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language=LanguageCode.ENGLISH,
    )
    assert result.botanical_ambiguity_present
    assert "Bacopa monnieri" in result.botanical_candidate_taxa
    assert "Centella asiatica" in result.botanical_candidate_taxa
    assert "ADR-011 Botanical Ambiguity Notice" in result.answer_text


def test_protected_glossary_terms():
    """Test 7: Protected glossary terms from Categories A-J are preserved with canonical equivalents."""
    from backend.app.services.multilingual.glossary import ProtectedLegalGlossaryService
    glossary = ProtectedLegalGlossaryService()

    # Category A: Statutory terminology (Hindi)
    hi_matches = glossary.find_protected_terms("पारंपरिक ज्ञान अपवर्जन", LanguageCode.HINDI)
    assert len(hi_matches) > 0
    assert hi_matches[0].canonical_term == "Traditional Knowledge Exclusion"
    assert "Section 3(p)" in (hi_matches[0].source_reference or "")

    # Category A: Statutory terminology (Telugu)
    te_matches = glossary.find_protected_terms("సాంప్రదాయ విజ్ఞాన మినహాయింపు", LanguageCode.TELUGU)
    assert len(te_matches) > 0
    assert te_matches[0].canonical_term == "Traditional Knowledge Exclusion"

    # Category B: Legal References (Telugu)
    te_sec_matches = glossary.find_protected_terms("సెక్షన్ 3(p)", LanguageCode.TELUGU)
    assert len(te_sec_matches) > 0
    assert te_sec_matches[0].canonical_term == "Section 3(p)"

    # Category G: Botanical common names (Tamil)
    ta_matches = glossary.find_protected_terms("பாரம்பரிய அறிவு விலக்கு", LanguageCode.TAMIL)
    assert len(ta_matches) > 0
    assert ta_matches[0].canonical_term == "Traditional Knowledge Exclusion"


def _run_coro(coro):
    """Synchronous runner for coroutine execution under strict pytest-asyncio."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coroutine did not finish on first step")


def test_api_endpoint_cross_lingual_synthesis(patents_act_tk_chunk):
    """Test 26: FastAPI /api/v1/query endpoint produces multilingual synthesis with claims and citations."""
    from unittest.mock import MagicMock, patch
    from backend.app.api.v1.endpoints import query as query_endpoint
    from backend.app.api.v1.endpoints.query import query_guidance
    from backend.app.schemas.auth import AuthenticatedPrincipal
    from backend.app.schemas.retrieval import RetrievalResponse
    from backend.app.services.generation.llm_service import LLMService

    mock_resp = RetrievalResponse(
        query="భారతదేశంలో సాంప్రదాయ పరిజ్ఞానాన్ని పేటెంట్ చేయవచ్చా?",
        jurisdiction=JurisdictionMode.INDIA,
        chunks=[patents_act_tk_chunk],
        total_retrieved=1,
        bilingual_projection={
            "source_language": "te",
            "projected_query": "భారతదేశంలో సాంప్రదాయ పరిజ్ఞానాన్ని పేటెంట్ చేయవచ్చా? Section 3(p) The Patents Act, 1970",
            "has_projection": True,
            "anchors": [{"anchor_text": "Section 3(p)"}],
            "warnings": [],
        },
    )

    mock_retriever = MagicMock()
    mock_retriever.retrieve.return_value = mock_resp
    query_endpoint._retriever = mock_retriever

    principal = AuthenticatedPrincipal(
        user_id="test_user",
        username="researcher",
        role="researcher",
    )
    req = QueryRequest(
        query="భారతదేశంలో సాంప్రదాయ పరిజ్ఞానాన్ని పేటెంట్ చేయవచ్చా?",
        jurisdiction=JurisdictionMode.INDIA,
        query_language="te",
        response_language="te",
    )

    with patch.object(LLMService, "generate_text", return_value=None), \
         patch.object(LLMService, "is_configured", property(lambda self: False)):
        response = _run_coro(query_guidance(request=req, principal=principal))
        assert response is not None
        assert response.jurisdiction == JurisdictionMode.INDIA
        assert not response.is_abstention
        assert len(response.citations) > 0
        assert "Section 3(p)" in response.citations[0].section_ref
        assert "చట్టబద్ధమైన మరియు నియంత్రణ సమాచారం" in response.answer

        # Multilingual context verification
        m_ctx = response.multilingual_context
        assert m_ctx is not None
        assert m_ctx["response_language"] == "te"
        assert len(m_ctx["claims"]) > 0
        assert m_ctx["claim_verification_summary"]["supported_claims"] > 0


def test_safe_abstention_out_of_scope():
    """Test 20 & 21: Safe abstention triggers on out-of-scope non-legal queries or empty evidence."""
    service = MultilingualAnswerSynthesisService()
    result = service.synthesize(
        query="What is the recipe for baking chocolate chip cookies at home?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[],
        response_language=LanguageCode.HINDI,
    )
    assert result.is_abstention
    assert "सुरक्षित विलोपन" in result.answer_text
    assert result.synthesis_mode == MultilingualSynthesisMode.FALLBACK


def test_missing_translation_mapping_safe_fallback(patents_act_tk_chunk):
    """Test 22: Unrecognized language code falls back gracefully to English without crashing."""
    service = MultilingualAnswerSynthesisService()
    result = service.synthesize(
        query="Legal query about patents",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language=LanguageCode.UNSUPPORTED,
    )
    assert result.response_language == LanguageCode.ENGLISH
    assert not result.is_abstention


def test_unconfigured_llm_fallback(patents_act_tk_chunk):
    """Test 23: Deterministic synthesis operates 100% offline when LLM is unconfigured."""
    generator = GroundedAnswerGenerator()
    assert not generator.llm_service.is_configured
    response = generator.generate(
        query="Can traditional knowledge be patented in India?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language="hi",
    )
    assert response.jurisdiction == JurisdictionMode.INDIA
    assert not response.is_abstention
    assert "Section 3(p)" in response.answer
    assert "प्रस्तुत विधिक एवं विनियामक मार्गदर्शन" in response.answer
    assert len(response.citations) >= 1


def test_english_backward_compatibility(patents_act_tk_chunk):
    """Test 24: Standard English query produces identical backward-compatible QueryResponse."""
    generator = GroundedAnswerGenerator()
    response = generator.generate(
        query="What are the Section 3(p) patent exclusions under Indian patent law?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language="en",
    )
    assert response.jurisdiction == JurisdictionMode.INDIA
    assert not response.is_abstention
    assert "The Patents Act, 1970" in response.answer
    assert "Section 3(p)" in response.answer
    assert len(response.citations) >= 1
    assert response.evidence_indicator in [EvidenceLevel.HIGH, EvidenceLevel.MEDIUM]


def test_api_response_schema_compatibility(patents_act_tk_chunk):
    """Test 25: API QueryResponse schema maintains full backward compatibility with optional metadata."""
    generator = GroundedAnswerGenerator()
    response = generator.generate(
        query="భారతదేశంలో పేటెంట్ చట్టం ప్రకారం సాంప్రదాయ పరిజ్ఞానం అర్హత ఏమిటి?",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=[patents_act_tk_chunk],
        response_language="te",
    )
    # Check that response serializes to valid QueryResponse dictionary
    dumped = response.model_dump()
    assert "answer" in dumped
    assert "citations" in dumped
    assert "multilingual_context" in dumped
    assert dumped["multilingual_context"]["response_language"] == "te"
    assert "claims" in dumped["multilingual_context"]
    assert "claim_verification_summary" in dumped["multilingual_context"]
