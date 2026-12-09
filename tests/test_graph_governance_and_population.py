"""Comprehensive Test Suite for Graph Governance, Production Population, and Multi-Hop Traversal.

Validates Task 5.3 implementation against strict architectural, evidentiary, and safety requirements:
1. Governance Firewall and Manifest Verification.
2. Population Transaction Safety, Idempotency, and Foreign-Key Integrity.
3. Census Verification of Production Database (data/graph/legal_kg.db).
4. Multi-Hop Traversal Layer and Depth-Bounding (d <= 2).
5. Five Canonical Statutory Scenarios with End-to-End Provenance.
6. Temporal Point-in-Time Tri-State Evaluation along Paths.
"""

import json
from pathlib import Path
import sqlite3
import tempfile
import pytest

from backend.app.services.graph.engine import GraphEngine
from backend.app.services.graph.exceptions import NodeNotFoundError
from backend.app.services.graph.governance import (
    GovernanceDecision,
    GovernanceManifest,
    GraphGovernanceService,
)
from backend.app.services.graph.models import (
    JurisdictionCode,
    NodeType,
    RelationshipType,
    SubjectType,
    TemporalEvaluationResult,
)
from backend.app.services.graph.populator import GraphPopulator, PopulationReport
from backend.app.services.graph.traversal import (
    GraphTraversalService,
    ProvenancePath,
    ScenarioDemonstrationResult,
)


@pytest.fixture(scope="module")
def prod_engine():
    """GraphEngine connected to the production database."""
    db_path = "data/graph/legal_kg.db"
    assert Path(db_path).exists(), f"Production database '{db_path}' must exist"
    engine = GraphEngine(db_path=db_path)
    try:
        yield engine
    finally:
        engine.close()


@pytest.fixture(scope="module")
def traversal_service(prod_engine):
    """GraphTraversalService wrapping the production database."""
    return GraphTraversalService(engine=prod_engine)


# =============================================================================
# 1. Governance Firewall Tests
# =============================================================================

