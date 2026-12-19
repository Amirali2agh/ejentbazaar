#!/usr/bin/env python3
"""Import registry/*.json manifests into the SQLite DB as approved MCPs.

Run after merging a manifest PR:  python scripts/import_registry.py
Existing rows with the same slug are updated in place.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import db as dbm  # noqa: E402

REGISTRY = ROOT / "registry"


def main() -> int:
    con = dbm.connect()
    dbm.init_db(con)
    added = updated = 0
    for path in sorted(REGISTRY.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        exists = con.execute("SELECT 1 FROM mcps WHERE slug = ?", (data["slug"],)).fetchone()
        values = (
            data["name"],
            data.get("description", ""),
            data["repo_url"],
            data.get("homepage_url", ""),
            data.get("author", ""),
            json.dumps(data.get("tags", []), ensure_ascii=False),
            json.dumps(data.get("tools", []), ensure_ascii=False),
            data.get("install_cmd", ""),
            data.get("auth", "none"),
            data["slug"],
        )
        if exists:
            con.execute(
                """UPDATE mcps SET name = ?, description = ?, repo_url = ?, homepage_url = ?,
                       author = ?, tags = ?, tools = ?, install_cmd = ?, auth = ?,
                       status = 'approved', reviewed_at = CURRENT_TIMESTAMP
                   WHERE slug = ?""",
                values,
            )
            updated += 1
        else:
            con.execute(
                """INSERT INTO mcps (name, description, repo_url, homepage_url, author, tags,
                       tools, install_cmd, auth, slug, status, reviewed_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved', CURRENT_TIMESTAMP)""",
                values,
            )
            added += 1
    con.commit()
    con.close()
    print(f"Registry imported: {added} added, {updated} updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
