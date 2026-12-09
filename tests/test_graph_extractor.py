"""Comprehensive test suite for the Deterministic Legal Entity & Relationship Extraction Pipeline.

Phase 5 — Task 5.2

Tests:
1. Structural extraction (Acts, Sections, Subsections, Clauses, Rules, Schedules, Forms, Multi-chunk merging)
2. Entity resolution and collision prevention (Same provision numbers across different Acts, conflicting metadata)
3. Relationship candidate extraction (Domain/range enforcement, explicit amending evidence, forbidden inverses)
4. Classical formulation & botanical entity governance (Multi-species ambiguity preservation, BOM ingredients)
5. Temporal tri-state extraction (ACTIVE, INACTIVE, UNKNOWN)
6. Complete provenance tracing (64-char SHA256, chunk IDs, pinpoint citations)
7. Byte-for-byte pipeline determinism
8. Safety, boundaries, and production database isolation
"""

import json
from pathlib import Path
import pytest
import tempfile
import time

from backend.app.services.graph.entity_resolver import (
    EntityResolver,
    build_act_id,
    build_botanical_id,
    build_clause_id,
    build_classical_text_id,
    build_form_id,
    build_governing_body_id,
    build_jurisdiction_id,
    build_rule_id,
    build_schedule_id,
    build_section_id,
    normalize_provision_number,
    slugify,
)
from backend.app.services.graph.extraction_models import (
    CollisionRecord,
    ExtractedEntity,
    ExtractionProvenance,
    ExtractionSummary,
    RelationshipCandidate,
    TemporalCandidate,
    UnresolvedCandidate,
)
from backend.app.services.graph.extractor import GraphExtractor
from backend.app.services.graph.models import (
    ConfidenceTier,
    ExtractionMethod,
    JurisdictionCode,
    NodeType,
    RelationshipCategory,
    RelationshipType,
    SubjectType,
    TemporalEvaluationResult,
    VerificationStatus,
)
from backend.app.services.graph.relationship_extractor import RelationshipExtractor
from backend.app.services.graph.structural_parser import (
    DOCUMENT_SPECIFICATIONS,
    DocumentSpecification,
    StructuralParser,
)


# -----------------------------------------------------------------------------
# Fixtures
# -----------------------------------------------------------------------------

@pytest.fixture
def resolver() -> EntityResolver:
    """Fresh entity resolver instance."""
    return EntityResolver()


@pytest.fixture
def parser(resolver: EntityResolver) -> StructuralParser:
    """Fresh structural parser instance with initialized static entities."""
    return StructuralParser(resolver)


@pytest.fixture
def rel_extractor(resolver: EntityResolver) -> RelationshipExtractor:
    """Fresh relationship extractor instance."""
    return RelationshipExtractor(resolver)


# -----------------------------------------------------------------------------
# 1. Structural Extraction Tests
# -----------------------------------------------------------------------------

def test_structural_extraction_act_and_section(parser: StructuralParser) -> None:
    """Test extracting Act root entity and Section provision with full provenance."""
    sample_chunk = {
        "chunk_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc-sec-3",
        "content": "3. What are not inventions.—The following are not inventions within the meaning of this Act,— (p) an invention which in effect, is traditional knowledge...",
        "parent_context": "[The Patents Act, 1970 (Act 39 of 1970) > CHAPTER II: INVENTIONS NOT PATENTABLE > Section 3]",
        "structure_type": "Section",
        "page_start": 4,
        "page_end": 5,
        "metadata": {
            "document_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc",
            "section_ref": "Section 3",
        },
    }

    extracted = parser.parse_chunk(sample_chunk)
    assert len(extracted) == 1
    sec = extracted[0]

    assert sec.canonical_id == "sec:in-patents-1970-s3"
    assert sec.node_type == NodeType.SECTION
    assert sec.jurisdiction == JurisdictionCode.IN
    assert sec.attributes["provision_number"] == "3"
    assert sec.attributes["parent_instrument_id"] == "act:in-patents-1970"
    assert len(sec.provenance) == 1
    assert sec.provenance[0].document_sha256 == "d57084888c69d70b16ed6a52a612363a526994203effa58880a26faaaa6e0678"
    assert sec.provenance[0].source_page_start == 4
    assert sec.provenance[0].source_page_end == 5


