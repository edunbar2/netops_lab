"""Push setup to Linux and VPCS endpoints."""

from __future__ import annotations

import asyncio
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from netops_labs.consoles.cisco import should_push_node
from netops_labs.consoles.telnet import (
    TelnetPushError,
    read_some,
    require_telnetlib3,
    resolve_console_host,
    telnetlib3,
    wait_for_console_port,
    write_line,
)
from netops_labs.gns3.interfaces import resolve_node_template_key
from netops_labs.labs.progress import ProgressReporter

# A RHEL9 node needs about 85 seconds on its first boot, because it waits for DHCP.
LINUX_LOGIN_TIMEOUT = 240
# Some setup scripts restart services.
LINUX_SETUP_TIMEOUT = 60
# The console repeats a typed command. The quotes make the command differ from what it prints.
SETUP_FINISHED = "Setup finished"
PRINT_SETUP_FINISHED = 'echo "Setup"" finished"'

ANSI_ESCAPE = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
# "Last login:" is a greeting after a successful login.
LOGIN_PROMPT = re.compile(r"(?<!last )login:$", re.IGNORECASE)
PASSWORD_PROMPT = re.compile(r"password:$", re.IGNORECASE)
SUDO_PASSWORD_PROMPT = re.compile(r"password[^\r\n]*:$", re.IGNORECASE)
SHELL_PROMPT = re.compile(r"[#$]$")


# The catalog marks some hosts by the image they were first written for.
LINUX_SYSTEMS = {"linux", "rhel"}


def endpoint_push_driver(node_def: Dict[str, Any], host_type: str) -> Optional[str]:
    explicit = node_def.get("endpoint_push_driver")
    if explicit:
        return str(explicit)

    template_key = resolve_node_template_key(node_def, host_type)
    if template_key == "vpcs" or host_type == "vpcs":
        return "vpcs"

    if node_def.get("device_os") in LINUX_SYSTEMS and template_key in {"alpine", "rhel9"}:
        return "linux-shell"

    if node_def.get("device_os") in LINUX_SYSTEMS:
        return "linux-generated-only"

    return None


def choose_linux_login(template: Dict[str, Any], username: Optional[str], password: str) -> Tuple[str, str]:
    """Return the username and password for a node.

    The settings file always holds a username, `root` unless it was changed. So
    `root` without a password means nothing was chosen, and the login that
    belongs to the node's template applies.
    """
    template_username = template.get("default_username")
    if template_username and not password and username in (None, "", "root", template_username):
        return str(template_username), str(template.get("default_password") or "")
    return username or "root", password


def clean_shell_lines(script_text: str) -> List[str]:
    lines: List[str] = []
    for raw in script_text.splitlines():
        line = raw.rstrip()
        if not line:
            continue
        lines.append(line)
    return lines


async def log_in_to_linux_console(
    reader: Any, writer: Any, node_name: str, username: str, password: str, timeout: int = LINUX_LOGIN_TIMEOUT
) -> str:
    """Reach a shell prompt and return what the console showed. Raise TelnetPushError if that fails."""
    deadline = time.time() + timeout
    log = ""
    answer = ""  # What the console showed since the last thing typed.
    sent_username = False
    sent_password = False

    await write_line(writer, "", 0.3)
    while time.time() < deadline:
        out = await read_some(reader, 1.0)
        if out:
            log += out
            answer += out
            continue

        # The console is quiet, so the last line is a prompt if there is one.
        text = ANSI_ESCAPE.sub("", answer).rstrip()
        if PASSWORD_PROMPT.search(text) and sent_username:
            if sent_password:
                raise TelnetPushError(f"{node_name}: the console asked {username} for another password", log)
            await write_line(writer, password, 0.5)
            sent_password = True
            answer = ""
        elif LOGIN_PROMPT.search(text) and sent_password:
            raise TelnetPushError(f"{node_name}: login as {username} was refused", log)
        elif LOGIN_PROMPT.search(text) and not sent_username:
            await write_line(writer, username, 0.5)
            sent_username = True
            answer = ""
        elif SHELL_PROMPT.search(text):
            return log
        elif "login timed out" in text.lower():
            sent_username = sent_password = False
            answer = ""
        elif reader.at_eof():
            raise TelnetPushError(f"{node_name}: the console closed the connection", log)
        elif not sent_username or sent_password:
            # Booting, or a message hides the prompt. Between the username and the
            # password this must not happen: an empty line would count as the password.
            await write_line(writer, "", 0.8)

    waiting_for = "a shell prompt" if sent_username else "a login or shell prompt"
    raise TelnetPushError(f"{node_name}: the console did not show {waiting_for} within {timeout} seconds", log)


