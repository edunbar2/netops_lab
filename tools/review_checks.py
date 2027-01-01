#!/usr/bin/env python3
"""Look for mistakes in the checks.json files, without a GNS3 server.

    python tools/review_checks.py                              every lab with checks
    python tools/review_checks.py ccna_nf_interface_shutdown   one lab

It works out the configurations that the lab builder would push, and compares the checks with them:

- The solution, applied to the starting configuration, has to give the finished one.
- Proofs of the fault that read the running configuration have to fit the start, and not the finished lab.
- Checks have to ask for an outcome, and use addresses and patterns that can work.

Only a real server shows whether the network then behaves as the checks say. See docs/LAB_CHECKS.md.
"""

from __future__ import annotations

import argparse
import ipaddress
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from netops_labs.catalog.checks_file import is_shown  # noqa: E402
from netops_labs.catalog.loader import load_catalog  # noqa: E402
from netops_labs.consoles.asa import is_asa, management_path  # noqa: E402
from netops_labs.consoles.cisco import should_push_node  # noqa: E402
from netops_labs.consoles.ios_config import GLOBAL, Config, enter_line, forbids, read_config  # noqa: E402
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs  # noqa: E402
from netops_labs.labs.faults import render_start_and_finish  # noqa: E402

HOST_TYPE = "alpine"
RUNNING_CONFIG = re.compile(r"show run\S*(?: interface (?P<port>\S+))?(?: \| (?P<how>include|section) (?P<what>.+))?$")
PING = re.compile(r"ping (?:-[cW] ?\d+ )*(?P<address>[\d.]+|[\da-fA-F]*:[\da-fA-F:]+)(?: source \S+)?$")
IPV6 = re.compile(r"(?<![\w:])[\da-f]*:[\da-f:]+(?![\w:])", re.IGNORECASE)
PATTERNS_ON_ROUTERS = {r"Success rate is [1-9]", r"Success rate is 0 percent"}
# NX-OS reports packet counts; the loss percentage can have decimal places.
PATTERNS_ON_NXOS = {r"packets transmitted, [1-9]\d* packets received", "packets transmitted, 0 packets received"}
PATTERNS_ON_COMPUTERS = {r"[1-9]\d* packets received", "100% packet loss"}
# Rocky Linux leaves out a word: "4 packets transmitted, 4 received".
PATTERNS_ON_ROCKY = {r"[1-9]\d* received", "100% packet loss"}
# No command shows which method list a line uses, so only the configuration can answer that.
ONLY_IN_THE_CONFIG = re.compile(r"show running-config \| (?:section (?:aaa|line vty)|include \^username admin)$")
# Narrow exception for virt_gre_recursive_routing: the tunnel flaps on the server, so its routing state
# cannot be the outcome. The finished configuration is the outcome: no Tunnel0 route to 100.64.0.6, and
# the tunnel keeps its destination.
GRE_LAB = "virt_gre_recursive_routing"
CONFIG_OUTCOME_FOR_GRE = re.compile(r"show running-config (?:\| include ip route|interface Tunnel0)$")

def apply_commands(config: Config, commands: List[str], wanted: Config) -> List[str]:
    """Change the configuration as the commands would. Return what looks wrong with them.

    wanted is the finished configuration. It can hold a `no` line of its own, such as `no ip http server`.
    """
    problems = []
    configuring = False
    section = GLOBAL
    for raw in commands:
        line = " ".join(raw.split())
        # The ASA stores 'any' as 'any4', and a command typed with either word means the same.
        line = re.sub(r"\bany4\b", "any", line)
        if line == "configure terminal":
            configuring, section = True, GLOBAL
        elif line == "end":
            configuring = False
        elif not configuring:
            if not re.match(r"(?:clear|show|write|copy|ping|archive config)\b", line):
                problems.append(f"`{line}` is typed outside of `configure terminal` ... `end`")
        elif line == "exit":
            section = section.rpartition(" / ")[0]
        elif line.startswith("no ") and line != "no shutdown":
            removed = _remove(config, section, line[3:])
            if line in wanted.get(section, []):
                config.setdefault(section, []).append(line)
            elif not removed:
                problems.append(f"`{line}` removes something that is not there")
        else:
            if configuring and section == GLOBAL and line.startswith("username "):
                # A new username line replaces the earlier one for the same name, as IOS does.
                name = line.split()[1]
                config[GLOBAL] = [other for other in config.get(GLOBAL, []) if other.split()[:2] != ["username", name]]
            if section.startswith("object network ") and line.split(" ")[0] in ("host", "subnet", "range"):
                # An ASA object holds one address: a new host, subnet or range line replaces the old one.
                lines = config.get(section, [])
                for other in [o for o in lines if o.split(" ")[0] in ("host", "subnet", "range")]:
                    lines.remove(other)
            section = enter_line(config, section, line)
    if configuring:
        problems.append("the last command has to be `end`")
    return problems