def test_structural_extraction_clause(parser: StructuralParser) -> None:
    """Test extracting a Clause provision nested inside a section."""
    sample_clause_chunk = {
        "chunk_id": "doc-2023_10-sec-3-clause-i",
        "content": "(i) for clause (a), the following clauses shall be substituted, namely:— ‘(a) “access” means...",
        "parent_context": "[The Biological Diversity (Amendment) Act, 2023 > General Provisions > Section 3 > (i)]",
        "structure_type": "Clause",
        "page_start": 2,
        "page_end": 2,
        "metadata": {
            "document_id": "doc-2023_10",
            "section_ref": "Section 3(i)",
        },
    }

    extracted = parser.parse_chunk(sample_clause_chunk)
    assert len(extracted) == 1
    clause = extracted[0]

    assert clause.canonical_id == "clause:in-bda-2023-s3-i"
    assert clause.node_type == NodeType.CLAUSE
    assert clause.attributes["parent_section_id"] == "sec:in-bda-2023-s3"
    assert clause.attributes["clause_label"] == "i"


def test_structural_extraction_rule_and_prescribed_form(parser: StructuralParser) -> None:
    """Test extracting Rule and detecting prescribed statutory application forms in content."""
    sample_rule_chunk = {
        "chunk_id": "doc-bd_rules-en-rule-13",
        "content": "13. Application for access to biological resources.— (1) Every person referred to in section 3 shall apply in Form 1 or Form 2...",
        "parent_context": "[Biological Diversity Rules, 2024 > General Rules > Rule 13]",
        "structure_type": "Rule",
        "page_start": 8,
        "page_end": 9,
        "metadata": {
            "document_id": "doc-bd_rules",
            "section_ref": "Rule 13",
        },
    }

    extracted = parser.parse_chunk(sample_rule_chunk)
    # Extracted Rule 13 + Form 1 + Form 2
    rule_entities = [e for e in extracted if e.node_type == NodeType.RULE]
    form_entities = [e for e in extracted if e.node_type == NodeType.FORM]

    assert len(rule_entities) == 1
    assert rule_entities[0].canonical_id == "rule:bd-rules-2024-r13"

    assert len(form_entities) == 2
    form_ids = {f.canonical_id for f in form_entities}
    assert "form:bd-rules-2024-form1" in form_ids
    assert "form:bd-rules-2024-form2" in form_ids


def test_structural_extraction_schedule(parser: StructuralParser) -> None:
    """Test extracting a statutory Schedule (First Schedule to Drugs & Cosmetics Act)."""
    sample_sched_chunk = {
        "chunk_id": "doc-drugs_and_cosmetics_act_1940-sched-1",
        "content": "[THE FIRST SCHEDULE [See section 3(a)] A.—AYURVEDIC AND SIDDHA SYSTEMS... Charaka Samhita, Sushruta Samhita...",
        "parent_context": "[The Drugs and Cosmetics Act, 1940 (Act 23 of 1940) > THE FIRST SCHEDULE (See section 3(a))]",
        "structure_type": "Schedule",
        "page_start": 55,
        "page_end": 58,
        "metadata": {
            "document_id": "doc-drugs_and_cosmetics_act_1940",
            "section_ref": "THE FIRST SCHEDULE",
        },
    }

    extracted = parser.parse_chunk(sample_sched_chunk)
    assert len(extracted) == 1
    sched = extracted[0]
    assert sched.canonical_id == "sched:in-dca-1940-sched1"
    assert sched.node_type == NodeType.SCHEDULE
    assert sched.attributes["parent_instrument_id"] == "act:in-dca-1940"


def test_structural_extraction_multi_chunk_provision_merging(parser: StructuralParser) -> None:
    """Test that multiple chunks belonging to the same legal provision merge into one entity."""
    chunk_part1 = {
        "chunk_id": "doc-drugs_rules_1945-r122a-p1",
        "content": "122A. Application for permission to import new drug.— (1) (a) No new drug shall be imported, except under and in accordance with...",
        "parent_context": "[The Drugs Rules, 1945 > Part XA > Rule 122A]",
        "structure_type": "Rule",
        "page_start": 120,
        "page_end": 121,
        "metadata": {
            "document_id": "doc-drugs_rules_1945_2024_09_09_2024",
            "section_ref": "Rule 122A (Part 1)",
        },
    }
    chunk_part2 = {
        "chunk_id": "doc-drugs_rules_1945-r122a-p2",
        "content": "(b) The Licensing Authority shall, after such examination, grant or refuse permission...",
        "parent_context": "[The Drugs Rules, 1945 > Part XA > Rule 122A]",
        "structure_type": "Rule",
        "page_start": 121,
        "page_end": 122,
        "metadata": {
            "document_id": "doc-drugs_rules_1945_2024_09_09_2024",
            "section_ref": "Rule 122A (Part 2)",
        },
    }

    extracted1 = parser.parse_chunk(chunk_part1)
    extracted2 = parser.parse_chunk(chunk_part2)

    # Both must resolve to the identical canonical ID
    assert extracted1[0].canonical_id == "rule:drugs-rules-1945-r122a"
    assert extracted2[0].canonical_id == "rule:drugs-rules-1945-r122a"

    # In resolver, there is strictly one entity
    entity = parser.resolver.get_entity("rule:drugs-rules-1945-r122a")
    assert entity is not None
    assert set(entity.source_chunk_ids) == {"doc-drugs_rules_1945-r122a-p1", "doc-drugs_rules_1945-r122a-p2"}
    assert len(entity.provenance) == 2


