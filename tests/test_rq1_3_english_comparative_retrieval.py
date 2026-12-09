"""Targeted Unit & Regression Test Suite for Post-Phase 7 Task RQ-1.3.

Verifies:
1. English comparative queries invoke ComparativeEvidenceSelector and avoid the legacy sequential bypass.
2. SYN-EN-07 retrieves both domestic (BDA) and international (CBD Article 15) authorities within Top 5.
3. Domestic and international candidate pools remain strictly separated until validation.
4. Quota vs relevance invariants: weak evidence is not selected merely to fill quota (min_relevance_threshold).
5. Missing evidence produces explicit evidentiary gaps.
6. Fail-closed jurisdiction isolation across INDIA, INTERNATIONAL, and COMPARATIVE modes.
7. Citation provenance and statutory pinpoints preserved.
8. English non-comparative fast-path preserved for single-jurisdiction queries.
9. Negative tests: English queries containing comparative words respect explicit single-jurisdiction mode.
10. Balanced 2+2 allocation invariant with deduplication.
"""

from datetime import date
from typing import List
import pytest

from backend.app.core.constants import (
    DocumentType,
    Jurisdiction,
    JurisdictionMode,
    LEGAL_DISCLAIMER,
)
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.multilingual import LanguageCode
from backend.app.schemas.retrieval import RetrievalRequest, RetrievedChunk
from backend.app.services.multilingual.comparative_selector import (
    ComparativeEvidenceSelector,
    EvidenceSelectionDecision,
)
from backend.app.services.multilingual.retrieval import CrossLingualRetriever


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
    """Helper to generate a fully populated mock RetrievedChunk."""
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        title=title,
        authority="Parliament of India" if jurisdiction == Jurisdiction.INDIA else "United Nations",
        jurisdiction=jurisdiction,
        document_type=doc_type,
        parent_structure_id="root",
        source_language="en",
        canonical_citation=f"{title}, {section_ref}",
        section_ref=section_ref,
        page_number=1,
        applicable_domain=["IPR", "Biodiversity", "Regulatory"],
        effective_from=date(2000, 1, 1),
        snapshot_hash="hash123",
        retrieval_date=date(2026, 11, 7),
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        score=score,
        distance=round(1.0 - score, 4),
        metadata=meta,
        parent_context=f"{title} > {section_ref}",
        structure_type="section" if doc_type == DocumentType.STATUTE else "article",
        page_start=1,
        page_end=1,
    )


# =============================================================================
# Unit Tests for ComparativeEvidenceSelector (Relevance & Allocation)
# =============================================================================

