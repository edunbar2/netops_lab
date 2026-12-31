"""Replay parsed walkthroughs and save what the learner's consoles showed."""

from __future__ import annotations

import asyncio
import errno
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, FrozenSet, Iterator, List, Optional, Tuple, Union

from netops_labs.consoles.asa import (
    ASA_LOGIN_FIELDS,
    ASA_PASSWORD_PROMPT,
    ASA_PROMPT,
    ASA_QUESTION,
    ASA_USER_PROMPT,
    is_asa,
    management_login,
    management_login_steps,
    management_path,
)
from netops_labs.consoles.cisco import prepare_console, should_push_node
from netops_labs.consoles.commands import NOT_UNDERSTOOD, CommandError, LabConsoles, NoAnswer
from netops_labs.consoles.endpoints import (
    ANSI_ESCAPE,
    choose_linux_login,
    endpoint_push_driver,
    log_in_to_linux_console,
    run_shell_line,
)
from netops_labs.consoles.nxos import COMMAND_REFUSAL as NXOS_COMMAND_REFUSAL
from netops_labs.consoles.nxos import SECONDS_TO_LOG_IN as NXOS_LOGIN_SECONDS
from netops_labs.consoles.telnet import (
    TelnetPushError,
    gns3_server_host,
    read_some,
    require_telnetlib3,
    resolve_console_host,
    run_on_console,
    telnetlib3,
    type_line,
    write_line,
)
from netops_labs.gns3.interfaces import resolve_node_template_key

SECONDS_FOR_A_COMMAND = 180
WAIT_TRANSCRIPT_LINE = "[wait {seconds} seconds]"
CISCO_READY = re.compile(r"(?:^|\n)[A-Za-z0-9_.-]+(?:\([^\n)]*\))?[#>] ?$|\[confirm\] ?$|\][?:] ?$")
ASA_PASSWORD_LINE = re.compile(r"(?:^|\n)Password: ?$")
EMPTY_PROMPT = re.compile(r"[A-Za-z0-9_.-]+(?:\([^\n)]*\))?#\s*")
IOS_PROMPT_PREFIX = re.compile(r"^[A-Za-z0-9_.-]+(?:\([^)]*\))?[#>] ?")
IOS_SYSLOG = re.compile(r"^\*?[A-Z][a-z]{2} +\d{1,2} \d{2}:\d{2}:\d{2}(?:\.\d+)?: %\w+-\d-\w+:")


class ReplayRejected(CommandError):
    """A walkthrough command was refused or could not be entered on this kind of console."""

    def __init__(self, problem: str, *, rejected: Optional[Dict[str, str]] = None):
        super().__init__(problem)
        self.rejected = rejected


class _UnsupportedCommand(CommandError):
    """Replay cannot type this command; the device has not rejected it."""


# Terminal escapes and control characters: nothing a console prints should run in a terminal.
OSC_ESCAPE = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?")
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
CONTROL_IN_COMMAND = re.compile(r"[\x00-\x1f\x7f]")
# Console destinations other than the GNS3 server host that replay may still open, if any.
CONSOLE_HOST_ALLOWLIST: FrozenSet[str] = frozenset()


def _plain(text: str) -> str:
    text = OSC_ESCAPE.sub("", text)
    text = ANSI_ESCAPE.sub("", text).replace("\r", "")
    return CONTROL_CHARACTERS.sub("", text)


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


def validate_command(device: str, command: Any) -> str:
    """Refuse a walkthrough command that is empty or carries control characters."""
    if not isinstance(command, str) or not command.strip():
        raise ReplayRejected(f"{device} has an empty walkthrough command")
    if CONTROL_IN_COMMAND.search(command):
        raise ReplayRejected(f"{device} has a walkthrough command with control characters in it")
    return command


def walkthrough_commands(step: Dict[str, Any]) -> Iterator[Tuple[str, str]]:
    """Yield device and command in the learner's order, including Commands to enter."""
    for action in _walkthrough_actions(step):
        if not isinstance(action, int):
            yield action