class TestGraphGovernance:
    """Tests for the governance validation and manifest generation layer."""

    def test_governance_manifest_exists_and_authorized(self):
        manifest_path = Path("data/graph/staging/governance/governance_manifest.json")
        assert manifest_path.exists(), "Governance manifest must be generated"
        with open(manifest_path, "r", encoding="utf-8") as f:
            manifest = GovernanceManifest.model_validate_json(f.read())

        assert manifest.production_insert_authorized is True
        assert manifest.summary.total_entities_evaluated == 2575
        assert manifest.summary.entities_approved == 2575
        assert manifest.summary.entities_rejected == 0
        assert manifest.summary.entities_quarantined == 0

        assert manifest.summary.total_relationships_evaluated == 5102
        assert manifest.summary.relationships_approved == 5102
        assert manifest.summary.relationships_rejected == 0
        assert manifest.summary.relationships_quarantined == 0

        assert manifest.summary.total_temporal_evaluated == 746
        assert manifest.summary.temporal_approved == 746

        # Check that quarantine records exist and are tracked
        assert manifest.summary.total_quarantine_items == 41

    def test_quarantine_integrity(self):
        quarantine_path = Path("data/graph/staging/governance/quarantine.jsonl")
        assert quarantine_path.exists(), "quarantine.jsonl must exist"
        records = [json.loads(line) for line in open(quarantine_path, "r", encoding="utf-8") if line.strip()]
        assert len(records) == 41

        # Verify candidate quarantine classifications
        types = {r.get("candidate_type") for r in records}
        assert "DEFINITIONAL_SCOPE_QUARANTINED" in types
        assert "DOMAIN_RANGE_MISMATCH" in types
        assert "TARGET_NOT_FOUND" in types

    def test_unauthorized_manifest_blocks_population(self, tmp_path):
        """Populator must refuse to run if production_insert_authorized is False."""
        from backend.app.services.graph.governance import GovernanceSummary

        gov_dir = tmp_path / "gov"
        gov_dir.mkdir()
        staging_dir = tmp_path / "staging"
        staging_dir.mkdir()
        db_path = tmp_path / "test.db"

        # Write manifest with production_insert_authorized = False
        summary = GovernanceSummary(
            timestamp="2026-11-05T00:00:00Z",
            total_entities_evaluated=10,
            entities_approved=10,
            entities_rejected=0,
            entities_quarantined=0,
            total_relationships_evaluated=10,
            relationships_approved=10,
            relationships_rejected=0,
            relationships_quarantined=0,
            total_temporal_evaluated=5,
            temporal_approved=5,
            total_quarantine_items=0,
        )
        manifest = GovernanceManifest(
            manifest_id="test_unauth",
            generated_at="2026-11-05T00:00:00Z",
            source_extraction_dir=str(staging_dir),
            source_artifact_hashes={},
            output_decision_hashes={},
            summary=summary,
            production_insert_authorized=False,
            authorization_notes="Blocked for testing",
        )
        with open(gov_dir / "governance_manifest.json", "w", encoding="utf-8") as f:
            f.write(manifest.model_dump_json(indent=2))

        populator = GraphPopulator(
            db_path=str(db_path),
            governance_dir=str(gov_dir),
            staging_dir=str(staging_dir),
        )

        with pytest.raises(PermissionError, match="Production insertion is NOT authorized"):
            populator.populate()

    def test_tampered_decision_hash_blocks_population(self, tmp_path):
        """Populator must detect checksum tampering of decision files."""
        from backend.app.services.graph.governance import GovernanceSummary

        gov_dir = tmp_path / "gov"
        gov_dir.mkdir()
        staging_dir = tmp_path / "staging"
        staging_dir.mkdir()
        db_path = tmp_path / "test.db"

        # Create dummy decision file
        dec_file = gov_dir / "entity_decisions.jsonl"
        dec_file.write_text("tampered content", encoding="utf-8")

        # Manifest has wrong hash
        summary = GovernanceSummary(
            timestamp="2026-11-05T00:00:00Z",
            total_entities_evaluated=1,
            entities_approved=1,
            entities_rejected=0,
            entities_quarantined=0,
            total_relationships_evaluated=0,
            relationships_approved=0,
            relationships_rejected=0,
            relationships_quarantined=0,
            total_temporal_evaluated=0,
            temporal_approved=0,
            total_quarantine_items=0,
        )
        manifest = GovernanceManifest(
            manifest_id="test_tamper",
            generated_at="2026-11-05T00:00:00Z",
            source_extraction_dir=str(staging_dir),
            source_artifact_hashes={},
            output_decision_hashes={"entity_decisions.jsonl": "0000000000000000000000000000000000000000000000000000000000000000"},
            summary=summary,
            production_insert_authorized=True,
            authorization_notes="Authorized",
        )
        with open(gov_dir / "governance_manifest.json", "w", encoding="utf-8") as f:
            f.write(manifest.model_dump_json(indent=2))

        populator = GraphPopulator(
            db_path=str(db_path),
            governance_dir=str(gov_dir),
            staging_dir=str(staging_dir),
        )

        with pytest.raises(ValueError, match="Cryptographic hash mismatch"):
            populator.populate()


# =============================================================================
# 2. Production Census & SQLite Integrity Tests
# =============================================================================

class TestProductionGraphCensusAndIntegrity:
    """Verifies the exact census, referential integrity, and health of legal_kg.db."""

    def test_production_census_counts(self, prod_engine):
        counts = prod_engine.get_graph_counts()
        assert counts["nodes"] == 2575, f"Expected 2575 nodes, got {counts['nodes']}"
        assert counts["edges"] == 5102, f"Expected 5102 edges, got {counts['edges']}"
        assert counts["provenance"] == 11308, f"Expected 11308 provenance records, got {counts['provenance']}"
        assert counts["temporal_records"] == 458, f"Expected 458 temporal records, got {counts['temporal_records']}"

    def test_sqlite_pragma_integrity(self, prod_engine):
        with prod_engine.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA integrity_check;")
            res = cursor.fetchone()
            assert res["integrity_check"] == "ok"

    def test_sqlite_foreign_key_check(self, prod_engine):
        with prod_engine.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute("PRAGMA foreign_key_check;")
            violations = cursor.fetchall()
            assert len(violations) == 0, f"Expected 0 foreign key violations, got {violations}"

    def test_schema_version_is_2(self, prod_engine):
        assert prod_engine.get_schema_version() == 2

    def test_no_quarantined_records_in_production(self, prod_engine):
        """Quarantined candidates from unresolved_candidates.jsonl must never exist in kg_edges."""
        quarantine_path = Path("data/graph/staging/governance/quarantine.jsonl")
        quarantine_ids = [
            r.get("original_candidate_id") or r.get("item_id")
            for line in open(quarantine_path, "r", encoding="utf-8")
            if line.strip() and (r := json.loads(line))
        ]

        with prod_engine.connection_scope() as conn:
            cursor = conn.cursor()
            for cid in quarantine_ids:
                if cid:
                    cursor.execute("SELECT 1 FROM kg_edges WHERE id = ?;", (cid,))
                    assert cursor.fetchone() is None, f"Quarantined candidate '{cid}' must not exist in production kg_edges"


