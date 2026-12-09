"""Embedded SQLite Property Graph Engine for IP-SAKTI Sahayak.

Provides persistent, ACID-compliant storage for legal knowledge graph entities,
canonical directional relationships, documentary provenance evidence, and temporal validity lifecycle tracking.
"""

from contextlib import contextmanager
from datetime import date, datetime
import json
import logging
from pathlib import Path
import sqlite3
import threading
from typing import Any, Dict, Generator, List, Optional, Set, Tuple, Union
import uuid

from backend.app.services.graph.exceptions import (
    CycleDetectedError,
    DuplicateEdgeError,
    DuplicateNodeError,
    EdgeNotFoundError,
    GraphError,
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
    TransactionError,
    UnverifiedRelationshipMissingProvenanceError,
)
from backend.app.services.graph.models import (
    DEFAULT_RELATIONSHIP_CATEGORIES,
    HIERARCHICAL_RELATIONSHIPS,
    QUERY_RELATIONSHIP_INVERSES,
    RELATIONSHIP_DOMAIN_RANGE,
    Edge,
    EdgeCreate,
    EdgeUpdate,
    NeighborResult,
    Node,
    NodeCreate,
    NodeUpdate,
    NodeType,
    PathStep,
    Provenance,
    ProvenanceCreate,
    RelationshipCategory,
    RelationshipType,
    SubjectType,
    TemporalEvaluationResult,
    TemporalStatus,
    TemporalValidity,
    TemporalValidityCreate,
    TraversalDirection,
    TraversalResult,
    VerificationStatus,
    validate_iso_date,
)

logger = logging.getLogger(__name__)

SCHEMA_SQL_PATH = Path(__file__).resolve().parent / "schema.sql"
CURRENT_SCHEMA_VERSION = 2