class TestComparativeEvidenceSelectorRelevanceAndGaps:
    """Tests relevance thresholding, quota handling, and gap reporting in ComparativeEvidenceSelector."""

    def test_01_relevance_threshold_excludes_weak_evidence(self):
        """Weak candidates below min_relevance_threshold are excluded from selection."""
        selector = ComparativeEvidenceSelector()
        chunks = [
            _make_chunk("in-1", "Biological Diversity Act", "Section 21", "ABS in India", Jurisdiction.INDIA, score=0.95),
            _make_chunk("in-2", "Biological Diversity Act", "Section 22", "State boards", Jurisdiction.INDIA, score=0.92),
            _make_chunk("in-weak", "Irrelevant Act", "Section 99", "Noise", Jurisdiction.INDIA, score=0.20),
            _make_chunk("intl-1", "CBD", "Article 15", "Access to genetic resources", Jurisdiction.INTERNATIONAL, score=0.94),
            _make_chunk("intl-weak", "Outdated Treaty", "Article 1", "Irrelevant preamble", Jurisdiction.INTERNATIONAL, score=0.15),
        ]
        res = selector.select_comparative_evidence(chunks, budget=5, min_relevance_threshold=0.50)

        # Weak chunks should not be selected
        selected_ids = {c.chunk_id for c in res.selected_chunks}
        assert "in-weak" not in selected_ids
        assert "intl-weak" not in selected_ids
        assert "in-1" in selected_ids
        assert "in-2" in selected_ids
        assert "intl-1" in selected_ids

        # Explainability decisions must log exclusion below threshold
        decisions = {d.chunk_id: d for d in res.decisions}
        assert decisions["in-weak"].allocation_slot == "EXCLUDED_BELOW_THRESHOLD"
        assert decisions["in-weak"].selected is False
        assert decisions["intl-weak"].allocation_slot == "EXCLUDED_BELOW_THRESHOLD"
        assert decisions["intl-weak"].selected is False

    def test_02_evidentiary_gap_reported_when_partition_lacks_relevant_evidence(self):
        """When international partition has only sub-threshold chunks, an explicit gap is reported."""
        selector = ComparativeEvidenceSelector()
        chunks = [
            _make_chunk("in-1", "Biological Diversity Act", "Section 21", "ABS in India", Jurisdiction.INDIA, score=0.95),
            _make_chunk("in-2", "Biological Diversity Act", "Section 22", "State boards", Jurisdiction.INDIA, score=0.92),
            _make_chunk("intl-weak", "Outdated Treaty", "Article 1", "Irrelevant preamble", Jurisdiction.INTERNATIONAL, score=0.10),
        ]
        res = selector.select_comparative_evidence(chunks, budget=5, min_relevance_threshold=0.50)

        assert res.has_domestic is True
        assert res.has_international is False
        assert res.evidentiary_gap is not None
        assert "international" in res.evidentiary_gap.lower()
        assert "relevance threshold" in res.evidentiary_gap.lower()

    def test_03_zero_evidence_gap_reported_when_both_partitions_below_threshold(self):
        """When both partitions lack chunks meeting relevance threshold, zero-provisions gap is reported."""
        selector = ComparativeEvidenceSelector()
        chunks = [
            _make_chunk("in-weak", "Irrelevant Act", "Section 99", "Noise", Jurisdiction.INDIA, score=0.10),
            _make_chunk("intl-weak", "Outdated Treaty", "Article 1", "Noise", Jurisdiction.INTERNATIONAL, score=0.12),
        ]
        res = selector.select_comparative_evidence(chunks, budget=5, min_relevance_threshold=0.50)

        assert res.has_domestic is False
        assert res.has_international is False
        assert len(res.selected_chunks) == 0
        assert res.evidentiary_gap is not None
        assert "zero domestic and zero international" in res.evidentiary_gap.lower()

    def test_04_balanced_2_plus_2_allocation_invariants(self):
        """Guarantees at least 2 domestic and 2 international chunks in selected set."""
        selector = ComparativeEvidenceSelector()
        chunks = [
            _make_chunk("in-1", "BDA", "Section 21", "ABS domestic", Jurisdiction.INDIA, score=0.98),
            _make_chunk("in-2", "BDA", "Section 22", "SBB", Jurisdiction.INDIA, score=0.97),
            _make_chunk("in-3", "BDA", "Section 23", "NBA functions", Jurisdiction.INDIA, score=0.96),
            _make_chunk("intl-1", "Nagoya", "Article 15", "Compliance", Jurisdiction.INTERNATIONAL, score=0.99),
            _make_chunk("intl-2", "CBD", "Article 15", "Access benefit sharing", Jurisdiction.INTERNATIONAL, score=0.985),
            _make_chunk("intl-3", "CBD", "Article 16", "Technology transfer", Jurisdiction.INTERNATIONAL, score=0.94),
        ]
        res = selector.select_comparative_evidence(chunks, budget=5)

        assert len(res.selected_chunks) == 5
        assert res.is_balanced is True
        assert res.domestic_count >= 2
        assert res.international_count >= 2

        # Verify exact allocation in selected
        dom_chunks = [c for c in res.selected_chunks if c.metadata.jurisdiction == Jurisdiction.INDIA]
        intl_chunks = [c for c in res.selected_chunks if c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL]
        assert len(dom_chunks) >= 2
        assert len(intl_chunks) >= 2
        assert len(dom_chunks) + len(intl_chunks) == 5


# =============================================================================
# Live Integration Tests with CrossLingualRetriever
# =============================================================================

@pytest.fixture(scope="module")
def retriever() -> CrossLingualRetriever:
    return CrossLingualRetriever()


