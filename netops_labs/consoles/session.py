"""Persistent lab console sessions for walkthrough replay and recording tools."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Dict, FrozenSet, List, Optional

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
from netops_labs.consoles.commands import LOG_MESSAGE, CommandError, LabConsoles
from netops_labs.consoles.endpoints import (
    ANSI_ESCAPE,
    choose_linux_login,
    endpoint_push_driver,
    log_in_to_linux_console,
    run_shell_line,
)
from netops_labs.consoles.telnet import (
    TelnetPushError,
    gns3_server_host,
    read_some,
    require_telnetlib3,
    resolve_console_host,
    telnetlib3,
    type_line,
    write_line,
)
from netops_labs.gns3.interfaces import resolve_node_template_key


SECONDS_FOR_A_COMMAND = 180
# How long a console says nothing behind a log message before it is asked for its prompt again.
SECONDS_QUIET_BEFORE_ENTER = 5
CISCO_READY = re.compile(r"(?:^|\n)[A-Za-z0-9_.-]+(?:\([^\n)]*\))?[#>] ?$|\[confirm\] ?$|\][?:] ?$")
# A question a Cisco console waits on, such as "[confirm]" or "? [no]:".
OPEN_QUESTION = re.compile(r"(?:\[confirm\]|\][?:]) ?$")
# NX-OS marks its console messages this way, also those without a %FACILITY-N-NAME code.
NXOS_SYSLOG_ANYWHERE = re.compile(r"%\$ VDC-\d+ %\$")
ASA_PASSWORD_LINE = re.compile(r"(?:^|\n)Password: ?$")
ASA_LOGIN_LINE = re.compile(r"^[ 	]*(?:user[ 	]*name|password|login):[ 	]*$", re.IGNORECASE | re.MULTILINE)
# A login from one device to another, or `enable`, asks for a password that the lab itself set.
SSH_LOGIN = re.compile(r"ssh -l (?P<username>\S+) \S+")
PASSWORD_OR_READY = re.compile(ASA_PASSWORD_LINE.pattern + "|" + CISCO_READY.pattern)
ANSWERED = "[answered with the lab's password]"
EMPTY_PROMPT = re.compile(r"[A-Za-z0-9_.-]+(?:\([^\n)]*\))?#\s*")
IOS_PROMPT_PREFIX = re.compile(r"^[A-Za-z0-9_.-]+(?:\([^)]*\))?[#>] ?")
IOS_SYSLOG = re.compile(r"^\*?[A-Z][a-z]{2} +\d{1,2} \d{2}:\d{2}:\d{2}(?:\.\d+)?: %\w+-\d-\w+:")
IOS_SYSLOG_ANYWHERE = re.compile(IOS_SYSLOG.pattern[1:])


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
# Console destinations other than the GNS3 server host that a session may still open, if any.
CONSOLE_HOST_ALLOWLIST: FrozenSet[str] = frozenset()


def _plain(text: str) -> str:
    text = OSC_ESCAPE.sub("", text)
    text = ANSI_ESCAPE.sub("", text).replace("\r", "")
    return CONTROL_CHARACTERS.sub("", text)


def validate_command(device: str, command: Any) -> str:
    """Refuse a walkthrough command that is empty or carries control characters."""
    if not isinstance(command, str) or not command.strip():
        raise ReplayRejected(f"{device} has an empty walkthrough command")
    if CONTROL_IN_COMMAND.search(command):
        raise ReplayRejected(f"{device} has a walkthrough command with control characters in it")
    return command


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


def _asa_redrawn_echo(line: str, command: str) -> bool:
    """Recognize the echo of a long line on an ASAv, which redraws it with backspaces.

    Its last redraw is the start of the command, cut off with a "$" at the right-hand end. What is
    left of a longer, earlier redraw can still show after the "$".
    """
    line = line.rstrip()
    if "$" not in line or len(command) < 20:
        return False
    start = line.rfind(command[:20])
    end = line.find("$", start)
    if start < 0 or end < 0:
        return False
    return command.startswith(line[start:end]) and line[end + 1:] in command


def _with_typed_echo(text: str, command: str) -> str:
    """Return an ASAv's answer with a redrawn echo written as the line that was typed."""
    lines = []
    for line in text.split("\n"):
        shown = _plain(line)
        # A line that is the command apart from the redraw's backspaces is the typed line too.
        typed = shown.rstrip() == command or _asa_redrawn_echo(shown, command)
        lines.append(command if typed else line)
    return "\n".join(lines)


