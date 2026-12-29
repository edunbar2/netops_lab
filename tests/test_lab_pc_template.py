"""The lab PC's template: an Alpine Linux that has Python."""

import importlib.util
import unittest
import unittest.mock

from netops_labs.labs import preflight
from netops_labs.paths import APP_DIR

PLAIN = {"name": "Alpine Linux", "template_id": "plain", "template_type": "docker", "image": "alpine:latest"}
PYTHON = {"name": "Alpine lab PC", "template_id": "python", "template_type": "docker", "image": "python:3.13-alpine"}


def load_script(name):
    spec = importlib.util.spec_from_file_location(name, APP_DIR / "install" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class LabPcTemplateTests(unittest.TestCase):
    def test_setup_prefers_the_alpine_template_with_python(self):
        for name in ("setup_environment", "generate_template_mapping"):
            score = load_script(name).template_score
            with self.subTest(script=name):
                self.assertGreater(score("alpine", PYTHON), score("alpine", PLAIN))
                self.assertEqual(score("alpine", {"name": "Python tools", "template_type": "vpcs"}), 0)

    def test_preflight_warns_about_a_lab_pc_without_python(self):
        for live, expected in ((PLAIN, 1), (PYTHON, 0)):
            catalog = {"templates": {"alpine": {"template_id": live["template_id"]}}}
            warnings = []
            with unittest.mock.patch.object(
                preflight, "fetch_gns3_templates_by_id", return_value={live["template_id"]: live}
            ):
                preflight.check_templates_on_server("http://gns3.example", catalog, ["alpine"], [], warnings)
            self.assertEqual(len(warnings), expected, live["name"])


if __name__ == "__main__":
    unittest.main()
