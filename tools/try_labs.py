#!/usr/bin/env python3
"""Try labs on a real GNS3 server: build each one, confirm its fault, solve it, and remove it.

    python tools/try_labs.py --server http://gns3.example:3080 ccna_nf_interface_shutdown
    python tools/try_labs.py --server http://gns3.example:3080 --all
    python tools/try_labs.py --server http://gns3.example:3080 --changed-files changed.txt

By default only labs with a checks.json can be tried. With --walkthrough, a named questions-only lab can also be tried,
and --all and --changed-files leave out the labs that have no walkthrough, so nothing is built that cannot be replayed.
Labs run one after the other, to spare the server. With --at-once 3,
up to three run side by side, as long as the server has the memory for another one.
With --changed-files, a list of paths from a pull request, it tries the labs that those files affect.
A lab that fails because a device stopped answering is tried once more, from a fresh build;
with --walkthrough its first attempt's recording is kept as <lab>.first.txt beside the retry.

Exit code: 0 if every lab works or there was nothing to try, 1 if a lab does not work, 2 if the labs
could not be tried.
"""

from __future__ import annotations

import argparse
import errno
import json
import os
import re
import signal
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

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
# Recordings hold the walkthrough's answer-key commands, so they live outside the checkout by default.
DEFAULT_RECORDINGS = Path.home() / ".local" / "state" / "netops-labs" / "recordings"


def repo_root() -> Optional[Path]:
    """The checkout this tool lives in, if it is in one."""
    for parent in Path(__file__).resolve().parents:
        if (parent / ".git").exists():
            return parent
    return None


def recordings_folder_problem(folder: Path) -> Optional[str]:
    """Say why this --recordings folder must not be used, or None."""
    resolved = Path(folder).expanduser().resolve()
    root = repo_root()
    if root is not None and (resolved == root or root in resolved.parents):
        return f"inside the repository {root}"
    current = Path.cwd().resolve()
    if resolved == current or current in resolved.parents:
        return f"inside the current directory {current}"
    return None


def write_private_file(path: Path, text: str) -> None:
    """Write a file only its owner can read, refusing a symbolic link at the path."""
    # Windows has no O_NOFOLLOW, and no fchmod before Python 3.13. There a link is looked for first.
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    if not nofollow and path.is_symlink():
        raise OSError(errno.ELOOP, "refusing to write through a symbolic link", str(path))
    fd = os.open(path, os.O_CREAT | os.O_WRONLY | os.O_TRUNC | nofollow, 0o600)
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(fd, 0o600)
    except OSError:
        os.close(fd)
        raise
    with os.fdopen(fd, "w", encoding="utf-8") as output:
        output.write(text)


def labs_with_checks(catalog: Dict[str, Any]) -> List[str]:
    return [lab_id for lab_id, lab in catalog["scenarios"].items() if "automatic_checks" in lab]


def walkthrough_labs(catalog: Dict[str, Any], lab_ids: Iterable[str]) -> Tuple[List[str], List[str]]:
    """Split these labs into the ones with walkthrough commands and the ones without any."""
    labs = catalog["scenarios"]
    with_steps = [lab_id for lab_id in lab_ids if labs[lab_id].get("walkthrough_steps")]
    without_steps = [lab_id for lab_id in lab_ids if not labs[lab_id].get("walkthrough_steps")]
    return with_steps, without_steps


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


def summarize(
    results: List[Dict[str, Any]], without_checks: List[str], without_walkthrough: Sequence[str] = ()
) -> str:
    """Say in one line how it went. It becomes the text beside the check on a pull request."""
    failed = [result["lab"] for result in results if not result["passed"]]
    if failed:
        summary = f"{len(failed)} of {len(results)} labs failed: {', '.join(failed)}"
    else:
        summary = f"{len(results)} of {len(results)} labs work" if results else "No lab with checks is affected"
        if without_checks:
            summary += f". {len(without_checks)} changed without checks"
    summary += f". {len(without_walkthrough)} without a walkthrough" if without_walkthrough else ""
    retried = sum(1 for result in results if result.get("retried"))
    if retried:
        summary += ", 1 lab retried" if retried == 1 else f", {retried} retried"
    return summary


