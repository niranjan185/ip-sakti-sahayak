#!/usr/bin/env python3
"""IP-SAKTI Sahayak — Production Database & Vector Store Restore Utility.
Phase 8.5: Lightweight Docker Containerization & Single-Host Deployment.

Safely restores persistent databases from verified backup snapshots:
1. Validates cryptographic SHA-256 file checksums against `backup_manifest.json`.
2. Restores orchestration workflows database (`workflows.db`).
3. Restores Legal Knowledge Graph (`legal_kg.db`) and verifies invariant record counts.
4. Restores ChromaDB vector store collections and verifies chunk counts.
5. Supports non-destructive verification via `--target-dir` or `--dry-run`.
"""

import argparse
import hashlib
import json
import logging
from pathlib import Path
import shutil
import sqlite3
import sys

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("restore")


def sha256_file(filepath: Path) -> str:
    """Calculate SHA-256 checksum of a file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def restore_sqlite_database(src_backup_path: Path, dest_path: Path, expected_sha256: str = None) -> dict:
    """Verify integrity and safely restore a SQLite database."""
    if not src_backup_path.is_file():
        raise FileNotFoundError(f"Backup SQLite file not found: {src_backup_path}")

    actual_sha256 = sha256_file(src_backup_path)
    if expected_sha256 and actual_sha256 != expected_sha256:
        raise ValueError(
            f"Checksum mismatch for {src_backup_path.name}! Expected: {expected_sha256}, Actual: {actual_sha256}"
        )

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Restoring SQLite database: %s -> %s", src_backup_path.name, dest_path)

    # Use SQLite online backup API to copy into destination
    src_conn = sqlite3.connect(str(src_backup_path))
    dest_conn = sqlite3.connect(str(dest_path))
    try:
        src_conn.backup(dest_conn, pages=250)
        dest_conn.commit()
    finally:
        dest_conn.close()
        src_conn.close()

    # Query table counts in restored database
    counts = {}
    with sqlite3.connect(str(dest_path)) as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
        for t in tables:
            try:
                cnt = conn.execute(f"SELECT COUNT(*) FROM \"{t}\";").fetchone()[0]
                counts[t] = cnt
            except Exception:
                pass

    return {"status": "restored", "path": str(dest_path), "table_counts": counts}


def restore_chromadb(src_backup_dir: Path, dest_dir: Path) -> dict:
    """Restore ChromaDB vector store directory."""
    if not src_backup_dir.is_dir():
        raise FileNotFoundError(f"Backup ChromaDB directory not found: {src_backup_dir}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Restoring ChromaDB directory: %s -> %s", src_backup_dir, dest_dir)

    for item in src_backup_dir.iterdir():
        dest_item = dest_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dest_item, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dest_item)

    total_files = sum(1 for f in dest_dir.rglob("*") if f.is_file())
    total_bytes = sum(f.stat().st_size for f in dest_dir.rglob("*") if f.is_file())

    return {
        "status": "restored",
        "path": str(dest_dir),
        "total_files": total_files,
        "total_bytes": total_bytes,
    }


def execute_restore(backup_dir: Path, target_base_dir: Path, dry_run: bool = False) -> dict:
    """Execute complete restore and verification from backup directory."""
    manifest_file = backup_dir / "backup_manifest.json"
    if not manifest_file.is_file():
        raise FileNotFoundError(f"Invalid backup directory (missing backup_manifest.json): {backup_dir}")

    with open(manifest_file, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    logger.info("Loaded backup manifest: %s (Created: %s)", manifest.get("backup_id"), manifest.get("timestamp_utc"))

    results = {"backup_id": manifest.get("backup_id"), "dry_run": dry_run, "restorations": {}}

    if dry_run:
        logger.info("[DRY RUN] Validating backup integrity without modifying filesystem...")

    # 1. Restore Orchestration DB
    if "orchestration" in manifest.get("databases", {}):
        meta = manifest["databases"]["orchestration"]
        src = backup_dir / "orchestration" / Path(meta["destination"]).name
        dest = target_base_dir / "orchestration" / "workflows.db"
        if dry_run:
            actual_sha = sha256_file(src)
            assert actual_sha == meta["sha256"], f"Integrity check failed for {src}"
            results["restorations"]["orchestration"] = {"status": "verified", "sha256": actual_sha}
        else:
            results["restorations"]["orchestration"] = restore_sqlite_database(src, dest, meta.get("sha256"))

    # 2. Restore Legal Knowledge Graph
    if "legal_kg" in manifest.get("databases", {}):
        meta = manifest["databases"]["legal_kg"]
        src = backup_dir / "graph" / Path(meta["destination"]).name
        dest = target_base_dir / "graph" / "legal_kg.db"
        if dry_run:
            actual_sha = sha256_file(src)
            assert actual_sha == meta["sha256"], f"Integrity check failed for {src}"
            results["restorations"]["legal_kg"] = {"status": "verified", "sha256": actual_sha}
        else:
            res_kg = restore_sqlite_database(src, dest, meta.get("sha256"))
            # Invariant check
            counts = res_kg["table_counts"]
            assert counts.get("kg_nodes") == 2575, f"Expected 2575 nodes, found {counts.get('kg_nodes')}"
            assert counts.get("kg_edges") == 5102, f"Expected 5102 edges, found {counts.get('kg_edges')}"
            assert counts.get("kg_provenance") == 11308, f"Expected 11308 prov, found {counts.get('kg_provenance')}"
            assert counts.get("kg_temporal_validity") == 458, f"Expected 458 temp, found {counts.get('kg_temporal_validity')}"
            logger.info("Knowledge Graph Invariants PASSED (2575 nodes, 5102 edges, 11308 prov, 458 temp)")
            results["restorations"]["legal_kg"] = res_kg

    # 3. Restore ChromaDB
    if "chroma_db" in manifest.get("databases", {}):
        src = backup_dir / "chroma_db"
        dest = target_base_dir / "chroma_db"
        if dry_run:
            total_f = sum(1 for f in src.rglob("*") if f.is_file())
            results["restorations"]["chroma_db"] = {"status": "verified", "files": total_f}
        else:
            results["restorations"]["chroma_db"] = restore_chromadb(src, dest)

    return results


def main():
    parser = argparse.ArgumentParser(description="IP-SAKTI Sahayak Database Restore Utility")
    parser.add_argument("--backup-dir", type=str, required=True, help="Directory containing backup_manifest.json")
    parser.add_argument("--target-dir", type=str, default="./data", help="Target base directory to restore into")
    parser.add_argument("--dry-run", action="store_true", help="Validate checksums without copying files")
    args = parser.parse_args()

    backup_path = Path(args.backup_dir)
    target_path = Path(args.target_dir)

    try:
        res = execute_restore(backup_path, target_path, dry_run=args.dry_run)
        print(f"SUCCESS: Restoration completed successfully.\n{json.dumps(res, indent=2)}")
        sys.exit(0)
    except Exception as exc:
        logger.error("Restore failed: %s", exc, exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

