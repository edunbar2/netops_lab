#!/usr/bin/env python3
"""Record what a lab's devices really show: build the lab, type a list of commands, save the output, remove it.

    python tools/record_labs.py --server http://gns3.example:3080 ccna_na_access_vlan_wrong

The commands of a lab come from `tools/recordings/<lab>.txt`, one per line:

    == See the problem for yourself
    USER_PC> ping -c 4 192.168.10.1
    SW1> show vlan brief
    wait 40

A line that starts with `==` is a heading in the recording. `DEVICE>` without a command presses Enter.
`wait 40` waits that many seconds, for the network to catch up with a change. Lines that start with `#`
are notes. A lab without such a file gets the commands of its walkthrough, in their order.

When `ssh -l <the lab's user> <address>` or `enable` asks for a password on a Cisco device, the lab's own is typed.
After `reload`, the next lines answer its questions, such as `DEVICE> no` and then `DEVICE>`.

Each recording is written to `recordings/<lab>.txt`, also while it is still going on. Three labs run side
by side (`--at-once`), and each is removed, also when something goes wrong. `--start-gap` waits that many
seconds between the starts of two labs' commands, so that they do not all start typing at the same moment.
Other commands, the learning site and runs on other computers can use the server at the same time.

Exit code: 0 if every command was recorded, 1 if some lab needs a look, 2 if the labs could not be recorded.
"""

from __future__ import annotations

import argparse
import asyncio
import collections
import datetime
import re
import signal
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from netops_labs.catalog.loader import apply_template_overrides, load_catalog  # noqa: E402
from netops_labs.cli import apply_settings, resolve_node_actions  # noqa: E402
from netops_labs.cli import build_parser as build_generator_parser  # noqa: E402
from netops_labs.consoles.asa import is_asa, management_login, management_path  # noqa: E402
from netops_labs.consoles.cisco import prepare_console, should_push_node  # noqa: E402
from netops_labs.consoles.commands import NOT_UNDERSTOOD, LabConsoles  # noqa: E402
from netops_labs.consoles.endpoints import (  # noqa: E402
    ANSI_ESCAPE,
    choose_linux_login,
    endpoint_push_driver,
    log_in_to_linux_console,
    run_shell_line,
)
from netops_labs.consoles.session import (  # noqa: E402
    ANSWERED,
    ASA_PASSWORD_LINE,
    IOS_SYSLOG_ANYWHERE,
    ConsoleSession,
    password_to_answer,
)
from netops_labs.consoles.telnet import (  # noqa: E402
    TelnetPushError,
    read_some,
    require_telnetlib3,
    resolve_console_host,
    run_on_console,
    telnetlib3,
    type_line,
    write_line,
)
from netops_labs.gns3.client import delete_project, request_json  # noqa: E402
from netops_labs.gns3.interfaces import resolve_node_template_key  # noqa: E402
from netops_labs.labs.builder import build_project  # noqa: E402
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs  # noqa: E402
from netops_labs.labs.faults import apply_data_patches  # noqa: E402
from netops_labs.labs.sharing import SharedProgress  # noqa: E402
from netops_labs.settings import load_app_config  # noqa: E402
from tools import lab_runs, try_labs  # noqa: E402

