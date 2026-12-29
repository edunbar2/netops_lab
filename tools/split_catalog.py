#!/usr/bin/env python3
"""Turn a catalog kept in one JSON file into a catalog folder with one directory per lab.

    python tools/split_catalog.py my_catalog.json my_catalog/

The folder is read back at the end, to check that nothing was lost.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netops_labs.catalog.scenarios import scenario_concept_id  # noqa: E402
from netops_labs.catalog.storage import (  # noqa: E402
    CONFIG_CHANGES_FILE,
    DEVICE_TEMPLATES_FILE,
    LAB_FILE,
    SHARED_FILE,
    VARIANT_PREFIX,
    read_catalog,
    walkthrough_file,
)
from netops_labs.catalog.walkthrough_file import write_walkthrough  # noqa: E402

CONFIG_CHANGE_FIELDS = ("data_patches", "config_patches", "solution_data_patches")
OWN_FILES = ("templates", "topologies", "scenarios", "study_plans")


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def split_catalog(catalog: Dict[str, Any], folder: Path) -> None:
    write_json(folder / SHARED_FILE, {key: value for key, value in catalog.items() if key not in OWN_FILES})
    write_json(folder / DEVICE_TEMPLATES_FILE, catalog["templates"])
    for name in ("topologies", "study_plans"):
        for item_id, item in catalog.get(name, {}).items():
            write_json(folder / name / f"{item_id}.json", item)
    for lab_id, lab in catalog["scenarios"].items():
        base_id = scenario_concept_id(lab_id, lab)
        if base_id != lab_id and base_id in catalog["scenarios"] and lab_id.startswith(f"{base_id}_"):
            write_variant(folder / "labs" / base_id, lab_id[len(base_id) + 1 :], lab, catalog["scenarios"][base_id])
        else:
            write_lab(folder / "labs" / lab_id, lab)


def write_lab(folder: Path, lab: Dict[str, Any]) -> None:
    changes = {field: lab[field] for field in CONFIG_CHANGE_FIELDS if field in lab}
    write_json(
        folder / LAB_FILE,
        {field: value for field, value in lab.items() if field not in changes and field != "walkthrough_steps"},
    )
    if changes:
        write_json(folder / CONFIG_CHANGES_FILE, changes)
    write_steps(folder / walkthrough_file(), lab)


def write_variant(folder: Path, name: str, variant: Dict[str, Any], base: Dict[str, Any]) -> None:
    missing = base.keys() - variant.keys() - {"walkthrough_steps"}
    if missing:
        raise SystemExit(f"{folder.name}_{name} has no {', '.join(sorted(missing))}, which its base lab has")
    differences = {
        field: value
        for field, value in variant.items()
        if field != "walkthrough_steps" and (field not in base or value != base[field])
    }
    write_json(folder / f"{VARIANT_PREFIX}{name}.json", differences)
    write_steps(folder / walkthrough_file(name), variant)


def write_steps(file: Path, lab: Dict[str, Any]) -> None:
    if lab.get("walkthrough_steps"):
        text = write_walkthrough(lab["title"], lab["walkthrough_steps"])
        file.write_text(text, encoding="utf-8", newline="\n")


def without_added_fields(catalog: Dict[str, Any]) -> Dict[str, Any]:
    """Level out what only a folder has: command groups in walkthroughs, and pages of the site."""
    for lab in catalog["scenarios"].values():
        for step in lab.get("walkthrough_steps", []):
            step.pop("command_groups", None)
    for site_part in ("tracks", "lessons", "skill_checks"):
        catalog.setdefault(site_part, {})
    return catalog


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Split a single-file catalog into a folder with one directory per lab."
    )
    parser.add_argument("source", type=Path, help="The catalog file.")
    parser.add_argument("folder", type=Path, help="Where to write the folder. It must not hold a catalog yet.")
    args = parser.parse_args()
    if (args.folder / "labs").exists() or (args.folder / SHARED_FILE).exists():
        raise SystemExit(f"{args.folder} already holds a catalog.")

    split_catalog(json.loads(args.source.read_text(encoding="utf-8")), args.folder)
    original = json.loads(args.source.read_text(encoding="utf-8"))
    if without_added_fields(read_catalog(args.folder)) != without_added_fields(original):
        raise SystemExit("The folder does not match the file. Keep using the file, and report this as a bug.")
    print(f"Wrote {len(original['scenarios'])} labs to {args.folder}. The folder holds the same catalog as the file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
