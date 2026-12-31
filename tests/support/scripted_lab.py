"""Pretend devices that follow a lab's checks.json, to try the trial itself without GNS3.

`scripted_consoles` opens them over telnet, like GNS3 does. `ScriptedConsoles` skips telnet, which is quick.

They answer as if the fault is there until the lab's solution has been typed. The answers follow the
format of real devices, but they are made up, so they prove nothing about the lab.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List

from netops_labs.consoles.commands import LabConsoles

from .simulated_devices import Device, SimulatedConsole

NOBODY = ["4 packets transmitted, 0 packets received, 100% packet loss"]
EVERYBODY = ["4 packets transmitted, 4 packets received, 0% packet loss"]
NAT_RULE = "ip nat inside source list 100 pool OFFICE"
VRF_USERS = ["ip vrf USERS", " rd 65000:10", " route-target export 65000:10", " route-target import 65000:10"]
NEIGHBOR = "2.2.2.2           0   FULL/  -        00:00:36    172.16.0.2      Tunnel0"
PORTS = "Ethernet0/0            10.12.12.1      YES manual {}    "

# What a device answers before and after the solution. Pings that are not listed always get replies.
ANSWERS: Dict[str, Dict[tuple, tuple]] = {
    "ccna_nf_interface_shutdown": {
        ("R1", "show ip interface brief"): (
            [PORTS.format("administratively down down")],
            [PORTS.format("up                    up  ")],
        ),
        ("PC1", "ping -c 4 192.168.20.100"): (NOBODY, EVERYBODY),
    },
    "svc_nat_acl_wrong_source": {
        ("EDGE", "show access-lists 100"): (
            ["Extended IP access list 100", "    10 permit ip 10.60.60.0 0.0.0.255 any"],
            ["Extended IP access list 100", "    10 permit ip 10.50.50.0 0.0.0.255 any (4 matches)"],
        ),
        ("INSIDE_PC", "ping -c 4 198.51.100.100"): (NOBODY, EVERYBODY),
    },
    "svc_pat_missing_overload": {
        ("EDGE", "show running-config | include ip nat inside source"): ([NAT_RULE], [f"{NAT_RULE} overload"]),
        ("INSIDE_PC2", "ping -c 4 198.51.100.100"): (NOBODY, EVERYBODY),
    },
    "virt_gre_tunnel_source_wrong": {
        ("BRANCH", "show running-config interface Tunnel0"): (
            ["interface Tunnel0", " tunnel source Ethernet0/1"],
            ["interface Tunnel0", " tunnel source Ethernet0/0"],
        ),
        ("HQ", "show ip ospf neighbor"): ([], ["Neighbor ID     Pri   State", NEIGHBOR]),
        ("HQ_PC", "ping -c 4 10.2.2.101"): (NOBODY, EVERYBODY),
    },
    "virt_vrf_route_leak_missing": {
        ("VRF_RTR", "show running-config | section ip vrf USERS"): (
            VRF_USERS,
            [*VRF_USERS, " route-target import 65000:30"],
        ),
        ("USER_PC", "ping -c 4 10.30.30.101"): (NOBODY, EVERYBODY),
        ("USER_PC", "ping -c 4 10.20.20.101"): (NOBODY, NOBODY),
    },
}


class ScriptedLab:
    def __init__(self, lab_id: str, solution: List[Dict[str, Any]], starts_solved: bool, can_be_solved: bool):
        self.answers = ANSWERS[lab_id]
        self.solution = [(part["device"], command) for part in solution for command in part["commands"]]
        self.last_typed: List[tuple] = []
        self.solved = starts_solved
        self.can_be_solved = can_be_solved

    def typed(self, device: str, command: str) -> None:
        self.last_typed = [*self.last_typed, (device, command)][-len(self.solution) :]
        if self.can_be_solved and self.last_typed == self.solution:
            self.solved = True


class ScriptedDevice(Device):
    keep_command_indentation = True

    def __init__(self, name: str, lab: ScriptedLab, is_computer: bool):
        super().__init__(name, lab)
        self.is_computer = is_computer
        self.in_config = False
        self.section = ""
        self.hostname = f"hostname {name}"
        self.global_lines: List[str] = []
        self.sections: Dict[str, List[str]] = {}

    @property
    def prompt(self) -> str:
        return "/ # " if self.is_computer else f"{self.name}#"

    def run(self, command: str) -> List[str]:
        indented = bool(command and command[0].isspace())
        command = command.strip()
        self.lab.typed(self.name, command)
        if (self.name, command) in self.lab.answers:
            log_message = "*Dec 27 18:22:07.685: %LINK-3-UPDOWN: Interface Ethernet0/3, changed state to up"
            return [log_message, *self.lab.answers[self.name, command][self.lab.solved]]
        if command.startswith("ping "):
            return EVERYBODY if self.is_computer else ["!!!!!", "Success rate is 100 percent (5/5)"]
        if not command or command.startswith("!"):
            return []
        if not self.is_computer:
            if command == "show running-config":
                return self._running_config()
            if command in (
                "terminal length 0", "terminal width 511", "enable", "write memory", "clear ip nat translation *"
            ):
                return []
            if command in ("conf", "conf t", "configure terminal", "end"):
                self.in_config, self.section = command != "end", ""
                return []
            if command == "exit":
                self.in_config, self.section = bool(self.section), ""
                return []
            if self.in_config and not command.startswith("show"):
                # Store the supplied config; this fake does not validate IOS configuration syntax.
                self._remember(command, indented)
                return []
        elif not command.startswith("show"):
            return []  # The pretend computers accept the shell setup sent by the lab builder.
        return ["         ^", "% Invalid input detected at '^' marker."]

    def _remember(self, line: str, indented: bool) -> None:
        if not indented:
            self.section = ""
            if line.startswith(("interface ", "router ", "ip access-list ", "ip vrf ", "vlan ", "line ")):
                self.section = line
                self.sections.setdefault(line, [])
                return
        lines = self.sections[self.section] if self.section else self.global_lines
        if line.startswith("no "):
            target = line[3:]
            lines[:] = [other for other in lines if other != target]
            if not self.section:
                self.sections.pop(target, None)
                if target == self.hostname:
                    self.hostname = f"hostname {self.name}"
        elif not self.section and line.startswith("hostname "):
            self.hostname = line
        else:
            lines.append(line)

    def _running_config(self) -> List[str]:
        rows = ["Building configuration...", "", self.hostname, *self.global_lines]
        for header, lines in self.sections.items():
            rows.extend([header, *(f" {line}" for line in lines)])
        return [*rows, "end"]


def scripted_devices(
    catalog: Dict[str, Any], lab_id: str, starts_solved: bool = False, can_be_solved: bool = True
) -> Dict[str, ScriptedDevice]:
    lab = catalog["scenarios"][lab_id]
    nodes = catalog["topologies"][lab["topology"]]["nodes"]
    script = ScriptedLab(lab_id, lab["automatic_checks"]["solution"], starts_solved, can_be_solved)
    return {name: ScriptedDevice(name, script, node["device_os"] != "ios") for name, node in nodes.items()}


def scripted_consoles(devices: Dict[str, ScriptedDevice]) -> Callable[[str, str], SimulatedConsole]:
    return lambda _project_id, name: SimulatedConsole(devices[name])


class ScriptedConsoles(LabConsoles):
    """The consoles of a lab, without the time that typing and waiting for an answer take."""

    def __init__(self, devices: Dict[str, ScriptedDevice]):
        self.devices = devices

    def _system(self, device: str) -> str:
        return "ios"

    def _type(self, device: str, commands: List[str]) -> str:
        prompt = self.devices[device].prompt
        answers = ["\n".join([f"{prompt}{line}", *self.devices[device].run(line)]) for line in commands]
        return "\n".join([*answers, prompt])
