"""Targeted Test Suite for Tasks RQ-1.4 / RQ-1.4.1: Ayurvedic Botanical Monograph Provenance & Retrieval.

Validates:
1. Bacopa monnieri monograph retrieval (API Part-I, Vol. II, 1999, printed pp. 25-27, PDF pp. 37-39).
2. Centella asiatica monograph retrieval (API Part-I, Vol. IV, 2004, printed pp. 61-63, PDF pp. 81-83).
3. Generic Brahmi ADR-011 ambiguity preservation (both taxa retrieved).
4. Both taxa remaining distinct in retrieved evidence (no taxonomic conflation).
5. Cross-lingual retrieval across English and all 5 Indic languages.
6. Latin binomial and vernacular synonym matching.
7. Citation and page-pinpoint integrity (Vol. II PDF pp. 37-39 / printed pp. 25-27; Vol. IV PDF pp. 81-83 / printed pp. 61-63; Rule 158B pp. 178-181).
8. Provenance validation and 16-field metadata parity.
9. Duplicate-ingestion prevention and idempotence.
10. Jurisdiction isolation (India vs International boundary guards).
11. Temporal UNKNOWN preservation (SYN-*-09 draft scenarios unaffected).
12. Safe abstention when authoritative evidence is unavailable.
13. Negative test: Non-conflation of species-specific pharmacopoeial markers.
14. Statutory retrieval regression protection (Patents Act Section 3(p), BDA Section 3(2), Rule 158B).
"""

import json
from pathlib import Path
import pytest

from backend.app.core.constants import DocumentType, Jurisdiction, JurisdictionMode
from backend.app.schemas.multilingual import CrossLingualRetrievalStrategy, LanguageCode
from backend.app.schemas.retrieval import RetrievalRequest
from backend.app.services.multilingual.retrieval import CrossLingualRetriever
from backend.app.services.retrieval.indexer import CorpusIndexer
from backend.app.services.retrieval.vector_store import VectorStoreService


@pytest.fixture(scope="module")
def retriever():
    """Module-level persistent CrossLingualRetriever fixture."""
    return CrossLingualRetriever()


@pytest.fixture(scope="module")
def vector_store():
    """Module-level VectorStoreService fixture."""
    return VectorStoreService()


