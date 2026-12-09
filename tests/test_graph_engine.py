"""Comprehensive test suite for the Embedded SQLite Property Graph Engine.

Covers database lifecycle, schema migrations (v1->v2), node/edge operations,
polymorphic provenance referential integrity, temporal validity lifecycle semantics (all 9 cases),
canonical AMENDS and inverse AMENDED_BY traversal, cycle detection, transactions, and concurrency.
"""

from datetime import date, datetime
import json
from pathlib import Path
import sqlite3
import threading
import pytest

from backend.app.services.graph.engine import CURRENT_SCHEMA_VERSION, GraphEngine
from backend.app.services.graph.exceptions import (
    CycleDetectedError,
    DuplicateEdgeError,
    DuplicateNodeError,
    EdgeNotFoundError,
    InvalidAttributesError,
    InvalidDateError,
    InvalidDateRangeError,
    InvalidNodeTypeError,
    InvalidRelationshipCategoryError,
    InvalidRelationshipDirectionError,
    InvalidRelationshipTypeError,
    NodeNotFoundError,
    ProvenanceError,
    SelfLoopError,
    UnverifiedRelationshipMissingProvenanceError,
)
from backend.app.services.graph.models import (
    ConfidenceTier,
    EdgeCreate,
    ExtractionMethod,
    JurisdictionCode,
    NodeCreate,
    NodeUpdate,
    NodeType,
    ProvenanceCreate,
    RelationshipCategory,
    RelationshipType,
    SubjectType,
    TemporalEvaluationResult,
    TemporalStatus,
    TemporalValidityCreate,
    VerificationStatus,
)


@pytest.fixture
def temp_db(tmp_path: Path) -> GraphEngine:
    """Fixture providing an initialized GraphEngine instance on a temporary database file."""
    db_file = tmp_path / "test_legal_kg.db"
    engine = GraphEngine(db_path=db_file)
    engine.initialize()
    yield engine
    engine.close()


# =============================================================================
# 1. Database Lifecycle & Schema Migration Tests
# =============================================================================

def test_database_initialization(temp_db: GraphEngine):
    """Verify initialization creates all tables and records schema version 2."""
    health = temp_db.health_check()
    assert health["status"] == "healthy"
    assert health["schema_version"] == CURRENT_SCHEMA_VERSION
    assert health["nodes_count"] == 0
    assert health["edges_count"] == 0
    assert temp_db.get_schema_version() == CURRENT_SCHEMA_VERSION


def test_repeated_initialization_is_idempotent(temp_db: GraphEngine):
    """Verify repeated calls to initialize() do not fail or duplicate schema rows."""
    temp_db.initialize()
    temp_db.initialize()
    assert temp_db.get_schema_version() == CURRENT_SCHEMA_VERSION


def test_connection_closure_and_reopening(tmp_path: Path):
    """Verify data persists after closing the connection and reopening."""
    db_file = tmp_path / "persist_kg.db"
    engine1 = GraphEngine(db_path=db_file)
    engine1.initialize()
    engine1.add_node(NodeCreate(
        id="act:in-patents-1970",
        node_type=NodeType.ACT,
        canonical_name="The Patents Act, 1970",
        display_name="Patents Act 1970",
        jurisdiction=JurisdictionCode.IN,
    ))
    engine1.close()

    engine2 = GraphEngine(db_path=db_file)
    engine2.initialize()
    node = engine2.get_node("act:in-patents-1970")
    assert node is not None
    assert node.display_name == "Patents Act 1970"
    engine2.close()


def test_wal_configuration(temp_db: GraphEngine):
    """Verify WAL mode is enabled on file-based databases."""
    with temp_db.connection_scope() as conn:
        cursor = conn.cursor()
        cursor.execute("PRAGMA journal_mode;")
        mode = cursor.fetchone()[0]
        assert mode.lower() == "wal"