def _remove(config: Config, section: str, line: str) -> bool:
    """Remove a line, also if only its beginning is given, or a whole section."""
    sections = [name for name in config if name and (name == line or name.startswith(f"{line} / "))]
    for name in sections:
        del config[name]
    lines = config.get(section, [])
    matching = [line] if line in lines else [other for other in lines if other.startswith(f"{line} ")]
    for other in matching:
        lines.remove(other)
    return bool(sections or matching)


def _without_secret_value(line: str) -> str:
    """A secret is typed by the learner: the value is never compared."""
    return re.sub(r"( secret )\S.*$", r"\1*", line)


def differences(actual: Config, wanted: Config, start: Config) -> List[str]:
    """Compare the solved lab with the finished one."""
    found = []
    for section in sorted(actual.keys() | wanted.keys()):
        where = f" under `{section}`" if section else ""
        have, want = actual.get(section, []), wanted.get(section, [])
        have_free = [_without_secret_value(line) for line in have]
        want_free = [_without_secret_value(line) for line in want]
        found += [f"`{line}` is missing{where}" for line in want
                  if _without_secret_value(line) not in have_free]
        # Taking back a `no` can give what IOS does anyway, which the finished configuration needn't mention.
        defaults = [line for line in have if any(forbids(other, line) for other in start.get(section, []))]
        found += [f"`{line}` is left over{where}" for line in have
                  if _without_secret_value(line) not in want_free + [_without_secret_value(d) for d in defaults]]
        # IOS does not print a section with no lines in it, so an empty one counts as absent.
        if section and bool(actual.get(section)) != bool(wanted.get(section)):
            found.append(f"the section `{section}` is {'left over' if actual.get(section) else 'missing'}")
        # The order decides what an access list or a policy does.
        if sorted(have) == sorted(want) and have != want and re.match(r"(?:ip|ipv6|arp) access-list", section):
            found.append(f"the lines{where} are in another order")
    return found


def show_running_config(config: Config, command: str) -> str | None:
    """Answer a simple `show running-config` from the rendered config, or None if not modelled."""
    asked = RUNNING_CONFIG.match(command)
    if not asked:
        return None
    blocks = [[line] for line in config[GLOBAL]]
    blocks += [[name, *(f" {line}" for line in lines)] for name, lines in config.items() if name]
    if asked["port"]:
        blocks = [block for block in blocks if block[0].lower() == f"interface {asked['port']}".lower()]
    if asked["how"] == "section":
        blocks = [block for block in blocks if re.search(asked["what"], block[0])]
    lines = [line for block in blocks for line in block]
    if asked["how"] == "include":
        lines = [line for line in lines if re.search(asked["what"], line)]
    return IPV6.sub(lambda match: _ipv6(match.group()).upper() or match.group(), "\n".join(lines))


def review_lab(catalog: Dict[str, Any], environment: Any, lab_id: str) -> Tuple[List[str], List[str]]:
    """Return the mistakes, and what could not be judged without a server."""
    lab = catalog["scenarios"][lab_id]
    checks = lab["automatic_checks"]
    topology = catalog["topologies"][lab["topology"]]
    nodes = topology["nodes"]
    start_texts, finished_texts = render_start_and_finish(environment, topology, lab, HOST_TYPE)
    routers = {name for name, node in nodes.items() if should_push_node(node)}
    nxos = {name for name in routers if nodes[name].get("device_os") == "nxos"}
    rocky = {name for name, node in nodes.items() if node["template"] == "rocky9"}
    # An ASAv is not pushed to, but its configuration can be compared like a router's.
    firewalls = {name for name, node in nodes.items() if is_asa(node)}
    routers |= firewalls
    start = {name: read_config(start_texts[name]) for name in routers}
    finished = {name: read_config(finished_texts[name]) for name in routers}
    mistakes: List[str] = []
    open_points: List[str] = []

    judged = 0
    for number, proof in enumerate(checks["fault"], start=1):
        name = proof["device"]
        shown = show_running_config(start[name], proof["command"]) if name in routers else None
        if shown is None:
            continue
        judged += 1
        if not is_shown(proof, shown):
            mistakes.append(f"fault {number}: {name} does not show this at the start")
        if is_shown(proof, show_running_config(finished[name], proof["command"]) or ""):
            mistakes.append(f"fault {number}: {name} still shows this in the finished lab")
    if not judged:
        open_points.append("whether the fault shows as described")

    solved = {name: read_config(start_texts[name]) for name in routers}
    for number, part in enumerate(checks["solution"], start=1):
        if part["device"] in routers:
            problems = apply_commands(solved[part["device"]], part["commands"], finished[part["device"]])
            mistakes += [f"solution {number}: {problem}" for problem in problems]
        else:
            open_points.append(f"what the solution does on {part['device']}")
    for name in sorted(routers):
        mistakes += [
            f"after the solution, {name} differs from the finished lab: {difference}"
            for difference in differences(solved[name], finished[name], start[name])
        ]
    # A computer's part of the solution is not modelled, but its fault still needs one.
    solved_devices = {part["device"] for part in checks["solution"]}
    for name in sorted(finished_texts.keys() - routers):
        if start_texts[name] != finished_texts[name] and name not in solved_devices:
            mistakes.append(f"{name} differs between the start and the finished lab, but no solution is typed on it")

    for name in sorted(firewalls & {part["device"] for part in checks["solution"]}):
        if not management_path(name, topology):
            mistakes.append(f"no router next to {name} can reach its command line to type the solution")
    for number, check in enumerate(checks["checks"], start=1):
        if check["device"] in firewalls:
            mistakes.append(f"check {number}: Check My Work can't ask an ASAv. Ask a router or a computer")

    addresses = known_addresses([*start_texts.values(), *finished_texts.values()])
    for number, check in enumerate(checks["checks"], start=1):
        mistakes += [f"check {number}: {problem}" for problem in review_check(check, routers, rocky, addresses, nxos=nxos, lab_id=lab_id)]
    if not any(check["passes_at_start"] for check in checks["checks"]):
        mistakes.append("no check has passes_at_start, so a lab that is completely broken would look right")
    return mistakes, open_points


