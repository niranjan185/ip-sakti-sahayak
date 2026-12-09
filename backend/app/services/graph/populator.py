"""Controlled Production Graph Populator for IP-SAKTI Sahayak.

Populates data/graph/legal_kg.db with approved canonical entities, directed edges,
cryptographic provenance evidence, and temporal validities authorized by the
governance decision manifest.

Safety Features:
- Requiress an explicit GovernanceManifest with production_insert_authorized = True.
- Validates cryptographic checksums of all decision files before insertion.
- Performs automatic pre-population database backup if target DB already contains data.
- Executes within an atomic SQLite transaction with full rollback on failure.
- Enforces SQLite foreign key constraints (PRAGMA foreign_keys = ON).
- Verifies post-population database integrity (PRAGMA integrity_check and foreign_key_check).
- Completely idempotent: supports safe re-execution and clean rebuilds.
"""

from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import shutil
import sqlite3
import time
from typing import Any, Dict, List, Optional, Set

from pydantic import BaseModel, Field

from backend.app.services.graph.engine import GraphEngine
from backend.app.services.graph.extraction_models import (
    ExtractedEntity,
    RelationshipCandidate,
    TemporalCandidate,
)
from backend.app.services.graph.governance import GovernanceDecision, GovernanceManifest
from backend.app.services.graph.models import (
    ConfidenceTier,
    ExtractionMethod,
    NodeType,
    RelationshipCategory,
    RelationshipType,
    SubjectType,
    VerificationStatus,
)

logger = logging.getLogger(__name__)


class PopulationReport(BaseModel):
    """Execution report detailing production graph population outcome."""
    timestamp: str
    target_db_path: str
    schema_version: int
    nodes_inserted: int
    edges_inserted: int
    provenance_records_inserted: int
    temporal_records_inserted: int
    integrity_status: str
    foreign_key_violations_count: int
    backup_path: Optional[str] = None
    execution_time_seconds: float
    governance_manifest_id: str
    production_ready: bool


