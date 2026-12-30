"""Issue #285: enforce the IOL2-64 compatibility decisions in docs/KNOWN_LIMITATIONS.md."""

import json
import re
import unittest

from netops_labs.catalog.loader import load_catalog
from netops_labs.catalog.storage import VARIANT_PREFIX, checks_file, walkthrough_file
from netops_labs.paths import APP_DIR
from tests.test_port_names import PORTS_BY_TEMPLATE

CATALOG_DIR = APP_DIR / "catalogs"
LAB_FILES = ("lab.json", "checks.json", "config_changes.json", "walkthrough.md")
REFUSED_COMMAND = re.compile(r"\b(?:storm-control|mls\s+qos\s+trust)\b", re.IGNORECASE)
IOSV_PORT = re.compile(r"\b(?:Gi|GigabitEthernet)\s?0/\d+\b", re.IGNORECASE)
JSON_STRING = re.compile(r'"(?:[^"\\]|\\.)*"')


class IOL2LimitsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        catalog = load_catalog(str(CATALOG_DIR))
        cls.labs = []
        for lab_file in sorted((CATALOG_DIR / "labs").glob("*/lab.json")):
            folder = lab_file.parent
            variants = [file.stem[len(VARIANT_PREFIX) :] for file in sorted(folder.glob(f"{VARIANT_PREFIX}*.json"))]
            for variant in ["", *variants]:
                lab_id = f"{folder.name}_{variant}" if variant else folder.name
                lab = catalog["scenarios"][lab_id]
                nodes = catalog["topologies"][lab["topology"]]["nodes"]
                switches = {name for name, node in nodes.items() if node["template"] == "iol2_64"}
                if not switches:
                    continue
                files = (
                    LAB_FILES
                    if not variant
                    else (
                        "lab.json",
                        "config_changes.json",
                        f"{VARIANT_PREFIX}{variant}.json",
                        checks_file(variant),
                        walkthrough_file(variant),
                    )
                )
                cls.labs.append((lab_id, lab, nodes, switches, folder, files))

    def assert_files_do_not_match(self, lab_id, folder, files, pattern):
        for filename in files:
            path = folder / filename
            if path.is_file():
                with self.subTest(lab=lab_id, file=filename):
                    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                        where = f"{lab_id}/{filename}:{number}: {line}"
                        self.assertNotRegex(line, pattern, where)
                        if path.suffix == ".json" and "\\" in line:
                            # JSON string literals stay on one source line, even with escapes.
                            for literal in JSON_STRING.findall(line):
                                self.assertNotRegex(json.loads(literal), pattern, where)

    def test_only_issue_285_stay_labs_use_campus_iosvl2(self):
        stay_labs = {
            path.parent.name
            for path in (CATALOG_DIR / "labs").glob("*/lab.json")
            if json.loads(path.read_text(encoding="utf-8"))["topology"] == "campus_dual_core_iosvl2"
        }
        self.assertEqual(stay_labs, {
            "auto_eem_interface_event",
            "ccna_fhrp_hsrp_gateway_redundancy",
            "nt_config_change_window_checkpoint_rollback",
        })

    def test_labs_do_not_name_refused_commands(self):
        self.assertTrue(self.labs, "No IOL2-64 labs found in the catalogue")
        for lab_id, _, _, _, folder, files in self.labs:
            self.assert_files_do_not_match(lab_id, folder, files, REFUSED_COMMAND)

    def test_switch_ports_in_lab_sources(self):
        for lab_id, lab, nodes, switches, folder, files in self.labs:
            # The existing port test checks parsed fields. Raw files also include
            # e.g. Markdown preambles that the loader discards.
            if not any(re.fullmatch(PORTS_BY_TEMPLATE.get(node["template"], ""), "Gi0/1") for node in nodes.values()):
                self.assert_files_do_not_match(lab_id, folder, files, IOSV_PORT)
                continue

            # On mixed topologies (e.g. with ASAv), a bare Gi0/x may be valid.
            # Still check source references of the form SW1 Gi0/1 or SW1:Gi0/1.
            switch_names = "|".join(re.escape(name) for name in sorted(switches))
            qualified_port = re.compile(
                rf"\b(?:{switch_names})\b[\s:`*]+{IOSV_PORT.pattern}", re.IGNORECASE
            )
            self.assert_files_do_not_match(lab_id, folder, files, qualified_port)

            # Close the case-sensitive patch gap and check device-scoped commands
            # that the existing port test groups by topology or walkthrough step.
            for field in ("data_patches", "solution_data_patches", "config_patches"):
                for patch in lab.get(field, []):
                    if patch["device"] in switches:
                        self.assertNotRegex(str(patch), IOSV_PORT, f"{lab_id}: {field} {patch}")
            checks = lab.get("automatic_checks", {})
            for field in ("fault", "checks", "solution"):
                for check in checks.get(field, []):
                    if check["device"] in switches:
                        self.assertNotRegex(str(check), IOSV_PORT, f"{lab_id}: {field} {check}")
            for step in lab.get("walkthrough_steps", []):
                groups = step["command_groups"] + step.get("solution", {}).get("command_groups", [])
                for group in groups:
                    if switches.intersection(group["devices"]):
                        for command in group["commands"]:
                            self.assertNotRegex(command, IOSV_PORT, f"{lab_id}: {step['title']}: {command}")
