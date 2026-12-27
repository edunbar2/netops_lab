"""Push setup to Linux and VPCS endpoints."""

from __future__ import annotations

import asyncio
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from netops_labs.consoles.cisco import should_push_node
from netops_labs.consoles.telnet import (
    read_some,
    require_telnetlib3,
    resolve_console_host,
    telnetlib3,
    wait_for_console_port,
    write_line,
)
from netops_labs.gns3.interfaces import resolve_node_template_key


def endpoint_push_driver(node_def: Dict[str, Any], host_type: str) -> Optional[str]:
    explicit = node_def.get("endpoint_push_driver")
    if explicit:
        return str(explicit)

    template_key = resolve_node_template_key(node_def, host_type)
    if template_key == "vpcs" or host_type == "vpcs":
        return "vpcs"

    if node_def.get("device_os") == "linux" and template_key in {"alpine", "rhel9"}:
        return "linux-shell"

    if node_def.get("device_os") == "linux":
        return "linux-generated-only"

    return None


def default_linux_endpoint_username(host_type: str) -> str:
    if host_type == "rhel9":
        return "root"
    if host_type == "alpine":
        return "root"
    return "root"


def clean_shell_lines(script_text: str) -> List[str]:
    lines: List[str] = []
    for raw in script_text.splitlines():
        line = raw.rstrip()
        if not line:
            continue
        lines.append(line)
    return lines


async def prepare_linux_console(reader: Any, writer: Any, username: str, password: str, timeout: int = 90) -> str:
    deadline = time.time() + timeout
    buffer = ""
    sent_username = False
    sent_password = False

    while time.time() < deadline:
        await write_line(writer, "", 0.3)
        out = await read_some(reader, 1.0)
        buffer += out
        lowered = buffer.lower()

        if ("login:" in lowered or lowered.endswith("login: ")) and not sent_username:
            await write_line(writer, username, 0.5)
            sent_username = True
            buffer = ""
            continue

        if "password:" in lowered and not sent_password:
            await write_line(writer, password, 0.8)
            sent_password = True
            buffer = ""
            continue

        # Common shell prompts. Keep this broad because Alpine/RHEL images vary.
        if any(prompt in buffer for prompt in ["# ", "$ ", "~# ", "~$ "]):
            return buffer

        # Some appliances boot directly to a shell after pressing enter.
        if sent_username and not password and any(prompt in buffer for prompt in ["> ", "# ", "$ "]):
            return buffer

    return buffer


async def push_linux_shell_config_to_console(
    host: str, port: int, node_name: str, config_text: str, username: str, password: str, timeout: int = 90
) -> str:
    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    log: List[str] = []
    try:
        log.append(await prepare_linux_console(reader, writer, username, password, timeout=timeout))
        log.append(f"\n\n===== {node_name}: begin linux endpoint setup =====\n")
        for line in clean_shell_lines(config_text):
            await write_line(writer, line, 0.08)
            if line.startswith("cat > ") or line == "EOF":
                # Here-doc payloads benefit from slightly more time.
                await asyncio.sleep(0.08)
        await write_line(writer, "sync", 0.2)
        await write_line(writer, "ip addr show eth0", 0.2)
        await write_line(writer, "ip route", 0.2)
        log.append(await read_some(reader, 8.0))
        log.append(f"\n===== {node_name}: end linux endpoint setup =====\n")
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
    linux_username: Optional[str] = None,
    linux_password: str = "",
    linux_login_timeout: int = 90,
) -> None:
    require_telnetlib3()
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
            wait_for_console_port(host, port, timeout)
            log = asyncio.run(push_vpcs_config_to_console(host, port, device, node_def))
            (push_dir / f"{device}_endpoint_push.log").write_text(log, encoding="utf-8", errors="ignore")
        elif driver == "linux-shell":
            if device not in configs:
                print(f"Skipping Linux endpoint {device}: no generated endpoint setup config")
                continue
            username = linux_username or default_linux_endpoint_username(host_type)
            print(f"Pushing Linux endpoint setup to {device} at {host}:{port} as {username}")
            wait_for_console_port(host, port, timeout)
            log = asyncio.run(
                push_linux_shell_config_to_console(
                    host, port, device, configs[device], username, linux_password, timeout=linux_login_timeout
                )
            )
            (push_dir / f"{device}_endpoint_push.log").write_text(log, encoding="utf-8", errors="ignore")
        elif driver == "linux-generated-only":
            message = (
                f"Endpoint {device} is Linux-based. Setup script/config was generated, "
                "but no automatic console push driver is available for this host type.\n"
            )
            print(message.strip())
            (push_dir / f"{device}_endpoint_push.log").write_text(message, encoding="utf-8")
