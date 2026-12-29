"""Check that labs name only ports that their devices have."""

import json
import re
import unittest

from netops_labs.catalog.loader import load_catalog
from netops_labs.gns3.interfaces import topology_link_rows
from netops_labs.paths import APP_DIR

PORT = re.compile(
    r"\b((?:Fast|TenGigabit|Gigabit)?Ethernet|Gigabit[A-Z][a-z]+|Gig|Gi|Fa|Te|Et|Eth)\s?(\d+(?:/\d+)*)(?:\.\d+)?\b(?!/)"
)  # "Et0/" is a filter for several ports.
SLOT_AND_PORT = r"\d+/[0-3]"
# The spellings each image accepts for its Ethernet ports.
PORTS_BY_TEMPLATE = {
    "iol2": rf"(?:Ethernet|Et){SLOT_AND_PORT}",
    "iol2_64": rf"(?:Ethernet|Et){SLOT_AND_PORT}",
    "iol3": rf"(?:Ethernet|Et){SLOT_AND_PORT}",
    "iosv": r"(?:GigabitEthernet|Gi)0/\d+",
    "iosvl2": rf"(?:GigabitEthernet|Gi){SLOT_AND_PORT}",
    "csr1000v": r"(?:GigabitEthernet|Gi)[1-9]\d*",
    "cat8000v": r"(?:GigabitEthernet|Gi)[1-9]\d*",
    "asav": r"(?:GigabitEthernet|Gi)0/\d+",
    "nxosv9000": r"(?:Ethernet|Eth)1/[1-9]\d*",
}
# The fault is a pattern for a port that is not there.
MISSING_PORT_IS_THE_FAULT = {"auto_eem_interface_event_iosv"}


def port_names(value):
    """Yield every port name in a string, or in the strings of nested data."""
    if isinstance(value, str):
        for match in PORT.finditer(value):
            name, number = match.group(1), match.group(2)
            # IOS itself writes "Eth 0/0", with the space, in its CDP tables.
            if name == "Eth" and match.group(0).startswith("Eth "):
                name = "Et"
            yield name + number
    elif isinstance(value, dict):
        for item in value.values():
            yield from port_names(item)
    elif isinstance(value, list):
        for item in value:
            yield from port_names(item)


class PortNameTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(APP_DIR / "catalogs"))

    def assert_ports_exist(self, value, templates, where):
        allowed = "|".join(PORTS_BY_TEMPLATE[key] for key in sorted(templates) if key in PORTS_BY_TEMPLATE)
        if allowed:
            wrong = sorted({name for name in port_names(value) if not re.fullmatch(allowed, name)})
            self.assertEqual(wrong, [], where)

    def test_topology_configs(self):
        for topology_id, topology in self.catalog["topologies"].items():
            for name, node in topology["nodes"].items():
                self.assert_ports_exist(node.get("vars"), {node["template"]}, f"{topology_id} {name}")

    def test_scenario_patches(self):
        for scenario_id, scenario in self.catalog["scenarios"].items():
            nodes = self.catalog["topologies"][scenario["topology"]]["nodes"]
            if scenario_id in MISSING_PORT_IS_THE_FAULT:
                continue
            for field in ("data_patches", "solution_data_patches", "config_patches"):
                for patch in scenario.get(field, []):
                    template = nodes[patch["device"]]["template"]
                    self.assert_ports_exist(patch, {template}, f"{scenario_id} {field}")

    def test_instructions_and_answers(self):
        for scenario_id, scenario in self.catalog["scenarios"].items():
            nodes = self.catalog["topologies"][scenario["topology"]]["nodes"].values()
            texts = {key: value for key, value in scenario.items() if not key.endswith("patches")}
            self.assert_ports_exist(texts, {node["template"] for node in nodes}, scenario_id)

    def test_faults_and_steps_match_their_device(self):
        for scenario_id, scenario in self.catalog["scenarios"].items():
            nodes = self.catalog["topologies"][scenario["topology"]]["nodes"]
            if scenario_id in MISSING_PORT_IS_THE_FAULT:
                continue
            for fault in scenario.get("faults", []):
                # A fault can compare its device with the other end of the link.
                named = {name for name in nodes if re.search(rf"\b{name}\b", fault["fault"] + fault["fix"])}
                templates = {nodes[name]["template"] for name in named | {fault["device"]} if name in nodes}
                self.assert_ports_exist(fault, templates, scenario_id)
            for step in scenario.get("walkthrough_steps", []):
                templates = {nodes[name]["template"] for name in step.get("devices", []) if name in nodes}
                self.assert_ports_exist(step, templates, f"{scenario_id}: {step['title']}")

    def test_hsrp_and_port_channel_labs_do_not_use_iol2(self):
        """The IOL2 image loses HSRP hellos and leaks VLANs out of port-channels."""
        for scenario_id, scenario in self.catalog["scenarios"].items():
            nodes = self.catalog["topologies"][scenario["topology"]]["nodes"]
            for name, node in nodes.items():
                if node["template"] != "iol2":
                    continue
                patches = [
                    patch
                    for field in ("data_patches", "solution_data_patches", "config_patches")
                    for patch in scenario.get(field, [])
                    if patch["device"] == name
                ]
                config = json.dumps([node.get("vars"), patches])
                self.assertNotRegex(config, r"channel-group|standby \d|\"vip\"", f"{scenario_id} {name}")

    def test_link_labels(self):
        for topology_id, topology in self.catalog["topologies"].items():
            templates = {node["template"] for node in topology["nodes"].values()}
            self.assert_ports_exist([link.get("label") for link in topology["links"]], templates, topology_id)

    def test_cables_are_in_the_ports_that_their_labels_name(self):
        def short(name):
            return re.sub(r"^(?:GigabitEthernet|Gi)", "Gi", name)

        for topology_id, topology in self.catalog["topologies"].items():
            for row in topology_link_rows(self.catalog, topology, "alpine"):
                for side, text in zip("ab", row["label"].split("<->")):
                    # Hosts have a single port, which the labels leave out.
                    for name in port_names(text):
                        self.assertEqual(short(row[f"{side}_interface"]), short(name), f"{topology_id}: {row['label']}")


if __name__ == "__main__":
    unittest.main()
