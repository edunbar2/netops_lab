"""Pretend devices for the lab `ccna_na_access_vlan_wrong`, to try the site without GNS3.

They know the commands of that lab and share the state that matters: the VLAN of the user's
port on SW1. The lab builder configures them over telnet, just like real devices.
The output is made up to look like the real thing, so it proves nothing about real devices.
"""

from __future__ import annotations

import re
import shlex
import socketserver
import threading
import time
from typing import Callable, Dict, List

from netops_labs.web.telnet_stream import TelnetDecoder

HOST = "127.0.0.1"
ADDRESSES = {"USER_PC": "192.168.10.100", "MGMT_PC": "192.168.99.100"}
GATEWAYS = {"192.168.10.1": 10, "192.168.20.1": 20, "192.168.99.1": 99}
SWITCH_PORTS = {"Ethernet0/0": "trunk to R1", "Ethernet0/1": "USER_PC", "Ethernet0/2": "MGMT_PC"}


class SimulatedLab:
    def __init__(self) -> None:
        self.vlans: Dict[str, int] = {}

    def can_reach(self, device: str, address: str) -> bool:
        port = next(port for port, name in SWITCH_PORTS.items() if name == device)
        home = GATEWAYS[ADDRESSES[device].rsplit(".", 1)[0] + ".1"]
        # The router connects all VLANs, so a PC reaches everything once it reaches its own gateway.
        return self.vlans.get(port, 1) == home and address in GATEWAYS


class Device:
    keep_command_indentation = False

    def __init__(self, name: str, lab: SimulatedLab):
        self.name = name
        self.lab = lab

    @property
    def prompt(self) -> str:
        raise NotImplementedError

    def run(self, command: str) -> List[str]:
        raise NotImplementedError


class Computer(Device):
    @property
    def prompt(self) -> str:
        return "/ # "

    def run(self, command: str) -> List[str]:
        address = ADDRESSES[self.name]
        network = address.rsplit(".", 1)[0]
        ping = re.match(r"ping (?:-[cW] ?\d+ )*([\d.]+)$", command)
        if ping:
            return self._ping(ping.group(1))
        if command.startswith("ip addr show") or command in ("ip a", "ip addr"):
            return [
                "2: eth0: <BROADCAST,MULTICAST,UP,LOWER_UP> mtu 1500 qdisc fq_codel state UP",
                f"    inet {address}/24 scope global eth0",
            ]
        if command in ("ip route", "ip r"):
            return [
                f"default via {network}.1 dev eth0",
                f"{network}.0/24 dev eth0 scope link  src {address}",
            ]
        if command.startswith("echo ") and ">" not in command:
            return [" ".join(shlex.split(command)[1:])]
        if not command or command.split()[0] in ("ip", "echo", "sync", "#"):
            return []
        return [f"/bin/sh: {command.split()[0]}: not found"]

    def _ping(self, address: str) -> List[str]:
        answers = self.lab.can_reach(self.name, address)
        time.sleep(0.5)
        lines = [f"PING {address} ({address}): 56 data bytes"]
        if answers:
            lines += [f"64 bytes from {address}: seq={number} ttl=255 time=1.{number}00 ms" for number in range(4)]
        received, lost = (4, 0) if answers else (0, 100)
        return [
            *lines,
            "",
            f"--- {address} ping statistics ---",
            f"4 packets transmitted, {received} packets received, {lost}% packet loss",
        ]


# Lines that stay in an interface section even when typed without indentation, as a person does at
# a console. Everything else unindented in configuration mode is a global command or a new section.
INTERFACE_COMMANDS = (
    "bandwidth ", "channel-group ", "delay ", "description ", "duplex ", "encapsulation ",
    "ip access-group ", "ip address ", "ip flow ", "ip helper-address ", "ip mtu ", "ip nat ",
    "ip ospf ", "ip policy ", "ip summary-address ", "ip verify ", "ip vrf forwarding ",
    "ipv6 address ", "ipv6 ospf ", "ipv6 traffic-filter ", "mtu ", "negotiation ", "no shutdown",
    "shutdown", "spanning-tree ", "speed ", "standby ", "switchport ", "no switchport",
    "tunnel ", "vrf forwarding ",
)