async def unlock_sudo(reader: Any, writer: Any, node_name: str, username: str, password: str) -> str:
    """Enter the sudo password once, so that it does not interrupt the setup script."""
    await write_line(writer, "sudo true", 0.5)
    log = ""
    answer = ""  # What the console showed since the last thing typed.
    sent_password = False
    deadline = time.time() + 30
    while time.time() < deadline:
        out = await read_some(reader, 1.0)
        if out:
            log += out
            answer += out
            continue
        text = ANSI_ESCAPE.sub("", answer).rstrip()
        if "sudoers" in text:
            break
        if SUDO_PASSWORD_PROMPT.search(text):
            if sent_password:
                break
            await write_line(writer, password, 0.5)
            sent_password = True
            answer = ""
        elif SHELL_PROMPT.search(text):
            return log
        elif reader.at_eof():
            break
    raise TelnetPushError(f"{node_name}: {username} could not use sudo, which the setup script needs", log)


async def finish_linux_setup(reader: Any, writer: Any, timeout: int = LINUX_SETUP_TIMEOUT) -> str:
    """Wait until every command has run. After that, a learner's commands do not mix with them."""
    await write_line(writer, PRINT_SETUP_FINISHED, 0.2)
    deadline = time.time() + timeout
    log = ""
    while time.time() < deadline and not reader.at_eof():
        out = await read_some(reader, 1.0)
        log += out
        text = ANSI_ESCAPE.sub("", log).rstrip()
        if not out and SETUP_FINISHED in text and SHELL_PROMPT.search(text):
            break
    return log


async def push_linux_shell_config_to_console(
    host: str,
    port: int,
    node_name: str,
    config_text: str,
    username: str,
    password: str,
    timeout: int = LINUX_LOGIN_TIMEOUT,
) -> str:
    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    log: List[str] = []
    try:
        log.append(await log_in_to_linux_console(reader, writer, node_name, username, password, timeout=timeout))
        if username != "root" and "sudo " in config_text:
            log.append(await unlock_sudo(reader, writer, node_name, username, password))
        log.append(f"\n\n===== {node_name}: begin linux endpoint setup =====\n")
        for line in clean_shell_lines(config_text):
            await write_line(writer, line, 0.08)
            if line.startswith("cat > ") or line == "EOF":
                # Here-doc payloads benefit from slightly more time.
                await asyncio.sleep(0.08)
        await write_line(writer, "sync", 0.2)
        await write_line(writer, "ip addr show eth0", 0.2)
        await write_line(writer, "ip route", 0.2)
        log.append(await finish_linux_setup(reader, writer))
        log.append(f"\n===== {node_name}: end linux endpoint setup =====\n")
    except TelnetPushError as exc:
        exc.console_log = "".join(log) + exc.console_log
        raise
    finally:
        writer.close()
    return "".join(log)


def vpcs_ip_command(node_def: Dict[str, Any]) -> Optional[str]:
    vars_ = node_def.get("vars", {})
    ip = vars_.get("ip")
    gateway = vars_.get("gateway")
    if not ip or not gateway:
        return None
    return f"ip {ip} {gateway}"


