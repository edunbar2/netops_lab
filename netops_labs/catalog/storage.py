"""Read the lab catalog from its folder.

The folder has one directory per lab, so a lab can be added or edited on its own:

    catalog.json                    settings that apply to every lab
    device_templates.json           the GNS3 template behind each kind of device
    topologies/<topology>.json      devices and cables, shared by labs
    study_plans/<plan>.json         an ordered list of labs
    labs/<lab>/lab.json             what the lab is about, its faults, hints and answers
    labs/<lab>/config_changes.json  how the starting and finished configs differ from the topology
    labs/<lab>/walkthrough.md       the steps, if they have been written
    labs/<lab>/variant_<name>.json  only what differs when the lab runs on other device images

`read_catalog` joins these into one dictionary. It still reads a catalog kept in a single JSON file.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from netops_labs.catalog.walkthrough_file import WalkthroughError, parse_walkthrough

SHARED_FILE = "catalog.json"
DEVICE_TEMPLATES_FILE = "device_templates.json"
LAB_FILE = "lab.json"
CONFIG_CHANGES_FILE = "config_changes.json"
WALKTHROUGH_FILE = "walkthrough.md"
VARIANT_PREFIX = "variant_"

# Up to 4.0 the whole catalog was one file with this name, and saved settings may still point to it.
OLD_CATALOG_FILE = "ccnp_encor_lab_catalog.json"


class CatalogError(ValueError):
    """A catalog file is missing or cannot be understood. The message names the file."""


def is_catalog_folder(path: Path) -> bool:
    return (path / SHARED_FILE).is_file()


def current_catalog_path(path: Path) -> Path:
    """Return the catalog folder when given one of its files or the old single file. Leave other paths alone."""
    if path.name in (SHARED_FILE, OLD_CATALOG_FILE) and is_catalog_folder(path.parent):
        return path.parent
    return path


def read_catalog(path: Path) -> Dict[str, Any]:
    path = current_catalog_path(path)
    if not path.is_dir():
        return _read_object(path)

    catalog = _read_object(path / SHARED_FILE)
    catalog["templates"] = _read_object(path / DEVICE_TEMPLATES_FILE)
    catalog["topologies"] = _read_folder(path / "topologies")
    catalog["scenarios"] = _read_labs(path / "labs")
    catalog["study_plans"] = _read_folder(path / "study_plans")
    return catalog


def _read_object(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise CatalogError(f"Could not read {path}: {exc.strerror}") from exc
    except ValueError as exc:
        raise CatalogError(f"Invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise CatalogError(f"{path} must hold a JSON object")
    return data


def _read_folder(folder: Path) -> Dict[str, Any]:
    return {file.stem: _read_object(file) for file in sorted(folder.glob("*.json"))}


def _read_labs(folder: Path) -> Dict[str, Any]:
    labs: Dict[str, Any] = {}
    for lab_folder in sorted(entry for entry in folder.iterdir() if entry.is_dir()):
        lab_id = lab_folder.name
        lab = _read_lab(lab_folder)
        found = {lab_id: lab}
        for file in sorted(lab_folder.glob(f"{VARIANT_PREFIX}*.json")):
            found[f"{lab_id}_{file.stem[len(VARIANT_PREFIX) :]}"] = {**lab, **_read_object(file)}
        repeated = labs.keys() & found.keys()
        if repeated:
            raise CatalogError(f"{lab_folder} repeats the lab {sorted(repeated)[0]}")
        labs.update(found)
    return labs


def _read_lab(folder: Path) -> Dict[str, Any]:
    lab = _read_object(folder / LAB_FILE)
    if (folder / CONFIG_CHANGES_FILE).exists():
        lab.update(_read_object(folder / CONFIG_CHANGES_FILE))
    walkthrough = folder / WALKTHROUGH_FILE
    if walkthrough.exists():
        try:
            lab["walkthrough_steps"] = parse_walkthrough(walkthrough.read_text(encoding="utf-8"))
        except WalkthroughError as exc:
            raise CatalogError(f"{walkthrough}: {exc}") from exc
    return lab
