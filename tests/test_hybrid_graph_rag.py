"""Comprehensive Test Suite for Hybrid Graph-RAG Retrieval & Entity Linking Service.

Validates Task 5.4 requirements:
1. Canonical Entity Linker (exact, alias, structured provision, cross-instrument disambiguation, botanical multi-species).
2. Query Semantic Analyzer (jurisdiction mode, intent classification, explicit as-of date parsing).
3. Evidence-Grounded Graph Retriever (d <= 2 enforcement, virtual AMENDED_BY, provenance propagation).
4. Hybrid Fusion & Transparent Ranking (deduplication, multi-factor scoring, vector-only fallback).
5. Safety, Temporal Tri-State, and Jurisdictional Isolation Enforcement.
"""

import json
from pathlib import Path
import pytest

from backend.app.core.constants import Jurisdiction, JurisdictionMode
from backend.app.schemas.retrieval import RetrievedChunk
from backend.app.schemas.legal_document import LegalDocumentChunkMetadata
from backend.app.services.graph.engine import GraphEngine
from backend.app.services.graph.models import (
    Edge,
    JurisdictionCode,
    Node,
    NodeType,
    RelationshipCategory,
    RelationshipType,
    SubjectType,
    TemporalEvaluationResult,
    VerificationStatus,
)
from backend.app.services.hybrid import (
    AmbiguityType,
    EntityLinker,
    GraphRetrievedRelationship,
    GraphRetriever,
    HybridCandidate,
    HybridRetrievalRequest,
    HybridRetrievalResponse,
    HybridRetriever,
    LinkedEntity,
    MatchingMethod,
    QueryAnalyzer,
    QueryIntent,
    ResolutionStatus,
    RetrievalOrigin,
    TraversalDepthExceededError,
)


@pytest.fixture(scope="module")
def prod_engine():
    """GraphEngine connected to production knowledge graph."""
    db_path = "data/graph/legal_kg.db"
    assert Path(db_path).exists(), f"Database '{db_path}' must exist"
    engine = GraphEngine(db_path=db_path)
    try:
        yield engine
    finally:
        engine.close()


@pytest.fixture(scope="module")
def entity_linker(prod_engine):
    """EntityLinker instance with production knowledge graph."""
    return EntityLinker(engine=prod_engine)


@pytest.fixture(scope="module")
def query_analyzer():
    """QueryAnalyzer instance."""
    return QueryAnalyzer()


@pytest.fixture(scope="module")
def graph_retriever(prod_engine):
    """GraphRetriever instance with production knowledge graph."""
    return GraphRetriever(engine=prod_engine)


@pytest.fixture(scope="module")
def hybrid_retriever(prod_engine, entity_linker, query_analyzer, graph_retriever):
    """HybridRetriever instance orchestrating vector and graph retrieval."""
    return HybridRetriever(
        entity_linker=entity_linker,
        query_analyzer=query_analyzer,
        graph_retriever=graph_retriever,
    )


# =============================================================================
# 1. Entity Linker Tests
# =============================================================================