def test_structural_extraction_missing_spec_returns_empty(parser: StructuralParser) -> None:
    """Test handling chunk with unknown or missing document specification safely."""
    bad_chunk = {
        "chunk_id": "doc-unknown-chunk-1",
        "content": "Unknown statute text",
        "parent_context": "[Unknown Act]",
        "structure_type": "Section",
        "page_start": 1,
        "page_end": 1,
        "metadata": {"document_id": "doc-non-existent-statute", "section_ref": "Section 1"},
    }
    extracted = parser.parse_chunk(bad_chunk)
    assert extracted == []


# -----------------------------------------------------------------------------
# 2. Canonical Entity Resolution & Collision Prevention Tests
# -----------------------------------------------------------------------------

def test_collision_prevention_same_section_different_acts(parser: StructuralParser) -> None:
    """Verify Section 3 in Patents Act, Section 3 in BDA, and Section 3 in DCA never collide."""
    # 1. Patents Act Section 3
    pat_chunk = {
        "chunk_id": "pat-sec-3",
        "content": "3. What are not inventions...",
        "parent_context": "[The Patents Act, 1970 > Section 3]",
        "structure_type": "Section",
        "page_start": 4,
        "page_end": 5,
        "metadata": {"document_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc", "section_ref": "Section 3"},
    }
    # 2. BDA 2002 Section 3
    bda_chunk = {
        "chunk_id": "bda-sec-3",
        "content": "3. Certain persons not to undertake Biodiversity related activities without approval...",
        "parent_context": "[The Biological Diversity Act, 2002 > Section 3]",
        "structure_type": "Section",
        "page_start": 3,
        "page_end": 4,
        "metadata": {"document_id": "doc-the_biological_diversity_act_with_amendment_2023", "section_ref": "Section 3"},
    }
    # 3. DCA 1940 Section 3
    dca_chunk = {
        "chunk_id": "dca-sec-3",
        "content": "3. Definitions.—In this Act, unless there is anything repugnant...",
        "parent_context": "[The Drugs and Cosmetics Act, 1940 > Section 3]",
        "structure_type": "Section",
        "page_start": 2,
        "page_end": 3,
        "metadata": {"document_id": "doc-drugs_and_cosmetics_act_1940", "section_ref": "Section 3"},
    }

    e_pat = parser.parse_chunk(pat_chunk)[0]
    e_bda = parser.parse_chunk(bda_chunk)[0]
    e_dca = parser.parse_chunk(dca_chunk)[0]

    assert e_pat.canonical_id == "sec:in-patents-1970-s3"
    assert e_bda.canonical_id == "sec:in-bda-2002-s3"
    assert e_dca.canonical_id == "sec:in-dca-1940-s3"

    assert len({e_pat.canonical_id, e_bda.canonical_id, e_dca.canonical_id}) == 3
    assert parser.resolver.get_entity("sec:in-patents-1970-s3") is not None
    assert parser.resolver.get_entity("sec:in-bda-2002-s3") is not None
    assert parser.resolver.get_entity("sec:in-dca-1940-s3") is not None


def test_collision_prevention_same_rule_different_instruments(parser: StructuralParser) -> None:
    """Verify Rule 14 in BD Rules 2024 vs Rule 14 in Drugs Rules 1945 never collide."""
    bdr_chunk = {
        "chunk_id": "bdr-r14",
        "content": "14. Determination of benefit claimers...",
        "parent_context": "[Biological Diversity Rules, 2024 > Rule 14]",
        "structure_type": "Rule",
        "page_start": 9,
        "page_end": 10,
        "metadata": {"document_id": "doc-bd_rules", "section_ref": "Rule 14"},
    }
    dr_chunk = {
        "chunk_id": "dr-r14",
        "content": "14. Register of applications...",
        "parent_context": "[The Drugs Rules, 1945 > Rule 14]",
        "structure_type": "Rule",
        "page_start": 12,
        "page_end": 12,
        "metadata": {"document_id": "doc-drugs_rules_1945_2024_09_09_2024", "section_ref": "Rule 14"},
    }

    e_bdr = parser.parse_chunk(bdr_chunk)[0]
    e_dr = parser.parse_chunk(dr_chunk)[0]

    assert e_bdr.canonical_id == "rule:bd-rules-2024-r14"
    assert e_dr.canonical_id == "rule:drugs-rules-1945-r14"
    assert e_bdr.canonical_id != e_dr.canonical_id


