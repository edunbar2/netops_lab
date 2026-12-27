"""Find, read and locally adjust the lab catalog."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Dict, Optional

from netops_labs.catalog.storage import SHARED_FILE, CatalogError, current_catalog_path, is_catalog_folder, read_catalog
from netops_labs.paths import APP_DIR
from netops_labs.settings import find_optional_file, load_json_file

DEFAULT_CATALOG_FOLDER = "catalogs"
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
        p = current_catalog_path(Path(path))
        if not p.exists():
            print(f"Catalog not found: {p}", file=sys.stderr)
            raise SystemExit(2)
        return p

    for p in [Path.cwd() / DEFAULT_CATALOG_FOLDER, APP_DIR / DEFAULT_CATALOG_FOLDER]:
        if is_catalog_folder(p):
            return p

    print(f"Could not find {DEFAULT_CATALOG_FOLDER}/{SHARED_FILE}. Use --catalog.", file=sys.stderr)
    raise SystemExit(2)


def load_catalog(path: Optional[str]) -> Dict[str, Any]:
    p = find_catalog(path)
    try:
        data = read_catalog(p)
    except CatalogError as exc:
        print(f"The lab catalog cannot be used. {exc}", file=sys.stderr)
        raise SystemExit(2) from exc

    for key in ["templates", "topologies", "scenarios"]:
        if key not in data:
            print(f"Catalog missing required top-level key: {key}", file=sys.stderr)
            raise SystemExit(2)

    data["_catalog_path"] = str(p)
    data["_catalog_dir"] = str(p if p.is_dir() else p.parent)
    return data
