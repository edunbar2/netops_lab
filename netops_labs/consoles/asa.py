"""Give an ASAv firewall its configuration, and wait until it runs with it.

The ASAv shows its console on a VNC screen, where nothing can be read back and typing can't be
checked. So its config is not typed in. It is on a small CD instead, in the file `day0-config`,
which an ASAv reads at its first boot. Nothing can be read from it afterwards either, so a
neighboring router pings it: an ASAv only answers once it has started with its addresses.
"""

from __future__ import annotations

import hashlib
import io
import ipaddress
import re
import time
from functools import partial
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from netops_labs.consoles.cisco import prepare_ios_console, read_until_prompt, should_push_node
from netops_labs.consoles.parallel import run_at_once
from netops_labs.consoles.telnet import (
    TelnetPushError,
    require_telnetlib3,
    resolve_console_host,
    run_on_console,
    telnetlib3,
    write_line,
)
from netops_labs.gns3.client import set_node_properties, upload_missing_image
from netops_labs.labs.progress import ProgressReporter

SECONDS_TO_BOOT = 600  # A first boot takes about three minutes on a free server.
SECONDS_BETWEEN_PINGS = 10
ADDRESS = re.compile(r"^\s*ip address (\d[\d.]+) ([\d.]+)", re.MULTILINE)
ANSWERED = re.compile(r"Success rate is [1-9]")
ASA_PROMPT = re.compile(r"(?:^|\n)[A-Za-z0-9_.-]+(?P<mode>\([^()\n]*\))?# ?$")
ASA_USER_PROMPT = re.compile(r"(?:^|\n)[A-Za-z0-9_.-]+> ?$")
# The first `configure terminal` of an ASAv asks whether it may report errors to Cisco.
ASA_QUESTION = re.compile(r"\[Y\]es, \[N\]o, \[A\]sk later:\s*$")
# An ASAv asks for a password on the way to its user prompt and again for enable.
ASA_PASSWORD_PROMPT = re.compile(r"Password: ?$")

# The defaults `config_templates/asa_firewall.j2` writes when a lab does not set its own login.
ASA_LOGIN_FIELDS = {"username": "admin", "password": "admin", "enable_secret": "admin"}


def is_asa(node: Dict[str, Any]) -> bool:
    return node.get("device_os") == "asa"


def management_login(node: Dict[str, Any]) -> Dict[str, str]:
    """The login an ASAv is given over its management telnet: the lab's, else the template's default."""
    variables = node.get("vars", {}) or {}
    return {field: variables.get(field) or default for field, default in ASA_LOGIN_FIELDS.items()}


def management_login_steps(address: str, login: Dict[str, str]) -> List[Tuple[str, re.Pattern]]:
    """The lines that log in to an ASAv over telnet, each with the prompt it answers.

    Typed at a router's console next to the firewall: telnet to it, its user login, then enable.
    """
    return [
        (f"telnet {address}", re.compile(r"Username: ?$")),
        (login["username"], ASA_PASSWORD_PROMPT),
        (login["password"], ASA_USER_PROMPT),
        ("enable", ASA_PASSWORD_PROMPT),
        (login["enable_secret"], ASA_PROMPT),
    ]


def management_path(device: str, topology: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """Return a router on the firewall's management network, and the firewall's address there.

    From that router's console, telnet opens a command line on the ASAv that can be read back.
    """
    variables = topology["nodes"][device].get("vars", {})
    inside = variables.get("telnet_interface", "inside")
    own = next((i for i in variables.get("interfaces", []) if i.get("nameif") == inside and i.get("ip")), None)
    if not own:
        return None
    own_address = ipaddress.ip_interface(own["ip"])
    for name, node in sorted(topology["nodes"].items()):
        if node.get("device_os", "ios") != "ios" or not should_push_node(node):
            continue
        for interface in node.get("vars", {}).get("interfaces", []):
            if interface.get("ip") and ipaddress.ip_interface(interface["ip"]).ip in own_address.network:
                return name, str(own_address.ip)
    return None


def day0_config(config: str) -> str:
    """Turn a rendered config into the file an ASAv reads at its first boot."""
    # Saving is a command for somebody logged in, not a setting.
    lines = [line for line in config.splitlines() if line.strip() != "write memory"]
    return "\n".join(lines) + "\n"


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


def neighbors_of(device: str, topology: Dict[str, Any], configs: Dict[str, str]) -> List[Tuple[str, List[str]]]:
    """Return each router that shares a network with the firewall, with the addresses it can ping there."""
    own = [ipaddress.ip_interface(f"{address}/{mask}") for address, mask in ADDRESS.findall(configs[device])]
    found = []
    for name, config in sorted(configs.items()):
        if name == device or not should_push_node(topology["nodes"][name]):
            continue
        theirs = [ipaddress.ip_address(address) for address, _mask in ADDRESS.findall(config)]
        reachable = [str(mine.ip) for mine in own if any(a in mine.network and a != mine.ip for a in theirs)]
        if reachable:
            found.append((name, reachable))
    return found


async def ping_from_router(host: str, port: int, hostname: str, addresses: List[str]) -> Tuple[bool, str]:
    """Ping the addresses from a router's console. Stop at the first one that answers."""
    require_telnetlib3()
    reader, writer = await telnetlib3.open_connection(host=host, port=port, connect_minwait=0.5, shell=None)
    log = ""
    try:
        log += await prepare_ios_console(reader, writer, hostname, timeout=60)
        for address in addresses:
            await write_line(writer, f"ping {address} repeat 3 timeout 1", 0.3)
            answer = await read_until_prompt(reader, 30)
            log += answer
            if ANSWERED.search(answer):
                return True, log
        return False, log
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
    lab_nodes: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[str]:
    """Wait for each ASAv in node_map and return the problems found, as lines to show the user.

    lab_nodes are all the nodes of the lab, where node_map only holds some of them.
    """
    progress = progress or ProgressReporter(1)
    lab_nodes = lab_nodes or node_map
    push_dir = out_dir / project_name / "push_logs"

    def answers(device: str) -> Tuple[bool, str]:
        neighbors = [(name, ips) for name, ips in neighbors_of(device, topology, configs) if name in lab_nodes]
        deadline = time.time() + SECONDS_TO_BOOT
        log = ""
        while neighbors and time.time() < deadline:
            for name, addresses in neighbors:
                host = resolve_console_host(lab_nodes[name], server_url)
                port = int(lab_nodes[name].get("console") or 0)
                try:
                    answered, log = run_on_console(ping_from_router(host, port, name, addresses), 180)
                except (TelnetPushError, OSError) as exc:
                    answered, log = False, f"{name}: {exc}"
                if answered:
                    return True, log
            time.sleep(SECONDS_BETWEEN_PINGS)
        return False, log

    def wait(device: str) -> List[str]:
        progress.device(device, "configuring")
        print(f"Waiting for {device} to start with its config")
        answered, log = answers(device)
        push_dir.mkdir(parents=True, exist_ok=True)
        (push_dir / f"{device}_boot.log").write_text(log, encoding="utf-8", errors="ignore")
        progress.device(device, "ready" if answered else "problem")
        if answered:
            return []
        problem = f"{device}: no router next to it got an answer from it in {SECONDS_TO_BOOT} seconds."
        print(problem)
        return [problem]

    wanted = [device for device in sorted(node_map) if device in configs and is_asa(topology["nodes"].get(device, {}))]
    return [problem for found in run_at_once([partial(wait, device) for device in wanted]) for problem in found]