COMMAND_LISTS = ROOT / "tools" / "recordings"
RECORDED, NEEDS_A_LOOK, NOT_RECORDED = 0, 1, 2
# Own name, so that --remove-leftovers never touches a test of the labs.
DEFAULT_OWNER = "recording"
SECONDS_FOR_A_COMMAND = 180
# After Ctrl+C, how long to wait for a lab's devices to be made before its project is removed.
SECONDS_TO_FINISH_BUILDING = 600
# After this long without output, Enter is pressed, because a log message can hide the prompt.
QUIET_BEFORE_ENTER = 8
# The end of an IOS or NX-OS console that is ready for more, in any mode or with a question.
CISCO_READY = re.compile(r"(?:[\r\n][A-Za-z0-9_.-]+(?:\([^)\r\n]*\))?#|\[confirm\]|\][?:]) ?$")
# A line that is only a prompt. The console adds one when it takes the end of a line as a second Enter.
EMPTY_PROMPT = re.compile(r"[A-Za-z0-9_.-]+(?:\([^)\r\n]*\))?#\s*")
COMMAND_LINE = re.compile(r"^(?P<device>[A-Za-z0-9_.-]+)>(?: (?P<command>.*))?$")
# What a console asks before it goes on, such as "[confirm]" or "Save? [yes/no]:".
QUESTION = re.compile(r"(?:\[confirm\]|\][?:]) ?$")
# After `reload` a switch waits at its user prompt, until `enable`.
USER_PROMPT = re.compile(r"[\r\n][A-Za-z0-9_.-]+> ?$")
WAIT_LINE = re.compile(r"^wait (?P<seconds>\d+)$")


@dataclass
class Item:
    kind: str
    """`heading`, `command` or `wait`."""
    text: str = ""
    device: str = ""
    seconds: int = 0


def parse_commands(text: str) -> List[Item]:
    items = []
    for number, line in enumerate(text.splitlines(), 1):
        line = line.rstrip()
        if not line or line.startswith("#"):
            continue
        command = COMMAND_LINE.match(line)
        wait = WAIT_LINE.match(line)
        if line.startswith("=="):
            items.append(Item("heading", line.strip("= ")))
        elif command:
            items.append(Item("command", (command["command"] or "").strip(), command["device"]))
        elif wait:
            items.append(Item("wait", seconds=int(wait["seconds"])))
        else:
            raise ValueError(f"line {number} is not a heading, a wait or a command such as 'SW1> show clock': {line}")
    return items


def without_empty_prompts(lines: List[str]) -> List[str]:
    """Drop the lines that are only a prompt after the typed command. A learner does not see them."""
    return lines[:1] + [line for line in lines[1:] if not EMPTY_PROMPT.fullmatch(line)]


def commands_of(lab_id: str, lab: Dict[str, Any], folder: Path) -> List[Item]:
    """Return what to type for this lab. Raise ValueError if nothing says so."""
    file = folder / f"{lab_id}.txt"
    if file.is_file():
        items = parse_commands(file.read_text(encoding="utf-8"))
    else:
        items = []
        for step in lab.get("walkthrough_steps", []):
            items.append(Item("heading", step["title"]))
            for group in step["command_groups"]:
                items += [
                    Item("command", command, device) for device in group["devices"] for command in group["commands"]
                ]
    if not any(item.kind == "command" for item in items):
        raise ValueError(f"{lab_id} has no walkthrough, so write its commands to {file}")
    return items


class Device:
    """One console that stays open for the whole recording, so that a device stays where the last command left it."""

    def __init__(self, name: str, reader: Any, writer: Any):
        self.name, self.reader, self.writer = name, reader, writer
        self.prompt = ""

    async def waiting(self) -> str:
        """Return what the console showed since the last command, such as log messages."""
        text = ""
        while chunk := await read_some(self.reader, 1.0):
            text += chunk
        return text


def _without_last_messages(shown: str) -> str:
    """Return what is shown without the log messages at its end, which can hide a password prompt."""
    lines = shown.split("\n")
    while lines:
        message = IOS_SYSLOG_ANYWHERE.search(lines[-1])
        kept = lines[-1][: message.start()] if message else lines[-1]
        if kept.strip():
            return "\n".join(lines[:-1] + [kept])
        lines.pop()
    return ""


