"""Read a Cisco IOS configuration by section."""

from __future__ import annotations

import re
from typing import Dict, List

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


def read_config(text: str) -> Config:
    """Sort the lines of a rendered configuration by section."""
    config: Config = {GLOBAL: []}
    section = GLOBAL
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if not line or line.startswith("!") or line == "end":
            continue
        indented = raw.startswith(" ")
        if line == "exit":
            section = section.rpartition(" / ")[0] if indented else GLOBAL
            continue
        if not indented and not SECTION.match(line) and line not in ("shutdown", "no shutdown"):
            section = GLOBAL
        section = enter_line(config, section, line)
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