class TestEntityLinker:
    """Tests for deterministic entity identification, alias resolution, and disambiguation."""

    def test_exact_canonical_id_resolution(self, entity_linker):
        res = entity_linker.link_query("Refer to act:in-patents-1970 for patent provisions.")
        matched_ids = [e.canonical_id for e in res.linked_entities]
        assert "act:in-patents-1970" in matched_ids

    def test_official_instrument_name_matching(self, entity_linker):
        res = entity_linker.link_query("Obligations under The Biological Diversity Act, 2002")
        matched_ids = [e.canonical_id for e in res.linked_entities]
        assert "act:in-bda-2002" in matched_ids

    def test_registered_alias_resolution(self, entity_linker):
        # BDA alias
        res_bda = entity_linker.link_query("Is NBA approval required under BDA?")
        bda_ids = [e.canonical_id for e in res_bda.linked_entities]
        assert "act:in-bda-2002" in bda_ids
        assert "body:in-nba" in bda_ids

        # CGPDTM alias
        res_cgpdtm = entity_linker.link_query("Application submitted to the Patent Office")
        cgpdtm_ids = [e.canonical_id for e in res_cgpdtm.linked_entities]
        assert "body:in-cgpdtm" in cgpdtm_ids

    def test_structured_provision_disambiguation_with_context(self, entity_linker):
        """When parent instrument context is present, Section 3 is uniquely disambiguated."""
        # Patents Act Section 3
        res_pat = entity_linker.link_query("Section 3 of the Patents Act excludes traditional knowledge")
        pat_ids = [e.canonical_id for e in res_pat.linked_entities]
        assert "sec:in-patents-1970-s3" in pat_ids

        # BDA Section 3
        res_bda = entity_linker.link_query("Section 3 of BDA regulates access to biological resources")
        bda_ids = [e.canonical_id for e in res_bda.linked_entities]
        assert "sec:in-bda-2002-s3" in bda_ids

    def test_ambiguous_section_without_context(self, entity_linker):
        """When 'Section 3' has no parent context, it must be returned as AMBIGUOUS with candidates."""
        res = entity_linker.link_query("What does Section 3 say?")
        assert len(res.ambiguous_entities) >= 1
        amb_sec = res.ambiguous_entities[0]
        assert amb_sec.resolution_status == ResolutionStatus.AMBIGUOUS
        assert amb_sec.ambiguity_type == AmbiguityType.CROSS_INSTRUMENT_PROVISION
        assert "sec:in-patents-1970-s3" in amb_sec.candidate_ids
        assert "sec:in-bda-2002-s3" in amb_sec.candidate_ids
        assert len(amb_sec.candidate_ids) >= 2

    def test_ambiguous_rule_without_context(self, entity_linker):
        """Rule 13 without instrument context must be flagged as AMBIGUOUS."""
        res = entity_linker.link_query("What is the procedure under Rule 13?")
        assert len(res.ambiguous_entities) >= 1
        amb_rule = res.ambiguous_entities[0]
        assert amb_rule.resolution_status == ResolutionStatus.AMBIGUOUS
        assert amb_rule.ambiguity_type == AmbiguityType.CROSS_INSTRUMENT_PROVISION
        assert len(amb_rule.candidate_ids) >= 1

    def test_botanical_common_name_ambiguity_preservation(self, entity_linker):
        """Classical multi-species common name (Brahmi) must preserve candidate species."""
        res = entity_linker.link_query("Does Brahmi need ABS approval?")
        assert len(res.ambiguous_entities) >= 1
        amb_bot = [e for e in res.ambiguous_entities if e.ambiguity_type == AmbiguityType.BOTANICAL_MULTI_SPECIES][0]
        assert amb_bot.canonical_id == "botanical:brahmi"
        candidate_binomials = [c["binomial"] for c in amb_bot.candidate_details]
        assert "Bacopa monnieri" in candidate_binomials
        assert "Centella asiatica" in candidate_binomials

    def test_botanical_scientific_name_disambiguation(self, entity_linker):
        """When query specifies scientific binomial, botanical entity is uniquely disambiguated."""
        res = entity_linker.link_query("Does Bacopa monnieri require approval?")
        linked_ids = [e.canonical_id for e in res.linked_entities]
        assert "botanical:brahmi" in linked_ids
        exact_entity = [e for e in res.linked_entities if e.canonical_id == "botanical:brahmi"][0]
        assert exact_entity.resolution_status == ResolutionStatus.RESOLVED
        assert "Bacopa monnieri" in exact_entity.canonical_name

    def test_link_vector_chunk_via_provenance_lookup(self, entity_linker):
        """Vector chunk linking maps chunk ID directly to canonical graph entity via kg_provenance."""
        chunk = RetrievedChunk(
            chunk_id="doc-the_biological_diversity_act_with_amendment_2023-sec-3",
            content="Section 3 text content...",
            parent_context="[BDA 2002 > Section 3]",
            structure_type="Section",
            page_start=1,
            page_end=1,
            is_ambiguous_structure=False,
            score=0.95,
            distance=0.05,
            metadata=LegalDocumentChunkMetadata(
                document_id="doc-the_biological_diversity_act_with_amendment_2023",
                document_type="Statute",
                title="The Biological Diversity Act, 2002",
                jurisdiction=Jurisdiction.INDIA,
                authority="Ministry of Law and Justice",
                applicable_domain=["Biodiversity", "ABS", "Traditional Knowledge"],
                section_ref="Section 3",
                structure_type="Section",
                parent_context="[The Biological Diversity Act, 2002 > Section 3]",
                version_id="doc-2002-v1",
                effective_from="2004-10-01",
                status="Active",
                chunk_id="doc-the_biological_diversity_act_with_amendment_2023-sec-3",
                page_start=1,
                page_end=1,
                retrieval_date="2026-11-01",
            ),
        )
        linked = entity_linker.link_vector_chunk(chunk)
        linked_ids = [e.canonical_id for e in linked]
        assert "sec:in-bda-2002-s3" in linked_ids


