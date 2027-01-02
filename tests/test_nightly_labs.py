import argparse
import contextlib
import io
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import requests
from support.fake_gns3 import FakeGns3Server
from support.lab_runs import LabRunInThisProcess
from support.scripted_lab import ScriptedConsoles, scripted_devices

from netops_labs.catalog.loader import load_catalog
from netops_labs.consoles.commands import NoAnswer
from netops_labs.gns3.client import create_project
from tools import lab_runs, nightly_labs, try_labs
from tools.lab_runs import CannotTry

LABS_WITH_CHECKS = ["ccna_nf_interface_shutdown", "svc_nat_acl_wrong_source"]
LABS = ["one", "two", "three", "four", "five"]
GIGABYTE = 1024**3


class Clock:
    """Time that passes only when the run waits."""

    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class PretendRun:
    """A lab that takes 10 minutes: one until its devices exist, and two more until they have started."""

    SECONDS = 600

    def __init__(self, night, lab_id, name, log):
        self.night, self.lab_id, self.name, self.log = night, lab_id, name, log
        self.started = night.clock.now
        self.news = self.ending = None
        self.stopped_because = ""
        log.write_text(f"log of {lab_id}", encoding="utf-8")

    @property
    def is_creating(self):
        return self.night.clock.now - self.started < 60

    @property
    def is_starting(self):
        return self.night.clock.now - self.started < 180

    def read_news(self):
        outcome = self.night.outcomes.get(self.lab_id, "")
        if outcome == "hangs" or self.ending or self.night.clock.now - self.started < self.SECONDS:
            return
        if isinstance(outcome, KeyboardInterrupt):
            raise outcome
        if isinstance(outcome, CannotTry):
            self.ending = ("cannot try", str(outcome))
        else:
            self.ending = (
                "result",
                {"passed": not outcome, "tested": outcome != "no answer", "problem": outcome},
            )

    def stop(self, because):
        self.stopped_because = self.stopped_because or because
        self.ending = ("stopped", None)

    def close(self):
        pass


class NightTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.state = Path(temporary.name) / "state"
        self.clock = Clock()
        self.outcomes = {}
        self.projects = []
        self.removed = []
        self.check_server = lambda *_: None
        self.free_gigabytes = 1000
        self.settle_seconds = {}

    def start(self, _options, _catalog, lab_id, name, log):
        self.assertFalse([run.lab_id for run in self.running if run.is_creating and not run.ending], "created together")
        run = PretendRun(self, lab_id, name, log)
        self.running = [*(run for run in self.running if not run.ending), run]
        self.most_starting = max(self.most_starting, sum(run.is_starting for run in self.running))
        self.most_at_once = max(self.most_at_once, len(self.running))
        self.tried.append(lab_id)
        return run

    def request(self, _method, _server, path):
        if path == "/v2/statistics":
            # A lab takes its 10 GB when its devices have started.
            free = self.free_gigabytes - 10 * sum(not run.is_starting and not run.ending for run in self.running)
            return [{"statistics": {"memory_total": 100 * GIGABYTE, "memory_free": free * GIGABYTE}}]
        return [{"name": name, "project_id": f"id of {name}", "status": "closed"} for name in self.projects]

    def run_night(self, minutes=600, owner="night", at_once=1):
        """Return the exit code, the labs that were tried, and the summary."""
        self.tried, self.running, self.most_at_once, self.most_starting = [], [], 0, 0
        labs = {
            lab_id: {"topology": "small", "automatic_checks": {"settle_seconds": self.settle_seconds.get(lab_id, 30)}}
            for lab_id in LABS
        }
        catalog = {"scenarios": labs | {"unchecked": {}}, "topologies": {"small": {"nodes": {}}}}
        with (
            patch.object(nightly_labs, "load_catalog", return_value=catalog),
            patch.object(nightly_labs, "apply_template_overrides"),
            patch.object(nightly_labs, "time", self.clock),
            patch.object(nightly_labs.signal, "signal"),
            patch.object(nightly_labs, "request_json", side_effect=self.request),
            patch.object(lab_runs, "time", self.clock),
            patch.object(lab_runs, "wait_for_any", side_effect=lambda _news, seconds: self.clock.sleep(seconds)),
            patch.object(lab_runs, "check_server", side_effect=lambda *_: self.check_server()),
            patch.object(lab_runs, "memory_for", return_value=10 * GIGABYTE),
            patch.object(lab_runs, "request_json", side_effect=self.request),
            patch.object(lab_runs, "delete_project", side_effect=lambda _server, key: self.removed.append(key)),
            patch.object(lab_runs, "LabRun", side_effect=self.start),
            contextlib.redirect_stdout(io.StringIO()),
        ):
            arguments = ["--server", "http://gns3", "--owner", owner, "--minutes", str(minutes)]
            exit_code = nightly_labs.main([*arguments, "--state", str(self.state), "--at-once", str(at_once)])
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
        # 26 minutes: the second lab still fits, because a new lab counts as 15 and each one took 10.
        exit_code, tried, summary = self.run_night(minutes=26)
        self.assertEqual((exit_code, tried), (try_labs.PASSED, ["one", "two"]))
        self.assertIn("The time was up.", summary)
        self.assertIn("2 work, 0 failed, 3 not tested", summary)
        self.clock_moves_on()
        self.assertEqual(self.run_night(minutes=26)[1], ["three", "four"])
        self.clock_moves_on()
        # The known 10 minutes of a lab count from now on.
        self.assertEqual(self.run_night(minutes=26)[1], ["five", "one"])

    def test_of_labs_that_waited_equally_long_starts_the_slowest_first(self):
        self.settle_seconds = {"four": 360, "two": 60}
        self.assertEqual(self.run_night()[1], ["four", "two", "one", "three", "five"])
        # Tried a few seconds apart on one day, they have still waited equally long.
        self.clock_moves_on()
        self.assertEqual(self.run_night()[1], ["four", "two", "one", "three", "five"])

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

    def crash_with(self, projects):
        """Leave what a run leaves that was killed in the middle of these labs."""
        self.state.mkdir(exist_ok=True)
        (self.state / "projects-in-progress.json").write_text(json.dumps(projects), encoding="utf-8")

    def test_writes_down_every_project_before_it_exists(self):
        start = self.start

        def look_and_start(options, catalog, lab_id, name, log):
            written = json.loads((self.state / "projects-in-progress.json").read_text(encoding="utf-8"))
            self.assertEqual(written[lab_id], name)
            return start(options, catalog, lab_id, name, log)

        self.start = look_and_start
        self.assertEqual(self.run_night(at_once=3)[0], try_labs.PASSED)
        self.assertEqual((self.state / "projects-in-progress.json").read_text(encoding="utf-8").strip(), "{}")

    def test_after_a_crash_removes_only_the_projects_that_were_in_progress(self):
        ours = {"four": "NetOpsLabsTrial_night_four_1", "two": "NetOpsLabsTrial_night_two_1"}
        self.crash_with(ours)
        self.projects = ["Eric", "NetOpsLabsTrial_night_one_by_hand", *ours.values(), "NetOpsLabsTrial_home_one"]
        exit_code, tried, summary = self.run_night()
        self.assertEqual((exit_code, set(tried[:2]), len(tried)), (try_labs.PASSED, {"two", "four"}, 5))
        self.assertEqual(self.removed, [f"id of {name}" for name in ours.values()])
        self.assertIn("NetOpsLabsTrial_night_one_by_hand", summary)

    def test_cleans_up_what_the_version_before_left(self):
        self.state.mkdir()
        old_file = self.state / "project-in-progress.json"
        old_file.write_text(json.dumps({"lab": "two", "project": "NetOpsLabsTrial_night_two_1"}), encoding="utf-8")
        self.projects = ["NetOpsLabsTrial_night_two_1"]
        exit_code, tried, _summary = self.run_night()
        self.assertEqual((exit_code, tried[0], len(tried)), (try_labs.PASSED, "two", 5))
        self.assertEqual(self.removed, ["id of NetOpsLabsTrial_night_two_1"])
        self.assertFalse(old_file.exists())

    def test_a_crash_is_reported_if_there_is_no_time_to_try_again(self):
        self.crash_with({"one": "NetOpsLabsTrial_night_one_1"})
        self.projects = ["NetOpsLabsTrial_night_one_1"]
        exit_code, tried, summary = self.run_night(minutes=1)
        self.assertEqual((exit_code, tried), (try_labs.NOT_TRIED, []))
        self.assertIn("| not tested | ", summary)
        self.assertIn("An earlier run ended in the middle of this lab.", summary)
        self.assertEqual(self.removed, ["id of NetOpsLabsTrial_night_one_1"])

    def test_stops_every_lab_when_the_time_is_up(self):
        self.outcomes = {"one": "hangs", "two": "hangs"}
        start = self.clock.now
        exit_code, tried, summary = self.run_night(minutes=20, at_once=2)
        self.assertEqual((exit_code, tried), (try_labs.NOT_TRIED, ["one", "two"]))
        self.assertLessEqual(self.clock.now - start, 20 * 60 + 5)
        self.assertIn("0 labs work, 0 failed, 2 not tested.** The time was up.", summary)

    def test_a_lab_that_hangs_is_given_up_and_the_run_goes_on(self):
        self.outcomes = {"two": "hangs"}
        exit_code, tried, summary = self.run_night()
        self.assertEqual((exit_code, tried), (try_labs.FAILED, LABS))
        self.assertIn("4 labs work, 0 failed, 1 not tested.** Every lab with checks was tried.", summary)
        self.assertIn("It was given up after 45 minutes.", summary)

    def test_tries_labs_side_by_side_up_to_the_limit(self):
        start = self.clock.now
        exit_code, tried, _summary = self.run_night(at_once=3)
        self.assertEqual((exit_code, tried, self.most_at_once), (try_labs.PASSED, LABS, 3))
        self.assertLess(self.clock.now - start, 2.5 * PretendRun.SECONDS)
        self.run_night()
        self.assertEqual(self.most_at_once, 1)

    def test_starts_no_lab_that_the_server_has_no_memory_for(self):
        # 80 of 100 GB may be used, and others use 35. A lab takes 10 GB once it has started. If the starting
        # ones counted in full, four labs would fit. They count a quarter, so all five start.
        self.free_gigabytes = 65
        exit_code, tried, _summary = self.run_night(at_once=5)
        self.assertEqual((exit_code, tried, self.most_at_once), (try_labs.PASSED, LABS, 5))
        with patch.object(lab_runs, "SHARE_OF_A_STARTING_LAB", 1):
            self.run_night(at_once=5)
        self.assertEqual(self.most_at_once, 4)
        self.free_gigabytes = 25
        exit_code, tried, _summary = self.run_night(at_once=5)
        self.assertEqual((exit_code, len(tried), self.most_at_once), (try_labs.PASSED, 5, 1))

    def test_starts_no_lab_while_too_many_are_starting(self):
        with patch.object(lab_runs, "MOST_LABS_STARTING", 2):
            exit_code, tried, _summary = self.run_night(at_once=5)
        self.assertEqual((exit_code, tried, self.most_starting), (try_labs.PASSED, LABS, 2))
        self.run_night(at_once=5)
        self.assertGreater(self.most_starting, 2)

    def test_needs_an_owner_of_its_own(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            self.run_night(owner=try_labs.DEFAULT_OWNER)


class NightOnPretendServerTests(unittest.TestCase):
    def test_builds_and_removes_its_lab_and_leaves_other_projects_alone(self):
        exit_code, left, printed, _summary = self.run_night()
        self.assertEqual((exit_code, left), (0, self.OTHERS), printed)

    def test_removes_the_lab_also_when_its_own_clean_up_fails(self):
        with patch("netops_labs.labs.trial._remove", side_effect=SystemExit("killed")):
            exit_code, left, printed, summary = self.run_night()
        self.assertEqual((exit_code, left), (2, self.OTHERS), printed)
        self.assertIn("ended without a result", summary)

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
            patch.object(lab_runs, "LabRun", LabRunInThisProcess),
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


class ProcessTests(unittest.TestCase):
    """With real processes, on a pretend server whose devices never answer."""

    def start(self):
        catalog = load_catalog(None)
        server = FakeGns3Server(catalog)
        self.addCleanup(server.close)
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        create_project(server.url, "Eric")
        options = argparse.Namespace(server=server.url, out=Path(temporary.name, "out"), at_once=2, memory_limit=80)
        runs = lab_runs.LabRuns(options, catalog)
        with contextlib.redirect_stdout(io.StringIO()):
            for lab_id in LABS_WITH_CHECKS:
                runs.start(lab_id, f"NetOpsLabsTrial_night_{lab_id}", Path(temporary.name, f"{lab_id}.log"))
                self.wait_until(runs, lambda: not any(run.is_creating for run in runs.running))
        self.assertEqual(len(self.projects(server)), 3)
        return runs, server

    def wait_until(self, runs, condition):
        deadline = time.monotonic() + 60
        while not condition():
            self.assertLess(time.monotonic(), deadline)
            runs.wait()

    @staticmethod
    def projects(server):
        return [project["name"] for project in server.respond("GET", "/v2/projects", None)]

    def test_labs_that_are_stopped_remove_their_projects(self):
        runs, server = self.start()
        with contextlib.redirect_stdout(io.StringIO()):
            stopped = runs.stop_all("The time was up.")
        self.assertEqual([run.ending[0] for run in stopped], ["stopped", "stopped"])
        self.assertEqual(self.projects(server), ["Eric"])

    def test_labs_remove_their_projects_when_the_run_was_killed(self):
        runs, server = self.start()
        for run in runs.running:  # The end of the parent closes both.
            run._orders.close()
            run.news.close()
        for run in runs.running:
            run._process.join(60)
            self.assertEqual(run._process.exitcode, 0)
        self.assertEqual(self.projects(server), ["Eric"])


if __name__ == "__main__":
    unittest.main()
