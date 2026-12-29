import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from netops_labs.catalog.loader import load_catalog
from netops_labs.catalog.scenarios import is_build_lab
from netops_labs.gns3 import client
from netops_labs.gns3.interfaces import interface_name_for_topology_endpoint, topology_link_rows
from netops_labs.labs.builder import build_project
from netops_labs.labs.config_rendering import create_template_environment, render_configs
from netops_labs.labs.faults import apply_data_patches
from netops_labs.paths import APP_DIR
from netops_labs.workspace.walkthrough import build_guided_steps_data


def fake_gns3_api(method, base, path, **kwargs):
    if path == "/v2/compute/qemu/images":
        return []
    if path == "/v2/projects":
        return {"project_id": "project-1", "name": "test"}
    if path.endswith("/links"):
        return {"link_id": "link-1"}
    return {"node_id": f"node-{path}", "console": 5000, "console_host": "127.0.0.1"}


class PagerTests(unittest.TestCase):
    def test_linux_machines_learners_type_on_have_no_pager(self):
        # A pager waits for "q", and the next command sent to the console would be typed into it.
        catalog = load_catalog(str(APP_DIR / "catalogs"))
        env = create_template_environment([APP_DIR / "config_templates"])
        for topology, device in (("rhel9_operations_lab", "RHEL9_SRV"), ("ccna_small_ospf", None)):
            nodes = catalog["topologies"][topology]["nodes"]
            device = device or next(name for name, node in nodes.items() if node.get("config_template_by_host_type"))
            script = render_configs(env, catalog["topologies"][topology], "rhel9")[device]
            self.assertIn("export PAGER=cat SYSTEMD_PAGER=cat NMCLI_PAGER=cat", script)
            self.assertIn("/etc/profile.d/netops-no-pager.sh", script)
            self.assertIn('env_keep += "PAGER SYSTEMD_PAGER NMCLI_PAGER"', script)


class BuildLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(APP_DIR / "catalogs"))
        cls.env = create_template_environment([APP_DIR / "config_templates"])
        cls.build_labs = {scenario_id: s for scenario_id, s in cls.catalog["scenarios"].items() if is_build_lab(s)}

    def generate(self, scenario_id, out_dir):
        args = SimpleNamespace(
            server="http://gns3.example:3080",
            host_type="alpine",
            name="lab",
            out=str(out_dir),
            skip_template_port_check=True,
            start=False,
            push_config=False,
            push_endpoints=False,
            verify=False,
        )
        with (
            patch.object(client, "send_gns3_request", side_effect=fake_gns3_api),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            build_project(args, self.catalog, self.env, scenario_id, self.catalog["scenarios"][scenario_id])
        return Path(out_dir) / "lab"

    def test_every_build_lab_generates_an_unfinished_lab_with_its_walkthrough(self):
        self.assertEqual(len(self.build_labs), 25)
        for scenario_id, scenario in self.build_labs.items():
            with self.subTest(scenario=scenario_id), tempfile.TemporaryDirectory() as tmp:
                lab_dir = self.generate(scenario_id, tmp)
                fault_device = scenario["faults"][0]["device"]
                starter = (lab_dir / "starter_configs" / f"{fault_device}.cfg").read_text(encoding="utf-8")
                answer = (lab_dir / "answer_key_configs" / f"{fault_device}.cfg").read_text(encoding="utf-8")
                self.assertNotEqual(starter, answer)

                steps = json.loads((lab_dir / "content" / "guided_steps.json").read_text(encoding="utf-8"))
                self.assertEqual([s["title"] for s in steps], [s["title"] for s in scenario["walkthrough_steps"]])
                step_ids = {step["id"] for step in steps}
                hints = json.loads((lab_dir / "content" / "hints.json").read_text(encoding="utf-8"))
                self.assertTrue(all(hint["step_id"] in step_ids for hint in hints))
                self.assertNotIn(
                    "Users or operators report", (lab_dir / "student_brief.md").read_text(encoding="utf-8")
                )

    def test_the_walkthrough_gives_commands_for_every_device_that_has_to_change(self):
        for scenario_id, scenario in self.build_labs.items():
            topology = self.catalog["topologies"][scenario["topology"]]
            start, finished = (
                render_configs(self.env, apply_data_patches(topology, scenario, field), "alpine")
                for field in ("data_patches", "solution_data_patches")
            )
            typed_on = {
                device
                for step in scenario["walkthrough_steps"]
                for group in step.get("solution", {}).get("command_groups", [])
                for device in group["devices"]
            }
            with self.subTest(scenario=scenario_id):
                self.assertEqual({d for d in finished if start[d] != finished[d]} - typed_on, set())

    def test_rhel9_labs_run_on_a_rocky_server(self):
        rhel9_labs = {scenario_id: s for scenario_id, s in self.build_labs.items() if scenario_id.startswith("rhel9_")}
        self.assertEqual(len(rhel9_labs), 8)
        for scenario_id, scenario in rhel9_labs.items():
            nodes = self.catalog["topologies"][scenario["topology"]]["nodes"]
            self.assertEqual(nodes[scenario["faults"][0]["device"]]["template"], "rocky9", scenario_id)

    def test_plain_text_steps_are_supported(self):
        steps = build_guided_steps_data("x", {"walkthrough_steps": ["Create the VLANs."]})
        self.assertEqual(steps[0]["title"], "Create the VLANs")
        self.assertEqual(steps[0]["instructions"], "Create the VLANs.")

    def test_subinterface_encapsulation_comes_before_the_address(self):
        topology = self.catalog["topologies"]["ccna_router_on_a_stick"]
        config = render_configs(self.env, topology, "alpine")["R1"]
        self.assertLess(config.index("encapsulation dot1Q 10"), config.index("ip address 192.168.10.1"))
        self.assertEqual(config.count("encapsulation dot1Q 10"), 1)

    def test_asav_port_names_skip_the_management_port(self):
        template = self.catalog["templates"]["asav"]
        names = [interface_name_for_topology_endpoint({}, template, idx) for idx in (0, 1, 2)]
        self.assertEqual(names, ["Management0/0", "Gi0/0", "Gi0/1"])

    def test_nxos_port_names_start_at_one(self):
        template = self.catalog["templates"]["nxosv9000"]
        names = [interface_name_for_topology_endpoint({}, template, idx) for idx in (0, 1, 2)]
        self.assertEqual(names, ["mgmt0", "Ethernet1/1", "Ethernet1/2"])

    def test_every_topology_map_renders(self):
        for topology_id, topology in self.catalog["topologies"].items():
            for host_type in ("alpine", "rhel9", "vpcs"):
                with self.subTest(topology=topology_id, host_type=host_type):
                    rows = topology_link_rows(self.catalog, topology, host_type)
                    self.assertEqual(len(rows), len(topology.get("links", [])))


if __name__ == "__main__":
    unittest.main()