def _prompt_above_log_messages(plain: str, ready: re.Pattern, command: str) -> str:
    """Return IOS output with its prompt moved below the log messages printed after it, or "".

    Only a prompt after the command's echo counts, so one left from an earlier line does not.
    """
    lines = []
    for line in plain.split("\n"):
        message = IOS_SYSLOG_ANYWHERE.search(line)
        if message and message.start():
            lines += [line[:message.start()], line[message.start():]]
        else:
            lines.append(line)
    index = len(lines) - 1
    while index >= 0 and (not lines[index].strip() or IOS_SYSLOG.match(lines[index])):
        index -= 1
    if index < 1 or index == len(lines) - 1 or not ready.search(lines[index]):
        return ""
    before = lines[:index]
    if not (any(line.rstrip().endswith(command) for line in before) or _ios_split_echo(before, command)):
        return ""
    return "\n".join(before + [line for line in lines[index + 1:] if line.strip()] + [lines[index]])


def _ends_in_log_message(plain: str, system: str) -> bool:
    """Whether the last thing shown is a log message, which can hide the prompt."""
    last = plain.rstrip().rsplit("\n", 1)[-1]
    return bool(LOG_MESSAGE.search(last) or (system == "nxos" and NXOS_SYSLOG_ANYWHERE.search(last)))


def _console_diagnostics(text: str, enter_at: Optional[int], prompt_seen: bool) -> str:
    """Describe a command that never finished, with the console's bytes escaped so nothing is hidden."""
    before, after = (text, "") if enter_at is None else (text[:enter_at], text[enter_at:])
    shown = [
        "[diagnostics] a prompt was seen, but not the command's echo" if prompt_seen
        else "[diagnostics] no prompt was accepted",
        f"[diagnostics] received since the command was typed: {before[-4000:]!r}",
    ]
    if enter_at is None:
        shown.append("[diagnostics] the Enter for a hidden prompt was not sent")
    else:
        if len(after) > 6000:
            after = f"{after[:2000]} [...] {after[-4000:]}"
        shown.append(f"[diagnostics] Enter sent for a hidden prompt; received after it: {after!r}")
    return "\n".join(shown)


def password_to_answer(command: str, login: Dict[str, str]) -> Optional[str]:
    """Return the lab password this command may ask for, or None. `login` is the lab's own, never anyone's."""
    if not login:
        return None
    if command.strip() == "enable":
        return login["enable_secret"]
    ssh = SSH_LOGIN.fullmatch(command.strip())
    return login["password"] if ssh and ssh["username"] == login["username"] else None


class _AsaAuthenticationError(CommandError):
    """An ASAv returned a login prompt instead of accepting a credential."""


