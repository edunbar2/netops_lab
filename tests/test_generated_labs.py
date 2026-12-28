"""Generate labs end to end against a stand-in GNS3 server."""

import json
import unittest
from pathlib import Path

from support.app_runner import load_catalog, run_command

APP_DIR = Path(__file__).resolve().parents[1]
SCENARIO_ID = "l3_ospf_area_mismatch"


class GeneratedLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(APP_DIR)
        cls.topology = cls.catalog["topologies"][cls.catalog["scenarios"][SCENARIO_ID]["topology"]]
        cls.lab = run_command(
            APP_DIR,
            cls.catalog,
            ["--scenario", SCENARIO_ID, "--name", "LAB", "--no-auto-config", "--no-push-endpoints"],
        )

    def test_command_succeeds(self):
        self.assertEqual(self.lab.exit_code, 0, self.lab.printed)

    def test_every_device_and_link_is_created(self):
        paths = [request["path"] for request in self.lab.requests if request["method"] == "POST"]
        nodes = [path for path in paths if "/templates/" in path or path.endswith("/nodes")]
        links = [path for path in paths if path.endswith("/links")]
        self.assertEqual(len(nodes), len(self.topology["nodes"]))
        self.assertEqual(len(links), len(self.topology["links"]))

    def test_devices_stay_stopped_without_auto_config(self):
        self.assertFalse([r for r in self.lab.requests if r["path"].endswith("/start")])

    def test_fault_changes_the_starter_configs(self):
        def configs(folder):
            return {Path(n).name: text for n, text in self.lab.files.items() if n.startswith(f"LAB/{folder}/")}

        self.assertTrue(configs("starter_configs"))
        self.assertNotEqual(configs("starter_configs"), configs("answer_key_configs"))

    def test_metadata_describes_the_lab(self):
        metadata = json.loads(self.lab.files["LAB/metadata.json"])
        self.assertEqual(metadata["project"]["project_name"], "LAB")
        self.assertIn("LAB/student_brief.md", self.lab.files)

    def test_window_can_find_the_lab_folder_in_the_output(self):
        # This line tells the user where the finished lab is.
        self.assertIn("Local files: <output>/LAB", self.lab.printed.replace("\\", "/"))

    def test_an_asav_gets_its_screen_and_its_config_on_a_disk(self):
        lab = run_command(
            APP_DIR,
            self.catalog,
            ["--scenario", "senk_asav_inside_outside_nat", "--name", "LAB", "--no-auto-config", "--no-push-endpoints"],
        )
        console, disk = [request["body"] for request in lab.requests if request["method"] == "PUT"]
        self.assertEqual(console, {"console_type": "vnc"})
        self.assertRegex(disk["properties"]["cdrom_image"], r"^netops-day0-[0-9a-f]{16}\.iso$")
        nodes = json.loads(lab.files["LAB/metadata.json"])["deployment"]["nodes"]
        self.assertEqual(nodes["ASAV1"]["console_type"], "vnc")
        self.assertEqual(nodes["EDGE1"]["console_type"], "telnet")


if __name__ == "__main__":
    unittest.main()
