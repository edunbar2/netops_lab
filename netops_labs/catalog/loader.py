"""Find, read and locally adjust the lab catalog."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from netops_labs.paths import APP_DIR
from netops_labs.settings import find_optional_file, load_json_file

DEFAULT_CATALOG_NAMES = ["catalogs/ccnp_encor_lab_catalog.json", "ccnp_encor_lab_catalog.json"]
DEFAULT_TEMPLATE_OVERRIDE_NAMES = ["config/template_overrides.local.json", "template_overrides.local.json"]


def apply_template_overrides(catalog: Dict[str, Any], path: Optional[str]) -> None:
    p = find_optional_file(path, DEFAULT_TEMPLATE_OVERRIDE_NAMES)
    if not p:
        return
    data = load_json_file(p, "Template overrides")
    overrides = data.get("templates", data)
    if not isinstance(overrides, dict):
        print(f"Template overrides file must contain an object or a 'templates' object: {p}", file=sys.stderr)
        raise SystemExit(2)

    for key, override in overrides.items():
        if not isinstance(override, dict):
            continue
        if key not in catalog.get("templates", {}):
            print(f"Warning: template override key {key!r} is not present in the catalog; ignoring.", file=sys.stderr)
            continue
        merged = dict(catalog["templates"][key])
        for field, value in override.items():
            if field in ("notes", "description"):
                continue
            if value in ("", None):
                continue
            merged[field] = value
        catalog["templates"][key] = merged

    catalog["_template_overrides_path"] = str(p)


def find_catalog(path: Optional[str]) -> Path:
    if path:
        p = Path(path)
        if not p.exists():
            print(f"Catalog not found: {p}", file=sys.stderr)
            raise SystemExit(2)
        return p

    cwd = Path.cwd()
    for name in DEFAULT_CATALOG_NAMES:
        for p in [cwd / name, APP_DIR / name]:
            if p.exists():
                return p

    print("Could not find ccnp_encor_lab_catalog.json. Use --catalog.", file=sys.stderr)
    raise SystemExit(2)


def load_catalog(path: Optional[str]) -> Dict[str, Any]:
    p = find_catalog(path)
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"Catalog has invalid JSON: {p}", file=sys.stderr)
        print(exc, file=sys.stderr)
        raise SystemExit(2) from exc

    for key in ["templates", "topologies", "scenarios"]:
        if key not in data:
            print(f"Catalog missing required top-level key: {key}", file=sys.stderr)
            raise SystemExit(2)

    data["_catalog_path"] = str(p)
    data["_catalog_dir"] = str(p.parent)
    return data