class GraphEngine:
    """Foundational SQLite Property Graph Engine."""

    def __init__(self, db_path: Union[str, Path] = "data/graph/legal_kg.db", timeout: float = 30.0):
        self.db_path_str = str(db_path)
        self.is_memory = self.db_path_str == ":memory:"
        self.timeout = timeout
        self._lock = threading.RLock()
        self._thread_local = threading.local()

        if not self.is_memory:
            db_file = Path(self.db_path_str)
            db_file.parent.mkdir(parents=True, exist_ok=True)

        self._memory_conn: Optional[sqlite3.Connection] = None
        if self.is_memory:
            # Single shared in-memory connection for the engine instance
            self._memory_conn = self._create_connection()

    def _create_connection(self) -> sqlite3.Connection:
        """Create a new tuned SQLite connection."""
        conn = sqlite3.connect(
            self.db_path_str,
            timeout=self.timeout,
            detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
            check_same_thread=False,
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute(f"PRAGMA busy_timeout = {int(self.timeout * 1000)};")

        if not self.is_memory:
            try:
                conn.execute("PRAGMA journal_mode = WAL;")
                conn.execute("PRAGMA synchronous = NORMAL;")
            except sqlite3.DatabaseError as e:
                logger.warning(f"Could not enable WAL mode: {e}")

        return conn

    def get_connection(self) -> sqlite3.Connection:
        """Retrieve a thread-safe connection."""
        if self.is_memory:
            if self._memory_conn is None:
                self._memory_conn = self._create_connection()
            return self._memory_conn

        conn = getattr(self._thread_local, "conn", None)
        if conn is None:
            conn = self._create_connection()
            self._thread_local.conn = conn
        return conn

    @contextmanager
    def connection_scope(self) -> Generator[sqlite3.Connection, None, None]:
        """Context manager providing an active connection."""
        conn = self.get_connection()
        try:
            yield conn
        except Exception:
            raise

    @contextmanager
    def transaction(self) -> Generator[sqlite3.Connection, None, None]:
        """Transactional context manager with automatic commit and rollback."""
        with self._lock:
            conn = self.get_connection()
            try:
                yield conn
                conn.commit()
            except Exception as e:
                conn.rollback()
                logger.error(f"Transaction failed and was rolled back: {e}")
                raise

    # -------------------------------------------------------------------------
    # Database Lifecycle & Migrations
    # -------------------------------------------------------------------------

    def initialize(self) -> None:
        """Idempotently initialize database schema and apply pending migrations."""
        if not SCHEMA_SQL_PATH.exists():
            raise FileNotFoundError(f"Schema SQL file not found at {SCHEMA_SQL_PATH}")

        with open(SCHEMA_SQL_PATH, "r", encoding="utf-8") as f:
            ddl_script = f.read()

        with self.transaction() as conn:
            # Check current version
            cursor = conn.cursor()
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='kg_schema_version';"
            )
            table_exists = cursor.fetchone() is not None

            if not table_exists:
                # Fresh database initialization
                conn.executescript(ddl_script)
                conn.execute(
                    "INSERT INTO kg_schema_version (version, description) VALUES (?, ?);",
                    (CURRENT_SCHEMA_VERSION, f"Initial schema v{CURRENT_SCHEMA_VERSION}.0.0"),
                )
                return

            cursor.execute("SELECT version FROM kg_schema_version ORDER BY version DESC LIMIT 1;")
            row = cursor.fetchone()
            current_version = int(row["version"]) if row else 0

            if current_version < 2:
                self._migrate_v1_to_v2(conn)

    def _migrate_v1_to_v2(self, conn: sqlite3.Connection) -> None:
        """Migrate schema from v1 to v2: canonicalize AMENDS, repoint provenance, and remove EFFECTIVE_FROM."""
        logger.info("Migrating Legal Knowledge Graph schema from v1 to v2...")
        cursor = conn.cursor()

        # Step 1: Invert any legacy AMENDED_BY edges into canonical AMENDS edges and repoint provenance
        cursor.execute("SELECT * FROM kg_edges WHERE relationship_type = 'AMENDED_BY';")
        amended_by_rows = cursor.fetchall()
        for row in amended_by_rows:
            old_edge_id = row["id"]
            new_source = row["target_id"]
            new_target = row["source_id"]
            new_id = f"edge:{new_source}->AMENDS->{new_target}"

            # Insert canonical AMENDS edge
            cursor.execute(
                """
                INSERT OR IGNORE INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category, verification_status)
                VALUES (?, ?, ?, 'AMENDS', ?, ?);
                """,
                (new_id, new_source, new_target, row["relationship_category"], row["verification_status"]),
            )

            # Determine canonical edge ID to attach provenance to (in case preexisting edge had a different ID)
            cursor.execute(
                "SELECT id FROM kg_edges WHERE source_id = ? AND target_id = ? AND relationship_type = 'AMENDS';",
                (new_source, new_target),
            )
            canonical_row = cursor.fetchone()
            target_edge_id = canonical_row["id"] if canonical_row else new_id

            # Repoint all associated provenance records to canonical edge ID
            cursor.execute(
                "UPDATE kg_provenance SET subject_id = ? WHERE subject_id = ? AND subject_type = 'EDGE';",
                (target_edge_id, old_edge_id),
            )

        # Step 2: Clean up provenance for obsolete EFFECTIVE_FROM edges, then delete them
        cursor.execute("SELECT id FROM kg_edges WHERE relationship_type = 'EFFECTIVE_FROM';")
        eff_rows = cursor.fetchall()
        for eff in eff_rows:
            cursor.execute("DELETE FROM kg_provenance WHERE subject_id = ? AND subject_type = 'EDGE';", (eff["id"],))

        cursor.execute("DELETE FROM kg_edges WHERE relationship_type IN ('AMENDED_BY', 'EFFECTIVE_FROM');")

        # Step 3: Recreate kg_edges table with updated CHECK constraint
        cursor.execute(
            """
            CREATE TABLE kg_edges_v2 (
                id                  TEXT PRIMARY KEY,
                source_id           TEXT NOT NULL,
                target_id           TEXT NOT NULL,
                relationship_type   TEXT NOT NULL,
                relationship_category TEXT NOT NULL,
                verification_status TEXT NOT NULL DEFAULT 'UNVERIFIED',
                created_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at          DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (source_id) REFERENCES kg_nodes(id) ON DELETE CASCADE,
                FOREIGN KEY (target_id) REFERENCES kg_nodes(id) ON DELETE CASCADE,
                CHECK (source_id != target_id),
                CHECK (relationship_type IN (
                    'HAS_SECTION', 'HAS_SUBSECTION', 'HAS_CLAUSE', 'HAS_RULE', 'HAS_SUB_RULE',
                    'HAS_SCHEDULE', 'AMENDS', 'IMPLEMENTED_BY', 'ISSUED_BY',
                    'GOVERNED_BY', 'ADMINISTERED_BY', 'PRESCRIBES_FORM', 'REFERENCES',
                    'BELONGS_TO_TEXT', 'CONTAINS_FORMULATION', 'CONTAINS_BOTANICAL_ENTITY',
                    'APPLIES_IN_JURISDICTION', 'SUPERSEDES'
                )),
                CHECK (relationship_category IN ('STATUTORY', 'ADMINISTRATIVE', 'DOCUMENTARY', 'CONTEXTUAL')),
                CHECK (verification_status IN ('VERIFIED', 'PROVISIONAL_STAGED', 'UNVERIFIED', 'QUARANTINED')),
                UNIQUE (source_id, target_id, relationship_type)
            );
            """
        )
        cursor.execute(
            """
            INSERT INTO kg_edges_v2 (id, source_id, target_id, relationship_type, relationship_category, verification_status, created_at, updated_at)
            SELECT id, source_id, target_id, relationship_type, relationship_category, verification_status, created_at, updated_at
            FROM kg_edges;
            """
        )
        cursor.execute("DROP TABLE kg_edges;")
        cursor.execute("ALTER TABLE kg_edges_v2 RENAME TO kg_edges;")

        # Recreate indexes
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_edges_source ON kg_edges(source_id, relationship_type);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_edges_target ON kg_edges(target_id, relationship_type);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_edges_type ON kg_edges(relationship_type);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_edges_status ON kg_edges(verification_status);")

        # Step 4: Run post-migration foreign key and integrity checks
        cursor.execute("PRAGMA foreign_key_check;")
        fk_violations = cursor.fetchall()
        if fk_violations:
            raise ProvenanceError(f"Foreign key violations detected after migration: {fk_violations}")

        cursor.execute("PRAGMA integrity_check;")
        integrity_res = cursor.fetchone()
        if not integrity_res or integrity_res[0] != "ok":
            raise ProvenanceError(f"Database integrity check failed after migration: {integrity_res}")

        # Record migration version 2
        cursor.execute(
            "INSERT INTO kg_schema_version (version, description) VALUES (2, 'Schema v2: Unified AMENDS canonical direction, repointed provenance, removed EFFECTIVE_FROM relationship');"
        )
        logger.info("Successfully migrated Legal Knowledge Graph schema to v2.")

    def close(self) -> None:
        """Close database connection(s)."""
        with self._lock:
            if self.is_memory and self._memory_conn is not None:
                try:
                    self._memory_conn.close()
                except Exception:
                    pass
                self._memory_conn = None

            conn = getattr(self._thread_local, "conn", None)
            if conn is not None:
                try:
                    conn.close()
                except Exception:
                    pass
                self._thread_local.conn = None

    def get_schema_version(self) -> int:
        """Retrieve current database schema version."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='kg_schema_version';"
            )
            if not cursor.fetchone():
                return 0
            cursor.execute("SELECT version FROM kg_schema_version ORDER BY version DESC LIMIT 1;")
            row = cursor.fetchone()
            return int(row["version"]) if row else 0

    def health_check(self) -> Dict[str, Any]:
        """Return operational health status and database metrics."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1;")
            cursor.execute("SELECT COUNT(*) AS c FROM kg_nodes;")
            nodes_count = cursor.fetchone()["c"]
            cursor.execute("SELECT COUNT(*) AS c FROM kg_edges;")
            edges_count = cursor.fetchone()["c"]
            cursor.execute("SELECT COUNT(*) AS c FROM kg_provenance;")
            prov_count = cursor.fetchone()["c"]
            cursor.execute("SELECT COUNT(*) AS c FROM kg_temporal_validity;")
            temp_count = cursor.fetchone()["c"]

            file_size_bytes = 0
            if not self.is_memory:
                p = Path(self.db_path_str)
                if p.exists():
                    file_size_bytes = p.stat().st_size

            return {
                "status": "healthy",
                "db_path": self.db_path_str,
                "is_memory": self.is_memory,
                "schema_version": self.get_schema_version(),
                "nodes_count": nodes_count,
                "edges_count": edges_count,
                "provenance_count": prov_count,
                "temporal_validity_count": temp_count,
                "file_size_bytes": file_size_bytes,
            }

    # -------------------------------------------------------------------------
    # Node Operations
    # -------------------------------------------------------------------------

    def add_node(self, node_data: Union[NodeCreate, Dict[str, Any]]) -> Node:
        """Add a canonical entity node to the knowledge graph."""
        if isinstance(node_data, dict):
            node_type_val = node_data.get("node_type")
            if node_type_val not in NodeType.__members__.values() and node_type_val not in NodeType.__members__:
                raise InvalidNodeTypeError(f"Invalid node_type '{node_type_val}'. Must be one of 17 approved types.")
            try:
                node_create = NodeCreate(**node_data)
            except Exception as e:
                raise InvalidAttributesError(f"Node validation error: {e}")
        else:
            node_create = node_data

        try:
            attrs_str = json.dumps(node_create.attributes)
        except (TypeError, ValueError) as e:
            raise InvalidAttributesError(f"Attributes cannot be serialized to JSON: {e}")

        with self.transaction() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM kg_nodes WHERE id = ?;", (node_create.id,))
            if cursor.fetchone() is not None:
                raise DuplicateNodeError(f"Node with canonical id '{node_create.id}' already exists.")

            cursor.execute(
                """
                INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction, attributes_json)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    node_create.id,
                    node_create.node_type.value,
                    node_create.canonical_name,
                    node_create.display_name,
                    node_create.jurisdiction.value,
                    attrs_str,
                ),
            )

        return self.get_node(node_create.id)  # type: ignore

    def get_node(self, node_id: str) -> Optional[Node]:
        """Retrieve a node by its canonical ID."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM kg_nodes WHERE id = ?;", (node_id,))
            row = cursor.fetchone()
            if row is None:
                return None
            return self._row_to_node(row)

    def node_exists(self, node_id: str) -> bool:
        """Check whether a node exists."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT 1 FROM kg_nodes WHERE id = ?;", (node_id,))
            return cursor.fetchone() is not None

    def update_node(self, node_id: str, updates: Union[NodeUpdate, Dict[str, Any]]) -> Node:
        """Update node attributes or display properties."""
        if not self.node_exists(node_id):
            raise NodeNotFoundError(f"Cannot update nonexistent node '{node_id}'.")

        if isinstance(updates, dict):
            update_model = NodeUpdate(**updates)
        else:
            update_model = updates

        fields = []
        values = []

        if update_model.canonical_name is not None:
            fields.append("canonical_name = ?")
            values.append(update_model.canonical_name)
        if update_model.display_name is not None:
            fields.append("display_name = ?")
            values.append(update_model.display_name)
        if update_model.jurisdiction is not None:
            fields.append("jurisdiction = ?")
            values.append(update_model.jurisdiction.value)
        if update_model.attributes is not None:
            try:
                attrs_str = json.dumps(update_model.attributes)
            except Exception as e:
                raise InvalidAttributesError(f"Invalid JSON attributes: {e}")
            fields.append("attributes_json = ?")
            values.append(attrs_str)

        if not fields:
            return self.get_node(node_id)  # type: ignore

        fields.append("updated_at = CURRENT_TIMESTAMP")
        values.append(node_id)

        sql = f"UPDATE kg_nodes SET {', '.join(fields)} WHERE id = ?;"

        with self.transaction() as conn:
            conn.execute(sql, tuple(values))

        return self.get_node(node_id)  # type: ignore

    def delete_node(self, node_id: str) -> bool:
        """Delete a node and cascade deletion to edges, temporal records, and attached provenance."""
        if not self.node_exists(node_id):
            raise NodeNotFoundError(f"Cannot delete nonexistent node '{node_id}'.")

        with self.transaction() as conn:
            cursor = conn.cursor()

            # 1. Find all edges connected to this node and delete their attached provenance
            cursor.execute("SELECT id FROM kg_edges WHERE source_id = ? OR target_id = ?;", (node_id, node_id))
            edge_ids = [row["id"] for row in cursor.fetchall()]
            for eid in edge_ids:
                conn.execute("DELETE FROM kg_provenance WHERE subject_id = ? AND subject_type = 'EDGE';", (eid,))

            # 2. Delete provenance attached to this node
            conn.execute("DELETE FROM kg_provenance WHERE subject_id = ? AND subject_type = 'NODE';", (node_id,))

            # 3. Delete temporal validity for this node
            conn.execute("DELETE FROM kg_temporal_validity WHERE subject_id = ?;", (node_id,))

            # 4. Delete the node (foreign keys cascade to kg_edges)
            conn.execute("DELETE FROM kg_nodes WHERE id = ?;", (node_id,))

        return True

    # -------------------------------------------------------------------------
    # Edge Operations & Verification Rules
    # -------------------------------------------------------------------------

    def add_edge(
        self,
        edge_data: Union[EdgeCreate, Dict[str, Any]],
        provenance_data: Optional[Union[ProvenanceCreate, Dict[str, Any]]] = None,
        require_provenance_for_verified: bool = True,
    ) -> Edge:
        """Add a directed relationship between two existing canonical nodes.
        
        Supports optional atomic co-insertion of provenance evidence.
        """
        if isinstance(edge_data, dict):
            rel_type_val = edge_data.get("relationship_type")
            if rel_type_val == "EFFECTIVE_FROM":
                raise InvalidRelationshipTypeError(
                    "EFFECTIVE_FROM is not a relationship type; temporal dates must be stored exclusively in kg_temporal_validity."
                )
            if rel_type_val == "AMENDED_BY":
                raise InvalidRelationshipTypeError(
                    "AMENDED_BY is an inverse relationship; store the canonical relationship AMENDS (AmendingEntity -> AmendedEntity) instead."
                )
            if rel_type_val not in RelationshipType.__members__.values() and rel_type_val not in RelationshipType.__members__:
                raise InvalidRelationshipTypeError(f"Invalid relationship_type '{rel_type_val}'.")
            try:
                edge_create = EdgeCreate(**edge_data)
            except Exception as e:
                raise GraphError(f"Edge creation error: {e}")
        else:
            edge_create = edge_data

        if edge_create.source_id == edge_create.target_id:
            raise SelfLoopError(f"Self-loops are forbidden: source and target are identical ('{edge_create.source_id}').")

        source_node = self.get_node(edge_create.source_id)
        if source_node is None:
            raise NodeNotFoundError(f"Source node '{edge_create.source_id}' does not exist.")

        target_node = self.get_node(edge_create.target_id)
        if target_node is None:
            raise NodeNotFoundError(f"Target node '{edge_create.target_id}' does not exist.")

        # Domain and Range validation
        domain_range = RELATIONSHIP_DOMAIN_RANGE.get(edge_create.relationship_type)
        if domain_range:
            allowed_sources = domain_range["sources"]
            allowed_targets = domain_range["targets"]
            if source_node.node_type not in allowed_sources:
                raise InvalidRelationshipDirectionError(
                    f"Relationship '{edge_create.relationship_type.value}' cannot originate from source type '{source_node.node_type.value}'. "
                    f"Allowed source types: {[t.value for t in allowed_sources]}"
                )
            if target_node.node_type not in allowed_targets:
                raise InvalidRelationshipDirectionError(
                    f"Relationship '{edge_create.relationship_type.value}' cannot target node type '{target_node.node_type.value}'. "
                    f"Allowed target types: {[t.value for t in allowed_targets]}"
                )

        # Check duplicate relationship
        if self.edge_exists(edge_create.source_id, edge_create.target_id, edge_create.relationship_type.value):
            raise DuplicateEdgeError(
                f"Edge from '{edge_create.source_id}' to '{edge_create.target_id}' with type '{edge_create.relationship_type.value}' already exists."
            )

        # Structural cycle prevention for hierarchical relationships
        if edge_create.relationship_type in HIERARCHICAL_RELATIONSHIPS:
            if self._creates_cycle(edge_create.source_id, edge_create.target_id, edge_create.relationship_type):
                raise CycleDetectedError(
                    f"Adding hierarchical edge '{edge_create.relationship_type.value}' from '{edge_create.source_id}' "
                    f"to '{edge_create.target_id}' would create a directed cycle."
                )

        # Category resolution
        category = edge_create.relationship_category
        if category is None:
            category = DEFAULT_RELATIONSHIP_CATEGORIES.get(edge_create.relationship_type, RelationshipCategory.STATUTORY)

        # Stable edge ID generation if omitted
        edge_id = edge_create.id
        if not edge_id:
            edge_id = f"edge:{edge_create.source_id}->{edge_create.relationship_type.value}->{edge_create.target_id}"

        # Verification status check: A verified relationship requires qualifying provenance
        if edge_create.verification_status == VerificationStatus.VERIFIED and require_provenance_for_verified:
            existing_evidence = self.get_subject_evidence(edge_id, SubjectType.EDGE.value)
            if not existing_evidence and provenance_data is None:
                raise UnverifiedRelationshipMissingProvenanceError(
                    f"Cannot create edge '{edge_id}' with status 'VERIFIED' without qualifying provenance evidence. "
                    f"Provide provenance_data atomically, add provenance evidence first, or insert as UNVERIFIED."
                )

        with self.transaction() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category, verification_status)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    edge_id,
                    edge_create.source_id,
                    edge_create.target_id,
                    edge_create.relationship_type.value,
                    category.value,
                    edge_create.verification_status.value,
                ),
            )

            # Insert atomic provenance if provided
            if provenance_data is not None:
                if isinstance(provenance_data, dict):
                    prov_payload = dict(provenance_data)
                    prov_payload["subject_id"] = edge_id
                    prov_payload["subject_type"] = SubjectType.EDGE.value
                    prov_model = ProvenanceCreate(**prov_payload)
                else:
                    prov_model = provenance_data
                    prov_model.subject_id = edge_id
                    prov_model.subject_type = SubjectType.EDGE

                prov_id = prov_model.id or f"prov:{edge_id}:{prov_model.source_chunk_id}:{uuid.uuid4().hex[:8]}"
                cursor.execute(
                    """
                    INSERT INTO kg_provenance (
                        id, subject_id, subject_type, corpus_document_id, document_sha256,
                        source_chunk_id, source_page_start, source_page_end, pinpoint_citation,
                        supporting_text, extraction_method, verification_status, verified_by,
                        confidence_tier
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        prov_id,
                        prov_model.subject_id,
                        prov_model.subject_type.value,
                        prov_model.corpus_document_id,
                        prov_model.document_sha256,
                        prov_model.source_chunk_id,
                        prov_model.source_page_start,
                        prov_model.source_page_end,
                        prov_model.pinpoint_citation,
                        prov_model.supporting_text,
                        prov_model.extraction_method.value,
                        prov_model.verification_status.value,
                        prov_model.verified_by,
                        prov_model.confidence_tier.value,
                    ),
                )

        return self.get_edge(edge_id)  # type: ignore

    def _creates_cycle(self, source_id: str, target_id: str, rel_type: RelationshipType) -> bool:
        """Check if adding source_id -> target_id creates a cycle in hierarchical relationships."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            hierarchical_types = tuple(r.value for r in HIERARCHICAL_RELATIONSHIPS)
            placeholders = ",".join("?" for _ in hierarchical_types)

            # Check if target_id can reach source_id via existing hierarchical edges
            query = f"""
            WITH RECURSIVE reachable(node_id) AS (
                SELECT ? AS node_id
                UNION
                SELECT e.target_id
                FROM kg_edges e
                JOIN reachable r ON e.source_id = r.node_id
                WHERE e.relationship_type IN ({placeholders})
            )
            SELECT 1 FROM reachable WHERE node_id = ? LIMIT 1;
            """
            params = [target_id] + list(hierarchical_types) + [source_id]
            cursor.execute(query, params)
            return cursor.fetchone() is not None

    def get_edge(self, edge_id: str) -> Optional[Edge]:
        """Retrieve an edge by its stable ID."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM kg_edges WHERE id = ?;", (edge_id,))
            row = cursor.fetchone()
            if row is None:
                return None
            return self._row_to_edge(row)

    def edge_exists(self, source_id: str, target_id: str, relationship_type: str) -> bool:
        """Check whether a specific directed relationship exists."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT 1 FROM kg_edges WHERE source_id = ? AND target_id = ? AND relationship_type = ?;",
                (source_id, target_id, relationship_type),
            )
            return cursor.fetchone() is not None

    def get_edges(
        self,
        source_id: Optional[str] = None,
        target_id: Optional[str] = None,
        relationship_type: Optional[str] = None,
        verification_status: Optional[str] = None,
    ) -> List[Edge]:
        """Query edges with optional endpoint, type, and verification status filters."""
        clauses = []
        params = []
        if source_id:
            clauses.append("source_id = ?")
            params.append(source_id)
        if target_id:
            clauses.append("target_id = ?")
            params.append(target_id)
        if relationship_type:
            clauses.append("relationship_type = ?")
            params.append(relationship_type)
        if verification_status:
            clauses.append("verification_status = ?")
            params.append(verification_status)

        where_clause = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM kg_edges {where_clause} ORDER BY relationship_type, source_id, target_id;"

        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute(sql, tuple(params))
            return [self._row_to_edge(row) for row in cursor.fetchall()]

    def delete_edge(self, edge_id: str) -> bool:
        """Delete an edge and clean up attached polymorphic provenance."""
        if not self.get_edge(edge_id):
            raise EdgeNotFoundError(f"Cannot delete nonexistent edge '{edge_id}'.")

        with self.transaction() as conn:
            conn.execute("DELETE FROM kg_provenance WHERE subject_id = ? AND subject_type = 'EDGE';", (edge_id,))
            conn.execute("DELETE FROM kg_edges WHERE id = ?;", (edge_id,))
        return True

    # -------------------------------------------------------------------------
    # Provenance Operations & Referential Integrity
    # -------------------------------------------------------------------------

    def add_provenance(self, prov_data: Union[ProvenanceCreate, Dict[str, Any]]) -> Provenance:
        """Store documentary provenance evidence with polymorphic referential integrity."""
        if isinstance(prov_data, dict):
            try:
                prov_create = ProvenanceCreate(**prov_data)
            except Exception as e:
                raise ProvenanceError(f"Provenance validation error: {e}")
        else:
            prov_create = prov_data

        # Enforce application-level polymorphic referential integrity
        if prov_create.subject_type == SubjectType.NODE:
            if not self.node_exists(prov_create.subject_id):
                raise NodeNotFoundError(f"Cannot attach provenance: target node '{prov_create.subject_id}' does not exist.")
        elif prov_create.subject_type == SubjectType.EDGE:
            if self.get_edge(prov_create.subject_id) is None:
                raise EdgeNotFoundError(f"Cannot attach provenance: target edge '{prov_create.subject_id}' does not exist.")
        else:
            raise ProvenanceError(f"Invalid subject_type '{prov_create.subject_type}'. Must be 'NODE' or 'EDGE'.")

        prov_id = prov_create.id or f"prov:{prov_create.subject_id}:{prov_create.source_chunk_id}:{uuid.uuid4().hex[:8]}"

        with self.transaction() as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO kg_provenance (
                    id, subject_id, subject_type, corpus_document_id, document_sha256,
                    source_chunk_id, source_page_start, source_page_end, pinpoint_citation,
                    supporting_text, extraction_method, verification_status, verified_by,
                    confidence_tier
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    prov_id,
                    prov_create.subject_id,
                    prov_create.subject_type.value,
                    prov_create.corpus_document_id,
                    prov_create.document_sha256,
                    prov_create.source_chunk_id,
                    prov_create.source_page_start,
                    prov_create.source_page_end,
                    prov_create.pinpoint_citation,
                    prov_create.supporting_text,
                    prov_create.extraction_method.value,
                    prov_create.verification_status.value,
                    prov_create.verified_by,
                    prov_create.confidence_tier.value,
                ),
            )

        return self.get_provenance(prov_id)  # type: ignore

    def get_provenance(self, provenance_id: str) -> Optional[Provenance]:
        """Retrieve a provenance record by ID."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM kg_provenance WHERE id = ?;", (provenance_id,))
            row = cursor.fetchone()
            if row is None:
                return None
            return self._row_to_provenance(row)

    def get_subject_evidence(self, subject_id: str, subject_type: Optional[str] = None) -> List[Provenance]:
        """Retrieve all documentary evidence supporting a node or edge."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            if subject_type:
                cursor.execute(
                    "SELECT * FROM kg_provenance WHERE subject_id = ? AND subject_type = ? ORDER BY last_verified_at DESC;",
                    (subject_id, subject_type),
                )
            else:
                cursor.execute(
                    "SELECT * FROM kg_provenance WHERE subject_id = ? ORDER BY last_verified_at DESC;",
                    (subject_id,),
                )
            return [self._row_to_provenance(row) for row in cursor.fetchall()]

    # -------------------------------------------------------------------------
    # Temporal Operations & Lifecycle Semantics
    # -------------------------------------------------------------------------

    def set_temporal_validity(self, tv_data: Union[TemporalValidityCreate, Dict[str, Any]]) -> TemporalValidity:
        """Store or update temporal validity lifecycle metadata for a node."""
        if isinstance(tv_data, dict):
            try:
                tv_create = TemporalValidityCreate(**tv_data)
            except Exception as e:
                raise InvalidDateError(f"Temporal validity validation error: {e}")
        else:
            tv_create = tv_data

        if not self.node_exists(tv_create.subject_id):
            raise NodeNotFoundError(f"Subject node '{tv_create.subject_id}' does not exist.")

        # Validate date range
        if tv_create.effective_until and tv_create.effective_from:
            if tv_create.effective_until < tv_create.effective_from:
                raise InvalidDateRangeError(
                    f"effective_until ({tv_create.effective_until}) cannot be earlier than effective_from ({tv_create.effective_from})."
                )

        tv_id = tv_create.id or f"tv:{tv_create.subject_id}"

        with self.transaction() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM kg_temporal_validity WHERE subject_id = ?;", (tv_create.subject_id,))
            existing = cursor.fetchone()

            if existing:
                cursor.execute(
                    """
                    UPDATE kg_temporal_validity SET
                        publication_date = ?, enactment_date = ?, commencement_date = ?,
                        effective_from = ?, effective_until = ?, amendment_date = ?,
                        supersession_date = ?, repeal_date = ?, temporal_status = ?,
                        version_id = ?, parent_version_id = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE subject_id = ?;
                    """,
                    (
                        tv_create.publication_date,
                        tv_create.enactment_date,
                        tv_create.commencement_date,
                        tv_create.effective_from,
                        tv_create.effective_until,
                        tv_create.amendment_date,
                        tv_create.supersession_date,
                        tv_create.repeal_date,
                        tv_create.temporal_status.value,
                        tv_create.version_id,
                        tv_create.parent_version_id,
                        tv_create.subject_id,
                    ),
                )
                tv_id = existing["id"]
            else:
                cursor.execute(
                    """
                    INSERT INTO kg_temporal_validity (
                        id, subject_id, publication_date, enactment_date, commencement_date,
                        effective_from, effective_until, amendment_date, supersession_date,
                        repeal_date, temporal_status, version_id, parent_version_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        tv_id,
                        tv_create.subject_id,
                        tv_create.publication_date,
                        tv_create.enactment_date,
                        tv_create.commencement_date,
                        tv_create.effective_from,
                        tv_create.effective_until,
                        tv_create.amendment_date,
                        tv_create.supersession_date,
                        tv_create.repeal_date,
                        tv_create.temporal_status.value,
                        tv_create.version_id,
                        tv_create.parent_version_id,
                    ),
                )

        return self.get_temporal_validity(tv_create.subject_id)  # type: ignore

    def get_temporal_validity(self, subject_id: str) -> Optional[TemporalValidity]:
        """Retrieve temporal validity record for a node."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM kg_temporal_validity WHERE subject_id = ?;", (subject_id,))
            row = cursor.fetchone()
            if row is None:
                return None
            return self._row_to_temporal(row)

    def evaluate_temporal_status(
        self,
        subject_id: str,
        as_of_date: Union[date, str],
    ) -> TemporalEvaluationResult:
        """Evaluate the point-in-time temporal validity status of a subject entity.

        Returns an explicit tri-state outcome:
        - ACTIVE: Affirmative evidence confirms the provision was commenced, operative,
          and in force on `as_of_date`.
        - INACTIVE: Affirmative evidence confirms the provision was NOT in force on `as_of_date`
          (evaluated prior to known commencement date, after known repeal date,
          after known supersession date, or after substitution cutoff).
        - UNKNOWN: Evidentiary uncertainty, missing record, uncommenced enactment without notified
          commencement date, or conflicting/corrupt dates. Safe abstention applies.

        Statutory Evaluation Scenarios:
        1. Commenced and in force -> ACTIVE
        2. Before known commencement -> INACTIVE
        3. After known repeal -> INACTIVE
        4. Before known repeal -> ACTIVE
        5. Unknown commencement (or uncommenced statute) -> UNKNOWN
        6. Conflicting commencement/boundary evidence -> UNKNOWN
        7. Missing temporal record -> UNKNOWN
        8. Known supersession -> Predecessor is ACTIVE before supersession, INACTIVE thereafter;
           Successor is INACTIVE before commencement, ACTIVE thereafter.
        9. Parent Act with amended Section -> Parent Act remains independently evaluated (ACTIVE).
        """
        if isinstance(as_of_date, date):
            date_str = as_of_date.isoformat()
        else:
            date_str = validate_iso_date(as_of_date) or ""

        tv = self.get_temporal_validity(subject_id)
        if tv is None:
            return TemporalEvaluationResult.UNKNOWN

        # Status explicitly UNKNOWN
        if tv.temporal_status == TemporalStatus.UNKNOWN:
            return TemporalEvaluationResult.UNKNOWN

        # Conflicting temporal evidence checks -> UNKNOWN
        if tv.effective_until and tv.effective_from and tv.effective_until < tv.effective_from:
            return TemporalEvaluationResult.UNKNOWN
        if tv.commencement_date and tv.effective_until and tv.effective_until < tv.commencement_date:
            return TemporalEvaluationResult.UNKNOWN
        if tv.commencement_date and tv.repeal_date and tv.repeal_date < tv.commencement_date:
            return TemporalEvaluationResult.UNKNOWN
        if tv.enactment_date and tv.commencement_date and tv.commencement_date < tv.enactment_date:
            return TemporalEvaluationResult.UNKNOWN

        # Enacted statute without known commencement date -> UNKNOWN
        if tv.temporal_status == TemporalStatus.ENACTED and not tv.commencement_date:
            return TemporalEvaluationResult.UNKNOWN

        # Prior to known commencement date -> INACTIVE
        if tv.commencement_date and date_str < tv.commencement_date:
            return TemporalEvaluationResult.INACTIVE

        # Prior to known effective_from date -> INACTIVE
        if tv.effective_from and date_str < tv.effective_from:
            return TemporalEvaluationResult.INACTIVE

        # Repeal lifecycle
        if tv.repeal_date and date_str >= tv.repeal_date:
            return TemporalEvaluationResult.INACTIVE
        if tv.temporal_status == TemporalStatus.REPEALED and tv.effective_until and date_str >= tv.effective_until:
            return TemporalEvaluationResult.INACTIVE

        # Supersession lifecycle
        if tv.supersession_date and date_str >= tv.supersession_date:
            return TemporalEvaluationResult.INACTIVE
        if tv.temporal_status == TemporalStatus.SUPERSEDED and tv.effective_until and date_str >= tv.effective_until:
            return TemporalEvaluationResult.INACTIVE

        # Substitution / Amendment lifecycle
        if tv.temporal_status == TemporalStatus.AMENDED:
            # If this specific provision has an effective_until or amendment_date, it ceased to apply
            if tv.effective_until and date_str >= tv.effective_until:
                return TemporalEvaluationResult.INACTIVE
            if tv.amendment_date and tv.effective_until and date_str >= tv.amendment_date:
                return TemporalEvaluationResult.INACTIVE
            # For parent Acts where sections were amended, effective_until is None,
            # so the parent Act continues through to evaluate as ACTIVE below.

        # General effective_until cutoff
        if tv.effective_until and date_str > tv.effective_until:
            return TemporalEvaluationResult.INACTIVE

        # Commenced and within operative boundary
        return TemporalEvaluationResult.ACTIVE

    def is_active_as_of(self, subject_id: str, as_of_date: Union[date, str]) -> bool:
        """Compatibility wrapper returning True if evaluate_temporal_status is ACTIVE.

        WARNING:
        This method collapses INACTIVE and UNKNOWN outcomes into False.
        Legal synthesis, RAG retrieval, and ABS engines must NOT use this method
        to assert that an entity is legally inactive or repealed when the underlying
        evidentiary reality is UNKNOWN (e.g. uncommenced statute or missing gazette date).
        Use evaluate_temporal_status() directly to preserve tri-state evidence boundaries.
        """
        return self.evaluate_temporal_status(subject_id, as_of_date) == TemporalEvaluationResult.ACTIVE

    # -------------------------------------------------------------------------
    # Graph Traversal Operations (Supporting Inverse AMENDED_BY)
    # -------------------------------------------------------------------------

    def get_neighbors(
        self,
        node_id: str,
        direction: str = "both",
        relationship_types: Optional[List[str]] = None,
        verification_status: Optional[str] = None,
    ) -> List[NeighborResult]:
        """Retrieve 1-hop immediate neighbors with directional and inverse query support.

        Seamlessly resolves virtual 'AMENDED_BY' queries as incoming 'AMENDS' edges (or
        outgoing virtual inverse edges when querying with direction='outgoing').
        """
        if not self.node_exists(node_id):
            raise NodeNotFoundError(f"Node '{node_id}' does not exist.")

        results: List[NeighborResult] = []

        wants_amended_by = relationship_types is not None and "AMENDED_BY" in relationship_types
        canonical_rel_types: Optional[List[str]] = None
        if relationship_types:
            canonical_rel_types = [r for r in relationship_types if r != "AMENDED_BY"]

        with self.connection_scope() as conn:
            cursor = conn.cursor()

            # 1. Outgoing neighbors
            if direction in ("outgoing", "both"):
                # Canonical stored edges where node_id is the source
                if canonical_rel_types is None or len(canonical_rel_types) > 0:
                    query = "SELECT * FROM kg_edges WHERE source_id = ?"
                    params: List[Any] = [node_id]
                    if canonical_rel_types:
                        query += f" AND relationship_type IN ({','.join('?' for _ in canonical_rel_types)})"
                        params.extend(canonical_rel_types)
                    if verification_status:
                        query += " AND verification_status = ?"
                        params.append(verification_status)
                    query += " ORDER BY relationship_type, target_id;"

                    cursor.execute(query, params)
                    for row in cursor.fetchall():
                        edge = self._row_to_edge(row)
                        target_node = self.get_node(edge.target_id)
                        if target_node:
                            results.append(NeighborResult(node=target_node, edge=edge, direction="outgoing"))

                # Virtual outgoing AMENDED_BY: when explicitly asking for outgoing AMENDED_BY from an amended entity
                if wants_amended_by and direction == "outgoing":
                    query = "SELECT * FROM kg_edges WHERE target_id = ? AND relationship_type = 'AMENDS'"
                    params = [node_id]
                    if verification_status:
                        query += " AND verification_status = ?"
                        params.append(verification_status)
                    query += " ORDER BY source_id;"

                    cursor.execute(query, params)
                    for row in cursor.fetchall():
                        edge = self._row_to_edge(row)
                        amending_node = self.get_node(edge.source_id)
                        if amending_node:
                            results.append(NeighborResult(node=amending_node, edge=edge, direction="outgoing"))

            # 2. Incoming neighbors
            if direction in ("incoming", "both"):
                # When direction == "both" and wants_amended_by, include AMENDS as incoming
                incoming_rel_types = list(canonical_rel_types) if canonical_rel_types is not None else None
                if wants_amended_by and direction == "both":
                    if incoming_rel_types is None:
                        incoming_rel_types = ["AMENDS"]
                    elif "AMENDS" not in incoming_rel_types:
                        incoming_rel_types.append("AMENDS")

                if incoming_rel_types is None or len(incoming_rel_types) > 0:
                    query = "SELECT * FROM kg_edges WHERE target_id = ?"
                    params = [node_id]
                    if incoming_rel_types:
                        query += f" AND relationship_type IN ({','.join('?' for _ in incoming_rel_types)})"
                        params.extend(incoming_rel_types)
                    if verification_status:
                        query += " AND verification_status = ?"
                        params.append(verification_status)
                    query += " ORDER BY relationship_type, source_id;"

                    cursor.execute(query, params)
                    for row in cursor.fetchall():
                        edge = self._row_to_edge(row)
                        source_node = self.get_node(edge.source_id)
                        if source_node:
                            results.append(NeighborResult(node=source_node, edge=edge, direction="incoming"))

                # Virtual incoming AMENDED_BY: when querying incoming from the perspective of an amending entity
                if wants_amended_by and direction == "incoming":
                    query = "SELECT * FROM kg_edges WHERE source_id = ? AND relationship_type = 'AMENDS'"
                    params = [node_id]
                    if verification_status:
                        query += " AND verification_status = ?"
                        params.append(verification_status)
                    query += " ORDER BY target_id;"

                    cursor.execute(query, params)
                    for row in cursor.fetchall():
                        edge = self._row_to_edge(row)
                        amended_node = self.get_node(edge.target_id)
                        if amended_node:
                            results.append(NeighborResult(node=amended_node, edge=edge, direction="incoming"))

        return results

    def get_amendments(self, subject_id: str) -> List[Tuple[Node, Edge]]:
        """Retrieve all amending nodes that modify the subject entity via canonical AMENDS edges."""
        if not self.node_exists(subject_id):
            raise NodeNotFoundError(f"Node '{subject_id}' does not exist.")

        results = []
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT * FROM kg_edges WHERE target_id = ? AND relationship_type = 'AMENDS' ORDER BY source_id;",
                (subject_id,),
            )
            for row in cursor.fetchall():
                edge = self._row_to_edge(row)
                amending_node = self.get_node(edge.source_id)
                if amending_node:
                    results.append((amending_node, edge))
        return results

    def find_path(
        self,
        source_id: str,
        target_id: str,
        max_depth: int = 2,
        direction: str = "outgoing",
        relationship_types: Optional[List[str]] = None,
    ) -> Optional[List[PathStep]]:
        """Find shortest path between source and target nodes using recursive CTE."""
        if not self.node_exists(source_id):
            raise NodeNotFoundError(f"Source node '{source_id}' does not exist.")
        if not self.node_exists(target_id):
            raise NodeNotFoundError(f"Target node '{target_id}' does not exist.")

        if source_id == target_id:
            node = self.get_node(source_id)
            return [PathStep(depth=0, node=node, edge=None)] if node else None

        max_depth = max(1, min(max_depth, 5))

        wants_amended_by = relationship_types and "AMENDED_BY" in relationship_types
        canonical_rel_types = None
        if relationship_types:
            canonical_rel_types = [r for r in relationship_types if r != "AMENDED_BY"]

        rel_filter = ""
        rel_params: List[str] = []
        if canonical_rel_types:
            rel_filter = f"AND e.relationship_type IN ({','.join('?' for _ in canonical_rel_types)})"
            rel_params = list(canonical_rel_types)

        branches = []
        branch_params: List[Any] = []

        # Outgoing branch (canonical edges)
        if direction in ("outgoing", "both") and (canonical_rel_types is None or len(canonical_rel_types) > 0):
            branches.append(f"""
                SELECT
                    e.target_id,
                    p.depth + 1,
                    p.path_str || ',' || e.target_id,
                    CASE WHEN p.edge_ids_str = '' THEN e.id ELSE p.edge_ids_str || ',' || e.id END
                FROM path_cte p
                JOIN kg_edges e ON p.current_id = e.source_id
                WHERE p.depth < ?
                  AND instr(',' || p.path_str || ',', ',' || e.target_id || ',') = 0
                  {rel_filter}
            """)
            branch_params.extend([max_depth] + rel_params)

        # Virtual outgoing AMENDED_BY (reverse traversal of AMENDS)
        if direction in ("outgoing", "both") and wants_amended_by:
            branches.append("""
                SELECT
                    e.source_id,
                    p.depth + 1,
                    p.path_str || ',' || e.source_id,
                    CASE WHEN p.edge_ids_str = '' THEN e.id ELSE p.edge_ids_str || ',' || e.id END
                FROM path_cte p
                JOIN kg_edges e ON p.current_id = e.target_id
                WHERE p.depth < ?
                  AND instr(',' || p.path_str || ',', ',' || e.source_id || ',') = 0
                  AND e.relationship_type = 'AMENDS'
            """)
            branch_params.append(max_depth)

        # Incoming branch (canonical edges)
        if direction in ("incoming", "both") and (canonical_rel_types is None or len(canonical_rel_types) > 0):
            branches.append(f"""
                SELECT
                    e.source_id,
                    p.depth + 1,
                    p.path_str || ',' || e.source_id,
                    CASE WHEN p.edge_ids_str = '' THEN e.id ELSE p.edge_ids_str || ',' || e.id END
                FROM path_cte p
                JOIN kg_edges e ON p.current_id = e.target_id
                WHERE p.depth < ?
                  AND instr(',' || p.path_str || ',', ',' || e.source_id || ',') = 0
                  {rel_filter}
            """)
            branch_params.extend([max_depth] + rel_params)

        # Virtual incoming AMENDED_BY (forward traversal of AMENDS)
        if direction in ("incoming", "both") and wants_amended_by:
            branches.append("""
                SELECT
                    e.target_id,
                    p.depth + 1,
                    p.path_str || ',' || e.target_id,
                    CASE WHEN p.edge_ids_str = '' THEN e.id ELSE p.edge_ids_str || ',' || e.id END
                FROM path_cte p
                JOIN kg_edges e ON p.current_id = e.source_id
                WHERE p.depth < ?
                  AND instr(',' || p.path_str || ',', ',' || e.target_id || ',') = 0
                  AND e.relationship_type = 'AMENDS'
            """)
            branch_params.append(max_depth)

        if not branches:
            return None

        combined_branches = "\nUNION ALL\n".join(branches)

        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cte_sql = f"""
            WITH RECURSIVE path_cte(current_id, depth, path_str, edge_ids_str) AS (
                SELECT
                    ? AS current_id,
                    0 AS depth,
                    ? AS path_str,
                    '' AS edge_ids_str

                UNION ALL

                {combined_branches}
            )
            SELECT path_str, edge_ids_str, depth
            FROM path_cte
            WHERE current_id = ?
            ORDER BY depth ASC
            LIMIT 1;
            """
            params = [source_id, source_id] + branch_params + [target_id]
            cursor.execute(cte_sql, params)
            row = cursor.fetchone()

            if not row:
                return None

            node_ids = row["path_str"].split(",")
            edge_ids = row["edge_ids_str"].split(",") if row["edge_ids_str"] else []

            steps: List[PathStep] = []
            for i, nid in enumerate(node_ids):
                node = self.get_node(nid)
                if not node:
                    continue
                edge = self.get_edge(edge_ids[i - 1]) if i > 0 and i - 1 < len(edge_ids) else None
                steps.append(PathStep(depth=i, node=node, edge=edge))

            return steps

    def traverse(
        self,
        start_node_id: str,
        max_depth: int = 2,
        direction: str = "outgoing",
        relationship_types: Optional[List[str]] = None,
        jurisdiction: Optional[str] = None,
        temporal_filter: Optional[Dict[str, Any]] = None,
        verification_status: Optional[str] = None,
        limit: int = 100,
    ) -> TraversalResult:
        """Perform bounded multi-hop traversal with filtering and cycle protection."""
        start_node = self.get_node(start_node_id)
        if start_node is None:
            raise NodeNotFoundError(f"Start node '{start_node_id}' does not exist.")

        max_depth = max(1, min(max_depth, 5))
        limit = max(1, min(limit, 1000))

        discovered_nodes: Dict[str, Node] = {start_node_id: start_node}
        discovered_edges: List[Edge] = []
        edge_ids_seen: Set[str] = set()
        paths: List[List[str]] = []

        wants_amended_by = relationship_types and "AMENDED_BY" in relationship_types
        canonical_rel_types = None
        if relationship_types:
            canonical_rel_types = [r for r in relationship_types if r != "AMENDED_BY"]

        rel_filter = ""
        rel_params: List[str] = []
        if canonical_rel_types:
            rel_filter = f"AND e.relationship_type IN ({','.join('?' for _ in canonical_rel_types)})"
            rel_params = list(canonical_rel_types)

        status_filter = ""
        status_params: List[str] = []
        if verification_status:
            status_filter = "AND e.verification_status = ?"
            status_params = [verification_status]

        branches = []
        branch_params: List[Any] = []

        # Outgoing branch (canonical edges)
        if direction in ("outgoing", "both") and (canonical_rel_types is None or len(canonical_rel_types) > 0):
            branches.append(f"""
                SELECT
                    e.target_id,
                    t.depth + 1,
                    t.path_str || ',' || e.target_id,
                    CASE WHEN t.edge_ids_str = '' THEN e.id ELSE t.edge_ids_str || ',' || e.id END
                FROM traverse_cte t
                JOIN kg_edges e ON t.current_id = e.source_id
                WHERE t.depth < ?
                  AND instr(',' || t.path_str || ',', ',' || e.target_id || ',') = 0
                  {rel_filter}
                  {status_filter}
            """)
            branch_params.extend([max_depth] + rel_params + status_params)

        # Virtual outgoing AMENDED_BY
        if direction in ("outgoing", "both") and wants_amended_by:
            branches.append(f"""
                SELECT
                    e.source_id,
                    t.depth + 1,
                    t.path_str || ',' || e.source_id,
                    CASE WHEN t.edge_ids_str = '' THEN e.id ELSE t.edge_ids_str || ',' || e.id END
                FROM traverse_cte t
                JOIN kg_edges e ON t.current_id = e.target_id
                WHERE t.depth < ?
                  AND instr(',' || t.path_str || ',', ',' || e.source_id || ',') = 0
                  AND e.relationship_type = 'AMENDS'
                  {status_filter}
            """)
            branch_params.extend([max_depth] + status_params)

        # Incoming branch (canonical edges)
        if direction in ("incoming", "both") and (canonical_rel_types is None or len(canonical_rel_types) > 0):
            branches.append(f"""
                SELECT
                    e.source_id,
                    t.depth + 1,
                    t.path_str || ',' || e.source_id,
                    CASE WHEN t.edge_ids_str = '' THEN e.id ELSE t.edge_ids_str || ',' || e.id END
                FROM traverse_cte t
                JOIN kg_edges e ON t.current_id = e.target_id
                WHERE t.depth < ?
                  AND instr(',' || t.path_str || ',', ',' || e.source_id || ',') = 0
                  {rel_filter}
                  {status_filter}
            """)
            branch_params.extend([max_depth] + rel_params + status_params)

        # Virtual incoming AMENDED_BY
        if direction in ("incoming", "both") and wants_amended_by:
            branches.append(f"""
                SELECT
                    e.target_id,
                    t.depth + 1,
                    t.path_str || ',' || e.target_id,
                    CASE WHEN t.edge_ids_str = '' THEN e.id ELSE t.edge_ids_str || ',' || e.id END
                FROM traverse_cte t
                JOIN kg_edges e ON t.current_id = e.source_id
                WHERE t.depth < ?
                  AND instr(',' || t.path_str || ',', ',' || e.target_id || ',') = 0
                  AND e.relationship_type = 'AMENDS'
                  {status_filter}
            """)
            branch_params.extend([max_depth] + status_params)

        if not branches:
            return TraversalResult(
                start_node_id=start_node_id,
                max_depth=max_depth,
                nodes=discovered_nodes,
                edges=discovered_edges,
                paths=paths,
            )

        combined_branches = "\nUNION ALL\n".join(branches)

        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cte_sql = f"""
            WITH RECURSIVE traverse_cte(current_id, depth, path_str, edge_ids_str) AS (
                SELECT
                    ? AS current_id,
                    0 AS depth,
                    ? AS path_str,
                    '' AS edge_ids_str

                UNION ALL

                {combined_branches}
            )
            SELECT DISTINCT current_id, depth, path_str, edge_ids_str
            FROM traverse_cte
            WHERE depth > 0
            ORDER BY depth ASC
            LIMIT ?;
            """
            params = [start_node_id, start_node_id] + branch_params + [limit]
            cursor.execute(cte_sql, params)
            rows = cursor.fetchall()

            for row in rows:
                path_nodes = row["path_str"].split(",")
                paths.append(path_nodes)

                for nid in path_nodes:
                    if nid not in discovered_nodes:
                        n = self.get_node(nid)
                        if n:
                            # Jurisdiction filter
                            if jurisdiction and n.jurisdiction.value != jurisdiction:
                                continue
                            # Temporal filter
                            if temporal_filter:
                                as_of = temporal_filter.get("as_of_date")
                                if as_of and not self.is_active_as_of(nid, as_of):
                                    continue
                                status_req = temporal_filter.get("temporal_status")
                                if status_req:
                                    tv = self.get_temporal_validity(nid)
                                    if not tv or tv.temporal_status.value != status_req:
                                        continue
                            discovered_nodes[nid] = n

                if row["edge_ids_str"]:
                    for eid in row["edge_ids_str"].split(","):
                        if eid and eid not in edge_ids_seen:
                            edge = self.get_edge(eid)
                            if edge:
                                discovered_edges.append(edge)
                                edge_ids_seen.add(eid)

        return TraversalResult(
            start_node_id=start_node_id,
            max_depth=max_depth,
            nodes=discovered_nodes,
            edges=discovered_edges,
            paths=paths,
        )

    # -------------------------------------------------------------------------
    # Internal Row Parsers
    # -------------------------------------------------------------------------

    def _row_to_node(self, row: sqlite3.Row) -> Node:
        """Parse SQLite row to Node Pydantic model."""
        attrs = {}
        if row["attributes_json"]:
            try:
                attrs = json.loads(row["attributes_json"])
            except Exception:
                attrs = {}

        return Node(
            id=row["id"],
            node_type=NodeType(row["node_type"]),
            canonical_name=row["canonical_name"],
            display_name=row["display_name"],
            jurisdiction=row["jurisdiction"],
            attributes=attrs,
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_edge(self, row: sqlite3.Row) -> Edge:
        """Parse SQLite row to Edge Pydantic model."""
        return Edge(
            id=row["id"],
            source_id=row["source_id"],
            target_id=row["target_id"],
            relationship_type=RelationshipType(row["relationship_type"]),
            relationship_category=RelationshipCategory(row["relationship_category"]),
            verification_status=VerificationStatus(row["verification_status"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def _row_to_provenance(self, row: sqlite3.Row) -> Provenance:
        """Parse SQLite row to Provenance Pydantic model."""
        return Provenance(
            id=row["id"],
            subject_id=row["subject_id"],
            subject_type=SubjectType(row["subject_type"]),
            corpus_document_id=row["corpus_document_id"],
            document_sha256=row["document_sha256"],
            source_chunk_id=row["source_chunk_id"],
            source_page_start=row["source_page_start"],
            source_page_end=row["source_page_end"],
            pinpoint_citation=row["pinpoint_citation"],
            supporting_text=row["supporting_text"],
            extraction_method=row["extraction_method"],
            verification_status=row["verification_status"],
            verified_by=row["verified_by"],
            last_verified_at=row["last_verified_at"],
            confidence_tier=row["confidence_tier"],
        )

    def _row_to_temporal(self, row: sqlite3.Row) -> TemporalValidity:
        """Parse SQLite row to TemporalValidity Pydantic model."""
        return TemporalValidity(
            id=row["id"],
            subject_id=row["subject_id"],
            publication_date=row["publication_date"],
            enactment_date=row["enactment_date"],
            commencement_date=row["commencement_date"],
            effective_from=row["effective_from"],
            effective_until=row["effective_until"],
            amendment_date=row["amendment_date"],
            supersession_date=row["supersession_date"],
            repeal_date=row["repeal_date"],
            temporal_status=TemporalStatus(row["temporal_status"]),
            version_id=row["version_id"],
            parent_version_id=row["parent_version_id"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def get_graph_counts(self) -> Dict[str, int]:
        """Return census counts of all tables in the graph database."""
        with self.connection_scope() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT count(*) as cnt FROM kg_nodes;")
            nodes = cursor.fetchone()["cnt"]
            cursor.execute("SELECT count(*) as cnt FROM kg_edges;")
            edges = cursor.fetchone()["cnt"]
            cursor.execute("SELECT count(*) as cnt FROM kg_provenance;")
            prov = cursor.fetchone()["cnt"]
            cursor.execute("SELECT count(*) as cnt FROM kg_temporal_validity;")
            temporal = cursor.fetchone()["cnt"]
            return {
                "nodes": nodes,
                "edges": edges,
                "provenance": prov,
                "temporal_records": temporal,
            }
