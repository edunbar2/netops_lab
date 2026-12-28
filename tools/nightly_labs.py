#!/usr/bin/env python3
"""Try every lab that has checks on a real GNS3 server, a part of them each night, without anybody watching.

    python tools/nightly_labs.py --server http://gns3.example:3080 --owner night --minutes 420 --state night/

The folder given with --state remembers when each lab was tried. A run starts with the labs that have waited
longest, so it goes on where the last one stopped. A lab that fails doesn't stop the others. When the server is
full or away, the run waits for it.

When the minutes are over, the lab in progress is removed and counts as not tested. No lab starts that would
probably need longer. A lab that takes more than 45 minutes is given up. The folder also names the project in
progress, so that the next run can remove it after a crash. No other project is ever removed. Only one run at a
time may use the folder.

The folder also holds summary.md, and in logs/ the full log of each lab that did not work the last time.

Exit code: 0 if every lab of this run works, 1 if one failed or was not tested, 2 if none could be tested.
"""

from __future__ import annotations

import _thread
import argparse
import contextlib
import json
import os
import re
import signal
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, TextIO, Tuple

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netops_labs.catalog.loader import apply_template_overrides, load_catalog  # noqa: E402
from netops_labs.catalog.scenarios import is_legacy_scenario  # noqa: E402
from netops_labs.gns3.client import delete_project, request_json  # noqa: E402
from tools import try_labs  # noqa: E402
from tools.try_labs import PROJECT_PREFIX, CannotTry, labs_with_checks  # noqa: E402

# Until a lab has been tried once, nobody knows how long it takes.
SECONDS_FOR_A_NEW_LAB = 900
SECONDS_BETWEEN_ATTEMPTS = 300
# So many in a row are not the labs' fault.
UNTESTED_IN_A_ROW = 3
# The slowest labs need about 15 minutes. One that hangs must not take the whole night.
MINUTES_FOR_ONE_LAB = 45
WORKS, FAILED, NOT_TESTED = "works", "failed", "not tested"


class Tee:
    """Write to the screen and to a file."""

    def __init__(self, *files: TextIO):
        self.files = files

    def write(self, text: str) -> int:
        for file in self.files:
            file.write(text)
        return len(text)

    def flush(self) -> None:
        for file in self.files:
            file.flush()


class Alarm:
    """Interrupts the work when its time is over."""

    def __init__(self) -> None:
        self.rang = False
        self._timer: threading.Timer | None = None

    def set(self, seconds: float) -> None:
        """Ring after this time, instead of the time that was set before."""
        self.cancel()
        self.rang = False
        if hasattr(signal, "setitimer"):
            signal.signal(signal.SIGALRM, self._ring)
            signal.setitimer(signal.ITIMER_REAL, max(seconds, 1))
        else:  # Windows
            self._timer = threading.Timer(max(seconds, 1), self._ring_from_outside)
            self._timer.daemon = True
            self._timer.start()

    def cancel(self) -> None:
        if hasattr(signal, "setitimer"):
            signal.setitimer(signal.ITIMER_REAL, 0)
        elif self._timer:
            self._timer.cancel()

    def _ring(self, *_: Any) -> None:
        self.rang = True
        raise KeyboardInterrupt

    def _ring_from_outside(self) -> None:
        self.rang = True
        _thread.interrupt_main()


