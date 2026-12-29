import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from netops_labs.catalog.loader import load_catalog
from netops_labs.catalog.storage import OLD_CATALOG_FILE, CatalogError, read_catalog
from netops_labs.catalog.walkthrough_file import WalkthroughError, parse_walkthrough, write_walkthrough
from netops_labs.paths import APP_DIR
from tools.split_catalog import split_catalog

STEP = {
    "title": "Find the port",
    "instructions": "List the ports.",
    "commands": ["show vlan brief", "show interfaces status"],
    "devices": ["SW1", "SW2"],
    "done_when": "The port is listed.",
}


def small_catalog():
    lab = {"title": "Wrong VLAN", "topology": "one", "concept_id": "vlan", "data_patches": [{"device": "SW1"}]}
    return {
        "schema_version": 4,
        "templates": {"iol2": {"name": "IOL L2"}},
        "topologies": {"one": {"nodes": {}}},
        "scenarios": {
            "vlan": {**lab, "walkthrough_steps": [STEP]},
            "vlan_iosv": {**lab, "walkthrough_steps": [STEP], "title": "Wrong VLAN (IOSv)", "legacy_variant": True},
        },
        "study_plans": {"plan": {"title": "Plan", "steps": []}},
    }


class CatalogFolderTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name) / "catalogs"
        split_catalog(small_catalog(), self.folder)

    def test_a_variant_holds_only_what_differs_from_its_lab(self):
        variant = json.loads((self.folder / "labs" / "vlan" / "variant_iosv.json").read_text(encoding="utf-8"))
        self.assertEqual(variant, {"title": "Wrong VLAN (IOSv)", "legacy_variant": True})

    def test_joins_the_files_of_every_lab(self):
        catalog = read_catalog(self.folder)
        self.assertEqual(list(catalog["scenarios"]), ["vlan", "vlan_iosv"])
        variant = catalog["scenarios"]["vlan_iosv"]
        self.assertEqual(variant["title"], "Wrong VLAN (IOSv)")
        self.assertEqual(variant["data_patches"], [{"device": "SW1"}])
        self.assertEqual(variant["walkthrough_steps"][0]["commands"], STEP["commands"])
        self.assertEqual(catalog["topologies"], {"one": {"nodes": {}}})
        self.assertEqual(catalog["schema_version"], 4)

    def test_a_variant_does_not_borrow_steps_that_name_other_ports(self):
        (self.folder / "labs" / "vlan" / "walkthrough_iosv.md").unlink()
        labs = read_catalog(self.folder)["scenarios"]
        self.assertIn("walkthrough_steps", labs["vlan"])
        self.assertNotIn("walkthrough_steps", labs["vlan_iosv"])

    def test_a_setting_for_the_old_file_finds_the_folder(self):
        catalog = load_catalog(str(self.folder / OLD_CATALOG_FILE))
        self.assertEqual(catalog["_catalog_path"], str(self.folder))
        self.assertEqual(catalog["_catalog_dir"], str(self.folder))

    def test_an_old_file_left_behind_by_an_upgrade_is_not_used(self):
        (self.folder / OLD_CATALOG_FILE).write_text("{}", encoding="utf-8")
        self.assertIn("vlan", load_catalog(str(self.folder / OLD_CATALOG_FILE))["scenarios"])

    def test_reads_a_single_file(self):
        file = self.folder.parent / "mine.json"
        file.write_text(json.dumps(small_catalog()), encoding="utf-8")
        catalog = load_catalog(str(file))
        self.assertEqual(catalog["scenarios"], small_catalog()["scenarios"])
        self.assertEqual(catalog["_catalog_dir"], str(file.parent))

    def test_a_broken_file_is_named(self):
        broken = self.folder / "labs" / "vlan" / "lab.json"
        broken.write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(CatalogError, "lab.json"):
            read_catalog(self.folder)
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors), self.assertRaises(SystemExit):
            load_catalog(str(self.folder))
        self.assertIn("lab.json", errors.getvalue())

    def test_a_variant_cannot_replace_another_lab(self):
        clash = self.folder / "labs" / "vlan_iosv"
        clash.mkdir()
        (clash / "lab.json").write_text("{}", encoding="utf-8")
        with self.assertRaisesRegex(CatalogError, "repeats the lab vlan_iosv"):
            read_catalog(self.folder)

    def test_every_bundled_variant_changes_something_in_its_lab(self):
        for file in (APP_DIR / "catalogs" / "labs").glob("*/variant_*.json"):
            lab = json.loads((file.parent / "lab.json").read_text(encoding="utf-8"))
            for field, value in json.loads(file.read_text(encoding="utf-8")).items():
                with self.subTest(file=file.parent.name, field=field):
                    self.assertNotEqual(value, lab.get(field), "leave out fields that match the lab")


class WalkthroughFileTests(unittest.TestCase):
    def test_a_step_survives_writing_and_reading(self):
        steps = parse_walkthrough(write_walkthrough("Wrong VLAN", [{**STEP, "why": "It rules out the cable."}]))
        groups = [{"devices": STEP["devices"], "commands": STEP["commands"]}]
        self.assertEqual(steps, [{**STEP, "why": "It rules out the cable.", "command_groups": groups}])

    def test_commands_to_enter_stay_apart_from_the_commands_that_are_shown_at_once(self):
        solution = {"why": "The port is in VLAN 10.", "command_groups": [{"devices": ["SW2"], "commands": ["end"]}]}
        text = write_walkthrough("Wrong VLAN", [{**STEP, "solution": solution}])
        step = parse_walkthrough(text)[0]
        self.assertEqual(step["solution"], solution)
        self.assertEqual(step["commands"], STEP["commands"])
        self.assertIn("SW2", step["devices"])

    def test_keeps_commands_with_their_devices(self):
        text = (
            "Notes for editors.\n\n## Compare\n\nCheck both\nends.\n\n"
            "On PC1:\n\n```\nping 10.0.0.1\n```\n\nOn SW1:\n\n```\n# not a heading\n## nor this\n```\n\n"
            "### What you should see\n\nFirst.\n\nSecond.\n"
        )
        (step,) = parse_walkthrough(text)
        self.assertEqual(step["instructions"], "Check both ends.")
        self.assertEqual(step["done_when"], "First.\n\nSecond.")
        self.assertEqual(step["devices"], ["PC1", "SW1"])
        self.assertEqual(
            step["command_groups"][1], {"devices": ["SW1"], "commands": ["# not a heading", "## nor this"]}
        )

    def test_explains_mistakes(self):
        see = "\n### What you should see\n\nIt works.\n"
        for text, message in {
            "Just text": "no steps",
            "## Look\n\nTry it.\n": "has no What you should see",
            f"## Look\n{see}": "has no description of what to do",
            f"## Look\n\nTry it.\n\n```\nping\n```\n{see}": "without a line such as",
            f"## Look\n\nTry it.\n\nOn PC1:\n{see}": "needs its commands|names PC1",
            f"## Look\n\nTry it.\n\nOn PC1:\n\n```\nping\n{see}": "not closed",
            "## Look\n\nTry it.\n\n### What you shuold see\n\nIt.\n": "unknown section",
        }.items():
            with self.subTest(message), self.assertRaisesRegex(WalkthroughError, message):
                parse_walkthrough(text)


if __name__ == "__main__":
    unittest.main()
