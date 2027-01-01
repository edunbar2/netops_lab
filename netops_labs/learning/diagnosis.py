"""Find out where a lab is still wrong, after one of its checks has failed.

Everything here compares configurations. It runs only once a check has failed, so a different solution that
works never gets this far. Three configurations of each device play a part:

- what the lab builder makes for the start and for the finished lab. Their difference is what the lab is about.
- what the device showed when the lab was ready, if the site could read it then.
- what it shows now. Compared with the one before, that is what the learner has changed.

The result names an area of a device, such as the VLANs on its ports. It never holds a command that repairs it.
"""

from __future__ import annotations

import re
from collections import deque
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

from netops_labs.consoles.ios_config import read_config

Line = Tuple[str, str]
"""A section of the configuration, and one line in it."""

LAST_HINT = 3


@dataclass(frozen=True)
class Area:
    name: str
    """What to look at, with the device in {device}."""
    commands: Tuple[str, ...]
    """Commands that show it."""
    notice: str
    """What to read in their output, without saying what is wrong."""


ADDRESSES = Area(
    "the addresses on {device}’s ports", ("show ip interface brief",), "Compare each address with its neighbors’."
)
PORT_STATE = Area(
    "the state of {device}’s ports",
    ("show ip interface brief",),
    "A port that works says “up” under Status and under Protocol.",
)
PORT_VLANS = Area(
    "how {device} puts its ports into VLANs",
    ("show vlan brief", "show interfaces status"),
    "Every port to a device should be in that device’s VLAN.",
)
TRUNKS = Area(
    "the trunks on {device}",
    ("show interfaces trunk",),
    "Look at the mode, the native VLAN and the VLANs that are allowed, and compare both ends.",
)
VPC = Area(
    "vPC on {device}", ("show feature", "show vpc brief"), "Compare the feature and peer status on both switches."
)
SUBINTERFACES = Area(
    "how {device} splits a port into VLANs",
    ("show vlans", "show ip interface brief"),
    "Each VLAN needs a subinterface with the right number and address.",
)
BUNDLES = Area(
    "how {device} bundles its links",
    ("show etherchannel summary",),
    "The letters behind each port say how it is doing.",
)
SPANNING_TREE = Area(
    "spanning tree on {device}", ("show spanning-tree",), "Read which switch is the root, and the role of each port."
)
PORT_SECURITY = Area(
    "how {device} protects its ports",
    ("show port-security",),
    "Look for ports with violations, and at what they allow.",
)
STATIC_ROUTES = Area(
    "how {device} finds its way to other networks",
    ("show ip route",),
    "Look for a route to the place that can’t be reached, and at where it points.",
)
OSPF = Area(
    "OSPF on {device}",
    ("show ip ospf neighbor", "show ip ospf interface brief", "show ip protocols"),
    "Check which ports take part, and whether every router that should be a neighbor is one.",
)
EIGRP = Area(
    "EIGRP on {device}",
    ("show ip eigrp neighbors", "show ip protocols"),
    "Check which networks take part, and whether every router that should be a neighbor is one.",
)
BGP = Area(
    "BGP on {device}",
    ("show ip bgp summary", "show ip bgp"),
    "A neighbor that works shows a number under State/PfxRcd.",
)
ROUTE_POLICY = Area(
    "which routes {device} lets through",
    ("show route-map", "show ip prefix-list"),
    "Read the entries from the top. The first one that fits decides.",
)
NAT = Area(
    "how {device} translates addresses",
    ("show ip nat translations", "show ip nat statistics"),
    "Check which ports are inside and outside, and which addresses get translated.",
)
ACCESS_LISTS = Area(
    "the access lists on {device}",
    ("show access-lists", "show ip interface"),
    "Read the entries from the top, and check which traffic each one matches.",
)
DHCP = Area(
    "how {device} hands out addresses",
    ("show ip dhcp binding", "show ip dhcp pool"),
    "Check that the pool fits the network, and that requests can reach it.",
)
VRFS = Area(
    "the VRFs on {device}",
    ("show ip vrf", "show ip route vrf *"),
    "Check which ports and which routes each VRF has.",
)
TUNNELS = Area(
    "the tunnel on {device}",
    ("show interfaces tunnel 0", "show ip interface brief"),
    "Look at where the tunnel starts and ends, and compare it with the other end.",
)
ENCRYPTION = Area(
    "the encryption on {device}",
    ("show crypto ikev2 sa", "show crypto ipsec sa"),
    "Both ends have to agree on everything.",
)
GATEWAYS = Area(
    "how {device} shares its gateway address",
    ("show standby brief", "show vrrp brief"),
    "Check who is active, and whether both routers name the same address.",
)
LOGINS = Area(
    "how {device} lets people log in",
    ("show ip ssh", "show running-config | section line vty"),
    "Check which logins and which ways to connect are allowed.",
)
SERVICES = Area(
    "how {device} reports what it does",
    ("show ntp status", "show logging", "show snmp"),
    "Check which server each service talks to.",
)
QUALITY = Area(
    "how {device} sorts its traffic",
    ("show policy-map interface",),
    "The counters say which class the traffic ends up in.",
)
PROBES = Area(
    "how {device} watches a path", ("show ip sla summary", "show track"), "Check what is tested, and its result."
)
VLANS = Area("the VLANs on {device}", ("show vlan brief",), "Every VLAN that a port uses has to exist.")
MULTICAST = Area(
    "the multicast settings of {device}",
    ("show ip pim rp mapping", "show running-config | include multicast|rp-address"),
    "Multicast routing has to be on, and every router has to use the same RP.",
)
OTHER_PORT = Area(
    "the settings of {device}’s ports",
    ("show running-config | section interface",),
    "Compare the ports with each other, and with what each one is for.",
)
WEB_APIS = Area(
    "how {device} offers its web and API services",
    ("show ip http server status", "show running-config | include http|netconf"),
    "A web server and the API that runs on it both have to be on.",
)
EVENTS = Area(
    "the event manager applets of {device}",
    ("show event manager policy registered",),
    "Each applet needs a trigger, and its actions run in order.",
)
OTHER = Area(
    "the configuration of {device}", ("show running-config",), "Read it part by part, and ask what each is for."
)
COMPUTER = Area(
    "the address and the gateway of {device}",
    ("ip addr", "ip route"),
    "The address and the gateway have to be in the same network.",
)