# =============================================================================
# 3. Multi-Hop Traversal Tests
# =============================================================================

class TestGraphTraversal:
    """Tests for GraphTraversalService multi-hop operations."""

    def test_1hop_neighbors_outgoing(self, traversal_service):
        neighbors = traversal_service.get_1hop_neighbors("act:in-patents-1970", direction="outgoing")
        assert len(neighbors) > 0
        target_ids = {n.node.id for n in neighbors}
        assert "body:in-cgpdtm" in target_ids

    def test_1hop_neighbors_incoming_resolves_amended_by(self, traversal_service):
        """Incoming AMENDS resolves amending instruments targeting Section 3."""
        neighbors = traversal_service.get_1hop_neighbors(
            "sec:in-bda-2002-s3",
            direction="incoming",
            relationship_types=[RelationshipType.AMENDS],
        )
        assert len(neighbors) > 0
        source_ids = {n.node.id for n in neighbors}
        assert "act:in-bda-2023" in source_ids

    def test_depth_bounding_enforced(self, traversal_service):
        """Requesting depth greater than safe threshold (3) must raise ValueError."""
        with pytest.raises(ValueError, match="exceeds safe limit"):
            traversal_service.find_path_with_provenance(
                source_id="act:in-bda-2002",
                target_id="act:in-bda-2023",
                max_depth=4,
            )

    def test_2hop_neighbors_bounded(self, traversal_service):
        result = traversal_service.get_2hop_neighbors(
            node_id="text:sarangadhara-samhita",
            direction="outgoing",
            limit=50,
        )
        assert result.max_depth == 2
        assert "text:sarangadhara-samhita" in result.nodes
        assert len(result.nodes) > 1

    def test_jurisdiction_filtering_in_1hop(self, traversal_service):
        # CGPDTM has jurisdiction IN
        neighbors_in = traversal_service.get_1hop_neighbors(
            "act:in-patents-1970",
            direction="outgoing",
            jurisdiction=JurisdictionCode.IN,
        )
        for n in neighbors_in:
            assert n.node.jurisdiction == JurisdictionCode.IN

        # If filtered by INTL, IN nodes should be excluded
        neighbors_intl = traversal_service.get_1hop_neighbors(
            "act:in-patents-1970",
            direction="outgoing",
            jurisdiction=JurisdictionCode.INTL,
        )
        assert len(neighbors_intl) == 0

    def test_nonexistent_node_raises_error(self, traversal_service):
        with pytest.raises(NodeNotFoundError):
            traversal_service.get_1hop_neighbors("nonexistent:node:id")


# =============================================================================
# 4. Five Canonical Statutory Scenarios Tests
# =============================================================================

