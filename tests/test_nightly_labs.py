import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests
from support.fake_gns3 import FakeGns3Server
from support.scripted_lab import ScriptedConsoles, scripted_devices

from netops_labs.catalog.loader import load_catalog
from netops_labs.consoles.commands import NoAnswer
from netops_labs.gns3.client import create_project
from tools import nightly_labs, try_labs
from tools.try_labs import CannotTry

LABS = ["one", "two", "three", "four", "five"]


class Clock:
    """Time that passes only when a lab is tried or the run waits."""

    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class NightTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.state = Path(temporary.name) / "state"
        self.clock = Clock()
        self.outcomes = {}
        self.tried = []
        self.check_server = lambda *_: None
        self.projects = []
        self.removed = []

    def request(self, method, _server, path):
        self.assertEqual((method, path), ("GET", "/v2/projects"))
        return [{"name": name, "project_id": f"id of {name}"} for name in self.projects]

    def try_one(self, _options, _catalog, lab_id, name):
        self.assertIn(name, (self.state / "project-in-progress.json").read_text(encoding="utf-8"))
        self.tried.append(lab_id)
        self.clock.now += 600
        print(f"log of {lab_id}")
        outcome = self.outcomes.get(lab_id, "")
        if isinstance(outcome, BaseException):
            raise outcome
        return {"passed": not outcome, "tested": outcome != "no answer", "problem": outcome}

    def run_night(self, minutes=600, owner="night"):
        """Return the exit code, the labs that were tried, and the summary."""
        self.tried = []
        catalog = {"scenarios": {lab_id: {"automatic_checks": {}} for lab_id in LABS} | {"unchecked": {}}}
        with (
            patch.object(nightly_labs, "load_catalog", return_value=catalog),
            patch.object(nightly_labs, "apply_template_overrides"),
            patch.object(nightly_labs, "time", self.clock),
            patch.object(nightly_labs.signal, "signal"),
            patch.object(try_labs, "check_server", side_effect=self.check_server),
            patch.object(nightly_labs, "request_json", side_effect=self.request),
            patch.object(nightly_labs, "delete_project", side_effect=lambda _server, key: self.removed.append(key)),
            patch.object(try_labs, "wait_for_other_builds"),
            patch.object(try_labs, "try_one", side_effect=self.try_one),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            arguments = ["--server", "http://gns3", "--owner", owner, "--minutes", str(minutes)]
            exit_code = nightly_labs.main([*arguments, "--state", str(self.state)])
        return exit_code, self.tried, (self.state / "summary.md").read_text(encoding="utf-8")

    def logs(self):
        return sorted(file.name for file in (self.state / "logs").iterdir())

    def test_carries_on_after_a_failure_and_keeps_only_its_log(self):
        self.outcomes = {"two": "The fault has no effect | really", "three": "no answer"}
        exit_code, tried, summary = self.run_night()
        self.assertEqual((exit_code, tried), (try_labs.FAILED, LABS))
        self.assertEqual(self.logs(), ["three.log", "two.log"])
        self.assertIn("log of two", (self.state / "logs" / "two.log").read_text(encoding="utf-8"))
        self.assertIn("**This run: 3 labs work, 1 failed, 1 not tested.** Every lab with checks was tried.", summary)
        self.assertIn("3 work, 1 failed, 1 not tested. Another 1 labs have no checks", summary)
        self.assertIn(r"| failed | ", summary)
        self.assertIn(r"The fault has no effect \| really", summary)
        self.assertRegex(summary, r"\| `three` \| not tested \| .* \| no answer \|")
        self.outcomes = {}
        exit_code, _tried, summary = self.run_night()
        self.assertEqual((exit_code, self.logs()), (try_labs.PASSED, []))
        self.assertNotIn("| Lab |", summary)

    def test_goes_on_the_next_night_where_it_stopped(self):
        # 25 minutes: the second lab still fits, because a new lab counts as 15 and each one took 10.
        exit_code, tried, summary = self.run_night(minutes=25)
        self.assertEqual((exit_code, tried), (try_labs.PASSED, ["one", "two"]))
        self.assertIn("The time was up.", summary)
        self.assertIn("2 work, 0 failed, 3 not tested", summary)
        self.clock_moves_on()
        self.assertEqual(self.run_night(minutes=25)[1], ["three", "four"])
        self.clock_moves_on()
        # The known 10 minutes of a lab count from now on.
        self.assertEqual(self.run_night(minutes=25)[1], ["five", "one"])

    def clock_moves_on(self):
        """Put the tries so far a day back, because the file only knows seconds."""
        file = self.state / "state.json"
        state = json.loads(file.read_text(encoding="utf-8"))
        for number, lab_id in enumerate(sorted(state, key=lambda lab: (state[lab]["tried_at"], LABS.index(lab)))):
            state[lab_id]["tried_at"] = f"2020-01-01T00:00:{number:02}+00:00"
        file.write_text(json.dumps(state), encoding="utf-8")

    def test_waits_for_a_busy_server_but_not_after_the_time_is_up(self):
        answers = iter([CannotTry("91% of its memory"), CannotTry("91% of its memory")])

        def busy_twice(*_):
            for problem in answers:
                raise problem

        self.check_server = busy_twice
        self.assertEqual(self.run_night()[:2], (try_labs.PASSED, LABS))

        def always_busy(*_):
            raise CannotTry("91% of its memory")

        self.check_server = always_busy
        start = self.clock.now
        exit_code, tried, summary = self.run_night(minutes=60)
        self.assertEqual((exit_code, tried), (try_labs.NOT_TRIED, []))
        self.assertLessEqual(self.clock.now - start, 3600)
        ending = "The time was up while waiting for the server. 91% of its memory"
        self.assertIn(f"**This run: no lab was tried.** {ending}", summary)

    def test_stops_when_several_labs_in_a_row_cannot_be_tried(self):
        self.outcomes = {lab_id: CannotTry("no server") for lab_id in LABS}
        exit_code, tried, summary = self.run_night()
        self.assertEqual((exit_code, tried), (try_labs.NOT_TRIED, LABS[:3]))
        self.assertIn("3 labs in a row could not be tested", summary)

    def test_a_stopped_run_keeps_its_results(self):
        self.outcomes = {"three": KeyboardInterrupt()}
        exit_code, _tried, summary = self.run_night()
        self.assertEqual(exit_code, try_labs.FAILED)
        self.assertIn("2 labs work, 0 failed, 1 not tested.** The run was stopped.", summary)
        # It gets one more try right away. Then the others come first.
        self.clock_moves_on()
        _exit_code, tried, summary = self.run_night()
        self.assertEqual(tried, ["three"])
        self.assertIn("2 work, 0 failed, 3 not tested", summary)
        self.clock_moves_on()
        self.assertEqual(self.run_night()[1], ["four", "five", "one", "two", "three"])

    def test_a_lab_that_worked_before_does_not_count_as_working_when_it_is_cut_off(self):
        self.run_night()
        self.outcomes = {"one": KeyboardInterrupt()}
        exit_code, _tried, summary = self.run_night()
        self.assertEqual(exit_code, try_labs.NOT_TRIED)
        self.assertIn("4 work, 0 failed, 1 not tested", summary)

    def test_after_a_crash_removes_only_the_project_that_was_in_progress(self):
        self.outcomes = {"one": SystemError("as if the process was killed")}
        with self.assertRaises(SystemError):
            self.run_night()
        ours = json.loads((self.state / "project-in-progress.json").read_text(encoding="utf-8"))["project"]
        self.projects = ["Eric", "NetOpsLabsTrial_night_one_by_hand", ours, "NetOpsLabsTrial_home_one"]
        self.outcomes = {}
        exit_code, tried, summary = self.run_night()
        self.assertEqual((exit_code, tried), (try_labs.PASSED, LABS))
        self.assertEqual(self.removed, [f"id of {ours}"])
        self.assertFalse((self.state / "project-in-progress.json").exists())
        self.assertIn("NetOpsLabsTrial_night_one_by_hand", summary)

    def test_a_crash_is_reported_if_there_is_no_time_to_try_again(self):
        self.outcomes = {"one": SystemError("as if the process was killed")}
        with self.assertRaises(SystemError):
            self.run_night()
        exit_code, tried, summary = self.run_night(minutes=1)
        self.assertEqual((exit_code, tried), (try_labs.NOT_TRIED, []))
        self.assertIn("| not tested | ", summary)
        self.assertIn("An earlier run ended in the middle of this lab.", summary)
        self.assertFalse((self.state / "project-in-progress.json").exists())

    def test_needs_an_owner_of_its_own(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.run_night(owner=try_labs.DEFAULT_OWNER)


class NightOnPretendServerTests(unittest.TestCase):
    def test_builds_and_removes_its_lab_and_leaves_other_projects_alone(self):
        exit_code, left, printed, _summary = self.run_night()
        self.assertEqual((exit_code, left), (0, self.OTHERS), printed)

    def run_until_the_alarm(self, minutes):
        clock = Clock()

        def stay_at_work(*_):
            clock.sleep(minutes * 60)
            nightly_labs.signal.raise_signal(nightly_labs.signal.SIGALRM)

        with (
            patch.object(nightly_labs, "time", clock),
            patch("netops_labs.labs.trial.confirm_fault", side_effect=stay_at_work),
        ):
            return self.run_night()

    def test_stops_in_the_middle_of_a_lab_when_the_time_is_up(self):
        exit_code, left, printed, summary = self.run_until_the_alarm(minutes=60)
        self.assertEqual((exit_code, left), (2, self.OTHERS), printed)
        self.assertIn("0 labs work, 0 failed, 1 not tested.** The time was up.", summary)

    def test_a_lab_that_hangs_is_given_up_and_the_run_goes_on(self):
        exit_code, left, printed, summary = self.run_until_the_alarm(minutes=45)
        self.assertEqual((exit_code, left), (2, self.OTHERS), printed)
        self.assertIn("1 not tested.** Every lab with checks was tried.", summary)
        self.assertIn("It was given up after 45 minutes.", summary)

    def test_removes_the_lab_also_when_its_own_clean_up_is_interrupted(self):
        with patch("netops_labs.labs.trial._remove", side_effect=KeyboardInterrupt):
            exit_code, left, printed, summary = self.run_night()
        self.assertEqual((exit_code, left), (2, self.OTHERS), printed)
        self.assertIn("The run was stopped.", summary)

    def test_a_device_that_stops_answering_is_not_tested(self):
        with patch.object(ScriptedConsoles, "_type", side_effect=NoAnswer("R1: connection refused")):
            exit_code, left, _printed, summary = self.run_night()
        self.assertEqual((exit_code, left), (2, self.OTHERS))
        self.assertIn("0 labs work, 0 failed, 1 not tested", summary)

    def test_a_server_that_goes_away_while_it_builds_is_not_tested(self):
        def go_away(*_args, **_options):
            try:
                raise requests.ConnectionError("refused")
            except requests.ConnectionError as exc:
                raise SystemExit(2) from exc

        with patch("netops_labs.labs.builder.create_links", side_effect=go_away):
            exit_code, left, _printed, summary = self.run_night()
        self.assertEqual((exit_code, left), (2, self.OTHERS))
        self.assertIn("The GNS3 server stopped answering", summary)

    OTHERS = ["NetOpsLabsTrial_night_by_hand", "NetOpsLabsTrial_home_other", "Eric"]

    def run_night(self):
        """Return the exit code, the projects that are left, the output and the summary."""
        lab_id = "ccna_nf_interface_shutdown"
        catalog = load_catalog(None)
        for other in try_labs.labs_with_checks(catalog):
            if other != lab_id:
                del catalog["scenarios"][other]["automatic_checks"]
        catalog["scenarios"][lab_id]["automatic_checks"]["settle_seconds"] = 0
        consoles = ScriptedConsoles(scripted_devices(catalog, lab_id))
        with (
            tempfile.TemporaryDirectory() as temporary,
            FakeGns3Server(catalog) as server,
            contextlib.redirect_stdout(io.StringIO()) as printed,
            patch.object(nightly_labs, "load_catalog", return_value=catalog),
            patch("netops_labs.labs.trial.SECONDS_BETWEEN_ROUNDS", 0),
            patch("netops_labs.labs.trial.LabConsoles", return_value=consoles),
            patch("netops_labs.labs.builder.push_cisco_configs", return_value=[]),
            patch("netops_labs.labs.builder.push_endpoint_configs", return_value=[]),
        ):
            for name in self.OTHERS:
                create_project(server.url, name)
            arguments = ["--server", server.url, "--owner", "night", "--minutes", "60", "--out", temporary]
            exit_code = nightly_labs.main([*arguments, "--state", f"{temporary}/state"])
            left = [project["name"] for project in server.respond("GET", "/v2/projects", None)]
            summary = Path(temporary, "state", "summary.md").read_text(encoding="utf-8")
        return exit_code, left, printed.getvalue(), summary


if __name__ == "__main__":
    unittest.main()
