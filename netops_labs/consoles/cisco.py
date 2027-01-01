"""Log in to Cisco consoles, push configs and run commands."""

from __future__ import annotations

import asyncio
import re
import time
from functools import partial
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from netops_labs.consoles.ios_config import missing_settings
from netops_labs.consoles.nxos import SECONDS_TO_LOG_IN as NXOS_SECONDS_TO_LOG_IN
from netops_labs.consoles.nxos import prepare_nxos_console
from netops_labs.consoles.parallel import run_at_once
from netops_labs.consoles.rejections import find_rejected_commands
from netops_labs.consoles.telnet import (
    TelnetPushError,
    read_some,
    require_telnetlib3,
    resolve_console_host,
    run_on_console,
    telnetlib3,
    type_line,
    wait_for_console_port,
    write_line,
)
from netops_labs.labs.progress import ProgressReporter

# A router that is still starting keeps what is typed and works through it later. A "no" too many
# then lands at the "Router>" prompt, where IOS looks it up as a host name, one slow lookup each.
DIALOG_RETRY_SECONDS = 30
QUIET_SECONDS = 3  # Press Enter again after the console has said nothing for this long.
NUDGE_SECONDS = 15  # ... or after this long, if log messages keep arriving.
SECONDS_TO_FINISH = 180  # For the device to work through its config, after everything is typed.
# An IOSvL2 switch answers `show running-config` in its own time: in the 2026-12-30 server trial
# every IOSvL2 node (SW1, SW2, ACC1, ACC2, DIST1, DIST2, ACCESS1) was still sending its config
# after 15 seconds, and the wait of 15 seconds called those healthy switches unreadable. Wait as
# long for a read as a push waits for a device to work through its config.
READBACK_SECONDS = SECONDS_TO_FINISH
# On a busy server a read can come back cut short while the device is fine, so ask again.
READBACK_ATTEMPTS = 3
READBACK_PAUSE_SECONDS = 5

SETUP_DIALOGS = (
    ("would you like to enter the initial configuration dialog", "no"),
    ("would you like to terminate autoinstall", "yes"),
)

# What a device prints when it crashes or restarts. None of it belongs to a config push.
RESTART = re.compile(
    r"CPU exception occurred|Unexpected exception to CPU|Reload requested|enter the initial configuration dialog"
    r"|Abort Power On Auto Provisioning",
    re.IGNORECASE,
)
LAST_PROMPT = re.compile(r"[\r\n]([A-Za-z0-9_.-]+)(?:\([^)\r\n]*\))?[#>]\s*$")
LOGIN_PROMPT = re.compile(r"(?:username|password|login):\s*$", re.IGNORECASE)


async def _prepare_ios_readback(reader: Any, writer: Any, hostname: str, timeout: int) -> str:
    """Wake a quiet console, but never submit an answer at a login or setup prompt."""
    deadline = time.monotonic() + timeout
    buffer = ""
    woke = enabled = False
    while time.monotonic() < deadline:
        out = await read_some(reader, 0.5)
        buffer += out
        lowered = buffer.lower()
        if any(question in lowered for question, _answer in SETUP_DIALOGS):
            raise TelnetPushError("the console is asking for authentication or initial setup")
        prompt = LAST_PROMPT.search(buffer)
        if prompt and re.search(r"[\r\n][A-Za-z0-9_.-]+#\s*$", buffer):
            # A healthy privileged prompt takes precedence over old banner/boot text.
            return buffer
        raise_if_restarted(buffer)
        if re.search(r"(?:username|password|login):", lowered):
            raise TelnetPushError("the console is asking for authentication or initial setup")
        if reader.at_eof():
            raise TelnetPushError("the console closed the connection")
        if not woke and (not buffer.strip() or "press return to get started" in lowered):
            await type_line(writer, "", 0)
            woke = True
        elif not enabled and prompt and buffer.rstrip().endswith(">"):
            await type_line(writer, "enable", 0)
            buffer = ""
            enabled = True
        if not out:
            await asyncio.sleep(0.1)
    raise TelnetPushError(f"{hostname}: console did not reach privileged exec prompt")


