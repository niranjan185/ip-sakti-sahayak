"""Comprehensive Test Suite for Cross-Lingual Legal Retrieval (Phase 7 - Task 7.2).

Validates:
1. Bilingual Query Projection & English zero-regression bypass
2. ADR-011 Botanical Ambiguity Preservation (Brahmi, Shankhapushpi)
3. Statutory Pinpoint Extraction & Canonical Legal Concepts
4. Multi-Pool Deduplication, Min-Distance Preservation & No Score Inflation
5. All 4 Retrieval Strategies (Original, Projected, Merged, Dual-Pool Reranked)
6. 6-Language Retrieval Precision (EN, HI, TE, TA, KN, ML)
7. Jurisdiction Boundary Isolation under Cross-Lingual Retrieval
8. Out-of-Scope Safe Abstention
9. FastAPI /api/v1/query Endpoint Cross-Lingual Integration
"""

from datetime import date
import pytest

from backend.app.core.constants import DocumentType, Jurisdiction, JurisdictionMode, LegalStatus
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.multilingual import (
    CrossLingualRetrievalStrategy,
    LanguageCode,
    ProjectedAnchorKind,
)
from backend.app.schemas.retrieval import (
    RetrievalRequest,
    RetrievalResponse,
    RetrievedChunk,
)
from backend.app.services.multilingual.projector import BilingualQueryProjector
from backend.app.services.multilingual.retrieval import CrossLingualRetriever


# =============================================================================
# 1. Bilingual Query Projector Tests
# =============================================================================

def test_projector_pure_english_bypass():
    """Verify pure English legal query is bypassed without mutation (0% regression)."""
    projector = BilingualQueryProjector()
    query = "What is the scope of Section 3(p) under the Indian Patents Act, 1970?"
    result = projector.project_query(query)

    assert result.source_language == LanguageCode.ENGLISH
    assert result.has_projection is False
    assert result.projected_query == query
    assert len(result.anchors) == 0


def test_projector_adr011_botanical_ambiguity():
    """Verify ADR-011: Brahmi projects both Bacopa monnieri and Centella asiatica."""
    projector = BilingualQueryProjector()
    query = "क्या ब्राह्मी की दवा का पेटेंट धारा 3(p) के तहत खारिज हो सकता है?"
    result = projector.project_query(query)

    assert result.has_projection is True
    bot_anchors = [a for a in result.anchors if a.kind == ProjectedAnchorKind.BOTANICAL_BINOMIAL]
    species_names = {a.anchor_text for a in bot_anchors}

    # Must contain both candidate taxa without collapsing into one
    assert "Bacopa monnieri" in species_names
    assert "Centella asiatica" in species_names
    assert any(a.is_ambiguous for a in bot_anchors)
    assert any("multiple distinct species" in w for w in result.warnings)


def test_projector_shankhapushpi_tri_species_ambiguity():
    """Verify ADR-011: Shankhapushpi projects all 3 candidate botanical taxa."""
    projector = BilingualQueryProjector()
    query = "ಶಂಖಪುಷ್ಪಿ ಔಷಧಕ್ಕೆ ಪೇಟೆಂಟ್ ಸಿಗುವುದೇ?"
    result = projector.project_query(query)

    bot_anchors = [a for a in result.anchors if a.kind == ProjectedAnchorKind.BOTANICAL_BINOMIAL]
    species_names = {a.anchor_text for a in bot_anchors}

    assert "Convolvulus pluricaulis" in species_names
    assert "Evolvulus alsinoides" in species_names
    assert "Clitoria ternatea" in species_names


def test_projector_statutory_pinpoints_six_languages():
    """Verify statutory section extraction across all 6 languages."""
    projector = BilingualQueryProjector()
    queries = {
        LanguageCode.HINDI: "धारा 3(p) पेटेंट",
        LanguageCode.TELUGU: "సెక్షన్ 3(p) పేటెంట్",
        LanguageCode.TAMIL: "பிரிவு 3(p) காப்புரிமை",
        LanguageCode.KANNADA: "ಕಲಂ 3(p) ಪೇಟೆಂಟ್",
        LanguageCode.MALAYALAM: "വകുപ്പ് 3(p) പേറ്റന്റ്",
    }

    for lang, q in queries.items():
        res = projector.project_query(q)
        sec_anchors = [a.anchor_text for a in res.anchors if a.kind == ProjectedAnchorKind.STATUTORY_SECTION]
        assert "Section 3(p)" in sec_anchors, f"Failed for {lang.value}: {q}"


# =============================================================================
# 2. Candidate Deduplication & Min-Distance Preservation
# =============================================================================

