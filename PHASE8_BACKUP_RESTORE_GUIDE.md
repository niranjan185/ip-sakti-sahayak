# IP-SAKTI Sahayak — Backup & Disaster Recovery Guide
## Phase 8.5: Lightweight Docker Containerization & Single-Host Deployment

**Project:** IP-SAKTI Sahayak  
**Milestone:** Phase 8.5  
**Architectural Authority:** ADR-015  

---

## 1. Executive Summary & WAL Backup Safety

IP-SAKTI Sahayak utilizes SQLite databases in **Write-Ahead Logging (WAL)** mode for:
1. Workflow state, task execution records, event journals, and idempotency records (`workflows.db`).
2. Legal Knowledge Graph statutory nodes, relationships, and temporal rules (`legal_kg.db`).
3. ChromaDB internal metadata catalog (`chroma.sqlite3`).

### Why Naive File Copying (`cp`) Fails in WAL Mode
In SQLite WAL mode:
- Active transactions write dirty pages to a separate `-wal` file (`workflows.db-wal`).
- The main `.db` file is updated only during periodic WAL checkpoints.
- Executing standard operating system copy commands (`cp`, `rsync`, `tar`) on a live database can read an inconsistent snapshot where pages in the main file and WAL file are out of sync, resulting in a **corrupt database (`SQLITE_CORRUPT`)** upon restore.

### The Approved Architecture: Online SQLite Backup API
In strict compliance with ADR-015, IP-SAKTI Sahayak implements online backups using SQLite's native C-level backup engine via Python's `sqlite3.Connection.backup()`:
- **Zero Lock Contention**: The backup operates as a concurrent reader without blocking active workflow insertions or user queries.
- **Transactional Atomicity**: Produces a consistent, fully reconciled point-in-time snapshot directly into a standalone `.db` file with WAL pages cleanly committed.
- **Online Execution**: Does not require stopping the backend application or taking containers offline.

---

## 2. Automated Backup Utility (`scripts/backup_databases.py`)

The utility script `scripts/backup_databases.py` automates the backup of all stateful components:
1. **Passive WAL Checkpointing**: Issues `PRAGMA wal_checkpoint(PASSIVE)` to minimize outstanding transaction buffers.
2. **Online SQLite Backups**: Backs up `workflows.db`, `legal_kg.db`, and `chroma.sqlite3` page-by-page.
3. **ChromaDB File Sync**: Recursively copies segment files, UUID index directories, and embeddings metadata.
4. **Cryptographic Manifest Generation**: Computes SHA-256 hashes for all database files and records table row counts in `backup_manifest.json`.

### 2.1. Executing a Manual Backup
From the host system (with virtualenv active) or inside the backend container:
```bash
# Execute full backup into ./backups directory
python scripts/backup_databases.py --output-dir ./backups
```
Expected output:
```text
[INFO] Initializing full backup snapshot in: backups/backup_20261108_064550
[INFO] Starting online SQLite backup: workflows.db -> backups/backup_20261108_064550/orchestration/workflows.db
[INFO] Completed backup for workflows.db (204800 bytes, sha256: 64d689291dcb...)
[INFO] Starting online SQLite backup: legal_kg.db -> backups/backup_20261108_064550/graph/legal_kg.db
[INFO] Completed backup for legal_kg.db (13455360 bytes, sha256: 2e97fdf94204...)
[INFO] Starting ChromaDB directory backup: data/chroma_db -> backups/backup_20261108_064550/chroma_db
[INFO] Starting online SQLite backup: chroma.sqlite3 -> backups/backup_20261108_064550/chroma_db/chroma.sqlite3
[INFO] Completed backup for chroma.sqlite3 (46788608 bytes, sha256: 4afc921a63df...)
[INFO] Completed ChromaDB backup: 14 files, 57863692 total bytes
[INFO] Backup successfully completed. Manifest saved to: backups/backup_20261108_064550/backup_manifest.json
SUCCESS: Backup created at backups/backup_20261108_064550
```