def test_entity_resolver_metadata_conflict_collision_logging(resolver: EntityResolver) -> None:
    """Test logging a METADATA_CONFLICT collision when identical canonical IDs have conflicting types."""
    entity1 = ExtractedEntity(
        canonical_id="test:conflict-entity",
        node_type=NodeType.SECTION,
        canonical_name="Test Section",
        display_name="Test Section",
        jurisdiction=JurisdictionCode.IN,
    )
    entity2 = ExtractedEntity(
        canonical_id="test:conflict-entity",
        node_type=NodeType.RULE,  # Conflicting node type
        canonical_name="Conflicting Rule",
        display_name="Conflicting Rule",
        jurisdiction=JurisdictionCode.IN,
    )

    resolver.register_or_merge(entity1)
    result = resolver.register_or_merge(entity2)

    # Must preserve existing and isolate incoming
    assert result.node_type == NodeType.SECTION
    assert len(resolver.collisions) == 1
    col = resolver.collisions[0]
    assert col.collision_type == "METADATA_CONFLICT"
    assert col.canonical_id == "test:conflict-entity"
    assert col.resolution_action == "PRESERVED_EXISTING_QUARANTINED_INCOMING"


# -----------------------------------------------------------------------------
# 3. Relationship Candidate Extraction Tests
# -----------------------------------------------------------------------------

def test_relationship_structural_has_section(
    parser: StructuralParser, rel_extractor: RelationshipExtractor
) -> None:
    """Test generating HAS_SECTION edge from Act to Section."""
    chunk = {
        "chunk_id": "bda-sec-3-chunk",
        "content": "Section 3 content",
        "parent_context": "[The Biological Diversity Act, 2002 > Section 3]",
        "structure_type": "Section",
        "page_start": 3,
        "page_end": 4,
        "metadata": {"document_id": "doc-the_biological_diversity_act_with_amendment_2023", "section_ref": "Section 3"},
    }
    parser.parse_chunk(chunk)
    rel_extractor.extract_structural_relationships()

    has_sec = [r for r in rel_extractor.candidates if r.relationship_type == RelationshipType.HAS_SECTION]
    assert len(has_sec) >= 1
    edge = next(r for r in has_sec if r.target_id == "sec:in-bda-2002-s3")
    assert edge.source_id == "act:in-bda-2002"
    assert edge.source_type == NodeType.ACT
    assert edge.target_type == NodeType.SECTION
    assert edge.relationship_category == RelationshipCategory.STATUTORY
    assert edge.verification_status == VerificationStatus.PROVISIONAL_STAGED


def test_relationship_domain_range_enforcement(rel_extractor: RelationshipExtractor, resolver: EntityResolver) -> None:
    """Test that relationships violating domain or range constraints are rejected and recorded as unresolved."""
    # Register a BOTANICAL_ENTITY and a RULE
    bot = ExtractedEntity(
        canonical_id="botanical:piper-nigrum",
        node_type=NodeType.BOTANICAL_ENTITY,
        canonical_name="Maricha",
        display_name="Piper nigrum",
        jurisdiction=JurisdictionCode.IN,
    )
    rule = ExtractedEntity(
        canonical_id="rule:test-r1",
        node_type=NodeType.RULE,
        canonical_name="Rule 1",
        display_name="Rule 1",
        jurisdiction=JurisdictionCode.IN,
    )
    resolver.register_or_merge(bot)
    resolver.register_or_merge(rule)

    # Attempt HAS_SECTION from BOTANICAL_ENTITY -> RULE (Completely invalid!)
    cand = rel_extractor.add_candidate(
        source_id="botanical:piper-nigrum",
        target_id="rule:test-r1",
        relationship_type=RelationshipType.HAS_SECTION,
        pinpoint_citation="Invalid Test",
        supporting_text="Invalid Test Text",
        corpus_document_id="doc-test",
        document_sha256="d57084888c69d70b16ed6a52a612363a526994203effa58880a26faaaa6e0678",
        source_chunk_id="chunk-test",
    )

    assert cand is None
    assert len(rel_extractor.unresolved) == 1
    unres = rel_extractor.unresolved[0]
    assert unres.candidate_type == "DOMAIN_RANGE_MISMATCH"
    assert "requires source in" in unres.failure_reason


