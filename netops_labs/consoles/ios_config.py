"""Read a Cisco IOS configuration by section."""

from __future__ import annotations

import re
from typing import Callable, Dict, List, Optional, Tuple

GLOBAL = ""
# Commands that open a section. What follows belongs to it.
SECTION = re.compile(
    r"(?:interface|(?:ipv6 )?router|ip vrf(?! forwarding)|vrf definition|line|(?:ip|ipv6|arp) access-list|class-map|policy-map"
    r"|route-map|vlan|ip dhcp pool|crypto (?:ikev2|ipsec|isakmp|map)|flow (?:record|exporter|monitor)|event manager applet"
    r"|control-plane|aaa group server|(?:tacacs|radius) server|ip sla(?! schedule)|key chain|archive|spanning-tree mst configuration|monitor session \d+ type|vpc domain|object(?:-group)? (?:network|service|protocol|icmp-type))(?=\s|$)"
)
# Sections inside a section.
INNER_SECTION = re.compile(r"(?:address-family|class|key \d)")
LEAVE_INNER = re.compile(r"exit-address-family$")
# Of these, a section or device has only one, so a new one replaces the old one. The rest adds up.
ONE_OF_A_KIND = re.compile(
    r"(?:hostname|ip address(?!.* secondary)|description|tunnel (?:source|destination|mode)|router-id|encapsulation"
    r"|switchport (?:mode|access vlan|voice vlan|trunk native vlan|trunk encapsulation|trunk allowed vlan(?! add))"
    r"|ip ospf (?:cost|priority|network|hello-interval|dead-interval)|bandwidth|delay|mtu|ip mtu|speed|duplex|rd"
    r"|channel-group|default-router|standby \d+ (?:ip|priority|preempt)"
    r"|login|transport input|logging trap|ip domain name|snmp-server location|tunnel key)\b"
)

Config = Dict[str, List[str]]


def read_config(
    text: str,
    *,
    normalize: Optional[Callable[[str], str]] = None,
    originals: Optional[Dict[Tuple[str, str], str]] = None,
    interface_subcommand: Optional[Callable[[str], bool]] = None,
) -> Config:
    """Sort the lines of a rendered configuration by section."""
    config: Config = {GLOBAL: []}
    section = GLOBAL
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if normalize:
            line = normalize(line)
        if not line or line.startswith("!") or line == "end":
            continue
        indented = raw.startswith(" ")
        if line == "exit":
            section = section.rpartition(" / ")[0] if indented else GLOBAL
            continue
        in_interface = (
            interface_subcommand and section.startswith("interface ") and interface_subcommand(line)
        )
        if not indented and not in_interface and not SECTION.match(line) and line not in ("shutdown", "no shutdown"):
            section = GLOBAL
        section = enter_line(config, section, line)
        if originals is not None:
            originals[section, line] = raw
    return config


def enter_line(config: Config, section: str, line: str) -> str:
    """Add a line to its section, and return the section that the next line belongs to."""
    if LEAVE_INNER.match(line):
        return section.rpartition(" / ")[0]
    if SECTION.match(line):
        config.setdefault(line, [])
        return line
    outer = section.split(" / ")[0]
    if section != GLOBAL and INNER_SECTION.match(line) and not outer.startswith(("interface", "line")):
        config.setdefault(f"{outer} / {line}", [])
        return f"{outer} / {line}"
    lines = config[section]
    if line == "no shutdown":
        config[section] = [other for other in lines if other != "shutdown"]
        return section
    lines[:] = [other for other in lines if not forbids(other, line)]
    if line.startswith("no "):
        lines[:] = [other for other in lines if not f"{other} ".startswith(f"{line[3:]} ")]
    kind = ONE_OF_A_KIND.match(line)
    if kind:
        lines[:] = [
            other for other in lines if not (match := ONE_OF_A_KIND.match(other)) or match.group() != kind.group()
        ]
    if line not in lines:
        lines.append(line)
    return section


def forbids(line: str, command: str) -> bool:
    """Return whether the line is a `no` that the command takes back."""
    return line.startswith("no ") and f"{command} ".startswith(f"{line[3:]} ")


# Only a few command families have reliably visible representations across the IOS lab images.
PORT_TYPES = (
    "gigabitethernet", "fastethernet", "tengigabitethernet", "ethernet", "port-channel",
    "loopback", "serial", "tunnel", "vlan",
)
PORT = re.compile(r"([a-z-]+)\s*(\d+(?:/\d+)*(?:\.\d+)?)$", re.IGNORECASE)
ADDRESS = re.compile(r"ip address (?:\d{1,3}\.){3}\d{1,3} (?:\d{1,3}\.){3}\d{1,3}(?: secondary)?$")
MODES = ("access", "trunk", "dynamic auto", "dynamic desirable", "dot1q-tunnel")


