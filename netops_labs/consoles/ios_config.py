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
IPV4 = r"(?:\d{1,3}\.){3}\d{1,3}"
HOSTNAME = re.compile(r"hostname [A-Za-z0-9_.-]+")
ROUTE = re.compile(rf"ip route {IPV4} {IPV4} {IPV4}(?: \d+)?$")
ROUTER = re.compile(r"router (ospf|eigrp|bgp)(?: |$)")
ROUTER_ID = re.compile(rf"router-id {IPV4}$")
# IOS prints these by itself while a command runs, and they can land anywhere on the console:
# "*Dec 31 14:15:22.317: %PKI-2-NON_AUTHORITATIVE_CLOCK: ..." or "%SYS-5-CONFIG_I: ...".
LOG_MESSAGE = re.compile(
    r"^(?:\*?[A-Z][a-z]{2} +\d{1,2} \d{2}:\d{2}:\d{2}(?:\.\d+)?: )?%[A-Z0-9_]+(?:-[A-Z0-9_]+)*-[0-7]-[A-Z0-9_]+:"
)
NETWORKS = {
    "ospf": re.compile(rf"network {IPV4} {IPV4} area \d+$"),
    "eigrp": re.compile("network " + IPV4 + r"(?: 0(?:\.\d{1,3}){3})?$"),
    "bgp": re.compile(rf"network {IPV4}(?: mask {IPV4})?$"),
}
BGP_NETWORK = re.compile(rf"network ({IPV4})(?: mask ({IPV4}))?$")
EIGRP_NETWORK = re.compile(rf"network ({IPV4})(?: (0(?:\.\d{{1,3}}){{3}}))?$")


def without_log_messages(text: str) -> str:
    """Drop the log messages IOS prints by itself, which can appear between config lines."""
    return "\n".join(line for line in text.splitlines() if not LOG_MESSAGE.match(line))


def _classful_defaults(address: str) -> Tuple[str, str]:
    """Return the classful mask and wildcard of an address, or empty strings when it has none."""
    first = int(address.split(".", 1)[0])
    if 1 <= first <= 126:
        return "255.0.0.0", "0.255.255.255"
    if 128 <= first <= 191:
        return "255.255.0.0", "0.0.255.255"
    if 192 <= first <= 223:
        return "255.255.255.0", "0.0.0.255"
    return "", ""


def _normalize_network(router: str, line: str) -> str:
    """Write a network line as IOS shows it: a classful mask or wildcard is left out."""
    if router == "bgp":
        match = BGP_NETWORK.fullmatch(line)
        if match and match[2] and match[2] == _classful_defaults(match[1])[0]:
            return f"network {match[1]}"
    if router == "eigrp":
        match = EIGRP_NETWORK.fullmatch(line)
        if match and match[2] and match[2] == _classful_defaults(match[1])[1]:
            return f"network {match[1]}"
    return line
# Only the header of a named ACL is compared: IOS renders its entries with sequence numbers,
# port names (`eq telnet`) and merged wildcard bits, so an entry line is not compared as text.
NAMED_ACL = re.compile(r"ip access-list (?:standard|extended) ([A-Za-z][A-Za-z0-9_.-]*)$")
TRUNK_ALLOWED = re.compile(r"switchport trunk allowed vlan ((?:\d+(?:-\d+)?)(?:,\d+(?:-\d+)?)*)$")
TRUNK_NATIVE = re.compile(r"switchport trunk native vlan (\d+)$")
CHANNEL_GROUP = re.compile(r"channel-group \d+ mode (?:active|passive|on|desirable|auto)$")
HELPER = re.compile(rf"ip helper-address {IPV4}$")
STANDBY = re.compile(rf"standby \d+ (?:ip {IPV4}|priority \d+|preempt)$")
# 100 is the HSRP default priority, which IOS leaves out of running-config.
STANDBY_DEFAULT = re.compile(r"standby \d+ priority 100$")