def _walkthrough_actions(step: Dict[str, Any]) -> Iterator[Union[int, Tuple[str, str]]]:
    """Yield commands and replay-only pauses; a multi-device block shares its boundary waits."""
    waits = step.get("replay_waits", {})
    for key, groups in (("main", step["command_groups"]),
                        ("solution", step.get("solution", {}).get("command_groups", []))):
        for index, group in enumerate(groups):
            commands = group["commands"]
            before: Dict[int, List[int]] = {}
            for offset, seconds in waits.get(key, {}).get(index, []):
                before.setdefault(offset, []).append(seconds)
            yield from before.get(0, ())
            for device in group["devices"]:
                for offset, command in enumerate(commands):
                    if offset:
                        yield from before.get(offset, ())
                    yield device, validate_command(device, command)
            if commands:
                yield from before.get(len(commands), ())


def _ios_split_echo(lines: List[str], command: str) -> bool:
    """Recognize an echo interrupted by a burst of timestamped IOS syslog lines."""
    suffix = ""
    in_syslog = False
    for previous, line in zip(lines, lines[1:]):
        if IOS_SYSLOG.match(line):
            if not in_syslog:
                prefix = IOS_PROMPT_PREFIX.sub("", previous)
                suffix = command[len(prefix):] if prefix and command.startswith(prefix) else ""
            in_syslog = True
        else:
            if in_syslog and suffix and previous.rstrip().endswith(suffix):
                return True
            in_syslog = False
    # The burst can end immediately before the ready prompt (not included in lines).
    return bool(in_syslog and suffix and lines[-1].rstrip().endswith(suffix))


class _AsaAuthenticationError(CommandError):
    """An ASAv returned a login prompt instead of accepting a credential."""


