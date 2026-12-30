#!/usr/bin/env python3
"""Try labs on a real GNS3 server: build each one, confirm its fault, solve it, and remove it.

    python tools/try_labs.py --server http://gns3.example:3080 ccna_nf_interface_shutdown
    python tools/try_labs.py --server http://gns3.example:3080 --all
    python tools/try_labs.py --server http://gns3.example:3080 --changed-files changed.txt

Only labs with a checks.json can be tried. They run one after the other, to spare the server. With --at-once 3,
up to three run side by side, as long as the server has the memory for another one.
With --changed-files, a list of paths from a pull request, it tries the labs that those files affect.

Exit code: 0 if every lab works or there was nothing to try, 1 if a lab does not work, 2 if the labs
could not be tried.
"""

from __future__ import annotations

import argparse
import json
import re
import signal
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List, Set, Tuple

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netops_labs.catalog.loader import apply_template_overrides, load_catalog  # noqa: E402
from netops_labs.gns3.client import delete_project, request_json  # noqa: E402
from netops_labs.labs.sharing import abandoned  # noqa: E402
from tools.lab_runs import (  # noqa: E402
    PROJECT_PREFIX,
    CannotTry,
    LabRuns,
    add_shared_options,
    check_server,
    new_project_name,
    print_log,
    remove_projects,
    slowness,
    stop_gently,
)

PASSED, FAILED, NOT_TRIED = 0, 1, 2
# A change to one of these can break any lab.
SHARED_FILES = (
    "catalogs/catalog.json",
    "catalogs/device_templates.json",
    "config_templates/",
    "install/requirements.txt",
    "netops_labs/",
    "tools/lab_runs.py",
    "tools/try_labs.py",
)
# Only the learning site uses these.
SITE_FILES = ("netops_labs/learning/", "netops_labs/web/")
DEFAULT_OWNER = "manual"


def labs_with_checks(catalog: Dict[str, Any]) -> List[str]:
    return [lab_id for lab_id, lab in catalog["scenarios"].items() if "automatic_checks" in lab]


def affected_labs(catalog: Dict[str, Any], changed_files: Iterable[str]) -> Tuple[List[str], List[str]]:
    """Return the labs to try for these changes, and the changed labs that have no checks yet."""
    labs = catalog["scenarios"]
    affected: Set[str] = set()
    changed: Set[str] = set()
    for file in changed_files:
        parts = file.split("/")
        if file.startswith(SHARED_FILES) and not file.startswith(SITE_FILES):
            affected.update(labs)
        elif parts[:2] == ["catalogs", "topologies"]:
            affected.update(lab_id for lab_id, lab in labs.items() if lab["topology"] == Path(file).stem)
        elif parts[:2] == ["catalogs", "labs"] and len(parts) == 4:
            changed.add(_lab_of_file(parts[2], parts[3]))
    checked = labs_with_checks(catalog)
    # A lab's variants are built from its files too.
    changed_checked = {lab_id for lab_id in checked if lab_id in changed or labs[lab_id].get("concept_id") in changed}
    to_try = [lab_id for lab_id in checked if lab_id in affected | changed_checked]
    return to_try, sorted(lab_id for lab_id in changed & labs.keys() if lab_id not in checked)


def _lab_of_file(folder: str, file: str) -> str:
    """Name the lab that a file in a lab's folder describes, which can be a variant."""
    variant = re.fullmatch(r"(?:variant|walkthrough|checks)_(\w+)\.(?:json|md)", file)
    return f"{folder}_{variant.group(1)}" if variant else folder


def remove_leftovers(server_url: str, owner: str) -> None:
    """Remove projects that an earlier run with the same owner could not, because it was cut off.

    A project that a run is still using stays, also when that run has the same owner.
    """
    projects = request_json("GET", server_url, "/v2/projects")
    ours = [p for p in projects if p["name"].startswith(f"{PROJECT_PREFIX}_{owner}_")]
    gone = abandoned(server_url, ours)
    for project in gone:
        print(f"Removing {project['name']}, left behind by an earlier run", flush=True)
        delete_project(server_url, project["project_id"])
    for name in sorted({p["name"] for p in ours} - {p["name"] for p in gone}):
        print(f"Leaving {name}, which another run is using", flush=True)


def summarize(results: List[Dict[str, Any]], without_checks: List[str]) -> str:
    """Say in one line how it went. It becomes the text beside the check on a pull request."""
    failed = [result["lab"] for result in results if not result["passed"]]
    if failed:
        return f"{len(failed)} of {len(results)} labs failed: {', '.join(failed)}"
    summary = f"{len(results)} of {len(results)} labs work" if results else "No lab with checks is affected"
    return summary + (f". {len(without_checks)} changed without checks" if without_checks else "")