# The first pattern that fits decides. They are matched against "section | line".
AREAS: Tuple[Tuple[str, Area], ...] = (
    (r"^\| (?:no )?feature vpc$|^vpc domain |^interface [^|]*\| (?:no )?vpc peer-link$", VPC),
    (r"^interface Tunnel\S* \| (?!shutdown|ip ospf|ip nat)", TUNNELS),
    (r"^(?:interface [^|]*)?\| (?:no )?(?:standby|vrrp|glbp) ", GATEWAYS),
    (r"^interface [^|]*\| shutdown$", PORT_STATE),
    (r"^interface [^|]*\| (?:no )?switchport (?:trunk|mode trunk|nonegotiate|mode dynamic)", TRUNKS),
    (r"^interface [^|]*\| (?:no )?switchport port-security", PORT_SECURITY),
    (r"^interface [^|]*\| (?:no )?(?:ip dhcp snooping|ip arp inspection|ip verify)", PORT_SECURITY),
    (r"^interface [^|]*\| (?:no )?switchport", PORT_VLANS),
    (r"^interface [^|]*\| (?:no )?encapsulation dot1q", SUBINTERFACES),
    (r"^interface [^|]*\| (?:no )?(?:channel-|lacp|pagp)|\| port-channel load-balance", BUNDLES),
    (r"^interface [^|]*\| (?:no )?(?:ip vrf|vrf) forwarding|^ip vrf|^vrf definition|\| ip vrf", VRFS),
    (r"^interface [^|]*\| (?:no )?(?:ip|ipv6) (?:ospf|router ospf)|router ospf", OSPF),
    (r"^interface [^|]*\| (?:no )?ip (?:\S+-interval |summary-address )?eigrp|router eigrp", EIGRP),
    (r"router bgp", BGP),
    (r"^route-map|\| (?:no )?(?:ip|ipv6) prefix-list|\| (?:no )?ip as-path|\| (?:no )?ip community-list", ROUTE_POLICY),
    (r"\| (?:no )?ip nat ", NAT),
    (r"\| (?:no )?(?:ip|ipv6) (?:access-group|traffic-filter)|access-list ", ACCESS_LISTS),
    (r"^ip dhcp pool|\| (?:no )?ip (?:dhcp (?:excluded|relay|pool)|helper-address)|\| (?:no )?service dhcp", DHCP),
    (r"\| (?:no )?ip (?:dhcp snooping|arp inspection)|\| (?:no )?errdisable", PORT_SECURITY),
    (r"\| (?:no )?spanning-tree|^spanning-tree", SPANNING_TREE),
    (r"^crypto|\| (?:no )?crypto|tunnel protection", ENCRYPTION),
    (r"^class-map|^policy-map|\| (?:no )?(?:service-policy|mls qos|priority-queue)", QUALITY),
    (r"^ip sla|\| (?:no )?(?:ip sla|track) ", PROBES),
    (
        r"\| (?:no )?(?:ip|ipv6) (?:route |routing|unicast-routing|default-gateway|default-network)|\| no ip routing",
        STATIC_ROUTES,
    ),
    (r"\| (?:no )?ipv6 unicast-routing", STATIC_ROUTES),
    (r"^interface [^|]*\| (?:no )?(?:ip|ipv6) address", ADDRESSES),
    (r"\| (?:no )?(?:restconf|netconf-yang|ip http)|^restconf|^netconf-yang", WEB_APIS),
    (r"^event manager ", EVENTS),
    (r"^line |^aaa|^(?:tacacs|radius) server|\| (?:no )?(?:aaa|username|enable|ip ssh|ip domain[ -]name|login|tacacs|radius)", LOGINS),
    (
        r"\| (?:no )?(?:ntp|logging|snmp-server|lldp|cdp|clock)|^flow|^monitor session|\| (?:no )?monitor session",
        SERVICES,
    ),
    (r"^interface [^|]*\| (?:no )?(?:ip flow|lldp|cdp)", SERVICES),
    (r"^vlan|\| (?:no )?(?:vlan|vtp) ", VLANS),
    (r"^\| (?:no )?ip (?:multicast-routing|pim rp-address)", MULTICAST),
    (r"^interface", OTHER_PORT),
)
_PATTERNS = [(re.compile(pattern, re.IGNORECASE), area) for pattern, area in AREAS]
# Lines that say nothing about how the network works, or that change by themselves.
WITHOUT_EFFECT = re.compile(
    r"(?:no )?(?:description|name|hostname|banner|remark|alias|exec-timeout|logging synchronous|history|length|width"
    r"|ntp clock-period|privilege|location|ip domain[ -]lookup|service timestamps|no shutdown)\b"
    r"|Building configuration|Current configuration|Using \d+ out of|\[OK\]|version ",
    re.IGNORECASE,
)

