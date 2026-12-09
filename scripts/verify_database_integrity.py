#!/usr/bin/env python3
"""IP-SAKTI Sahayak — Database Integrity and PRAGMA Check Utility.
Phase 8.6: Final Production Verification & Acceptance.
"""

from pathlib import Path
import sqlite3
import sys

def check_db(name: str, rel_path: str):
    p = Path(rel_path)
    print(f"\n=== Checking {name} ({rel_path}) ===")
    if not p.is_file():
        print(f"ERROR: {name} not found at {p.resolve()}")
        return False

    conn = sqlite3.connect(str(p))
    conn.execute("PRAGMA foreign_keys = ON;")

    # 1. Integrity check
    integrity = conn.execute("PRAGMA integrity_check;").fetchall()
    print(f"  Integrity Check: {integrity}")
    is_ok = len(integrity) == 1 and integrity[0][0] == "ok"

    # 2. Foreign Key Check
    fk = conn.execute("PRAGMA foreign_key_check;").fetchall()
    print(f"  Foreign Key Check: {fk}")
    is_fk_ok = len(fk) == 0

    # 3. Journal Mode
    j_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
    print(f"  Journal Mode: {j_mode}")

    # 4. Table inventory
    tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table';").fetchall()]
    print(f"  Tables ({len(tables)}): {tables}")

    if "schema_migrations" in tables:
        vers = conn.execute("SELECT max(version) FROM schema_migrations;").fetchone()[0]
        print(f"  Schema Migration Version: {vers}")

    conn.close()
    return is_ok and is_fk_ok

if __name__ == "__main__":
    ok_wf = check_db("workflows.db", "data/orchestration/workflows.db")
    ok_kg = check_db("legal_kg.db", "data/graph/legal_kg.db")
    if ok_wf and ok_kg:
        print("\nAll database integrity and foreign key checks PASSED!")
        sys.exit(0)
    else:
        print("\nDatabase check FAILED!")
        sys.exit(1)

