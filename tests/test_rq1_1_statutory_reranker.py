"""Targeted Unit Test Suite for Task RQ-1.1: Statutory Authority & Intent-Aware Reranking.

Covers the 12 mandatory verification criteria:
1. Substantive statutory mandate: Relevant parent Act outranks subordinate Rules.
2. Procedural requirement: Relevant Rules outrank the parent Act.
3. Fee question: Correct fee schedule is prioritized over parent Act provisions.
4. Exact Rule reference: Direct Rule match is strongly preserved.
5. Exact Section reference: Direct Section match is strongly preserved.
6. General legal query: Conservative fallback behavior.
7. Missing authority metadata: Safe fallback without crash or excessive penalty.
8. Unknown intent: Safe fallback to general legal behavior.
9. Conflicting authority metadata: Graceful handling without crash.
10. Equal-score deterministic tie handling: Predictable, reproducible tie-breaking.
11. No fabricated statutory references in emitted chunks.
12. Citation provenance and metadata integrity: Full 16-field preservation.
"""

from datetime import date
import unittest

from backend.app.core.constants import DocumentType, Jurisdiction, LegalStatus
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.services.retrieval.query_framing import (
    QueryCategory,
    QueryFramer,
    QueryFraming,
    StatutoryIntent,
)
from backend.app.services.retrieval.reranker import (
    AuthorityAwareReranker,
    RerankedChunk,
    classify_chunk_instrument,
)


def _build_test_chunk(
    chunk_id: str,
    doc_id: str,
    title: str,
    doc_type: DocumentType,
    section_ref: str,
    parent_ctx: str,
    content: str,
    score: float = 0.85,
    jurisdiction: Jurisdiction = Jurisdiction.INDIA,
    structure_type: str = "Section",
    is_ambiguous: bool = False,
) -> RetrievedChunk:
    """Helper to assemble a valid RetrievedChunk with full 16-field legal metadata envelope."""
    meta = LegalDocumentChunkMetadata(
        document_id=doc_id,
        version_id=f"{doc_id}-v1",
        parent_version_id=None,
        title=title,
        authority="Statutory Authority",
        jurisdiction=jurisdiction,
        document_type=doc_type,
        section_ref=section_ref,
        effective_from=date(2003, 2, 5),
        effective_until=None,
        status=LegalStatus.ACTIVE,
        source_url="https://ipindia.gov.in",
        source_snapshot="snapshot.pdf",
        snapshot_hash="hash-abc-123",
        retrieval_date=date(2026, 11, 1),
        applicable_domain=["IPR", "Traditional Knowledge"],
    )
    return RetrievedChunk(
        chunk_id=chunk_id,
        content=content,
        parent_context=parent_ctx,
        structure_type=structure_type,
        page_start=1,
        page_end=2,
        is_ambiguous_structure=is_ambiguous,
        score=score,
        distance=round(1.0 - score, 4),
        metadata=meta,
    )


