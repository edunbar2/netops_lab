import contextlib
import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from support.fake_gns3 import FakeGns3Server
from support.lab_runs import LabRunInThisProcess
from support.scripted_lab import ANSWERS, ScriptedConsoles, scripted_consoles, scripted_devices
from support.simulated_devices import Device, SimulatedConsole

from netops_labs.catalog.checks_file import ChecksError, parse_checks
from netops_labs.catalog.loader import load_catalog
from netops_labs.catalog.storage import CatalogError, read_catalog
from netops_labs.consoles.commands import CommandError, LabConsoles, NoAnswer, answer_to
from netops_labs.gns3.client import create_project
from netops_labs.labs.trial import TrialFailed, confirm_fault
from netops_labs.paths import DEFAULT_CATALOG
from tools import lab_runs, try_labs
from tools.validate_catalog import CatalogValidator

LAB = "ccna_nf_interface_shutdown"


def checks_example():
    return json.loads((DEFAULT_CATALOG / "labs" / LAB / "checks.json").read_text(encoding="utf-8"))


class ChecksFileTests(unittest.TestCase):
    def test_fills_in_what_is_optional(self):
        example = checks_example()
        del example["settle_seconds"]
        checks = parse_checks(example)
        self.assertEqual(checks["settle_seconds"], 60)
        self.assertEqual([check["passes_at_start"] for check in checks["checks"]], [True, True, False])

    def test_refuses_mistakes(self):
        def broken(change):
            example = checks_example()
            change(example)
            return example

        mistakes = {
            "unknown field": lambda c: c["checks"][0].update(expects="1"),
            "'solution' must be a list": lambda c: c.pop("solution"),
            "needs 'shows' or 'lacks'": lambda c: c["fault"][0].pop("shows"),
            "mistake in 'shows'": lambda c: c["fault"][0].update(shows="("),
            "needs 'title'": lambda c: c["checks"][0].pop("title"),
            "has to fail on the starting lab": lambda c: c["checks"].pop(),
            "whole number": lambda c: c.update(settle_seconds="60"),
        }
        for message, change in mistakes.items():
            with self.subTest(message), self.assertRaisesRegex(ChecksError, message):
                parse_checks(broken(change))

    def test_catalog_names_the_file_and_variants_do_not_borrow_checks(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            for name in ("catalog.json", "device_templates.json"):
                (folder / name).write_text("{}", encoding="utf-8")
            lab = folder / "labs" / "ports"
            lab.mkdir(parents=True)
            (lab / "lab.json").write_text("{}", encoding="utf-8")
            (lab / "variant_iosv.json").write_text("{}", encoding="utf-8")
            (lab / "checks.json").write_text(json.dumps(checks_example()), encoding="utf-8")
            labs = read_catalog(folder)["scenarios"]
            self.assertIn("automatic_checks", labs["ports"])
            self.assertNotIn("automatic_checks", labs["ports_iosv"])
            (lab / "checks_iosv.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(CatalogError, "checks_iosv.json"):
                read_catalog(folder)

    def test_validator_reports_unknown_devices_and_titles_with_the_answer(self):
        validator = CatalogValidator(DEFAULT_CATALOG)
        validator.load()
        checks = validator.catalog["scenarios"][LAB]["automatic_checks"]
        checks["solution"][0]["device"] = "R9"
        checks["checks"][0]["title"] = "Fix: turn the port on"
        report = validator.run()
        self.assertEqual([issue.message for issue in report.errors], ["Unknown device 'R9'."])
        self.assertIn(f"scenarios.{LAB}.automatic_checks.checks.0.title", [issue.path for issue in report.warnings])


class AnswerTests(unittest.TestCase):
    def test_leaves_out_the_command_the_prompt_and_log_messages(self):
        shown = (
            "R1#show ip route | include 10.1\r\n"
            "*Dec 27 18:22:07.685: %LINK-3-UPDOWN: Interface Ethernet0/0, changed state to up\r\n"
            "O    10.1.0.0/16\r\nR1#"
        )
        self.assertEqual(answer_to(shown, "show ip route | include 10.1"), "O    10.1.0.0/16")

    def test_does_not_guess_without_the_command(self):
        with self.assertRaises(CommandError):
            answer_to("R1#\r\nR1#", "show version")


class RouterThatGoesSilent(Device):
    prompt = "R1#"

    def run(self, command):
        return []


class ConsoleThatGoesSilent(SimulatedConsole):
    """Answers `configure terminal`, shows the prompt again, and nothing from then on."""

    silent = False

    def _show(self, text):
        if not self.silent:
            super()._show(text)

    def _enter(self):
        last = self._line == "configure terminal"
        super()._enter()
        self.silent = self.silent or last


class SilentDeviceTests(unittest.TestCase):
    def test_an_old_prompt_does_not_count_as_an_answer(self):
        with ConsoleThatGoesSilent(RouterThatGoesSilent("R1", None)) as console:
            self.addCleanup(console.shutdown)
            node = {"console": console.port, "console_host": "127.0.0.1"}
            topology = {"nodes": {"R1": {"device_os": "ios"}}}
            consoles = LabConsoles(topology, {"R1": node}, {}, "http://127.0.0.1", "alpine")
            with self.assertRaisesRegex(NoAnswer, "`end` did not appear"):
                consoles.enter("R1", ["configure terminal", "end"])


class LabTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(DEFAULT_CATALOG))
        for lab_id in try_labs.labs_with_checks(cls.catalog):
            cls.catalog["scenarios"][lab_id]["automatic_checks"]["settle_seconds"] = 0

    def try_labs(self, lab_id=LAB, arguments=(), over_telnet=False, problems=(), before=None, **script):
        """Run the command against pretend devices. Return its exit code, results, output and leftover projects."""
        devices = scripted_devices(self.catalog, lab_id, **script)
        with (
            tempfile.TemporaryDirectory() as temporary,
            FakeGns3Server(self.catalog, open_console=scripted_consoles(devices)) as server,
            contextlib.ExitStack() as stack,
            contextlib.redirect_stdout(io.StringIO()) as printed,
            contextlib.redirect_stderr(printed),
            patch("tools.try_labs.load_catalog", return_value=copy.deepcopy(self.catalog)),
            patch("netops_labs.labs.trial.SECONDS_BETWEEN_ROUNDS", 0),
            patch.object(lab_runs, "LabRun", LabRunInThisProcess),
        ):
            if not over_telnet:
                consoles = ScriptedConsoles(devices)
                stack.enter_context(patch("netops_labs.labs.trial.LabConsoles", return_value=consoles))
                stack.enter_context(patch("netops_labs.labs.builder.push_cisco_configs", return_value=list(problems)))
                stack.enter_context(patch("netops_labs.labs.builder.push_endpoint_configs", return_value=[]))
            if before:
                before(server)
            results = Path(temporary) / "results.json"
            exit_code = try_labs.main(
                [*(arguments or [lab_id]), "--server", server.url, "--out", temporary, "--results", str(results)]
            )
            left = [project["name"] for project in server.respond("GET", "/v2/projects", None)]
            return exit_code, json.loads(results.read_text(encoding="utf-8")), printed.getvalue(), left

    def test_labs_pass_with_their_fault_and_solution(self):
        for lab_id in ANSWERS:
            with self.subTest(lab_id):
                exit_code, report, printed, left = self.try_labs(lab_id)
                self.assertEqual((exit_code, left), (0, []), printed)
                self.assertEqual(report["summary"], "1 of 1 labs work")

    def test_configures_and_checks_the_devices_over_telnet(self):
        exit_code, _report, printed, left = self.try_labs("svc_nat_acl_wrong_source", over_telnet=True)
        self.assertEqual((exit_code, left), (0, []), printed)

    def test_a_fault_without_effect_fails(self):
        without_proof = copy.deepcopy(self.catalog)
        without_proof["scenarios"][LAB]["automatic_checks"]["fault"][0]["shows"] = "Ethernet0/0"
        with patch.object(self, "catalog", without_proof):
            exit_code, report, _printed, left = self.try_labs(starts_solved=True)
        self.assertEqual((exit_code, left), (1, []))
        self.assertIn("The fault has no effect", report["labs"][0]["problem"])

    def test_a_lab_without_its_fault_fails(self):
        exit_code, report, _printed, left = self.try_labs(starts_solved=True)
        self.assertEqual((exit_code, left), (1, []))
        self.assertIn("does not start as described", report["labs"][0]["problem"])

    def test_a_fault_that_disappears_while_the_network_settles_fails(self):
        devices = scripted_devices(self.catalog, LAB)

        def lose_the_fault(_seconds):
            devices["R1"].lab.answers = {
                **ANSWERS[LAB],
                ("R1", "show ip interface brief"): (["Ethernet0/0  10.12.12.1  YES manual up  up"],) * 2,
            }

        with (
            patch("netops_labs.labs.trial.time.sleep", side_effect=lose_the_fault),
            contextlib.redirect_stdout(io.StringIO()),
            self.assertRaisesRegex(TrialFailed, "The fault disappeared by itself"),
        ):
            confirm_fault(ScriptedConsoles(devices), self.catalog["scenarios"][LAB]["automatic_checks"])

    def test_a_solution_that_does_not_help_fails(self):
        exit_code, report, _printed, left = self.try_labs(can_be_solved=False)
        self.assertEqual((exit_code, left), (1, []))
        self.assertIn("The solution does not solve the lab: PC1 reaches PC2", report["labs"][0]["problem"])
        self.assertEqual(report["summary"], f"1 of 1 labs failed: {LAB}")

    def test_rejected_configuration_fails(self):
        problem = "R1 rejected `no shutdwon`: % Invalid input"
        exit_code, report, _printed, left = self.try_labs(problems=[problem])
        self.assertEqual((exit_code, left), (1, []))
        self.assertIn(problem, report["labs"][0]["problem"])

    def test_the_project_is_removed_when_the_trial_crashes(self):
        with patch("netops_labs.labs.trial.apply_solution", side_effect=RuntimeError("boom")):
            exit_code, report, _printed, left = self.try_labs()
        self.assertEqual((exit_code, left), (2, []))
        self.assertIn("boom", report["summary"])

    def test_the_project_is_removed_when_the_process_dies(self):
        with patch("netops_labs.labs.trial._remove", side_effect=SystemExit("killed")):
            exit_code, report, printed, left = self.try_labs()
        self.assertEqual((exit_code, left), (2, []), printed)
        self.assertIn("ended without a result", report["summary"])

    def test_the_project_is_removed_when_the_run_stops_right_after_creating_it(self):
        def create_and_stop(server_url, name):
            create_project(server_url, name)
            raise KeyboardInterrupt

        with patch("netops_labs.labs.builder.create_project", side_effect=create_and_stop):
            exit_code, _report, _printed, left = self.try_labs()
        self.assertEqual((exit_code, left), (2, []))

    def test_only_removes_leftovers_of_the_same_owner(self):
        def add_projects(server):
            for name in ("NetOpsLabsTrial_home_old", "NetOpsLabsTrial_manual_other", "NetOpsLabs_vlan", "Eric"):
                create_project(server.url, name)

        arguments = [LAB, "--owner", "home", "--remove-leftovers"]
        exit_code, _report, printed, left = self.try_labs(arguments=arguments, before=add_projects)
        self.assertEqual(exit_code, 0, printed)
        self.assertEqual(left, ["NetOpsLabsTrial_manual_other", "NetOpsLabs_vlan", "Eric"])

    def test_leftovers_are_not_removed_for_the_default_owner(self):
        with contextlib.redirect_stderr(io.StringIO()) as printed, self.assertRaises(SystemExit):
            try_labs.main([LAB, "--server", "http://127.0.0.1:1", "--remove-leftovers"])
        self.assertIn("needs an --owner", printed.getvalue())

    def test_waits_while_somebody_else_builds_a_lab(self):
        started = []

        def other_build(server):
            project = create_project(server.url, "Other")["project_id"]
            node = server.respond("POST", f"/v2/projects/{project}/nodes", {"name": "R1"})

            def start_other(_seconds):
                started.append(len([p for p in server.respond("GET", "/v2/projects", None)]))
                node["status"] = "started"

            stack.enter_context(patch("tools.lab_runs.time.sleep", side_effect=start_other))

        with contextlib.ExitStack() as stack:
            exit_code, _report, printed, left = self.try_labs(before=other_build)
        self.assertEqual((exit_code, left), (0, ["Other"]), printed)
        self.assertIn("Looking whether a lab is being built in: Other", printed)
        self.assertEqual(started[0], 1, "the lab was created before the other one was ready")

    def wait_for_other_builds(self, builds, on_look=lambda: None, own_projects=()):
        """Look until there is no other build, on a clock of its own. Return the seconds and what was printed."""
        clock = SimpleNamespace(now=1000.0)
        with (
            patch("tools.lab_runs.time", SimpleNamespace(monotonic=lambda: clock.now)),
            contextlib.redirect_stdout(io.StringIO()) as printed,
        ):
            while builds.going_on(set(own_projects)):
                clock.now += lab_runs.SECONDS_BETWEEN_LOOKS
                on_look()
        return clock.now - 1000, printed.getvalue()

    def server_with_stopped_devices(self):
        server = FakeGns3Server(self.catalog)
        self.addCleanup(server.close)
        nodes = f"/v2/projects/{create_project(server.url, 'Eric')['project_id']}/nodes"
        server.respond("POST", nodes, {"name": "R1"})
        return server, nodes

    def test_waits_only_briefly_and_once_for_a_project_where_nothing_happens(self):
        server, nodes = self.server_with_stopped_devices()
        builds = lab_runs.OtherBuilds(server.url)
        self.assertEqual(self.wait_for_other_builds(builds)[0], lab_runs.SECONDS_WITHOUT_CHANGE)
        self.assertEqual(self.wait_for_other_builds(builds)[0], 0)
        server.respond("POST", nodes, {"name": "R2"})
        self.assertEqual(self.wait_for_other_builds(builds)[0], lab_runs.SECONDS_WITHOUT_CHANGE)

    def test_does_not_wait_for_its_own_labs(self):
        server, _nodes = self.server_with_stopped_devices()
        builds = lab_runs.OtherBuilds(server.url)
        self.assertEqual(self.wait_for_other_builds(builds, own_projects=["Eric"])[0], 0)

    def test_waits_for_a_build_as_long_as_it_makes_progress(self):
        server, nodes = self.server_with_stopped_devices()
        looks = []

        def build():
            looks.append(1)
            if len(looks) % 3 == 0 and len(looks) <= 30:
                server.respond("POST", nodes, {"name": f"R{len(looks)}"})

        seconds, _printed = self.wait_for_other_builds(lab_runs.OtherBuilds(server.url), build)
        self.assertEqual(seconds, 30 * lab_runs.SECONDS_BETWEEN_LOOKS + lab_runs.SECONDS_WITHOUT_CHANGE)

    def test_does_not_wait_for_ever(self):
        server, nodes = self.server_with_stopped_devices()
        builds = lab_runs.OtherBuilds(server.url)
        seconds, printed = self.wait_for_other_builds(builds, lambda: server.respond("POST", nodes, {"name": "again"}))
        self.assertEqual(seconds, lab_runs.SECONDS_FOR_OTHER_BUILDS)
        self.assertIn("still changing: Eric", printed)

    def test_waits_for_nobody_when_the_server_is_full_or_away(self):
        original = FakeGns3Server.respond

        def full(server, method, path, body):
            return [{"memory_usage_percent": 91.2}] if path == "/v2/computes" else original(server, method, path, body)

        with patch.object(FakeGns3Server, "respond", full):
            exit_code, report, _printed, _left = self.try_labs()
        self.assertEqual(exit_code, 2)
        self.assertIn("uses 91% of its memory", report["summary"])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(try_labs.main([LAB, "--server", "http://127.0.0.1:1"]), 2)


class AffectedLabsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = read_catalog(DEFAULT_CATALOG)

    def affected(self, *files):
        return try_labs.affected_labs(self.catalog, files)

    def test_a_lab_file_affects_its_lab(self):
        self.assertEqual(self.affected(f"catalogs/labs/{LAB}/lab.json"), ([LAB], []))

    def test_a_variant_does_not_affect_its_lab(self):
        self.assertEqual(self.affected(f"catalogs/labs/{LAB}/variant_iosv.json"), ([], [f"{LAB}_iosv"]))

    def test_a_lab_without_checks_is_reported(self):
        file = "catalogs/labs/ccna_na_access_vlan_wrong/config_changes.json"
        self.assertEqual(self.affected(file), ([], ["ccna_na_access_vlan_wrong"]))

    def test_a_topology_affects_the_labs_on_it(self):
        self.assertEqual(
            self.affected("catalogs/topologies/nat_edge_enterprise.json"), (["svc_nat_acl_wrong_source"], [])
        )

    def test_shared_code_affects_every_lab_with_checks(self):
        every_lab = try_labs.labs_with_checks(self.catalog)
        for file in ("config_templates/ios_router.j2", "netops_labs/settings.py", "netops_labs/workspace/writer.py"):
            self.assertEqual(self.affected(file), (every_lab, []), file)

    def test_pages_texts_and_removed_labs_affect_nothing(self):
        self.assertEqual(
            self.affected("web/src/app.css", "netops_labs/web/app.py", "README.md", "catalogs/labs/gone/lab.json"),
            ([], []),
        )


if __name__ == "__main__":
    unittest.main()