def known_addresses(texts: List[str]) -> Set[str]:
    text = "\n".join(texts)
    addresses = set(re.findall(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", text))
    addresses |= {_ipv6(candidate) for candidate in IPV6.findall(text)} - {""}
    return addresses


def _ipv6(text: str) -> str:
    """Return the address in its short form, or nothing: a time or a route target looks similar."""
    try:
        return str(ipaddress.IPv6Address(text))
    except ValueError:
        return ""


def review_check(check: Dict[str, Any], routers: Set[str], rocky: Set[str], addresses: Set[str],
                 *, nxos: Set[str] | frozenset[str] = frozenset(), lab_id: str = "") -> List[str]:
    problems = []
    gre_outcome = lab_id == GRE_LAB and bool(CONFIG_OUTCOME_FOR_GRE.match(check["command"]))
    if "show run" in check["command"] and not (ONLY_IN_THE_CONFIG.match(check["command"]) or gre_outcome):
        problems.append("it reads the configuration. Ask for the outcome, such as a ping or a route")
    ping = PING.match(check["command"])
    if not ping:
        if check["command"].startswith("ping"):
            problems.append("write the ping as `ping -c 4 <address>` on a computer and `ping <address>` on a router")
        return problems
    is_router = check["device"] in routers
    is_nxos = check["device"] in nxos
    if (_ipv6(ping["address"]) or ping["address"]) not in addresses:
        problems.append(f"no device in this lab has or uses the address {ping['address']}")
    if is_nxos:
        if "-c" in check["command"]:
            problems.append("an NX-OS switch doesn't use `-c`. Write `ping <address>`")
        elif check["command"].startswith("ping -W"):
            problems.append("an NX-OS switch doesn't use `-W`. Write `ping <address>`")
    elif is_router == ("-c" in check["command"]):
        problems.append("a computer needs `-c 4`, or the ping never ends. A router doesn't know that option")
    allowed = PATTERNS_ON_COMPUTERS
    if is_nxos:
        allowed = PATTERNS_ON_NXOS
    elif is_router:
        allowed = PATTERNS_ON_ROUTERS
    elif check["device"] in rocky:
        allowed = PATTERNS_ON_ROCKY
    if "lacks" in check or check.get("shows") not in allowed:
        problems.append(f"use one of these patterns for this ping: {' or '.join(sorted(allowed))}")
    return problems


def main(arguments: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Look for mistakes in checks.json files, without a GNS3 server.")
    parser.add_argument("labs", nargs="*", help="Lab IDs. Default: every lab with checks.")
    options = parser.parse_args(arguments)
    catalog = load_catalog(None)
    checked = [lab_id for lab_id, lab in catalog["scenarios"].items() if "automatic_checks" in lab]
    unknown = sorted(set(options.labs) - set(checked))
    if unknown:
        parser.error(f"no such lab with checks: {', '.join(unknown)}")
    environment = create_template_environment(resolve_template_dirs(argparse.Namespace(template_dir=None), catalog))
    failed = False
    for lab_id in options.labs or checked:
        mistakes, open_points = review_lab(catalog, environment, lab_id)
        failed = failed or bool(mistakes)
        print(f"{lab_id}: {'MISTAKES' if mistakes else 'looks right'}")
        print("".join(f"  - {mistake}\n" for mistake in mistakes), end="")
        print("".join(f"  only a server shows {point}\n" for point in open_points), end="")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