def _make_dummy_chunk(chunk_id: str, distance: float, score: float) -> RetrievedChunk:
    meta = LegalDocumentChunkMetadata(
        document_id="doc-test",
        version_id="v1",
        title="Test Act",
        authority="Test Authority",
        jurisdiction=Jurisdiction.INDIA,
        document_type=DocumentType.STATUTE,
        section_ref="Section 3(p)",
        effective_from=date(2020, 1, 1),
        snapshot_hash="hash123",
        retrieval_date=date(2024, 1, 1),
        status=LegalStatus.ACTIVE,
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=f"Content for {chunk_id}",
        parent_context="Context",
        structure_type="Section",
        page_start=1,
        page_end=2,
        is_ambiguous_structure=False,
        score=score,
        distance=distance,
        metadata=meta,
    )


def test_candidate_merging_deduplication():
    """Verify candidate pools deduplicate identical chunk_ids keeping minimum distance."""
    pool_a = [
        _make_dummy_chunk("chunk-1", distance=0.25, score=0.75),
        _make_dummy_chunk("chunk-2", distance=0.40, score=0.60),
    ]
    pool_b = [
        _make_dummy_chunk("chunk-1", distance=0.15, score=0.85),  # Closer in pool_b!
        _make_dummy_chunk("chunk-3", distance=0.30, score=0.70),
    ]

    merged = CrossLingualRetriever.merge_candidate_pools(pool_a, pool_b)

    assert len(merged) == 3
    chunk_map = {c.chunk_id: c for c in merged}

    # chunk-1 must keep lower distance (0.15) and higher score (0.85)
    assert chunk_map["chunk-1"].distance == 0.15
    assert chunk_map["chunk-1"].score == 0.85

    # Order must be descending by score: chunk-1 (0.85) -> chunk-3 (0.70) -> chunk-2 (0.60)
    assert [c.chunk_id for c in merged] == ["chunk-1", "chunk-3", "chunk-2"]


# =============================================================================
# 3. Strategy Comparison & Execution Tests
# =============================================================================

@pytest.fixture(scope="module")
def retriever():
    return CrossLingualRetriever()


def test_all_four_retrieval_strategies(retriever):
    """Verify execution of Strategy A, B, C, and D for a Hindi query."""
    q = "क्या अश्वगंधा की दवा का पेटेंट धारा 3(p) के तहत खारिज हो सकता है?"
    target = "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p"

    comparisons = retriever.compare_strategies(
        query=q,
        target_chunk_id=target,
        jurisdiction=JurisdictionMode.INDIA,
    )

    assert len(comparisons) == 4
    strat_map = {c.strategy: c for c in comparisons}

    # Strategy D must find target Section 3(p) with Recall@1 = 1.0 and MRR = 1.0
    strat_d = strat_map[CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED]
    assert strat_d.statutory_target_found is True
    assert strat_d.recall_at_1 == 1.0
    assert strat_d.recall_at_5 == 1.0
    assert strat_d.mrr == 1.0
    assert strat_d.top_1_chunk_id == target