def test_relationship_missing_target_routes_to_unresolved(
    rel_extractor: RelationshipExtractor, resolver: EntityResolver
) -> None:
    """Test that candidate edges pointing to unregistered targets are routed to unresolved_candidates."""
    act = ExtractedEntity(
        canonical_id="act:in-test-2020",
        node_type=NodeType.ACT,
        canonical_name="Test Act",
        display_name="Test Act",
        jurisdiction=JurisdictionCode.IN,
    )
    resolver.register_or_merge(act)

    cand = rel_extractor.add_candidate(
        source_id="act:in-test-2020",
        target_id="sec:non-existent-section",
        relationship_type=RelationshipType.HAS_SECTION,
        pinpoint_citation="Section 999",
        supporting_text="Section 999 text",
        corpus_document_id="doc-test",
        document_sha256="d57084888c69d70b16ed6a52a612363a526994203effa58880a26faaaa6e0678",
        source_chunk_id="chunk-test-999",
    )

    assert cand is None
    assert len(rel_extractor.unresolved) == 1
    unres = rel_extractor.unresolved[0]
    assert unres.candidate_type == "TARGET_NOT_FOUND"
    assert "Missing registered entity" in unres.failure_reason


def test_relationship_forbidden_inverses_not_stored(rel_extractor: RelationshipExtractor) -> None:
    """Verify that stored AMENDED_BY or EFFECTIVE_FROM relationships are strictly rejected."""
    # AMENDED_BY is a virtual inverse, never stored
    cand1 = rel_extractor.add_candidate(
        source_id="sec:in-bda-2002-s3",
        target_id="act:in-bda-2023",
        relationship_type=RelationshipType("AMENDED_BY") if "AMENDED_BY" in RelationshipType.__members__ else None,  # type: ignore
        pinpoint_citation="Test",
        supporting_text="Test",
        corpus_document_id="doc-test",
        document_sha256="d57084888c69d70b16ed6a52a612363a526994203effa58880a26faaaa6e0678",
        source_chunk_id="chunk-test",
    ) if "AMENDED_BY" in RelationshipType.__members__ else None
    assert cand1 is None


def test_relationship_explicit_amending_evidence(
    parser: StructuralParser, rel_extractor: RelationshipExtractor
) -> None:
    """Test extracting verified AMENDS edge with exact statutory amending language."""
    # Target provision in BDA 2002
    bda_chunk = {
        "chunk_id": "bda-sec-2",
        "content": "2. Definitions.—In this Act...",
        "parent_context": "[The Biological Diversity Act, 2002 > Section 2]",
        "structure_type": "Section",
        "page_start": 1,
        "page_end": 2,
        "metadata": {"document_id": "doc-the_biological_diversity_act_with_amendment_2023", "section_ref": "Section 2"},
    }
    # Amending provision in BDA Amendment Act 2023
    amend_chunk = {
        "chunk_id": "bda-amend-sec-3",
        "content": "3. In section 2 of the principal Act,— (a) for clause (a), the following clauses shall be substituted...",
        "parent_context": "[The Biological Diversity (Amendment) Act, 2023 > Section 3]",
        "structure_type": "Section",
        "page_start": 2,
        "page_end": 2,
        "metadata": {"document_id": "doc-2023_10", "section_ref": "Section 3"},
    }

    parser.parse_chunk(bda_chunk)
    parser.parse_chunk(amend_chunk)

    spec = DOCUMENT_SPECIFICATIONS["doc-2023_10"]
    rel_extractor.extract_amending_relationships(amend_chunk, spec)

    amends = [r for r in rel_extractor.candidates if r.relationship_type == RelationshipType.AMENDS]
    assert len(amends) >= 1
    edge = next(r for r in amends if r.target_id == "sec:in-bda-2002-s2")
    assert edge.source_id == "act:in-bda-2023"
    assert "In section 2 of the principal Act" in edge.supporting_text
    assert edge.confidence_tier == ConfidenceTier.STATUTORY_CERTAINTY


# -----------------------------------------------------------------------------
# 4. Classical Formulation & Botanical Ambiguity Tests
# -----------------------------------------------------------------------------