class _Console:
    """An open device console, with its current prompt and configuration mode."""

    def __init__(self, reader: Any, writer: Any, system: str, device: str = ""):
        self.reader, self.writer, self.system = reader, writer, system
        self.device = device
        self.prompt = self.shell_prompt = ""
        self.asa_enable_secrets: FrozenSet[str] = frozenset()
        self.skipped_enable = False
        self._recording_needs_login = False
        self.login: Dict[str, str] = {}

    def command_label(self, command: str) -> str:
        """Return the command label a recorder may log."""
        if self.system == "asa" and command.strip() in self.asa_enable_secrets:
            return "<ASAv enable secret>"
        return command

    async def type(self, command: str) -> str:
        """Return raw command output ending at the next prompt; the caller updates `prompt`."""
        try:
            validate_command(self.device, command)
        except ReplayRejected as exc:
            raise TelnetPushError(str(exc)) from None
        if self.system == "linux":
            return await run_shell_line(
                self.reader, self.writer, self.device, command, self.shell_prompt, SECONDS_FOR_A_COMMAND
            )
        if self.system != "asa":
            return await self.cisco(command, require_echo=True)
        if self._recording_needs_login or self.awaiting_asa_password:
            raise TelnetPushError("ASAv session is not ready for recording; reconnect first")
        if command.strip() in self.asa_enable_secrets:
            return f"[skipped] ASAv enable secret\r\n{self.prompt}"
        privileged = ASA_PROMPT.fullmatch(self.prompt)
        if command.strip().lower() == "enable" and privileged and privileged.group("mode") is None:
            return f"[skipped] enable: already privileged\r\n{self.prompt}"
        try:
            # Look for a login prompt that arrived since the last command before writing again.
            pending = await read_some(self.reader, 0.1)
            if ASA_LOGIN_LINE.search(_plain(pending)):
                raise _AsaAuthenticationError("ASAv authentication required; login is not recorded")
            text = await self.cisco(command, require_echo=True, refuse_login=True, initial=pending)
            return _with_typed_echo(text, command.strip())
        except (_AsaAuthenticationError, TelnetPushError) as exc:
            # Neither a login reply nor a partial reply is safe to record.
            self._recording_needs_login = True
            raise TelnetPushError(str(exc)) from None

    @property
    def awaiting_asa_password(self) -> bool:
        return self.system == "asa" and bool(ASA_PASSWORD_LINE.fullmatch(self.prompt))

    async def cisco(
        self, command: str, ready: re.Pattern = CISCO_READY, seconds: Optional[int] = None, require_echo: bool = False,
        *, refuse_login: bool = False, initial: str = "", hold: bool = False,
    ) -> str:
        answering_password = self.awaiting_asa_password
        # Keep the trial driver's matcher unchanged; replay requires a whole prompt line.
        if ready is ASA_PASSWORD_PROMPT:
            ready = ASA_PASSWORD_LINE
        # An ASAv's Password: prompt would take the second half of write_line's CRLF as its answer.
        # `hold` sends no line feed, so that a Password: prompt does not take it as its answer.
        write = type_line if hold or self.system in ("nxos", "asa") else write_line
        await write(self.writer, command, 0.3)
        deadline = time.monotonic() + (SECONDS_FOR_A_COMMAND if seconds is None else seconds)
        text = initial
        asked = False
        heard = time.monotonic()
        enter_at = None
        prompt_seen = False
        while time.monotonic() < deadline:
            chunk = await read_some(self.reader)
            if chunk:
                text += chunk
                heard = time.monotonic()
                if self.system == "asa" and ready is CISCO_READY and not asked and ASA_QUESTION.search(_plain(text)):
                    # It asks once, when the first line enters a configuration mode.
                    asked = True
                    await type_line(self.writer, "N")
                continue
            plain = _plain(text).rstrip("\n")
            if refuse_login and ASA_LOGIN_LINE.search(plain):
                raise _AsaAuthenticationError("ASAv authentication required; login is not recorded")
            if answering_password:
                if ASA_PASSWORD_LINE.search(plain):
                    raise _AsaAuthenticationError("ASAv authentication failed: password prompt repeated")
                if ready is ASA_PROMPT and ASA_USER_PROMPT.search(plain):
                    raise _AsaAuthenticationError("ASAv authentication failed: privileged prompt not reached")
            if ready.search(plain):
                prompt_seen = True
                lines = plain.split("\n")[:-1]
                expected = command.strip()
                if (
                    not require_echo
                    or not expected
                    # An ASAv does not echo what is answered at its Password: prompt.
                    or answering_password
                    or any(line.rstrip().endswith(expected) for line in lines)
                    or (self.system == "ios" and _ios_split_echo(lines, expected))
                    or (self.system == "asa" and any(_asa_redrawn_echo(line, expected) for line in lines))
                ):
                    return text
            # Log messages can keep arriving after the prompt, so it is never the last line.
            if self.system == "ios" and require_echo and not answering_password and command.strip():
                moved = _prompt_above_log_messages(plain, ready, command.strip())
                if moved:
                    return moved
            if self.reader.at_eof():
                break
            # A log message printed after the prompt hides it. One Enter brings a new prompt.
            if (
                self.system in ("ios", "nxos")
                and not answering_password
                and time.monotonic() - heard >= SECONDS_QUIET_BEFORE_ENTER
                and _ends_in_log_message(plain, self.system)
            ):
                enter_at = len(text)
                # NX-OS takes a line feed as a second Enter.
                await (type_line if self.system == "nxos" else write_line)(self.writer, "", 0.0)
                heard = time.monotonic()
            await asyncio.sleep(0.1)
        error = TelnetPushError("the console did not return a prompt", "" if answering_password else text)
        # Only for typed walkthrough lines: console setup types logins, which are never recorded.
        if require_echo and not answering_password:
            error.diagnostics = _console_diagnostics(text, enter_at, prompt_seen)
        raise error

    async def enter(self, device: str, command: str, hold: bool = False) -> str:
        """Type a walkthrough line. `hold` sends no line feed, so a question it raises stays open."""
        command = validate_command(device, command)
        # The answer to an open question goes without one too, or the feed is typed after it.
        hold = hold or bool(OPEN_QUESTION.search(self.prompt or ""))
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
        elif self.system == "ios" and (secret := password_to_answer(command, self.login)) is not None:
            text = await self.cisco(command, PASSWORD_OR_READY, require_echo=True, hold=True)
            if ASA_PASSWORD_LINE.search(_plain(text)):
                reply = await self.cisco(secret, hold=True)
                text = f"{text}\n{ANSWERED}\n{reply.lstrip()}"
        else:
            text = await self.cisco(command, ready, require_echo=True, hold=hold)
        if self.system == "asa":
            text = _with_typed_echo(text, command.strip())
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