class CiscoDevice(Device):
    system = "ios"
    login: Dict[str, str] = {}
    asking = False
    reloaded = False

    async def open(self) -> None:
        await prepare_console(self.reader, self.writer, self.name, self.system)
        await self.waiting()
        # A wide terminal keeps long lines whole.
        for command in ("terminal length 0", "terminal width 511"):
            await self.type(command)
        shown = await self.type("")
        self.prompt = shown.rstrip("\r\n ").splitlines()[-1].strip()

    async def type(self, command: str) -> str:
        secret = password_to_answer(command, self.login) if self.system == "ios" else None
        # No line feed where a question follows or is open, or the feed answers it before the next line does.
        hold = secret is not None or command == "reload" or self.asking
        await (type_line if hold else write_line)(self.writer, command, 0.3)
        self.asking = False
        self.reloaded = self.reloaded or command == "reload"
        text = ""
        heard = time.monotonic()
        deadline = heard + SECONDS_FOR_A_COMMAND
        while time.monotonic() < deadline:
            chunk = await read_some(self.reader, 1.0)
            if chunk:
                text += chunk
                heard = time.monotonic()
                continue
            shown = ANSI_ESCAPE.sub("", text).replace("\r", "")
            if secret is not None and ASA_PASSWORD_LINE.search(_without_last_messages(shown)):
                await type_line(self.writer, secret, 0.3)
                text += f"\n{ANSWERED}\n"
                secret = None
                heard = time.monotonic()
                continue
            privileged = CISCO_READY.search(ANSI_ESCAPE.sub("", text))
            if privileged or (self.reloaded and USER_PROMPT.search(shown)):
                if privileged and not QUESTION.search(shown):
                    self.reloaded = command == "reload"
                self.asking = bool(QUESTION.search(shown))
                return text
            if self.reader.at_eof():
                raise TelnetPushError(f"{self.name}: the console closed the connection", text)
            # Enter at a login's password prompt would be a wrong password.
            if (secret is None or command == "enable") and time.monotonic() - heard >= QUIET_BEFORE_ENTER:
                await write_line(self.writer, "", 0.0)
                heard = time.monotonic()
            await asyncio.sleep(0.2)
        raise TelnetPushError(f"{self.name}: `{command}` did not finish within {SECONDS_FOR_A_COMMAND} seconds", text)


class LinuxDevice(Device):
    username = password = ""

    async def open(self) -> None:
        greeting = await log_in_to_linux_console(self.reader, self.writer, self.name, self.username, self.password)
        self.prompt = ANSI_ESCAPE.sub("", greeting).rstrip().splitlines()[-1].strip()
        self.shell_prompt = self.prompt

    async def type(self, command: str) -> str:
        try:
            return await run_shell_line(
                self.reader, self.writer, self.name, command, self.shell_prompt, SECONDS_FOR_A_COMMAND
            )
        except TelnetPushError:
            self.writer.write("\x03")  # So that a command that never ends does not swallow the next ones.
            raise


class AsaDevice:
    """An ASAv console whose connection and login are owned by the shared session."""

    async def open(self, session: ConsoleSession, name: str) -> None:
        self.console = await session.device(name)

    @property
    def prompt(self) -> str:
        return self.console.prompt

    @prompt.setter
    def prompt(self, prompt: str) -> None:
        self.console.prompt = prompt

    def command_label(self, command: str) -> str:
        return self.console.command_label(command)

    async def type(self, command: str) -> str:
        return await self.console.type(command)


class Recording:
    """The text of one lab's recording. It is written to its file after every command."""

    def __init__(self, file: Path, heading: List[str]):
        self.file = file
        self.text = "\n".join(heading) + "\n"
        self.problems: List[str] = []
        self.save()

    def add(self, text: str) -> None:
        text = ANSI_ESCAPE.sub("", text).replace("\r", "")
        self.text += text if text.endswith("\n") else text + "\n"
        self.save()

    def problem(self, text: str) -> None:
        self.problems.append(text)
        print(f"PROBLEM: {text}", flush=True)
        self.add(f"[problem] {text}")

    def save(self) -> None:
        self.file.write_text(self.text, encoding="utf-8")