def _abbreviates(word: str, full: str, minimum: int) -> bool:
    return len(word) >= minimum and full.startswith(word)


def _normalize_setting(line: str) -> str:
    """Expand known IOS abbreviations, leaving free-form values (e.g. descriptions) alone."""
    prefix = ""
    first, _, rest = line.partition(" ")
    if first.lower() in ("no", "default"):
        prefix, line = first.lower() + " ", rest
    cmd, sep, value = line.partition(" ")
    cmd = cmd.lower()
    if _abbreviates(cmd, "interface", 2):
        if port := PORT.fullmatch(value):
            kinds = [kind for kind in PORT_TYPES if kind.startswith(port[1].lower())]
            if len(kinds) == 1:
                value = kinds[0] + port[2]
        return prefix + "interface" + sep + value
    if _abbreviates(cmd, "hostname", 4):
        return prefix + "hostname" + sep + value
    if _abbreviates(cmd, "description", 3):
        return ("no " if prefix == "default " else prefix) + "description" + sep + value
    # A shortened forwarding command must not be mistaken for a top-level `ip vrf`.
    if vrf := re.fullmatch(r"((?:ip )?vrf) (\S+)( .+)", line, re.IGNORECASE):
        if _abbreviates(vrf[2].lower(), "forwarding", 1):
            return prefix + vrf[1].lower() + " forwarding" + vrf[3]
    word, sep, rest = value.lower().partition(" ")
    if cmd == "ip" and _abbreviates(word, "address", 2):
        address = rest.removesuffix(" primary")
        if match := re.fullmatch(r"(.*) (sec\w*)", address):
            if "secondary".startswith(match[2]):
                address = match[1] + " secondary"
        return ("no " if prefix == "default " else prefix) + "ip address" + sep + address
    if _abbreviates(cmd, "switchport", 2):
        if _abbreviates(word, "mode", 2):
            modes = [mode for mode in MODES if mode.startswith(rest)]
            return ("no " if prefix == "default " else prefix) + "switchport mode" + sep + (
                modes[0] if rest and len(modes) == 1 else rest
            )
        return prefix + "switchport" + (" " + value.lower() if value else "")
    return prefix + line


def _interface_subcommand(line: str) -> bool:
    command = line.lower().removeprefix("no ").removeprefix("default ")
    return command.split(" ", 1)[0] in (
        "description", "ip", "ipv6", "vrf", "switchport", "speed", "duplex", "mtu", "standby",
        "shutdown", "encapsulation", "bandwidth", "delay", "channel-group", "spanning-tree", "negotiation",
    )


def missing_settings(sent: str, running: str) -> List[str]:
    """Find reliably visible missing settings in banner-free IOS configs, preserving sent spelling."""
    originals: Dict[Tuple[str, str], str] = {}
    expected = read_config(
        sent, normalize=_normalize_setting, originals=originals, interface_subcommand=_interface_subcommand,
    )
    actual = read_config(running, normalize=_normalize_setting)
    # Bulk edits are not represented by individual interface sections in the sent text.
    bulk_edit = any(
        section.lower().startswith("interface rang") or line.startswith(("default interface ", "no interface "))
        for section, line in originals
    )
    missing: Dict[str, None] = {}
    for section, lines in expected.items():
        shown = set(actual.get(section, []))
        port = PORT.fullmatch(section[len("interface "):]) if section.startswith("interface ") else None
        # An absent section could just be an alias or a platform-dependent rendering.
        compare_port = port and port[1] in PORT_TYPES and section in actual and not bulk_edit
        address_uncertain = any(
            line.lower().removeprefix("no ").removeprefix("default ").startswith(
                ("vrf ", "ip vrf ", "ip unnumbered", "switchport")
            ) for candidate in (lines, shown) for line in candidate
        )
        shown_modes = {other.removeprefix("switchport mode ") for other in shown} & set(MODES)
        for line in lines:
            if line in shown:
                continue
            if section == GLOBAL:
                comparable = bool(re.fullmatch(r"hostname [A-Za-z0-9_.-]+", line))
            elif compare_port:
                comparable = (
                    line.startswith("description ")
                    or (not address_uncertain and bool(ADDRESS.fullmatch(line)))
                    # IOS may omit the effective default mode; only flag an explicit conflict.
                    or (bool(shown_modes) and line.startswith("switchport mode ")
                        and line.removeprefix("switchport mode ") in MODES)
                )
            else:
                comparable = False
            if comparable:
                missing[originals[section, line]] = None
    return list(missing)
