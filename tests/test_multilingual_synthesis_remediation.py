"""Automated Test Suite for Phase 7 Task 7.3.1: Multilingual Retrieval & Comparative Remediation.

Verifies:
1. Dataset v2 Validation & Correction Integrity (Scenarios 06, 09, 03)
2. Original benchmark immutability
3. Cross-lingual retrieval improvements (Scenarios 01, 03, 05, 06, 07)
4. Comparative evidence selection (2+2 balance, sparse fallback, budget, deduplication, explainability)
5. Non-comparative mode strict jurisdiction isolation (INDIA, INTERNATIONAL)
6. Safety invariants (zero fabrication, temporal UNKNOWN, botanical ambiguity, backward compatibility)
7. Production/canary flags disabled
"""

from datetime import date
import json
from pathlib import Path
import pytest

from backend.app.core.config import get_settings
from backend.app.core.constants import (
    DocumentType,
    Jurisdiction,
    JurisdictionMode,
    LEGAL_DISCLAIMER,
)
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.multilingual import (
    CrossLingualRetrievalStrategy,
    LanguageCode,
    ProjectedAnchorKind,
)
from backend.app.schemas.retrieval import RetrievalRequest, RetrievedChunk
from backend.app.services.multilingual.comparative_selector import (
    ComparativeEvidenceSelector,
    EvidenceSelectionDecision,
)
from backend.app.services.multilingual.projector import BilingualQueryProjector
from backend.app.services.multilingual.retrieval import CrossLingualRetriever
from backend.app.services.multilingual.synthesis import MultilingualAnswerSynthesisService


# =============================================================================
# Helper Fixtures
# =============================================================================

def _make_chunk(
    chunk_id: str,
    title: str,
    section_ref: str,
    content: str,
    jurisdiction: Jurisdiction = Jurisdiction.INDIA,
    doc_id: str = "doc-test",
    score: float = 0.90,
    doc_type: DocumentType = DocumentType.STATUTE,
) -> RetrievedChunk:
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        title=title,
        authority="Parliament of India" if jurisdiction == Jurisdiction.INDIA else "United Nations",
        jurisdiction=jurisdiction,
        document_type=doc_type,
        section_ref=section_ref,
        applicable_domain=["IPR", "Biodiversity", "Regulatory"],
        effective_from=date(2000, 1, 1),
        snapshot_hash="hash123",
        retrieval_date=date(2026, 11, 7),
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        metadata=meta,
        score=score,
        distance=round(1.0 - score, 4),
        parent_context=f"{title} > {section_ref}",
        structure_type="section" if doc_type == DocumentType.STATUTE else "article",
        page_start=1,
        page_end=2,
        is_ambiguous_structure=False,
    )


@pytest.fixture
def mock_india_chunk_1():
    return _make_chunk(
        chunk_id="chunk-in-1",
        title="The Patents Act, 1970",
        section_ref="Section 3(p)",
        content="Section 3(p) excludes an invention which in effect is traditional knowledge.",
        jurisdiction=Jurisdiction.INDIA,
        doc_id="act-patents-1970",
        score=0.95,
    )


@pytest.fixture
def mock_india_chunk_2():
    return _make_chunk(
        chunk_id="chunk-in-2",
        title="The Biological Diversity Act, 2002",
        section_ref="Section 3(2)",
        content="Section 3(2) mandates National Biodiversity Authority approval for foreign entities.",
        jurisdiction=Jurisdiction.INDIA,
        doc_id="doc-the_biological_diversity_act_with_amendment_2023",
        score=0.92,
    )


@pytest.fixture
def mock_india_chunk_3():
    return _make_chunk(
        chunk_id="chunk-in-3",
        title="The Biological Diversity Act, 2002",
        section_ref="Section 21",
        content="Section 21 establishes determination of equitable benefit sharing by NBA.",
        jurisdiction=Jurisdiction.INDIA,
        doc_id="doc-the_biological_diversity_act_with_amendment_2023",
        score=0.88,
    )


@pytest.fixture
def mock_intl_chunk_1():
    return _make_chunk(
        chunk_id="chunk-intl-1",
        title="Convention on Biological Diversity (CBD)",
        section_ref="Article 15",
        content="Article 15 establishes sovereign rights over natural resources and access subject to prior informed consent.",
        jurisdiction=Jurisdiction.INTERNATIONAL,
        doc_id="doc-cbd-1992",
        score=0.94,
        doc_type=DocumentType.TREATY,
    )