### 2.2. Executing a Backup from Docker Compose
```bash
docker compose exec backend python scripts/backup_databases.py --output-dir /app/data/backups
```

---

## 3. Cryptographic Manifest (`backup_manifest.json`)

Each backup directory contains a tamper-evident audit manifest:
```json
{
  "backup_id": "backup_20261108_064550",
  "timestamp_utc": "2026-11-08T06:45:50.248648+00:00",
  "databases": {
    "orchestration": {
      "source": "data/orchestration/workflows.db",
      "destination": "backups/backup_20261108_064550/orchestration/workflows.db",
      "size_bytes": 204800,
      "sha256": "64d689291dcb727918a287c9451de38e78f9f60f09a8037e96b79412f10d7a04",
      "table_counts": {
        "schema_migrations": 2,
        "workflows": 14,
        "workflow_tasks": 42,
        "workflow_events": 168,
        "users": 3,
        "refresh_tokens": 5
      }
    },
    "legal_kg": {
      "source": "data/graph/legal_kg.db",
      "destination": "backups/backup_20261108_064550/graph/legal_kg.db",
      "size_bytes": 13455360,
      "sha256": "2e97fdf94204128527a299042bce564ba1486bc0599bb8e7e17282b01da42b91",
      "table_counts": {
        "kg_nodes": 2575,
        "kg_edges": 5102,
        "kg_provenance": 11308,
        "kg_temporal_validity": 458
      }
    },
    "chroma_db": {
      "source": "data/chroma_db",
      "destination": "backups/backup_20261108_064550/chroma_db",
      "total_files": 14,
      "total_bytes": 57863692
    }
  }
}
```

---

## 4. Restoration & Disaster Recovery Procedure (`scripts/restore_databases.py`)

### 4.1. Non-Destructive Integrity Dry Run
Before modifying any live databases, verify backup integrity:
```bash
python scripts/restore_databases.py \
  --backup-dir ./backups/backup_20261108_064550 \
  --dry-run
```
This recomputes SHA-256 hashes for all backup files and validates them against the recorded manifest.

### 4.2. Safe Restoration to Alternate Target (Test Sandbox)
To test a restoration without touching active production files:
```bash
python scripts/restore_databases.py \
  --backup-dir ./backups/backup_20261108_064550 \
  --target-dir ./scratch/test_restore
```
The script validates that all core invariants are preserved:
- `kg_nodes` == 2,575
- `kg_edges` == 5,102
- `kg_provenance` == 11,308
- `kg_temporal_validity` == 458

### 4.3. Full Disaster Recovery (Production Restore)
In the event of hardware failure, catastrophic host corruption, or accidental volume deletion:

1. **Stop Application Containers**:
   ```bash
   docker compose down
   ```
2. **Execute Restoration**:
   ```bash
   python scripts/restore_databases.py \
     --backup-dir ./backups/backup_20261108_064550 \
     --target-dir ./data
   ```
3. **Verify Restored Invariants**:
   Ensure all table counts match expected baselines.
4. **Restart Application Containers**:
   ```bash
   docker compose up -d
   ```
5. **Verify Health Probes**:
   ```bash
   curl http://localhost/health/ready
   ```

---

## 5. Automated Backup Scheduling (Cron / Task Scheduler)

### Linux / Crontab (Daily Backup at 02:00 AM UTC with 30-Day Retention)
```bash
# Add to crontab via: crontab -e
0 2 * * * /usr/bin/docker compose -f /opt/ip-sakti-sahayak/docker-compose.yml exec -T backend python scripts/backup_databases.py --output-dir /app/data/backups >> /var/log/ipsakti_backup.log 2>&1
0 3 * * * find /opt/ip-sakti-sahayak/data/backups -mindepth 1 -maxdepth 1 -type d -mtime +30 -exec rm -rf {} +
```