class LabSession:
    """The consoles of one built lab."""

    def __init__(self, args: argparse.Namespace, catalog: Dict[str, Any], lab: Dict[str, Any], nodes: Dict[str, Any]):
        self.args, self.catalog, self.nodes = args, catalog, nodes
        self.topology = apply_data_patches(catalog["topologies"][lab["topology"]], lab)
        self.devices: Dict[str, Device | AsaDevice] = {}
        self.asa_session = ConsoleSession(LabConsoles(
            self.topology, nodes, catalog["templates"], args.server, args.host_type,
            args.linux_endpoint_username, args.linux_endpoint_password or "",
        ))
        self.asa_routers: Dict[str, str] = {}

    async def device(self, name: str) -> Device | AsaDevice:
        if name in self.devices:
            return self.devices[name]
        node = self.topology["nodes"][name]
        if is_asa(node):
            asa = AsaDevice()
            self._reserve_asa_router(name)
            await asa.open(self.asa_session, name)
            self.devices[name] = asa
            return asa
        if name in self.asa_routers:
            raise TelnetPushError(f"{name}'s console is in use by {self.asa_routers[name]}")
        if should_push_node(node):
            kind = CiscoDevice
        elif endpoint_push_driver(node, self.args.host_type) == "linux-shell":
            kind = LinuxDevice
        else:
            raise TelnetPushError(f"{name} is a kind of device that can't be recorded yet")
        host = resolve_console_host(self.nodes[name], self.args.server)
        port = int(self.nodes[name].get("console") or 0)
        reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
        device = kind(name, reader, writer)
        if isinstance(device, CiscoDevice):
            device.system = node.get("device_os", "ios")
            device.login = management_login(node)
        else:
            key = resolve_node_template_key(node, self.args.host_type)
            device.username, device.password = choose_linux_login(
                self.catalog["templates"].get(key, {}),
                self.args.linux_endpoint_username,
                self.args.linux_endpoint_password or "",
            )
        await device.open()
        self.devices[name] = device
        return device

    def _reserve_asa_router(self, name: str) -> None:
        # Use the same path lookup as the shared session, only to coordinate console ownership.
        path = management_path(name, self.topology)
        if not path:
            return  # The shared session reports the missing management path.
        router, _ = path
        if self.asa_routers.get(router) == name:
            raise TelnetPushError("ASAv setup did not finish; start a new recording to reconnect safely")
        if router in self.asa_routers:
            raise TelnetPushError(f"{router}'s console is in use by {self.asa_routers[router]}")
        previous = self.devices.get(router)
        if isinstance(previous, CiscoDevice):
            if not re.fullmatch(r"[A-Za-z0-9_.-]+#", previous.prompt):
                raise TelnetPushError(f"{name} needs {router} at its privileged exec prompt for management telnet")
            previous.writer.close()
            del self.devices[router]
        # Do not reopen the router while it could still be inside the ASAv's telnet session.
        self.asa_routers[router] = name

    async def record(self, items: List[Item], recording: Recording) -> str:
        """Type everything in order. run_on_console expects a text back, which stays empty."""
        shown_last = ""
        try:
            for item in items:
                if item.kind == "heading":
                    recording.add(f"\n{'=' * 70}\n{item.text}\n{'=' * 70}")
                    shown_last = ""
                elif item.kind == "wait":
                    print(f"Waiting {item.seconds} seconds", flush=True)
                    recording.add(f"\n[waited {item.seconds} seconds]")
                    await asyncio.sleep(item.seconds)
                else:
                    shown_last = await self._command(item, shown_last, recording)
        finally:
            for device in self.devices.values():
                if isinstance(device, Device):
                    device.writer.close()
            await self.asa_session.close()
        return ""

    async def _command(self, item: Item, shown_last: str, recording: Recording) -> str:
        """Type one command and add it to the recording. Return the device it was typed on."""
        asa = is_asa(self.topology["nodes"][item.device])
        label = None if asa else item.text
        if label is not None:
            print(f"{item.device}> {label}", flush=True)
        try:
            device = await self.device(item.device)
            if isinstance(device, AsaDevice):
                label = device.command_label(item.text)
                print(f"{item.device}> {label}", flush=True)
                meanwhile = ""  # Only the shared ASAv session may read and filter its console.
            else:
                meanwhile = await device.waiting()
            if shown_last != item.device:
                recording.add(f"\n----- {item.device} console -----")
            if meanwhile.strip():
                recording.add(f"[appeared by itself]\n{meanwhile.strip()}\n[end of what appeared by itself]")
            started = time.monotonic()
            answer = await device.type(item.text)
        except (TelnetPushError, OSError) as exc:
            where = item.device if label is None else f"{item.device}> {label}"
            recording.problem(f"{where}: {exc}")
            if not asa and getattr(exc, "console_log", ""):
                recording.add(exc.console_log[-4000:])
            return ""
        lines = ANSI_ESCAPE.sub("", answer).replace("\r", "").split("\n")
        # What was typed follows the prompt that the console showed before.
        space = " " if isinstance(device, LinuxDevice) else ""
        recording.add(device.prompt + space + "\n".join(without_empty_prompts(lines[:-1])))
        device.prompt = lines[-1].strip() or device.prompt
        seconds = time.monotonic() - started
        if seconds >= 5:
            recording.add(f"[took {seconds:.0f} seconds]")
        if NOT_UNDERSTOOD.search("\n".join(line.rstrip() for line in lines)):
            recording.problem(f"{item.device} did not understand `{label}`")
        return item.device


