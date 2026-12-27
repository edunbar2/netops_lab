"""Log in to Cisco consoles, push configs and run commands."""

from __future__ import annotations

import asyncio
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from netops_labs.consoles.rejections import find_rejected_commands
from netops_labs.consoles.telnet import (
    TelnetPushError,
    read_some,
    require_telnetlib3,
    resolve_console_host,
    telnetlib3,
    wait_for_console_port,
    write_line,
)
from netops_labs.labs.progress import ProgressReporter


async def prepare_ios_console(reader: Any, writer: Any, hostname: str, timeout: int = 240) -> str:
    deadline = time.time() + timeout
    buffer = ""
    while time.time() < deadline:
        await write_line(writer, "", 0.3)
        out = await read_some(reader, 1.0)
        buffer += out
        lowered = buffer.lower()

        if "would you like to enter the initial configuration dialog" in lowered:
            await write_line(writer, "no", 0.5)
            buffer = ""
            continue
        if "would you like to terminate autoinstall" in lowered:
            await write_line(writer, "yes", 0.5)
            buffer = ""
            continue
        if "press return to get started" in lowered:
            await write_line(writer, "", 0.5)
            buffer = ""
            continue
        if "password:" in lowered:
            await write_line(writer, "admin", 0.5)
            buffer = ""
            continue
        if re.search(r"[\r\n][A-Za-z0-9_.-]+>\s*$", buffer):
            await write_line(writer, "enable", 0.5)
            buffer = ""
            continue
        if re.search(r"[\r\n][A-Za-z0-9_.-]+#\s*$", buffer):
            return buffer

    raise TelnetPushError(f"{hostname}: console did not reach privileged exec prompt", buffer)


async def read_until_finished(reader: Any, writer: Any, timeout: int = 60) -> str:
    """Read until the device has worked through everything typed so far and shows its prompt again."""
    deadline = time.time() + timeout
    buffer = ""
    quiet_reads = 0
    while time.time() < deadline:
        out = await read_some(reader, 1.0)
        if out:
            buffer += out
            quiet_reads = 0
            continue
        quiet_reads += 1
        if quiet_reads >= 5 and re.search(r"[\r\n][A-Za-z0-9_.-]+#\s*$", buffer):
            break
        if reader.at_eof():
            raise TelnetPushError("the console closed the connection", buffer)
        if quiet_reads % 25 == 0:
            # A log message can hide the prompt, so ask for a new one.
            await write_line(writer, "", 0.0)
    return buffer


async def push_ios_config_to_console(
    host: str, port: int, hostname: str, config_text: str, chunk_lines: int = 15, login_timeout: int = 240
) -> str:
    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    log = []
    try:
        log.append(await prepare_ios_console(reader, writer, hostname, timeout=login_timeout))
        # A wide terminal keeps long commands whole in the log.
        for command in ["terminal length 0", "terminal width 511", "configure terminal"]:
            await write_line(writer, command, 0.3)
            log.append(await read_some(reader, 0.8))

        lines = []
        for raw in config_text.splitlines():
            line = raw.rstrip()
            if not line or line.lower() == "end":
                continue
            lines.append(line)

        for i in range(0, len(lines), chunk_lines):
            for line in lines[i : i + chunk_lines]:
                await write_line(writer, line, 0.03)
            log.append(await read_some(reader, 0.8))

        for command in ["end", "write memory"]:
            await write_line(writer, command, 0.8)
            log.append(await read_some(reader, 3.0))
        log.append(await read_until_finished(reader, writer))
    except TelnetPushError as exc:
        exc.console_log = "".join(log) + exc.console_log
        raise
    finally:
        writer.close()
    return "".join(log)


async def run_ios_commands_on_console(host: str, port: int, hostname: str, commands: List[str]) -> str:
    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    log = []
    try:
        log.append(await prepare_ios_console(reader, writer, hostname))
        await write_line(writer, "terminal length 0", 0.3)
        log.append(await read_some(reader, 0.8))
        for command in commands:
            await write_line(writer, command, 0.5)
            log.append(f"\n\n===== {hostname}: {command} =====\n")
            log.append(await read_some(reader, 3.0))
    finally:
        writer.close()
    return "".join(log)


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
    problems: List[str] = []
    push_dir = out_dir / project_name / "push_logs"
    push_dir.mkdir(parents=True, exist_ok=True)

    for device in sorted(node_map):
        node_def = topology["nodes"].get(device, {})
        if not should_push_node(node_def) or device not in configs:
            continue

        node = node_map[device]
        host = resolve_console_host(node, server_url)
        port = int(node.get("console") or 0)
        if not port:
            print(f"Skipping {device}: no console port")
            continue

        print(f"Pushing config to {device} at {host}:{port}")
        progress.device(device, "configuring")
        try:
            wait_for_console_port(host, port, timeout)
            log = asyncio.run(push_ios_config_to_console(host, port, device, configs[device], login_timeout=timeout))
        except (TelnetPushError, OSError) as exc:
            print(f"Config push to {device} failed: {exc}")
            console_log = getattr(exc, "console_log", "")
            (push_dir / f"{device}_push.log").write_text(console_log, encoding="utf-8", errors="ignore")
            problems.append(f"{device}: the config was not pushed completely. {exc}")
            progress.device(device, "problem")
            continue
        (push_dir / f"{device}_push.log").write_text(log, encoding="utf-8", errors="ignore")
        rejected = find_rejected_commands(log)
        if rejected:
            print(f"{device} rejected {len(rejected)} command(s)")
        problems.extend(f"{device} rejected `{command}`: {message}" for command, message in rejected)
        progress.device(device, "problem" if rejected else "ready")
    return problems