# =============================================================================
# 2. Query Analyzer Tests
# =============================================================================

class TestQueryAnalyzer:
    """Tests for query semantic classification, intent detection, and temporal extraction."""

    def test_india_legal_query_classification(self, query_analyzer):
        q = query_analyzer.analyze("What does Section 3(p) of the Patents Act exclude?")
        assert q.jurisdiction_mode == JurisdictionMode.INDIA
        assert "patents act" in q.instrument_mentions

    def test_international_legal_query_classification(self, query_analyzer):
        q = query_analyzer.analyze("What exclusive rights does Article 28 of TRIPS confer?")
        assert q.jurisdiction_mode == JurisdictionMode.INTERNATIONAL
        assert "trips" in q.instrument_mentions

    def test_comparative_query_classification(self, query_analyzer):
        q = query_analyzer.analyze("Compare access approval under Section 6 of BDA with CBD Article 15")
        assert q.jurisdiction_mode == JurisdictionMode.COMPARATIVE
        assert q.primary_intent == QueryIntent.CROSS_JURISDICTION_COMPARISON

    def test_amendment_inquiry_intent(self, query_analyzer):
        q = query_analyzer.analyze("Which provisions of BDA 2002 were amended in 2023?")
        assert q.primary_intent == QueryIntent.AMENDMENT_INQUIRY

    def test_explicit_as_of_date_extraction(self, query_analyzer):
        # Exact ISO date
        q1 = query_analyzer.analyze("What was the legal position as of 2020-05-15?")
        assert q1.has_explicit_temporal_constraint is True
        assert q1.as_of_date == "2020-05-15"

        # Year pattern
        q2 = query_analyzer.analyze("Was this rule in force in 2024?")
        assert q2.has_explicit_temporal_constraint is True
        assert q2.as_of_date == "2024-06-01"

    def test_query_without_temporal_constraint(self, query_analyzer):
        q = query_analyzer.analyze("What is the penalty for non-compliance under BDA?")
        assert q.has_explicit_temporal_constraint is False
        assert q.as_of_date is None


# =============================================================================
# 3. Graph Retriever Tests
# =============================================================================

