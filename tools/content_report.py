#!/usr/bin/env python3
"""List what every lab and lesson still lacks for release 0.5.2, without a GNS3 server.

    python tools/content_report.py              counts for each track
    python tools/content_report.py --all        also every lab and lesson with what it lacks

The points come from "A lab is done when" and the 0.5.2 section of docs/ROADMAP.md. A lab counts as checked when it has a
checks.json, or questions.md for a lab with nothing to configure. The two walkthrough reviews are read
from lab.json, and count only when both names are there:

    "reviews": {"writing": "<who or pull request>", "hands_on": "<who or pull request>"}

Lessons still to be written come from the tables in docs/LESSON_PLAN.md. A written lesson needs quick
questions and a writing review. The review is read from catalogs/lessons/reviews.json, one entry per
lesson, by someone who did not write it:

    "how-a-firewall-decides": "<who or pull request>"

The run through each whole track is not recorded anywhere, so it is not counted here.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Tuple

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

from netops_labs.catalog.storage import read_catalog  # noqa: E402

# A lab that is in several tracks is counted once, in the first of these that lists it.
TRACKS = [
    "ccna-foundations",
    "ccnp-encor",
    "ccnp-enarsi",
    "network-troubleshooting",
    "secure-enclave-networking",
    "rhel9-operations",
]
POINTS = ["walkthrough", "check", "hints", "reviews"]
# These move to the CCNA v2.0 update, so 0.5.2 asks nothing of their walkthroughs. See docs/ROADMAP.md.
HELD_FOR_CCNA_V2 = {
    "ccna_svc_ntp_wrong_server",
    "ccna_auto_rest_wrong_http_verb",
    "ccna_auto_crud_mapping",
    "ccna_auto_api_auth_type",
    "ccna_auto_json_invalid",
    "ccna_auto_controller_roles",
    "ccna_wifi_guest_isolation_requirement",
}


def labs_of(track: Dict[str, Any]) -> List[str]:
    path = [item["lab"] for module in track.get("modules", []) for item in module["items"] if "lab" in item]
    return path + list(track.get("extra_practice", []))


def missing(folder: Path, lab: Dict[str, Any]) -> List[str]:
    lacks = []
    # A walkthrough would give a skill check away, so it needs none.
    needs_walkthrough = lab.get("lab_type") != "skill-check" and folder.name not in HELD_FOR_CCNA_V2
    if needs_walkthrough and not (folder / "walkthrough.md").is_file():
        lacks.append("walkthrough")
    if not ((folder / "checks.json").is_file() or (folder / "questions.md").is_file()):
        lacks.append("check")
    if lab.get("lab_type") == "troubleshooting" and not lab.get("hints"):
        lacks.append("hints")
    reviews = lab.get("reviews") or {}
    if needs_walkthrough and not (reviews.get("writing") and reviews.get("hands_on")):
        lacks.append("reviews")
    return lacks


def unreviewed_lessons(folder: Path, lessons: List[str]) -> List[str]:
    """Return the lessons with no writing review recorded in the lessons folder's reviews.json."""
    record = folder / "reviews.json"
    reviews = json.loads(record.read_text(encoding="utf-8")) if record.is_file() else {}
    return sorted(name for name in lessons if not reviews.get(name))


def planned_lessons(text: str) -> List[Tuple[str, str]]:
    """Return (track heading, lesson title) for each row of the tables in the lesson plan."""
    rows, heading = [], ""
    for line in text.splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
        match = re.match(r"\|\s*([^|]+?)\s*\|", line)
        if match and match.group(1) != "Lesson" and not set(match.group(1)) <= set("- :"):
            rows.append((heading, match.group(1)))
    return rows


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--all", action="store_true", help="list every lab and lesson with what it lacks")
    parser.add_argument("--catalog", type=Path, default=APP_DIR / "catalogs")
    args = parser.parse_args()

    catalog = read_catalog(args.catalog)
    lab_folders = args.catalog / "labs"
    # read_catalog also lists each image variant of a lab. Only the folders are labs of their own.
    labs = {name: lab for name, lab in catalog["scenarios"].items() if (lab_folders / name).is_dir()}
    lacks = {name: missing(lab_folders / name, lab) for name, lab in labs.items()}

    groups: Dict[str, List[str]] = {}
    seen: set = set()
    for track_id in TRACKS:
        groups[track_id] = [name for name in labs_of(catalog["tracks"][track_id]) if name not in seen]
        seen.update(groups[track_id])
    if set(labs) - seen:
        groups["no track"] = sorted(set(labs) - seen)

    print("| Track | Labs | " + " | ".join(f"No {point}" for point in POINTS) + " |")
    print("| --- |" + " --- |" * (len(POINTS) + 1))
    for track_id, names in [*groups.items(), ("All", list(labs))]:
        counts = Counter(point for name in names for point in lacks[name])
        print(f"| {track_id} | {len(names)} | " + " | ".join(str(counts[point]) for point in POINTS) + " |")

    planned = planned_lessons((APP_DIR / "docs" / "LESSON_PLAN.md").read_text(encoding="utf-8"))
    without_questions = sorted(name for name, page in catalog["lessons"].items() if not page.get("questions"))
    unreviewed = unreviewed_lessons(args.catalog / "lessons", list(catalog["lessons"]))
    print(
        f"\nLessons written: {len(catalog['lessons'])}. Without quick questions: {len(without_questions)}. "
        f"Without a writing review: {len(unreviewed)}."
    )
    print(f"Lessons still to write: {len(planned)}.")
    for heading, count in Counter(heading for heading, _ in planned).items():
        print(f"- {heading}: {count}")

    if args.all:
        for track_id, names in groups.items():
            print(f"\n## {track_id}\n\n| Lab | Type | Lacks |\n| --- | --- | --- |")
            for name in names:
                print(f"| `{name}` | {labs[name]['lab_type']} | {', '.join(lacks[name]) or 'nothing'} |")
        print("\n## Lessons to write or finish\n")
        for heading, title in planned:
            print(f"- {heading}: {title}")
        for name in without_questions:
            print(f"- {name}: no quick questions")
        for name in unreviewed:
            print(f"- {name}: no writing review")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
