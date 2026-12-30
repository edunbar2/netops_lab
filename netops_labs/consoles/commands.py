"""Type commands on a device's console and read its answer."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any, Dict, List, Optional

from netops_labs.consoles import nxos
from netops_labs.consoles.asa import is_asa, management_path
from netops_labs.consoles.cisco import prepare_console, read_until_finished, should_push_node
from netops_labs.consoles.endpoints import (
    ANSI_ESCAPE,
    choose_linux_login,
    endpoint_push_driver,
    log_in_to_linux_console,
    run_shell_line,
)
from netops_labs.consoles.rejections import find_rejected_commands
from netops_labs.consoles.telnet import (
    TelnetPushError,
    read_some,
    require_telnetlib3,
    resolve_console_host,
    run_on_console,
    telnetlib3,
    type_line,
    write_line,
)
from netops_labs.gns3.interfaces import resolve_node_template_key

IOS_PROMPT = re.compile(r"(?:^|\n)[A-Za-z0-9_.-]+#\s*$")
# Such as "*Dec 27 18:22:07.685: %LINK-3-UPDOWN: ...". It can appear in the middle of an answer.
LOG_MESSAGE = re.compile(r"%[A-Z0-9_]+(?:-[A-Z0-9_]+)*-[0-7]-[A-Z0-9_]+:")
NOT_UNDERSTOOD = re.compile(
    r"^(?:ERROR: )?% ?(?:Invalid input|Incomplete command|Ambiguous command|Unknown command)|: not found$",
    re.MULTILINE,
)
ASA_PROMPT = re.compile(r"(?:^|\n)[A-Za-z0-9_.-]+(?P<mode>\([^()\n]*\))?# ?$")
ASA_USER_PROMPT = re.compile(r"(?:^|\n)[A-Za-z0-9_.-]+> ?$")
# The first `configure terminal` of an ASAv asks whether it may report errors to Cisco.
ASA_QUESTION = re.compile(r"\[Y\]es, \[N\]o, \[A\]sk later:\s*$")
SECONDS_FOR_A_LOGIN_STEP = 30

# Generous, because logging in and typing have shorter limits of their own.
SECONDS_TO_LOG_IN = 600
SECONDS_FOR_A_COMMAND = 120


class CommandError(RuntimeError):
    """The command did not work."""


class NoAnswer(CommandError):
    """The device did not answer at all, so nothing is known about the lab."""


def answer_to(console_text: str, command: str) -> str:
    """Cut the answer out of what the console showed: without the typed command, the next prompt and log messages."""
    lines = ANSI_ESCAPE.sub("", console_text).replace("\r", "").split("\n")
    typed = [number for number, line in enumerate(lines) if line.rstrip().endswith(command)]
    if not typed:
        raise NoAnswer(f"`{command}` did not appear on the console")
    return "\n".join(line.rstrip() for line in lines[typed[-1] + 1 : -1] if not LOG_MESSAGE.search(line))


class LabConsoles:
    """The consoles of one built lab."""

    def __init__(
        self,
        topology: Dict[str, Any],
        nodes: Dict[str, Dict[str, Any]],
        templates: Dict[str, Dict[str, Any]],
        server_url: str,
        host_type: str,
        linux_username: Optional[str] = None,
        linux_password: str = "",
    ):
        self.topology = topology
        self.nodes = nodes
        self.templates = templates
        self.server_url = server_url
        self.host_type = host_type
        self.linux_username = linux_username
        self.linux_password = linux_password

    def ask(self, device: str, command: str) -> str:
        """Run one command and return its answer."""
        answer = answer_to(self._type(device, [command]), command)
        if NOT_UNDERSTOOD.search(answer) or (self._system(device) == "nxos" and nxos.COMMAND_REFUSAL.search(answer)):
            raise CommandError(f"{device} did not understand `{command}`:\n{answer}")
        return answer

    def enter(self, device: str, commands: List[str]) -> str:
        """Type several commands, such as a configuration change. Raise CommandError if one is refused."""
        text = self._type(device, commands)
        rejected = find_rejected_commands(text.replace("\r", ""), self._system(device))
        if rejected:
            raise CommandError("\n".join(f"{device} rejected `{line}`: {message}" for line, message in rejected))
        return text

    def _type(self, device: str, commands: List[str]) -> str:
        require_telnetlib3()
        node_def = self.topology["nodes"][device]
        console_of = device
        login_seconds = SECONDS_TO_LOG_IN
        if is_asa(node_def):
            # Its own console is a picture, so telnet to it from a router next to it.
            path = management_path(device, self.topology)
            if not path:
                raise CommandError(f"{device} has no router next to it that could reach its command line")
            console_of = path[0]
            typing = self._type_on_asa
        elif self._system(device) == "nxos" and should_push_node(node_def):
            typing = self._type_on_nxos
            # Allow one extra command slot for the pager setup and connection overhead.
            login_seconds = nxos.SECONDS_TO_LOG_IN + SECONDS_FOR_A_COMMAND
        elif should_push_node(node_def):
            typing = self._type_on_cisco
        elif endpoint_push_driver(node_def, self.host_type) == "linux-shell":
            typing = self._type_on_linux
        else:
            raise CommandError(f"{device} is a kind of device that can't be checked yet")
        host = resolve_console_host(self.nodes[console_of], self.server_url)
        port = int(self.nodes[console_of].get("console") or 0)
        try:
            seconds = login_seconds + SECONDS_FOR_A_COMMAND * len(commands)
            return run_on_console(self._connect(typing, host, port, device, commands), seconds)
        except (TelnetPushError, OSError) as exc:
            raise NoAnswer(f"{device}: {exc}") from exc

    @staticmethod
    async def _connect(typing: Any, host: str, port: int, device: str, commands: List[str]) -> str:
        reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
        try:
            return await typing(reader, writer, device, commands)
        finally:
            writer.close()

    def _system(self, device: str) -> str:
        return self.topology["nodes"][device].get("device_os", "ios")

    async def _type_on_cisco(self, reader: Any, writer: Any, device: str, commands: List[str]) -> str:
        await prepare_console(reader, writer, device, self._system(device))
        # A wide terminal keeps long commands whole.
        for command in ("terminal length 0", "terminal width 511", *commands):
            await write_line(writer, command, 0.3)
        text = await read_until_finished(reader, writer)
        if not IOS_PROMPT.search(text.replace("\r", "")):
            raise NoAnswer(f"{device} did not finish `{commands[-1]}`:\n{text}")
        # The prompt can be an old one, from before the device went silent.
        answer_to(text, commands[-1])
        return text

    async def _type_on_nxos(self, reader: Any, writer: Any, device: str, commands: List[str]) -> str:
        await prepare_console(reader, writer, device, "nxos")

        async def step(line: str, seconds: float, label: str) -> str:
            deadline = time.monotonic() + seconds
            echo = re.compile(rf"^(?:{nxos.COMMAND_PROMPT_TEXT})?[ \t]*{re.escape(line.strip())}[ \t]*\n", re.MULTILINE)
            # CRLF is two Enters on NX-OS, which can also drop input while a command runs.
            await type_line(writer, line)
            text = ""
            typed = None
            while time.monotonic() < deadline:
                chunk = await read_some(reader, 0.3)
                text += chunk
                plain = ANSI_ESCAPE.sub("", text).replace("\r", "")
                plain = nxos.COMMAND_SYSLOG.sub(r"\1", plain)
                typed = echo.search(plain)
                # Ignore old prompts: completion must follow this command's echoed line.
                if typed and nxos.COMMAND_PROMPT.search(plain, typed.end() - 1):
                    return line + "\n" + plain[typed.end():].rstrip()
                if not chunk:
                    await asyncio.sleep(0.1)
            # Identify the step without logging command arguments or raw console text.
            status = "echo matched, no final prompt" if typed else "no matching echo"
            raise NoAnswer(f"{device} {label} did not complete within {seconds}s ({status})")

        # Disable paging, but don't depend on an unverified terminal width setting.
        setup = await step("terminal length 0", SECONDS_FOR_A_LOGIN_STEP, "pager setup")
        if find_rejected_commands(setup, "nxos"):
            raise NoAnswer(f"{device} refused to disable NX-OS paging")
        # Each command echo follows the previous prompt; keep it for refusal attribution.
        log = [setup.splitlines()[-1]]
        for number, line in enumerate(commands, 1):
            log.append(await step(line, SECONDS_FOR_A_COMMAND, f"command {number}/{len(commands)}"))
        return "".join(log)

    async def _type_on_asa(self, reader: Any, writer: Any, device: str, commands: List[str]) -> str:
        router, address = management_path(device, self.topology)
        variables = self.topology["nodes"][device].get("vars", {})
        await prepare_console(reader, writer, router, "ios")
        await read_some(reader, 1.0)

        async def step(line: str, wanted: re.Pattern, seconds: float = SECONDS_FOR_A_LOGIN_STEP) -> str:
            # A carriage return only: what follows it would answer the next question of the ASAv.
            await type_line(writer, line)
            text = ""
            deadline = time.monotonic() + seconds
            while time.monotonic() < deadline:
                chunk = await read_some(reader, 0.5)
                text += chunk
                plain = text.replace("\r", "")
                if ASA_QUESTION.search(plain):
                    await type_line(writer, "N")
                    text += "\n"
                elif wanted.search(plain):
                    return text
                if not chunk:
                    await asyncio.sleep(0.2)
            raise NoAnswer(f"{device} did not answer `{line}` over telnet from {router}:\n{text}")

        try:
            await step(f"telnet {address}", re.compile(r"Username: ?$"))
            await step(str(variables.get("username", "admin")), re.compile(r"Password: ?$"))
            await step(str(variables.get("password", "admin")), ASA_USER_PROMPT)
            await step("enable", re.compile(r"Password: ?$"))
            await step(str(variables.get("enable_secret", "admin")), ASA_PROMPT)
            await step("terminal pager 0", ASA_PROMPT)
            text = "".join([await step(command, ASA_PROMPT, SECONDS_FOR_A_COMMAND) for command in commands])
        finally:
            await self._leave_asa(reader, writer)
        return text

    @staticmethod
    async def _leave_asa(reader: Any, writer: Any) -> None:
        """Log out, so that the router's console is the router's again."""
        for line in ("end", "exit"):
            await type_line(writer, line, 0.5)
        await read_some(reader, 2.0)

    async def _type_on_linux(self, reader: Any, writer: Any, device: str, commands: List[str]) -> str:
        template = self.templates.get(resolve_node_template_key(self.topology["nodes"][device], self.host_type), {})
        username, password = choose_linux_login(template, self.linux_username, self.linux_password)
        greeting = await log_in_to_linux_console(reader, writer, device, username, password)
        prompt = ANSI_ESCAPE.sub("", greeting).rstrip().splitlines()[-1]
        return "".join([await run_shell_line(reader, writer, device, command, prompt) for command in commands])
