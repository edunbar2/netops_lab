import contextlib
import io
import itertools
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from support.fake_gns3 import FakeGns3Server

from netops_labs.catalog.loader import load_catalog
from netops_labs.gns3 import client, projects
from netops_labs.gns3.client import create_project
from netops_labs.labs import builder, sharing, trial
from netops_labs.paths import APP_DIR
from tools import lab_runs, record_labs, try_labs

GIGABYTE = 1024**3


def sign(state):
    return {"supplier": {"logo": "", "url": sharing.SIGN_PREFIX + state}}


class Clock:
    """Time that passes only when somebody sleeps. `meanwhile` is what the rest of the world does then."""

    def __init__(self, meanwhile=lambda: None):
        self.now = 1000.0
        self.meanwhile = meanwhile

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds
        self.meanwhile()


class SharingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(APP_DIR / "catalogs"))

    def setUp(self):
        self.server = FakeGns3Server(self.catalog)
        self.addCleanup(self.server.close)
        self.free = 8 * GIGABYTE
        respond = self.server.respond

        def with_statistics(method, path, body):
            if path == "/v2/statistics":
                return [{"statistics": {"memory_total": 10 * GIGABYTE, "memory_free": self.free}}]
            return respond(method, path, body)

        self.server.respond = with_statistics

    def project(self, name, state=None, devices=0, ram=1024):
        """Make a project with stopped devices, and say on it what a command would."""
        project_id = create_project(self.server.url, name)["project_id"]
        for number in range(devices):
            node = self.server.respond("POST", f"/v2/projects/{project_id}/nodes", {"name": f"R{number}"})
            node["properties"] = {"ram": ram}
        if state:
            self.server.respond("PUT", f"/v2/projects/{project_id}", sign(state))
        return project_id

    def wait(self, project_id, meanwhile=lambda: None):
        """Return how long a lab waits for memory, with a limit of 80 percent."""
        clock = Clock(meanwhile)
        with patch.object(sharing, "time", clock), contextlib.redirect_stdout(io.StringIO()):
            sharing.wait_for_memory(self.server.url, project_id, 80)
        return clock.now - 1000

    def test_a_lab_with_no_other_ahead_starts(self):
        self.project("Eric", devices=20)  # Stopped, and no command's.
        own = self.project("mine", devices=20)
        self.assertEqual(self.wait(own), 0)

    def test_labs_that_wait_together_take_turns_by_their_id(self):
        first = self.project("first", "waiting:1", devices=4)
        second = self.project("second", "waiting:1", devices=4)
        # Both would fit alone under the limit of 8 GB with 2 GB in use, but not together.
        self.assertEqual(self.wait(first), 0)
        others = itertools.count()

        def the_first_finishes():
            look = next(others)
            self.server.respond("PUT", f"/v2/projects/{first}", sign(f"started:{look}"))
            if look == 3:
                self.server.respond("DELETE", f"/v2/projects/{first}", None)

        self.assertEqual(self.wait(second, the_first_finishes), 4 * sharing.SECONDS_BETWEEN_LOOKS)

    def test_a_lab_that_was_left_behind_is_not_waited_for_for_long(self):
        self.project("dead", "waiting:1", devices=20)
        own = self.project("mine", devices=4)
        self.assertEqual(self.wait(own), sharing.SECONDS_WITHOUT_SIGN)

    def test_gives_up_when_the_server_stays_full(self):
        other = self.project("other", "started:1")
        own = self.project("mine", devices=20)
        looks = itertools.count()

        def stays():
            self.server.respond("PUT", f"/v2/projects/{other}", sign(f"started:{next(looks)}"))

        with self.assertRaises(sharing.ServerFull):
            self.wait(own, stays)

    def test_leftovers_that_another_run_still_uses_stay(self):
        self.project("NetOpsLabsTrial_recording_dead", "started:7")
        self.project("NetOpsLabsTrial_recording_old")  # From a version that said nothing.
        live = self.project("NetOpsLabsTrial_recording_live", "started:1")
        looks = itertools.count(2)
        clock = Clock(lambda: self.server.respond("PUT", f"/v2/projects/{live}", sign(f"started:{next(looks)}")))
        with patch.object(sharing, "time", clock), contextlib.redirect_stdout(io.StringIO()) as printed:
            try_labs.remove_leftovers(self.server.url, "recording")
        left = [project["name"] for project in self.server.respond("GET", "/v2/projects", None)]
        self.assertEqual(left, ["NetOpsLabsTrial_recording_live"], printed.getvalue())

    def test_a_sign_changes_while_its_command_is_there(self):
        project_id = self.project("mine", devices=2)
        with patch.object(sharing, "SECONDS_BETWEEN_SIGNS", 0.02):
            shown = sharing.Sign(self.server.url, project_id)
            seen = set()
            deadline = time.monotonic() + 5
            while len(seen) < 3 and time.monotonic() < deadline:
                seen.add(sharing.sign_of(self.server.respond("GET", "/v2/projects", None)[0]))
                time.sleep(0.01)
            shown.stop()
        self.assertGreaterEqual(len(seen), 3)
        # GNS3 would recreate the lab's Docker devices, and they would lose their addresses.
        self.assertEqual(self.server.recreated, [])

    def test_two_commands_can_send_the_same_disk_at_once(self):
        def another_was_first(method, _server, path, **_kwargs):
            if method == "POST":
                self.server.images["disk.iso"] = b""
                raise client.requests.HTTPError("409")
            return [{"filename": name} for name in self.server.images]

        with patch.object(client, "send_gns3_request", another_was_first):
            client.upload_missing_image(self.server.url, "disk.iso", lambda: b"")


