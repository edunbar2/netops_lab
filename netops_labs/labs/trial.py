"""Try a lab on GNS3: is its fault there, and does its solution work?

A trial builds the lab, looks for the fault, applies the solution, looks again, and removes the lab.
"""

from __future__ import annotations

import argparse
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import requests

from netops_labs.catalog.checks_file import is_shown
from netops_labs.consoles.commands import CommandError, LabConsoles, NoAnswer
from netops_labs.gns3.client import delete_project, request_json
from netops_labs.labs.builder import build_project
from netops_labs.labs.replay import ReplayRejected, replay_walkthrough
from netops_labs.labs.sharing import ServerFull, SharedProgress

SECONDS_BETWEEN_ROUNDS = 10
# Stages of a trial. Until STARTING, GNS3 is still creating the devices.
BUILDING = "building the lab"
STARTING = "starting and configuring the devices"
REMOVING = "removing the lab"
# The network may need longer than usual, but not forever.
PATIENCE = 3
# How often a working part that stops answering right before the solution is asked again.
EXTRA_ASKS = 2
# The longest a lab is left alone, to see that its fault is not only the network still starting.
LONGEST_QUIET_WAIT = 30


class TrialFailed(Exception):
    """The lab does not work as it should. The message says how."""

    def __init__(self, problem: str, *, rejected: Optional[Dict[str, str]] = None):
        super().__init__(problem)
        self.rejected = rejected


class LabNotTested(TrialFailed):
    """The server or a device stopped answering, so nothing is known about the lab."""


@dataclass
class Answer:
    proof: Dict[str, Any]
    text: str
    found: bool
    """Whether the device showed what the check asks for."""


def ask(consoles: LabConsoles, proof: Dict[str, Any]) -> Answer:
    text = consoles.ask(proof["device"], proof["command"])
    return Answer(proof, text, is_shown(proof, text))


def ask_all(consoles: LabConsoles, proofs: List[Dict[str, Any]]) -> List[Answer]:
    """Ask in the given order, because one check can depend on the traffic of the one before."""
    answers = []
    for proof in proofs:
        answer = ask(consoles, proof)
        print(f"\n{proof['device']}> {proof['command']}\n{answer.text}", flush=True)
        print(f"[{'found' if answer.found else 'not found'}] {_wanted(proof)}", flush=True)
        answers.append(answer)
    return answers


def _wanted(proof: Dict[str, Any]) -> str:
    patterns = " and ".join(f"{field} /{proof[field]}/" for field in ("shows", "lacks") if field in proof)
    return f"{proof.get('title') or 'The fault'}: {proof['device']} {patterns}"


def _wait_for_all(consoles: LabConsoles, proofs: List[Dict[str, Any]], seconds: float, problem: str) -> None:
    """Ask until everything is found in the same round."""
    deadline = time.monotonic() + seconds
    while True:
        missing = [answer for answer in ask_all(consoles, proofs) if not answer.found]
        if not missing:
            return
        if time.monotonic() >= deadline:
            raise TrialFailed(f"{problem}: " + "; ".join(_wanted(answer.proof) for answer in missing))
        print(f"\nThe network may still be settling. Next try in {SECONDS_BETWEEN_ROUNDS} seconds.", flush=True)
        time.sleep(SECONDS_BETWEEN_ROUNDS)


def confirm_fault(consoles: LabConsoles, checks: Dict[str, Any], full_wait: bool = False) -> None:
    working = [check for check in checks["checks"] if check["passes_at_start"]]
    patience = checks["settle_seconds"] * PATIENCE
    _wait_for_all(consoles, checks["fault"] + working, patience, "The lab does not start as described")
    # In a network that is still starting, everything fails. That would look like a fault that works.
    time.sleep(_quiet_wait(checks, full_wait))
    faults, answers = [], []
    for answer in ask_all(consoles, checks["fault"] + checks["checks"]):
        (answers if "title" in answer.proof else faults).append(answer)
    gone = [_wanted(answer.proof) for answer in faults if not answer.found]
    if gone:
        raise TrialFailed(f"The fault disappeared by itself: {'; '.join(gone)}")
    solved = [a.proof["title"] for a in answers if a.found and not a.proof["passes_at_start"]]
    if solved:
        raise TrialFailed(f"The fault has no effect. This works before the solution: {'; '.join(solved)}")
    broken = [a.proof["title"] for a in _ask_again(consoles, [a for a in answers if a.proof["passes_at_start"]])]
    if broken:
        raise TrialFailed(f"This worked and then stopped, before the solution: {'; '.join(broken)}")


def _ask_again(consoles: LabConsoles, answers: List[Answer]) -> List[Answer]:
    """Ask for what was not found a few more times, and return what still is not.

    Only for what worked a moment before: one lost ping does not show that the lab is broken.
    """
    missing = [answer for answer in answers if not answer.found]
    for _ in range(EXTRA_ASKS):
        if not missing:
            break
        titles = "; ".join(answer.proof["title"] for answer in missing)
        print(f"\nWorked before, not now: {titles}. Asking again in {SECONDS_BETWEEN_ROUNDS} seconds.", flush=True)
        time.sleep(SECONDS_BETWEEN_ROUNDS)
        missing = [answer for answer in ask_all(consoles, [a.proof for a in missing]) if not answer.found]
    return missing


