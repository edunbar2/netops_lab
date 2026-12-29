import contextlib
import io
import itertools
import random
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from support.fake_gns3 import FakeGns3Server

from netops_labs.catalog.loader import load_catalog
from netops_labs.cli import build_parser, resolve_node_actions
from netops_labs.gns3 import projects
from netops_labs.gns3.client import create_project
from netops_labs.labs import builder
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs
from netops_labs.labs.progress import ProgressReporter
from netops_labs.paths import APP_DIR


class DeviceNumberTests(unittest.TestCase):
    """Two IOL devices with one number: the devices of one of the labs do not run."""

    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(APP_DIR / "catalogs"))
        cls.topology = cls.catalog["topologies"]["ccna_small_ospf"]

    def create(self, server, name):
        project_id = create_project(server.url, name)["project_id"]
        nodes = projects.create_nodes(
            server.url, project_id, self.catalog, self.topology, "alpine", ProgressReporter(1)
        )
        return project_id, nodes

    def numbers(self, nodes):
        return {name: node["properties"]["application_id"] for name, node in nodes.items()}

    def test_a_device_that_got_another_projects_number_is_created_again(self):
        with FakeGns3Server(self.catalog) as server:
            next_number = itertools.count(1)
            server.device_number = lambda _project, _name: next(next_number)
            _, first = self.create(server, "first")
            taken = self.numbers(first)["R1"]
            given = itertools.count(100)
            clashed = []

            def number(_project, name):
                if name == "R1" and not clashed:
                    clashed.append(name)
                    return taken
                return next(given)

            server.device_number = number
            with patch.object(projects, "_pause"):
                project_id, second = self.create(server, "second")
            self.assertNotIn(taken, self.numbers(second).values())
            on_server = [node["name"] for node in server.respond("GET", f"/v2/projects/{project_id}/nodes", None)]
            self.assertEqual(sorted(on_server), sorted(self.topology["nodes"]))

    def test_says_what_happened_when_the_number_stays_shared(self):
        with FakeGns3Server(self.catalog) as server:
            server.device_number = lambda _project, _name: 7
            self.create(server, "the-other-lab")
            with patch.object(projects, "_pause"), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(projects.SharedDeviceNumber, "'the-other-lab'.*Try again"):
                    self.create(server, "second")

    def test_a_failed_setup_names_a_number_that_was_shared_later(self):
        lab_id = "ccna_na_access_vlan_wrong"
        with FakeGns3Server(self.catalog) as server, tempfile.TemporaryDirectory() as folder:
            next_number = itertools.count(1)
            server.device_number = lambda _project, _name: next(next_number)
            args = build_parser().parse_args(["--scenario", lab_id, "--server", server.url, "--out", folder])
            args.skip_template_port_check = True
            resolve_node_actions(args)
            environment = create_template_environment(resolve_template_dirs(args, self.catalog))

            def another_lab_appears(*_args, **_kwargs):
                other = create_project(server.url, "the-other-lab")["project_id"]
                server.device_number = lambda _project, _name: 1
                server.respond("POST", f"/v2/projects/{other}/nodes", {"name": "X1"})
                return ["SW1: config was not pushed completely"]

            with patch.object(builder, "push_configs", another_lab_appears), contextlib.redirect_stdout(io.StringIO()):
                built = builder.build_project(
                    args, self.catalog, environment, lab_id, self.catalog["scenarios"][lab_id]
                )
            self.assertEqual(len(built.problems), 2, built.problems)
            self.assertIn("same device number (1) as a device in the project 'the-other-lab'", built.problems[1])

    def test_two_sites_that_start_together_do_not_stay_in_step(self):
        # Each site is a program of its own, so the lock of one does not hold back the other.
        with FakeGns3Server(self.catalog) as server:

            def lowest_free(_project, _name):
                used = {node.get("properties", {}).get("application_id") for node in server._nodes}
                time.sleep(0.05)  # GNS3 tells nobody about the number until the device exists.
                return next(number for number in itertools.count(1) if number not in used)

            server.device_number = lowest_free
            built, failures = [], []

            def site(name):
                try:
                    built.append(self.create(server, name))
                except Exception as exc:
                    failures.append(exc)

            with (
                patch.object(projects, "_CREATING_DEVICES", contextlib.nullcontext()),
                patch.object(projects, "_pause", lambda attempt: time.sleep(random.uniform(0, 0.05) * attempt)),
            ):
                threads = [threading.Thread(target=site, args=(name,)) for name in ("one", "two")]
                with contextlib.redirect_stdout(io.StringIO()):
                    for thread in threads:
                        thread.start()
                    for thread in threads:
                        thread.join()
            self.assertEqual(failures, [])
            numbers = [number for _, nodes in built for number in self.numbers(nodes).values()]
            self.assertEqual(len(numbers), len(set(numbers)), numbers)

    def test_one_lab_at_a_time_has_its_devices_created(self):
        order = []

        def slow_create(_server, project_id, name, *_args):
            order.append(project_id)
            time.sleep(0.02)
            return {"node_id": f"{project_id}-{name}"}

        def create(project_id):
            projects.create_nodes("unused", project_id, self.catalog, self.topology, "alpine", ProgressReporter(1))

        with patch.object(projects, "create_node", slow_create):
            threads = [threading.Thread(target=create, args=(name,)) for name in ("one", "two")]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
        self.assertEqual(len([1 for a, b in zip(order, order[1:]) if a != b]), 1)


if __name__ == "__main__":
    unittest.main()
