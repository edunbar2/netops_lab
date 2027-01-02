import contextlib
import io
import itertools
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from support.fake_gns3 import FakeGns3Server
from support.simulated_devices import simulated_consoles

from netops_labs.catalog.loader import load_catalog
from netops_labs.paths import DEFAULT_CATALOG
from tools import record_labs

LAB = "ccna_na_access_vlan_wrong"


class RecordLabsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(DEFAULT_CATALOG))

    def test_every_list_names_devices_of_its_lab(self):
        for file in record_labs.COMMAND_LISTS.glob("*.txt"):
            with self.subTest(file.stem):
                lab = self.catalog["scenarios"][file.stem]
                nodes = self.catalog["topologies"][lab["topology"]]["nodes"]
                items = record_labs.commands_of(file.stem, lab, record_labs.COMMAND_LISTS)
                self.assertLessEqual({item.device for item in items if item.kind == "command"}, set(nodes))

    def test_refuses_a_line_it_does_not_understand(self):
        with self.assertRaisesRegex(ValueError, "line 2"):
            record_labs.parse_commands("== Look\nshow vlan brief\n")

    def test_leaves_out_lines_that_are_only_a_prompt(self):
        lines = ["configure terminal", "Enter configuration commands.", "R1(config)#", "R1#", "! a line #"]
        self.assertEqual(
            record_labs.without_empty_prompts(lines),
            ["configure terminal", "Enter configuration commands.", "! a line #"],
        )

    def test_a_lab_without_a_list_gets_the_commands_of_its_walkthrough(self):
        with tempfile.TemporaryDirectory() as empty:
            items = record_labs.commands_of(LAB, self.catalog["scenarios"][LAB], Path(empty))
        self.assertIn(("SW1", "show vlan brief"), [(item.device, item.text) for item in items])

    def test_records_what_the_devices_show_and_removes_the_lab(self):
        with (
            tempfile.TemporaryDirectory() as temporary,
            FakeGns3Server(self.catalog, open_console=simulated_consoles()) as server,
            contextlib.redirect_stdout(io.StringIO()) as printed,
            patch("netops_labs.labs.builder.push_cisco_configs", return_value=[]),
            patch("netops_labs.labs.builder.push_endpoint_configs", return_value=[]),
        ):
            folder = Path(temporary)
            (folder / f"{LAB}.txt").write_text(
                "== Look\nUSER_PC> ip route\nSW1> show vlan brief\nSW1> show nonsense\n", encoding="utf-8"
            )
            arguments = [LAB, "--server", server.url, "--settle", "0"]
            arguments += ["--commands", temporary, "--out", str(folder / "out"), "--work", temporary]
            exit_code = record_labs.main(arguments)
            recording = (folder / "out" / f"{LAB}.txt").read_text(encoding="utf-8")
            left = server.respond("GET", "/v2/projects", None)
        self.assertEqual((exit_code, left), (1, []), printed.getvalue())
        self.assertIn("/ # ip route\ndefault via 192.168.10.1", recording)
        self.assertIn("SW1#show vlan brief\n", recording)
        self.assertIn("[problem] SW1 did not understand `show nonsense`", recording)

    def record(self, labs, extra=(), wait=None):
        """Record labs on the stand-in server. Return the exit code, what stayed, what was made and the text."""
        with (
            tempfile.TemporaryDirectory() as temporary,
            FakeGns3Server(self.catalog, open_console=simulated_consoles()) as server,
            contextlib.redirect_stdout(io.StringIO()) as printed,
            patch("netops_labs.labs.builder.push_cisco_configs", return_value=[]),
            patch("netops_labs.labs.builder.push_endpoint_configs", return_value=[]),
        ):
            folder = Path(temporary)
            for lab_id in labs:
                topology = self.catalog["topologies"][self.catalog["scenarios"][lab_id]["topology"]]
                device = next(iter(topology["nodes"]))
                (folder / f"{lab_id}.txt").write_text(f"{device}> show clock\n", encoding="utf-8")
            made = []
            respond = server.respond

            def watch(method, path, body):
                if method == "POST" and path.endswith(("/nodes", "/links")):
                    made.append(path.split("/")[3])
                return respond(method, path, body)

            server.respond = watch
            arguments = [*labs, "--server", server.url, "--settle", "0", *extra]
            arguments += ["--commands", temporary, "--out", str(folder / "out"), "--work", temporary]
            with patch.object(record_labs.Recordings, "_wait", wait or record_labs.Recordings._wait):
                exit_code = record_labs.main(arguments)
            recorded = sorted(file.stem for file in (folder / "out").glob("*.txt"))
            left = respond("GET", "/v2/projects", None)
        return exit_code, left, made, recorded, printed.getvalue()

    def test_several_labs_at_once_have_their_devices_made_one_lab_at_a_time(self):
        labs = [LAB, "ccna_nf_interface_shutdown", "ccna_nf_mac_table_learning"]
        exit_code, left, made, recorded, printed = self.record(labs)
        # 1 means only that the pretend device doesn't know a command.
        self.assertIn(exit_code, (0, 1), printed)
        self.assertEqual((left, recorded), ([], sorted(labs)), printed)
        # Each project's devices and links are made in one go.
        self.assertEqual(len([key for key, _ in itertools.groupby(made)]), len(labs), made)

    def test_a_start_gap_keeps_the_starts_of_two_labs_commands_apart(self):
        starts = []
        original = record_labs.run_on_console

        def stamp(*args, **kwargs):
            starts.append(time.monotonic())
            return original(*args, **kwargs)

        labs = [LAB, "ccna_nf_interface_shutdown"]
        with patch.object(record_labs, "run_on_console", stamp):
            exit_code, left, _, recorded, printed = self.record(labs, ["--at-once", "2", "--start-gap", "2"])
        self.assertIn(exit_code, (0, 1), printed)
        self.assertEqual((left, recorded), ([], sorted(labs)), printed)
        self.assertEqual(len(starts), 2, printed)
        self.assertGreaterEqual(max(starts) - min(starts), 1.7, printed)

    def test_stopping_removes_every_lab(self):
        def interrupt(run, threads):
            while len(run.names) < 2:
                time.sleep(0.05)
            raise KeyboardInterrupt

        labs = [LAB, "ccna_nf_interface_shutdown"]
        exit_code, left, _, _, printed = self.record(labs, ["--settle", "2"], interrupt)
        self.assertEqual((exit_code, left), (2, []), printed)


if __name__ == "__main__":
    unittest.main()