class TwoCommandsTests(unittest.TestCase):
    def test_a_recording_and_a_trial_at_once_get_different_device_numbers(self):
        catalog = load_catalog(str(APP_DIR / "catalogs"))
        lab_id = "ccna_nf_interface_shutdown"
        both_built = threading.Barrier(2, timeout=30)
        numbers = {}

        with FakeGns3Server(catalog, with_consoles=True) as server, tempfile.TemporaryDirectory() as folder:

            def lowest_free(_project, _name):
                used = {node.get("properties", {}).get("application_id") for node in server._nodes}
                time.sleep(0.05)  # As on GNS3, nobody sees the number until the device exists.
                return next(number for number in itertools.count(1) if number not in used)

            server.device_number = lowest_free

            def look(_server, project_id, created, _progress):
                both_built.wait()  # Both labs are on the server now.
                numbers[project_id] = [node["properties"]["application_id"] for node in created.values()]

            def record():
                options = record_labs.build_parser().parse_args(
                    [lab_id, "--server", server.url, "--settle", "0", "--out", folder, "--work", folder]
                )
                commands = {lab_id: [record_labs.Item("wait", seconds=0)]}
                record_labs.Recordings(options, catalog, commands).run()

            def try_one():
                options = SimpleNamespace(server=server.url, out=Path(folder), memory_limit=80)
                lab_runs.try_one(options, catalog, lab_id, "NetOpsLabsTrial_manual_x", lambda stage: None)

            # Each command is a program of its own, so the lock of one does not hold back the other.
            with (
                patch.object(projects, "_CREATING_DEVICES", contextlib.nullcontext()),
                patch.object(projects, "_pause", lambda attempt: time.sleep(0.02 * attempt)),
                patch.object(builder, "start_nodes", look),
                patch.object(builder, "push_configs", return_value=[]),
                patch.object(trial, "LabConsoles"),
                patch.object(trial, "confirm_fault"),
                patch.object(trial, "apply_solution"),
                patch.object(trial, "confirm_solution"),
                contextlib.redirect_stdout(io.StringIO()) as printed,
            ):
                threads = [threading.Thread(target=record), threading.Thread(target=try_one)]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
            left = server.respond("GET", "/v2/projects", None)

        self.assertEqual(len(numbers), 2, printed.getvalue())
        every = [number for found in numbers.values() for number in found]
        self.assertEqual(len(every), len(set(every)), printed.getvalue())
        self.assertEqual(left, [])


if __name__ == "__main__":
    unittest.main()