class TestStatutoryScenarios:
    """Verifies each of the 5 required statutory traversal demonstration scenarios."""

    def test_scenario_1_bda_amendment(self, traversal_service):
        res = traversal_service.demonstrate_bda_amendment_path(as_of_date="2024-06-01")
        assert res.scenario_id == "SCENARIO_1_BDA_AMENDMENT"
        assert res.path.total_hops == 1
        assert res.path.steps[0].node.id == "sec:in-bda-2002-s3"
        assert res.path.steps[1].node.id == "act:in-bda-2023"
        assert res.path.steps[1].edge.relationship_type == RelationshipType.AMENDS
        assert len(res.evidence_citations) > 0
        assert "doc-2023_10-sec-5" in res.evidence_citations[0]
        assert len(res.findings) >= 3

    def test_scenario_2_delegated_form(self, traversal_service):
        res = traversal_service.demonstrate_dca_rule_prescribes_form_path(as_of_date="2025-01-01")
        assert res.scenario_id == "SCENARIO_2_DELEGATED_FORM"
        assert res.path.total_hops == 2
        assert res.path.steps[0].node.id == "inst:bd-rules-2024"
        assert res.path.steps[1].node.id == "rule:bd-rules-2024-r13"
        assert res.path.steps[1].edge.relationship_type == RelationshipType.HAS_RULE
        assert res.path.steps[2].node.id == "form:bd-rules-2024-form1"
        assert res.path.steps[2].edge.relationship_type == RelationshipType.PRESCRIBES_FORM
        assert len(res.evidence_citations) == 2
        assert len(res.findings) >= 4

    def test_scenario_3_classical_lineage(self, traversal_service):
        res = traversal_service.demonstrate_classical_text_formulation_botanical_path()
        assert res.scenario_id == "SCENARIO_3_CLASSICAL_LINEAGE"
        assert res.path.total_hops == 2
        assert res.path.steps[0].node.id == "text:sarangadhara-samhita"
        assert res.path.steps[1].node.node_type == NodeType.FORMULATION
        assert res.path.steps[1].edge.relationship_type == RelationshipType.CONTAINS_FORMULATION
        assert res.path.steps[2].node.id == "botanical:pippali"
        assert res.path.steps[2].edge.relationship_type == RelationshipType.CONTAINS_BOTANICAL_ENTITY
        assert len(res.evidence_citations) == 2
        assert len(res.findings) >= 3

    def test_scenario_4_governing_body(self, traversal_service):
        res = traversal_service.demonstrate_legal_instrument_governing_body_path()
        assert res.scenario_id == "SCENARIO_4_GOVERNING_BODY"
        assert res.path.total_hops == 1
        assert res.path.steps[0].node.id == "act:in-patents-1970"
        assert res.path.steps[1].node.id == "body:in-cgpdtm"
        assert res.path.steps[1].edge.relationship_type == RelationshipType.ADMINISTERED_BY
        assert len(res.evidence_citations) == 1
        assert "Section 73, The Patents Act, 1970" in res.evidence_citations[0]
        assert len(res.findings) >= 3

    def test_scenario_5_schedule_reference(self, traversal_service):
        res = traversal_service.demonstrate_international_cross_reference_path()
        assert res.scenario_id == "SCENARIO_5_SCHEDULE_REFERENCE"
        assert res.path.total_hops == 1
        assert res.path.steps[0].node.id == "sched:in-dca-1940-sched1"
        assert res.path.steps[1].node.id == "text:ashtanga-hridaya"
        assert res.path.steps[1].edge.relationship_type == RelationshipType.REFERENCES
        assert len(res.evidence_citations) == 1
        assert "First Schedule, Drugs and Cosmetics Act, 1940" in res.evidence_citations[0]
        assert len(res.findings) >= 3

    def test_demonstrate_all_scenarios_helper(self, traversal_service):
        all_demos = traversal_service.demonstrate_all_scenarios()
        assert len(all_demos) == 5
        scenario_ids = [d.scenario_id for d in all_demos]
        assert "SCENARIO_1_BDA_AMENDMENT" in scenario_ids
        assert "SCENARIO_2_DELEGATED_FORM" in scenario_ids
        assert "SCENARIO_3_CLASSICAL_LINEAGE" in scenario_ids
        assert "SCENARIO_4_GOVERNING_BODY" in scenario_ids
        assert "SCENARIO_5_SCHEDULE_REFERENCE" in scenario_ids


# =============================================================================
# 5. Temporal Tri-State Evaluation in Path Discovery Tests
# =============================================================================

class TestTemporalEvaluationInPaths:
    """Verifies that point-in-time temporal evaluation along paths respects tri-state semantics."""

    def test_pre_commencement_instrument_evaluates_inactive(self, traversal_service):
        """Biological Diversity Rules 2024 commenced Nov 20, 2024; on 2024-06-01 it was INACTIVE."""
        path = traversal_service.find_path_with_provenance(
            source_id="inst:bd-rules-2024",
            target_id="form:bd-rules-2024-form1",
            max_depth=2,
            temporal_as_of="2024-06-01",
        )
        assert path is not None
        assert path.is_active_path is False
        assert path.steps[0].temporal_status == TemporalEvaluationResult.INACTIVE

    def test_post_commencement_instrument_evaluates_active(self, traversal_service):
        """On 2025-01-01, BD Rules 2024 is commenced and ACTIVE."""
        path = traversal_service.find_path_with_provenance(
            source_id="inst:bd-rules-2024",
            target_id="form:bd-rules-2024-form1",
            max_depth=2,
            temporal_as_of="2025-01-01",
        )
        assert path is not None
        assert path.steps[0].temporal_status == TemporalEvaluationResult.ACTIVE