class Night:
    def __init__(self, options: argparse.Namespace, catalog: Dict[str, Any]):
        self.options = options
        self.catalog = catalog
        self.deadline = time.monotonic() + options.minutes * 60
        self.state_file = options.state / "state.json"
        self.project_file = options.state / "project-in-progress.json"
        self.logs = options.state / "logs"
        self.logs.mkdir(parents=True, exist_ok=True)
        self.state: Dict[str, Dict[str, Any]] = {}
        if self.state_file.exists():
            self.state = json.loads(self.state_file.read_text(encoding="utf-8"))
        self.tonight: List[str] = []
        self.ending = "Every lab with checks was tried."
        self.alarm = Alarm()
        self._projects_at_rest: Dict[str, Dict[str, Any]] = {}

    def labs_in_order(self) -> List[str]:
        """Return first the lab that was cut off, then those that were never tried, then those that waited longest."""

        def place(lab_id: str) -> Tuple[bool, str]:
            last = self.state.get(lab_id, {})
            return not last.get("try_again"), last.get("tried_at", "")

        return sorted(labs_with_checks(self.catalog), key=place)

    def run(self) -> None:
        if self.project_file.exists():
            lab_id = json.loads(self.project_file.read_text(encoding="utf-8"))["lab"]
            self._save_cut_off(lab_id, "An earlier run ended in the middle of this lab.")
        in_a_row = 0
        for lab_id in self.labs_in_order():
            expected = self.state.get(lab_id, {}).get("seconds") or SECONDS_FOR_A_NEW_LAB
            if not self._wait_for_server(expected):
                return
            in_a_row = in_a_row + 1 if self._try(lab_id) == NOT_TESTED else 0
            if in_a_row == UNTESTED_IN_A_ROW:
                self.ending = f"Stopped, because {in_a_row} labs in a row could not be tested."
                return

    def _wait_for_server(self, expected_seconds: float) -> bool:
        """Return whether a lab can start now. False means that the time is up."""
        problem = ""
        while time.monotonic() + expected_seconds <= self.deadline:
            try:
                # First, because a project that was left behind can be what fills the server.
                self.remove_unfinished_project()
                try_labs.check_server(self.options.server, self.options.memory_limit)
                try_labs.wait_for_other_builds(self.options.server, self._projects_at_rest)
                return True
            except Exception as exc:
                problem = str(exc)
                print(f"The server can't be used now. Trying again later. {problem}", flush=True)
                time.sleep(SECONDS_BETWEEN_ATTEMPTS)
        self.ending = f"The time was up while waiting for the server. {problem}" if problem else "The time was up."
        return False

    def remove_unfinished_project(self) -> None:
        """Remove the project that this folder names, if the lab in it was cut off. Never any other."""
        if not self.project_file.exists():
            return
        name = json.loads(self.project_file.read_text(encoding="utf-8"))["project"]
        for project in request_json("GET", self.options.server, "/v2/projects"):
            if project["name"] == name:
                print(f"Removing {name}, which was cut off", flush=True)
                delete_project(self.options.server, project["project_id"])
        self.project_file.unlink()

    def _try(self, lab_id: str) -> str:
        log = self.logs / f"{lab_id}.log"
        started = time.monotonic()
        name = try_labs.new_project_name(self.options.owner, lab_id)
        # Before the project exists, so that no moment is left in which a crash could hide it.
        self._write(self.project_file, {"lab": lab_id, "project": name})
        removed = False
        with log.open("w", encoding="utf-8") as file, contextlib.redirect_stdout(Tee(sys.stdout, file)):
            try:
                self.alarm.set(min(MINUTES_FOR_ONE_LAB * 60, self.deadline - time.monotonic()))
                result = try_labs.try_one(self.options, self.catalog, lab_id, name)
                removed = True
                problem = result["problem"]
                outcome = WORKS if result["passed"] else FAILED if result["tested"] else NOT_TESTED
            except CannotTry as exc:
                outcome, problem = NOT_TESTED, str(exc)
                print(problem, flush=True)
            except KeyboardInterrupt:
                if not self.alarm.rang or time.monotonic() >= self.deadline:
                    self._save_cut_off(lab_id, "The time was up." if self.alarm.rang else "The run was stopped.")
                    self.tonight.append(lab_id)
                    raise
                outcome, problem = NOT_TESTED, f"It was given up after {MINUTES_FOR_ONE_LAB} minutes."
                print(problem, flush=True)
        self.alarm.set(self.deadline - time.monotonic())
        if removed:
            self.project_file.unlink()
        if outcome == WORKS:
            log.unlink()
        self._save(lab_id, outcome, problem, seconds=round(time.monotonic() - started))
        self.tonight.append(lab_id)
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
    parser.add_argument("--memory-limit", type=int, default=80, help="Don't start above this percentage. Default: 80.")
    parser.add_argument("--out", type=Path, default=Path("generated_labs"), help="Folder for the labs' files.")
    return parser


def main(arguments: List[str] | None = None) -> int:
    parser = build_parser()
    options = parser.parse_args(arguments)
    if not re.fullmatch(r"[A-Za-z0-9-]+", options.owner) or options.owner == try_labs.DEFAULT_OWNER:
        parser.error(f"--owner can only have letters, digits and hyphens, and can't be {try_labs.DEFAULT_OWNER}.")
    signal.signal(signal.SIGTERM, try_labs.stop_gently)
    catalog = load_catalog(None)
    apply_template_overrides(catalog, None)
    night = Night(options, catalog)
    try:
        night.alarm.set(night.deadline - time.monotonic())
        night.run()
    except KeyboardInterrupt:
        night.ending = "The time was up." if night.alarm.rang else "The run was stopped."
    night.alarm.cancel()
    try:
        # The lab in progress removes its own project, but the interruption can come in the middle of that.
        night.remove_unfinished_project()
    except (requests.RequestException, RuntimeError, ValueError) as exc:
        print(f"The last project could not be removed. The next run tries again. {exc}", flush=True)
    summary = night.summary()
    (options.state / "summary.md").write_text(summary, encoding="utf-8")
    print(f"\n{summary}", flush=True)
    return night.exit_code()


if __name__ == "__main__":
    raise SystemExit(main())
