import contextlib
import io
import tempfile
import unittest
import zipfile
from unittest.mock import patch

import requests
from support.fake_gns3 import FakeGns3Server

from netops_labs.catalog.loader import load_catalog
from netops_labs.cli import build_parser, resolve_node_actions
from netops_labs.consoles import ios_boot_disk
from netops_labs.labs import builder
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs
from netops_labs.paths import APP_DIR

TOPOLOGY = {"nodes": {"SW1": {"template": "iosvl2"}, "R1": {"template": "iol3"}, "PC1": {"template": "host"}}}
NODES = {name: {"node_id": f"id-{name}"} for name in TOPOLOGY["nodes"]}


class BootDiskTests(unittest.TestCase):
    def attach(self, **patched):
        with patch.object(ios_boot_disk, "request_json", **patched) as sent:
            with contextlib.redirect_stdout(io.StringIO()) as printed:
                ios_boot_disk.attach_boot_disks("http://gns3", "p1", TOPOLOGY, NODES, "alpine")
        return sent.call_args_list, printed.getvalue()

    def test_only_an_iosvl2_switch_gets_a_disk_and_the_file_goes_first(self):
        calls, printed = self.attach()
        self.assertEqual(
            [call.args[::2] for call in calls],
            [("POST", "/v2/projects/p1/nodes/id-SW1/files/config.zip"), ("PUT", "/v2/projects/p1/nodes/id-SW1")],
        )
        self.assertEqual(calls[1].kwargs["json"], {"properties": {"create_config_disk": True}})
        self.assertEqual(printed, "")

    def test_the_config_has_its_checksum_and_no_hostname(self):
        with zipfile.ZipFile(io.BytesIO(ios_boot_disk.boot_archive())) as zipped:
            self.assertEqual(sorted(zipped.namelist()), ["ios_config.txt", "ios_config_checksum"])
            config = zipped.read("ios_config.txt").decode()
            self.assertRegex(zipped.read("ios_config_checksum").decode(), r"^[0-9a-f]{32}\n$")
        self.assertNotIn("hostname", config)

    def test_a_server_that_refuses_does_not_stop_the_build(self):
        _calls, printed = self.attach(side_effect=requests.ConnectionError("gone"))
        self.assertIn("SW1: no boot disk", printed)

    def test_a_built_lab_has_the_disk_on_its_switches_before_they_start(self):
        catalog = load_catalog(str(APP_DIR / "catalogs"))
        lab_id = "auto_eem_interface_event"
        with FakeGns3Server(catalog) as server, tempfile.TemporaryDirectory() as folder:
            args = build_parser().parse_args(["--scenario", lab_id, "--server", server.url, "--out", folder])
            args.skip_template_port_check = True
            resolve_node_actions(args)
            environment = create_template_environment(resolve_template_dirs(args, catalog))
            with patch.object(builder, "push_configs", return_value=[]), contextlib.redirect_stdout(io.StringIO()):
                builder.build_project(args, catalog, environment, lab_id, catalog["scenarios"][lab_id])
            sent = [(request["method"], request["path"], request["body"]) for request in server.requests]
        disks = [i for i, (_, path, _) in enumerate(sent) if path.endswith("/files/config.zip")]
        starts = [i for i, (_, path, _) in enumerate(sent) if path.endswith("/start")]
        switches = [
            name for name, node in catalog["topologies"][catalog["scenarios"][lab_id]["topology"]]["nodes"].items()
            if node["template"] == "iosvl2"
        ]
        self.assertTrue(switches)
        self.assertEqual(len(disks), len(switches))
        self.assertLess(max(disks), min(starts))
        self.assertEqual(
            sum(1 for _, _, body in sent if body == {"properties": {"create_config_disk": True}}), len(switches)
        )


if __name__ == "__main__":
    unittest.main()
