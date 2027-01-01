"""Replay parsed walkthroughs and save what the learner's consoles showed."""

from __future__ import annotations

import errno
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterator, List, Tuple, Union

from netops_labs.consoles.commands import NOT_UNDERSTOOD, CommandError, LabConsoles, NoAnswer
from netops_labs.consoles.nxos import COMMAND_REFUSAL as NXOS_COMMAND_REFUSAL
from netops_labs.consoles.nxos import SECONDS_TO_LOG_IN as NXOS_LOGIN_SECONDS
from netops_labs.consoles.session import (
    SECONDS_FOR_A_COMMAND,
    ConsoleSession as _Session,
    ReplayRejected,
    _InterruptedCommand,
    _plain,
    _UnsupportedCommand,
    validate_command,
)
from netops_labs.consoles.telnet import TelnetPushError, run_on_console

WAIT_TRANSCRIPT_LINE = "[wait {seconds} seconds]"
REFUSED_TRANSCRIPT_LINE = "[refused, as the walkthrough expects]"
# Stands before a command that the device should refuse.
EXPECT_REFUSED = "expect refused"
# Lines that answer a question a console asks before it goes on, such as "[no]:".
ANSWER_LINES = frozenset({"y", "yes", "n", "no"})


@dataclass(frozen=True)
class ExpectShows:
    """Stands before a command whose output should match the pattern."""

    pattern: str


def _output_of(shown: str, command: str) -> str:
    """Return what the command printed, without the line that echoes it, which a pattern could match."""
    lines = _plain(shown).split("\n")
    echo = next((number for number, line in enumerate(lines) if line.rstrip().endswith(command.strip())), 0)
    return "\n".join(lines[echo + 1:])


def find_refusals(shown: str, system: str = "ios") -> List[str]:
    """Return the console lines where the device refused to parse the walkthrough command.

    Only a refusal to parse (invalid, incomplete, ambiguous or unknown command) ends a replay.
    Other % lines, such as "% CDP is not enabled", are output a walkthrough shows on purpose.
    """
    lines = [line.rstrip() for line in _plain(shown).split("\n")]
    refusals = [line for line in lines if NOT_UNDERSTOOD.search(line)]
    if not refusals and system == "nxos":
        refusals = [line for line in lines if NXOS_COMMAND_REFUSAL.search(line)]
    return refusals


def walkthrough_commands(step: Dict[str, Any]) -> Iterator[Tuple[str, str]]:
    """Yield device and command in the learner's order.

    A step shows the commands that check its result above "Commands to enter", but the learner enters
    the configuration first, so those commands come first here.
    """
    for action in _walkthrough_actions(step):
        if isinstance(action, tuple):
            yield action


def _walkthrough_actions(step: Dict[str, Any]) -> Iterator[Union[int, str, ExpectShows, Tuple[str, str]]]:
    """Yield commands, expected-refusal and expected-output marks and replay-only pauses; a multi-device block shares its boundary waits."""
    waits = step.get("replay_waits", {})
    for key, groups in (("solution", step.get("solution", {}).get("command_groups", [])),
                        ("main", step["command_groups"])):
        for index, group in enumerate(groups):
            commands = group["commands"]
            refused = step.get("replay_refused", {}).get(key, {}).get(index, [])
            shows = dict(step.get("replay_shows", {}).get(key, {}).get(index, []))
            before: Dict[int, List[int]] = {}
            for offset, seconds in waits.get(key, {}).get(index, []):
                before.setdefault(offset, []).append(seconds)
            yield from before.get(0, ())
            for device in group["devices"]:
                for offset, command in enumerate(commands):
                    if offset:
                        yield from before.get(offset, ())
                    if offset in refused:
                        yield EXPECT_REFUSED
                    if offset in shows:
                        yield ExpectShows(shows[offset])
                    yield device, validate_command(device, command)
            if commands:
                yield from before.get(len(commands), ())


