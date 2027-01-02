import contextlib
import copy
import io
import itertools
import json
import os
import stat
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from support.fake_gns3 import FakeGns3Server
from support.lab_runs import LabRunInThisProcess
from support.scripted_lab import ANSWERS, ScriptedConsoles, scripted_consoles, scripted_devices
from support.simulated_devices import Device, SimulatedConsole

from netops_labs.catalog.checks_file import ChecksError, parse_checks
from netops_labs.catalog.loader import load_catalog
from netops_labs.catalog.scenarios import is_legacy_scenario
from netops_labs.catalog.storage import CatalogError, read_catalog
from netops_labs.consoles.commands import CommandError, LabConsoles, NoAnswer, answer_to
from netops_labs.gns3.client import create_project
from netops_labs.labs.trial import TrialFailed, apply_walkthrough, build_project, confirm_fault, confirm_solution
from netops_labs.paths import DEFAULT_CATALOG
from tools import lab_runs, try_labs
from tools.validate_catalog import CatalogValidator

LAB = "ccna_nf_interface_shutdown"
QUESTIONS_LAB = "ccna_wifi_wpa2_psk_mismatch"
# Has checks.json, but no walkthrough_steps, so --walkthrough must leave it out instead of building it.
NO_WALKTHROUGH_LAB = "ccna_auto_json_invalid"
NO_CHECKS_LAB = "arch_underlay_overlay_mapping_error"
WALKTHROUGH_ANSWERS = {
    LAB: {
        **ANSWERS[LAB],
        ("R1", "show interfaces Ethernet0/0"): (["Ethernet0/0 is administratively down"],) * 2,
        ("R1", "show ip route"): (["Gateway of last resort is not set"],) * 2,
    },
    QUESTIONS_LAB: {
        ("ANALYST_WS", "cat /root/ccna/api/wireless_notes.txt"): (["WLAN lab notes"],) * 2,
        ("ANALYST_WS", "cat /root/ccna/api/security_notes.txt"): (["WLAN security notes"],) * 2,
    },
}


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


class StopsAnswering:
    """Consoles whose devices stop answering, and say which build that was."""

    def __init__(self, consoles, reason):
        self._consoles = consoles
        self.reason = reason

    def ask(self, device, command):
        raise NoAnswer(f"{device} stopped answering: {self.reason}")

    def __getattr__(self, name):
        return getattr(self._consoles, name)


class LabTrialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(DEFAULT_CATALOG))
        for lab_id in try_labs.labs_with_checks(cls.catalog):
            cls.catalog["scenarios"][lab_id]["automatic_checks"]["settle_seconds"] = 0

    def try_labs(self, lab_id=LAB, arguments=(), over_telnet=False, problems=(), before=None,
                 recordings=None, walkthrough=False, rejected=None, consoles_for_build=None, enter_command=None,
                 **script):
        """Run the command against pretend devices. Return its exit code, results, output and leftover projects."""
        fixture = self.catalog
        if walkthrough and "automatic_checks" not in self.catalog["scenarios"][lab_id]:
            # The device simulator expects a solution; don't add checks to the actual trial.
            fixture = copy.deepcopy(self.catalog)
            fixture["scenarios"][lab_id]["automatic_checks"] = {"solution": []}
        with patch.dict(ANSWERS, WALKTHROUGH_ANSWERS if walkthrough else {}):
            devices = scripted_devices(fixture, lab_id, **script)
        if rejected:
            device, command, message = rejected
            run = devices[device].run

            def reject_one(line):
                return [message] if line == command else run(line)

            devices[device].run = reject_one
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
                builds = itertools.count(1)
                make_consoles = consoles_for_build or (lambda _build, lab_consoles: lab_consoles)
                stack.enter_context(patch(
                    "netops_labs.labs.trial.LabConsoles",
                    side_effect=lambda *_args, **_kwargs: make_consoles(next(builds), consoles),
                ))
                stack.enter_context(patch("netops_labs.labs.builder.push_cisco_configs", return_value=list(problems)))
                stack.enter_context(patch("netops_labs.labs.builder.push_endpoint_configs", return_value=[]))
                if walkthrough:
                    async def type_on_fake_device(_session, device, command):
                        if enter_command is not None:
                            answer = enter_command(device, command)
                            if answer is not None:
                                return answer
                        node = devices[device]
                        return "\n".join([f"{node.prompt}{command}", *node.run(command)])

                    stack.enter_context(patch("netops_labs.labs.replay._Session.enter", new=type_on_fake_device))
            if before:
                before(server)
            results = Path(temporary) / "results.json"
            mode = ["--walkthrough", "--recordings", str(recordings or Path(temporary, "recordings"))] if walkthrough else []
            exit_code = try_labs.main(
                ["--server", server.url, *mode, "--out", temporary, "--results", str(results), *(arguments or [lab_id])]
            )
            left = [project["name"] for project in server.respond("GET", "/v2/projects", None)]
            return exit_code, json.loads(results.read_text(encoding="utf-8")), printed.getvalue(), left

    def test_a_lab_that_stops_answering_is_retried_once_from_a_fresh_build(self):
        builds = []

        def stop_on_first(build, consoles):
            builds.append(build)
            return StopsAnswering(consoles, f"build {build}") if build == 1 else consoles

        with patch("netops_labs.labs.builder.create_project", wraps=create_project) as create:
            exit_code, report, printed, left = self.try_labs(consoles_for_build=stop_on_first)
        self.assertEqual((exit_code, left), (0, []), printed)
        self.assertEqual(builds, [1, 2])
        self.assertEqual(create.call_count, 2)
        result = report["labs"][0]
        self.assertEqual((result["passed"], result["tested"]), (True, True))
        self.assertIs(result["retried"], True)
        self.assertEqual(result["attempts"], 2)
        self.assertIn("A device stopped answering. R1 stopped answering: build 1", result["first_problem"])
        self.assertIn(f"{LAB}: retrying once from a fresh build \u2014 A device stopped answering", printed)
        self.assertEqual(report["summary"], "1 of 1 labs work, 1 lab retried")

    def test_a_lab_whose_checks_fail_is_not_retried(self):
        with patch("netops_labs.labs.builder.create_project", wraps=create_project) as create:
            exit_code, report, printed, left = self.try_labs(starts_solved=True)
        self.assertEqual((exit_code, left), (1, []), printed)
        self.assertEqual(create.call_count, 1)
        result = report["labs"][0]
        self.assertEqual((result["passed"], result["tested"]), (False, True))
        self.assertNotIn("retried", result)
        self.assertNotIn("attempts", result)
        self.assertNotIn("retrying", printed)
        self.assertEqual(report["summary"], f"1 of 1 labs failed: {LAB}")

    def test_a_lab_that_stops_answering_twice_is_built_twice_and_keeps_the_second_problem(self):
        builds = []

        def always_stops(build, consoles):
            builds.append(build)
            return StopsAnswering(consoles, f"build {build}")

        with patch("netops_labs.labs.builder.create_project", wraps=create_project) as create:
            exit_code, report, printed, left = self.try_labs(consoles_for_build=always_stops)
        self.assertEqual((exit_code, left), (1, []), printed)
        self.assertEqual(builds, [1, 2])
        self.assertEqual(create.call_count, 2)
        result = report["labs"][0]
        self.assertEqual((result["passed"], result["tested"]), (False, False))
        self.assertIs(result["retried"], True)
        self.assertEqual(result["attempts"], 2)
        self.assertIn("build 2", result["problem"])
        self.assertNotIn("build 1", result["problem"])
        self.assertIn("build 1", result["first_problem"])
        self.assertEqual(report["summary"], f"1 of 1 labs failed: {LAB}, 1 lab retried")

    def test_summary_counts_several_retried_labs(self):
        results = [
            {"lab": "one", "passed": True, "retried": True},
            {"lab": "two", "passed": True, "retried": True},
        ]
        self.assertEqual(try_labs.summarize(results, []), "2 of 2 labs work, 2 retried")

    def test_labs_pass_with_their_fault_and_solution(self):
        for lab_id in ANSWERS:
            with self.subTest(lab_id):
                exit_code, report, printed, left = self.try_labs(lab_id)
                self.assertEqual((exit_code, left), (0, []), printed)
                self.assertEqual(report["summary"], "1 of 1 labs work")
                self.assertEqual(set(report["labs"][0]), {"lab", "passed", "tested", "problem", "seconds"})

    def test_walkthrough_passes_after_checks_and_keeps_recording_after_removal(self):
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch("netops_labs.labs.trial.build_project", wraps=build_project) as build,
        ):
            folder = Path(temporary, "recordings")
            exit_code, report, printed, left = self.try_labs(walkthrough=True, recordings=folder)
            self.assertEqual((exit_code, left), (0, []), printed)
            self.assertEqual(report["summary"], "1 of 1 labs work")
            self.assertIs(report["labs"][0]["walkthrough"], True)
            self.assertNotIn("rejected", report["labs"][0])
            build.assert_called_once()
            self.assertLess(printed.index("looking for the fault"), printed.index("replaying the walkthrough"))
            self.assertLess(printed.index("replaying the walkthrough"), printed.index("checking the solved lab"))
            recording = (folder / f"{LAB}.txt").read_text(encoding="utf-8")
            self.assertIn("Look at the router's interfaces", recording)
            self.assertIn("R1#show interfaces Ethernet0/0", recording)
            self.assertIn("Ethernet0/0 is administratively down", recording)
            self.assertIn("Prove that it's fixed", recording)
            self.assertFalse((folder / f"{LAB}.first.txt").exists())

    def test_a_retried_walkthrough_keeps_both_recordings(self):
        builds = []

        def count_builds(build, consoles):
            builds.append(build)
            return consoles

        def stop_on_first_build(device, command):
            if len(builds) == 1 and command == "show interfaces Ethernet0/0":
                raise NoAnswer("R1 went quiet")
            return None

        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary, "recordings")
            exit_code, report, printed, left = self.try_labs(
                walkthrough=True,
                recordings=folder,
                consoles_for_build=count_builds,
                enter_command=stop_on_first_build,
            )
            self.assertEqual((exit_code, left), (0, []), printed)
            self.assertEqual(builds, [1, 2])
            result = report["labs"][0]
            self.assertEqual((result["passed"], result["tested"]), (True, True))
            self.assertIs(result["retried"], True)
            self.assertEqual(result["attempts"], 2)
            first = folder / f"{LAB}.first.txt"
            retry = folder / f"{LAB}.txt"
            first_text = first.read_text(encoding="utf-8")
            retry_text = retry.read_text(encoding="utf-8")
            self.assertIn("Look at the router's interfaces", first_text)
            self.assertIn("R1#show ip interface brief", first_text)
            self.assertIn("[no answer]", first_text)
            self.assertIn("R1 went quiet", first_text)
            self.assertNotIn("Prove that it's fixed", first_text)
            self.assertIn("Prove that it's fixed", retry_text)
            self.assertNotIn("R1 went quiet", retry_text)
            self.assertEqual(stat.S_IMODE(first.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(retry.stat().st_mode), 0o600)

    def test_keep_first_recording_moves_only_a_file_written_by_this_attempt(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            recording = folder / f"{LAB}.txt"
            started = time.time()
            self.assertIsNone(try_labs.keep_first_recording(folder, LAB, started))
            recording.write_text("stale answers\n", encoding="utf-8")
            os.utime(recording, (started - 60, started - 60))
            self.assertIsNone(try_labs.keep_first_recording(folder, LAB, started))
            self.assertTrue(recording.exists())
            os.utime(recording, (started + 1, started + 1))
            kept = try_labs.keep_first_recording(folder, LAB, started)
            self.assertEqual(kept, folder / f"{LAB}.first.txt")
            self.assertFalse(recording.exists())
            self.assertEqual(kept.read_text(encoding="utf-8"), "stale answers\n")
            os.symlink(kept, recording)
            self.assertIsNone(try_labs.keep_first_recording(folder, LAB, started))
            self.assertTrue(recording.is_symlink())

    def test_rejected_walkthrough_command_fails_even_when_checks_pass(self):
        command = "ping 10.12.12.2"
        message = "% Invalid input detected at '^' marker."
        exit_code, report, printed, left = self.try_labs(walkthrough=True, rejected=("R1", command, message))
        self.assertEqual((exit_code, left), (1, []), printed)
        self.assertEqual(report["summary"], f"1 of 1 labs failed: {LAB}")
        self.assertIn("[found] PC1 reaches PC2", printed.split("checking the solved lab", 1)[1])
        result = report["labs"][0]
        self.assertTrue(result["tested"])
        self.assertFalse(result["passed"])
        self.assertTrue(result["walkthrough"])
        self.assertEqual(result["rejected"], [{"device": "R1", "command": command, "message": message}])
        for detail in ("R1", command, message):
            self.assertIn(detail, result["problem"])

    def test_walkthrough_still_requires_checks_to_pass(self):
        exit_code, report, printed, left = self.try_labs(walkthrough=True, can_be_solved=False)
        self.assertEqual((exit_code, left), (1, []), printed)
        self.assertIn("The solution does not solve the lab", report["labs"][0]["problem"])
        self.assertNotIn("rejected", report["labs"][0])

    def test_named_questions_only_lab_replays_without_checks(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary, "recordings")
            exit_code, report, printed, left = self.try_labs(QUESTIONS_LAB, walkthrough=True, recordings=folder)
            self.assertEqual((exit_code, left), (0, []), printed)
            self.assertTrue(report["labs"][0]["walkthrough"])
            self.assertNotIn("looking for the fault", printed)
            self.assertNotIn("checking the solved lab", printed)
            recording = (folder / f"{QUESTIONS_LAB}.txt").read_text(encoding="utf-8")
            self.assertIn("Read the WLAN notes", recording)
            self.assertIn("WLAN lab notes", recording)
            self.assertIn("WLAN security notes", recording)

    def test_walkthrough_refuses_named_lab_without_walkthrough_before_contacting_server(self):
        catalog = copy.deepcopy(self.catalog)
        del catalog["scenarios"][LAB]["walkthrough_steps"]
        with (
            patch("tools.try_labs.load_catalog", return_value=catalog),
            patch("tools.try_labs.check_server") as check_server,
            contextlib.redirect_stderr(io.StringIO()) as printed,
            self.assertRaises(SystemExit) as error,
        ):
            try_labs.main(["--server", "http://127.0.0.1:1", "--walkthrough", LAB])
        self.assertEqual(error.exception.code, 2)
        self.assertIn(f"no walkthrough: {LAB}", printed.getvalue())
        check_server.assert_not_called()

    def test_named_lab_without_a_walkthrough_still_fails_before_anything_starts(self):
        with (
            patch("tools.try_labs.load_catalog", return_value=copy.deepcopy(self.catalog)),
            patch("tools.try_labs.check_server") as check_server,
            contextlib.redirect_stderr(io.StringIO()) as printed,
            self.assertRaises(SystemExit) as error,
        ):
            try_labs.main(["--server", "http://127.0.0.1:1", "--walkthrough", NO_WALKTHROUGH_LAB])
        self.assertEqual(error.exception.code, 2)
        self.assertIn(f"no walkthrough: {NO_WALKTHROUGH_LAB}", printed.getvalue())
        check_server.assert_not_called()

    def plan(self, arguments):
        """Run the command with the server stubbed out, pretending every lab passes.

        Return the exit code, the labs it would build, the report and the output.
        """
        tried = []

        def pretend(_options, _catalog, lab_ids, results):
            tried.extend(lab_ids)
            results.extend({"lab": lab_id, "passed": True} for lab_id in lab_ids)

        with tempfile.TemporaryDirectory() as temporary:
            results = Path(temporary, "results.json")
            with (
                contextlib.redirect_stdout(io.StringIO()) as printed,
                patch("tools.try_labs.load_catalog", return_value=copy.deepcopy(self.catalog)),
                patch("tools.try_labs.check_server"),
                patch("tools.try_labs.try_side_by_side", side_effect=pretend),
            ):
                exit_code = try_labs.main([
                    "--server", "http://127.0.0.1:1", "--recordings", str(Path(temporary, "recordings")),
                    "--results", str(results), *arguments,
                ])
            return exit_code, tried, json.loads(results.read_text(encoding="utf-8")), printed.getvalue()

    def test_all_walkthrough_leaves_out_the_labs_that_have_no_walkthrough(self):
        checked = try_labs.labs_with_checks(self.catalog)
        labs = self.catalog["scenarios"]
        walkthrough = sorted(lab_id for lab_id in checked if labs[lab_id].get("walkthrough_steps"))
        without = sorted(lab_id for lab_id in checked if not labs[lab_id].get("walkthrough_steps"))
        exit_code, tried, report, printed = self.plan(["--all", "--walkthrough"])
        self.assertEqual(exit_code, 0, printed)
        # The lab the review named, plus its twelve siblings and the two NX-OS labs from #295.
        self.assertIn(NO_WALKTHROUGH_LAB, without)
        self.assertEqual(report["without_walkthrough"], without)
        self.assertEqual(sorted(tried), walkthrough)
        for lab_id in without:
            self.assertNotIn(lab_id, tried)
        self.assertIn(f"Without a walkthrough: {', '.join(without)}", printed)
        self.assertEqual(
            report["summary"], f"{len(walkthrough)} of {len(walkthrough)} labs work. {len(without)} without a walkthrough"
        )
        self.assertEqual(report["without_checks"], [])

    def test_changed_files_walkthrough_reports_labs_it_cannot_replay_and_keeps_a_lab_in_one_list(self):
        with tempfile.TemporaryDirectory() as temporary:
            changed = Path(temporary, "changed.txt")
            changed.write_text(
                "\n".join(
                    f"catalogs/labs/{lab_id}/lab.json" for lab_id in (LAB, NO_WALKTHROUGH_LAB, NO_CHECKS_LAB)
                )
                + "\n",
                encoding="utf-8",
            )
            exit_code, tried, report, printed = self.plan(["--changed-files", str(changed), "--walkthrough"])
        self.assertEqual(exit_code, 0, printed)
        self.assertEqual(tried, [LAB])
        self.assertEqual(report["without_walkthrough"], [NO_WALKTHROUGH_LAB])
        self.assertEqual(report["without_checks"], [NO_CHECKS_LAB])
        self.assertIn(f"Without a walkthrough: {NO_WALKTHROUGH_LAB}", printed)
        self.assertIn(f"Changed, but without checks: {NO_CHECKS_LAB}", printed)
        self.assertEqual(report["summary"], "1 of 1 labs work. 1 changed without checks. 1 without a walkthrough")

    def test_changed_files_walkthrough_reports_a_lab_without_a_walkthrough_built_nowhere(self):
        with (
            tempfile.TemporaryDirectory() as temporary,
            patch("netops_labs.labs.trial.build_project", wraps=build_project) as build,
        ):
            changed = Path(temporary, "changed.txt")
            changed.write_text(
                f"catalogs/labs/{LAB}/lab.json\ncatalogs/labs/{NO_WALKTHROUGH_LAB}/lab.json\n", encoding="utf-8"
            )
            exit_code, report, printed, left = self.try_labs(
                walkthrough=True, arguments=["--changed-files", str(changed)]
            )
            self.assertEqual((exit_code, left), (0, []), printed)
            build.assert_called_once()
            self.assertEqual([result["lab"] for result in report["labs"]], [LAB])
            self.assertEqual(report["without_walkthrough"], [NO_WALKTHROUGH_LAB])
            self.assertEqual(report["without_checks"], [])
            self.assertIn(f"Without a walkthrough: {NO_WALKTHROUGH_LAB}", printed)
            self.assertLess(printed.index("Without a walkthrough: "), printed.index("replaying the walkthrough"))

    def test_the_lab_selection_without_a_walkthrough_is_unchanged(self):
        checked = try_labs.labs_with_checks(self.catalog)
        exit_code, tried, report, printed = self.plan(["--all"])
        self.assertEqual(exit_code, 0, printed)
        self.assertEqual(sorted(tried), sorted(checked))
        self.assertEqual(report["without_walkthrough"], [])
        self.assertNotIn("Without a walkthrough", printed)
        self.assertEqual(report["summary"], f"{len(checked)} of {len(checked)} labs work")
        with tempfile.TemporaryDirectory() as temporary:
            changed = Path(temporary, "changed.txt")
            changed.write_text(f"catalogs/labs/{NO_WALKTHROUGH_LAB}/lab.json\n", encoding="utf-8")
            exit_code, tried, report, printed = self.plan(["--changed-files", str(changed)])
        self.assertEqual(exit_code, 0, printed)
        self.assertIn(NO_WALKTHROUGH_LAB, tried)
        self.assertEqual(report["without_walkthrough"], [])
        self.assertNotIn("Without a walkthrough", printed)

    def test_results_json_is_private_to_its_owner(self):
        with tempfile.TemporaryDirectory() as temporary:
            changed = Path(temporary, "changed.txt")
            changed.write_text("docs/LEARNING_SITE.md\n", encoding="utf-8")
            results = Path(temporary, "results.json")
            with (
                contextlib.redirect_stdout(io.StringIO()),
                patch("tools.try_labs.load_catalog", return_value=copy.deepcopy(self.catalog)),
                patch("tools.try_labs.check_server") as check_server,
            ):
                exit_code = try_labs.main(
                    ["--server", "http://127.0.0.1:1", "--changed-files", str(changed), "--results", str(results)]
                )
            self.assertEqual(exit_code, 0)
            check_server.assert_not_called()
            self.assertEqual(stat.S_IMODE(results.stat().st_mode), 0o600)

    def test_recordings_folder_inside_the_repository_is_refused(self):
        root = try_labs.repo_root()
        with (
            contextlib.redirect_stderr(io.StringIO()) as printed,
            self.assertRaises(SystemExit) as error,
        ):
            try_labs.main(
                ["--server", "http://127.0.0.1:1", "--walkthrough", "--recordings", str(Path(root, "recordings")), LAB]
            )
        self.assertEqual(error.exception.code, 2)
        self.assertIn("--recordings cannot be inside the repository", printed.getvalue())

    def test_recordings_folder_inside_the_current_directory_is_refused(self):
        self.assertIsNotNone(try_labs.recordings_folder_problem(Path.cwd() / "recordings"))

    def test_default_recordings_folder_is_outside_the_checkout(self):
        root = try_labs.repo_root().resolve()
        default = try_labs.DEFAULT_RECORDINGS.resolve()
        self.assertNotEqual(default, root)
        self.assertNotIn(root, default.parents)
        self.assertTrue(str(default).endswith(".local/state/netops-labs/recordings"))
        options = try_labs.build_parser().parse_args(["--server", "http://127.0.0.1:1", "--walkthrough", LAB])
        self.assertIsNone(options.recordings)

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

    def test_one_lost_answer_of_a_working_part_is_asked_again(self):
        checks = self.catalog["scenarios"][LAB]["automatic_checks"]
        working = next(check for check in checks["checks"] if check["passes_at_start"])
        for lost, passes in ((1, True), (3, False)):
            consoles = ScriptedConsoles(scripted_devices(self.catalog, LAB))
            ask = consoles.ask
            asked = itertools.count()

            def lose_some(device, command):
                # The first time is before the quiet wait. The answers after it go missing.
                if (device, command) == (working["device"], working["command"]) and 0 < next(asked) <= lost:
                    return "no answer"
                return ask(device, command)

            consoles.ask = lose_some
            with (
                self.subTest(lost=lost),
                patch("netops_labs.labs.trial.time.sleep"),
                contextlib.redirect_stdout(io.StringIO()) as printed,
            ):
                if passes:
                    confirm_fault(consoles, checks)
                else:
                    with self.assertRaisesRegex(TrialFailed, "worked and then stopped"):
                        confirm_fault(consoles, checks)
                self.assertIn(f"Worked before, not now: {working['title']}", printed.getvalue())

    def test_waits_at_most_half_a_minute_before_looking_at_the_fault_again(self):
        for settle_seconds, waited in ((10, 10), (360, 30)):
            checks = {**self.catalog["scenarios"][LAB]["automatic_checks"], "settle_seconds": settle_seconds}
            with (
                patch("netops_labs.labs.trial.time.sleep") as sleep,
                contextlib.redirect_stdout(io.StringIO()),
            ):
                confirm_fault(ScriptedConsoles(scripted_devices(self.catalog, LAB)), checks)
            sleep.assert_called_once_with(waited)

    def test_a_full_wait_waits_all_of_the_settle_time(self):
        checks = {**self.catalog["scenarios"][LAB]["automatic_checks"], "settle_seconds": 360}
        with patch("netops_labs.labs.trial.time.sleep") as sleep, contextlib.redirect_stdout(io.StringIO()):
            confirm_fault(ScriptedConsoles(scripted_devices(self.catalog, LAB)), checks, full_wait=True)
        sleep.assert_called_once_with(360)
        with patch("netops_labs.labs.trial._wait_for_all") as wait_for_all:
            confirm_solution(None, {"settle_seconds": 360, "checks": []}, full_wait=True)
        self.assertEqual(wait_for_all.call_args.args[2], 3 * 360)

    def test_a_shorter_wait_does_not_take_time_from_the_solution(self):
        with patch("netops_labs.labs.trial._wait_for_all") as wait_for_all:
            confirm_solution(None, {"settle_seconds": 360, "checks": []})
        self.assertEqual(wait_for_all.call_args.args[2], 3 * 360 + 330)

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

    def test_silent_walkthrough_is_not_tested_and_recording_survives_removal(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary) / "recordings"
            steps = [{"title": "Replay", "command_groups": [{
                "devices": ["R1"], "commands": ["show ip interface brief", "show clock"],
            }]}]

            def apply(consoles, _checks):
                async def enter(_session, device, command):
                    if command == "show clock":
                        raise NoAnswer("R1 went quiet")
                    return consoles.enter(device, [command])

                with patch("netops_labs.labs.replay._Session.enter", new=enter):
                    apply_walkthrough(consoles, LAB, steps, folder)

            with patch("netops_labs.labs.trial.apply_solution", side_effect=apply):
                exit_code, report, _printed, left = self.try_labs()
            self.assertEqual((exit_code, left), (1, []))
            self.assertFalse(report["labs"][0]["tested"])
            self.assertIn("A device stopped answering", report["labs"][0]["problem"])
            text = (folder / f"{LAB}.txt").read_text(encoding="utf-8")
            self.assertIn("administratively down", text)
            self.assertIn("[no answer]", text)
            self.assertNotIn("[problem]", text)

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
        with patch("netops_labs.labs.sharing.SECONDS_WITHOUT_SIGN", 0):
            exit_code, _report, printed, left = self.try_labs(arguments=arguments, before=add_projects)
        self.assertEqual(exit_code, 0, printed)
        self.assertEqual(left, ["NetOpsLabsTrial_manual_other", "NetOpsLabs_vlan", "Eric"])

    def test_leftovers_are_not_removed_for_the_default_owner(self):
        with contextlib.redirect_stderr(io.StringIO()) as printed, self.assertRaises(SystemExit):
            try_labs.main([LAB, "--server", "http://127.0.0.1:1", "--remove-leftovers"])
        self.assertIn("needs an --owner", printed.getvalue())

    def test_does_not_start_when_the_server_is_full_or_away(self):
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
        labs = self.catalog["scenarios"]
        unchecked = next(
            name for name, lab in labs.items() if not is_legacy_scenario(name, lab) and "automatic_checks" not in lab
        )
        self.assertEqual(self.affected(f"catalogs/labs/{unchecked}/lab.json"), ([], [unchecked]))

    def test_a_topology_affects_the_labs_on_it(self):
        self.assertEqual(
            self.affected("catalogs/topologies/nat_edge_enterprise.json"), (
                ["svc_edge_default_route_wrong", "svc_nat_acl_wrong_source", "svc_nat_inside_outside_reversed",
                 "svc_static_nat_wrong_inside_local"],
                [],
            )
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


class SummaryTests(unittest.TestCase):
    def test_the_wording_without_a_walkthrough_list_is_unchanged(self):
        worked = [{"lab": "a", "passed": True}]
        self.assertEqual(try_labs.summarize(worked, []), "1 of 1 labs work")
        self.assertEqual(try_labs.summarize(worked, ["b"]), "1 of 1 labs work. 1 changed without checks")
        self.assertEqual(try_labs.summarize([], []), "No lab with checks is affected")
        self.assertEqual(try_labs.summarize([{"lab": "a", "passed": False}], ["b"]), "1 of 1 labs failed: a")

    def test_labs_without_a_walkthrough_are_counted_last(self):
        worked = [{"lab": "a", "passed": True}]
        self.assertEqual(
            try_labs.summarize(worked, ["b"], ["c", "d"]),
            "1 of 1 labs work. 1 changed without checks. 2 without a walkthrough",
        )
        self.assertEqual(
            try_labs.summarize([{"lab": "a", "passed": False}], [], ["c"]),
            "1 of 1 labs failed: a. 1 without a walkthrough",
        )


if __name__ == "__main__":
    unittest.main()