class GraphPopulator:
    """Production database population engine using schema v2 GraphEngine."""

    def __init__(
        self,
        db_path: str = "data/graph/legal_kg.db",
        governance_dir: str = "data/graph/staging/governance",
        staging_dir: str = "data/graph/staging/extraction",
        backup_dir: str = "data/graph/backup",
    ):
        self.db_path = Path(db_path)
        self.governance_dir = Path(governance_dir)
        self.staging_dir = Path(staging_dir)
        self.backup_dir = Path(backup_dir)

    def backup_database(self) -> Optional[Path]:
        """Create a timestamped backup of the production database if it exists and has content."""
        if not self.db_path.exists() or self.db_path.stat().st_size == 0:
            return None

        self.backup_dir.mkdir(parents=True, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        backup_file = self.backup_dir / f"legal_kg_backup_{ts}.db"
        shutil.copy2(self.db_path, backup_file)
        logger.info(f"Created database backup at '{backup_file}' ({backup_file.stat().st_size} bytes)")
        return backup_file

    def restore_database(self, backup_file: Path) -> None:
        """Restore database from backup file upon catastrophic failure."""
        if backup_file.exists():
            shutil.copy2(backup_file, self.db_path)
            logger.warning(f"Restored database from backup '{backup_file}'")

    def populate(self, force_rebuild: bool = False) -> PopulationReport:
        """Execute atomic population of the production knowledge graph."""
        start_time = time.time()
        now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

        # ---------------------------------------------------------------------
        # 1. Load and Verify Governance Manifest
        # ---------------------------------------------------------------------
        manifest_file = self.governance_dir / "governance_manifest.json"
        if not manifest_file.exists():
            raise FileNotFoundError(
                f"Governance manifest not found at '{manifest_file}'. Run GraphGovernanceService first."
            )

        with open(manifest_file, "r", encoding="utf-8") as f:
            manifest = GovernanceManifest.model_validate_json(f.read())

        if not manifest.production_insert_authorized:
            raise PermissionError(
                f"Production insertion is NOT authorized by manifest '{manifest.manifest_id}': {manifest.authorization_notes}"
            )

        # Verify decision file hashes
        for fname, expected_hash in manifest.output_decision_hashes.items():
            fpath = self.governance_dir / fname
            if not fpath.exists():
                raise FileNotFoundError(f"Required governance file '{fname}' missing from '{self.governance_dir}'")
            actual_hash = hashlib.sha256(fpath.read_bytes()).hexdigest()
            if actual_hash != expected_hash:
                raise ValueError(
                    f"Cryptographic hash mismatch for '{fname}': expected {expected_hash}, got {actual_hash}"
                )

        logger.info(f"Verified governance manifest '{manifest.manifest_id}'. Checksums valid.")

        # ---------------------------------------------------------------------
        # 2. Collect Approved Candidate IDs
        # ---------------------------------------------------------------------
        approved_entity_ids: Set[str] = set()
        with open(self.governance_dir / "entity_decisions.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    if d.get("decision") == GovernanceDecision.APPROVED.value:
                        approved_entity_ids.add(d["candidate_id"])

        approved_rel_ids: Set[str] = set()
        with open(self.governance_dir / "relationship_decisions.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    if d.get("decision") == GovernanceDecision.APPROVED.value:
                        approved_rel_ids.add(d["candidate_id"])

        approved_temp_subjects: Set[str] = set()
        with open(self.governance_dir / "temporal_decisions.jsonl", "r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    d = json.loads(line)
                    if d.get("decision") == GovernanceDecision.APPROVED.value:
                        approved_temp_subjects.add(d["subject_id"])

        logger.info(
            f"Approved for insertion: {len(approved_entity_ids)} entities, "
            f"{len(approved_rel_ids)} relationships, {len(approved_temp_subjects)} temporal subjects"
        )

        # ---------------------------------------------------------------------
        # 3. Pre-population Backup and Initialization
        # ---------------------------------------------------------------------
        backup_path = self.backup_database()

        if force_rebuild and self.db_path.exists():
            self.db_path.unlink()
            logger.info(f"Clean rebuild requested. Removed existing '{self.db_path}'.")

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        engine = GraphEngine(db_path=str(self.db_path))
        engine.initialize()

        nodes_inserted = 0
        edges_inserted = 0
        prov_inserted = 0
        temporal_inserted = 0

        try:
            # -----------------------------------------------------------------
            # 4. Atomic Transactional Insertion
            # -----------------------------------------------------------------
            with engine.transaction() as conn:
                cursor = conn.cursor()

                # A. Insert Approved Entities and Entity Provenance
                entities_file = self.staging_dir / "entities.jsonl"
                with open(entities_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if not line.strip():
                            continue
                        entity = ExtractedEntity.model_validate_json(line)
                        if entity.canonical_id not in approved_entity_ids:
                            continue

                        # Check if node already exists (idempotency)
                        cursor.execute("SELECT 1 FROM kg_nodes WHERE id = ?;", (entity.canonical_id,))
                        if cursor.fetchone() is None:
                            attrs_str = json.dumps(entity.attributes, ensure_ascii=False)
                            cursor.execute(
                                """
                                INSERT INTO kg_nodes (id, node_type, canonical_name, display_name, jurisdiction, attributes_json)
                                VALUES (?, ?, ?, ?, ?, ?);
                                """,
                                (
                                    entity.canonical_id,
                                    entity.node_type.value,
                                    entity.canonical_name,
                                    entity.display_name,
                                    entity.jurisdiction.value,
                                    attrs_str,
                                ),
                            )
                            nodes_inserted += 1

                        # Insert attached node provenance records
                        for prov in entity.provenance:
                            p_id = f"prov:{prov.subject_id}:{prov.source_chunk_id or 'root'}"
                            cursor.execute("SELECT 1 FROM kg_provenance WHERE id = ?;", (p_id,))
                            if cursor.fetchone() is None:
                                cursor.execute(
                                    """
                                    INSERT INTO kg_provenance (
                                        id, subject_id, subject_type, corpus_document_id, document_sha256,
                                        source_chunk_id, source_page_start, source_page_end, pinpoint_citation,
                                        supporting_text, extraction_method, verification_status, verified_by, confidence_tier
                                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                                    """,
                                    (
                                        p_id,
                                        entity.canonical_id,
                                        SubjectType.NODE.value,
                                        prov.corpus_document_id,
                                        prov.document_sha256,
                                        prov.source_chunk_id,
                                        prov.source_page_start,
                                        prov.source_page_end,
                                        prov.pinpoint_citation,
                                        prov.supporting_text,
                                        prov.extraction_method.value,
                                        VerificationStatus.VERIFIED.value,
                                        prov.verified_by,
                                        prov.confidence_tier.value,
                                    ),
                                )
                                prov_inserted += 1

                # B. Insert Approved Relationships and Atomic Edge Provenance
                rel_file = self.staging_dir / "relationship_candidates.jsonl"
                with open(rel_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if not line.strip():
                            continue
                        rel = RelationshipCandidate.model_validate_json(line)
                        if rel.candidate_id not in approved_rel_ids:
                            continue

                        # Check if edge already exists
                        cursor.execute("SELECT 1 FROM kg_edges WHERE id = ?;", (rel.candidate_id,))
                        if cursor.fetchone() is None:
                            cursor.execute(
                                """
                                INSERT INTO kg_edges (id, source_id, target_id, relationship_type, relationship_category, verification_status)
                                VALUES (?, ?, ?, ?, ?, ?);
                                """,
                                (
                                    rel.candidate_id,
                                    rel.source_id,
                                    rel.target_id,
                                    rel.relationship_type.value,
                                    rel.relationship_category.value,
                                    VerificationStatus.VERIFIED.value,
                                ),
                            )
                            edges_inserted += 1

                        # Insert attached edge provenance
                        for prov in rel.provenance:
                            p_id = f"prov:{rel.candidate_id}"
                            cursor.execute("SELECT 1 FROM kg_provenance WHERE id = ?;", (p_id,))
                            if cursor.fetchone() is None:
                                cursor.execute(
                                    """
                                    INSERT INTO kg_provenance (
                                        id, subject_id, subject_type, corpus_document_id, document_sha256,
                                        source_chunk_id, source_page_start, source_page_end, pinpoint_citation,
                                        supporting_text, extraction_method, verification_status, verified_by, confidence_tier
                                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                                    """,
                                    (
                                        p_id,
                                        rel.candidate_id,
                                        SubjectType.EDGE.value,
                                        prov.corpus_document_id,
                                        prov.document_sha256,
                                        prov.source_chunk_id,
                                        prov.source_page_start,
                                        prov.source_page_end,
                                        prov.pinpoint_citation,
                                        prov.supporting_text,
                                        prov.extraction_method.value,
                                        VerificationStatus.VERIFIED.value,
                                        prov.verified_by,
                                        prov.confidence_tier.value,
                                    ),
                                )
                                prov_inserted += 1

                # C. Insert Approved Temporal Validities
                temp_file = self.staging_dir / "temporal_candidates.jsonl"
                with open(temp_file, "r", encoding="utf-8") as f:
                    for line in f:
                        if not line.strip():
                            continue
                        temp = TemporalCandidate.model_validate_json(line)
                        if temp.subject_id not in approved_temp_subjects:
                            continue

                        # Check if temporal record already exists for subject
                        cursor.execute("SELECT id FROM kg_temporal_validity WHERE subject_id = ?;", (temp.subject_id,))
                        row = cursor.fetchone()
                        if row is None:
                            tv_id = f"tv:{temp.subject_id}"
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
                                    temp.subject_id,
                                    temp.publication_date,
                                    temp.enactment_date,
                                    temp.commencement_date,
                                    temp.effective_from,
                                    temp.effective_until,
                                    temp.amendment_date,
                                    temp.supersession_date,
                                    temp.repeal_date,
                                    temp.temporal_status.value,
                                    temp.version_id,
                                    temp.parent_version_id,
                                ),
                            )
                            temporal_inserted += 1

                # -------------------------------------------------------------
                # 5. Database Integrity & Foreign Key Verification
                # -------------------------------------------------------------
                cursor.execute("PRAGMA foreign_key_check;")
                fk_violations = cursor.fetchall()
                if fk_violations:
                    raise sqlite3.IntegrityError(f"Foreign key violations detected: {fk_violations}")

                cursor.execute("PRAGMA integrity_check;")
                integrity_row = cursor.fetchone()
                integrity_status = integrity_row["integrity_check"] if integrity_row else "unknown"
                if integrity_status != "ok":
                    raise sqlite3.DatabaseError(f"Integrity check failed: {integrity_status}")

            elapsed = round(time.time() - start_time, 3)
            logger.info(
                f"Successfully populated production database '{self.db_path}' in {elapsed}s: "
                f"{nodes_inserted} nodes, {edges_inserted} edges, {prov_inserted} provenance records, "
                f"{temporal_inserted} temporal records."
            )

            report = PopulationReport(
                timestamp=now,
                target_db_path=str(self.db_path),
                schema_version=engine.get_schema_version(),
                nodes_inserted=nodes_inserted,
                edges_inserted=edges_inserted,
                provenance_records_inserted=prov_inserted,
                temporal_records_inserted=temporal_inserted,
                integrity_status=integrity_status,
                foreign_key_violations_count=len(fk_violations),
                backup_path=str(backup_path) if backup_path else None,
                execution_time_seconds=elapsed,
                governance_manifest_id=manifest.manifest_id,
                production_ready=True,
            )

            # Write population report artifact
            report_path = self.db_path.parent / "population_report.json"
            with open(report_path, "w", encoding="utf-8") as f:
                json.dump(report.model_dump(), f, indent=2, ensure_ascii=False)

            return report

        except Exception as e:
            logger.error(f"Population transaction failed: {e}")
            if backup_path:
                self.restore_database(backup_path)
            raise
        finally:
            engine.close()


if __name__ == "__main__":
    populator = GraphPopulator()
    res = populator.populate(force_rebuild=True)
    print("Population successful:")
    print(json.dumps(res.model_dump(), indent=2))