async def prepare_ios_console(
    reader: Any, writer: Any, hostname: str, timeout: int = 240, *, read_only: bool = False,
) -> str:
    if read_only:
        return await _prepare_ios_readback(reader, writer, hostname, timeout)
    deadline = time.time() + timeout
    buffer = ""
    answered: Dict[str, float] = {}
    heard = typed = 0.0

    async def type_line(line: str) -> None:
        nonlocal typed
        await write_line(writer, line, 0.5)
        typed = time.time()

    await type_line("")
    while time.time() < deadline:
        out = await read_some(reader, 1.0)
        now = time.time()
        if now - typed >= NUDGE_SECONDS or (not out and now - max(heard, typed) >= QUIET_SECONDS):
            await type_line("")
        if not out:
            # read_some returns at once when there is nothing to read.
            await asyncio.sleep(0.1)
            continue
        heard = now
        buffer += out

        if re.search(r"[\r\n][A-Za-z0-9_.-]+#\s*$", buffer):
            return buffer
        if re.search(r"[\r\n][A-Za-z0-9_.-]+>\s*$", buffer):
            await type_line("enable")
            buffer = ""
            continue

        lowered = buffer.lower()
        dialog = next((item for item in SETUP_DIALOGS if item[0] in lowered), None)
        if dialog:
            question, answer = dialog
            if now - answered.get(question, 0.0) >= DIALOG_RETRY_SECONDS:
                await type_line(answer)
                answered[question] = time.time()
                buffer = ""
            else:
                # Asked again because of an Enter. The answer is already on its way.
                buffer = buffer[lowered.rfind(question) + len(question) :]
        elif "press return to get started" in lowered:
            await type_line("")
            buffer = ""
        elif "password:" in lowered:
            await type_line("admin")
            buffer = ""

    raise TelnetPushError(f"{hostname}: console did not reach privileged exec prompt", buffer)


async def prepare_console(
    reader: Any, writer: Any, hostname: str, device_os: str, timeout: int = 240, *, read_only: bool = False,
) -> str:
    """Bring a console to its privileged prompt, whatever the switch or router runs."""
    if device_os == "nxos":
        return await prepare_nxos_console(reader, writer, hostname, timeout=max(timeout, NXOS_SECONDS_TO_LOG_IN))
    return await prepare_ios_console(reader, writer, hostname, timeout=timeout, read_only=read_only)


async def read_until_prompt(
    reader: Any, timeout: float = 30, *, prompt: Optional[re.Pattern[str]] = None,
    visible: Callable[[str], str] = str,
) -> str:
    """Read until the prompt is back, so that the next line is not typed too early."""
    deadline = time.time() + timeout
    buffer = ""
    while time.time() < deadline:
        out = await read_some(reader, 0.3)
        buffer += out
        if prompt is not None:
            text = visible(buffer)
            for line in text.splitlines():
                if re.match(r"\s*(?:CPU exception|Reload requested|Unexpected exception|Would you like|Abort Power On|\d\d:\d\d:\d\d .*UTC)", line, re.IGNORECASE):
                    raise_if_restarted(line)
            if prompt.search(text):
                return text
            if reader.at_eof():
                raise TelnetPushError("the console closed the connection before its prompt returned")
        elif re.search(r"#\s*$", buffer) and not out.endswith("\n"):
            break
        if not out:
            await asyncio.sleep(0.1)
    if prompt is not None:
        raise TelnetPushError("the console did not return to its privileged prompt")
    return buffer


def raise_if_restarted(text: str) -> None:
    sign = RESTART.search(text)
    if sign:
        raise TelnetPushError(f"It crashed or restarted. Its console said: {sign.group()}")


