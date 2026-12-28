"""Give an ASAv firewall its configuration, and wait until it runs with it.

The ASAv shows its console on a VNC screen, where nothing can be read back and typing can't be
checked. So its config is not typed in. It is on a small CD instead, in the file `day0-config`,
which an ASAv reads at its first boot. The config also turns on the serial console, so afterwards
the firewall has a text console like the other devices.
"""

from __future__ import annotations

import asyncio
import hashlib
import io
import re
import time
from functools import partial
from pathlib import Path
from typing import Any, Dict, List, Optional

from netops_labs.consoles.parallel import run_at_once
from netops_labs.consoles.telnet import (
    TelnetPushError,
    read_some,
    require_telnetlib3,
    resolve_console_host,
    run_on_console,
    telnetlib3,
    wait_for_console_port,
    write_line,
)
from netops_labs.gns3.client import set_node_properties, upload_missing_image
from netops_labs.labs.progress import ProgressReporter

SECONDS_TO_BOOT = 600  # A first boot takes about three minutes on a free server.
NUDGE_SECONDS = 10
# An ASAv that shows this name for this long is not going to take its config any more.
UNCONFIGURED = "ciscoasa"
UNCONFIGURED_SECONDS = 120
REFUSED = re.compile(r"^.*(?:% Invalid|ERROR: %).*$", re.MULTILINE)


def is_asa(node: Dict[str, Any]) -> bool:
    return node.get("device_os") == "asa"


def day0_config(config: str) -> str:
    """Turn a rendered config into the file an ASAv reads at its first boot."""
    # Saving is a command for somebody logged in, not a setting.
    lines = [line for line in config.splitlines() if line.strip() != "write memory"]
    return "\n".join(["console serial", *lines]) + "\n"


def day0_disk(text: str) -> bytes:
    """Return a CD image that holds the text as `day0-config`."""
    try:
        from pycdlib import PyCdlib
    except ImportError as exc:
        raise SystemExit(
            "pycdlib is needed for labs with an ASAv. Install with: pip install -r install/requirements.txt"
        ) from exc
    data = text.encode("utf-8")
    disk = PyCdlib()
    disk.new(rock_ridge="1.09", joliet=3, vol_ident="DAY0")
    disk.add_fp(io.BytesIO(data), len(data), "/DAY0CONF.;1", rr_name="day0-config", joliet_path="/day0-config")
    out = io.BytesIO()
    disk.write_fp(out)
    disk.close()
    return out.getvalue()


def attach_day0_disks(
    server_url: str,
    project_id: str,
    topology: Dict[str, Any],
    node_map: Dict[str, Dict[str, Any]],
    configs: Dict[str, str],
) -> None:
    """Put each ASAv's config in its CD drive. This must happen before it first starts."""
    for device, node in node_map.items():
        if device not in configs or not is_asa(topology["nodes"].get(device, {})):
            continue
        text = day0_config(configs[device])
        # Named after its content: the same config is uploaded once, however often the lab is built.
        name = f"netops-day0-{hashlib.sha256(text.encode('utf-8')).hexdigest()[:16]}.iso"
        upload_missing_image(server_url, name, partial(day0_disk, text))
        set_node_properties(server_url, project_id, node["node_id"], {"cdrom_image": name})


async def read_until_configured(host: str, port: int, hostname: str, timeout: int = SECONDS_TO_BOOT) -> str:
    """Follow the boot until the prompt carries the lab's name for this firewall."""
    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    ready = re.compile(rf"[\r\n]{re.escape(hostname)}(?:/\w+)?[>#] ?$")
    log = ""
    typed = 0.0
    unconfigured_since = 0.0
    deadline = time.time() + timeout
    try:
        while time.time() < deadline:
            if time.time() - typed >= NUDGE_SECONDS:
                await write_line(writer, "", 0.3)
                typed = time.time()
            out = await read_some(reader, 1.0)
            if not out:
                await asyncio.sleep(0.2)
                continue
            log += out
            end = log[-200:].rstrip(" ")
            if ready.search(end):
                return log
            if re.search(rf"[\r\n]{UNCONFIGURED}[>#]$", end):
                unconfigured_since = unconfigured_since or time.time()
                if time.time() - unconfigured_since >= UNCONFIGURED_SECONDS:
                    raise TelnetPushError("It started without its configuration.", log)
        raise TelnetPushError(f"It was not ready after {timeout} seconds.", log)
    finally:
        writer.close()


def wait_for_asa_configs(
    project_name: str,
    topology: Dict[str, Any],
    node_map: Dict[str, Dict[str, Any]],
    configs: Dict[str, str],
    out_dir: Path,
    server_url: str,
    progress: Optional[ProgressReporter] = None,
) -> List[str]:
    """Wait for each ASAv and return the problems found, as lines to show the user."""
    progress = progress or ProgressReporter(1)
    push_dir = out_dir / project_name / "push_logs"

    def wait(device: str) -> List[str]:
        node = node_map[device]
        host = resolve_console_host(node, server_url)
        port = int(node.get("console") or 0)
        name = re.search(r"^hostname (\S+)", configs[device], re.MULTILINE)
        hostname = name.group(1) if name else device
        progress.device(device, "configuring")
        print(f"Waiting for {device} to start with its config")
        try:
            wait_for_console_port(host, port, 60)
            log = run_on_console(read_until_configured(host, port, hostname), SECONDS_TO_BOOT + 60)
            refused = [line.strip() for line in REFUSED.findall(log)]
            problems = [f"{device} rejected part of its config: {line}" for line in refused[:3]]
        except (TelnetPushError, OSError) as exc:
            log = getattr(exc, "console_log", "")
            problems = [f"{device}: {exc}"]
        push_dir.mkdir(parents=True, exist_ok=True)
        (push_dir / f"{device}_boot.log").write_text(log, encoding="utf-8", errors="ignore")
        for problem in problems:
            print(problem)
        progress.device(device, "problem" if problems else "ready")
        return problems

    wanted = [device for device in sorted(node_map) if device in configs and is_asa(topology["nodes"].get(device, {}))]
    return [problem for found in run_at_once([partial(wait, device) for device in wanted]) for problem in found]