class _RememberProject(SharedProgress):
    """Say which lab each line belongs to, remember its project, and tell when its devices are made."""

    def __init__(self, server_url: str, memory_limit: int, lab_id: str, devices_made: Callable[[], None]):
        super().__init__(server_url, memory_limit)
        self.lab_id = lab_id
        self.devices_made = devices_made

    def step(self, message: str) -> None:
        # The first step after the devices and links are made. The next lab may be built from here on.
        if message.startswith("Refreshing"):
            self.devices_made()
        super().step(f"{self.lab_id}: {message}")

    def detail(self, message: str) -> None:
        super().detail(f"{self.lab_id}: {message}")


def record_lab(
    options: argparse.Namespace,
    catalog: Dict[str, Any],
    lab_id: str,
    name: str,
    items: List[Item],
    heading: List[str],
    devices_made: Callable[[], None],
    wait_for_start: Optional[Callable[[], None]] = None,
) -> List[str]:
    """Build the lab in a new project with this name, record it and remove it. Return what needs a look."""
    args = build_generator_parser().parse_args(
        ["--scenario", lab_id, "--server", options.server, "--name", name, "--out", str(options.work)]
    )
    apply_settings(args, load_app_config(None))
    resolve_node_actions(args)
    lab = catalog["scenarios"][lab_id]
    recording = Recording(options.out / f"{lab_id}.txt", [*heading, f"project {name}"])
    progress = _RememberProject(args.server, options.memory_limit, lab_id, devices_made)
    try:
        print(f"\n===== {lab_id}: building the lab =====", flush=True)
        try:
            environment = create_template_environment(resolve_template_dirs(args, catalog))
            built = build_project(args, catalog, environment, lab_id, lab, progress)
        except SystemExit as exc:
            recording.problem(f"The lab could not be built. {exc.__cause__ or exc.code}")
            return recording.problems
        recording.add("Devices: " + ", ".join(device_kinds(catalog, lab, args.host_type)))
        for problem in built.problems:
            recording.problem(f"Built with a problem: {problem}")
        print(f"\n===== {lab_id}: recording, after {options.settle} seconds to settle =====", flush=True)
        time.sleep(options.settle)
        if wait_for_start is not None:
            wait_for_start()
        session = LabSession(args, catalog, lab, built.nodes)
        seconds = 600 + sum(item.seconds if item.kind == "wait" else SECONDS_FOR_A_COMMAND for item in items)
        try:
            run_on_console(session.record(items, recording), seconds)
        except TelnetPushError as exc:
            recording.problem(str(exc))
    finally:
        print(f"\n===== {lab_id}: removing the lab =====", flush=True)
        progress.close()
        project_id = progress.project_id or next(
            (p["project_id"] for p in request_json("GET", args.server, "/v2/projects") if p["name"] == name), ""
        )
        if project_id:
            delete_project(args.server, project_id)
    return recording.problems