def apply_solution(consoles: LabConsoles, checks: Dict[str, Any]) -> None:
    for part in checks["solution"]:
        try:
            print(consoles.enter(part["device"], part["commands"]), flush=True)
        except NoAnswer:
            raise
        except CommandError as exc:
            raise TrialFailed(f"The solution could not be entered. {exc}") from exc


def apply_walkthrough(consoles: LabConsoles, lab_id: str, steps: List[Dict[str, Any]], folder: Path) -> Path:
    """Apply the walkthrough in place of the scripted solution, without changing NoAnswer handling."""
    try:
        return replay_walkthrough(consoles, lab_id, steps, folder)
    except ReplayRejected as exc:
        raise TrialFailed(f"The walkthrough could not be entered. {exc}", rejected=exc.rejected) from exc


def confirm_solution(consoles: LabConsoles, checks: Dict[str, Any], full_wait: bool = False) -> None:
    # What the quiet wait was cut short by is waited here instead, if the lab needs it.
    patience = checks["settle_seconds"] * PATIENCE + checks["settle_seconds"] - _quiet_wait(checks, full_wait)
    _wait_for_all(consoles, checks["checks"], patience, "The solution does not solve the lab")


def _quiet_wait(checks: Dict[str, Any], full_wait: bool) -> int:
    """Return how long to leave the lab alone. A full wait also catches a fault that heals late."""
    if full_wait:
        return checks["settle_seconds"]
    return min(checks["settle_seconds"], LONGEST_QUIET_WAIT)


class _TrialProgress(SharedProgress):
    def __init__(self, server_url: str, memory_limit: Optional[int], report_stage: Callable[[str], None]):
        super().__init__(server_url, memory_limit)
        self.report_stage = report_stage

    def devices_created(self) -> None:
        self.report_stage(STARTING)


def try_lab(
    args: argparse.Namespace,
    catalog: Dict[str, Any],
    template_environment: Any,
    lab_id: str,
    report_stage: Optional[Callable[[str], None]] = None,
) -> None:
    """Raise TrialFailed if the lab does not work. The project is removed in every case.

    args are the options of the lab generator. The project's name must not be used by anything else.
    """
    report_stage = report_stage or (lambda stage: None)
    lab = catalog["scenarios"][lab_id]
    recordings = getattr(args, "walkthrough_recordings", None)
    checks = lab.get("automatic_checks") if recordings is not None else lab["automatic_checks"]
    progress = _TrialProgress(args.server, getattr(args, "memory_limit", None), report_stage)
    try:
        report_stage(BUILDING)
        try:
            built = build_project(args, catalog, template_environment, lab_id, lab, progress)
        except ServerFull as exc:
            raise LabNotTested(str(exc)) from exc
        except SystemExit as exc:
            if isinstance(exc.__cause__, requests.RequestException):
                raise LabNotTested(f"The GNS3 server stopped answering. {exc.__cause__}") from exc
            # The generator stops with a message, or prints one and stops with a number.
            raise TrialFailed(f"The lab could not be built. {exc.code if isinstance(exc.code, str) else ''}") from exc
        if built.problems:
            raise TrialFailed("The lab was built with problems: " + "; ".join(built.problems))
        consoles = LabConsoles(
            catalog["topologies"][lab["topology"]],
            built.nodes,
            catalog["templates"],
            args.server,
            args.host_type,
            args.linux_endpoint_username,
            args.linux_endpoint_password or "",
        )
        replay_failure = None
        try:
            full_wait = getattr(args, "full_wait", False)
            if checks is not None:
                report_stage("looking for the fault")
                confirm_fault(consoles, checks, full_wait)
            if recordings is None:
                report_stage("applying the solution")
                apply_solution(consoles, checks)
            else:
                report_stage("replaying the walkthrough")
                try:
                    apply_walkthrough(consoles, lab_id, lab.get("walkthrough_steps", []), recordings)
                except TrialFailed as exc:
                    if not exc.rejected:
                        raise
                    replay_failure = exc  # A rejection still fails the trial, even if the checks pass.
            if checks is not None:
                report_stage("checking the solved lab")
                try:
                    confirm_solution(consoles, checks, full_wait)
                except NoAnswer:
                    raise
                except (TrialFailed, CommandError) as exc:
                    if replay_failure is None:
                        raise
                    problem = f"A check could not be asked. {exc}" if isinstance(exc, CommandError) else str(exc)
                    raise TrialFailed(f"{replay_failure} {problem}", rejected=replay_failure.rejected) from exc
            if replay_failure is not None:
                raise replay_failure
        except NoAnswer as exc:
            problem = f"A device stopped answering. {exc}"
            if replay_failure is not None:
                raise LabNotTested(f"{replay_failure} {problem}", rejected=replay_failure.rejected) from exc
            raise LabNotTested(problem) from exc
        except CommandError as exc:
            raise TrialFailed(f"A check could not be asked. {exc}") from exc
    finally:
        progress.close()
        try:
            report_stage(REMOVING)
        finally:
            _remove(args.server, progress.project_id, args.name)


def _remove(server_url: str, project_id: str, project_name: str) -> None:
    if not project_id:
        # The trial may have been stopped right after GNS3 made the project.
        projects = request_json("GET", server_url, "/v2/projects")
        project_id = next((project["project_id"] for project in projects if project["name"] == project_name), "")
    if project_id:
        delete_project(server_url, project_id)
