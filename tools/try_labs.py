#!/usr/bin/env python3
"""Try labs on a real GNS3 server: build each one, confirm its fault, solve it, and remove it.

    python tools/try_labs.py --server http://gns3.example:3080 ccna_nf_interface_shutdown
    python tools/try_labs.py --server http://gns3.example:3080 --all
    python tools/try_labs.py --server http://gns3.example:3080 --changed-files changed.txt

Only labs with a checks.json can be tried. They run one after the other, to spare the server.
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
import time
import traceback
import uuid
from pathlib import Path
from typing import Any, Dict, Iterable, List, Set, Tuple

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netops_labs.catalog.loader import apply_template_overrides, load_catalog  # noqa: E402
from netops_labs.cli import apply_settings, resolve_node_actions  # noqa: E402
from netops_labs.cli import build_parser as build_generator_parser  # noqa: E402
from netops_labs.gns3.client import delete_project, explain_request_error, request_json  # noqa: E402
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs  # noqa: E402
from netops_labs.labs.trial import LabNotTested, TrialFailed, try_lab  # noqa: E402
from netops_labs.settings import load_app_config  # noqa: E402

PROJECT_PREFIX = "NetOpsLabsTrial"
PASSED, FAILED, NOT_TRIED = 0, 1, 2
# How long another lab gets to finish being built.
SECONDS_FOR_OTHER_BUILDS = 240
# A project where nothing changes for this long is not being built. Its devices were stopped on purpose.
SECONDS_WITHOUT_CHANGE = 20
SECONDS_BETWEEN_LOOKS = 5
# A change to one of these can break any lab.
SHARED_FILES = (
    "catalogs/catalog.json",
    "catalogs/device_templates.json",
    "config_templates/",
    "install/requirements.txt",
    "netops_labs/",
    "tools/try_labs.py",
)
# Only the learning site uses these.
SITE_FILES = ("netops_labs/learning/", "netops_labs/web/")
DEFAULT_OWNER = "manual"


class CannotTry(Exception):
    """The server is not available. That says nothing about the labs."""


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


def check_server(server_url: str, memory_limit: int) -> None:
    """Raise CannotTry unless the server answers and has memory to spare."""
    try:
        request_json("GET", server_url, "/v2/version")
        computes = request_json("GET", server_url, "/v2/computes")
    except (requests.RequestException, ValueError) as exc:
        raise CannotTry(explain_request_error(exc)) from exc
    for compute in computes or []:
        used = compute.get("memory_usage_percent") or 0
        if used > memory_limit:
            raise CannotTry(f"The GNS3 server uses {used:.0f}% of its memory. The limit is {memory_limit}%.")


def remove_leftovers(server_url: str, owner: str) -> None:
    """Remove projects that an earlier run with the same owner could not, because it was cut off."""
    for project in request_json("GET", server_url, "/v2/projects"):
        if project["name"].startswith(f"{PROJECT_PREFIX}_{owner}_"):
            print(f"Removing {project['name']}, left behind by an earlier run", flush=True)
            delete_project(server_url, project["project_id"])


def unfinished_projects(server_url: str) -> Dict[str, Dict[str, Any]]:
    """Return the open projects that have devices which are not running, by project id."""
    unfinished = {}
    for project in request_json("GET", server_url, "/v2/projects"):
        if project.get("status") != "opened":
            continue
        path = f"/v2/projects/{project['project_id']}"
        try:
            nodes = request_json("GET", server_url, f"{path}/nodes")
            if all(node["status"] == "started" for node in nodes):
                continue
            links = request_json("GET", server_url, f"{path}/links")
        except requests.HTTPError as exc:
            if exc.response.status_code in (403, 404):  # It was closed or removed in the meantime.
                continue
            raise
        unfinished[project["project_id"]] = {
            "name": project["name"],
            "devices": {node["node_id"]: node["status"] for node in nodes},
            "links": len(links),
        }
    return unfinished


def wait_for_other_builds(server_url: str, at_rest: Dict[str, Dict[str, Any]]) -> None:
    """Wait while somebody else builds a lab. GNS3 can give two IOL devices the same id if they are made together.

    `at_rest` remembers projects with stopped devices where nothing happens, as they were seen last. The next
    labs don't wait for them again, unless something in them has changed since.
    """
    start = time.monotonic()
    last_change: Dict[str, float] = {}
    seen: Dict[str, Dict[str, Any]] = {}
    announced = False
    while True:
        try:
            unfinished = unfinished_projects(server_url)
        except (requests.RequestException, ValueError) as exc:
            raise CannotTry(explain_request_error(exc)) from exc
        now = time.monotonic()
        others = {key: project for key, project in unfinished.items() if at_rest.get(key) != project}
        for key, project in others.items():
            if seen.get(key) != project:
                last_change[key] = now
        seen = others
        quiet = {key: project for key, project in others.items() if now - last_change[key] >= SECONDS_WITHOUT_CHANGE}
        at_rest.update(quiet)
        building = [project["name"] for key, project in others.items() if key not in quiet]
        if not building:
            return
        if now - start >= SECONDS_FOR_OTHER_BUILDS:
            print(f"Going on, although these projects are still changing: {', '.join(building)}", flush=True)
            return
        if not announced:
            print(f"Looking whether a lab is being built in: {', '.join(building)}", flush=True)
            announced = True
        time.sleep(SECONDS_BETWEEN_LOOKS)


def new_project_name(owner: str, lab_id: str) -> str:
    return f"{PROJECT_PREFIX}_{owner}_{lab_id}_{uuid.uuid4().hex[:8]}"


def try_one(options: argparse.Namespace, catalog: Dict[str, Any], lab_id: str, name: str) -> Dict[str, Any]:
    """Build the lab in a new project with this name, and say whether it works."""
    args = build_generator_parser().parse_args(
        ["--scenario", lab_id, "--server", options.server, "--name", name, "--out", str(options.out)]
    )
    apply_settings(args, load_app_config(None))
    resolve_node_actions(args)
    template_environment = create_template_environment(resolve_template_dirs(args, catalog))
    started = time.monotonic()
    result = {"lab": lab_id, "passed": False, "tested": True, "problem": ""}

    def report_stage(stage: str) -> None:
        print(f"\n===== {lab_id}: {stage} [{time.monotonic() - started:.0f} s] =====", flush=True)

    try:
        try_lab(args, catalog, template_environment, lab_id, report_stage)
        result["passed"] = True
    except TrialFailed as exc:
        result.update(problem=str(exc), tested=not isinstance(exc, LabNotTested))
    except Exception as exc:
        # Also when the project could not be removed. The next labs would only add to the mess.
        traceback.print_exc()
        raise CannotTry(f"{lab_id} was interrupted, look for the project {name}. {explain_request_error(exc)}") from exc
    result["seconds"] = round(time.monotonic() - started)
    print(f"\n{lab_id}: {'works' if result['passed'] else result['problem']}", flush=True)
    return result


def summarize(results: List[Dict[str, Any]], without_checks: List[str]) -> str:
    """Say in one line how it went. It becomes the text beside the check on a pull request."""
    failed = [result["lab"] for result in results if not result["passed"]]
    if failed:
        return f"{len(failed)} of {len(results)} labs failed: {', '.join(failed)}"
    summary = f"{len(results)} of {len(results)} labs work" if results else "No lab with checks is affected"
    return summary + (f". {len(without_checks)} changed without checks" if without_checks else "")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Try labs on a real GNS3 server, one at a time.")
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
        help="First remove projects of the same owner. Only when no other run of that owner is going on.",
    )
    parser.add_argument("--memory-limit", type=int, default=80, help="Don't start above this percentage. Default: 80.")
    parser.add_argument("--out", type=Path, default=Path("generated_labs"), help="Folder for the labs' files.")
    parser.add_argument("--results", type=Path, help="Write the results to this JSON file.")
    return parser


def stop_gently(*_: Any) -> None:
    # Raises in the middle of the work, so that the lab in progress is removed on the way out.
    signal.signal(signal.SIGTERM, signal.SIG_IGN)
    raise KeyboardInterrupt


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
        lab_ids = options.labs
        unknown = [lab_id for lab_id in lab_ids if lab_id not in labs_with_checks(catalog)]
        if unknown:
            parser.error(f"no such lab with checks: {', '.join(unknown)}")
    print(f"Labs to try: {', '.join(lab_ids) or 'none'}", flush=True)
    if without_checks:
        print(f"Changed, but without checks: {', '.join(without_checks)}", flush=True)

    results: List[Dict[str, Any]] = []
    try:
        if lab_ids:
            check_server(options.server, options.memory_limit)
            if options.remove_leftovers:
                remove_leftovers(options.server, options.owner)
        projects_at_rest: Dict[str, Dict[str, Any]] = {}
        for lab_id in lab_ids:
            wait_for_other_builds(options.server, projects_at_rest)
            check_server(options.server, options.memory_limit)
            results.append(try_one(options, catalog, lab_id, new_project_name(options.owner, lab_id)))
        exit_code = PASSED if all(result["passed"] for result in results) else FAILED
        summary = summarize(results, without_checks)
    except CannotTry as exc:
        exit_code, summary = NOT_TRIED, f"The labs could not be tried. {exc}"
    except KeyboardInterrupt:
        exit_code, summary = NOT_TRIED, "The run was stopped. Its lab was removed."
    print(f"\n{summary}", flush=True)
    if options.results:
        report = {"exit_code": exit_code, "summary": summary, "labs": results, "without_checks": without_checks}
        options.results.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