class Recordings:
    """Record several labs side by side, each in a thread of its own."""

    def __init__(self, options: argparse.Namespace, catalog: Dict[str, Any], commands: Dict[str, List[Item]]):
        self.options = options
        self.catalog = catalog
        self.commands = commands
        self.waiting = collections.deque(commands)
        self.problems: Dict[str, List[str]] = {}
        self.failures: List[str] = []
        self.stop = threading.Event()
        # Held while a lab's devices are made, so that this happens to one lab at a time.
        self.creating = threading.Lock()
        # When the next lab's commands may start, and the lock that keeps the turns in order.
        self.next_start = 0.0
        self.starting = threading.Lock()
        self.names: List[str] = []
        self.running = 0

    def run(self) -> None:
        workers = min(self.options.at_once, len(self.commands))
        threads = [threading.Thread(target=self._work, daemon=True) for _ in range(workers)]
        try:
            for thread in threads:
                thread.start()
            self._wait(threads)
        except KeyboardInterrupt:
            self._remove_all()
            raise

    def _wait(self, threads: List[threading.Thread]) -> None:
        # In short steps, because Windows can't interrupt a longer wait with Ctrl+C.
        while any(thread.is_alive() for thread in threads):
            for thread in threads:
                thread.join(0.5)

    def _remove_all(self) -> None:
        """Remove the labs after Ctrl+C, which only reaches the main thread."""
        self.stop.set()
        print("\nStopping. Removing the labs.", flush=True)
        # Not while devices are being made, or a project could be left behind half built.
        held = self.creating.acquire(timeout=SECONDS_TO_FINISH_BUILDING)
        try:
            for project in request_json("GET", self.options.server, "/v2/projects"):
                if project["name"] in self.names:
                    delete_project(self.options.server, project["project_id"])
        finally:
            if held:
                self.creating.release()

    def _work(self) -> None:
        while not self.stop.is_set():
            try:
                lab_id = self.waiting.popleft()
            except IndexError:
                return
            try:
                self._record(lab_id)
            except try_labs.CannotTry as exc:
                self.failures.append(str(exc))
                self.stop.set()
            except Exception as exc:
                traceback.print_exc()
                self.failures.append(f"{lab_id} could not be recorded. {exc}")
                self.stop.set()

    def _record(self, lab_id: str) -> None:
        self.creating.acquire()
        held = True
        counted = False

        def devices_made() -> None:
            nonlocal held
            if held:
                held = False
                self.creating.release()

        try:
            if self.stop.is_set():
                return
            self._wait_for_memory()
            if self.stop.is_set():
                return
            name = try_labs.new_project_name(self.options.owner, lab_id)
            self.names.append(name)
            self.running += 1
            counted = True
            heading = [lab_id, f"Recorded {datetime.date.today()} from commit {commit()}"]
            heading.append("Console text is as received, without terminal control codes. Lines in [ ] are notes.")
            try:
                self.problems[lab_id] = record_lab(
                    self.options,
                    self.catalog,
                    lab_id,
                    name,
                    self.commands[lab_id],
                    heading,
                    devices_made,
                    self._wait_for_start,
                )
            except Exception as exc:
                if not self.stop.is_set():
                    traceback.print_exc()
                raise try_labs.CannotTry(f"{lab_id} was interrupted, look for the project {name}. {exc}") from exc
        finally:
            if counted:
                self.running -= 1
            devices_made()

    def _wait_for_start(self) -> None:
        """Wait for this lab's turn to start its commands, keeping --start-gap between the starts."""
        with self.starting:
            delay = self.next_start - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            self.next_start = time.monotonic() + self.options.start_gap

    def _wait_for_memory(self) -> None:
        """Wait for one of the other labs to be removed, if the server is too full for one more."""
        announced = False
        while not self.stop.is_set():
            try:
                try_labs.check_server(self.options.server, self.options.memory_limit)
                return
            except try_labs.CannotTry as exc:
                if not self.running:
                    raise
                if not announced:
                    print(f"Waiting for a lab to finish before the next one. {exc}", flush=True)
                    announced = True
                time.sleep(lab_runs.SECONDS_BETWEEN_LOOKS)


