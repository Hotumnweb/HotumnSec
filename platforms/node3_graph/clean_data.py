# -*- coding: utf-8 -*-
"""Demo preparation: wipe graph data in Neo4j and clean generated exports.

This script only CLEANS. It never starts anything and never opens a window.
- If Neo4j is reachable: delete all nodes/relationships.
- If Neo4j is not running: skip the graph clean (warning only) and still clean exports/.

This is an ADMIN maintenance tool, not part of the read-only platform.
The web app itself never writes to Neo4j; only this clean script does.

Usage (normally called by clean.cmd):
    python clean_data.py
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

PLATFORM_DIR = Path(__file__).resolve().parent
if str(PLATFORM_DIR) not in sys.path:
    sys.path.insert(0, str(PLATFORM_DIR))

import config as platform_config  # noqa: E402

BATCH = 5000
KEEP_EXPORTS = {".gitignore"}


def clean_graph() -> None:
    from neo4j import GraphDatabase

    cfg, _note, _sources = platform_config.load_with_note()
    uri = cfg["neo4j_uri"]
    user = cfg["neo4j_user"]
    password = cfg["neo4j_password"]
    print(f"  Neo4j       : {uri} (user: {user})")

    driver = GraphDatabase.driver(uri, auth=(user, password), connection_timeout=5)
    try:
        try:
            driver.verify_connectivity()
        except Exception as exc:  # noqa: BLE001 - Neo4j down is not an error here
            print(f"  [SKIP] Neo4j is not reachable ({type(exc).__name__}).")
            print("         Graph was NOT cleaned. Start it with run.cmd first if needed.")
            return

        with driver.session() as session:
            before_nodes = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
            before_rels = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
            print(f"  Before      : {before_nodes} nodes / {before_rels} relationships")

            def _batch(tx):
                return (
                    tx.run(f"MATCH (n) WITH n LIMIT {BATCH} DETACH DELETE n")
                    .consume()
                    .counters.nodes_deleted
                )

            deleted = 0
            while True:
                count = session.execute_write(_batch)
                if not count:
                    break
                deleted += count
                print(f"  Deleting    : {deleted} nodes ...")

            after_nodes = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
            after_rels = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
            print(f"  After       : {after_nodes} nodes / {after_rels} relationships")
            if after_nodes or after_rels:
                print("  [WARN] Graph is not empty after clean.")
    finally:
        driver.close()


def clean_exports() -> int:
    export_dir = PLATFORM_DIR / "exports"
    if not export_dir.is_dir():
        print("  exports     : directory not found (nothing to clean)")
        return 0
    removed = 0
    for item in list(export_dir.iterdir()):
        if item.name in KEEP_EXPORTS:
            continue
        try:
            if item.is_dir():
                shutil.rmtree(item)
            else:
                item.unlink()
            removed += 1
        except OSError as exc:
            print(f"  [WARN] cannot remove {item.name}: {exc}")
    print(f"  exports     : removed {removed} generated item(s)")
    return 0


def main() -> int:
    print("Node3 clean data")
    print("----------------")
    clean_graph()
    exit_code = clean_exports()
    print()
    print("OK: clean finished." if exit_code == 0 else "FAILED: see warnings above.")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
