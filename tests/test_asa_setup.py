import io
import unittest
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

try:
    from pycdlib import PyCdlib
except ImportError:
    PyCdlib = None

from support.simulated_devices import Device, SimulatedConsole, SimulatedLab

from netops_labs.consoles.asa import day0_config, day0_disk, management_path, neighbors_of
from netops_labs.consoles.commands import CommandError, LabConsoles


class Day0Tests(unittest.TestCase):
    def test_the_config_leaves_out_saving(self):
        text = day0_config("hostname ASAV1\n!\nwrite memory\n")

        self.assertEqual(text, "hostname ASAV1\n!\n")

    def test_the_firewall_is_told_not_to_ask_about_error_reporting(self):
        templates = Path(__file__).resolve().parents[1] / "config_templates"
        template = Environment(loader=FileSystemLoader(templates)).get_template("asa_firewall.j2")

        text = day0_config(template.render(hostname="ASAV1"))

        self.assertIn("\nno call-home reporting anonymous\n", text)

    @unittest.skipIf(PyCdlib is None, "needs pycdlib")
    def test_the_disk_holds_the_file_under_the_name_an_asav_looks_for(self):
        disk = PyCdlib()
        disk.open_fp(io.BytesIO(day0_disk("hostname ASAV1\n")))
        self.addCleanup(disk.close)
        found = io.BytesIO()

        disk.get_file_from_iso_fp(found, rr_path="/day0-config")

        self.assertEqual(found.getvalue(), b"hostname ASAV1\n")


class NeighborTests(unittest.TestCase):
    def test_only_routers_on_a_shared_network_are_asked_to_ping(self):
        topology = {
            "nodes": {
                "ASAV1": {"device_os": "asa"},
                "EDGE": {"device_os": "ios"},
                "FAR": {"device_os": "ios"},
                "PC": {"device_os": "linux"},
            }
        }
        configs = {
            "ASAV1": "interface GigabitEthernet0/2\n ip address 10.0.0.1 255.255.255.0\n",
            "EDGE": "interface Ethernet0/0\n ip address 10.0.0.2 255.255.255.0\n",
            "FAR": "interface Ethernet0/0\n ip address 10.9.0.2 255.255.255.0\n",
            "PC": "ip address 10.0.0.3 255.255.255.0\n",
        }

        self.assertEqual(neighbors_of("ASAV1", topology, configs), [("EDGE", ["10.0.0.1"])])


if __name__ == "__main__":
    unittest.main()


class FirewallBehindRouter(Device):
    """A router's console, from which telnet leads to an ASAv."""

    def __init__(self):
        super().__init__("EDGE", SimulatedLab())
        self.at = "router"
        self.typed = []

    @property
    def prompt(self):
        return {
            "router": "EDGE#",
            "user name": "Username: ",
            "password": "Password: ",
            "user": "ASAV1> ",
            "enable password": "Password: ",
            "question": "Would you like to enable anonymous error reporting?\r\n[Y]es, [N]o, [A]sk later: ",
            "enabled": "ASAV1# ",
            "config": "ASAV1(config)# ",
        }[self.at]

    def run(self, command):
        self.typed.append(command)
        if self.at == "router":
            self.at = "user name" if command.startswith("telnet ") else "router"
        elif self.at == "question":
            self.at = "config"
        elif self.at in ("enabled", "config") and command == "exit":
            self.at = "router" if self.at == "enabled" else "enabled"
        elif self.at == "enabled" and command == "configure terminal":
            self.at = "question"
        elif self.at == "config" and command == "end":
            self.at = "enabled"
        elif self.at == "config" and command == "nonsense":
            return ["ERROR: % Invalid input detected at '^' marker."]
        else:
            self.at = {"user name": "password", "password": "user", "user": "enable password"}.get(
                self.at, "enabled" if self.at == "enable password" else self.at
            )
        return []


class CommandLineTests(unittest.TestCase):
    TOPOLOGY = {
        "nodes": {
            "ASAV1": {
                "device_os": "asa",
                "vars": {"interfaces": [{"nameif": "inside", "ip": "10.0.0.2/30"}]},
            },
            "EDGE": {"device_os": "ios", "vars": {"interfaces": [{"ip": "10.0.0.1/30"}]}},
        }
    }

    def setUp(self):
        self.device = FirewallBehindRouter()
        console = SimulatedConsole(self.device)
        self.addCleanup(console.server_close)
        self.addCleanup(console.shutdown)
        nodes = {"EDGE": {"console": console.port, "console_host": "127.0.0.1"}}
        self.consoles = LabConsoles(self.TOPOLOGY, nodes, {}, "http://127.0.0.1", "alpine")

    def test_the_way_in_is_a_router_on_the_inside_network(self):
        self.assertEqual(management_path("ASAV1", self.TOPOLOGY), ("EDGE", "10.0.0.2"))

    def test_commands_reach_the_firewall_and_the_router_gets_its_console_back(self):
        self.consoles.enter("ASAV1", ["configure terminal", "object network INSIDE_NET", "end"])
        self.assertIn("telnet 10.0.0.2", self.device.typed)
        self.assertIn("N", self.device.typed)
        self.assertEqual(self.device.at, "router")

    def test_a_refused_command_is_reported_and_the_session_is_closed(self):
        with self.assertRaisesRegex(CommandError, "ASAV1 rejected `nonsense`"):
            self.consoles.enter("ASAV1", ["configure terminal", "nonsense", "end"])
        self.assertEqual(self.device.at, "router")