async def _record(session: _Session, steps: List[Dict[str, Any]], output: Any) -> str:
    def add(text: str) -> None:
        text = _plain(text)
        output.write(text if text.endswith("\n") else text + "\n")
        output.flush()

    rule = "=" * 70
    # A command whose next line answers its question is typed without a line feed, which would answer it first.
    typed = [action for step in steps for action in walkthrough_commands(step)]
    position = 0
    try:
        for step in steps:
            add(f"\n{rule}\n{step['title']}\n{rule}")
            last_device = None
            expect_refused = False
            expected = None
            for action in _walkthrough_actions(step):
                if isinstance(action, int):
                    add(WAIT_TRANSCRIPT_LINE.format(seconds=action))
                    await session.wait(action)
                    continue
                if action == EXPECT_REFUSED:
                    expect_refused = True
                    continue
                if isinstance(action, ExpectShows):
                    expected = action.pattern
                    continue
                device, command = action
                position += 1
                following = typed[position] if position < len(typed) else None
                hold = bool(following) and following[0] == device and following[1].strip().lower() in ANSWER_LINES
                if device != last_device:
                    add(f"\n----- {device} console -----")
                    last_device = device
                console = session.opened.get(device)
                label = "<ASAv enable secret>" if console and console.awaiting_asa_password else command
                try:
                    shown = await session.enter(device, command, **({"hold": True} if hold else {}))
                except NoAnswer as exc:
                    message = f"{step['title']}: {device}> {label}: {exc}"
                    add(f"[no answer] {message}")
                    raise NoAnswer(message) from exc
                except (TelnetPushError, OSError) as exc:
                    message = f"{step['title']}: {device}> {label}: {exc}"
                    if isinstance(exc, _InterruptedCommand) and exc.console_log:
                        add(exc.console_log)
                    if isinstance(exc, _InterruptedCommand) and exc.diagnostics:
                        add(exc.diagnostics)
                    add(f"[no answer] {message}")
                    raise NoAnswer(message) from exc
                except CommandError as exc:
                    detail = _plain(str(exc))
                    message = f"{step['title']}: {device} could not enter `{label}`: {detail}"
                    add(f"[problem] {message}")
                    rejected = None if isinstance(exc, _UnsupportedCommand) else {
                        "device": device, "command": label, "message": detail,
                    }
                    raise ReplayRejected(message, rejected=rejected) from exc
                add(shown)
                console = session.opened.get(device)
                refusals = find_refusals(shown, console.system if console else "ios")
                if expect_refused:
                    expect_refused = False
                    if not refusals:
                        message = f"{step['title']}: {device} accepted `{command}`, which it should refuse"
                        add(f"[problem] {message}")
                        raise ReplayRejected(
                            message, rejected={"device": device, "command": command, "message": "accepted"}
                        )
                    add(REFUSED_TRANSCRIPT_LINE)
                elif refusals:
                    detail = "; ".join(refusals)
                    message = f"{step['title']}: {device} did not understand `{command}`: {detail}"
                    add(f"[problem] {message}")
                    raise ReplayRejected(message, rejected={"device": device, "command": command, "message": detail})
                if expected is not None:
                    if not re.search(expected, _output_of(shown, command), re.MULTILINE):
                        message = f"{step['title']}: {device} `{command}` did not show `{expected}`"
                        add(f"[problem] {message}")
                        raise ReplayRejected(
                            message, rejected={"device": device, "command": command, "message": message}
                        )
                    expected = None
    finally:
        await session.close()
    return ""


def _open_transcript(file: Path) -> Any:
    """Open a recording private to its owner (0600), refusing a symbolic link at the target."""
    # Windows has no O_NOFOLLOW, and no fchmod before Python 3.13. There a link is looked for first.
    nofollow = getattr(os, "O_NOFOLLOW", 0)
    if not nofollow and file.is_symlink():
        raise ReplayRejected(f"{file} is a symbolic link, so the walkthrough will not be recorded there")
    try:
        fd = os.open(file, os.O_CREAT | os.O_WRONLY | os.O_TRUNC | nofollow, 0o600)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise ReplayRejected(f"{file} is a symbolic link, so the walkthrough will not be recorded there") from exc
        raise
    try:
        if hasattr(os, "fchmod"):
            os.fchmod(fd, 0o600)
    except OSError:
        os.close(fd)
        raise
    return os.fdopen(fd, "w", encoding="utf-8")


def replay_walkthrough(consoles: LabConsoles, lab_id: str, steps: List[Dict[str, Any]], folder: Path) -> Path:
    """Replay the walkthrough, returning the recording path on success. Keep partial recordings on failure."""
    commands = []
    wait_seconds = 0
    for step in steps:
        for action in _walkthrough_actions(step):
            if isinstance(action, int):
                wait_seconds += action
            elif isinstance(action, tuple):
                commands.append(action[0])
    if not commands:
        raise ReplayRejected(f"{lab_id} has no walkthrough commands")
    folder = Path(folder)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(folder, 0o700)
    file = folder / f"{lab_id}.txt"
    with _open_transcript(file) as output:
        output.write(f"{lab_id}\n")
        output.flush()
        try:
            # Each device can need a full login; NX-OS has the largest allowance.
            seconds = len(set(commands)) * (NXOS_LOGIN_SECONDS + 600) + len(commands) * SECONDS_FOR_A_COMMAND
            run_on_console(_record(_Session(consoles), steps, output), seconds + wait_seconds)
        except TelnetPushError as exc:
            raise NoAnswer(str(exc)) from exc
    return file