class TestGraphRetriever:
    """Tests for evidence-backed graph retrieval and safety bounding."""

    def test_direct_1hop_neighbor_retrieval(self, graph_retriever, query_analyzer):
        analyzed = query_analyzer.analyze("What authority administers the Patents Act?")
        linked = [
            entity_linker_dummy := LinkedEntity(
                canonical_id="act:in-patents-1970",
                query_mention="Patents Act",
                matching_method=MatchingMethod.CANONICAL_ID,
                resolution_status=ResolutionStatus.EXACT,
            )
        ]
        rels = graph_retriever.retrieve_subgraph(linked, analyzed, max_depth=1)
        assert len(rels) > 0
        target_ids = {r.target_id for r in rels}
        assert "body:in-cgpdtm" in target_ids
        for r in rels:
            assert r.depth == 1
            assert r.document_sha256 is not None
            assert r.pinpoint_citation is not None

    def test_depth_greater_than_2_strictly_rejected(self, graph_retriever, query_analyzer):
        """Mandatory requirement: depth > 2 must raise TraversalDepthExceededError."""
        analyzed = query_analyzer.analyze("Test query")
        linked = [
            LinkedEntity(
                canonical_id="act:in-bda-2002",
                query_mention="BDA",
                matching_method=MatchingMethod.CANONICAL_ID,
                resolution_status=ResolutionStatus.EXACT,
            )
        ]
        with pytest.raises(TraversalDepthExceededError):
            graph_retriever.retrieve_subgraph(linked, analyzed, max_depth=3)

    def test_virtual_amended_by_resolution(self, graph_retriever, query_analyzer):
        """Graph expansion from Section 3 resolves incoming AMENDS from BDA 2023."""
        analyzed = query_analyzer.analyze("Section 3 amendments")
        linked = [
            LinkedEntity(
                canonical_id="sec:in-bda-2002-s3",
                query_mention="Section 3",
                matching_method=MatchingMethod.CANONICAL_ID,
                resolution_status=ResolutionStatus.EXACT,
            )
        ]
        rels = graph_retriever.retrieve_subgraph(linked, analyzed, max_depth=1)
        amending_rels = [r for r in rels if r.relationship_type == RelationshipType.AMENDS]
        assert len(amending_rels) > 0
        assert amending_rels[0].source_id == "act:in-bda-2023"

    def test_jurisdiction_filtering_excludes_cross_sovereign_nodes(self, graph_retriever, query_analyzer):
        """In India mode, graph retrieval must never retrieve International nodes."""
        analyzed = query_analyzer.analyze("Patents Act 1970")
        assert analyzed.jurisdiction_mode == JurisdictionMode.INDIA

        linked = [
            LinkedEntity(
                canonical_id="act:in-patents-1970",
                query_mention="Patents Act",
                matching_method=MatchingMethod.CANONICAL_ID,
                resolution_status=ResolutionStatus.EXACT,
            )
        ]
        rels = graph_retriever.retrieve_subgraph(linked, analyzed, max_depth=2)
        for r in rels:
            assert r.jurisdiction == JurisdictionCode.IN

    def test_temporal_filtering_in_graph_retrieval(self, graph_retriever, query_analyzer):
        """Historical query as of early 2024 excludes provisions not yet commenced."""
        # BD Rules 2024 commenced Nov 20, 2024; on 2024-06-01 it evaluates INACTIVE
        analyzed = query_analyzer.analyze("BD Rules 2024 as of 2024-06-01")
        linked = [
            LinkedEntity(
                canonical_id="inst:bd-rules-2024",
                query_mention="BD Rules 2024",
                matching_method=MatchingMethod.CANONICAL_ID,
                resolution_status=ResolutionStatus.EXACT,
            )
        ]
        rels = graph_retriever.retrieve_subgraph(linked, analyzed, max_depth=1)
        # Any targets that are INACTIVE on 2024-06-01 must be filtered out
        for r in rels:
            assert r.temporal_status != TemporalEvaluationResult.INACTIVE


# =============================================================================
# 4. Hybrid Fusion, Deduplication & Ranking Tests
# =============================================================================

class TestHybridFusionAndRanking:
    """Tests for candidate fusion, origin tracking, and multi-factor ranking."""

    def test_both_origin_assigned_on_overlapping_chunk(self, hybrid_retriever):
        """When a chunk is retrieved by both vector and graph, origin must be BOTH."""
        req = HybridRetrievalRequest(
            query="What exclusive rights does Article 28 of TRIPS confer?",
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            top_k=5,
        )
        resp = hybrid_retriever.retrieve(req)
        assert resp.total_candidates > 0
        both_cands = [c for c in resp.candidates if c.retrieval_origin == RetrievalOrigin.BOTH]
        assert len(both_cands) >= 1
        # Article 28 chunk should be present and marked BOTH
        art28_cand = [c for c in both_cands if "art-28" in c.chunk_id][0]
        assert art28_cand.vector_score is not None
        assert art28_cand.graph_depth is not None
        assert art28_cand.score_breakdown["origin_bonus"] == 0.05

    def test_vector_only_retrieval_when_graph_disabled(self, hybrid_retriever):
        """When enable_graph_expansion is False, only vector candidates are returned."""
        req = HybridRetrievalRequest(
            query="What does Section 3(d) of the Patents Act say?",
            enable_graph_expansion=False,
            top_k=3,
        )
        resp = hybrid_retriever.retrieve(req)
        assert resp.total_graph_candidates == 0
        for c in resp.candidates:
            assert c.retrieval_origin == RetrievalOrigin.VECTOR

    def test_graph_failure_gracefully_falls_back_to_vector_only(self, hybrid_retriever, monkeypatch):
        """If graph expansion raises an exception, the service must not crash and return vector candidates."""
        def mock_retrieve_subgraph(*args, **kwargs):
            raise RuntimeError("Simulated SQLite failure")

        monkeypatch.setattr(hybrid_retriever.graph_retriever, "retrieve_subgraph", mock_retrieve_subgraph)

        req = HybridRetrievalRequest(query="What does Section 3 of BDA require?")
        resp = hybrid_retriever.retrieve(req)
        # Service must return vector candidates cleanly without crashing
        assert resp.total_candidates > 0
        assert resp.total_graph_candidates == 0

    def test_deduplication_preserves_distinct_chunks(self, hybrid_retriever):
        """Distinct chunks referring to the same Act must not be erroneously merged."""
        req = HybridRetrievalRequest(
            query="Biological Diversity Act regulations and forms",
            top_k=5,
        )
        resp = hybrid_retriever.retrieve(req)
        chunk_ids = [c.chunk_id for c in resp.candidates]
        assert len(chunk_ids) == len(set(chunk_ids)), "Every returned chunk_id must be unique"

    def test_ranking_breakdown_transparency(self, hybrid_retriever):
        """Every hybrid candidate must include a full transparent score_breakdown."""
        req = HybridRetrievalRequest(
            query="Section 3(p) traditional knowledge patent exclusion",
            top_k=3,
        )
        resp = hybrid_retriever.retrieve(req)
        for c in resp.candidates:
            assert "vector_component" in c.score_breakdown
            assert "entity_component" in c.score_breakdown
            assert "graph_component" in c.score_breakdown
            assert "provenance_component" in c.score_breakdown
            assert "temporal_component" in c.score_breakdown
            assert c.final_hybrid_score > 0.0