def _vlan_set(value: str) -> Optional[frozenset]:
    """Read an IOS vlan list, so `10,20` and `20,10` count as the same list."""
    vlans = set()
    for item in value.split(","):
        low, dash, high = item.partition("-")
        if not low.isdigit():
            return None
        if dash:
            if not high.isdigit() or int(low) > int(high):
                return None
            vlans.update(range(int(low), int(high) + 1))
        else:
            vlans.add(int(low))
    return frozenset(vlans)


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
    words = command.split()
    if not words:
        return False
    if words[0] in ("ip", "ipv6"):
        # A static route printed after an interface section belongs to the global config.
        return words[1:2] != ["route"]
    return words[0] in (
        "description", "vrf", "switchport", "speed", "duplex", "mtu", "standby",
        "shutdown", "encapsulation", "bandwidth", "delay", "channel-group", "spanning-tree", "negotiation",
    )


def missing_settings(sent: str, running: str) -> List[str]:
    """Find reliably visible missing settings in banner-free IOS configs, preserving sent spelling."""
    originals: Dict[Tuple[str, str], str] = {}
    expected = read_config(
        sent, normalize=_normalize_setting, originals=originals, interface_subcommand=_interface_subcommand,
    )
    actual = read_config(without_log_messages(running), normalize=_normalize_setting)
    # Bulk edits are not represented by individual interface sections in the sent text.
    bulk_edit = any(
        section.lower().startswith("interface rang") or line.startswith(("default interface ", "no interface "))
        for section, line in originals
    )
    missing: Dict[str, None] = {}
    for section, lines in expected.items():
        actual_lines = actual.get(section, [])
        shown = set(actual_lines)
        port = PORT.fullmatch(section[len("interface "):]) if section.startswith("interface ") else None
        # An absent section could just be an alias or a platform-dependent rendering.
        compare_port = port and port[1] in PORT_TYPES and section in actual and not bulk_edit
        address_uncertain = any(
            line.lower().removeprefix("no ").removeprefix("default ").startswith(
                ("vrf ", "ip vrf ", "ip unnumbered", "switchport")
            ) for candidate in (lines, shown) for line in candidate
        )
        shown_modes = {other.removeprefix("switchport mode ") for other in shown} & set(MODES)
        router = ROUTER.match(section) if " / " not in section else None
        if router and section in actual:
            shown = {_normalize_network(router[1], other) for other in shown}
        # Only named ACLs are listed under `ip access-list`: IOS rewrites the numbered form
        # as `access-list N ...`, and NAMED_ACL already requires a name that starts with a letter.
        acl = NAMED_ACL.fullmatch(section) if section.startswith("ip access-list ") and " / " not in section else None
        if acl and section not in actual:
            missing[originals[section, section]] = None
            continue
        shown_vlans = {
            vlans
            for other in actual_lines
            if (match := TRUNK_ALLOWED.fullmatch(other)) and (vlans := _vlan_set(match[1]))
        }
        for line in lines:
            compared = _normalize_network(router[1], line) if router and section in actual else line
            if compared in shown:
                continue
            if section == GLOBAL:
                comparable = bool(HOSTNAME.fullmatch(line)) or bool(ROUTE.fullmatch(line))
            elif acl:
                # Only the header (checked above) is compared; entry rendering varies by image.
                comparable = False
            elif router and section in actual:
                comparable = bool(ROUTER_ID.fullmatch(line)) or bool(NETWORKS[router[1]].fullmatch(line))
            elif compare_port:
                trunk = TRUNK_ALLOWED.fullmatch(line)
                if trunk:
                    vlans = _vlan_set(trunk[1])
                    # VLAN 1 alone is the default list, which IOS leaves out of running-config.
                    comparable = bool(vlans) and vlans != frozenset({1}) and vlans not in shown_vlans
                else:
                    native = TRUNK_NATIVE.fullmatch(line)
                    comparable = (
                        line.startswith("description ")
                        or (not address_uncertain and bool(ADDRESS.fullmatch(line)))
                        # IOS may omit the effective default mode; only flag an explicit conflict.
                        or (bool(shown_modes) and line.startswith("switchport mode ")
                            and line.removeprefix("switchport mode ") in MODES)
                        or (bool(native) and native[1] != "1")
                        or bool(CHANNEL_GROUP.fullmatch(line))
                        or bool(HELPER.fullmatch(line))
                        or (bool(STANDBY.fullmatch(line)) and not STANDBY_DEFAULT.fullmatch(line))
                    )
            else:
                comparable = False
            if comparable:
                missing[originals[section, line]] = None
    return list(missing)