# IOS writes port names out, whatever was typed.
LONG_PORT_NAMES = {
    "et": "Ethernet",
    "fa": "FastEthernet",
    "gi": "GigabitEthernet",
    "te": "TenGigabitEthernet",
    "lo": "Loopback",
    "po": "Port-channel",
    "tu": "Tunnel",
    "vl": "Vlan",
}
SHORT_PORT_NAME = re.compile(rf"\b(?:{'|'.join(LONG_PORT_NAMES)})(?=\d)", re.IGNORECASE)


@dataclass(frozen=True)
class Finding:
    """An area that is probably the reason why a check failed."""

    device: str
    area: Area
    changed_by_learner: bool
    """It was right when the lab started. Otherwise, it is what the lab is about."""
    tried: bool = False
    """The lab is about this area, and the learner has already changed something in it."""
    only_fault: bool = True
    """Nothing else is left to repair, so the lab's own hints are about this area."""


def area_of(section: str, line: str) -> Area:
    where = f"{section} | {line}" if section else f"| {line}"
    return next((area for pattern, area in _PATTERNS if pattern.search(where)), OTHER)


def read_lines(config_text: str) -> Set[Line]:
    """Read a configuration of a Cisco device, without the lines that make no difference."""
    config = read_config(SHORT_PORT_NAME.sub(lambda name: LONG_PORT_NAMES[name.group().lower()], config_text))
    return {
        (section, line) for section, lines in config.items() for line in lines if not WITHOUT_EFFECT.match(line)
    } | {(section, "") for section in config if section and not section.startswith("interface")}


def read_addresses(text: str) -> Set[Line]:
    """Read the addresses and routes of a computer. Counters and lifetimes are left out."""
    addresses = re.findall(r"^\s*inet6? (\S+)", text, re.MULTILINE)
    routes = re.findall(r"^(?:default|[\da-f.:]+(?:/\d+)?) (?:via|dev) .*$", text, re.MULTILINE)
    return {("", " ".join(each.split())) for each in addresses + routes}


def _has(lines: Set[Line], wanted: Line) -> bool:
    section, line = wanted
    if line.startswith("no "):
        # IOS often leaves out that something is off.
        return not any(where == section and f"{other} ".startswith(f"{line[3:]} ") for where, other in lines)
    return wanted in lines