class TestBotanicalMonographRetrieval:
    """Test suite for Task RQ-1.4 Ayurvedic botanical retrieval and ADR-011 ambiguity."""

    def test_bacopa_monnieri_monograph_retrieval(self, retriever):
        """1. Verify explicit Bacopa monnieri query retrieves API Vol. II monograph."""
        req = RetrievalRequest(
            query="Bacopa monnieri Brahmi Scrophulariaceae Alkaloids pharmacopoeial standards",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp, _ = retriever.retrieve(req, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        assert len(resp.chunks) > 0

        # Verify Bacopa monograph is in Top 3
        chunk_ids = [c.chunk_id for c in resp.chunks[:3]]
        assert "doc-api-part1-vol2-monograph-brahmi" in chunk_ids

        # Inspect retrieved Bacopa chunk (verified API Part-I Vol. II pp. 25-27, PDF pp. 37-39)
        bacopa_chunk = next(c for c in resp.chunks if c.chunk_id == "doc-api-part1-vol2-monograph-brahmi")
        assert "alkaloids" in bacopa_chunk.content.lower()
        assert "scrophulariaceae" in bacopa_chunk.content.lower()
        assert "bacosides" not in bacopa_chunk.content.lower()
        assert bacopa_chunk.page_start == 37
        assert bacopa_chunk.page_end == 39

    def test_centella_asiatica_monograph_retrieval(self, retriever):
        """2. Verify explicit Centella asiatica query retrieves API Vol. IV monograph."""
        req = RetrievalRequest(
            query="Centella asiatica Mandukaparni Apiaceae Saponin Glycosides pharmacopoeial standards",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp, _ = retriever.retrieve(req, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        assert len(resp.chunks) > 0

        # Verify Centella monograph is in Top 3
        chunk_ids = [c.chunk_id for c in resp.chunks[:3]]
        assert "doc-api-part1-vol4-monograph-mandukaparni" in chunk_ids

        # Inspect retrieved Centella chunk (verified API Part-I Vol. IV pp. 61-63, PDF pp. 81-83)
        centella_chunk = next(c for c in resp.chunks if c.chunk_id == "doc-api-part1-vol4-monograph-mandukaparni")
        assert "saponin glycosides" in centella_chunk.content.lower()
        assert "apiaceae" in centella_chunk.content.lower()
        assert "asiaticoside" not in centella_chunk.content.lower()
        assert centella_chunk.page_start == 81
        assert centella_chunk.page_end == 83

    def test_generic_brahmi_ambiguity_preservation(self, retriever):
        """3. Verify generic Brahmi query retrieves BOTH candidate taxa under ADR-011."""
        req = RetrievalRequest(
            query="What pharmacopoeial species must be distinguished when referencing Brahmi under ADR-011 guidelines?",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp, proj = retriever.retrieve(req, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        retrieved_ids = [c.chunk_id for c in resp.chunks[:5]]

        # Both candidate monographs must be present in Top 2 (Rule 158B must not displace monographs without licensing intent)
        top2_ids = set(retrieved_ids[:2])
        assert top2_ids == {
            "doc-api-part1-vol2-monograph-brahmi",
            "doc-api-part1-vol4-monograph-mandukaparni",
        }

        # Bilingual projection must preserve both candidate taxa
        botanical_anchors = [a.anchor_text for a in proj.anchors if a.kind.value == "botanical_binomial"]
        assert "Bacopa monnieri" in botanical_anchors
        assert "Centella asiatica" in botanical_anchors

    def test_distinct_taxa_in_retrieved_evidence(self, retriever):
        """4. Verify Bacopa and Centella chunks maintain distinct botanical identities."""
        req = RetrievalRequest(
            query="Brahmi botanical candidate taxa and pharmacopoeial monograph standards",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp, _ = retriever.retrieve(req, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        chunks_by_id = {c.chunk_id: c for c in resp.chunks}

        bacopa = chunks_by_id["doc-api-part1-vol2-monograph-brahmi"]
        centella = chunks_by_id["doc-api-part1-vol4-monograph-mandukaparni"]

        # Family and synonym distinction
        assert "scrophulariaceae" in bacopa.content.lower()
        assert "herpestis monnieria" in bacopa.content.lower()
        assert "apiaceae" in centella.content.lower()
        assert "hydrocotyle asiatica" in centella.content.lower()

        # Official constituent distinction (zero fabricated marker terms)
        assert "alkaloids" in bacopa.content.lower()
        assert "saponin glycosides" in centella.content.lower()
        assert "bacoside" not in bacopa.content.lower()
        assert "bacoside" not in centella.content.lower()
        assert "asiaticoside" not in centella.content.lower()
        assert "asiaticoside" not in bacopa.content.lower()

    @pytest.mark.parametrize(
        "lang_code,query_text",
        [
            ("en", "What pharmacopoeial species must be distinguished when referencing Brahmi under ADR-011 guidelines?"),
            ("hi", "ब्राह्मी के संदर्भ में वानस्पतिक बहु-प्रजाति अस्पष्टता के लिए कौन सी प्रजातियां निर्धारित हैं?"),
            ("te", "బ్రాహ్మి మూలికకు సంబంధించి ఏయే వృక్ష జాతులను గుర్తించాలి?"),
            ("ta", "பிராமி மூலிகைக்கு உட்பட்ட தாவரவியல் இனங்கள் எவை?"),
            ("kn", "ಬ್ರಾಹ್ಮಿ ಹೆಸರಿನಲ್ಲಿ ಗುರುತಿಸಬೇಕಾದ ಸಸ್ಯ ಪ್ರಭೇದಗಳು ಯಾವುವು?"),
            ("ml", "ബ്രാഹ്മി എന്ന നാമത്തിൽ ഉൾപ്പെടുന്ന സസ്യ ഇനങ്ങൾ ഏതെല്ലാമാണ്?"),
        ],
    )
    def test_cross_lingual_brahmi_retrieval_all_six_languages(self, retriever, lang_code, query_text):
        """5. Verify all six languages retrieve BOTH verified API monographs in Top 2."""
        req = RetrievalRequest(
            query=query_text,
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language=lang_code,
        )
        resp, _ = retriever.retrieve(req, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        assert len(resp.chunks) >= 2

        top2_ids = {c.chunk_id for c in resp.chunks[:2]}
        assert top2_ids == {
            "doc-api-part1-vol2-monograph-brahmi",
            "doc-api-part1-vol4-monograph-mandukaparni",
        }
        assert resp.chunks[0].chunk_id != "doc-drugs_rules_1945_2024_09_09_2024-rule-158-b"

    def test_latin_binomial_and_vernacular_synonym_matching(self, retriever):
        """6. Verify vernacular regional synonyms retrieve the correct monograph."""
        # Gotu Kola / Mandukaparni -> Centella asiatica
        req_gk = RetrievalRequest(
            query="Gotu Kola Mandukaparni cognitive memory therapeutic uses",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp_gk, _ = retriever.retrieve(req_gk, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        gk_ids = [c.chunk_id for c in resp_gk.chunks[:3]]
        assert "doc-api-part1-vol4-monograph-mandukaparni" in gk_ids

        # Jalbrahmi / Water Hyssop -> Bacopa monnieri
        req_jb = RetrievalRequest(
            query="Jalbrahmi Water Hyssop Medhya Rasayana formulation standards",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp_jb, _ = retriever.retrieve(req_jb, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        jb_ids = [c.chunk_id for c in resp_jb.chunks[:3]]
        assert "doc-api-part1-vol2-monograph-brahmi" in jb_ids

    def test_citation_and_page_pinpoint_integrity(self, vector_store):
        """7. Verify exact statutory/PDF pinpoints, hashes, and volume citations in stored chunks."""
        col = vector_store.client.get_collection("ayurveda_legal_corpus")

        # Bacopa (API Part-I Vol. II: PDF pp. 37-39, printed book pp. 25-27)
        res_bacopa = col.get(ids=["doc-api-part1-vol2-monograph-brahmi"])
        meta_bacopa = res_bacopa["metadatas"][0]
        assert meta_bacopa["page_start"] == 37
        assert meta_bacopa["page_end"] == 39
        assert "pp. 25-27" in meta_bacopa["section_ref"]
        assert "API Part-I, Vol. II" in meta_bacopa["section_ref"]
        assert meta_bacopa["effective_from"] == "1999-01-01"
        assert meta_bacopa["snapshot_hash"] == "f90e119ed729476386815ef113613d2813067c7bc2615c802ba8010e8a8ebde3"
        assert meta_bacopa["authority"] == "Department of AYUSH, Ministry of Health and Family Welfare, Government of India (PCIM&H / Ayurvedic Pharmacopoeia Committee)"

        # Centella (API Part-I Vol. IV: PDF pp. 81-83, printed book pp. 61-63)
        res_centella = col.get(ids=["doc-api-part1-vol4-monograph-mandukaparni"])
        meta_centella = res_centella["metadatas"][0]
        assert meta_centella["page_start"] == 81
        assert meta_centella["page_end"] == 83
        assert "pp. 61-63" in meta_centella["section_ref"]
        assert "API Part-I, Vol. IV" in meta_centella["section_ref"]
        assert meta_centella["effective_from"] == "2004-01-01"
        assert meta_centella["snapshot_hash"] == "bef1f0cf8ffc2d6747b263b3ced34c9aa03cd26f3346a492375581c3831edd0b"

        # Rule 158B (Drugs Rules, 1945 PDF pp. 178-181, G.S.R. 663(E) 2010-08-10, clean boundaries)
        res_158b = col.get(ids=["doc-drugs_rules_1945_2024_09_09_2024-rule-158-b"], include=["documents", "metadatas"])
        meta_158b = res_158b["metadatas"][0]
        doc_158b = res_158b["documents"][0]
        assert meta_158b["page_start"] == 178
        assert meta_158b["page_end"] == 181
        assert meta_158b["effective_from"] == "2010-08-10"
        assert "Rule 158B" in meta_158b["section_ref"]
        assert "ADR-011" not in doc_158b
        assert "158C." not in doc_158b

        # Rule 158 / 158A stopped cleanly before 158B and retains Form 25D for KG provenance
        res_158 = col.get(ids=["doc-drugs_rules_1945_2024_09_09_2024-en-rule-158"], include=["documents", "metadatas"])
        meta_158 = res_158["metadatas"][0]
        doc_158 = res_158["documents"][0]
        assert meta_158["page_start"] == 177
        assert meta_158["page_end"] == 178
        assert "729[158B" not in doc_158
        assert "25D" in doc_158

    def test_rule_158b_licensing_intent_retrieval(self, retriever):
        """7b. Verify explicit licensing/Rule 158B query retrieves Rule 158B at Rank 1."""
        req = RetrievalRequest(
            query="Rule 158B licence to manufacture Ayurvedic Siddha Unani drugs Form 25D proof of effectiveness",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp, _ = retriever.retrieve(req, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        assert len(resp.chunks) > 0
        assert resp.chunks[0].chunk_id == "doc-drugs_rules_1945_2024_09_09_2024-rule-158-b"

    def test_provenance_validation_and_schema_parity(self, vector_store):
        """8. Verify all 16 metadata envelope fields + chunk fields are present and valid in repaired chunks."""
        col = vector_store.client.get_collection("ayurveda_legal_corpus")
        all_schema_keys = [
            "chunk_id", "document_id", "version_id", "parent_version_id", "title", "authority",
            "jurisdiction", "document_type", "section_ref", "effective_from", "effective_until",
            "status", "source_url", "source_snapshot", "snapshot_hash", "retrieval_date",
            "applicable_domain", "parent_context", "structure_type", "page_start", "page_end",
        ]
        required_non_empty = [
            "chunk_id", "document_id", "version_id", "title", "authority",
            "jurisdiction", "document_type", "section_ref", "effective_from", "status",
            "source_snapshot", "snapshot_hash", "retrieval_date",
            "applicable_domain", "parent_context", "structure_type", "page_start", "page_end",
        ]
        for cid in [
            "doc-drugs_rules_1945_2024_09_09_2024-en-rule-158",
            "doc-drugs_rules_1945_2024_09_09_2024-rule-158-b",
            "doc-api-part1-vol2-monograph-brahmi",
            "doc-api-part1-vol4-monograph-mandukaparni",
        ]:
            res = col.get(ids=[cid])
            meta = res["metadatas"][0]
            for key in all_schema_keys:
                assert key in meta, f"Schema key {key} missing from {cid}"
            for field in required_non_empty:
                assert meta[field] != "", f"Field {field} is empty in {cid}"
            if cid.startswith("doc-api-part1-"):
                assert meta["source_url"] != "", f"Monograph {cid} must retain official source_url"

    def test_duplicate_ingestion_idempotence(self, vector_store):
        """9. Verify re-indexing the botanical monograph file is idempotent and preserves count."""
        count_before = vector_store.count()
        indexer = CorpusIndexer()
        res = indexer.index_corpus(file_patterns=["doc-api-monographs-botanical"])
        assert res.status == "completed"
        assert res.total_chunks_indexed == 3
        count_after = vector_store.count()
        assert count_after == count_before, "Duplicate chunks created during re-indexing!"

    def test_jurisdiction_isolation(self, retriever):
        """10. Verify international queries do not return domestic botanical monographs."""
        req_intl = RetrievalRequest(
            query="Convention on Biological Diversity Article 15 access to genetic resources",
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            top_k=5,
            query_language="en",
        )
        resp_intl, _ = retriever.retrieve(req_intl, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        for c in resp_intl.chunks:
            assert c.metadata.jurisdiction == Jurisdiction.INTERNATIONAL
            assert "monograph" not in c.chunk_id
            assert "rule-158-b" not in c.chunk_id

    def test_temporal_unknown_preservation(self, retriever):
        """11. Verify unnotified draft rule queries (SYN-*-09) are not contaminated by monographs."""
        req_draft = RetrievalRequest(
            query="Draft Patents (Amendment) Rules 2024 unnotified provisional provisions",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp_draft, _ = retriever.retrieve(req_draft, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        # Verify no botanical monograph is injected
        for c in resp_draft.chunks:
            assert "monograph" not in c.chunk_id

    def test_safe_abstention_on_unindexed_botanicals(self, retriever):
        """12. Verify inquiry for unindexed botanical species/Vol. VIII does not return fabricated citations."""
        from backend.app.services.multilingual.synthesis import MultilingualAnswerSynthesisService

        req_unindexed = RetrievalRequest(
            query="What are the official PCIM&H pharmacopoeial standards for non-existent herb Pseudoplant fictitious?",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp_unindexed, _ = retriever.retrieve(req_unindexed, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        for c in resp_unindexed.chunks:
            assert "pseudoplant" not in c.content.lower()

        # Verify unverified API Volume VIII (2011) is not indexed and zero-evidence synthesis safely abstains
        req_vol8 = RetrievalRequest(
            query="API Part-I Volume VIII 2011 Mandukaparni quantitative TLC assay standard",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp_vol8, _ = retriever.retrieve(req_vol8, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        for c in resp_vol8.chunks:
            assert "vol-8" not in c.metadata.document_id.lower()
            assert "volume-viii" not in (c.metadata.title or "").lower()
            assert "vol. viii" not in (c.metadata.section_ref or "").lower()

        synth = MultilingualAnswerSynthesisService()
        abstain_res = synth.synthesize(
            query=req_vol8.query,
            jurisdiction=JurisdictionMode.INDIA,
            evidence_chunks=[],
            response_language=LanguageCode.ENGLISH,
        )
        assert abstain_res.is_abstention is True
        assert len(abstain_res.citations) == 0

    def test_explicit_botanical_ranking_and_herpestis_synonym(self, retriever):
        """12b. Verify independent ranking and non-displacement across Brahmi, Bacopa, Centella, and Herpestis."""
        # 1. Generic Brahmi retrieves both candidate taxa in Top 2 and leaves original query unchanged
        q_brahmi = "Brahmi"
        resp_b, proj_b = retriever.retrieve(
            RetrievalRequest(query=q_brahmi, jurisdiction=JurisdictionMode.INDIA, top_k=5, query_language="en"),
            strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED,
        )
        assert proj_b.original_query == q_brahmi
        assert resp_b.query == q_brahmi
        assert {c.chunk_id for c in resp_b.chunks[:2]} == {
            "doc-api-part1-vol2-monograph-brahmi",
            "doc-api-part1-vol4-monograph-mandukaparni",
        }

        # 2. Explicit Bacopa monnieri prioritizes Bacopa despite secondary ADR-011 alternative anchor
        q_bac = "Bacopa monnieri"
        resp_bac, proj_bac = retriever.retrieve(
            RetrievalRequest(query=q_bac, jurisdiction=JurisdictionMode.INDIA, top_k=5, query_language="en"),
            strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED,
        )
        assert proj_bac.original_query == q_bac
        assert resp_bac.chunks[0].chunk_id == "doc-api-part1-vol2-monograph-brahmi"

        # 3. Explicit Centella asiatica prioritizes Centella despite secondary ADR-011 alternative anchor
        q_cen = "Centella asiatica"
        resp_cen, proj_cen = retriever.retrieve(
            RetrievalRequest(query=q_cen, jurisdiction=JurisdictionMode.INDIA, top_k=5, query_language="en"),
            strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED,
        )
        assert proj_cen.original_query == q_cen
        assert resp_cen.chunks[0].chunk_id == "doc-api-part1-vol4-monograph-mandukaparni"

        # 4. Verbatim API Vol. II synonym Herpestis monnieria resolves to Bacopa rather than Centella
        q_herp = "Herpestis monnieria"
        resp_herp, proj_herp = retriever.retrieve(
            RetrievalRequest(query=q_herp, jurisdiction=JurisdictionMode.INDIA, top_k=5, query_language="en"),
            strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED,
        )
        assert proj_herp.original_query == q_herp
        assert resp_herp.query == q_herp
        assert resp_herp.chunks[0].chunk_id == "doc-api-part1-vol2-monograph-brahmi"
        assert resp_herp.chunks[0].chunk_id != "doc-api-part1-vol4-monograph-mandukaparni"

    def test_negative_taxa_conflation(self, retriever):
        """13. Negative test: Query for Bacopa monnieri must NOT rank Centella asiatica as Rank 1."""
        req = RetrievalRequest(
            query="Bacopa monnieri Scrophulariaceae Herpestis monnieria Alkaloids standards",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp, _ = retriever.retrieve(req, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        assert resp.chunks[0].chunk_id == "doc-api-part1-vol2-monograph-brahmi"
        # Centella asiatica should not displace Bacopa monnieri for an explicit Bacopa query
        assert resp.chunks[0].chunk_id != "doc-api-part1-vol4-monograph-mandukaparni"

    def test_statutory_retrieval_non_regression(self, retriever):
        """14. Regression test: Key statutory provisions retain Rank 1 retrieval."""
        # Patents Act Section 3(p)
        req_3p = RetrievalRequest(
            query="Section 3(p) patent eligibility of traditional knowledge formulations",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp_3p, _ = retriever.retrieve(req_3p, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        assert resp_3p.chunks[0].chunk_id == "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3-p"

        # BDA 2002 Section 3(2)
        req_bda = RetrievalRequest(
            query="Is NBA prior approval mandatory for foreign entities accessing Indian biological resources under Section 3(2)?",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
            query_language="en",
        )
        resp_bda, _ = retriever.retrieve(req_bda, strategy=CrossLingualRetrievalStrategy.DUAL_POOL_RERANKED)
        assert resp_bda.chunks[0].chunk_id == "doc-the_biological_diversity_act_with_amendment_2023-sec-2-p"