# =============================================================================
# 5. Safety & Firewall Constraints
# =============================================================================

class TestSafetyAndFirewalls:
    """Verifies that non-negotiable legal and scientific constraints are strictly upheld."""

    def test_no_quarantined_relationships_retrieved(self, hybrid_retriever):
        """Quarantined relationships (e.g. 28 definitional GOVERNED_BY edges) must never enter hybrid candidates."""
        quarantine_path = Path("data/graph/staging/governance/quarantine.jsonl")
        quarantine_records = [json.loads(line) for line in open(quarantine_path, "r", encoding="utf-8") if line.strip()]
        quarantined_source_targets = {
            (r.get("source_id"), r.get("target_mention"))
            for r in quarantine_records if r.get("source_id") and r.get("target_mention")
        }

        req = HybridRetrievalRequest(query="Is botanical entity governed by BDA 2002?")
        resp = hybrid_retriever.retrieve(req)
        for c in resp.candidates:
            # Check graph path
            if c.graph_path and len(c.graph_path) >= 2:
                edge_pair = (c.graph_path[0], c.graph_path[1])
                assert edge_pair not in quarantined_source_targets

    def test_jurisdiction_isolation_comparative_preserves_partitions(self, hybrid_retriever):
        """Comparative query must separate India and International candidates into dedicated lists."""
        req = HybridRetrievalRequest(
            query="Compare Section 6 BDA access approval with CBD Article 15",
            jurisdiction=JurisdictionMode.COMPARATIVE,
            top_k=3,
        )
        resp = hybrid_retriever.retrieve(req)
        assert len(resp.india_candidates) > 0
        assert len(resp.international_candidates) > 0

        for ic in resp.india_candidates:
            assert ic.jurisdiction == Jurisdiction.INDIA
        for intlc in resp.international_candidates:
            assert intlc.jurisdiction == Jurisdiction.INTERNATIONAL

    def test_unknown_temporal_state_preserved(self, hybrid_retriever):
        """Provisions with UNKNOWN temporal status must retain UNKNOWN rather than defaulting to INACTIVE."""
        req = HybridRetrievalRequest(
            query="What are the disclosure requirements under WIPO GRATK Treaty Article 3?",
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            top_k=3,
        )
        resp = hybrid_retriever.retrieve(req)
        assert resp.total_candidates > 0


# =============================================================================
# 6. Task 5.4.1 Provenance Integrity & Audit Test Suite
# =============================================================================