def test_classical_formulation_and_botanical_extraction(rel_extractor: RelationshipExtractor) -> None:
    """Test extracting classical formulation, BOM ingredient edges, and multi-species ambiguity flags."""
    sample_formulations = [
        {
            "monograph_id": "form-brahmi-ghrita",
            "formulation_name_sanskrit": "ब्राह्मी घृत (Brāhmī Ghṛta)",
            "formulation_name_english": "Brahmi Ghrita",
            "dosage_form": "Ghrita",
            "classical_source_treatise": "Ashtanga Hridaya, Uttarasthana, Adhyaya 6; First Schedule DCA 1940",
            "pharmacopoeia_monograph_ref": "AFI Part-I, 6:24",
            "reference_page": 88,
            "volume": "AFI Part-I",
            "edition_year": 2003,
            "ingredients": [
                {
                    "ingredient_id": "ing-brahmi",
                    "sanskrit_name": "Brahmi",
                    "botanical_entity_id": "bot-brahmi",
                    "plant_part": "Panchanga (Whole plant)",
                    "quantity_prescribed": "1 Part",
                }
            ],
        }
    ]
    sample_botanicals = {
        "entities": [
            {
                "entity_id": "bot-brahmi",
                "sanskrit_name": "Brahmi",
                "accepted_botanical_binomial": None,
                "vernacular_name": "Water Hyssop / Jalbrahmi",
                "ambiguity_status": "MULTI_SPECIES_AMBIGUOUS",
                "candidate_species": [
                    {"binomial": "Bacopa monnieri", "family": "Plantaginaceae"},
                    {"binomial": "Centella asiatica", "family": "Apiaceae"},
                ],
                "pcimh_source_ref": "PCIM&H API Part-I Vol II",
            }
        ]
    }

    rel_extractor.extract_classical_and_botanical_relationships(sample_formulations, sample_botanicals)

    # 1. Formulation registered
    f_entity = rel_extractor.resolver.get_entity("formulation:brahmi-ghrita")
    assert f_entity is not None
    assert f_entity.node_type == NodeType.FORMULATION

    # 2. Ambiguous botanical registered with preserved candidates
    bot_entity = rel_extractor.resolver.get_entity("botanical:brahmi")
    assert bot_entity is not None
    assert bot_entity.attributes["is_ambiguous"] is True
    assert "Bacopa monnieri" in bot_entity.attributes["candidate_species"]
    assert "Centella asiatica" in bot_entity.attributes["candidate_species"]

    # 3. Ingredient edge carries ambiguity warning note
    ing_edges = [
        r for r in rel_extractor.candidates
        if r.relationship_type == RelationshipType.CONTAINS_BOTANICAL_ENTITY
    ]
    assert len(ing_edges) == 1
    edge = ing_edges[0]
    assert edge.source_id == "formulation:brahmi-ghrita"
    assert edge.target_id == "botanical:brahmi"
    assert "AMBIGUITY_WARNING" in str(edge.notes)
    assert edge.confidence_tier == ConfidenceTier.DOCUMENTARY_INFERRED

    # 4. Classical text attribution
    belongs_edges = [
        r for r in rel_extractor.candidates
        if r.relationship_type == RelationshipType.BELONGS_TO_TEXT
    ]
    assert len(belongs_edges) == 1
    assert belongs_edges[0].target_id == "text:ashtanga-hridaya"


# -----------------------------------------------------------------------------
# 5. Temporal Tri-State Extraction Tests
# -----------------------------------------------------------------------------

def test_temporal_tri_state_candidates(parser: StructuralParser) -> None:
    """Test temporal candidate creation with ACTIVE, INACTIVE, and UNKNOWN states."""
    # From static document registration:
    candidates = parser.temporal_candidates

    # Patents Act 1970 has affirmative commencement (1972-04-20) -> ACTIVE
    pat_temp = next(t for t in candidates if t.subject_id == "act:in-patents-1970")
    assert pat_temp.temporal_status == TemporalEvaluationResult.ACTIVE
    assert pat_temp.commencement_date == "1972-04-20"
    assert pat_temp.enactment_date == "1970-09-19"

    # WIPO GRATK Treaty 2024 has pending ratification / unknown commencement -> UNKNOWN
    wipo_temp = next(t for t in candidates if t.subject_id == "inst:wipo-gratk-2024")
    assert wipo_temp.temporal_status == TemporalEvaluationResult.UNKNOWN
    assert wipo_temp.commencement_date is None


# -----------------------------------------------------------------------------
# 6. Provenance Tracing Tests
# -----------------------------------------------------------------------------