def keep_first_recording(folder: Path, lab_id: str, since: float) -> Optional[Path]:
    """Move this attempt's walkthrough recording to <lab>.first.txt, so a retry does not overwrite it.

    Only a regular file written since the attempt started (a second of slack for a coarse clock) is moved;
    anything else at <lab>.txt is left for the retry to refuse or replace, as before.
    """
    folder = Path(folder)
    recording = folder / f"{lab_id}.txt"
    try:
        if recording.is_symlink() or not recording.is_file():
            return None
        if recording.stat().st_mtime < since - 1:
            return None
        kept = folder / f"{lab_id}.first.txt"
        os.replace(recording, kept)
    except OSError as exc:
        print(f"{lab_id}: could not keep its first recording: {exc}", flush=True)
        return None
    print(f"{lab_id}: kept its first walkthrough recording as {kept}", flush=True)
    return kept


def try_side_by_side(
    options: argparse.Namespace, catalog: Dict[str, Any], lab_ids: List[str], results: List[Dict[str, Any]]
) -> None:
    """Try the labs, and add their results as they come. Every project is removed, also when it is stopped.

    A lab that fails because a device stopped answering is queued once more, to be built again from scratch.
    """
    waiting = list(lab_ids)
    in_doubt: List[str] = []  # Projects that may not have been removed.
    attempts: Dict[str, int] = {}  # How many tries each lab has had, so far.
    attempt_starts: Dict[str, float] = {}  # When each lab last started, to know which recording is its own.
    first_problems: Dict[str, str] = {}  # Only for a lab that is being retried.
    runs = LabRuns(options, catalog)
    with tempfile.TemporaryDirectory() as logs:
        try:
            while waiting or runs.running:
                if waiting and runs.has_room_for(waiting[0]):
                    lab_id = waiting.pop(0)
                    attempt = attempts.get(lab_id, 0) + 1
                    log = Path(logs, f"{lab_id}.log" if attempt == 1 else f"{lab_id}.retry.log")
                    attempt_starts[lab_id] = time.time()
                    runs.start(lab_id, new_project_name(options.owner, lab_id), log)
                for run in runs.wait():
                    print_log(run.log)
                    kind, content = run.ending
                    if kind != "result":
                        in_doubt.append(run.name)
                    runs.forget(run)
                    if kind != "result":
                        raise CannotTry(f"{run.lab_id}: {content}")
                    result = content
                    lab_id = result["lab"]
                    attempts[lab_id] = attempts.get(lab_id, 0) + 1
                    if not result["passed"] and not result["tested"] and lab_id not in first_problems:
                        # A device stopped answering: try the lab once more, in a fresh build of its own.
                        first_problems[lab_id] = result["problem"]
                        if getattr(options, "walkthrough", False):
                            keep_first_recording(options.recordings, lab_id, attempt_starts.get(lab_id, 0.0))
                        print(f"{lab_id}: retrying once from a fresh build \u2014 {result['problem']}", flush=True)
                        waiting.append(lab_id)
                        continue
                    if lab_id in first_problems:
                        result.update(retried=True, attempts=attempts[lab_id], first_problem=first_problems[lab_id])
                    results.append(result)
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
    parser.add_argument(
        "--walkthrough",
        action="store_true",
        help="Replay the walkthrough instead of the solution. A retried lab keeps its first recording as "
        "<lab>.first.txt.",
    )
    parser.add_argument(
        "--recordings",
        type=Path,
        default=None,
        metavar="DIR",
        help="Folder for walkthrough recordings. Default: ~/.local/state/netops-labs/recordings. "
        "A folder inside the repository or the current directory is refused.",
    )
    parser.add_argument("--results", type=Path, help="Write the results to this JSON file.")
    return parser