class CiscoDevice(Device):
    # A config pushed over a console keeps the indentation of its lines, like real IOS.
    keep_command_indentation = True

    def __init__(self, name: str, lab: SimulatedLab):
        super().__init__(name, lab)
        self.mode = ""
        self.interface = ""
        self.enabled = True
        # The running configuration: what was typed, by interface.
        self.config: Dict[str, List[str]] = {"": []}

    @property
    def prompt(self) -> str:
        return f"{self.name}{self.mode}{'#' if self.enabled else '>'}"

    def run(self, command: str) -> List[str]:
        indented = bool(command[:1].isspace())
        command = command.strip()
        words = command.lower().split()
        if not words or words[0].startswith("!"):
            return []
        if words[0] in ("enable", "disable"):
            self.enabled = words[0] == "enable"
            return []
        if not self.enabled and (words[0].startswith("conf") or re.match(r"sh\w* run", command)):
            return ["                ^", "% Invalid input detected at '^' marker.", ""]
        if words[0].startswith("conf"):
            self.mode = "(config)"
            return ["Enter configuration commands, one per line.  End with CNTL/Z."]
        if words[0] == "end":
            self.mode, self.interface = "", ""
            return ["%SYS-5-CONFIG_I: Configured from console by console"]
        if words[0] == "exit":
            self.mode = "(config)" if self.mode in ("(config-if)", "(config-vlan)") else ""
            self.interface = ""
            return []
        if self.mode and words[0] != "do":
            self._configure(words, command, indented)
            return []
        if self.mode:
            command = command.partition(" ")[2]
        return self._show(command.lower())

    def _configure(self, words: List[str], command: str, indented: bool) -> None:
        if words[0].startswith("int") and len(words) > 1:
            port = re.sub(r"^e[a-z]*", "Ethernet", words[1])
            self.mode, self.interface = "(config-if)", port
            self.config.setdefault(port, [])
            return
        if words[0] == "vlan":
            self.mode = "(config-vlan)"
        if self.mode == "(config-vlan)":
            return  # The VLANs are the same for every lab here, and real switches don't show them in the config.
        if self.mode == "(config-if)" and not (indented or command.lower().startswith(INTERFACE_COMMANDS)):
            # An unindented global line closes the open interface, as a config paste relies on.
            self.mode, self.interface = "(config)", ""
        # A line of a pasted config keeps its section; so does a subcommand typed by a person.
        # Real IOS keeps the spelling of what was typed, including the case of names and descriptions.
        self._remember(command)
        if self.name == "SW1" and words[:3] == ["switchport", "access", "vlan"]:
            self.lab.vlans[self.interface] = int(words[3])

    def _remember(self, line: str) -> None:
        lines = self.config[self.interface if self.mode == "(config-if)" else ""]
        # A new value replaces the old one, such as another VLAN for the port.
        kind = line.removeprefix("no ")
        kind = kind.rpartition(" ")[0] if re.match(r"switchport (?:access|voice) vlan \d", kind) else kind
        lines[:] = [other for other in lines if not other.startswith(kind)]
        if not line.startswith("no "):
            lines.append(line)

    def _show(self, command: str) -> List[str]:
        command, _, wanted = command.partition(" | include ")
        rows = self._show_all(command)
        return [row for row in rows if re.search(wanted, row, re.IGNORECASE)] if wanted else rows

    def _show_all(self, command: str) -> List[str]:
        if command.startswith(("terminal", "write", "copy")):
            return ["Building configuration...", "[OK]"] if command.startswith("write") else []
        if re.match(r"sh\w* run\S*$", command):
            rows = ["Building configuration...", "", "Current configuration : 1024 bytes", "!", *self.config[""]]
            for port, lines in self.config.items():
                if port:
                    rows += ["!", f"interface {port[0].upper()}{port[1:]}", *(f" {line}" for line in lines)]
            return [*rows, "!", "end", ""]
        # The site pings a firewall from a router next to it, to see whether it has started.
        if command.startswith("ping "):
            return ["!!!", "Success rate is 100 percent (3/3), round-trip min/avg/max = 1/1/1 ms"]
        if self.name == "SW1" and re.match(r"sh\w* int\w* status$", command):
            rows = ["", "Port      Name               Status       Vlan       Duplex  Speed Type"]
            for port, name in SWITCH_PORTS.items():
                vlan = "trunk" if port == "Ethernet0/0" else str(self.lab.vlans.get(port, 1))
                rows.append(
                    f"{port.replace('Ethernet', 'Et'):<10}{name:<19}{'connected':<13}{vlan:<11}auto   auto unknown"
                )
            for port in ("Et0/3", *(f"Et{slot}/{number}" for slot in range(1, 8) for number in range(4))):
                name, status = ("unused", "disabled") if port == "Et0/3" else ("", "connected")
                rows.append(f"{port:<10}{name:<19}{status:<13}{'1':<11}auto   auto unknown")
            return rows
        if self.name == "SW1" and re.match(r"sh\w* vlan( br\w*)?$", command):
            rows = ["", "VLAN Name                             Status    Ports"]
            rows.append("---- -------------------------------- --------- -------------------------------")
            for vlan, name in {1: "default", 10: "USERS", 20: "VOICE", 99: "MGMT"}.items():
                ports = [
                    port.replace("Ethernet", "Et") for port, used in sorted(self.lab.vlans.items()) if used == vlan
                ]
                rows.append(f"{vlan:<5}{name:<33}{'active':<10}{', '.join(ports + ['Et0/3'] * (vlan == 1))}")
            return rows
        if self.name == "R1" and re.match(r"sh\w* ip int\w* br\w*$", command):
            rows = ["Interface                  IP-Address      OK? Method Status                Protocol"]
            for address, vlan in GATEWAYS.items():
                rows.append(f"{f'Ethernet0/0.{vlan}':<27}{address:<16}YES manual up                    up")
            return rows
        return ["                ^", "% Invalid input detected at '^' marker.", ""]