class _Console:
    def __init__(self, reader: Any, writer: Any, system: str):
        self.reader, self.writer, self.system = reader, writer, system
        self.prompt = self.shell_prompt = ""
        self.asa_enable_secrets: FrozenSet[str] = frozenset()
        self.skipped_enable = False

    @property
    def awaiting_asa_password(self) -> bool:
        return self.system == "asa" and bool(ASA_PASSWORD_LINE.fullmatch(self.prompt))

    async def cisco(
        self, command: str, ready: re.Pattern = CISCO_READY, seconds: Optional[int] = None, require_echo: bool = False,
    ) -> str:
        answering_password = self.awaiting_asa_password
        # Keep the trial driver's matcher unchanged; replay requires a whole prompt line.
        if ready is ASA_PASSWORD_PROMPT:
            ready = ASA_PASSWORD_LINE
        # An ASAv's Password: prompt would take the second half of write_line's CRLF as its answer.
        write = type_line if self.system in ("nxos", "asa") else write_line
        await write(self.writer, command, 0.3)
        deadline = time.monotonic() + (SECONDS_FOR_A_COMMAND if seconds is None else seconds)
        text = ""
        asked = False
        while time.monotonic() < deadline:
            chunk = await read_some(self.reader)
            if chunk:
                text += chunk
                if self.system == "asa" and ready is CISCO_READY and not asked and ASA_QUESTION.search(_plain(text)):
                    # It asks once, when the first line enters a configuration mode.
                    asked = True
                    await type_line(self.writer, "N")
                continue
            plain = _plain(text).rstrip("\n")
            if answering_password:
                if ASA_PASSWORD_LINE.search(plain):
                    raise _AsaAuthenticationError("ASAv authentication failed: password prompt repeated")
                if ready is ASA_PROMPT and ASA_USER_PROMPT.search(plain):
                    raise _AsaAuthenticationError("ASAv authentication failed: privileged prompt not reached")
            if ready.search(plain):
                lines = plain.split("\n")[:-1]
                expected = command.strip()
                if (
                    not require_echo
                    or not expected
                    # An ASAv does not echo what is answered at its Password: prompt.
                    or answering_password
                    or any(line.rstrip().endswith(expected) for line in lines)
                    or (self.system == "ios" and _ios_split_echo(lines, expected))
                ):
                    return text
            if self.reader.at_eof():
                break
            await asyncio.sleep(0.1)
        raise TelnetPushError("the console did not return a prompt", "" if answering_password else text)

    async def enter(self, device: str, command: str) -> str:
        command = validate_command(device, command)
        ready = CISCO_READY
        if self.system == "asa":
            follows_skipped_enable = self.skipped_enable
            self.skipped_enable = False
            if follows_skipped_enable and command in self.asa_enable_secrets:
                return f"[skipped] ASAv enable secret: already privileged at {self.prompt}"
            if self.awaiting_asa_password:
                text = await self.cisco(command, ASA_PROMPT)
                self.format_answer(text)  # Advance the prompt without recording the login exchange.
                return "[authenticated] ASAv reached its privileged prompt"
            if command.strip().lower() == "enable":
                privileged = ASA_PROMPT.fullmatch(self.prompt)
                if privileged and privileged.group("mode") is None:
                    self.skipped_enable = True
                    return f"[skipped] enable: already privileged at {self.prompt}"
                if ASA_USER_PROMPT.fullmatch(self.prompt):
                    ready = ASA_PASSWORD_LINE
        if self.system == "linux":
            text = await run_shell_line(
                self.reader, self.writer, device, command, self.shell_prompt, SECONDS_FOR_A_COMMAND
            )
        else:
            text = await self.cisco(command, ready, require_echo=True)
        return self.format_answer(text)

    def format_answer(self, text: str) -> str:
        lines = _plain(text).strip("\n").split("\n")
        prefix = self.prompt + (" " if self.system == "linux" else "")
        prompt = lines.pop().strip()
        if self.system == "linux":
            # Linux can print a kernel message after the shell has drawn its next prompt.
            message = re.search(r"\[ *\d+\.\d+\] ", prompt)
            if message:
                lines.append(prompt[message.start():])
                prompt = prompt[:message.start()].rstrip()
            if prompt.endswith(("#", "$")):
                self.shell_prompt = prompt
        self.prompt = prompt or self.prompt
        if lines and prefix and lines[0].startswith(prefix):
            prefix = ""
        return prefix + "\n".join(lines[:1] + [line for line in lines[1:] if not EMPTY_PROMPT.fullmatch(line)])


def _console_host(device: str, node: Dict[str, Any], server_url: str) -> str:
    """Return the console host, refusing any host but the GNS3 server (or the explicit allowlist)."""
    host = resolve_console_host(node, server_url)
    server_host = gns3_server_host(server_url)
    allowed = {server_host.strip("[]").lower(), *(item.lower() for item in CONSOLE_HOST_ALLOWLIST)}
    if host.strip("[]").lower() not in allowed:
        raise _UnsupportedCommand(f"{device}'s console is on {host}, which is not the GNS3 server host {server_host}")
    return host


def _console_port(device: str, node: Dict[str, Any]) -> int:
    """Return the console port, refusing a value outside 1..65535."""
    try:
        port = int(node.get("console") or 0)
    except (TypeError, ValueError):
        port = 0
    if not 1 <= port <= 65535:
        raise _UnsupportedCommand(f"{device}'s console port is {node.get('console')!r}, not between 1 and 65535")
    return port