class ConsoleSession:
    """Keep each console open between lines, so configuration modes and shell state survive."""

    def __init__(self, consoles: LabConsoles):
        self.consoles = consoles
        self.opened: Dict[str, _Console] = {}
        self._recording_open = asyncio.Lock()

    async def close(self) -> None:
        for console in self.opened.values():
            console.writer.close()
        self.opened.clear()

    async def wait(self, seconds: int) -> None:
        """Pause between walkthrough commands, leaving every opened console open."""
        await asyncio.sleep(seconds)

    async def enter(self, device: str, command: str, hold: bool = False) -> str:
        console = await self._device(device)
        try:
            return await console.enter(device, command, hold)
        except TelnetPushError as exc:
            # Never record the login exchange, even if console setup fails.
            error = _InterruptedCommand(str(exc), exc.console_log)
            error.diagnostics = exc.diagnostics
            raise error from exc

    async def device(self, device: str) -> _Console:
        """Open a console for raw recording, without exposing any ASAv setup output."""
        async with self._recording_open:
            try:
                return await self._device(device)
            except (CommandError, TelnetPushError, OSError, asyncio.CancelledError) as exc:
                console = self.opened.pop(device, None)
                if console is not None:
                    console.writer.close()
                if isinstance(exc, asyncio.CancelledError) or not is_asa(self.consoles.topology["nodes"][device]):
                    raise
                # Recorders may write TelnetPushError.console_log as well as its message.
                raise TelnetPushError(str(exc)) from None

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
        # An ASAv's console is a screen that can't be read, so record over telnet from the router beside it.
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
        console = self.opened[device] = _Console(reader, writer, system, device)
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
            console.login = management_login(node)
            await prepare_console(reader, writer, device, system)
            await console.cisco("terminal length 0")
            greeting = await console.cisco("terminal width 511")
        console.prompt = _plain(greeting).rstrip().split("\n")[-1].strip()
        if system == "linux":
            console.shell_prompt = console.prompt
        return console


class _InterruptedCommand(TelnetPushError):
    """A typed walkthrough command (not console setup) stopped before the prompt returned."""
