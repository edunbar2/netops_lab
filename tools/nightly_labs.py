#!/usr/bin/env python3
"""Try every lab that has checks on a real GNS3 server, a part of them each night, without anybody watching.

    python tools/nightly_labs.py --server http://gns3.example:3080 --owner night --minutes 420 --state night/

The folder given with --state remembers when each lab was tried. A run starts with the labs that have waited
longest, so it goes on where the last one stopped. A lab that fails doesn't stop the others. When the server is
full or away, the run waits for it. With --at-once 3, up to three labs run side by side, as long as the server has
the memory for another one.

When the minutes are over, the labs in progress are removed and count as not tested. No lab starts that would
probably need longer. A lab that takes more than 45 minutes is given up. The folder also names the projects in
progress, so that the next run can remove them after a crash. No other project is ever removed. Only one run at a
time may use the folder.

The folder also holds summary.md, and in logs/ the full log of each lab that did not work the last time.

Exit code: 0 if every lab of this run works, 1 if one failed or was not tested, 2 if none could be tested.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netops_labs.catalog.loader import apply_template_overrides, load_catalog  # noqa: E402
from netops_labs.catalog.scenarios import is_legacy_scenario  # noqa: E402
from netops_labs.gns3.client import request_json  # noqa: E402
from tools import try_labs  # noqa: E402
from tools.lab_runs import (  # noqa: E402
    PROJECT_PREFIX,
    CannotTry,
    LabRun,
    LabRuns,
    add_shared_options,
    new_project_name,
    print_log,
    remove_projects,
    slowness,
    stop_gently,
)
from tools.try_labs import labs_with_checks  # noqa: E402

# Until a lab has been tried once, nobody knows how long it takes.
SECONDS_FOR_A_NEW_LAB = 900
SECONDS_BETWEEN_ATTEMPTS = 300
# So many in a row are not the labs' fault.
UNTESTED_IN_A_ROW = 3
# The slowest labs need about 15 minutes. One that hangs must not take the whole night.
MINUTES_FOR_ONE_LAB = 45
WORKS, FAILED, NOT_TESTED = "works", "failed", "not tested"


class Night:
    def __init__(self, options: argparse.Namespace, catalog: Dict[str, Any]):
        self.options = options
        self.catalog = catalog
        self.deadline = time.monotonic() + options.minutes * 60
        self.state_file = options.state / "state.json"
        self.projects_file = options.state / "projects-in-progress.json"
        # What this runner wrote before it could try several labs at once.
        old_file = options.state / "project-in-progress.json"
        if old_file.exists():
            old = json.loads(old_file.read_text(encoding="utf-8"))
            self._write(self.projects_file, {**self._projects(), old["lab"]: old["project"]})
            old_file.unlink()
        self.logs = options.state / "logs"
        self.logs.mkdir(parents=True, exist_ok=True)
        self.state: Dict[str, Dict[str, Any]] = {}
        if self.state_file.exists():
            self.state = json.loads(self.state_file.read_text(encoding="utf-8"))
        self.tonight: List[str] = []
        self.ending = "Every lab with checks was tried."
        self.runs = LabRuns(options, catalog)
        self._no_server_before = 0.0
        self._server_problem = ""

    def labs_in_order(self) -> List[str]:
        """Return first the lab that was cut off, then those that were never tried, then those that waited longest.

        Labs that were last tried on the same day have waited equally long. Of those, the slowest goes first,
        so that the run does not end with a single lab still going.
        """

        def place(lab_id: str) -> Tuple[bool, str, int, int]:
            last = self.state.get(lab_id, {})
            settle, devices = slowness(self.catalog, lab_id)
            return not last.get("try_again"), last.get("tried_at", "")[:10], -settle, -devices

        return sorted(labs_with_checks(self.catalog), key=place)

    def run(self) -> None:
        for lab_id in self._projects():
            self._save_cut_off(lab_id, "An earlier run ended in the middle of this lab.")
        waiting = self.labs_in_order()
        in_a_row = 0
        try:
            while waiting or self.runs.running:
                if waiting and not self._has_time_for(waiting[0]):
                    self.ending = "The time was up."
                    if self._server_problem:
                        self.ending = f"The time was up while waiting for the server. {self._server_problem}"
                    waiting = []
                if waiting and self._has_room_for(waiting[0]):
                    self._start(waiting.pop(0))
                for run in self.runs.wait():
                    in_a_row = in_a_row + 1 if self._finish(run) == NOT_TESTED else 0
                if in_a_row >= UNTESTED_IN_A_ROW:
                    self.ending = f"Stopped, because {in_a_row} labs in a row could not be tested."
                    return
                if time.monotonic() >= self.deadline:
                    self.ending = "The time was up."
                    return
                for run in self.runs.running:
                    if time.monotonic() - run.started >= MINUTES_FOR_ONE_LAB * 60:
                        run.stop(f"It was given up after {MINUTES_FOR_ONE_LAB} minutes.")
        except KeyboardInterrupt:
            self.ending = "The run was stopped."
        finally:
            for run in self.runs.stop_all(self.ending):
                self._finish(run)

    def _has_time_for(self, lab_id: str) -> bool:
        expected = self.state.get(lab_id, {}).get("seconds") or SECONDS_FOR_A_NEW_LAB
        return time.monotonic() + expected <= self.deadline

    def _has_room_for(self, lab_id: str) -> bool:
        if time.monotonic() < self._no_server_before:
            return False
        try:
            # First, because a project that was left behind can be what fills the server.
            self.remove_unfinished_projects()
            has_room = self.runs.has_room_for(lab_id)
            self._server_problem = ""
            return has_room
        except (CannotTry, requests.RequestException, RuntimeError, ValueError) as exc:
            self._server_problem = str(exc)
            print(f"The server can't be used now. Trying again later. {exc}", flush=True)
            self._no_server_before = time.monotonic() + SECONDS_BETWEEN_ATTEMPTS
            return False

    def _projects(self) -> Dict[str, str]:
        """Return the names of the projects that may still be on the server, by lab."""
        return json.loads(self.projects_file.read_text(encoding="utf-8")) if self.projects_file.exists() else {}

    def remove_unfinished_projects(self) -> None:
        """Remove the projects that this folder names, if their labs are not being tried now. Never any other."""
        running = {run.lab_id for run in self.runs.running}
        projects = self._projects()
        unfinished = {lab_id: name for lab_id, name in projects.items() if lab_id not in running}
        if unfinished:
            remove_projects(self.options.server, unfinished.values())
            self._write(self.projects_file, {lab_id: projects[lab_id] for lab_id in projects if lab_id in running})

    def _start(self, lab_id: str) -> None:
        name = new_project_name(self.options.owner, lab_id)
        # Before the project exists, so that no moment is left in which a crash could hide it.
        self._write(self.projects_file, {**self._projects(), lab_id: name})
        self.runs.start(lab_id, name, self.logs / f"{lab_id}.log")

    def _finish(self, run: LabRun) -> str:
        """Save how the lab went, and return its outcome."""
        kind, content = run.ending
        seconds = round(time.monotonic() - run.started)
        if run.log.exists():
            print_log(run.log)
        if kind == "result":
            outcome = WORKS if content["passed"] else FAILED if content["tested"] else NOT_TESTED
            self._save(run.lab_id, outcome, content["problem"], seconds=seconds)
            # Its project is gone.
            self._write(self.projects_file, {k: name for k, name in self._projects().items() if k != run.lab_id})
        elif run.stopped_because and run.stopped_because == self.ending:
            outcome = NOT_TESTED
            self._save_cut_off(run.lab_id, run.stopped_because)
        else:
            outcome = NOT_TESTED
            self._save(run.lab_id, outcome, run.stopped_because or content, seconds=seconds)
        if outcome == WORKS:
            run.log.unlink(missing_ok=True)
        if run.lab_id not in self.tonight:
            self.tonight.append(run.lab_id)
        if run in self.runs.running:
            self.runs.forget(run)
        return outcome

    def _save_cut_off(self, lab_id: str, problem: str) -> None:
        # The lab gets one more try right away. After that it waits its turn, so that it can't block the others.
        last = self.state.get(lab_id, {})
        self._save(lab_id, NOT_TESTED, problem, seconds=last.get("seconds"), try_again=not last.get("try_again"))

    def _save(self, lab_id: str, outcome: str, problem: str, **more: Any) -> None:
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.state[lab_id] = {"tried_at": now, "outcome": outcome, "problem": problem, **more}
        self._write(self.state_file, self.state)

    @staticmethod
    def _write(file: Path, content: Dict[str, Any]) -> None:
        """Replace the file in one go, so that a crash can't leave half of it."""
        unfinished = file.with_suffix(".new")
        with unfinished.open("w", encoding="utf-8") as output:
            output.write(json.dumps(content, indent=2) + "\n")
            output.flush()
            os.fsync(output.fileno())
        unfinished.replace(file)

    def unknown_projects(self) -> List[str]:
        """Return projects that look like this owner's, but that this folder doesn't know."""
        try:
            projects = request_json("GET", self.options.server, "/v2/projects")
        except (requests.RequestException, ValueError):
            return []
        return [p["name"] for p in projects if p["name"].startswith(f"{PROJECT_PREFIX}_{self.options.owner}_")]

    def summary(self) -> str:
        checked = labs_with_checks(self.catalog)
        outcomes = [self.state.get(lab_id, {}).get("outcome", "") for lab_id in checked]
        labs = [lab_id for lab_id, lab in self.catalog["scenarios"].items() if not is_legacy_scenario(lab_id, lab)]
        without_checks = len(set(labs) - set(checked))
        tonight = [self.state[lab_id]["outcome"] for lab_id in self.tonight]
        this_run = "no lab was tried"
        if tonight:
            this_run = f"{tonight.count(WORKS)} labs work, {tonight.count(FAILED)} failed, "
            this_run += f"{tonight.count(NOT_TESTED)} not tested"
        lines = [
            "# Lab tests",
            "",
            f"**This run: {this_run}.** {self.ending}",
            "",
            f"The latest result of all {len(checked)} labs with checks: {outcomes.count(WORKS)} work, "
            f"{outcomes.count(FAILED)} failed, {outcomes.count(NOT_TESTED) + outcomes.count('')} not tested. "
            f"Another {without_checks} labs have no checks.",
        ]
        dates = [self.state[lab_id]["tried_at"][:10] for lab_id in checked if lab_id in self.state]
        if dates:
            lines[-1] += f" The oldest result is from {min(dates)}."
        broken = [lab_id for lab_id in checked if self.state.get(lab_id, {}).get("outcome") in (FAILED, NOT_TESTED)]
        if broken:
            lines += ["", "| Lab | Result | Tried on | Problem |", "| --- | --- | --- | --- |"]
            for lab_id in broken:
                last = self.state[lab_id]
                problem = " ".join(last["problem"].replace("|", "\\|").split())
                lines.append(f"| `{lab_id}` | {last['outcome']} | {last['tried_at'][:10]} | {problem[:300]} |")
            lines += ["", "The full logs are in the folder `logs`."]
        unknown = self.unknown_projects()
        if unknown:
            lines += ["", "These projects are still on the server. Look at them, and remove them by hand if nobody "]
            lines[-1] += f"needs them: {', '.join(unknown)}."
        return "\n".join(lines) + "\n"

    def exit_code(self) -> int:
        outcomes = {self.state[lab_id]["outcome"] for lab_id in self.tonight}
        if outcomes <= {NOT_TESTED}:
            return try_labs.NOT_TRIED
        return try_labs.PASSED if outcomes == {WORKS} else try_labs.FAILED


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Try the labs with checks on a real GNS3 server, night after night.")
    parser.add_argument("--server", required=True, help="GNS3 server URL.")
    parser.add_argument(
        "--owner",
        required=True,
        help="Part of the project names. Use one that nothing else uses.",
    )
    parser.add_argument("--minutes", type=int, required=True, help="How long the run may take.")
    parser.add_argument("--state", type=Path, required=True, help="A folder that is kept from one run to the next.")
    add_shared_options(parser)
    return parser


def main(arguments: List[str] | None = None) -> int:
    parser = build_parser()
    options = parser.parse_args(arguments)
    if not re.fullmatch(r"[A-Za-z0-9-]+", options.owner) or options.owner == try_labs.DEFAULT_OWNER:
        parser.error(f"--owner can only have letters, digits and hyphens, and can't be {try_labs.DEFAULT_OWNER}.")
    signal.signal(signal.SIGTERM, stop_gently)
    catalog = load_catalog(None)
    apply_template_overrides(catalog, None)
    night = Night(options, catalog)
    night.run()
    try:
        # The labs remove their own projects, but one that was cut off may not have managed it.
        night.remove_unfinished_projects()
    except (requests.RequestException, RuntimeError, ValueError) as exc:
        print(f"A project could not be removed. The next run tries again. {exc}", flush=True)
    summary = night.summary()
    (options.state / "summary.md").write_text(summary, encoding="utf-8")
    print(f"\n{summary}", flush=True)
    return night.exit_code()


if __name__ == "__main__":
    raise SystemExit(main())