def try_side_by_side(
    options: argparse.Namespace, catalog: Dict[str, Any], lab_ids: List[str], results: List[Dict[str, Any]]
) -> None:
    """Try the labs, and add their results as they come. Every project is removed, also when it is stopped."""
    waiting = list(lab_ids)
    in_doubt: List[str] = []  # Projects that may not have been removed.
    runs = LabRuns(options, catalog)
    with tempfile.TemporaryDirectory() as logs:
        try:
            while waiting or runs.running:
                if waiting and runs.has_room_for(waiting[0]):
                    lab_id = waiting.pop(0)
                    runs.start(lab_id, new_project_name(options.owner, lab_id), Path(logs, f"{lab_id}.log"))
                for run in runs.wait():
                    print_log(run.log)
                    kind, content = run.ending
                    if kind != "result":
                        in_doubt.append(run.name)
                    runs.forget(run)
                    if kind != "result":
                        raise CannotTry(f"{run.lab_id}: {content}")
                    results.append(content)
        finally:
            for run in runs.stop_all("Stopping."):
                print_log(run.log)
                in_doubt.append(run.name)
            try:
                remove_projects(options.server, in_doubt)
            except (requests.RequestException, RuntimeError, ValueError) as exc:
                print(f"Look for these projects, they could not be removed: {', '.join(in_doubt)}. {exc}", flush=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Try labs on a real GNS3 server.")
    parser.add_argument("--server", required=True, help="GNS3 server URL.")
    what = parser.add_mutually_exclusive_group(required=True)
    what.add_argument("labs", nargs="*", default=[], help="Lab IDs.")
    what.add_argument("--all", action="store_true", help="Every lab that has checks.")
    what.add_argument("--changed-files", type=Path, help="A file with one changed path per line.")
    parser.add_argument(
        "--owner",
        default=DEFAULT_OWNER,
        help="Part of the project names. Give each place that runs this a name of its own. Default: manual.",
    )
    parser.add_argument(
        "--remove-leftovers",
        action="store_true",
        help="First remove projects of the same owner that no run is using any more.",
    )
    add_shared_options(parser)
    parser.add_argument("--results", type=Path, help="Write the results to this JSON file.")
    return parser


def main(arguments: List[str] | None = None) -> int:
    parser = build_parser()
    options = parser.parse_args(arguments)
    if not re.fullmatch(r"[A-Za-z0-9-]+", options.owner):
        parser.error("--owner can only have letters, digits and hyphens.")
    if options.remove_leftovers and options.owner == DEFAULT_OWNER:
        # Several people can be using the default at the same time.
        parser.error("--remove-leftovers needs an --owner of its own.")
    signal.signal(signal.SIGTERM, stop_gently)
    catalog = load_catalog(None)
    apply_template_overrides(catalog, None)
    without_checks: List[str] = []
    if options.all:
        lab_ids = labs_with_checks(catalog)
    elif options.changed_files:
        changed = options.changed_files.read_text(encoding="utf-8").splitlines()
        lab_ids, without_checks = affected_labs(catalog, changed)
    else:
        lab_ids = list(dict.fromkeys(options.labs))
        unknown = [lab_id for lab_id in lab_ids if lab_id not in labs_with_checks(catalog)]
        if unknown:
            parser.error(f"no such lab with checks: {', '.join(unknown)}")
    # A slow lab that starts last would keep the run going after the others are done.
    lab_ids = sorted(lab_ids, key=lambda lab_id: slowness(catalog, lab_id), reverse=True)
    print(f"Labs to try: {', '.join(lab_ids) or 'none'}", flush=True)
    if without_checks:
        print(f"Changed, but without checks: {', '.join(without_checks)}", flush=True)

    results: List[Dict[str, Any]] = []
    try:
        if lab_ids:
            check_server(options.server, options.memory_limit)
            if options.remove_leftovers:
                remove_leftovers(options.server, options.owner)
        try_side_by_side(options, catalog, lab_ids, results)
        exit_code = PASSED if all(result["passed"] for result in results) else FAILED
        summary = summarize(results, without_checks)
    except CannotTry as exc:
        exit_code, summary = NOT_TRIED, f"The labs could not be tried. {exc}"
    except KeyboardInterrupt:
        exit_code, summary = NOT_TRIED, "The run was stopped. Its labs were removed."
    print(f"\n{summary}", flush=True)
    if options.results:
        report = {"exit_code": exit_code, "summary": summary, "labs": results, "without_checks": without_checks}
        options.results.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
