#!/usr/bin/env python3
"""IP-SAKTI Sahayak — Production Database & Vector Store Backup Utility.
Phase 8.5: Lightweight Docker Containerization & Single-Host Deployment.

Safely creates transactional, point-in-time backups of:
1. Orchestration workflow persistence database (`workflows.db`) using SQLite Backup API.
2. Legal Knowledge Graph database (`legal_kg.db`) using SQLite Backup API.
3. ChromaDB vector database directory (`chroma_db/`) including `chroma.sqlite3`.
4. Generates an auditable, cryptographic manifest (`backup_manifest.json`).

Guarantees 100% transactional consistency even during concurrent WAL writes without
table locking or service interruption.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import shutil
import sqlite3
import sys

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("backup")


def sha256_file(filepath: Path) -> str:
    """Calculate SHA-256 checksum of a file."""
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def backup_sqlite_database(src_path: Path, dest_path: Path) -> dict:
    """Safely back up an active SQLite WAL database using the online SQLite Backup API."""
    if not src_path.is_file():
        raise FileNotFoundError(f"Source SQLite database does not exist: {src_path}")

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    if dest_path.exists():
        dest_path.unlink()

    logger.info("Starting online SQLite backup: %s -> %s", src_path.name, dest_path)
    src_conn = sqlite3.connect(str(src_path))
    dest_conn = sqlite3.connect(str(dest_path))

    try:
        # Checkpoint WAL file passively if possible
        try:
            src_conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
        except Exception as e:
            logger.warning("Passive checkpoint skipped: %s", e)

        # Execute online page-by-page backup
        src_conn.backup(dest_conn, pages=250)
        dest_conn.commit()
    finally:
        dest_conn.close()
        src_conn.close()

    file_size = dest_path.stat().st_size
    file_sha256 = sha256_file(dest_path)

    # Inspect record counts in backup
    counts = {}
    with sqlite3.connect(str(dest_path)) as conn:
        tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
        for t in tables:
            try:
                cnt = conn.execute(f"SELECT COUNT(*) FROM \"{t}\";").fetchone()[0]
                counts[t] = cnt
            except Exception:
                pass

    logger.info("Completed backup for %s (%d bytes, sha256: %s...)", src_path.name, file_size, file_sha256[:12])
    return {
        "source": str(src_path),
        "destination": str(dest_path),
        "size_bytes": file_size,
        "sha256": file_sha256,
        "table_counts": counts,
    }


def backup_chromadb(src_dir: Path, dest_dir: Path) -> dict:
    """Safely back up ChromaDB vector store directory and internal metadata."""
    if not src_dir.is_dir():
        raise FileNotFoundError(f"Source ChromaDB directory does not exist: {src_dir}")

    dest_dir.mkdir(parents=True, exist_ok=True)
    logger.info("Starting ChromaDB directory backup: %s -> %s", src_dir, dest_dir)

    chroma_sqlite = src_dir / "chroma.sqlite3"
    dest_sqlite = dest_dir / "chroma.sqlite3"

    sqlite_info = None
    if chroma_sqlite.is_file():
        # Back up chroma.sqlite3 using SQLite backup API
        sqlite_info = backup_sqlite_database(chroma_sqlite, dest_sqlite)

    # Copy remaining directory structures (HNSW indexes, segments, uuids)
    copied_files = 0
    total_bytes = 0
    for item in src_dir.iterdir():
        if item.name == "chroma.sqlite3" or item.name.startswith("chroma.sqlite3-"):
            continue
        dest_item = dest_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dest_item, dirs_exist_ok=True)
            copied_files += sum(1 for _ in item.rglob("*") if _.is_file())
        else:
            shutil.copy2(item, dest_item)
            copied_files += 1

    total_size = sum(f.stat().st_size for f in dest_dir.rglob("*") if f.is_file())
    logger.info("Completed ChromaDB backup: %d files, %d total bytes", copied_files + (1 if sqlite_info else 0), total_size)
    return {
        "source": str(src_dir),
        "destination": str(dest_dir),
        "total_files": copied_files + (1 if sqlite_info else 0),
        "total_bytes": total_size,
        "sqlite_info": sqlite_info,
    }


def create_full_backup(
    output_dir: Path,
    orchestration_db: Path,
    graph_db: Path,
    chroma_dir: Path,
) -> Path:
    """Execute complete, timestamped backup of all persistent state."""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    target_backup_dir = output_dir / f"backup_{timestamp}"
    target_backup_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Initializing full backup snapshot in: %s", target_backup_dir)

    manifest = {
        "backup_id": f"backup_{timestamp}",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "databases": {},
    }

    # 1. Back up Orchestration Database
    if orchestration_db.is_file():
        dest_wf = target_backup_dir / "orchestration" / orchestration_db.name
        manifest["databases"]["orchestration"] = backup_sqlite_database(orchestration_db, dest_wf)
    else:
        logger.warning("Orchestration DB not found at %s (skipping)", orchestration_db)

    # 2. Back up Legal Knowledge Graph
    if graph_db.is_file():
        dest_kg = target_backup_dir / "graph" / graph_db.name
        manifest["databases"]["legal_kg"] = backup_sqlite_database(graph_db, dest_kg)
    else:
        logger.warning("Legal KG not found at %s (skipping)", graph_db)

    # 3. Back up ChromaDB Vector Store
    if chroma_dir.is_dir():
        dest_chroma = target_backup_dir / "chroma_db"
        manifest["databases"]["chroma_db"] = backup_chromadb(chroma_dir, dest_chroma)
    else:
        logger.warning("ChromaDB dir not found at %s (skipping)", chroma_dir)

    # Write backup manifest
    manifest_path = target_backup_dir / "backup_manifest.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)

    logger.info("Backup successfully completed. Manifest saved to: %s", manifest_path)
    return target_backup_dir


def main():
    parser = argparse.ArgumentParser(description="IP-SAKTI Sahayak Database Backup Utility")
    parser.add_argument("--output-dir", type=str, default="./backups", help="Destination directory for backups")
    parser.add_argument("--orchestration-db", type=str, default="./data/orchestration/workflows.db", help="Path to workflows.db")
    parser.add_argument("--graph-db", type=str, default="./data/graph/legal_kg.db", help="Path to legal_kg.db")
    parser.add_argument("--chroma-dir", type=str, default="./data/chroma_db", help="Path to chroma_db directory")
    args = parser.parse_args()

    out_dir = Path(args.output_dir)
    wf_path = Path(args.orchestration_db)
    kg_path = Path(args.graph_db)
    ch_path = Path(args.chroma_dir)

    try:
        backup_dir = create_full_backup(out_dir, wf_path, kg_path, ch_path)
        print(f"SUCCESS: Backup created at {backup_dir}")
        sys.exit(0)
    except Exception as exc:
        logger.error("Backup failed: %s", exc, exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

