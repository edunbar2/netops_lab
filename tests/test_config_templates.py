"""Render every lab's configs and check them for commands a device would not run."""

import re
import unittest

from netops_labs.catalog.loader import load_catalog
from netops_labs.labs.config_rendering import create_template_environment, render_configs
from netops_labs.labs.faults import apply_data_patches, apply_text_patches
from netops_labs.paths import APP_DIR


class RenderedConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(APP_DIR / "catalogs" / "ccnp_encor_lab_catalog.json"))
        environment = create_template_environment([APP_DIR / "config_templates"])
        cls.labs = {}
        for scenario_id, scenario in cls.catalog["scenarios"].items():
            topology = cls.catalog["topologies"][scenario["topology"]]
            starting = render_configs(environment, apply_data_patches(topology, scenario), "alpine")
            finished = apply_data_patches(topology, scenario, "solution_data_patches")
            cls.labs[scenario_id] = (
                apply_text_patches(starting, scenario),
                render_configs(environment, finished, "alpine"),
            )

    def test_no_command_is_hidden_in_a_comment(self):
        for scenario_id, lab in self.labs.items():
            for configs in lab:
                for device, config in configs.items():
                    self.assertIsNone(re.search(r"^!\S", config, re.MULTILINE), f"{scenario_id} {device}")

    def test_cef_is_on_for_iol3_only_and_off_in_the_vti_lab(self):
        for scenario_id, scenario in self.catalog["scenarios"].items():
            nodes = self.catalog["topologies"][scenario["topology"]]["nodes"]
            for configs in self.labs[scenario_id]:
                for device, config in configs.items():
                    wanted = nodes[device]["template"] == "iol3" and scenario_id != "senk_site2site_ipsec_ikev2_vti"
                    self.assertEqual("\nip cef\n" in config, wanted, f"{scenario_id} {device}")

    def test_cef_is_on_before_the_interfaces(self):
        config = self.labs["virt_vrf_interface_wrong"][0]["VRF_RTR"]
        self.assertLess(config.index("\nip cef\n"), config.index("\ninterface "))

    def test_domain_name_is_missing_only_where_that_is_the_fault(self):
        for scenario_id, (starting, finished) in self.labs.items():
            for device, config in starting.items():
                if "\nservice timestamps log" not in config:
                    continue
                missing = scenario_id.startswith("ccna_svc_ssh_domain_name_missing") and device == "EDGE"
                self.assertEqual("ip domain name" in config, not missing, f"{scenario_id} {device}")
                self.assertIn("ip domain name", finished[device])


if __name__ == "__main__":
    unittest.main()