async def push_vpcs_config_to_console(host: str, port: int, node_name: str, node_def: Dict[str, Any]) -> str:
    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    log = []
    try:
        await write_line(writer, "", 0.5)
        log.append(await read_some(reader, 1.5))
        ip_cmd = vpcs_ip_command(node_def)
        if ip_cmd:
            for command in [ip_cmd, "save", "show ip"]:
                await write_line(writer, command, 0.5)
                log.append(f"\n\n===== {node_name}: {command} =====\n")
                log.append(await read_some(reader, 2.0))
        else:
            log.append(f"No VPCS IP configuration found for {node_name}\n")
    finally:
        writer.close()
    return "".join(log)


def push_endpoint_configs(
    project_name: str,
    topology: Dict[str, Any],
    node_map: Dict[str, Dict[str, Any]],
    configs: Dict[str, str],
    out_dir: Path,
    timeout: int,
    server_url: str,
    host_type: str,
    templates: Dict[str, Dict[str, Any]],
    linux_username: Optional[str] = None,
    linux_password: str = "",
    linux_login_timeout: int = LINUX_LOGIN_TIMEOUT,
    progress: Optional[ProgressReporter] = None,
) -> List[str]:
    """Push each endpoint's setup and return the problems found, as lines to show the user."""
    require_telnetlib3()
    progress = progress or ProgressReporter(1)
    problems: List[str] = []
    push_dir = out_dir / project_name / "endpoint_push_logs"
    push_dir.mkdir(parents=True, exist_ok=True)

    for device in sorted(node_map):
        node_def = topology["nodes"].get(device, {})
        if should_push_node(node_def):
            continue

        driver = endpoint_push_driver(node_def, host_type)
        if driver is None:
            continue

        node = node_map[device]
        host = resolve_console_host(node, server_url)
        port = int(node.get("console") or 0)
        if not port:
            print(f"Skipping endpoint {device}: no console port")
            continue

        if driver == "vpcs":
            print(f"Pushing VPCS endpoint config to {device} at {host}:{port}")
            progress.device(device, "configuring")
            try:
                wait_for_console_port(host, port, timeout)
                log = asyncio.run(push_vpcs_config_to_console(host, port, device, node_def))
            except (TelnetPushError, OSError) as exc:
                print(f"Endpoint setup of {device} failed: {exc}")
                problems.append(f"{device}: the endpoint setup was not pushed. {exc}")
                progress.device(device, "problem")
                continue
            (push_dir / f"{device}_endpoint_push.log").write_text(log, encoding="utf-8", errors="ignore")
            progress.device(device, "ready")
        elif driver == "linux-shell":
            if device not in configs:
                print(f"Skipping Linux endpoint {device}: no generated endpoint setup config")
                continue
            template = templates.get(resolve_node_template_key(node_def, host_type), {})
            username, password = choose_linux_login(template, linux_username, linux_password)
            print(f"Pushing Linux endpoint setup to {device} at {host}:{port} as {username}")
            progress.device(device, "configuring")
            try:
                wait_for_console_port(host, port, timeout)
                log = asyncio.run(
                    push_linux_shell_config_to_console(
                        host, port, device, configs[device], username, password, timeout=linux_login_timeout
                    )
                )
            except (TelnetPushError, OSError) as exc:
                print(f"Endpoint setup of {device} failed: {exc}")
                console_log = getattr(exc, "console_log", "")
                (push_dir / f"{device}_endpoint_push.log").write_text(console_log, encoding="utf-8", errors="ignore")
                problems.append(
                    f"{device}: the setup script was not run. {exc}. Run endpoint_setup/{device}.sh on its console."
                )
                progress.device(device, "problem")
                continue
            (push_dir / f"{device}_endpoint_push.log").write_text(log, encoding="utf-8", errors="ignore")
            progress.device(device, "ready")
        elif driver == "linux-generated-only":
            message = (
                f"Endpoint {device} is Linux-based. Setup script/config was generated, "
                "but no automatic console push driver is available for this host type.\n"
            )
            print(message.strip())
            (push_dir / f"{device}_endpoint_push.log").write_text(message, encoding="utf-8")
    return problems