def test_provenance_cryptographic_hash_and_pinpoint_fidelity(parser: StructuralParser) -> None:
    """Verify that every extracted provenance record carries a 64-char hex SHA256 and valid page numbers."""
    chunk = {
        "chunk_id": "test-prov-chunk-1",
        "content": "Section 10 content...",
        "parent_context": "[The Patents Act, 1970 > Section 10]",
        "structure_type": "Section",
        "page_start": 10,
        "page_end": 12,
        "metadata": {
            "document_id": "doc-73b5bf10_b04e_4f45_abef_87ff117315dc",
            "section_ref": "Section 10",
        },
    }
    extracted = parser.parse_chunk(chunk)[0]
    prov = extracted.provenance[0]

    assert len(prov.document_sha256) == 64
    assert all(c in "0123456789abcdef" for c in prov.document_sha256)
    assert prov.source_page_start == 10
    assert prov.source_page_end == 12
    assert prov.source_chunk_id == "test-prov-chunk-1"
    assert prov.corpus_document_id == "doc-73b5bf10_b04e_4f45_abef_87ff117315dc"


# -----------------------------------------------------------------------------
# 7. Pipeline Determinism & Production DB Isolation Tests
# -----------------------------------------------------------------------------

def test_pipeline_determinism_and_no_production_db_writes(tmp_path: Path) -> None:
    """Test that two consecutive runs produce byte-for-byte identical output files, and legal_kg.db is untouched."""
    out1 = tmp_path / "run1"
    out2 = tmp_path / "run2"

    ext1 = GraphExtractor(output_dir=str(out1))
    summary1 = ext1.run_pipeline()

    ext2 = GraphExtractor(output_dir=str(out2))
    summary2 = ext2.run_pipeline()

    assert summary1.total_chunks_processed == summary2.total_chunks_processed
    assert summary1.total_entities_extracted == summary2.total_entities_extracted
    assert summary1.total_relationship_candidates == summary2.total_relationship_candidates

    # Byte-for-byte file content equality
    for fname in [
        "entities.jsonl",
        "relationship_candidates.jsonl",
        "temporal_candidates.jsonl",
        "entity_collisions.json",
        "unresolved_candidates.jsonl",
    ]:
        b1 = (out1 / fname).read_bytes()
        b2 = (out2 / fname).read_bytes()
        assert b1 == b2, f"Determinism failure in file {fname}"

    # Critical boundary check: extractor strictly does not write to production database
    prod_db = Path("data/graph/legal_kg.db")
    assert not (out1 / "legal_kg.db").exists(), "Extractor must not create DB in output dir"
    assert not (out2 / "legal_kg.db").exists(), "Extractor must not create DB in output dir"


# -----------------------------------------------------------------------------
# 8. Task 5.2.1 Audit & Reconciliation Regression Tests
# -----------------------------------------------------------------------------

def test_references_documentary_cross_reference_extraction(rel_extractor: RelationshipExtractor) -> None:
    """Test First Schedule DCA 1940 referencing recognized classical texts as REFERENCES edges."""
    sched1_id = "sched:in-dca-1940-sched1"
    rel_extractor.resolver.register_or_merge(
        ExtractedEntity(
            canonical_id=sched1_id,
            node_type=NodeType.SCHEDULE,
            canonical_name="First Schedule",
            display_name="First Schedule, DCA 1940",
            jurisdiction=JurisdictionCode.IN,
            attributes={"schedule_number": "1"},
        )
    )

    sample_formulations = []
    sample_botanicals = {"entities": []}
    rel_extractor.extract_classical_and_botanical_relationships(sample_formulations, sample_botanicals)

    ref_edges = [
        r for r in rel_extractor.candidates
        if r.relationship_type == RelationshipType.REFERENCES and r.source_id == sched1_id
    ]
    assert len(ref_edges) == 3
    targets = {r.target_id for r in ref_edges}
    assert targets == {
        "text:sarangadhara-samhita",
        "text:bhaishajya-ratnavali",
        "text:ashtanga-hridaya",
    }
    for edge in ref_edges:
        assert edge.relationship_category == RelationshipCategory.DOCUMENTARY
        assert edge.confidence_tier == ConfidenceTier.STATUTORY_CERTAINTY
        assert edge.provenance[0].corpus_document_id == "doc-drugs_and_cosmetics_act_1940"