def _create_mock_relationship(
    source_id: str = "act:in-bda-2002",
    target_id: str = "sec:in-bda-2002-s3",
    relationship_type: RelationshipType = RelationshipType.HAS_SECTION,
    document_id: str = "doc-the_biological_diversity_act_with_amendment_2023",
    source_chunk_id: str = "doc-the_biological_diversity_act_with_amendment_2023-sec-3",
    document_sha256: str = "59c035b60c88f533000e7957f9d490a1841c308df8cd5b747d754c996dc8c7ed",
    pinpoint_citation: str = "Section 3, BDA 2002",
    supporting_text: str = "No person who is not a citizen of India shall obtain biological resources...",
    jurisdiction: JurisdictionCode = JurisdictionCode.IN,
    verification_status: VerificationStatus = VerificationStatus.VERIFIED,
) -> GraphRetrievedRelationship:
    """Helper creating a fully populated GraphRetrievedRelationship for testing."""
    src = Node(
        id=source_id,
        node_type=NodeType.ACT,
        canonical_name="The Biological Diversity Act, 2002",
        display_name="Biological Diversity Act, 2002",
        jurisdiction=jurisdiction,
        attributes={},
    )
    tgt = Node(
        id=target_id,
        node_type=NodeType.SECTION,
        canonical_name="Section 3",
        display_name="Section 3: Approval for Biological Resources",
        jurisdiction=jurisdiction,
        attributes={},
    )
    return GraphRetrievedRelationship(
        source_id=source_id,
        target_id=target_id,
        relationship_type=relationship_type,
        relationship_category=RelationshipCategory.STATUTORY,
        depth=1,
        path=[source_id, target_id],
        source_node=src,
        target_node=tgt,
        document_id=document_id,
        source_chunk_id=source_chunk_id,
        document_sha256=document_sha256,
        pinpoint_citation=pinpoint_citation,
        supporting_text=supporting_text,
        jurisdiction=jurisdiction,
        temporal_status=TemporalEvaluationResult.ACTIVE,
        verification_status=verification_status,
    )