async def read_until_finished(reader: Any, writer: Any, timeout: int = SECONDS_TO_FINISH) -> str:
    """Read until the device has worked through everything typed so far and shows its prompt again."""
    deadline = time.time() + timeout
    buffer = ""
    quiet_reads = 0
    while time.time() < deadline:
        out = await read_some(reader, 1.0)
        if out:
            buffer += out
            quiet_reads = 0
            if RESTART.search(buffer):
                return buffer
            continue
        quiet_reads += 1
        if quiet_reads >= 5 and re.search(r"[\r\n][A-Za-z0-9_.-]+#\s*$", buffer):
            return buffer
        if reader.at_eof():
            raise TelnetPushError("the console closed the connection", buffer)
        if quiet_reads % 25 == 0:
            # A log message can hide the prompt, so ask for a new one.
            await write_line(writer, "", 0.0)
    raise TelnetPushError("Its prompt did not come back", buffer)


async def find_lost_config(host: str, port: int, name: str, timeout: int = 60) -> str:
    """Look at a device that was configured before. Return what is wrong, or nothing if it still has its name."""
    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    seen = ""
    deadline = time.time() + timeout
    try:
        while time.time() < deadline and not reader.at_eof():
            await write_line(writer, "", 0.3)
            seen += await read_some(reader, 3.0)
            if RESTART.search(seen):
                return "it crashed or restarted after its config was pushed"
            login = re.search(r"([A-Za-z0-9_.-]+) login:\s*$", seen)
            if login and login.group(1) == "switch":
                return "it asks for a login under its factory name, so it restarted and lost its config"
            prompt = LAST_PROMPT.search(seen)
            if prompt:
                shown = prompt.group(1)
                # IOS cuts long names off.
                if shown == name or (len(shown) >= 20 and name.startswith(shown)):
                    return ""
                return f"it calls itself {shown}, so it restarted or lost its config"
            if LOGIN_PROMPT.search(seen):
                return ""  # A device without a config doesn't ask who you are.
            await asyncio.sleep(1)
    finally:
        writer.close()
    return "it no longer answers on its console"


def seconds_to_type(config_text: str) -> float:
    """Return a generous estimate, for a console that is slow to take each line."""
    return 0.5 * len(config_text.splitlines())


async def push_ios_config_to_console(
    host: str,
    port: int,
    hostname: str,
    config_text: str,
    chunk_lines: int = 15,
    login_timeout: int = 240,
    device_os: str = "ios",
) -> str:
    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    log = []
    try:
        log.append(await prepare_console(reader, writer, hostname, device_os, timeout=login_timeout))
        # A wide terminal keeps long commands whole in the log.
        # NX-OS takes the "\r\n" of `write_line` as two presses of Enter, as Linux does.
        type_command = type_line if device_os == "nxos" else write_line
        for command in ["terminal length 0", "terminal width 511", "configure terminal"]:
            await type_command(writer, command, 0.3)
            log.append(await read_some(reader, 0.8))

        save = "copy running-config startup-config" if device_os == "nxos" else "write memory"
        lines = []
        for raw in config_text.splitlines():
            line = raw.rstrip()
            if not line or line.lower() in ("end", "copy running-config startup-config"):
                continue
            lines.append(line)

        if device_os == "nxos":
            # NX-OS can take seconds over a line, such as "feature", and drops what is typed meanwhile.
            for line in lines:
                await type_command(writer, line, 0.03)
                log.append(await read_until_prompt(reader))
        else:
            for i in range(0, len(lines), chunk_lines):
                for line in lines[i : i + chunk_lines]:
                    await write_line(writer, line, 0.03)
                log.append(await read_some(reader, 0.8))

        for command in ["end", save]:
            await type_command(writer, command, 0.8)
            log.append(await read_some(reader, 3.0))
        raise_if_restarted("".join(log[1:]))
        log.append(await read_until_finished(reader, writer))
        raise_if_restarted("".join(log[1:]))
    except TelnetPushError as exc:
        exc.console_log = "".join(log) + exc.console_log
        raise
    except asyncio.CancelledError as exc:
        raise TelnetPushError("The console was stuck, so it was given up", "".join(log)) from exc
    finally:
        writer.close()
    return "".join(log)