def device_kinds(catalog: Dict[str, Any], lab: Dict[str, Any], host_type: str) -> List[str]:
    """Name what each device of the lab is, because the output depends on it."""
    nodes = catalog["topologies"][lab["topology"]]["nodes"]
    return [f"{name} is {resolve_node_template_key(node, host_type)}" for name, node in nodes.items()]


def commit() -> str:
    try:
        return subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Record the console output of labs on a real GNS3 server.")
    parser.add_argument("--server", required=True, help="GNS3 server URL.")
    parser.add_argument("labs", nargs="+", help="Lab IDs.")
    parser.add_argument("--out", type=Path, default=Path("recordings"), help="Folder for the recordings.")
    parser.add_argument("--work", type=Path, default=Path("generated_labs"), help="Folder for the labs' files.")
    parser.add_argument("--commands", type=Path, default=COMMAND_LISTS, help="Folder with the lists of commands.")
    parser.add_argument("--settle", type=int, default=60, help="Seconds to wait after a lab is built. Default: 60.")
    parser.add_argument("--owner", default=DEFAULT_OWNER, help="Part of the project names. Default: recording.")
    parser.add_argument(
        "--remove-leftovers",
        action="store_true",
        help="First remove projects of the same owner that no recording is using any more.",
    )
    parser.add_argument("--at-once", type=int, default=3, help="Labs to record side by side. Default: 3.")
    parser.add_argument(
        "--start-gap",
        type=int,
        default=0,
        help="Seconds between the starts of two labs' commands. Default: 0.",
    )
    parser.add_argument("--memory-limit", type=int, default=80, help="Don't start above this percentage. Default: 80.")
    return parser


def main(arguments: Optional[List[str]] = None) -> int:
    parser = build_parser()
    options = parser.parse_args(arguments)
    if not re.fullmatch(r"[A-Za-z0-9-]+", options.owner):
        parser.error("--owner can only have letters, digits and hyphens.")
    if options.at_once < 1:
        parser.error("--at-once must be at least 1.")
    if options.start_gap < 0:
        parser.error("--start-gap cannot be negative.")
    signal.signal(signal.SIGTERM, try_labs.stop_gently)
    require_telnetlib3()
    catalog = load_catalog(None)
    apply_template_overrides(catalog, None)
    unknown = [lab_id for lab_id in options.labs if lab_id not in catalog["scenarios"]]
    if unknown:
        parser.error(f"no such lab: {', '.join(unknown)}")
    try:
        # Read every list before the first lab is built, so that a mistake shows at once.
        labs = catalog["scenarios"]
        commands = {lab_id: commands_of(lab_id, labs[lab_id], options.commands) for lab_id in options.labs}
    except ValueError as exc:
        parser.error(str(exc))
    options.out.mkdir(parents=True, exist_ok=True)

    run = Recordings(options, catalog, commands)
    try:
        try_labs.check_server(options.server, options.memory_limit)
        if options.remove_leftovers:
            try_labs.remove_leftovers(options.server, options.owner)
        run.run()
    except try_labs.CannotTry as exc:
        run.failures.append(str(exc))
    except KeyboardInterrupt:
        print("\nThe recording was stopped. Its labs were removed.", flush=True)
        return NOT_RECORDED

    print()
    for lab_id in commands:
        found = run.problems.get(lab_id)
        if found is None:
            print(f"{lab_id}: not recorded", flush=True)
            continue
        result = f"recorded, but look at {len(found)} problem(s)" if found else "recorded"
        print(f"{lab_id}: {result} in {options.out / (lab_id + '.txt')}", flush=True)
    if run.failures:
        print(f"\nThe labs could not all be recorded. {' '.join(run.failures)}", flush=True)
        return NOT_RECORDED
    return NEEDS_A_LOOK if any(run.problems.values()) else RECORDED


if __name__ == "__main__":
    raise SystemExit(main())