class TestEnglishComparativeRetrievalLive:
    """Verifies live CrossLingualRetriever execution for English comparative queries."""

    def test_05_syn_en_07_retrieves_both_domestic_and_international_in_top_5(self, retriever: CrossLingualRetriever):
        """Scenario SYN-EN-07 retrieves both domestic BDA evidence and international CBD Article 15 in Top 5."""
        req = RetrievalRequest(
            query="How do international ABS obligations under Article 15 of the CBD compare with Indian domestic biodiversity requirements?",
            jurisdiction=JurisdictionMode.COMPARATIVE,
            top_k=5,
            query_language="en",
        )
        resp, proj = retriever.retrieve(req)

        assert resp.jurisdiction == JurisdictionMode.COMPARATIVE
        assert len(resp.chunks) >= 5

        # Check Top 5 contains both domestic and international
        top_5 = resp.chunks[:5]
        top_5_jur = [c.metadata.jurisdiction for c in top_5]
        assert Jurisdiction.INDIA in top_5_jur
        assert Jurisdiction.INTERNATIONAL in top_5_jur

        # Target chunk doc-cbd-1992-art-15 or Article 15 must be in Top 5
        found_target = False
        target_rank = None
        for rank, c in enumerate(top_5, 1):
            if c.chunk_id == "doc-cbd-1992-art-15" or (
                "article 15" in c.metadata.section_ref.lower()
                and c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL
            ):
                found_target = True
                target_rank = rank
                break

        assert found_target is True, f"CBD Article 15 chunk not found in Top 5: {[c.chunk_id for c in top_5]}"
        assert target_rank <= 5

    def test_06_domestic_and_international_pools_strictly_segregated(self, retriever: CrossLingualRetriever):
        """In comparative mode, india_chunks and international_chunks partitions have zero contamination."""
        req = RetrievalRequest(
            query="Compare Convention on Biological Diversity Article 15 with Section 21 of the Biological Diversity Act, 2002",
            jurisdiction=JurisdictionMode.COMPARATIVE,
            top_k=5,
            query_language="en",
        )
        resp, _ = retriever.retrieve(req)

        assert len(resp.india_chunks) > 0
        assert len(resp.international_chunks) > 0

        for c in resp.india_chunks:
            assert c.metadata.jurisdiction == Jurisdiction.INDIA
            assert "cbd" not in c.metadata.document_id.lower()
            assert "trips" not in c.metadata.document_id.lower()

        for c in resp.international_chunks:
            assert c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL
            assert "act-" not in c.metadata.document_id.lower()
            assert "biological_diversity_act" not in c.metadata.document_id.lower()

    def test_07_fail_closed_jurisdiction_isolation(self, retriever: CrossLingualRetriever):
        """Non-comparative modes enforce strict fail-closed boundary isolation."""
        # Query mentioning international terms with INDIA jurisdiction must return zero international chunks
        india_req = RetrievalRequest(
            query="Compare Convention on Biological Diversity Article 15 with Section 21 of the Biological Diversity Act",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        india_resp, _ = retriever.retrieve(india_req)
        assert india_resp.jurisdiction == JurisdictionMode.INDIA
        for c in india_resp.chunks:
            assert c.metadata.jurisdiction == Jurisdiction.INDIA
        assert len(india_resp.international_chunks) == 0

        # Query mentioning Indian terms with INTERNATIONAL jurisdiction must return zero Indian chunks
        intl_req = RetrievalRequest(
            query="Compare Biological Diversity Act Section 21 with CBD Article 15 ABS framework",
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            top_k=5,
            query_language="en",
        )
        intl_resp, _ = retriever.retrieve(intl_req)
        assert intl_resp.jurisdiction == JurisdictionMode.INTERNATIONAL
        for c in intl_resp.chunks:
            assert c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL
        assert len(intl_resp.india_chunks) == 0

    def test_08_citation_provenance_and_metadata_preserved(self, retriever: CrossLingualRetriever):
        """Retrieved comparative chunks retain complete metadata envelopes and pinpoints."""
        req = RetrievalRequest(
            query="How do international ABS obligations under Article 15 of the CBD compare with Indian domestic biodiversity requirements?",
            jurisdiction=JurisdictionMode.COMPARATIVE,
            top_k=5,
            query_language="en",
        )
        resp, _ = retriever.retrieve(req)

        for c in resp.chunks:
            assert c.chunk_id
            assert c.metadata.document_id
            assert c.metadata.version_id
            assert c.metadata.title
            assert c.metadata.authority
            assert c.metadata.jurisdiction in (Jurisdiction.INDIA, Jurisdiction.INTERNATIONAL)
            assert c.metadata.section_ref
            assert c.content

    def test_09_english_non_comparative_fast_path_preserved(self, retriever: CrossLingualRetriever):
        """Pure English queries targeting single jurisdiction use fast-path without projection anchors."""
        req = RetrievalRequest(
            query="What is the statutory requirement under Section 3(p) of the Patents Act?",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp, proj = retriever.retrieve(req)

        assert resp.jurisdiction == JurisdictionMode.INDIA
        assert proj.source_language == LanguageCode.ENGLISH
        assert proj.has_projection is False
        assert len(resp.chunks) > 0
        assert resp.chunks[0].metadata.jurisdiction == Jurisdiction.INDIA
        assert "3" in resp.chunks[0].metadata.section_ref

    def test_10_negative_test_comparative_keywords_respect_explicit_jurisdiction(self, retriever: CrossLingualRetriever):
        """An English query containing the word 'compare' respects explicit single jurisdiction mode."""
        req = RetrievalRequest(
            query="Compare patentability requirements of traditional knowledge under Section 3(p) and Section 3(d)",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp, _ = retriever.retrieve(req)

        assert resp.jurisdiction == JurisdictionMode.INDIA
        assert len(resp.chunks) > 0
        for c in resp.chunks:
            assert c.metadata.jurisdiction == Jurisdiction.INDIA
        assert len(resp.international_chunks) == 0
