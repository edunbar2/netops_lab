"""Read the lab catalog from its folder.

The folder has one directory per lab, so a lab can be added or edited on its own:

    catalog.json                    settings that apply to every lab
    device_templates.json           the GNS3 template behind each kind of device
    topologies/<topology>.json      devices and cables, shared by labs
    study_plans/<plan>.json         an ordered list of labs
    tracks/<track>.json             a learning path on the site: modules of lessons and labs
    lessons/<lesson>.md             a page that explains an idea, see lesson_file.py
    skill_checks/<track>.md         questions that suggest where to start, see skill_check_file.py
    labs/<lab>/lab.json             what the lab is about, its faults, hints and answers
    labs/<lab>/config_changes.json  how the starting and finished configs differ from the topology
    labs/<lab>/walkthrough.md       the steps, if they have been written
    labs/<lab>/variant_<name>.json  only what differs when the lab runs on other device images
    labs/<lab>/walkthrough_<name>.md  the steps for that variant, because its port names can differ
    labs/<lab>/checks.json          how to find out whether the lab is solved, see checks_file.py
    labs/<lab>/checks_<name>.json   the same for that variant
    labs/<lab>/questions.md         questions for a lab with nothing to configure, see questions_file.py

`read_catalog` joins these into one dictionary. It still reads a catalog kept in a single JSON file.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict

from netops_labs.catalog.checks_file import ChecksError, parse_checks
from netops_labs.catalog.lesson_file import LessonError, parse_lesson
from netops_labs.catalog.questions_file import parse_lab_questions
from netops_labs.catalog.skill_check_file import parse_skill_check
from netops_labs.catalog.walkthrough_file import WalkthroughError, parse_walkthrough

SHARED_FILE = "catalog.json"
DEVICE_TEMPLATES_FILE = "device_templates.json"
LAB_FILE = "lab.json"
CONFIG_CHANGES_FILE = "config_changes.json"
QUESTIONS_FILE = "questions.md"
VARIANT_PREFIX = "variant_"

# Up to 4.0 the whole catalog was one file with this name, and saved settings may still point to it.
OLD_CATALOG_FILE = "ccnp_encor_lab_catalog.json"


class CatalogError(ValueError):
    """A catalog file is missing or cannot be understood. The message names the file."""


def walkthrough_file(variant: str = "") -> str:
    return f"walkthrough_{variant}.md" if variant else "walkthrough.md"


def checks_file(variant: str = "") -> str:
    return f"checks_{variant}.json" if variant else "checks.json"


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
    catalog["tracks"] = _read_folder(path / "tracks")
    catalog["lessons"] = _read_pages(path / "lessons", parse_lesson)
    catalog["skill_checks"] = _read_pages(path / "skill_checks", parse_skill_check)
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


def _read_pages(folder: Path, parse: Callable[[str], Dict[str, Any]]) -> Dict[str, Any]:
    pages = {}
    for file in sorted(folder.glob("*.md")):
        try:
            pages[file.stem] = parse(file.read_text(encoding="utf-8"))
        except LessonError as exc:
            raise CatalogError(f"{file}: {exc}") from exc
    return pages


def _read_labs(folder: Path) -> Dict[str, Any]:
    labs: Dict[str, Any] = {}
    for lab_folder in sorted(entry for entry in folder.iterdir() if entry.is_dir()):
        lab_id = lab_folder.name
        lab = _read_object(lab_folder / LAB_FILE)
        if (lab_folder / CONFIG_CHANGES_FILE).exists():
            lab.update(_read_object(lab_folder / CONFIG_CHANGES_FILE))
        found = {lab_id: _with_own_files(lab, lab_folder)}
        for file in sorted(lab_folder.glob(f"{VARIANT_PREFIX}*.json")):
            name = file.stem[len(VARIANT_PREFIX) :]
            found[f"{lab_id}_{name}"] = _with_own_files({**lab, **_read_object(file)}, lab_folder, name)
        repeated = labs.keys() & found.keys()
        if repeated:
            raise CatalogError(f"{lab_folder} repeats the lab {sorted(repeated)[0]}")
        labs.update(found)
    return labs


def _with_own_files(lab: Dict[str, Any], folder: Path, variant: str = "") -> Dict[str, Any]:
    """Add the files that a variant does not share with its lab."""
    return {
        **lab,
        **_read_walkthrough(folder / walkthrough_file(variant)),
        **_read_checks(folder / checks_file(variant)),
        **_read_questions(folder / QUESTIONS_FILE),
    }


def _read_questions(file: Path) -> Dict[str, Any]:
    if not file.exists():
        return {}
    try:
        return {"questions": parse_lab_questions(file.read_text(encoding="utf-8"))}
    except LessonError as exc:
        raise CatalogError(f"{file}: {exc}") from exc


def _read_checks(file: Path) -> Dict[str, Any]:
    if not file.exists():
        return {}
    try:
        return {"automatic_checks": parse_checks(_read_object(file))}
    except ChecksError as exc:
        raise CatalogError(f"{file}: {exc}") from exc


def _read_walkthrough(file: Path) -> Dict[str, Any]:
    if not file.exists():
        return {}
    try:
        return {"walkthrough_steps": parse_walkthrough(file.read_text(encoding="utf-8"))}
    except WalkthroughError as exc:
        raise CatalogError(f"{file}: {exc}") from exc