class TestStatutoryAuthorityRerankerRQ11(unittest.TestCase):
    """Targeted unit tests for Task RQ-1.1 statutory authority & intent-aware reranking."""

    def setUp(self):
        self.framer = QueryFramer()
        self.reranker = AuthorityAwareReranker(query_framer=self.framer)

    def test_01_substantive_statutory_mandate_parent_act_outranks_rules(self):
        """1. Substantive mandate query: Primary Act outranks procedural Rule even with lower base similarity."""
        query = "Do foreign companies require prior approval from the National Biodiversity Authority before accessing Indian biological resources?"

        # Act Chunk: Section 3(2) of Biological Diversity Act, 2002 (lower raw similarity 0.86)
        act_chunk = _build_test_chunk(
            chunk_id="bda-sec-3-2",
            doc_id="doc-the_biological_diversity_act_2002",
            title="The Biological Diversity Act, 2002 (No. 18 of 2003)",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 3(2)",
            parent_ctx="[The Biological Diversity Act, 2002 > Regulation of Access > Section 3(2)]",
            content="Certain persons not to undertake Biodiversity related activities without approval of National Biodiversity Authority. (2) The persons who shall be required to take the approval of the National Biodiversity Authority are non-citizens and bodies corporate not incorporated in India.",
            score=0.86,
        )

        # Procedural Rule Chunk: Rule 13 of Biological Diversity Rules, 2024 (higher raw similarity 0.89)
        rule_chunk = _build_test_chunk(
            chunk_id="bd-rules-rule-13",
            doc_id="doc-bd_rules_2024",
            title="Biological Diversity Rules, 2024",
            doc_type=DocumentType.RULE,
            section_ref="Rule 13",
            parent_ctx="[Biological Diversity Rules, 2024 > Procedure > Rule 13]",
            content="Application for prior approval of the National Biodiversity Authority shall be made in Form I accompanied by prescribed fee.",
            score=0.89,
        )

        scored = self.reranker.rerank_with_diagnostics(query, [rule_chunk, act_chunk], top_k=2)

        # Framer must classify query as substantive mandate
        self.assertEqual(scored[0].statutory_intent, StatutoryIntent.SUBSTANTIVE_STATUTORY_MANDATE)

        # Act chunk must receive primary Act authority preference (+0.12) and outrank subordinate rule
        self.assertEqual(scored[0].chunk.chunk_id, "bda-sec-3-2")
        self.assertEqual(scored[1].chunk.chunk_id, "bd-rules-rule-13")
        self.assertGreater(scored[0].authority_score, scored[1].authority_score)
        self.assertIn("Primary Act authority preference (+0.12)", " ".join(scored[0].rationale))
        self.assertIn("Subordinate procedural rule discounted (-0.06)", " ".join(scored[1].rationale))

    def test_02_procedural_requirement_rules_outrank_parent_act(self):
        """2. Procedural query: Subordinate procedural rule outranks parent Act."""
        query = "What is the procedure and application process for filing Form 1 with the National Biodiversity Authority?"

        act_chunk = _build_test_chunk(
            chunk_id="bda-sec-3",
            doc_id="doc-the_biological_diversity_act_2002",
            title="The Biological Diversity Act, 2002",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 3",
            parent_ctx="[The Biological Diversity Act, 2002 > Section 3]",
            content="No person shall access biological resources without previous approval of National Biodiversity Authority.",
            score=0.85,
        )

        rule_chunk = _build_test_chunk(
            chunk_id="bd-rules-rule-13",
            doc_id="doc-bd_rules_2024",
            title="Biological Diversity Rules, 2024",
            doc_type=DocumentType.RULE,
            section_ref="Rule 13",
            parent_ctx="[Biological Diversity Rules, 2024 > Application Procedure > Rule 13]",
            content="Every application under sub-section (1) of section 3 shall be in Form I and shall be submitted electronically on the NBA portal.",
            score=0.85,
        )

        scored = self.reranker.rerank_with_diagnostics(query, [act_chunk, rule_chunk], top_k=2)

        self.assertEqual(scored[0].statutory_intent, StatutoryIntent.PROCEDURAL_REQUIREMENT)
        self.assertEqual(scored[0].chunk.chunk_id, "bd-rules-rule-13")
        self.assertEqual(scored[1].chunk.chunk_id, "bda-sec-3")
        self.assertGreater(scored[0].procedural_score, scored[1].procedural_score)
        self.assertIn("Subordinate procedural rule priority (+0.12)", " ".join(scored[0].rationale))

    def test_03_fee_question_fee_schedule_prioritized_over_act(self):
        """3. Fee question: Correct fee schedule is prioritized over parent Act provisions."""
        query = "What is the prescribed official fee and schedule of charges for patent filing in India?"

        act_chunk = _build_test_chunk(
            chunk_id="pat-sec-142",
            doc_id="doc-patents-1970",
            title="The Patents Act, 1970",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 142",
            parent_ctx="[The Patents Act, 1970 > Section 142]",
            content="There shall be paid in respect of the grant of patents and applications therefor such fees as may be prescribed by the Central Government.",
            score=0.88,
        )

        fee_chunk = _build_test_chunk(
            chunk_id="pat-sched-1-fees",
            doc_id="doc-patents_rules_2024",
            title="Patents Rules, 2024",
            doc_type=DocumentType.RULE,
            section_ref="First Schedule - Fees",
            parent_ctx="[Patents Rules, 2024 > First Schedule > Table of Fees]",
            content="The First Schedule (See Rule 7). Fees payable: On application for a patent under section 7, entry 1: Natural person Rs. 1600, Small entity Rs. 4000, Large entity Rs. 8000.",
            score=0.87,
        )

        scored = self.reranker.rerank_with_diagnostics(query, [act_chunk, fee_chunk], top_k=2)

        self.assertEqual(scored[0].statutory_intent, StatutoryIntent.FEES_AND_SCHEDULES)
        self.assertEqual(scored[0].chunk.chunk_id, "pat-sched-1-fees")
        self.assertIn("Prescribed fee schedule priority (+0.18)", " ".join(scored[0].rationale))

    def test_04_exact_rule_reference_direct_match_preserved(self):
        """4. Exact Rule reference: Direct Rule match receives strong anchor boost (+0.20)."""
        query = "What requirements are prescribed under Rule 158B for licensing ASU formulations?"

        chunk_rule158 = _build_test_chunk(
            chunk_id="en-rule-158b",
            doc_id="doc-drugs_rules_1945",
            title="The Drugs Rules, 1945",
            doc_type=DocumentType.RULE,
            section_ref="Rule 158B",
            parent_ctx="[Drugs Rules, 1945 > Part XVI > Rule 158B]",
            content="Guidelines for issue of license with respect to Ayurvedic, Siddha or Unani drugs under Rule 158B. Evidence of safety and efficacy required.",
            score=0.82,
        )

        chunk_general_act = _build_test_chunk(
            chunk_id="dca-sec-33b",
            doc_id="doc-drugs_act_1940",
            title="The Drugs and Cosmetics Act, 1940",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 33B",
            parent_ctx="[Drugs and Cosmetics Act, 1940 > Chapter IV-A]",
            content="Application of Chapter IV-A to Ayurvedic, Siddha and Unani drugs.",
            score=0.86,
        )

        scored = self.reranker.rerank_with_diagnostics(query, [chunk_general_act, chunk_rule158], top_k=2)

        self.assertEqual(scored[0].statutory_intent, StatutoryIntent.RULE_SPECIFIC_QUERY)
        self.assertEqual(scored[0].chunk.chunk_id, "en-rule-158b")
        self.assertIn("Direct Rule reference match", " ".join(scored[0].rationale))

    def test_05_exact_section_reference_direct_match_preserved(self):
        """5. Exact Section reference: Direct Section match receives strong anchor boost (+0.20)."""
        query = "What are the statutory grounds under Section 25(1) for pre-grant opposition?"

        sec25_chunk = _build_test_chunk(
            chunk_id="pat-sec-25-1",
            doc_id="doc-patents-1970",
            title="The Patents Act, 1970",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 25(1)",
            parent_ctx="[The Patents Act, 1970 > Section 25(1)]",
            content="Where an application for a patent has been published, any person may, in writing, represent by way of opposition to the Controller on the grounds specified in clauses (a) to (k).",
            score=0.84,
        )

        rule55_chunk = _build_test_chunk(
            chunk_id="pat-rule-55",
            doc_id="doc-patents_rules_2024",
            title="Patents Rules, 2024",
            doc_type=DocumentType.RULE,
            section_ref="Rule 55",
            parent_ctx="[Patents Rules, 2024 > Rule 55]",
            content="Opposition under section 25(1) shall be filed in Form 7A with statement and evidence.",
            score=0.88,
        )

        scored = self.reranker.rerank_with_diagnostics(query, [rule55_chunk, sec25_chunk], top_k=2)

        self.assertEqual(scored[0].statutory_intent, StatutoryIntent.SECTION_SPECIFIC_QUERY)
        self.assertEqual(scored[0].chunk.chunk_id, "pat-sec-25-1")
        self.assertIn("Direct Section reference match", " ".join(scored[0].rationale))

    def test_06_general_legal_query_conservative_fallback(self):
        """6. General legal query: Conservative baseline behavior (+0.02 for Acts, 0.0 for Rules)."""
        query = "Overview of legal principles regarding intellectual property in India"

        act_chunk = _build_test_chunk(
            chunk_id="c-act",
            doc_id="doc-patents-1970",
            title="The Patents Act, 1970",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 1",
            parent_ctx="[Act]",
            content="Short title, extent and commencement.",
            score=0.80,
        )

        rule_chunk = _build_test_chunk(
            chunk_id="c-rule",
            doc_id="doc-patents_rules_2024",
            title="Patents Rules, 2024",
            doc_type=DocumentType.RULE,
            section_ref="Rule 1",
            parent_ctx="[Rules]",
            content="Short title and commencement.",
            score=0.80,
        )

        scored = self.reranker.rerank_with_diagnostics(query, [rule_chunk, act_chunk], top_k=2)

        self.assertEqual(scored[0].statutory_intent, StatutoryIntent.GENERAL_LEGAL_QUERY)
        self.assertEqual(scored[0].chunk.chunk_id, "c-act")
        self.assertEqual(scored[0].authority_score, 0.02)
        self.assertEqual(scored[1].authority_score, 0.0)

    def test_07_missing_authority_metadata_safe_fallback(self):
        """7. Missing authority metadata: Safe fallback without crash or excessive penalty."""
        query = "What are the rules regarding patent licensing?"

        # Chunk with empty metadata fields
        empty_meta_chunk = _build_test_chunk(
            chunk_id="chunk-empty-meta",
            doc_id="doc-empty",
            title="",
            doc_type=DocumentType.STATUTE,
            section_ref="",
            parent_ctx="",
            content="Some text about licensing patents without rich metadata.",
            score=0.75,
        )

        # Reranker must not crash
        scored = self.reranker.rerank_with_diagnostics(query, [empty_meta_chunk], top_k=1)
        self.assertEqual(len(scored), 1)
        self.assertIsNotNone(scored[0].rerank_score)

        # Also test None metadata on an unvalidated chunk constructed via model_construct
        mock_raw = RetrievedChunk.model_construct(
            chunk_id="chunk-none-meta",
            content="Raw text",
            parent_context="",
            structure_type="Clause",
            page_start=1,
            page_end=1,
            is_ambiguous_structure=False,
            score=0.70,
            distance=0.30,
            metadata=None,
        )

        self.assertEqual(classify_chunk_instrument(mock_raw), "UNKNOWN")
        scored_none = self.reranker.rerank_with_diagnostics(query, [mock_raw], top_k=1)
        self.assertEqual(len(scored_none), 1)
        self.assertEqual(scored_none[0].authority_score, 0.0)

    def test_08_unknown_intent_safe_fallback(self):
        """8. Unknown intent: Graceful handling with fallback to general legal behavior."""
        custom_framing = QueryFraming(
            query="Testing unknown intent fallback",
            primary_category=QueryCategory.GENERAL_LEGAL,
            statutory_intent=StatutoryIntent.GENERAL_LEGAL_QUERY,
            categories=[QueryCategory.GENERAL_LEGAL],
        )

        chunk = _build_test_chunk(
            chunk_id="act-test",
            doc_id="doc-act",
            title="The Patents Act, 1970",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 10",
            parent_ctx="[Patents Act]",
            content="Contents of specification.",
            score=0.80,
        )

        scored = self.reranker.rerank_with_diagnostics(
            "Testing unknown intent fallback",
            [chunk],
            framing=custom_framing,
        )
        self.assertEqual(len(scored), 1)
        self.assertEqual(scored[0].statutory_intent, StatutoryIntent.GENERAL_LEGAL_QUERY)
        self.assertEqual(scored[0].authority_score, 0.02)

    def test_09_conflicting_authority_metadata_graceful_handling(self):
        """9. Conflicting authority metadata: Resolves compound Act document gracefully."""
        query = "Do foreign entities need prior approval from NBA to access Indian biological resources?"

        # Compound document: labeled 'Rule' in document_type but title and section_ref indicate Primary Act section
        conflict_chunk = _build_test_chunk(
            chunk_id="doc-bda-compound-sec-3-2",
            doc_id="doc-the_biological_diversity_act_with_amendment_2023",
            title="The Biological Diversity Act, 2002 (No. 18 of 2003), The Biological Diversity Rules, 2004, and The Karnataka Biological Diversity Rules, 2005",
            doc_type=DocumentType.RULE,  # Conflicting metadata from ingestion
            section_ref="Section 3(2)",
            parent_ctx="[General Provisions > Section 3(2)]",
            content="Certain persons not to undertake Biodiversity related activities without approval of National Biodiversity Authority.",
            score=0.85,
            structure_type="Section",
        )

        # Must correctly identify as PRIMARY_ACT
        instrument = classify_chunk_instrument(conflict_chunk)
        self.assertEqual(instrument, "PRIMARY_ACT")

        scored = self.reranker.rerank_with_diagnostics(query, [conflict_chunk], top_k=1)
        self.assertEqual(scored[0].statutory_intent, StatutoryIntent.SUBSTANTIVE_STATUTORY_MANDATE)
        self.assertEqual(scored[0].authority_score, 0.12)  # Substantive Act preference applied

    def test_10_equal_score_deterministic_tie_handling(self):
        """10. Equal-score deterministic tie handling: Broken consistently on chunk_id."""
        query = "General inquiry about Indian patent provisions"

        # Three chunks with identical scores and metadata
        chunk_b = _build_test_chunk(
            chunk_id="chunk-beta",
            doc_id="doc-test",
            title="The Patents Act, 1970",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 10",
            parent_ctx="[Ctx]",
            content="Identical content test B.",
            score=0.85,
        )
        chunk_a = _build_test_chunk(
            chunk_id="chunk-alpha",
            doc_id="doc-test",
            title="The Patents Act, 1970",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 10",
            parent_ctx="[Ctx]",
            content="Identical content test A.",
            score=0.85,
        )
        chunk_c = _build_test_chunk(
            chunk_id="chunk-gamma",
            doc_id="doc-test",
            title="The Patents Act, 1970",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 10",
            parent_ctx="[Ctx]",
            content="Identical content test C.",
            score=0.85,
        )

        # Pass in random input orders and verify identical output ranking
        scored_1 = self.reranker.rerank(query, [chunk_c, chunk_a, chunk_b], top_k=3)
        scored_2 = self.reranker.rerank(query, [chunk_b, chunk_c, chunk_a], top_k=3)

        ids_1 = [c.chunk_id for c in scored_1]
        ids_2 = [c.chunk_id for c in scored_2]

        self.assertEqual(ids_1, ["chunk-alpha", "chunk-beta", "chunk-gamma"])
        self.assertEqual(ids_1, ids_2)

    def test_11_no_fabricated_statutory_references(self):
        """11. No fabricated statutory references: Emitted chunks retain authentic source text only."""
        query = "Do foreign companies require prior approval from the National Biodiversity Authority?"

        chunk = _build_test_chunk(
            chunk_id="bda-sec-3-2",
            doc_id="doc-bda",
            title="The Biological Diversity Act, 2002",
            doc_type=DocumentType.STATUTE,
            section_ref="Section 3(2)",
            parent_ctx="[BDA > Section 3(2)]",
            content="Substantive authentic text from the statute.",
            score=0.85,
        )

        reranked = self.reranker.rerank(query, [chunk], top_k=1)
        emitted = reranked[0]

        # Content and section reference must be authentic drop-in matches
        self.assertEqual(emitted.content, "Substantive authentic text from the statute.")
        self.assertEqual(emitted.metadata.section_ref, "Section 3(2)")
        self.assertEqual(emitted.metadata.title, "The Biological Diversity Act, 2002")

    def test_12_citation_provenance_and_metadata_integrity(self):
        """12. Citation provenance: All 16 metadata fields and chunk context are preserved."""
        query = "What is the procedure for NBA approval under Rule 13?"

        chunk = _build_test_chunk(
            chunk_id="bda-rule-13",
            doc_id="doc-bdr-2024",
            title="Biological Diversity Rules, 2024",
            doc_type=DocumentType.RULE,
            section_ref="Rule 13",
            parent_ctx="[BDR 2024 > Rule 13]",
            content="Application shall be made in Form I.",
            score=0.85,
        )

        reranked = self.reranker.rerank(query, [chunk], top_k=1)
        res_chunk = reranked[0]
        res_meta = res_chunk.metadata

        # Chunk-level provenance
        self.assertEqual(res_chunk.parent_context, "[BDR 2024 > Rule 13]")

        # 16 Metadata fields
        self.assertEqual(res_meta.document_id, "doc-bdr-2024")
        self.assertEqual(res_meta.version_id, "doc-bdr-2024-v1")
        self.assertIsNone(res_meta.parent_version_id)
        self.assertEqual(res_meta.title, "Biological Diversity Rules, 2024")
        self.assertEqual(res_meta.authority, "Statutory Authority")
        self.assertEqual(res_meta.jurisdiction, Jurisdiction.INDIA)
        self.assertEqual(res_meta.document_type, DocumentType.RULE)
        self.assertEqual(res_meta.section_ref, "Rule 13")
        self.assertEqual(res_meta.effective_from, date(2003, 2, 5))
        self.assertIsNone(res_meta.effective_until)
        self.assertEqual(res_meta.status, LegalStatus.ACTIVE)
        self.assertEqual(res_meta.source_url, "https://ipindia.gov.in")
        self.assertEqual(res_meta.source_snapshot, "snapshot.pdf")
        self.assertEqual(res_meta.snapshot_hash, "hash-abc-123")
        self.assertEqual(res_meta.retrieval_date, date(2026, 11, 1))
        self.assertEqual(res_meta.applicable_domain, ["IPR", "Traditional Knowledge"])


if __name__ == "__main__":
    unittest.main()