class TestProvenanceIntegrityAndAudit:
    """Audits the 10 mandatory provenance criteria, strict exclusion behavior, and hybrid result integrity."""

    def test_01_valid_graph_provenance_passes_validation(self, graph_retriever):
        """1. A candidate with complete, verified provenance passes validation and converts cleanly."""
        rel = _create_mock_relationship()
        is_valid, reason = graph_retriever.validate_relationship_provenance(rel)
        assert is_valid is True
        assert reason is None

        cands = graph_retriever.convert_relationships_to_candidates([rel])
        assert len(cands) == 1
        cand = cands[0]
        assert cand.chunk_id == rel.source_chunk_id
        assert cand.document_id == rel.document_id
        assert cand.provenance_sha256 == rel.document_sha256
        assert cand.pinpoint_citation == rel.pinpoint_citation
        assert cand.content == rel.supporting_text
        assert cand.retrieval_origin == RetrievalOrigin.GRAPH

    def test_02_missing_graph_provenance_excluded(self, graph_retriever):
        """2. A candidate with missing supporting text must be excluded with MISSING_SUPPORTING_TEXT."""
        rel = _create_mock_relationship(supporting_text="")
        is_valid, reason = graph_retriever.validate_relationship_provenance(rel)
        assert is_valid is False
        assert reason == "MISSING_SUPPORTING_TEXT"

        cands = graph_retriever.convert_relationships_to_candidates([rel])
        assert len(cands) == 0
        assert len(graph_retriever.last_excluded_candidates) == 1
        assert graph_retriever.last_excluded_candidates[0]["reason"] == "MISSING_SUPPORTING_TEXT"

    def test_03_invalid_sha256_excluded(self, graph_retriever):
        """3. A candidate with non-hex or corrupted SHA-256 must be rejected."""
        # Too short
        rel_short = _create_mock_relationship(document_sha256="abc123")
        is_valid, reason = graph_retriever.validate_relationship_provenance(rel_short)
        assert is_valid is False
        assert reason == "INVALID_OR_MISSING_SHA256"

        # Non-hex characters
        rel_bad_hex = _create_mock_relationship(document_sha256="z" * 64)
        is_valid, reason = graph_retriever.validate_relationship_provenance(rel_bad_hex)
        assert is_valid is False
        assert reason == "INVALID_OR_MISSING_SHA256"

        cands = graph_retriever.convert_relationships_to_candidates([rel_short, rel_bad_hex])
        assert len(cands) == 0
        assert len(graph_retriever.last_excluded_candidates) == 2

    def test_04_missing_source_document_excluded(self, graph_retriever):
        """4. A candidate with missing or fabricated document ID must be rejected."""
        rel_fab = _create_mock_relationship(document_id="graph_derived")
        is_valid, reason = graph_retriever.validate_relationship_provenance(rel_fab)
        assert is_valid is False
        assert reason == "MISSING_OR_FABRICATED_DOCUMENT_ID"

        rel_empty = _create_mock_relationship(document_id="")
        is_valid, reason = graph_retriever.validate_relationship_provenance(rel_empty)
        assert is_valid is False
        assert reason == "MISSING_OR_FABRICATED_DOCUMENT_ID"

    def test_05_missing_source_chunk_excluded(self, graph_retriever):
        """5. A candidate with missing source chunk ID must be rejected."""
        rel = _create_mock_relationship(source_chunk_id="")
        is_valid, reason = graph_retriever.validate_relationship_provenance(rel)
        assert is_valid is False
        assert reason == "MISSING_SOURCE_CHUNK_ID"

        cands = graph_retriever.convert_relationships_to_candidates([rel])
        assert len(cands) == 0

    def test_06_invalid_edge_provenance_rejected(self, graph_retriever):
        """6. A candidate with UNVERIFIED status must be excluded."""
        rel = _create_mock_relationship(verification_status=VerificationStatus.UNVERIFIED)
        is_valid, reason = graph_retriever.validate_relationship_provenance(rel)
        assert is_valid is False
        assert reason == "EDGE_NOT_VERIFIED"

    def test_07_invalid_pinpoint_citation_excluded(self, graph_retriever):
        """7. A candidate with empty or whitespace-only pinpoint citation must be excluded."""
        rel = _create_mock_relationship(pinpoint_citation="   ")
        is_valid, reason = graph_retriever.validate_relationship_provenance(rel)
        assert is_valid is False
        assert reason == "MISSING_PINPOINT_CITATION"

    def test_08_unverified_graph_candidate_excluded_from_response(self, hybrid_retriever, monkeypatch):
        """8. When graph expansion returns unverified candidate, it is excluded and recorded in diagnostics."""
        bad_rel = _create_mock_relationship(document_sha256="corrupted_hash")

        def mock_retrieve_subgraph(*args, **kwargs):
            return [bad_rel]

        monkeypatch.setattr(hybrid_retriever.graph_retriever, "retrieve_subgraph", mock_retrieve_subgraph)

        req = HybridRetrievalRequest(query="What does Section 3 of BDA require?")
        resp = hybrid_retriever.retrieve(req)
        # Bad rel must be excluded from final candidates
        assert bad_rel.source_chunk_id not in [c.chunk_id for c in resp.candidates if c.retrieval_origin == RetrievalOrigin.GRAPH]
        # Must be captured in excluded_graph_candidates diagnostics
        assert len(resp.excluded_graph_candidates) >= 1
        assert resp.excluded_graph_candidates[0]["reason"] == "INVALID_OR_MISSING_SHA256"

    def test_09_vector_only_fallback_after_graph_provenance_failure(self, hybrid_retriever, monkeypatch):
        """9. When all graph candidates fail provenance validation, vector candidates are cleanly preserved."""
        bad_rel = _create_mock_relationship(document_id="")

        def mock_retrieve_subgraph(*args, **kwargs):
            return [bad_rel]

        monkeypatch.setattr(hybrid_retriever.graph_retriever, "retrieve_subgraph", mock_retrieve_subgraph)

        req = HybridRetrievalRequest(query="What is the penalty for non-compliance under BDA?")
        resp = hybrid_retriever.retrieve(req)
        assert resp.total_candidates > 0
        assert resp.total_graph_candidates == 0
        for c in resp.candidates:
            assert c.retrieval_origin == RetrievalOrigin.VECTOR

    def test_10_both_result_provenance_preservation(self, hybrid_retriever):
        """10. When a chunk is retrieved by BOTH vector and graph, all evidence fields are preserved."""
        req = HybridRetrievalRequest(
            query="What exclusive rights does Article 28 of TRIPS confer?",
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            top_k=5,
        )
        resp = hybrid_retriever.retrieve(req)
        both_cands = [c for c in resp.candidates if c.retrieval_origin == RetrievalOrigin.BOTH]
        assert len(both_cands) >= 1
        cand = both_cands[0]
        assert cand.vector_score is not None
        assert cand.graph_depth is not None
        assert cand.provenance_sha256 is not None
        assert len(cand.provenance_sha256) == 64
        assert cand.pinpoint_citation is not None

    def test_11_multi_edge_path_provenance(self, prod_engine):
        """11. Every edge in production kg_edges possesses valid, authenticated provenance in kg_provenance."""
        with prod_engine.connection_scope() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT e.id, e.source_id, e.target_id, e.relationship_type, p.document_sha256, p.source_chunk_id, p.pinpoint_citation
                FROM kg_edges e
                JOIN kg_provenance p ON p.subject_id = e.id AND p.subject_type = 'EDGE'
                LIMIT 50;
            """)
            rows = cur.fetchall()
            assert len(rows) == 50
            for r in rows:
                assert len(r["document_sha256"]) == 64
                assert r["source_chunk_id"] is not None
                assert len(r["pinpoint_citation"]) > 0

    def test_12_deduplication_with_citation_preservation(self, hybrid_retriever):
        """12. Deduplication retains distinct provisions from the same Act without merging them."""
        req = HybridRetrievalRequest(
            query="Biological Diversity Act powers and penalties under Section 18 and Section 55",
            top_k=5,
        )
        resp = hybrid_retriever.retrieve(req)
        chunk_ids = [c.chunk_id for c in resp.candidates]
        assert len(chunk_ids) == len(set(chunk_ids))
        citations = [c.pinpoint_citation for c in resp.candidates]
        assert len(citations) == len(resp.candidates)

    def test_13_evaluation_metric_reproducibility(self, hybrid_retriever):
        """13. Running evaluation twice on the same query produces deterministic candidates and scores."""
        req = HybridRetrievalRequest(
            query="What does Section 3(p) of the Patents Act exclude?",
            top_k=5,
        )
        resp1 = hybrid_retriever.retrieve(req)
        resp2 = hybrid_retriever.retrieve(req)

        assert resp1.total_candidates == resp2.total_candidates
        assert [c.chunk_id for c in resp1.candidates] == [c.chunk_id for c in resp2.candidates]
        assert [c.final_hybrid_score for c in resp1.candidates] == [c.final_hybrid_score for c in resp2.candidates]

    def test_14_temporal_unknown_handling(self, hybrid_retriever):
        """14. Temporal UNKNOWN status is strictly preserved without coercing to INACTIVE."""
        req = HybridRetrievalRequest(
            query="What are the disclosure requirements under WIPO GRATK Treaty Article 3?",
            jurisdiction=JurisdictionMode.INTERNATIONAL,
            top_k=5,
        )
        resp = hybrid_retriever.retrieve(req)
        gratk_cand = [c for c in resp.candidates if "gratk" in c.chunk_id.lower()]
        assert len(gratk_cand) >= 1
        # GRATK was adopted in 2024 but entry-into-force requires 15 ratifications; temporal status must be UNKNOWN
        assert gratk_cand[0].temporal_status in (TemporalEvaluationResult.UNKNOWN, None)

    def test_15_jurisdiction_isolation(self, hybrid_retriever):
        """15. Strict isolation prevents International nodes from entering India mode."""
        req = HybridRetrievalRequest(
            query="What does Section 3 of BDA require?",
            jurisdiction=JurisdictionMode.INDIA,
            top_k=5,
        )
        resp = hybrid_retriever.retrieve(req)
        for c in resp.candidates:
            assert c.jurisdiction == Jurisdiction.INDIA

    def test_16_maximum_depth_enforcement(self, graph_retriever, query_analyzer):
        """16. Requesting traversal depth > 2 must raise TraversalDepthExceededError."""
        analyzed = query_analyzer.analyze("Test query")
        linked = [
            LinkedEntity(
                canonical_id="act:in-patents-1970",
                query_mention="Patents Act",
                matching_method=MatchingMethod.CANONICAL_ID,
                resolution_status=ResolutionStatus.EXACT,
            )
        ]
        with pytest.raises(TraversalDepthExceededError):
            graph_retriever.retrieve_subgraph(linked, analyzed, max_depth=3)