class _Client(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        self.server.join(self.request)
        decoder = TelnetDecoder()
        try:
            while data := self.request.recv(4096):
                text, _reply = decoder.feed(data)
                self.server.receive(text)
        except OSError:
            pass
        finally:
            self.server.leave(self.request)


class SimulatedConsole(socketserver.ThreadingTCPServer):
    """One serial console. Everyone who connects types into it and sees the same text, as in GNS3."""

    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, device: Device):
        super().__init__((HOST, 0), _Client)
        self.device = device
        self._line = ""
        self._last = b""
        self._clients: List = []
        self._lock = threading.RLock()
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    @property
    def port(self) -> int:
        return self.server_address[1]

    def join(self, client) -> None:
        with self._lock:
            self._clients.append(client)
            # What GNS3 sends first: WILL ECHO, WILL SUPPRESS GO AHEAD, WILL and DO BINARY.
            client.sendall(b"\xff\xfb\x01\xff\xfb\x03\xff\xfb\x00\xff\xfd\x00")

    def leave(self, client) -> None:
        with self._lock:
            self._clients.remove(client)

    def _show(self, text: str) -> None:
        for client in list(self._clients):
            try:
                client.sendall(text.encode("utf-8"))
            except OSError:
                pass

    def receive(self, data: bytes) -> None:
        with self._lock:
            for byte in data:
                character = bytes([byte])
                if character == b"\n" and self._last == b"\r":
                    pass
                elif character in b"\r\n":
                    self._enter()
                elif character in b"\x7f\x08":
                    if self._line:
                        self._line = self._line[:-1]
                        self._show("\b \b")
                elif character == b"\x03":
                    self._line = ""
                    self._show(f"^C\r\n{self.device.prompt}")
                elif character == b"\x15":
                    self._show("\b" * len(self._line) + " " * len(self._line) + "\b" * len(self._line))
                    self._line = ""
                elif character == b"\x12":
                    self._show(f"\r\n{self.device.prompt}{self._line}")
                elif byte >= 32:
                    self._line += character.decode("latin-1")
                    self._show(character.decode("latin-1"))
                self._last = character

    def _enter(self) -> None:
        self._show("\r\n")
        command = self._line if self.device.keep_command_indentation else self._line.strip()
        output = self.device.run(command)
        self._line = ""
        self._show("".join(f"{line}\r\n" for line in output) + self.device.prompt)


def simulated_consoles() -> Callable[[str, str], SimulatedConsole]:
    """Return a function that opens the console of a device, with separate state for each project."""
    labs: Dict[str, SimulatedLab] = {}

    def open_console(project_id: str, name: str) -> SimulatedConsole:
        lab = labs.setdefault(project_id, SimulatedLab())
        return SimulatedConsole((Computer if name in ADDRESSES else CiscoDevice)(name, lab))

    return open_console