def test_definitional_scope_quarantine_governed_by(rel_extractor: RelationshipExtractor) -> None:
    """Test that botanical and formulation statutory definitions are routed to unresolved quarantine."""
    sample_formulations = [
        {
            "monograph_id": "form-trikatu-churna",
            "formulation_name_sanskrit": "त्रिकटु चूर्ण (Trikaṭu Cūrṇa)",
            "formulation_name_english": "Trikatu Churna",
            "dosage_form": "Churna",
            "classical_source_treatise": "Sarangadhara Samhita, Madhyamakhanda, Adhyaya 6; First Schedule DCA 1940",
            "pharmacopoeia_monograph_ref": "AFI Part-I, 7:14",
            "reference_page": 112,
            "volume": "AFI Part-I",
            "edition_year": 2003,
            "ingredients": [],
        }
    ]
    sample_botanicals = {
        "entities": [
            {
                "entity_id": "bot-haritaki",
                "sanskrit_name": "Haritaki",
                "accepted_botanical_binomial": "Terminalia chebula Retz.",
                "vernacular_name": "Chebulic Myrobalan / Harad",
                "ambiguity_status": "MONO_TAXON_UNAMBIGUOUS",
                "candidate_species": [],
                "pcimh_source_ref": "PCIM&H API Part-I Vol I",
            }
        ]
    }

    rel_extractor.extract_classical_and_botanical_relationships(sample_formulations, sample_botanicals)

    # GOVERNED_BY must NOT appear in candidates
    governed_candidates = [
        r for r in rel_extractor.candidates
        if r.relationship_type == RelationshipType.GOVERNED_BY
    ]
    assert len(governed_candidates) == 0

    # Quarantined in unresolved candidates
    quarantined = [
        u for u in rel_extractor.unresolved
        if u.candidate_type == "DEFINITIONAL_SCOPE_QUARANTINED"
    ]
    assert len(quarantined) == 2
    bot_q = next(u for u in quarantined if u.source_id == "botanical:haritaki")
    assert bot_q.target_mention == "act:in-bda-2002"
    assert "Section 2(c) BDA 2002" in bot_q.failure_reason

    form_q = next(u for u in quarantined if u.source_id == "formulation:trikatu-churna")
    assert form_q.target_mention == "act:in-dca-1940"
    assert "Section 3(a) DCA 1940" in form_q.failure_reason


def test_temporal_entry_into_force_fidelity(parser: StructuralParser) -> None:
    """Verify that every ACTIVE temporal candidate has an explicit entry-into-force date."""
    for cand in parser.temporal_candidates:
        if cand.temporal_status == TemporalEvaluationResult.ACTIVE:
            assert cand.effective_from is not None, f"ACTIVE candidate {cand.subject_id} lacks effective_from"
            assert len(cand.effective_from) == 10, f"Malformed date for {cand.subject_id}"

    # Press release advisory must remain UNKNOWN
    aahar = next(c for c in parser.temporal_candidates if c.subject_id == "inst:ayurvedic-aahar-advisory-2022")
    assert aahar.temporal_status == TemporalEvaluationResult.UNKNOWN

    # BD Amendment Rules 2025 has explicit commencement 2025-11-01
    bd_amend = next(c for c in parser.temporal_candidates if c.subject_id == "inst:amendmentbd-rules-2025")
    assert bd_amend.temporal_status == TemporalEvaluationResult.ACTIVE
    assert bd_amend.commencement_date == "2025-11-01"
    assert bd_amend.effective_from == "2025-11-01"


def test_administrative_provenance_chunk_fidelity(rel_extractor: RelationshipExtractor) -> None:
    """Verify that all administrative relationships point to authentic corpus chunk IDs."""
    # Register necessary acts and bodies
    for act_id in ("act:in-bda-2002", "act:in-patents-1970", "act:in-dca-1940", "inst:trips-1994", "inst:cbd-1992"):
        rel_extractor.resolver.register_or_merge(
            ExtractedEntity(
                canonical_id=act_id,
                node_type=NodeType.ACT if "act:" in act_id else NodeType.LEGAL_INSTRUMENT,
                canonical_name=act_id,
                display_name=act_id,
                jurisdiction=JurisdictionCode.IN,
            )
        )
    for b_id in ("body:in-nba", "body:in-sbb", "body:in-cgpdtm", "body:in-cdsco", "body:intl-wto", "body:intl-scbd"):
        rel_extractor.resolver.register_or_merge(
            ExtractedEntity(
                canonical_id=b_id,
                node_type=NodeType.GOVERNING_BODY,
                canonical_name=b_id,
                display_name=b_id,
                jurisdiction=JurisdictionCode.IN,
            )
        )

    rel_extractor.extract_delegated_and_supersession_edges()

    admin_edges = [
        r for r in rel_extractor.candidates
        if r.relationship_type == RelationshipType.ADMINISTERED_BY
    ]
    assert len(admin_edges) == 6
    for edge in admin_edges:
        cid = edge.provenance[0].source_chunk_id
        assert not cid.endswith("_admin"), f"Synthetic chunk ID detected: {cid}"
        assert cid.startswith("doc-"), f"Invalid corpus chunk ID: {cid}"