def test_six_language_retrieval_precision(retriever):
    """Verify Section 3(p) is retrieved at Rank 1 across all 6 Indic languages under Strategy D."""
    test_cases = [
        ("en", "Explain Section 3(p) patent exclusions for traditional knowledge in India."),
        ("hi", "क्या अश्वगंधा की दवा का पेटेंट धारा 3(p) के तहत खारिज हो सकता है?"),
        ("te", "అశ్వగంధ మూలికా ఔషధానికి సెక్షన్ 3(p) కింద పేటెంట్ తిరస్కరించబడుతుందా?"),
        ("ta", "அஸ்வகந்தா மூலிகை மருந்துக்கு பிரிவு 3(p) கீழ் காப்புரிமை நிராகரிக்கப்படுமா?"),
        ("kn", "ಅಶ್ವಗಂಧ ಮೂಲಿಕೆಯ ಔಷಧಕ್ಕೆ ಕಲಂ 3(p) ಅಡಿಯಲ್ಲಿ ಪೇಟೆಂಟ್ ಸಿಗುವುದೇ?"),
        ("ml", "അമുക്കുരം അടങ്ങിയ ഔഷധത്തിന് വകുപ്പ് 3(p) പ്രകാരം പേറ്റന്റ് നിഷേധിക്കപ്പെടുമോ?"),
    ]
    target = "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p"

    for lang, q_text in test_cases:
        req = RetrievalRequest(
            query=q_text,
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
        )
        resp, proj = retriever.retrieve(req, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        top_chunks = [c.chunk_id for c in resp.chunks]
        assert len(top_chunks) > 0, f"No chunks returned for {lang}"
        assert top_chunks[0] == target, f"Target not Rank 1 for {lang} (got {top_chunks[0]})"


def test_jurisdiction_isolation(retriever):
    """Verify cross-lingual India retrieval never leaks International treaty chunks."""
    req = RetrievalRequest(
        query="धारा 3(p) पेटेंट अपवर्जन और पारंपरिक ज्ञान",
        jurisdiction=JurisdictionMode.INDIA,
        top_k=5,
    )
    resp, _ = retriever.retrieve(req)

    for c in resp.chunks:
        assert c.metadata.jurisdiction == Jurisdiction.INDIA
        assert "trips" not in c.chunk_id.lower()
        assert "cbd" not in c.chunk_id.lower()


def test_safe_abstention_out_of_scope(retriever):
    """Verify out-of-scope non-legal queries yield zero statutory anchors."""
    q = "What is the best recipe for baking chocolate chip cookies at home?"
    proj = retriever.projector.project_query(q)

    assert proj.has_projection is False
    assert len(proj.anchors) == 0


# =============================================================================
# 4. FastAPI /api/v1/query Endpoint Integration
# =============================================================================

def _run_coro(coro):
    """Run async coroutine synchronously for testing."""
    try:
        coro.send(None)
    except StopIteration as e:
        return e.value
    raise RuntimeError("Coroutine did not finish synchronously")


def test_api_endpoint_cross_lingual_retrieval():
    """Verify /api/v1/query endpoint logic handles multilingual parameters and returns multilingual_context."""
    from datetime import date
    from unittest.mock import patch, MagicMock
    from backend.app.api.v1.endpoints import query as query_endpoint
    from backend.app.api.v1.endpoints.query import query_guidance
    from backend.app.schemas.auth import AuthenticatedPrincipal
    from backend.app.schemas.query import QueryRequest
    from backend.app.schemas.retrieval import RetrievalResponse, RetrievedChunk
    from backend.app.core.constants import DocumentType, Jurisdiction, LegalStatus
    from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
    from backend.app.services.generation.llm_service import LLMService

    meta = LegalDocumentChunkMetadata(
        document_id="doc-patents-1970",
        version_id="doc-patents-1970-v1",
        parent_version_id=None,
        title="The Patents Act, 1970",
        authority="Indian Patent Office",
        jurisdiction=Jurisdiction.INDIA,
        document_type=DocumentType.STATUTE,
        section_ref="Section 3(p)",
        effective_from=date(1972, 4, 20),
        effective_until=None,
        status=LegalStatus.ACTIVE,
        source_url=None,
        source_snapshot="snapshots/doc.pdf",
        snapshot_hash="hash123",
        retrieval_date=date(2026, 11, 1),
        applicable_domain=["IPR", "Traditional Knowledge"],
    )
    chunk = RetrievedChunk(
        chunk_id="chunk-3p",
        content="Section 3(p) an invention which in effect is traditional knowledge is not patentable.",
        parent_context="The Patents Act, 1970 > Section 3(p)",
        structure_type="Section",
        page_start=1,
        page_end=1,
        is_ambiguous_structure=False,
        score=0.95,
        distance=0.05,
        metadata=meta,
    )

    mock_resp = RetrievalResponse(
        query="क्या अश्वगंधा की दवा का पेटेंट धारा 3(p) के तहत खारिज हो सकता है?",
        jurisdiction=JurisdictionMode.INDIA,
        total_retrieved=1,
        chunks=[chunk],
        india_chunks=[chunk],
        international_chunks=[],
        disclaimer="Mandatory Legal Disclaimer",
        bilingual_projection={
            "source_language": "hi",
            "projected_query": "क्या अश्वगंधा की दवा का पेटेंट धारा 3(p) के तहत खारिज हो सकता है? Section 3(p) traditional knowledge Withania somnifera",
            "has_projection": True,
            "anchors": [{"anchor_text": "Section 3(p)"}, {"anchor_text": "Withania somnifera"}],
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
        query="क्या अश्वगंधा की दवा का पेटेंट धारा 3(p) के तहत खारिज हो सकता है?",
        jurisdiction=JurisdictionMode.INDIA,
        query_language="hi",
    )
    with patch.object(LLMService, "generate_text", return_value=None), \
         patch.object(LLMService, "is_configured", property(lambda self: False)):
        response = _run_coro(query_guidance(request=req, principal=principal))
        assert response is not None
        assert len(response.citations) > 0
        assert "3(p)" in response.citations[0].section_ref

        # Verify multilingual_context metadata is preserved in API response
        m_ctx = response.multilingual_context
        assert m_ctx is not None
        assert m_ctx["detected_language"] == "hi"
        assert m_ctx["has_projection"] is True
        assert len(m_ctx["anchors"]) > 0


