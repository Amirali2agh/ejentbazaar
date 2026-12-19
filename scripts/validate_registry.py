#!/usr/bin/env python3
"""Validate every JSON manifest in registry/ (used by CI for PR submissions)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY = ROOT / "registry"
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")
REQUIRED = ("slug", "name", "description", "repo_url")


def validate_file(path: Path) -> list[str]:
    errors: list[str] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        return [f"{path.name}: invalid JSON ({exc})"]
    if not isinstance(data, dict):
        return [f"{path.name}: manifest must be a JSON object"]
    for key in REQUIRED:
        if not isinstance(data.get(key), str) or not data[key].strip():
            errors.append(f"{path.name}: missing or empty '{key}'")
    slug = data.get("slug", "")
    if isinstance(slug, str):
        if not SLUG_RE.match(slug):
            errors.append(f"{path.name}: invalid slug '{slug}'")
        if slug and path.stem != slug:
            errors.append(f"{path.name}: filename must match slug '{slug}.json'")
    name = data.get("name", "")
    if isinstance(name, str) and len(name.strip()) < 2:
        errors.append(f"{path.name}: name is too short")
    desc = data.get("description", "")
    if isinstance(desc, str) and len(desc.strip()) < 10:
        errors.append(f"{path.name}: description needs at least 10 characters")
    repo = data.get("repo_url", "")
    if isinstance(repo, str) and not repo.startswith(("http://", "https://")):
        errors.append(f"{path.name}: repo_url must start with http(s)://")
    for key in ("tags", "tools"):
        val = data.get(key, [])
        if not isinstance(val, list) or any(not isinstance(x, str) or not x.strip() for x in val):
            errors.append(f"{path.name}: '{key}' must be a list of non-empty strings")
    return errors


def main() -> int:
    files = sorted(REGISTRY.glob("*.json"))
    if not files:
        print("registry/: no manifests found")
        return 0
    all_errors: list[str] = []
    seen: set[str] = set()
    for path in files:
        errs = validate_file(path)
        all_errors.extend(errs)
        if not errs:
            slug = json.loads(path.read_text(encoding="utf-8"))["slug"]
            if slug in seen:
                all_errors.append(f"{path.name}: duplicate slug '{slug}'")
            seen.add(slug)
    if all_errors:
        print("Registry validation failed:")
        for err in all_errors:
            print(f"  - {err}")
        return 1
    print(f"Registry OK: {len(files)} manifests validated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