def main(arguments: List[str] | None = None) -> int:
    parser = build_parser()
    options = parser.parse_args(arguments)
    if not re.fullmatch(r"[A-Za-z0-9-]+", options.owner):
        parser.error("--owner can only have letters, digits and hyphens.")
    if options.recordings is None:
        options.recordings = DEFAULT_RECORDINGS
    else:
        problem = recordings_folder_problem(options.recordings)
        if problem:
            parser.error(f"--recordings cannot be {problem}: recordings hold the walkthrough's answers, so keep them outside it.")
    if options.remove_leftovers and options.owner == DEFAULT_OWNER:
        # Several people can be using the default at the same time.
        parser.error("--remove-leftovers needs an --owner of its own.")
    signal.signal(signal.SIGTERM, stop_gently)
    catalog = load_catalog(None)
    apply_template_overrides(catalog, None)
    without_checks: List[str] = []
    without_walkthrough: List[str] = []
    if options.all:
        lab_ids = labs_with_checks(catalog)
        if options.walkthrough:
            lab_ids, without_walkthrough = walkthrough_labs(catalog, lab_ids)
    elif options.changed_files:
        changed = options.changed_files.read_text(encoding="utf-8").splitlines()
        lab_ids, without_checks = affected_labs(catalog, changed)
        if options.walkthrough:
            # A changed lab without a walkthrough is reported, not built. One without checks stays reported as
            # without checks, so a lab is never in both lists.
            lab_ids, without_walkthrough = walkthrough_labs(catalog, lab_ids)
    else:
        lab_ids = list(dict.fromkeys(options.labs))
        labs = catalog["scenarios"]
        available = labs if options.walkthrough else labs_with_checks(catalog)
        unknown = [lab_id for lab_id in lab_ids if lab_id not in available]
        if unknown:
            what = "lab" if options.walkthrough else "lab with checks"
            parser.error(f"no such {what}: {', '.join(unknown)}")
        if options.walkthrough:
            missing = [lab_id for lab_id in lab_ids if not labs[lab_id].get("walkthrough_steps")]
            if missing:
                parser.error(f"no walkthrough: {', '.join(missing)}")
            ungraded = [lab_id for lab_id in lab_ids if not {"automatic_checks", "questions"} & labs[lab_id].keys()]
            if ungraded:
                parser.error(f"no checks or questions: {', '.join(ungraded)}")
    # A slow lab that starts last would keep the run going after the others are done.
    lab_ids = sorted(lab_ids, key=lambda lab_id: slowness(catalog, lab_id), reverse=True)
    without_walkthrough = sorted(without_walkthrough)
    print(f"Labs to try: {', '.join(lab_ids) or 'none'}", flush=True)
    if without_checks:
        print(f"Changed, but without checks: {', '.join(without_checks)}", flush=True)
    if without_walkthrough:
        print(f"Without a walkthrough: {', '.join(without_walkthrough)}", flush=True)

    results: List[Dict[str, Any]] = []
    try:
        if lab_ids:
            check_server(options.server, options.memory_limit)
            if options.remove_leftovers:
                remove_leftovers(options.server, options.owner)
        try_side_by_side(options, catalog, lab_ids, results)
        exit_code = PASSED if all(result["passed"] for result in results) else FAILED
        summary = summarize(results, without_checks, without_walkthrough)
    except CannotTry as exc:
        exit_code, summary = NOT_TRIED, f"The labs could not be tried. {exc}"
    except KeyboardInterrupt:
        exit_code, summary = NOT_TRIED, "The run was stopped. Its labs were removed."
    print(f"\n{summary}", flush=True)
    if options.results:
        report = {
            "exit_code": exit_code,
            "summary": summary,
            "labs": results,
            "without_checks": without_checks,
            "without_walkthrough": without_walkthrough,
        }
        try:
            write_private_file(options.results, json.dumps(report, indent=2) + "\n")
        except OSError as exc:
            print(f"\nThe results could not be written to {options.results}: {exc}", flush=True)
            return NOT_TRIED
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