async def run_ios_commands_on_console(
    host: str, port: int, hostname: str, commands: List[str], device_os: str = "ios"
) -> str:
    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    log = []
    try:
        log.append(await prepare_console(reader, writer, hostname, device_os))
        await write_line(writer, "terminal length 0", 0.3)
        log.append(await read_some(reader, 0.8))
        for command in commands:
            await write_line(writer, command, 0.5)
            log.append(f"\n\n===== {hostname}: {command} =====\n")
            log.append(await read_some(reader, 3.0))
    finally:
        writer.close()
    return "".join(log)


async def read_ios_running_config(
    host: str, port: int, device: str, login_timeout: int = READBACK_SECONDS,
) -> str:
    """Read running settings without entering configuration mode or saving anything."""
    # ios_checkpoint also uses should_push_node; avoid a module-level import cycle.
    from netops_labs.consoles.ios_checkpoint import (
        RUNNING_CONFIG,
        is_complete,
        without_banners,
        without_log_messages,
    )

    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    try:
        # The same time the pusher gives a console to reach its prompt.
        greeting = await prepare_console(reader, writer, device, "ios", timeout=login_timeout, read_only=True)
        name = LAST_PROMPT.search(greeting)
        if not name:
            raise TelnetPushError("no privileged exec prompt was found")
        prompt = re.compile(r"(?:[\r\n]" + re.escape(name[1]) + r"#[ \t]*)+[\r\n \t]*\Z")
        await type_line(writer, "terminal length 0", 0)
        await read_until_prompt(reader, READBACK_SECONDS, prompt=prompt)
        # A log line can arrive between `end` and the prompt that follows it.
        prompt_line = re.compile(
            r"^[ \t]*" + re.escape(name[1]) + r"(?:\([^)]*\))?#[ \t]*$", re.MULTILINE
        )
        for attempt in range(READBACK_ATTEMPTS):
            if attempt:
                # Whatever is left of the last answer must not pass for the start of the next one.
                await asyncio.sleep(READBACK_PAUSE_SECONDS)
                await read_some(reader, 3.0)
            await type_line(writer, RUNNING_CONFIG, 0)
            output = await read_until_prompt(reader, READBACK_SECONDS, prompt=prompt, visible=without_banners)
            running = prompt.sub("", prompt_line.sub("", without_log_messages(output)))
            if is_complete(running):
                return running
        raise TelnetPushError("show running-config returned an incomplete configuration")
    finally:
        writer.close()


def should_push_node(node: Dict[str, Any]) -> bool:
    return bool(node.get("push_config", node.get("device_os") == "ios"))