def find_cause(
    *,
    rendered: Dict[str, Tuple[str, str]],
    before: Dict[str, str],
    now: Dict[str, str],
    computers: Set[str],
    near_first: List[str],
    worked_at_start: bool,
) -> Optional[Finding]:
    """Name the area that most likely makes a check fail, or None if nothing stands out.

    `rendered` holds what the lab builder makes for the start and the finished lab. `before` and `now` hold
    what the devices showed. A device can be missing in both, which makes the answer less certain.
    `near_first` lists the devices, beginning with the one that the failed check asked.
    `worked_at_start` says that the check worked before the learner changed something.
    """
    open_faults: List[Finding] = []
    fault_count = 0
    own_changes: List[Finding] = []
    for device in near_first:
        is_computer = device in computers
        read = read_addresses if is_computer else read_lines
        old = read(before[device]) if device in before else None
        new = read(now[device]) if device in now else None
        start_text, finished_text = rendered.get(device, ("", ""))
        if is_computer:
            # The setup of a computer is a script, which says nothing about what the computer shows later.
            to_repair = {COMPUTER} if start_text != finished_text else set()
            gone, added = set(), set()
        else:
            start, finished = read_lines(start_text), read_lines(finished_text)
            gone, added = start - finished, finished - start
            to_repair = {area_of(*line) for line in gone | added}
        changed = old ^ new if old is not None and new is not None else set()
        changed_areas: Dict[Area, Set[Line]] = {}
        for line in sorted(changed):
            changed_areas.setdefault(COMPUTER if is_computer else area_of(*line), set()).add(line)

        fault_count += len(to_repair)
        places = {area: {line[0] for line in gone | added if area_of(*line) == area} for area in to_repair}
        for area in sorted(to_repair, key=lambda each: each.name):
            tried = any(is_computer or line[0] in places[area] for line in changed_areas.get(area, ()))
            repaired = False
            if new is not None and not is_computer and (tried or old is None):
                repaired = all(_has(new, line) for line in added if area_of(*line) == area) and not any(
                    line in new for line in gone if area_of(*line) == area
                )
            if not repaired:
                open_faults.append(Finding(device, area, changed_by_learner=False, tried=tried))
        for area, lines in changed_areas.items():
            # Steps towards the finished lab are not a mistake.
            towards = {line for line in lines if (line in new and line in added) or (line not in new and line in gone)}
            # Nor is a wrong attempt in the right place. That one is still about the lab's own fault.
            attempts = {line for line in lines if area in to_repair and (is_computer or line[0] in places[area])}
            if lines - towards - attempts:
                own_changes.append(Finding(device, area, changed_by_learner=True))

    if open_faults and (fault_count > len(open_faults) or len(open_faults) > 1):
        open_faults = [Finding(each.device, each.area, False, each.tried, only_fault=False) for each in open_faults]
    order = own_changes + open_faults if worked_at_start else open_faults + own_changes
    return order[0] if order else None


def devices_near_first(links: List[Dict[str, Any]], devices: List[str], first: str) -> List[str]:
    """Order the devices by how far they are from the first one."""
    neighbors: Dict[str, List[str]] = {}
    for link in links:
        neighbors.setdefault(link["a"], []).append(link["b"])
        neighbors.setdefault(link["b"], []).append(link["a"])
    found, waiting = [first], deque([first])
    while waiting:
        for neighbor in neighbors.get(waiting.popleft(), []):
            if neighbor not in found:
                found.append(neighbor)
                waiting.append(neighbor)
    return found + [device for device in devices if device not in found]


def write_hint(
    finding: Optional[Finding], level: int, lab_hints: List[str], failed: str, works: str, everything_read: bool
) -> str:
    """Say where to look. A higher level says more, and no level gives the repair.

    `lab_hints` are the three hints written for the lab. They only fit while its own fault is still there.
    `failed` and `works` are the titles of the first check that fails and of the last one before it that works.
    """
    if finding is None:
        if level > 1 and not everything_read:
            return lab_hints[min(level, LAST_HINT) - 1]
        path = f"Take “{failed}” apart, and test one connection after the other."
        if works:
            path = f"“{works}” works and “{failed}” doesn’t, so look at what lies between the two."
        if everything_read:
            path += " No setting stands out. If you have just changed something, wait a minute and check again."
        return path

    device, area = finding.device, finding.area
    where = f"Look closer at {area.name.format(device=device)}."
    if finding.changed_by_learner:
        where += " Something there has changed since the lab started."
    elif finding.tried:
        where += " You have changed something there, but it isn’t right yet."
    if level <= 1:
        return where
    if not finding.changed_by_learner and finding.only_fault:
        return lab_hints[min(level, LAST_HINT) - 1]
    commands = " or ".join(f"“{command}”" for command in area.commands)
    if level == 2:
        return f"On {device}, run {commands}. {area.notice}"
    if finding.changed_by_learner:
        return (
            f"This part of {device} was right when the lab started, so go through your own changes there. "
            f"If you can’t find it, “Start over” gives you a new {device} and leaves the other devices alone."
        )
    return f"{where} Run {commands}, and compare what you see with the other devices. {area.notice}"