class _Session:
    """Keep each console open between lines, so configuration modes and shell state survive."""

    def __init__(self, consoles: LabConsoles):
        self.consoles = consoles
        self.opened: Dict[str, _Console] = {}

    async def close(self) -> None:
        for console in self.opened.values():
            console.writer.close()

    async def enter(self, device: str, command: str) -> str:
        console = await self._device(device)
        try:
            return await console.enter(device, command)
        except TelnetPushError as exc:
            # Never record the login exchange, even if console setup fails.
            raise _InterruptedCommand(str(exc), exc.console_log) from exc

    async def _device(self, device: str) -> _Console:
        consoles = self.consoles
        node = consoles.topology["nodes"][device]
        if is_asa(node):
            system = "asa"
        elif should_push_node(node):
            system = node.get("device_os", "ios")
        elif endpoint_push_driver(node, consoles.host_type) == "linux-shell":
            system = "linux"
        else:
            raise _UnsupportedCommand(f"{device} is a kind of device that can't be recorded yet")
        if device in self.opened:
            return self.opened[device]
        require_telnetlib3()
        # An ASAv has no console of its own: the learner sits at the router beside it and telnets over.
        router, address = device, ""
        if system == "asa":
            path = management_path(device, consoles.topology)
            if not path:
                raise _UnsupportedCommand(f"{device} has no router beside it on its management network to telnet from")
            router, address = path
            previous = self.opened.get(router)
            if previous is not None:
                if not re.fullmatch(r"[A-Za-z0-9_.-]+#", previous.prompt):
                    problem = f"{device} needs {router} at its privileged exec prompt for management telnet"
                    raise _UnsupportedCommand(problem)
                previous.writer.close()
                del self.opened[router]
        port = _console_port(router, consoles.nodes[router])
        host = _console_host(router, consoles.nodes[router], consoles.server_url)
        reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
        console = self.opened[device] = _Console(reader, writer, system)
        if system == "asa":
            await prepare_console(reader, writer, router, "ios")
            # The login lines the one-shot driver uses, so the two paths cannot drift apart.
            login = management_login(node)
            for line, ready in management_login_steps(address, login):
                console.format_answer(await console.cisco(line, ready, seconds=30))
            # The checked-in learner preambles use the template default, even if setup is overridden.
            console.asa_enable_secrets = frozenset((login["enable_secret"], ASA_LOGIN_FIELDS["enable_secret"]))
            greeting = await console.cisco("terminal pager 0", ASA_PROMPT)
        elif system == "linux":
            key = resolve_node_template_key(node, consoles.host_type)
            username, password = choose_linux_login(
                consoles.templates.get(key, {}), consoles.linux_username, consoles.linux_password
            )
            greeting = await log_in_to_linux_console(reader, writer, device, username, password)
        else:
            await prepare_console(reader, writer, device, system)
            await console.cisco("terminal length 0")
            greeting = await console.cisco("terminal width 511")
        console.prompt = _plain(greeting).rstrip().split("\n")[-1].strip()
        if system == "linux":
            console.shell_prompt = console.prompt
        return console


class _InterruptedCommand(TelnetPushError):
    """A typed walkthrough command (not console setup) stopped before the prompt returned."""


async def _record(session: _Session, steps: List[Dict[str, Any]], output: Any) -> str:
    def add(text: str) -> None:
        text = _plain(text)
        output.write(text if text.endswith("\n") else text + "\n")
        output.flush()

    rule = "=" * 70
    try:
        for step in steps:
            add(f"\n{rule}\n{step['title']}\n{rule}")
            last_device = None
            for action in _walkthrough_actions(step):
                if isinstance(action, int):
                    add(WAIT_TRANSCRIPT_LINE.format(seconds=action))
                    await asyncio.sleep(action)
                    continue
                device, command = action
                if device != last_device:
                    add(f"\n----- {device} console -----")
                    last_device = device
                console = session.opened.get(device)
                label = "<ASAv enable secret>" if console and console.awaiting_asa_password else command
                try:
                    shown = await session.enter(device, command)
                except NoAnswer as exc:
                    message = f"{step['title']}: {device}> {label}: {exc}"
                    add(f"[no answer] {message}")
                    raise NoAnswer(message) from exc
                except (TelnetPushError, OSError) as exc:
                    message = f"{step['title']}: {device}> {label}: {exc}"
                    if isinstance(exc, _InterruptedCommand) and exc.console_log:
                        add(exc.console_log)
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
                if refusals:
                    detail = "; ".join(refusals)
                    message = f"{step['title']}: {device} did not understand `{command}`: {detail}"
                    add(f"[problem] {message}")
                    raise ReplayRejected(message, rejected={"device": device, "command": command, "message": detail})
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
            else:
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