def test_schema_migration_v1_to_v2(tmp_path: Path):
    """Verify migrating a v1 database to v2 inverts AMENDED_BY to AMENDS and removes EFFECTIVE_FROM."""
    db_file = tmp_path / "legacy_v1_kg.db"

    # 1. Manually construct a Schema v1 database
    conn = sqlite3.connect(str(db_file))
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(
        """
        CREATE TABLE kg_schema_version (version INTEGER PRIMARY KEY, applied_at DATETIME DEFAULT CURRENT_TIMESTAMP, description TEXT NOT NULL);
        INSERT INTO kg_schema_version (version, description) VALUES (1, 'Initial schema v1.0.0');

        CREATE TABLE kg_nodes (
            id TEXT PRIMARY KEY, node_type TEXT NOT NULL, canonical_name TEXT NOT NULL, display_name TEXT NOT NULL,
            jurisdiction TEXT NOT NULL, attributes_json TEXT NOT NULL DEFAULT '{}', created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE kg_edges (
            id TEXT PRIMARY KEY, source_id TEXT NOT NULL, target_id TEXT NOT NULL, relationship_type TEXT NOT NULL,
            relationship_category TEXT NOT NULL, verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (source_id) REFERENCES kg_nodes(id) ON DELETE CASCADE, FOREIGN KEY (target_id) REFERENCES kg_nodes(id) ON DELETE CASCADE
        );
        CREATE TABLE kg_provenance (
            id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, subject_type TEXT NOT NULL, corpus_document_id TEXT NOT NULL,
            document_sha256 TEXT NOT NULL, source_chunk_id TEXT NOT NULL, source_page_start INTEGER, source_page_end INTEGER,
            pinpoint_citation TEXT NOT NULL, supporting_text TEXT NOT NULL, extraction_method TEXT NOT NULL,
            verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED', verified_by TEXT NOT NULL, last_verified_at DATETIME DEFAULT CURRENT_TIMESTAMP, confidence_tier TEXT NOT NULL
        );
        CREATE TABLE kg_temporal_validity (
            id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, publication_date TEXT, enactment_date TEXT, commencement_date TEXT,
            effective_from TEXT NOT NULL, effective_until TEXT, amendment_date TEXT, supersession_date TEXT, repeal_date TEXT,
            temporal_status TEXT NOT NULL DEFAULT 'UNKNOWN', version_id TEXT, parent_version_id TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    # Insert legacy nodes and legacy edges (including AMENDED_BY and EFFECTIVE_FROM)
    conn.execute("INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction) VALUES ('act:in-amend-2023', 'ACT', 'Amendment Act 2023', 'Amend 2023', 'IN');")
    conn.execute("INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction) VALUES ('sec:in-bda-2002-s3', 'SECTION', 'Section 3', 'Section 3', 'IN');")
    # Legacy edge: Section AMENDED_BY Act
    conn.execute("INSERT INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category) VALUES ('edge:legacy-1', 'sec:in-bda-2002-s3', 'act:in-amend-2023', 'AMENDED_BY', 'STATUTORY');")
    # Legacy edge: Act EFFECTIVE_FROM Section
    conn.execute("INSERT INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category) VALUES ('edge:legacy-2', 'act:in-amend-2023', 'sec:in-bda-2002-s3', 'EFFECTIVE_FROM', 'STATUTORY');")
    conn.commit()
    conn.close()

    # 2. Open with GraphEngine and run initialize() -> triggers migration to v2
    engine = GraphEngine(db_path=db_file)
    engine.initialize()

    # 3. Verify version is 2
    assert engine.get_schema_version() == 2

    # 4. Verify AMENDED_BY was converted to canonical AMENDS (Act -> Section)
    amends_edge = engine.get_edges(source_id="act:in-amend-2023", target_id="sec:in-bda-2002-s3", relationship_type="AMENDS")
    assert len(amends_edge) == 1
    assert amends_edge[0].relationship_type == RelationshipType.AMENDS

    # 5. Verify EFFECTIVE_FROM legacy edge was safely purged
    assert len(engine.get_edges(relationship_type="EFFECTIVE_FROM")) == 0

    engine.close()


def test_migration_preserves_multiple_provenance_records(tmp_path: Path):
    """Verify that multiple provenance records attached to a legacy edge are preserved and repointed."""
    db_file = tmp_path / "legacy_multi_prov_kg.db"
    conn = sqlite3.connect(str(db_file))
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.executescript(
        """
        CREATE TABLE kg_schema_version (version INTEGER PRIMARY KEY, applied_at DATETIME DEFAULT CURRENT_TIMESTAMP, description TEXT NOT NULL);
        INSERT INTO kg_schema_version (version, description) VALUES (1, 'Initial schema v1.0.0');

        CREATE TABLE kg_nodes (
            id TEXT PRIMARY KEY, node_type TEXT NOT NULL, canonical_name TEXT NOT NULL, display_name TEXT NOT NULL,
            jurisdiction TEXT NOT NULL, attributes_json TEXT NOT NULL DEFAULT '{}', created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE kg_edges (
            id TEXT PRIMARY KEY, source_id TEXT NOT NULL, target_id TEXT NOT NULL, relationship_type TEXT NOT NULL,
            relationship_category TEXT NOT NULL, verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (source_id) REFERENCES kg_nodes(id) ON DELETE CASCADE, FOREIGN KEY (target_id) REFERENCES kg_nodes(id) ON DELETE CASCADE
        );
        CREATE TABLE kg_provenance (
            id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, subject_type TEXT NOT NULL, corpus_document_id TEXT NOT NULL,
            document_sha256 TEXT NOT NULL, source_chunk_id TEXT NOT NULL, source_page_start INTEGER, source_page_end INTEGER,
            pinpoint_citation TEXT NOT NULL, supporting_text TEXT NOT NULL, extraction_method TEXT NOT NULL,
            verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED', verified_by TEXT NOT NULL, last_verified_at DATETIME DEFAULT CURRENT_TIMESTAMP, confidence_tier TEXT NOT NULL
        );
        CREATE TABLE kg_temporal_validity (
            id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, publication_date TEXT, enactment_date TEXT, commencement_date TEXT,
            effective_from TEXT NOT NULL, effective_until TEXT, amendment_date TEXT, supersession_date TEXT, repeal_date TEXT,
            temporal_status TEXT NOT NULL DEFAULT 'UNKNOWN', version_id TEXT, parent_version_id TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.execute("INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction) VALUES ('act:in-amend-2023', 'ACT', 'Amend 2023', 'Amend 2023', 'IN');")
    conn.execute("INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction) VALUES ('sec:in-bda-2002-s3', 'SECTION', 'Section 3', 'Section 3', 'IN');")
    conn.execute("INSERT INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category) VALUES ('edge:legacy-multi-prov', 'sec:in-bda-2002-s3', 'act:in-amend-2023', 'AMENDED_BY', 'STATUTORY');")
    # Attach two distinct provenance records to edge:legacy-multi-prov
    conn.execute(
        """
        INSERT INTO kg_provenance (id, subject_id, subject_type, corpus_document_id, document_sha256, source_chunk_id, pinpoint_citation, supporting_text, extraction_method, verified_by, confidence_tier)
        VALUES ('prov:p1', 'edge:legacy-multi-prov', 'EDGE', 'doc-amend-2023', '1' * 64, 'chunk-1', 'Section 3 amendment', 'Substituted text', 'DETERMINISTIC_PARSED', 'auditor-1', 'STATUTORY_CERTAINTY');
        """
    )
    conn.execute(
        """
        INSERT INTO kg_provenance (id, subject_id, subject_type, corpus_document_id, document_sha256, source_chunk_id, pinpoint_citation, supporting_text, extraction_method, verified_by, confidence_tier)
        VALUES ('prov:p2', 'edge:legacy-multi-prov', 'EDGE', 'doc-gazette-notif', '2' * 64, 'chunk-2', 'Gazette notice', 'Commenced from date', 'HUMAN_AUDITED', 'auditor-2', 'ADMINISTRATIVE_CERTAINTY');
        """
    )
    conn.commit()
    conn.close()

    engine = GraphEngine(db_path=db_file)
    engine.initialize()

    canonical_edges = engine.get_edges(source_id="act:in-amend-2023", target_id="sec:in-bda-2002-s3", relationship_type="AMENDS")
    assert len(canonical_edges) == 1
    new_edge_id = canonical_edges[0].id

    # Verify both provenance records now attach to new_edge_id
    evidence = engine.get_subject_evidence(new_edge_id, "EDGE")
    assert len(evidence) == 2
    prov_ids = {p.id for p in evidence}
    assert prov_ids == {"prov:p1", "prov:p2"}

    engine.close()


def test_migration_handles_duplicate_canonical_edges_deterministically(tmp_path: Path):
    """Verify that multiple legacy edges inverting to the same canonical edge resolve cleanly without constraint error."""
    db_file = tmp_path / "legacy_dup_edges_kg.db"
    conn = sqlite3.connect(str(db_file))
    conn.executescript(
        """
        CREATE TABLE kg_schema_version (version INTEGER PRIMARY KEY, applied_at DATETIME DEFAULT CURRENT_TIMESTAMP, description TEXT NOT NULL);
        INSERT INTO kg_schema_version (version, description) VALUES (1, 'Initial schema v1.0.0');

        CREATE TABLE kg_nodes (
            id TEXT PRIMARY KEY, node_type TEXT NOT NULL, canonical_name TEXT NOT NULL, display_name TEXT NOT NULL,
            jurisdiction TEXT NOT NULL, attributes_json TEXT NOT NULL DEFAULT '{}', created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE kg_edges (
            id TEXT PRIMARY KEY, source_id TEXT NOT NULL, target_id TEXT NOT NULL, relationship_type TEXT NOT NULL,
            relationship_category TEXT NOT NULL, verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE kg_provenance (
            id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, subject_type TEXT NOT NULL, corpus_document_id TEXT NOT NULL,
            document_sha256 TEXT NOT NULL, source_chunk_id TEXT NOT NULL, source_page_start INTEGER, source_page_end INTEGER,
            pinpoint_citation TEXT NOT NULL, supporting_text TEXT NOT NULL, extraction_method TEXT NOT NULL,
            verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED', verified_by TEXT NOT NULL, last_verified_at DATETIME DEFAULT CURRENT_TIMESTAMP, confidence_tier TEXT NOT NULL
        );
        CREATE TABLE kg_temporal_validity (
            id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, publication_date TEXT, enactment_date TEXT, commencement_date TEXT,
            effective_from TEXT NOT NULL, effective_until TEXT, amendment_date TEXT, supersession_date TEXT, repeal_date TEXT,
            temporal_status TEXT NOT NULL DEFAULT 'UNKNOWN', version_id TEXT, parent_version_id TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.execute("INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction) VALUES ('act:in-amend-2023', 'ACT', 'Amend 2023', 'Amend 2023', 'IN');")
    conn.execute("INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction) VALUES ('sec:in-bda-2002-s3', 'SECTION', 'Section 3', 'Section 3', 'IN');")
    # Duplicate legacy edges: both say Section AMENDED_BY Act
    conn.execute("INSERT INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category) VALUES ('edge:dup-1', 'sec:in-bda-2002-s3', 'act:in-amend-2023', 'AMENDED_BY', 'STATUTORY');")
    conn.execute("INSERT INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category) VALUES ('edge:dup-2', 'sec:in-bda-2002-s3', 'act:in-amend-2023', 'AMENDED_BY', 'STATUTORY');")
    conn.execute("INSERT INTO kg_provenance (id, subject_id, subject_type, corpus_document_id, document_sha256, source_chunk_id, pinpoint_citation, supporting_text, extraction_method, verified_by, confidence_tier) VALUES ('prov:d1', 'edge:dup-1', 'EDGE', 'doc-1', '1' * 64, 'c1', 'p1', 't1', 'DETERMINISTIC_PARSED', 'v1', 'STATUTORY_CERTAINTY');")
    conn.execute("INSERT INTO kg_provenance (id, subject_id, subject_type, corpus_document_id, document_sha256, source_chunk_id, pinpoint_citation, supporting_text, extraction_method, verified_by, confidence_tier) VALUES ('prov:d2', 'edge:dup-2', 'EDGE', 'doc-2', '2' * 64, 'c2', 'p2', 't2', 'DETERMINISTIC_PARSED', 'v2', 'STATUTORY_CERTAINTY');")
    conn.commit()
    conn.close()

    engine = GraphEngine(db_path=db_file)
    engine.initialize()

    # Exactly one canonical edge stored
    canonical_edges = engine.get_edges(source_id="act:in-amend-2023", target_id="sec:in-bda-2002-s3", relationship_type="AMENDS")
    assert len(canonical_edges) == 1
    edge_id = canonical_edges[0].id

    # Both provenance records preserved on canonical edge
    evidence = engine.get_subject_evidence(edge_id, "EDGE")
    assert len(evidence) == 2

    engine.close()


def test_migration_purges_effective_from_preserves_temporal_records(tmp_path: Path):
    """Verify legacy EFFECTIVE_FROM edges and their provenance are purged while kg_temporal_validity is untouched."""
    db_file = tmp_path / "legacy_eff_from_kg.db"
    conn = sqlite3.connect(str(db_file))
    conn.executescript(
        """
        CREATE TABLE kg_schema_version (version INTEGER PRIMARY KEY, applied_at DATETIME DEFAULT CURRENT_TIMESTAMP, description TEXT NOT NULL);
        INSERT INTO kg_schema_version (version, description) VALUES (1, 'Initial schema v1.0.0');

        CREATE TABLE kg_nodes (
            id TEXT PRIMARY KEY, node_type TEXT NOT NULL, canonical_name TEXT NOT NULL, display_name TEXT NOT NULL,
            jurisdiction TEXT NOT NULL, attributes_json TEXT NOT NULL DEFAULT '{}', created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE kg_edges (
            id TEXT PRIMARY KEY, source_id TEXT NOT NULL, target_id TEXT NOT NULL, relationship_type TEXT NOT NULL,
            relationship_category TEXT NOT NULL, verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE kg_provenance (
            id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, subject_type TEXT NOT NULL, corpus_document_id TEXT NOT NULL,
            document_sha256 TEXT NOT NULL, source_chunk_id TEXT NOT NULL, source_page_start INTEGER, source_page_end INTEGER,
            pinpoint_citation TEXT NOT NULL, supporting_text TEXT NOT NULL, extraction_method TEXT NOT NULL,
            verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED', verified_by TEXT NOT NULL, last_verified_at DATETIME DEFAULT CURRENT_TIMESTAMP, confidence_tier TEXT NOT NULL
        );
        CREATE TABLE kg_temporal_validity (
            id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, publication_date TEXT, enactment_date TEXT, commencement_date TEXT,
            effective_from TEXT NOT NULL, effective_until TEXT, amendment_date TEXT, supersession_date TEXT, repeal_date TEXT,
            temporal_status TEXT NOT NULL DEFAULT 'UNKNOWN', version_id TEXT, parent_version_id TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.execute("INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction) VALUES ('act:in-bda-2002', 'ACT', 'BDA', 'BDA', 'IN');")
    conn.execute("INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction) VALUES ('date:fake-node', 'ACT', 'Fake Date', 'Fake Date', 'IN');")
    conn.execute("INSERT INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category) VALUES ('edge:eff-1', 'act:in-bda-2002', 'date:fake-node', 'EFFECTIVE_FROM', 'STATUTORY');")
    conn.execute("INSERT INTO kg_provenance (id, subject_id, subject_type, corpus_document_id, document_sha256, source_chunk_id, pinpoint_citation, supporting_text, extraction_method, verified_by, confidence_tier) VALUES ('prov:eff-1', 'edge:eff-1', 'EDGE', 'doc-1', '1' * 64, 'c1', 'p1', 't1', 'DETERMINISTIC_PARSED', 'v1', 'STATUTORY_CERTAINTY');")

    # Valid temporal record in kg_temporal_validity
    conn.execute("INSERT INTO kg_temporal_validity (id, subject_id, commencement_date, effective_from, temporal_status) VALUES ('tv:bda', 'act:in-bda-2002', '2003-04-15', '2003-04-15', 'COMMENCED');")
    conn.commit()
    conn.close()

    engine = GraphEngine(db_path=db_file)
    engine.initialize()

    # EFFECTIVE_FROM edge is gone
    assert len(engine.get_edges(relationship_type="EFFECTIVE_FROM")) == 0
    # Attached provenance is cleaned up
    assert len(engine.get_subject_evidence("edge:eff-1", "EDGE")) == 0
    # Valid temporal record is completely intact
    tv = engine.get_temporal_validity("act:in-bda-2002")
    assert tv is not None
    assert tv.commencement_date == "2003-04-15"
    assert tv.temporal_status == TemporalStatus.COMMENCED

    engine.close()


def test_post_migration_foreign_key_and_integrity_checks(tmp_path: Path):
    """Verify PRAGMA integrity_check and PRAGMA foreign_key_check pass on migrated database."""
    db_file = tmp_path / "integrity_check_kg.db"
    conn = sqlite3.connect(str(db_file))
    conn.executescript(
        """
        CREATE TABLE kg_schema_version (version INTEGER PRIMARY KEY, applied_at DATETIME DEFAULT CURRENT_TIMESTAMP, description TEXT NOT NULL);
        INSERT INTO kg_schema_version (version, description) VALUES (1, 'Initial schema v1.0.0');

        CREATE TABLE kg_nodes (
            id TEXT PRIMARY KEY, node_type TEXT NOT NULL, canonical_name TEXT NOT NULL, display_name TEXT NOT NULL,
            jurisdiction TEXT NOT NULL, attributes_json TEXT NOT NULL DEFAULT '{}', created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE kg_edges (
            id TEXT PRIMARY KEY, source_id TEXT NOT NULL, target_id TEXT NOT NULL, relationship_type TEXT NOT NULL,
            relationship_category TEXT NOT NULL, verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE kg_provenance (
            id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, subject_type TEXT NOT NULL, corpus_document_id TEXT NOT NULL,
            document_sha256 TEXT NOT NULL, source_chunk_id TEXT NOT NULL, source_page_start INTEGER, source_page_end INTEGER,
            pinpoint_citation TEXT NOT NULL, supporting_text TEXT NOT NULL, extraction_method TEXT NOT NULL,
            verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED', verified_by TEXT NOT NULL, last_verified_at DATETIME DEFAULT CURRENT_TIMESTAMP, confidence_tier TEXT NOT NULL
        );
        CREATE TABLE kg_temporal_validity (
            id TEXT PRIMARY KEY, subject_id TEXT NOT NULL, publication_date TEXT, enactment_date TEXT, commencement_date TEXT,
            effective_from TEXT NOT NULL, effective_until TEXT, amendment_date TEXT, supersession_date TEXT, repeal_date TEXT,
            temporal_status TEXT NOT NULL DEFAULT 'UNKNOWN', version_id TEXT, parent_version_id TEXT, created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        );
        """
    )
    conn.execute("INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction) VALUES ('act:in-amend-2023', 'ACT', 'Amend 2023', 'Amend 2023', 'IN');")
    conn.execute("INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction) VALUES ('sec:in-bda-2002-s3', 'SECTION', 'Section 3', 'Section 3', 'IN');")
    conn.execute("INSERT INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category) VALUES ('edge:leg-1', 'sec:in-bda-2002-s3', 'act:in-amend-2023', 'AMENDED_BY', 'STATUTORY');")
    conn.commit()
    conn.close()

    engine = GraphEngine(db_path=db_file)
    engine.initialize()

    with engine.connection_scope() as c:
        cur = c.cursor()
        cur.execute("PRAGMA foreign_key_check;")
        assert len(cur.fetchall()) == 0
        cur.execute("PRAGMA integrity_check;")
        assert cur.fetchone()[0] == "ok"

    assert engine.get_schema_version() == 2
    engine.close()


# =============================================================================
# 2. Node Operations Tests
# =============================================================================

def test_valid_node_insertion_and_retrieval(temp_db: GraphEngine):
    """Verify inserting and retrieving a valid node."""
    node = temp_db.add_node(NodeCreate(
        id="act:in-bda-2002",
        node_type=NodeType.ACT,
        canonical_name="The Biological Diversity Act, 2002",
        display_name="Biological Diversity Act 2002",
        jurisdiction=JurisdictionCode.IN,
        attributes={"year": 2002, "act_number": 18},
    ))
    assert node.id == "act:in-bda-2002"
    assert node.node_type == NodeType.ACT
    assert node.attributes["year"] == 2002

    retrieved = temp_db.get_node("act:in-bda-2002")
    assert retrieved is not None
    assert retrieved.canonical_name == "The Biological Diversity Act, 2002"
    assert temp_db.node_exists("act:in-bda-2002") is True


def test_duplicate_node_insertion_rejected(temp_db: GraphEngine):
    """Verify duplicate canonical ID insertion raises DuplicateNodeError."""
    node_create = NodeCreate(
        id="body:in-nba",
        node_type=NodeType.GOVERNING_BODY,
        canonical_name="National Biodiversity Authority",
        display_name="NBA",
        jurisdiction=JurisdictionCode.IN,
    )
    temp_db.add_node(node_create)
    with pytest.raises(DuplicateNodeError):
        temp_db.add_node(node_create)


def test_unknown_node_type_rejected(temp_db: GraphEngine):
    """Verify unknown node type raises InvalidNodeTypeError."""
    with pytest.raises(InvalidNodeTypeError):
        temp_db.add_node({
            "id": "synthetic:item-1",
            "node_type": "SYNTHETIC_UNKNOWN_TYPE",
            "canonical_name": "Unknown",
            "display_name": "Unknown",
            "jurisdiction": "IN",
        })


def test_invalid_attributes_serialization_rejected(temp_db: GraphEngine):
    """Verify un-serializable attributes raise InvalidAttributesError."""
    with pytest.raises(InvalidAttributesError):
        temp_db.add_node({
            "id": "act:in-test",
            "node_type": NodeType.ACT.value,
            "canonical_name": "Test Act",
            "display_name": "Test",
            "jurisdiction": "IN",
            "attributes": {"unserializable": object()},
        })


def test_update_node(temp_db: GraphEngine):
    """Verify updating node attributes and display properties."""
    temp_db.add_node(NodeCreate(
        id="sec:in-bda-2002-s3",
        node_type=NodeType.SECTION,
        canonical_name="Section 3",
        display_name="Section 3 Old Title",
        jurisdiction=JurisdictionCode.IN,
    ))
    updated = temp_db.update_node("sec:in-bda-2002-s3", NodeUpdate(
        display_name="Section 3 Updated Title",
        attributes={"topic": "Foreign Access Approvals"},
    ))
    assert updated.display_name == "Section 3 Updated Title"
    assert updated.attributes["topic"] == "Foreign Access Approvals"


def test_delete_node_cascades(temp_db: GraphEngine):
    """Verify deleting a node removes it and cascades properly to edges, provenance, and temporal validity."""
    temp_db.add_node(NodeCreate(
        id="act:in-dca-1940",
        node_type=NodeType.ACT,
        canonical_name="Drugs and Cosmetics Act, 1940",
        display_name="DCA 1940",
        jurisdiction=JurisdictionCode.IN,
    ))
    temp_db.add_provenance(ProvenanceCreate(
        subject_id="act:in-dca-1940",
        subject_type=SubjectType.NODE,
        corpus_document_id="doc-dca-1940",
        document_sha256="d" * 64,
        source_chunk_id="chunk_dca_01",
        pinpoint_citation="DCA 1940",
        supporting_text="Act 23 of 1940",
        verified_by="auditor",
    ))
    assert temp_db.node_exists("act:in-dca-1940") is True
    assert len(temp_db.get_subject_evidence("act:in-dca-1940", "NODE")) == 1

    temp_db.delete_node("act:in-dca-1940")
    assert temp_db.node_exists("act:in-dca-1940") is False
    assert len(temp_db.get_subject_evidence("act:in-dca-1940", "NODE")) == 0

    with pytest.raises(NodeNotFoundError):
        temp_db.delete_node("act:in-dca-1940")


# =============================================================================
# 3. Canonical AMENDS & Relationship Semantics Tests
# =============================================================================

def test_valid_directed_edge(temp_db: GraphEngine):
    """Verify creating and retrieving a valid directed relationship between existing nodes."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    edge = temp_db.add_edge(EdgeCreate(
        source_id="act:in-bda-2002",
        target_id="sec:in-bda-s3",
        relationship_type=RelationshipType.HAS_SECTION,
        relationship_category=RelationshipCategory.STATUTORY,
        verification_status=VerificationStatus.UNVERIFIED,
    ))
    assert edge.source_id == "act:in-bda-2002"
    assert edge.target_id == "sec:in-bda-s3"
    assert edge.relationship_type == RelationshipType.HAS_SECTION
    assert temp_db.edge_exists("act:in-bda-2002", "sec:in-bda-s3", RelationshipType.HAS_SECTION) is True


def test_missing_source_or_target_node_rejected(temp_db: GraphEngine):
    """Verify edge creation fails when source or target node is missing."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))

    with pytest.raises(NodeNotFoundError):
        temp_db.add_edge(EdgeCreate(
            source_id="act:in-bda-2002",
            target_id="sec:missing",
            relationship_type=RelationshipType.HAS_SECTION,
        ))

    with pytest.raises(NodeNotFoundError):
        temp_db.add_edge(EdgeCreate(
            source_id="act:missing",
            target_id="act:in-bda-2002",
            relationship_type=RelationshipType.HAS_SECTION,
        ))


def test_self_loops_forbidden(temp_db: GraphEngine):
    """Verify that self-referential edges are rejected."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))

    with pytest.raises(SelfLoopError):
        temp_db.add_edge(EdgeCreate(
            source_id="act:in-bda-2002",
            target_id="act:in-bda-2002",
            relationship_type=RelationshipType.REFERENCES,
        ))


def test_invalid_relationship_type_rejected(temp_db: GraphEngine):
    """Verify unknown relationship types raise InvalidRelationshipTypeError."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    with pytest.raises(InvalidRelationshipTypeError):
        temp_db.add_edge({
            "source_id": "act:in-bda-2002",
            "target_id": "sec:in-bda-s3",
            "relationship_type": "SYNTHETIC_UNKNOWN_RELATION",
        })


def test_relationship_domain_range_enforcement(temp_db: GraphEngine):
    """Verify domain/range constraints reject illegal node-type pairings."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="bot:curcuma-longa", node_type=NodeType.BOTANICAL_ENTITY, canonical_name="Curcuma longa", display_name="Turmeric", jurisdiction=JurisdictionCode.IN))

    # An ACT cannot HAS_SECTION pointing to a BOTANICAL_ENTITY
    with pytest.raises(InvalidRelationshipDirectionError):
        temp_db.add_edge(EdgeCreate(
            source_id="act:in-bda-2002",
            target_id="bot:curcuma-longa",
            relationship_type=RelationshipType.HAS_SECTION,
        ))


def test_duplicate_edge_rejected(temp_db: GraphEngine):
    """Verify inserting the exact same directional edge raises DuplicateEdgeError."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    edge_spec = EdgeCreate(
        source_id="act:in-bda-2002",
        target_id="sec:in-bda-s3",
        relationship_type=RelationshipType.HAS_SECTION,
        verification_status=VerificationStatus.UNVERIFIED,
    )
    temp_db.add_edge(edge_spec)
    with pytest.raises(DuplicateEdgeError):
        temp_db.add_edge(edge_spec)


def test_rejection_of_effective_from_and_amended_by_in_add_edge(temp_db: GraphEngine):
    """Verify direct edge insertion with EFFECTIVE_FROM or AMENDED_BY is rejected."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    # Reject EFFECTIVE_FROM as a relationship type
    with pytest.raises(InvalidRelationshipTypeError) as exc_eff:
        temp_db.add_edge({
            "source_id": "act:in-bda-2002",
            "target_id": "sec:in-bda-s3",
            "relationship_type": "EFFECTIVE_FROM",
        })
    assert "kg_temporal_validity" in str(exc_eff.value)

    # Reject AMENDED_BY as an edge insertion (use canonical AMENDS instead)
    with pytest.raises(InvalidRelationshipTypeError) as exc_amend:
        temp_db.add_edge({
            "source_id": "sec:in-bda-s3",
            "target_id": "act:in-bda-2002",
            "relationship_type": "AMENDED_BY",
        })
    assert "AMENDS" in str(exc_amend.value)


def test_canonical_amends_and_inverse_query(temp_db: GraphEngine):
    """Verify canonical AMENDS edge storage and inverse query traversal via AMENDED_BY."""
    temp_db.add_node(NodeCreate(id="act:in-amend-2023", node_type=NodeType.ACT, canonical_name="Amendment Act 2023", display_name="Amend 2023", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-2002-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    # Canonical storage: Amending Act AMENDS Section
    edge = temp_db.add_edge(EdgeCreate(
        source_id="act:in-amend-2023",
        target_id="sec:in-bda-2002-s3",
        relationship_type=RelationshipType.AMENDS,
        verification_status=VerificationStatus.UNVERIFIED,
    ))
    assert edge.source_id == "act:in-amend-2023"
    assert edge.target_id == "sec:in-bda-2002-s3"
    assert edge.relationship_type == RelationshipType.AMENDS

    # Query amendments to Section 3 via get_amendments helper
    amendments = temp_db.get_amendments("sec:in-bda-2002-s3")
    assert len(amendments) == 1
    amending_node, amend_edge = amendments[0]
    assert amending_node.id == "act:in-amend-2023"
    assert amend_edge.relationship_type == RelationshipType.AMENDS

    # Query neighbors of Section 3 with virtual filter "AMENDED_BY"
    neighbors = temp_db.get_neighbors("sec:in-bda-2002-s3", relationship_types=["AMENDED_BY"])
    assert len(neighbors) == 1
    assert neighbors[0].node.id == "act:in-amend-2023"
    assert neighbors[0].direction == "incoming"


def test_structural_cycle_detection(temp_db: GraphEngine):
    """Verify adding hierarchical edge that creates a cycle raises CycleDetectedError."""
    temp_db.add_node(NodeCreate(id="rule:bdr-2024-r14", node_type=NodeType.RULE, canonical_name="Rule 14 2024", display_name="2024 Rule 14", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="rule:bdr-2004-r14", node_type=NodeType.RULE, canonical_name="Rule 14 2004", display_name="2004 Rule 14", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="rule:bdr-pre-r14", node_type=NodeType.RULE, canonical_name="Pre-2004 Rule 14", display_name="Pre-2004 Rule 14", jurisdiction=JurisdictionCode.IN))

    temp_db.add_edge(EdgeCreate(source_id="rule:bdr-2024-r14", target_id="rule:bdr-2004-r14", relationship_type=RelationshipType.SUPERSEDES, verification_status=VerificationStatus.UNVERIFIED))
    temp_db.add_edge(EdgeCreate(source_id="rule:bdr-2004-r14", target_id="rule:bdr-pre-r14", relationship_type=RelationshipType.SUPERSEDES, verification_status=VerificationStatus.UNVERIFIED))

    # Cycle attempt: Pre-2004 Rule supersedes 2024 Rule
    with pytest.raises(CycleDetectedError):
        temp_db.add_edge(EdgeCreate(
            source_id="rule:bdr-pre-r14",
            target_id="rule:bdr-2024-r14",
            relationship_type=RelationshipType.SUPERSEDES,
        ))


# =============================================================================
# 4. Polymorphic Provenance & Referential Integrity Tests
# =============================================================================

def test_provenance_node_and_edge_referential_integrity(temp_db: GraphEngine):
    """Verify provenance referential integrity for NODE and EDGE subject types."""
    temp_db.add_node(NodeCreate(id="sec:in-bda-2002-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="rule:bdr-2004-r14", node_type=NodeType.RULE, canonical_name="Rule 14", display_name="Rule 14", jurisdiction=JurisdictionCode.IN))

    edge = temp_db.add_edge(EdgeCreate(
        source_id="sec:in-bda-2002-s3",
        target_id="rule:bdr-2004-r14",
        relationship_type=RelationshipType.REFERENCES,
        verification_status=VerificationStatus.UNVERIFIED,
    ))

    # 1. Attach valid provenance to NODE
    prov_node = temp_db.add_provenance(ProvenanceCreate(
        subject_id="sec:in-bda-2002-s3",
        subject_type=SubjectType.NODE,
        corpus_document_id="doc-bda",
        document_sha256="a" * 64,
        source_chunk_id="chunk_01",
        pinpoint_citation="Section 3",
        supporting_text="Certain persons not to undertake activities",
        verified_by="auditor",
    ))
    assert prov_node.subject_id == "sec:in-bda-2002-s3"

    # 2. Attach valid provenance to EDGE
    prov_edge = temp_db.add_provenance(ProvenanceCreate(
        subject_id=edge.id,
        subject_type=SubjectType.EDGE,
        corpus_document_id="doc-bdr",
        document_sha256="b" * 64,
        source_chunk_id="chunk_02",
        pinpoint_citation="Rule 14 read with Section 3",
        supporting_text="Rule 14 operationalizes Section 3",
        verified_by="auditor",
    ))
    assert prov_edge.subject_id == edge.id

    # 3. Reject attaching NODE provenance to nonexistent node
    with pytest.raises(NodeNotFoundError):
        temp_db.add_provenance(ProvenanceCreate(
            subject_id="sec:nonexistent",
            subject_type=SubjectType.NODE,
            corpus_document_id="doc-bda",
            document_sha256="c" * 64,
            source_chunk_id="chunk_03",
            pinpoint_citation="Pinpoint",
            supporting_text="Text",
            verified_by="auditor",
        ))

    # 4. Reject attaching EDGE provenance to nonexistent edge
    with pytest.raises(EdgeNotFoundError):
        temp_db.add_provenance(ProvenanceCreate(
            subject_id="edge:nonexistent->HAS_SECTION->fake",
            subject_type=SubjectType.EDGE,
            corpus_document_id="doc-bda",
            document_sha256="d" * 64,
            source_chunk_id="chunk_04",
            pinpoint_citation="Pinpoint",
            supporting_text="Text",
            verified_by="auditor",
        ))


def test_atomic_verified_edge_and_provenance_insertion(temp_db: GraphEngine):
    """Verify inserting verified edge with co-provided provenance executes atomically."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    prov_payload = {
        "corpus_document_id": "doc-bda-2002",
        "document_sha256": "e" * 64,
        "source_chunk_id": "chunk_sec3",
        "pinpoint_citation": "Section 3, BDA 2002",
        "supporting_text": "Statutory enactment text",
        "verified_by": "test_suite",
    }

    edge = temp_db.add_edge(
        EdgeCreate(
            source_id="act:in-bda-2002",
            target_id="sec:in-bda-s3",
            relationship_type=RelationshipType.HAS_SECTION,
            verification_status=VerificationStatus.VERIFIED,
        ),
        provenance_data=prov_payload,
        require_provenance_for_verified=True,
    )
    assert edge.verification_status == VerificationStatus.VERIFIED

    # Check evidence was attached to the edge
    evidence = temp_db.get_subject_evidence(edge.id, "EDGE")
    assert len(evidence) == 1
    assert evidence[0].corpus_document_id == "doc-bda-2002"


def test_edge_deletion_cascades_provenance(temp_db: GraphEngine):
    """Verify deleting an edge removes attached edge provenance."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    edge = temp_db.add_edge(EdgeCreate(
        source_id="act:in-bda-2002",
        target_id="sec:in-bda-s3",
        relationship_type=RelationshipType.HAS_SECTION,
        verification_status=VerificationStatus.UNVERIFIED,
    ))
    temp_db.add_provenance(ProvenanceCreate(
        subject_id=edge.id,
        subject_type=SubjectType.EDGE,
        corpus_document_id="doc-bda",
        document_sha256="f" * 64,
        source_chunk_id="chunk_sec3",
        pinpoint_citation="Pinpoint",
        supporting_text="Text",
        verified_by="auditor",
    ))
    assert len(temp_db.get_subject_evidence(edge.id, "EDGE")) == 1

    temp_db.delete_edge(edge.id)
    assert len(temp_db.get_subject_evidence(edge.id, "EDGE")) == 0


def test_multiple_provenance_records(temp_db: GraphEngine):
    """Verify multiple independent provenance citations can attach to a single node or edge."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))

    temp_db.add_provenance(ProvenanceCreate(
        subject_id="act:in-bda-2002",
        subject_type=SubjectType.NODE,
        corpus_document_id="doc-bda-2002",
        document_sha256="a" * 64,
        source_chunk_id="chunk_01",
        pinpoint_citation="Preamble, BDA 2002",
        supporting_text="An Act to provide for conservation...",
        verified_by="auditor-1",
    ))
    temp_db.add_provenance(ProvenanceCreate(
        subject_id="act:in-bda-2002",
        subject_type=SubjectType.NODE,
        corpus_document_id="doc-gazette-notif",
        document_sha256="b" * 64,
        source_chunk_id="chunk_02",
        pinpoint_citation="Notification S.O. 497(E)",
        supporting_text="Ministry of Environment notification",
        verified_by="auditor-2",
    ))
    evidence = temp_db.get_subject_evidence("act:in-bda-2002", "NODE")
    assert len(evidence) == 2


def test_invalid_sha256_format_rejected(temp_db: GraphEngine):
    """Verify invalid SHA-256 hash length or format raises ProvenanceError."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))

    with pytest.raises(ProvenanceError):
        temp_db.add_provenance({
            "subject_id": "act:in-bda-2002",
            "subject_type": "NODE",
            "corpus_document_id": "doc-bda",
            "document_sha256": "invalid_short_hash",
            "source_chunk_id": "chunk_01",
            "pinpoint_citation": "Pinpoint",
            "supporting_text": "Text",
            "verified_by": "auditor",
        })


def test_invalid_page_range_rejected(temp_db: GraphEngine):
    """Verify source_page_end < source_page_start raises ProvenanceError."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))

    with pytest.raises(ProvenanceError):
        temp_db.add_provenance({
            "subject_id": "act:in-bda-2002",
            "subject_type": "NODE",
            "corpus_document_id": "doc-bda",
            "document_sha256": "a" * 64,
            "source_chunk_id": "chunk_01",
            "source_page_start": 10,
            "source_page_end": 5,  # Invalid: end < start
            "pinpoint_citation": "Pinpoint",
            "supporting_text": "Text",
            "verified_by": "auditor",
        })


def test_verified_edge_requires_qualifying_provenance(temp_db: GraphEngine):
    """Verify adding an edge with verification_status=VERIFIED without provenance raises error when required."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    with pytest.raises(UnverifiedRelationshipMissingProvenanceError):
        temp_db.add_edge(
            EdgeCreate(
                source_id="act:in-bda-2002",
                target_id="sec:in-bda-s3",
                relationship_type=RelationshipType.HAS_SECTION,
                verification_status=VerificationStatus.VERIFIED,
            ),
            require_provenance_for_verified=True,
        )


def test_unverified_relationship_with_evidence(temp_db: GraphEngine):
    """Verify an UNVERIFIED relationship can still hold provisional evidence."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    edge = temp_db.add_edge(EdgeCreate(
        source_id="act:in-bda-2002",
        target_id="sec:in-bda-s3",
        relationship_type=RelationshipType.HAS_SECTION,
        verification_status=VerificationStatus.UNVERIFIED,
    ))
    temp_db.add_provenance(ProvenanceCreate(
        subject_id=edge.id,
        subject_type=SubjectType.EDGE,
        corpus_document_id="doc-bda",
        document_sha256="c" * 64,
        source_chunk_id="chunk_01",
        pinpoint_citation="Section 3",
        supporting_text="Unverified draft excerpt",
        verification_status=VerificationStatus.UNVERIFIED,
        verified_by="parser_draft",
    ))
    evidence = temp_db.get_subject_evidence(edge.id, "EDGE")
    assert len(evidence) == 1
    assert evidence[0].verification_status == VerificationStatus.UNVERIFIED


# =============================================================================
# 5. Temporal Validity & 9 Lifecycle Semantics Tests
# =============================================================================

def test_temporal_case_1_enacted_uncommenced_act(temp_db: GraphEngine):
    """Case 1: An enacted but uncommenced Act evaluates to UNKNOWN (safe abstention; not proven inactive)."""
    temp_db.add_node(NodeCreate(id="act:enacted-only", node_type=NodeType.ACT, canonical_name="Uncommenced Act", display_name="Uncommenced", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="act:enacted-only",
        enactment_date="2026-01-01",
        commencement_date=None,  # Not commenced
        effective_from="2026-01-01",
        temporal_status=TemporalStatus.ENACTED,
    ))
    assert temp_db.evaluate_temporal_status("act:enacted-only", "2026-06-01") == TemporalEvaluationResult.UNKNOWN
    assert temp_db.is_active_as_of("act:enacted-only", "2026-06-01") is False


def test_temporal_case_2_future_commencement(temp_db: GraphEngine):
    """Case 2: A future commencement date is INACTIVE before that date, ACTIVE on/after."""
    temp_db.add_node(NodeCreate(id="act:future-commence", node_type=NodeType.ACT, canonical_name="Future Act", display_name="Future", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="act:future-commence",
        enactment_date="2026-01-01",
        commencement_date="2027-01-01",
        effective_from="2027-01-01",
        temporal_status=TemporalStatus.ENACTED,
    ))
    assert temp_db.evaluate_temporal_status("act:future-commence", "2026-11-04") == TemporalEvaluationResult.INACTIVE
    assert temp_db.is_active_as_of("act:future-commence", "2026-11-04") is False
    assert temp_db.evaluate_temporal_status("act:future-commence", "2027-01-02") == TemporalEvaluationResult.ACTIVE
    assert temp_db.is_active_as_of("act:future-commence", "2027-01-02") is True


def test_temporal_case_3_act_with_amended_sections(temp_db: GraphEngine):
    """Case 3: An Act with some amended sections remains ACTIVE as the parent statute."""
    temp_db.add_node(NodeCreate(id="act:parent-bda", node_type=NodeType.ACT, canonical_name="Parent BDA Act", display_name="Parent BDA", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="act:parent-bda",
        commencement_date="2003-04-15",
        effective_from="2003-04-15",
        temporal_status=TemporalStatus.AMENDED,  # Modified by 2023 amendment, but parent remains active
    ))
    assert temp_db.evaluate_temporal_status("act:parent-bda", "2024-01-01") == TemporalEvaluationResult.ACTIVE
    assert temp_db.is_active_as_of("act:parent-bda", "2024-01-01") is True


def test_temporal_case_4_substituted_section(temp_db: GraphEngine):
    """Case 4: A Section substituted by amendment is ACTIVE historically before cutoff, INACTIVE thereafter."""
    # Pre-amendment section version (substituted on 2023-08-03)
    temp_db.add_node(NodeCreate(id="sec:sec3-pre-2023", node_type=NodeType.SECTION, canonical_name="Section 3 (Pre-2023)", display_name="Section 3 Pre-2023", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="sec:sec3-pre-2023",
        commencement_date="2003-04-15",
        effective_from="2003-04-15",
        effective_until="2023-08-03",
        amendment_date="2023-08-03",
        temporal_status=TemporalStatus.AMENDED,
    ))
    # Active historically in 2020
    assert temp_db.evaluate_temporal_status("sec:sec3-pre-2023", "2020-01-01") == TemporalEvaluationResult.ACTIVE
    assert temp_db.is_active_as_of("sec:sec3-pre-2023", "2020-01-01") is True
    # Inactive post-amendment in 2024
    assert temp_db.evaluate_temporal_status("sec:sec3-pre-2023", "2024-01-01") == TemporalEvaluationResult.INACTIVE
    assert temp_db.is_active_as_of("sec:sec3-pre-2023", "2024-01-01") is False


def test_temporal_case_5_superseded_rule(temp_db: GraphEngine):
    """Case 5: A superseded Rule was ACTIVE historically, INACTIVE post-supersession."""
    temp_db.add_node(NodeCreate(id="rule:bdr-old", node_type=NodeType.RULE, canonical_name="Old Rule", display_name="Old Rule", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="rule:bdr-old",
        commencement_date="2004-04-15",
        effective_from="2004-04-15",
        effective_until="2023-08-03",
        supersession_date="2023-08-03",
        temporal_status=TemporalStatus.SUPERSEDED,
    ))
    assert temp_db.evaluate_temporal_status("rule:bdr-old", "2021-01-01") == TemporalEvaluationResult.ACTIVE
    assert temp_db.is_active_as_of("rule:bdr-old", "2021-01-01") is True
    assert temp_db.evaluate_temporal_status("rule:bdr-old", "2024-01-01") == TemporalEvaluationResult.INACTIVE
    assert temp_db.is_active_as_of("rule:bdr-old", "2024-01-01") is False


def test_temporal_case_6_repealed_provision(temp_db: GraphEngine):
    """Case 6: A repealed provision was ACTIVE historically, INACTIVE post-repeal."""
    temp_db.add_node(NodeCreate(id="sec:repealed-sec", node_type=NodeType.SECTION, canonical_name="Repealed Section", display_name="Repealed", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="sec:repealed-sec",
        commencement_date="1995-01-01",
        effective_from="1995-01-01",
        repeal_date="2020-01-01",
        temporal_status=TemporalStatus.REPEALED,
    ))
    assert temp_db.evaluate_temporal_status("sec:repealed-sec", "2015-06-01") == TemporalEvaluationResult.ACTIVE
    assert temp_db.is_active_as_of("sec:repealed-sec", "2015-06-01") is True
    assert temp_db.evaluate_temporal_status("sec:repealed-sec", "2021-01-01") == TemporalEvaluationResult.INACTIVE
    assert temp_db.is_active_as_of("sec:repealed-sec", "2021-01-01") is False


def test_temporal_case_7_unknown_commencement(temp_db: GraphEngine):
    """Case 7: An instrument with UNKNOWN status evaluates to UNKNOWN."""
    temp_db.add_node(NodeCreate(id="inst:unknown-inst", node_type=NodeType.LEGAL_INSTRUMENT, canonical_name="Unknown Inst", display_name="Unknown", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="inst:unknown-inst",
        effective_from="2010-01-01",
        temporal_status=TemporalStatus.UNKNOWN,
    ))
    assert temp_db.evaluate_temporal_status("inst:unknown-inst", "2024-01-01") == TemporalEvaluationResult.UNKNOWN
    assert temp_db.is_active_as_of("inst:unknown-inst", "2024-01-01") is False


def test_temporal_case_8_pre_and_post_amendment_queries(temp_db: GraphEngine):
    """Case 8: Post-amendment substituted provision is INACTIVE before amendment date, ACTIVE thereafter."""
    temp_db.add_node(NodeCreate(id="sec:sec3-amended-2023", node_type=NodeType.SECTION, canonical_name="Section 3 (2023)", display_name="Section 3 2023", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="sec:sec3-amended-2023",
        commencement_date="2023-08-03",
        effective_from="2023-08-03",
        temporal_status=TemporalStatus.ACTIVE,
    ))
    # Before amendment came into force
    assert temp_db.evaluate_temporal_status("sec:sec3-amended-2023", "2020-01-01") == TemporalEvaluationResult.INACTIVE
    assert temp_db.is_active_as_of("sec:sec3-amended-2023", "2020-01-01") is False
    # After amendment came into force
    assert temp_db.evaluate_temporal_status("sec:sec3-amended-2023", "2024-01-01") == TemporalEvaluationResult.ACTIVE
    assert temp_db.is_active_as_of("sec:sec3-amended-2023", "2024-01-01") is True


def test_temporal_case_9_incomplete_conflicting_evidence(temp_db: GraphEngine):
    """Case 9: Missing or unverified temporal evidence evaluates to UNKNOWN."""
    temp_db.add_node(NodeCreate(id="sec:no-temporal", node_type=NodeType.SECTION, canonical_name="No Temporal", display_name="No Temporal", jurisdiction=JurisdictionCode.IN))
    # No temporal record set at all
    assert temp_db.evaluate_temporal_status("sec:no-temporal", "2024-01-01") == TemporalEvaluationResult.UNKNOWN
    assert temp_db.is_active_as_of("sec:no-temporal", "2024-01-01") is False


def test_temporal_tri_state_evaluation_outcomes(temp_db: GraphEngine):
    """Comprehensive verification of ACTIVE, INACTIVE, and UNKNOWN outcomes across statutory scenarios."""
    # 1. Commenced and in force -> ACTIVE
    temp_db.add_node(NodeCreate(id="sec:active-prov", node_type=NodeType.SECTION, canonical_name="Active Provision", display_name="Active", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="sec:active-prov",
        commencement_date="2010-01-01",
        effective_from="2010-01-01",
        temporal_status=TemporalStatus.ACTIVE,
    ))
    assert temp_db.evaluate_temporal_status("sec:active-prov", "2020-01-01") == TemporalEvaluationResult.ACTIVE

    # 2. Before known commencement -> INACTIVE
    assert temp_db.evaluate_temporal_status("sec:active-prov", "2005-01-01") == TemporalEvaluationResult.INACTIVE

    # 3. Conflicting commencement evidence (effective_until < effective_from inserted directly) -> UNKNOWN
    temp_db.add_node(NodeCreate(id="sec:conflict-dates", node_type=NodeType.SECTION, canonical_name="Conflict Provision", display_name="Conflict", jurisdiction=JurisdictionCode.IN))
    with temp_db.connection_scope() as conn:
        conn.execute(
            """
            INSERT INTO kg_temporal_validity (id, subject_id, commencement_date, effective_from, effective_until, temporal_status)
            VALUES ('tv:conflict', 'sec:conflict-dates', '2020-01-01', '2020-01-01', '2015-01-01', 'ACTIVE');
            """
        )
    assert temp_db.evaluate_temporal_status("sec:conflict-dates", "2018-01-01") == TemporalEvaluationResult.UNKNOWN
    assert temp_db.is_active_as_of("sec:conflict-dates", "2018-01-01") is False

    # 4. Known supersession evaluated separately: predecessor vs successor
    temp_db.add_node(NodeCreate(id="rule:pred-2004", node_type=NodeType.RULE, canonical_name="Predecessor Rule", display_name="Pred Rule", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="rule:pred-2004",
        commencement_date="2004-04-15",
        effective_from="2004-04-15",
        effective_until="2024-04-01",
        supersession_date="2024-04-01",
        temporal_status=TemporalStatus.SUPERSEDED,
    ))
    temp_db.add_node(NodeCreate(id="rule:succ-2024", node_type=NodeType.RULE, canonical_name="Successor Rule", display_name="Succ Rule", jurisdiction=JurisdictionCode.IN))
    temp_db.set_temporal_validity(TemporalValidityCreate(
        subject_id="rule:succ-2024",
        commencement_date="2024-04-01",
        effective_from="2024-04-01",
        temporal_status=TemporalStatus.ACTIVE,
    ))
    # In 2015: predecessor is ACTIVE, successor is INACTIVE
    assert temp_db.evaluate_temporal_status("rule:pred-2004", "2015-01-01") == TemporalEvaluationResult.ACTIVE
    assert temp_db.evaluate_temporal_status("rule:succ-2024", "2015-01-01") == TemporalEvaluationResult.INACTIVE
    # In 2025: predecessor is INACTIVE, successor is ACTIVE
    assert temp_db.evaluate_temporal_status("rule:pred-2004", "2025-01-01") == TemporalEvaluationResult.INACTIVE
    assert temp_db.evaluate_temporal_status("rule:succ-2024", "2025-01-01") == TemporalEvaluationResult.ACTIVE


def test_invalid_date_format_rejected(temp_db: GraphEngine):
    """Verify non-ISO-8601 date format strings raise InvalidDateError."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))

    with pytest.raises(InvalidDateError):
        temp_db.set_temporal_validity({
            "subject_id": "act:in-bda-2002",
            "effective_from": "15-04-2004",  # DD-MM-YYYY format instead of YYYY-MM-DD
        })


def test_invalid_date_range_rejected(temp_db: GraphEngine):
    """Verify effective_until < effective_from raises InvalidDateRangeError in Pydantic validation."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))

    with pytest.raises(InvalidDateRangeError):
        temp_db.set_temporal_validity(TemporalValidityCreate(
            subject_id="act:in-bda-2002",
            effective_from="2024-01-01",
            effective_until="2020-01-01",  # Invalid: until < from
        ))


# =============================================================================
# 6. Traversal & Path Discovery Tests
# =============================================================================

def test_one_hop_neighbors_directional(temp_db: GraphEngine):
    """Verify 1-hop outgoing, incoming, and bidirectional neighbor traversal."""
    temp_db.add_node(NodeCreate(id="act:in-patents-1970", node_type=NodeType.ACT, canonical_name="Patents Act", display_name="Patents Act", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-patents-1970-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="rule:in-patent-rules-2003-r13", node_type=NodeType.RULE, canonical_name="Rule 13", display_name="Rule 13", jurisdiction=JurisdictionCode.IN))

    temp_db.add_edge(EdgeCreate(source_id="act:in-patents-1970", target_id="sec:in-patents-1970-s3", relationship_type=RelationshipType.HAS_SECTION, verification_status=VerificationStatus.UNVERIFIED))
    temp_db.add_edge(EdgeCreate(source_id="act:in-patents-1970", target_id="rule:in-patent-rules-2003-r13", relationship_type=RelationshipType.IMPLEMENTED_BY, verification_status=VerificationStatus.UNVERIFIED))

    out_neighbors = temp_db.get_neighbors("act:in-patents-1970", direction="outgoing")
    assert len(out_neighbors) == 2

    in_neighbors = temp_db.get_neighbors("sec:in-patents-1970-s3", direction="incoming")
    assert len(in_neighbors) == 1
    assert in_neighbors[0].node.id == "act:in-patents-1970"


def test_two_hop_traversal_and_find_path(temp_db: GraphEngine):
    """Verify 2-hop traversal and shortest path discovery."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA 2002", display_name="BDA 2002", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-2002-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="subsec:in-bda-2002-s3(2)", node_type=NodeType.SUBSECTION, canonical_name="Section 3(2)", display_name="Section 3(2)", jurisdiction=JurisdictionCode.IN))

    temp_db.add_edge(EdgeCreate(source_id="act:in-bda-2002", target_id="sec:in-bda-2002-s3", relationship_type=RelationshipType.HAS_SECTION, verification_status=VerificationStatus.UNVERIFIED))
    temp_db.add_edge(EdgeCreate(source_id="sec:in-bda-2002-s3", target_id="subsec:in-bda-2002-s3(2)", relationship_type=RelationshipType.HAS_SUBSECTION, verification_status=VerificationStatus.UNVERIFIED))

    path = temp_db.find_path("act:in-bda-2002", "subsec:in-bda-2002-s3(2)", max_depth=2)
    assert path is not None
    assert len(path) == 3

    trav = temp_db.traverse("act:in-bda-2002", max_depth=2)
    assert len(trav.nodes) == 3
    assert "subsec:in-bda-2002-s3(2)" in trav.nodes


def test_traversal_jurisdiction_filtering(temp_db: GraphEngine):
    """Verify traversal filters out nodes outside requested jurisdiction."""
    temp_db.add_node(NodeCreate(id="act:in-patents-1970", node_type=NodeType.ACT, canonical_name="Patents Act", display_name="Patents Act", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="inst:trips-1994", node_type=NodeType.LEGAL_INSTRUMENT, canonical_name="TRIPS Agreement", display_name="TRIPS", jurisdiction=JurisdictionCode.INTL))

    temp_db.add_edge(EdgeCreate(source_id="act:in-patents-1970", target_id="inst:trips-1994", relationship_type=RelationshipType.REFERENCES, verification_status=VerificationStatus.UNVERIFIED))

    trav_in = temp_db.traverse("act:in-patents-1970", max_depth=1, jurisdiction="IN")
    assert "inst:trips-1994" not in trav_in.nodes


def test_traversal_filtering_and_max_depth(temp_db: GraphEngine):
    """Verify traversal respects max_depth and status filters."""
    temp_db.add_node(NodeCreate(id="act:root", node_type=NodeType.ACT, canonical_name="Root Act", display_name="Root", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:s1", node_type=NodeType.SECTION, canonical_name="Section 1", display_name="S1", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="subsec:sub1", node_type=NodeType.SUBSECTION, canonical_name="Subsection 1", display_name="Sub1", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="clause:c1", node_type=NodeType.CLAUSE, canonical_name="Clause 1", display_name="C1", jurisdiction=JurisdictionCode.IN))

    temp_db.add_edge(EdgeCreate(source_id="act:root", target_id="sec:s1", relationship_type=RelationshipType.HAS_SECTION, verification_status=VerificationStatus.UNVERIFIED))
    temp_db.add_edge(EdgeCreate(source_id="sec:s1", target_id="subsec:sub1", relationship_type=RelationshipType.HAS_SUBSECTION, verification_status=VerificationStatus.UNVERIFIED))
    temp_db.add_edge(EdgeCreate(source_id="subsec:sub1", target_id="clause:c1", relationship_type=RelationshipType.HAS_CLAUSE, verification_status=VerificationStatus.UNVERIFIED))

    # max_depth = 1 from Root should only discover S1
    t1 = temp_db.traverse("act:root", max_depth=1)
    assert "sec:s1" in t1.nodes
    assert "subsec:sub1" not in t1.nodes

    # max_depth = 2 should discover S1 and Sub1, but not C1
    t2 = temp_db.traverse("act:root", max_depth=2)
    assert "subsec:sub1" in t2.nodes
    assert "clause:c1" not in t2.nodes


def test_virtual_amended_by_traversal_and_find_path(temp_db: GraphEngine):
    """Verify virtual AMENDED_BY works in traverse() and find_path() across directions."""
    temp_db.add_node(NodeCreate(id="act:in-amend-2023", node_type=NodeType.ACT, canonical_name="Amend Act 2023", display_name="Amend 2023", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-2002-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    # Canonical storage: Amending Act AMENDS Section
    temp_db.add_edge(EdgeCreate(
        source_id="act:in-amend-2023",
        target_id="sec:in-bda-2002-s3",
        relationship_type=RelationshipType.AMENDS,
        verification_status=VerificationStatus.UNVERIFIED,
    ))

    # 1. find_path from Section to Amending Act via virtual AMENDED_BY
    path_virtual = temp_db.find_path("sec:in-bda-2002-s3", "act:in-amend-2023", relationship_types=["AMENDED_BY"])
    assert path_virtual is not None
    assert len(path_virtual) == 2
    assert path_virtual[0].node.id == "sec:in-bda-2002-s3"
    assert path_virtual[1].node.id == "act:in-amend-2023"

    # 2. find_path from Amending Act to Section via canonical AMENDS
    path_canonical = temp_db.find_path("act:in-amend-2023", "sec:in-bda-2002-s3", relationship_types=["AMENDS"])
    assert path_canonical is not None
    assert len(path_canonical) == 2
    assert path_canonical[1].node.id == "sec:in-bda-2002-s3"

    # 3. traverse from Section via virtual AMENDED_BY
    trav_amended = temp_db.traverse("sec:in-bda-2002-s3", max_depth=1, relationship_types=["AMENDED_BY"])
    assert "act:in-amend-2023" in trav_amended.nodes

    # 4. get_neighbors from Section with direction='outgoing' and relationship_types=['AMENDED_BY']
    out_neighbors = temp_db.get_neighbors("sec:in-bda-2002-s3", direction="outgoing", relationship_types=["AMENDED_BY"])
    assert len(out_neighbors) == 1
    assert out_neighbors[0].node.id == "act:in-amend-2023"
    assert out_neighbors[0].direction == "outgoing"


def test_multiple_amendments_traversal_and_path(temp_db: GraphEngine):
    """Verify multiple amending enactments targeting the same section are all discovered without duplicates or false cycles."""
    temp_db.add_node(NodeCreate(id="sec:in-bda-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="notif:in-amend-2012", node_type=NodeType.NOTIFICATION, canonical_name="Amend Notif 2012", display_name="Notif 2012", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="act:in-amend-2023", node_type=NodeType.ACT, canonical_name="Amend Act 2023", display_name="Act 2023", jurisdiction=JurisdictionCode.IN))

    # Two separate amending instruments AMEND Section 3
    temp_db.add_edge(EdgeCreate(source_id="notif:in-amend-2012", target_id="sec:in-bda-s3", relationship_type=RelationshipType.AMENDS, verification_status=VerificationStatus.UNVERIFIED))
    temp_db.add_edge(EdgeCreate(source_id="act:in-amend-2023", target_id="sec:in-bda-s3", relationship_type=RelationshipType.AMENDS, verification_status=VerificationStatus.UNVERIFIED))

    # Both amending instruments returned by get_amendments
    amendments = temp_db.get_amendments("sec:in-bda-s3")
    assert len(amendments) == 2
    amending_ids = {node.id for node, _ in amendments}
    assert amending_ids == {"notif:in-amend-2012", "act:in-amend-2023"}

    # Both amending instruments discovered via traverse with AMENDED_BY
    trav = temp_db.traverse("sec:in-bda-s3", max_depth=1, relationship_types=["AMENDED_BY"])
    assert "notif:in-amend-2012" in trav.nodes
    assert "act:in-amend-2023" in trav.nodes

    # Both found via get_neighbors with AMENDED_BY
    neighbors = temp_db.get_neighbors("sec:in-bda-s3", relationship_types=["AMENDED_BY"])
    assert len(neighbors) == 2


def test_no_false_paths_due_to_inverse_expansion(temp_db: GraphEngine):
    """Verify that specifying canonical relationship type in wrong direction does not synthesize false paths."""
    temp_db.add_node(NodeCreate(id="act:in-amend-2023", node_type=NodeType.ACT, canonical_name="Amend Act 2023", display_name="Amend 2023", jurisdiction=JurisdictionCode.IN))
    temp_db.add_node(NodeCreate(id="sec:in-bda-s3", node_type=NodeType.SECTION, canonical_name="Section 3", display_name="Section 3", jurisdiction=JurisdictionCode.IN))

    # Amending Act AMENDS Section
    temp_db.add_edge(EdgeCreate(source_id="act:in-amend-2023", target_id="sec:in-bda-s3", relationship_type=RelationshipType.AMENDS, verification_status=VerificationStatus.UNVERIFIED))

    # Asking for outgoing AMENDS from Section 3 must return None (Section does NOT amend Act)
    path = temp_db.find_path("sec:in-bda-s3", "act:in-amend-2023", direction="outgoing", relationship_types=["AMENDS"])
    assert path is None


# =============================================================================
# 7. Transaction & Concurrency Tests
# =============================================================================

def test_atomic_multi_node_and_edge_insertion(temp_db: GraphEngine):
    """Verify inserting multiple nodes and edges within a single transaction succeeds atomically."""
    with temp_db.transaction() as conn:
        for i in range(5):
            conn.execute(
                "INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction, attributes_json) "
                "VALUES (?, ?, ?, ?, ?, ?);",
                (f"sec:atomic-s{i}", "SECTION", f"Section {i}", f"S{i}", "IN", "{}"),
            )
        for i in range(4):
            conn.execute(
                "INSERT INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category, verification_status) "
                "VALUES (?, ?, ?, 'REFERENCES', 'DOCUMENTARY', 'UNVERIFIED');",
                (f"edge:atomic-{i}->{i+1}", f"sec:atomic-s{i}", f"sec:atomic-s{i+1}"),
            )

    for i in range(5):
        assert temp_db.node_exists(f"sec:atomic-s{i}") is True

def test_transaction_rollback_on_failure(temp_db: GraphEngine):
    """Verify multi-operation transaction rolls back completely if an error occurs."""
    temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA 2002", display_name="BDA", jurisdiction=JurisdictionCode.IN))

    with pytest.raises(DuplicateNodeError):
        with temp_db.transaction() as conn:
            conn.execute(
                "INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction, attributes_json) "
                "VALUES (?, ?, ?, ?, ?, ?);",
                ("sec:valid-s1", "SECTION", "Section 1", "Section 1", "IN", "{}"),
            )
            # Duplicate insert crashes transaction
            temp_db.add_node(NodeCreate(id="act:in-bda-2002", node_type=NodeType.ACT, canonical_name="BDA", display_name="BDA", jurisdiction=JurisdictionCode.IN))

    assert temp_db.node_exists("sec:valid-s1") is False


def test_concurrent_connections_threaded(tmp_path: Path):
    """Verify multiple concurrent threads can query without database lock failure."""
    db_file = tmp_path / "concurrent_kg.db"
    engine = GraphEngine(db_path=db_file)
    engine.initialize()

    for i in range(50):
        engine.add_node(NodeCreate(
            id=f"sec:sec-{i}",
            node_type=NodeType.SECTION,
            canonical_name=f"Section {i}",
            display_name=f"Section {i}",
            jurisdiction=JurisdictionCode.IN,
        ))

    errors = []

    def worker(worker_id: int):
        try:
            worker_engine = GraphEngine(db_path=db_file)
            for j in range(20):
                node = worker_engine.get_node(f"sec:sec-{j}")
                if node is None:
                    errors.append(f"Worker {worker_id} failed to read sec:sec-{j}")
            worker_engine.close()
        except Exception as e:
            errors.append(f"Worker {worker_id} crashed: {e}")

    threads = [threading.Thread(target=worker, args=(t,)) for t in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    engine.close()
    assert len(errors) == 0, f"Concurrent workers encountered errors: {errors}"