def push_cisco_configs(
    project_name: str,
    topology: Dict[str, Any],
    node_map: Dict[str, Dict[str, Any]],
    configs: Dict[str, str],
    out_dir: Path,
    timeout: int,
    server_url: str,
    progress: Optional[ProgressReporter] = None,
) -> List[str]:
    """Push each device's config and return the problems found, as lines to show the user."""
    require_telnetlib3()
    progress = progress or ProgressReporter(1)
    push_dir = out_dir / project_name / "push_logs"
    push_dir.mkdir(parents=True, exist_ok=True)

    def push(device: str) -> Tuple[List[str], Optional[Tuple[str, str, int]]]:
        """Configure one device. Return its problems, and how to look at it again if it took the config."""
        node_def = topology["nodes"][device]
        node = node_map[device]
        host = resolve_console_host(node, server_url)
        port = int(node.get("console") or 0)
        if not port:
            print(f"Skipping {device}: no console port")
            progress.device(device, "problem")
            return [f"{device}: the config was not pushed, because GNS3 gave it no console port"], None
        print(f"Pushing config to {device} at {host}:{port}")
        device_os = node_def.get("device_os", "ios")
        # A Nexus switch takes far longer to reach its login, and is typed into one line at a time.
        login_seconds = max(timeout, NXOS_SECONDS_TO_LOG_IN) if device_os == "nxos" else timeout
        progress.device(device, "configuring")
        try:
            wait_for_console_port(host, port, timeout)
            log = run_on_console(
                push_ios_config_to_console(
                    host, port, device, configs[device], login_timeout=login_seconds, device_os=device_os
                ),
                login_seconds + seconds_to_type(configs[device]) + SECONDS_TO_FINISH + 60,
            )
        except (TelnetPushError, OSError) as exc:
            print(f"Config push to {device} failed: {exc}")
            console_log = getattr(exc, "console_log", "")
            (push_dir / f"{device}_push.log").write_text(console_log, encoding="utf-8", errors="ignore")
            progress.device(device, "problem")
            return [f"{device}: the config was not pushed completely. {exc}"], None
        (push_dir / f"{device}_push.log").write_text(log, encoding="utf-8", errors="ignore")
        # A router that is still starting prints its startup file, with complaints of its own.
        # Only what follows the first command of the push can be a refused line.
        start = log.find("configure terminal")
        rejected = find_rejected_commands(log[max(start, 0) :], device_os)
        if rejected:
            print(f"{device} rejected {len(rejected)} command(s)")
        progress.device(device, "problem" if rejected else "ready")
        refused = [f"{device} rejected `{command}`: {message}" for command, message in rejected]
        return refused, (device, host, port)

    def look_again(device: str, host: str, port: int) -> List[str]:
        name = re.search(r"^hostname (\S+)", configs[device], re.MULTILINE)
        if not name:
            return []
        try:
            lost = run_on_console(find_lost_config(host, port, name.group(1)), 90)
        except (TelnetPushError, OSError) as exc:
            lost = f"its console can't be reached any more. {exc}"
        if not lost:
            return []
        print(f"{device} has a problem: {lost}")
        progress.device(device, "problem")
        return [f"{device}: {lost}"]

    def compare_running(device: str, host: str, port: int, refused: List[str]) -> List[str]:
        from netops_labs.consoles.ios_checkpoint import without_banners

        try:
            # The read may wait for the prompt (the pusher's console timeout), then for terminal
            # length 0 and each try of show running-config to be answered (READBACK_SECONDS).
            running = run_on_console(
                read_ios_running_config(host, port, device, timeout),
                timeout + (1 + READBACK_ATTEMPTS) * READBACK_SECONDS + 60,
            )
        except (TelnetPushError, OSError) as exc:
            # Do not include raw running config or connection addresses in the problem report.
            reason = (
                str(exc) if isinstance(exc, TelnetPushError)
                else f"Console connection failed ({type(exc).__name__})."
            )
            found = [f"{device}: its running configuration could not be read. {reason}"]
        else:
            missing = missing_settings(without_banners(configs[device]), running)
            found = [
                f"{device} is missing `{line}`: it is not in its running configuration"
                for line in missing
            ]
            if not missing and not refused:
                print(f"{device}: its settings match what was sent")
        if found:
            progress.device(device, "problem")
        return found

    wanted = [
        device
        for device in sorted(node_map)
        if should_push_node(topology["nodes"].get(device, {})) and device in configs
    ]
    pushed = run_at_once([partial(push, device) for device in wanted])
    problems = [problem for found, _configured in pushed for problem in found]
    # A device can also crash while the others are configured.
    configured = [(found, target) for found, target in pushed if target is not None]
    looked = run_at_once([partial(look_again, *target) for _found, target in configured])
    read_back = run_at_once([
        partial(compare_running, *target, refused)
        for (refused, target), lost in zip(configured, looked)
        if not lost and topology["nodes"][target[0]].get("device_os") == "ios"
    ])
    return problems + [problem for found in looked + read_back for problem in found]
