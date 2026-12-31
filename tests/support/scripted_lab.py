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
    def __init__(self, name: str, lab: ScriptedLab, is_computer: bool):
        super().__init__(name, lab)
        self.is_computer = is_computer

    @property
    def prompt(self) -> str:
        return "/ # " if self.is_computer else f"{self.name}#"

    def run(self, command: str) -> List[str]:
        self.lab.typed(self.name, command)
        if (self.name, command) in self.lab.answers:
            log_message = "*Dec 27 18:22:07.685: %LINK-3-UPDOWN: Interface Ethernet0/3, changed state to up"
            return [log_message, *self.lab.answers[self.name, command][self.lab.solved]]
        if command.startswith("ping"):
            return EVERYBODY if self.is_computer else ["!!!!!", "Success rate is 100 percent (5/5)"]
        if command.startswith("show"):
            # The lab builder reads the running config back after pushing one, like on a real device.
            if not self.is_computer and command.strip() == "show running-config":
                return ["Building configuration...", "", f"hostname {self.name}", "end"]
            return ["         ^", "% Invalid input detected at '^' marker."]
        return []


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
