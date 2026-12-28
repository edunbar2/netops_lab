"""Save the output of a lab's verification commands."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from netops_labs.consoles.cisco import run_ios_commands_on_console, should_push_node
from netops_labs.consoles.telnet import (
    require_telnetlib3,
    resolve_console_host,
    run_on_console,
    wait_for_console_port,
)


def collect_verification(
    project_name: str,
    topology: Dict[str, Any],
    scenario: Dict[str, Any],
    node_map: Dict[str, Dict[str, Any]],
    out_dir: Path,
    timeout: int,
    server_url: str,
) -> None:
    require_telnetlib3()
    verify_dir = out_dir / project_name / "verification_output"
    verify_dir.mkdir(parents=True, exist_ok=True)

    global_cmds = scenario.get("verification", [])
    per_device = scenario.get("verification_by_device", {})

    for device in sorted(node_map):
        node_def = topology["nodes"].get(device, {})
        if not should_push_node(node_def):
            continue
        commands = list(per_device.get(device, global_cmds))
        if not commands:
            continue

        node = node_map[device]
        host = resolve_console_host(node, server_url)
        port = int(node.get("console") or 0)
        if not port:
            continue

        print(f"Collecting verification from {device}")
        wait_for_console_port(host, port, timeout)
        device_os = node_def.get("device_os", "ios")
        login_seconds = 900 if device_os == "nxos" else 300
        output = run_on_console(
            run_ios_commands_on_console(host, port, device, commands, device_os), login_seconds + 10 * len(commands)
        )
        (verify_dir / f"{device}_verification.txt").write_text(output, encoding="utf-8", errors="ignore")