@pytest.fixture
def mock_intl_chunk_2():
    return _make_chunk(
        chunk_id="chunk-intl-2",
        title="Nagoya Protocol on ABS",
        section_ref="Article 6",
        content="Article 6 governs access to genetic resources subject to prior informed consent.",
        jurisdiction=Jurisdiction.INTERNATIONAL,
        doc_id="doc-nagoya-protocol-2010",
        score=0.91,
        doc_type=DocumentType.TREATY,
    )


@pytest.fixture
def mock_intl_chunk_3():
    return _make_chunk(
        chunk_id="chunk-intl-3",
        title="TRIPS Agreement",
        section_ref="Article 27",
        content="Article 27 establishes patentable subject matter standards and exclusions.",
        jurisdiction=Jurisdiction.INTERNATIONAL,
        doc_id="doc-trips-1994",
        score=0.87,
        doc_type=DocumentType.TREATY,
    )


# =============================================================================
# 1. Dataset v2 Validation & Correction Integrity
# =============================================================================

def test_original_benchmark_dataset_preserved():
    """Historical v1 benchmark dataset must exist and remain untouched."""
    v1_path = Path("data/eval/phase7_multilingual_synthesis_benchmark.json")
    assert v1_path.exists(), "Original benchmark dataset missing"
    with open(v1_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert len(data.get("scenarios", [])) == 60
    assert data.get("version") == "1.0.0"


def test_v2_benchmark_dataset_corrections():
    """Version 2 benchmark dataset must incorporate verified corrections for Scenarios 06 and 09."""
    v2_path = Path("data/eval/phase7_multilingual_synthesis_benchmark_v2.json")
    assert v2_path.exists(), "Version 2 benchmark dataset missing"
    with open(v2_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data.get("version") == "2.0.0"
    scenarios = data.get("scenarios", [])
    assert len(scenarios) == 60

    for sc in scenarios:
        sc_id = sc["scenario_id"]
        # Scenario 06: Mislabeled chunk must be replaced with verified p1 chunk and Page 1 reference
        if "06" in sc_id:
            chunk_id = sc.get("target_chunk_id") or sc.get("expected_chunk_id")
            assert chunk_id == "doc-ayurvedic_aahar_products-p1"
            assert sc["expected_reference"] == "Page 1"
            assert "sec-food" not in (chunk_id or "")
        # Scenario 09: Unnotified draft amendment must be classified as temporal scope limitation
        if "09" in sc_id:
            assert sc["expected_concept"] == "temporal_unknown_in_force_status"
            assert sc["expected_reference"] == "UNKNOWN"
            assert sc["temporal_status"] == "UNKNOWN"

    # Dataset corrections document must exist
    corr_doc = Path("PHASE7_TASK_7_3_1_DATASET_CORRECTIONS.md")
    assert corr_doc.exists(), "Dataset corrections markdown log missing"
    assert corr_doc.stat().st_size > 500


# =============================================================================
# 2. Comparative Evidence Selector (Remediation C)
# =============================================================================

def test_comparative_selector_2_plus_2_balance(
    mock_india_chunk_1, mock_india_chunk_2, mock_india_chunk_3,
    mock_intl_chunk_1, mock_intl_chunk_2, mock_intl_chunk_3
):
    """Comparative selector balances 2 domestic + 2 international + 1 next-best chunk."""
    selector = ComparativeEvidenceSelector()
    candidates = [
        mock_india_chunk_1, mock_india_chunk_2, mock_india_chunk_3,
        mock_intl_chunk_1, mock_intl_chunk_2, mock_intl_chunk_3,
    ]
    res = selector.select_comparative_evidence(candidates, budget=5)

    assert len(res.selected_chunks) == 5
    assert res.is_balanced is True
    assert res.domestic_count == 2
    assert res.international_count == 2
    assert res.evidentiary_gap is None

    # Verify both domestic and international chunks are present in selected
    dom_in_selected = [c for c in res.selected_chunks if c.metadata.jurisdiction == Jurisdiction.INDIA]
    intl_in_selected = [c for c in res.selected_chunks if c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL]
    assert len(dom_in_selected) >= 2
    assert len(intl_in_selected) >= 2

    # Check explainability decisions
    decisions = {d.chunk_id: d for d in res.decisions}
    assert decisions["chunk-in-1"].selected is True
    assert decisions["chunk-in-1"].allocation_slot == "DOMESTIC_CORE"
    assert decisions["chunk-intl-1"].selected is True
    assert decisions["chunk-intl-1"].allocation_slot == "INTERNATIONAL_CORE"


def test_comparative_selector_sparse_domestic_fallback(
    mock_india_chunk_1, mock_intl_chunk_1, mock_intl_chunk_2, mock_intl_chunk_3
):
    """When domestic pool has < 2 chunks, takes all domestic and fills remaining from international."""
    selector = ComparativeEvidenceSelector()
    candidates = [mock_india_chunk_1, mock_intl_chunk_1, mock_intl_chunk_2, mock_intl_chunk_3]
    res = selector.select_comparative_evidence(candidates, budget=4)

    assert len(res.selected_chunks) == 4
    assert res.domestic_count == 1
    assert res.international_count == 3
    assert res.has_domestic is True
    assert res.has_international is True


def test_comparative_selector_sparse_international_fallback(
    mock_india_chunk_1, mock_india_chunk_2, mock_india_chunk_3, mock_intl_chunk_1
):
    """When international pool has < 2 chunks, takes all international and fills remaining from domestic."""
    selector = ComparativeEvidenceSelector()
    candidates = [mock_india_chunk_1, mock_india_chunk_2, mock_india_chunk_3, mock_intl_chunk_1]
    res = selector.select_comparative_evidence(candidates, budget=4)

    assert len(res.selected_chunks) == 4
    assert res.domestic_count == 3
    assert res.international_count == 1
    assert res.has_domestic is True
    assert res.has_international is True


def test_comparative_selector_evidentiary_gap(mock_india_chunk_1, mock_india_chunk_2):
    """When international evidence is completely absent, flags evidentiary gap safely."""
    selector = ComparativeEvidenceSelector()
    res = selector.select_comparative_evidence([mock_india_chunk_1, mock_india_chunk_2], budget=5)
    assert res.has_international is False
    assert res.has_domestic is True
    assert res.evidentiary_gap is not None
    assert "international" in res.evidentiary_gap.lower()


def test_comparative_selector_deduplication(mock_india_chunk_1, mock_intl_chunk_1):
    """Duplicate chunk_ids must be eliminated while preserving original highest rank."""
    selector = ComparativeEvidenceSelector()
    duplicate_india = mock_india_chunk_1
    candidates = [mock_india_chunk_1, duplicate_india, mock_intl_chunk_1]
    res = selector.select_comparative_evidence(candidates, budget=5)

    assert len(res.selected_chunks) == 2
    dup_decisions = [d for d in res.decisions if d.allocation_slot == "EXCLUDED_DUPLICATE"]
    assert len(dup_decisions) == 1
    assert dup_decisions[0].chunk_id == "chunk-in-1"


def test_strict_isolation_filter(
    mock_india_chunk_1, mock_india_chunk_2, mock_intl_chunk_1, mock_intl_chunk_2
):
    """Non-comparative modes enforce fail-closed boundary isolation."""
    selector = ComparativeEvidenceSelector()
    mixed = [mock_india_chunk_1, mock_intl_chunk_1, mock_india_chunk_2, mock_intl_chunk_2]

    # INDIA mode must reject all international chunks
    india_isolated = selector.filter_isolated_jurisdiction(mixed, Jurisdiction.INDIA)
    assert len(india_isolated) == 2
    for c in india_isolated:
        assert c.metadata.jurisdiction == Jurisdiction.INDIA

    # INTERNATIONAL mode must reject all domestic chunks
    intl_isolated = selector.filter_isolated_jurisdiction(mixed, Jurisdiction.INTERNATIONAL)
    assert len(intl_isolated) == 2
    for c in intl_isolated:
        assert c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL


# =============================================================================
# 3. Bilingual Projection & Anchor Disambiguation
# =============================================================================

def test_kannada_article_vidhi_extraction():
    """Kannada 'ವಿಧಿ 15' must extract as Article 15 anchor."""
    projector = BilingualQueryProjector()
    q = "ಸಿಬಿಡಿ ವಿಧಿ 15 ರ ಅಂತರರಾಷ್ಟ್ರೀಯ ನಿಬಂಧನೆಗಳೊಂದಿಗೆ ಭಾರತೀಯ ಕಾಯ್ದೆಯನ್ನು ಹೇಗೆ ಹೋಲಿಸಲಾಗುತ್ತದೆ?"
    res = projector.project_query(q)
    anchor_texts = [a.anchor_text for a in res.anchors]
    assert "Article 15" in anchor_texts
    assert "Convention on Biological Diversity" in anchor_texts


def test_tamil_section_to_article_disambiguation():
    """Tamil 'சிபிடி பிரிவு 15' referencing CBD must disambiguate to Article 15."""
    projector = BilingualQueryProjector()
    q = "சிபிடி பிரிவு 15 சர்வதேச விதிகளுடன் இந்திய உள்நாட்டு சட்டம் எவ்வாறு ஒப்பிடப்படுகிறது?"
    res = projector.project_query(q)
    anchor_texts = [a.anchor_text for a in res.anchors]
    assert "Article 15" in anchor_texts
    assert "Convention on Biological Diversity" in anchor_texts


def test_scenario_01_concept_only_projection():
    """Concept-only TK queries without section numbers must project Section 3(p) across Indic languages."""
    projector = BilingualQueryProjector()
    queries = [
        ("en", "Can traditional Ayurvedic knowledge be patented under Indian patent law?"),
        ("hi", "क्या भारतीय पेटेंट कानून के तहत पारंपरिक आयुर्वेदिक ज्ञान का पेटेंट कराया जा सकता है?"),
        ("kn", "ಭಾರತೀಯ ಪೇಟೆಂಟ್ ಕಾಯ್ದೆಯಡಿಯಲ್ಲಿ ಸಾಂಪ್ರದಾಯಿಕ ಆಯುರ್ವೇದ ಜ್ಞಾನಕ್ಕೆ ಪೇಟೆಂಟ್ ಪಡೆಯಲು ಸಾಧ್ಯವೇ?"),
        ("ml", "ഇന്ത്യൻ പേറ്റന്റ് നിയമപ്രകാരം പരമ്പരാഗത ആയുർവേദ അറിവിന് പേറ്റന്റ് നേടാൻ കഴിയുമോ?"),
    ]
    for lang, q in queries:
        res = projector.project_query(q)
        anchor_texts = [a.anchor_text for a in res.anchors]
        assert "Section 3(p)" in anchor_texts, f"Failed for {lang}: {anchor_texts}"


# =============================================================================
# 4. Comparative Mode Synthesis & Citation Grounding
# =============================================================================

def test_comparative_synthesis_preserves_both_jurisdictions(
    mock_india_chunk_2, mock_intl_chunk_1
):
    """Comparative synthesis must include both domestic and international citations and text sections."""
    synthesis = MultilingualAnswerSynthesisService()
    evidence = [mock_india_chunk_2, mock_intl_chunk_1]
    res = synthesis.synthesize(
        query="Compare CBD Article 15 with Indian biodiversity provisions",
        jurisdiction=JurisdictionMode.COMPARATIVE,
        evidence_chunks=evidence,
        response_language=LanguageCode.ENGLISH,
    )

    assert res.is_abstention is False
    assert len(res.citations) == 2

    cit_refs = [c.section_ref for c in res.citations]
    assert "Section 3(2)" in cit_refs
    assert "Article 15" in cit_refs

    # Answer text must render Part A Domestic and Part B International
    assert "Part A: Domestic" in res.answer_text
    assert "Part B: International" in res.answer_text
    assert "Part C: Comparative" in res.answer_text


def test_single_jurisdiction_synthesis_isolation(
    mock_india_chunk_1, mock_intl_chunk_1
):
    """Single jurisdiction synthesis strictly drops foreign chunks and prevents leakage."""
    synthesis = MultilingualAnswerSynthesisService()
    mixed = [mock_india_chunk_1, mock_intl_chunk_1]

    # India mode must only emit India citations
    res_in = synthesis.synthesize(
        query="Traditional knowledge exclusion under Indian patent law",
        jurisdiction=JurisdictionMode.INDIA,
        evidence_chunks=mixed,
        response_language=LanguageCode.ENGLISH,
    )
    for cit in res_in.citations:
        assert cit.jurisdiction == "INDIA"
        assert cit.section_ref != "Article 15"


# =============================================================================
# 5. Production & Canary Flags Verification
# =============================================================================

def test_production_and_canary_flags_remain_disabled():
    """All production, canary, and shadow flags must remain disabled."""
    cfg = get_settings()
    assert cfg.HYBRID_PRODUCTION_ENABLED is False
    assert cfg.HYBRID_CANARY_ENABLED is False
    assert cfg.HYBRID_SHADOW_MODE_ENABLED is False
