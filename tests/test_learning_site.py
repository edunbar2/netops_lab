import asyncio
import contextlib
import io
import re
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from netops_labs.catalog.loader import load_catalog
from netops_labs.catalog.scenarios import is_legacy_scenario
from netops_labs.gns3.client import delete_project
from netops_labs.gns3.servers import ServerList
from netops_labs.learning.backup import Backups, BackupSchedule
from netops_labs.learning.store import FAILED, REMOVED, LearningStore
from netops_labs.paths import DEFAULT_CATALOG
from netops_labs.web.consoles import DeviceConsole
from netops_labs.web.telnet_stream import TelnetDecoder, encode

try:
    from fastapi.testclient import TestClient
    from starlette.websockets import WebSocketDisconnect

    from netops_labs.web.app import create_app
except ImportError:
    TestClient = None

from support.fake_gns3 import FakeGns3Server
from support.simulated_devices import simulated_consoles

LAB = "ccna_na_access_vlan_wrong"
# Held for CCNA v2.0, so it gets no written steps in this release.
UNWRITTEN_LAB = "ccna_wifi_guest_isolation_requirement"
CHECKED_LAB = "ccna_nf_interface_shutdown"
ANSWER = "switchport access vlan 10"
SITE = "http://localhost"
CONSOLES = "ws://localhost"


@unittest.skipIf(TestClient is None, "needs install/requirements-web.txt and httpx")
class SiteTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(DEFAULT_CATALOG))

    def setUp(self):
        temporary = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.gns3 = FakeGns3Server(self.catalog, open_console=simulated_consoles())
        self.addCleanup(self.gns3.close)
        # The generator prints its progress.
        printed = contextlib.redirect_stdout(io.StringIO())
        printed.__enter__()
        self.addCleanup(printed.__exit__, None, None, None)

    def open_site(self, **settings):
        settings = settings or {"gns3_server": self.gns3.url}
        app = create_app(self.catalog, ServerList.from_settings(settings), settings, self.folder, self.folder / "build")
        client = TestClient(app, base_url=SITE)
        client.__enter__()
        self.addCleanup(client.__exit__, None, None, None)
        return client

    def wait_until_built(self, client, session_id):
        deadline = time.time() + 60
        while time.time() < deadline:
            session = client.get(f"/api/sessions/{session_id}").json()
            if session["status"] != "building":
                return session
            time.sleep(0.05)
        self.fail("the lab was not built in time")

    def projects(self):
        return self.gns3.respond("GET", "/v2/projects", None)

    def wait_until_removed(self, count=0):
        """A finished lab is deleted in the background. Wait until this many projects are left."""
        deadline = time.time() + 30
        while len(self.projects()) != count:
            self.assertLess(time.time(), deadline, "the project was not deleted in time")
            time.sleep(0.02)

    def start_without_setup(self, client, lab_id=LAB, mode="guided"):
        """Start a lab whose devices are not configured, which is quick."""
        with (
            patch("netops_labs.labs.builder.push_cisco_configs", return_value=[]),
            patch("netops_labs.labs.builder.push_endpoint_configs", return_value=[]),
        ):
            answer = client.post("/api/sessions", json={"lab_id": lab_id, "mode": mode})
            self.assertEqual(answer.status_code, 201, answer.text)
            return self.wait_until_built(client, answer.json()["id"])

    @staticmethod
    def read_until(socket, text):
        shown = b""
        while text not in shown:
            shown += socket.receive_bytes()
        return shown


class LabFromStartToFinishTests(SiteTestCase):
    def test_a_learner_starts_fixes_and_finishes_a_lab(self):
        client = self.open_site()
        started = client.post("/api/sessions", json={"lab_id": LAB, "mode": "guided"}).json()
        session = self.wait_until_built(client, started["id"])
        self.assertEqual((session["status"], session["problems"]), ("ready", []))
        self.assertEqual(set(session["device_states"].values()), {"ready"})
        address = f"/api/sessions/{session['id']}"

        test, fix = session["steps"][0]["command_groups"][0], session["steps"][4]["command_groups"][0]
        with client.websocket_connect(f"{CONSOLES}{address}/consoles/USER_PC") as computer:
            computer.send_json({"run": test["commands"]})
            self.assertIn(b"100% packet loss", self.read_until(computer, b"packet loss"))
        with client.websocket_connect(f"{CONSOLES}{address}/consoles/SW1") as switch:
            switch.send_json({"run": fix["commands"]})
            self.read_until(switch, b"vlan 10\r\nSW1(config-if)#end")
        with client.websocket_connect(f"{CONSOLES}{address}/consoles/USER_PC") as computer:
            # The earlier output is still there, and one console connection serves both visits.
            self.read_until(computer, b"100% packet loss")
            computer.send_json({"type": "ping 192.168.10.1\r"})
            self.assertIn(b" 0% packet loss", self.read_until(computer, b" 0% packet loss"))

        finished = client.post(f"{address}/finish", json={"notes": "Wrong VLAN", "completed": True}).json()
        self.assertEqual((finished["status"], finished["notes"]), ("removed", "Wrong VLAN"))
        self.assertEqual(self.gns3.respond("GET", "/v2/projects", None), [])
        self.assertEqual(client.get("/api/sessions").json(), [])
        self.assertEqual(list((self.folder / "labs").iterdir()), [])
        self.assertEqual(client.get("/api/tracks/ccna-foundations").json()["labs_done"], 1)

    def test_a_running_lab_survives_a_restart(self):
        first = self.open_site()
        session = self.start_without_setup(first)
        first.patch(f"/api/sessions/{session['id']}", json={"step": 3, "notes": "half way"})
        again = self.open_site().get("/api/sessions").json()
        self.assertEqual([(s["id"], s["step"], s["notes"]) for s in again], [(session["id"], 3, "half way")])
        self.assertEqual(set(again[0]["device_states"].values()), {"ready"})

    def test_starting_a_running_lab_returns_to_it(self):
        client = self.open_site()
        session = self.start_without_setup(client)
        self.assertEqual(self.start_without_setup(client)["id"], session["id"])
        self.assertEqual(len(self.gns3.respond("GET", "/v2/projects", None)), 1)

    def test_a_lab_can_be_dropped_while_it_is_being_built(self):
        client = self.open_site()
        started = client.post("/api/sessions", json={"lab_id": LAB}).json()
        address = f"/api/sessions/{started['id']}"
        while client.get(address).json()["device_states"]["SW1"] == "waiting":
            time.sleep(0.01)
        self.assertEqual(client.post(f"{address}/finish", json={"completed": False}).json()["status"], "removed")
        self.assertEqual(self.gns3.respond("GET", "/v2/projects", None), [])
        self.assertEqual(client.get("/api/tracks/ccna-foundations").json()["labs_done"], 0)

    def test_a_project_created_after_the_lab_was_dropped_is_removed(self):
        client = self.open_site()
        with patch("netops_labs.labs.builder.create_project") as create_project:

            def drop_the_lab_first(_url, name):
                (session,) = client.get("/api/sessions").json()
                client.post(f"/api/sessions/{session['id']}/finish", json={"completed": False})
                return self.gns3.respond("POST", "/v2/projects", {"name": name})

            create_project.side_effect = drop_the_lab_first
            client.post("/api/sessions", json={"lab_id": LAB})
            deadline = time.time() + 10
            while not any(request["method"] == "DELETE" for request in self.gns3.requests):
                self.assertLess(time.time(), deadline)
                time.sleep(0.02)
        self.assertEqual(self.gns3.respond("GET", "/v2/projects", None), [])

    def test_dropping_a_lab_while_its_devices_are_added_is_not_an_error(self):
        client = self.open_site()

        def drop_the_lab_first(*_args, **_options):
            (session,) = client.get("/api/sessions").json()
            client.post(f"/api/sessions/{session['id']}/finish", json={"completed": False})
            dropped.set()
            raise requests.HTTPError("500 Server Error")

        dropped = threading.Event()
        with (
            patch("netops_labs.labs.builder.create_nodes", side_effect=drop_the_lab_first),
            patch("traceback.print_exc") as print_exc,
        ):
            started = client.post("/api/sessions", json={"lab_id": LAB}).json()
            self.assertTrue(dropped.wait(10))
            time.sleep(0.2)
        print_exc.assert_not_called()
        self.assertEqual(client.get(f"/api/sessions/{started['id']}").json()["status"], "removed")

    def test_a_lab_that_fails_to_build_can_still_be_removed(self):
        client = self.open_site()
        with patch("netops_labs.labs.builder.create_links", side_effect=SystemExit("No free port on SW1.")):
            started = client.post("/api/sessions", json={"lab_id": LAB}).json()
            session = self.wait_until_built(client, started["id"])
        self.assertEqual((session["status"], session["problems"]), ("failed", ["No free port on SW1."]))
        self.assertEqual(len(self.gns3.respond("GET", "/v2/projects", None)), 1)
        client.post(f"/api/sessions/{session['id']}/finish", json={"completed": False})
        self.wait_until_removed()

    def test_finishing_does_not_wait_for_the_server_to_delete_the_lab(self):
        client = self.open_site()
        session = self.start_without_setup(client)
        address = f"/api/sessions/{session['id']}"
        asked, let_go = threading.Event(), threading.Event()
        self.addCleanup(let_go.set)

        def slow_delete(server_url, project_id):
            asked.set()
            let_go.wait(30)
            delete_project(server_url, project_id)

        with patch("netops_labs.learning.lab_runner.delete_project", side_effect=slow_delete):
            finished = client.post(f"{address}/finish", json={"completed": True})
            self.assertEqual(finished.json()["status"], "removed")
            self.assertTrue(asked.wait(10))
            self.assertEqual(len(self.projects()), 1)
            # The same lab can be started again while the old one is still there.
            again = self.start_without_setup(client)
            self.assertEqual((again["status"], again["id"] != session["id"]), ("ready", True))
            self.assertEqual(len(self.projects()), 2)
            let_go.set()
            self.wait_until_removed(1)

    def test_a_server_that_does_not_answer_is_asked_again(self):
        client = self.open_site()
        session = self.start_without_setup(client)
        failures = [RuntimeError("Too busy."), RuntimeError("Too busy.")]

        def busy_twice(server_url, project_id):
            if failures:
                raise failures.pop()
            delete_project(server_url, project_id)

        with (
            patch("netops_labs.learning.lab_runner.FIRST_RETRY_SECONDS", 0.01),
            patch("netops_labs.learning.lab_runner.delete_project", side_effect=busy_twice),
        ):
            answer = client.post(f"/api/sessions/{session['id']}/finish", json={"completed": True})
            self.assertEqual(answer.status_code, 200)
            self.wait_until_removed()
        self.assertEqual(failures, [])

    def test_a_restart_takes_up_a_removal_that_was_not_done(self):
        first = self.open_site()
        session = self.start_without_setup(first)
        tried = threading.Event()

        def busy(server_url, project_id):
            tried.set()
            raise RuntimeError("Too busy.")

        with (
            patch("netops_labs.learning.lab_runner.FIRST_RETRY_SECONDS", 1000),
            patch("netops_labs.learning.lab_runner.delete_project", side_effect=busy),
        ):
            first.post(f"/api/sessions/{session['id']}/discard")
            self.assertTrue(tried.wait(10))
        self.assertEqual(len(self.projects()), 1)
        self.open_site()
        self.wait_until_removed()

    def test_says_when_the_server_is_missing_or_unreachable(self):
        for settings, message in (
            ({"gns3_server": ""}, "No GNS3 server is set up"),
            ({"gns3_server": "http://127.0.0.1:9"}, "Could not reach GNS3 server"),
        ):
            with self.subTest(settings):
                client = self.open_site(**settings)
                answer = client.post("/api/sessions", json={"lab_id": LAB})
                self.assertEqual(answer.status_code, 409)
                self.assertIn(message, answer.json()["detail"])
                self.assertEqual(client.get("/api/sessions").json(), [])


class AnswersStayHiddenTests(SiteTestCase):
    def test_challenge_mode_opens_the_answer_only_on_request(self):
        client = self.open_site()
        session = self.start_without_setup(client, mode="challenge")
        address = f"/api/sessions/{session['id']}"
        shown = client.get(address)
        for giveaway in (ANSWER, "VLANs on access ports", "Compare the VLAN"):
            self.assertNotIn(giveaway, shown.text)
        self.assertEqual((session["steps"], session["hints"], session["hint_count"]), ([], [], 3))

        one_hint = client.patch(address, json={"hints_shown": 1}).json()
        self.assertEqual(len(one_hint["hints"]), 1)
        self.assertNotIn("topic", one_hint["lab"])
        self.assertIn(ANSWER, client.patch(address, json={"mode": "guided"}).text)

    def test_challenge_mode_holds_back_the_commands_to_enter(self):
        client = self.open_site()
        lab_id = "senk_asav_inside_outside_nat"
        session = self.start_without_setup(client, lab_id, mode="challenge")
        address = f"/api/sessions/{session['id']}"
        shown = client.get(address).text + client.get(f"/api/labs/{lab_id}").text
        self.assertNotIn("nat (inside,outside) dynamic interface", shown)
        guided = client.patch(address, json={"mode": "guided"}).json()
        solutions = [step["solution"] for step in guided["steps"] if "solution" in step]
        self.assertIn("nat (inside,outside) dynamic interface", str(solutions))

    def test_automatic_checks_never_reach_the_page(self):
        client = self.open_site()
        session = self.start_without_setup(client, CHECKED_LAB, mode="challenge")
        shown = client.get(f"/api/sessions/{session['id']}").text + client.get(f"/api/labs/{CHECKED_LAB}").text
        checks = self.catalog["scenarios"][CHECKED_LAB]["automatic_checks"]
        self.assertTrue(checks["fault"])
        for giveaway in ("automatic_checks", "passes_at_start", "no shutdown", "show ip interface brief"):
            self.assertNotIn(giveaway, shown)

    def test_faults_and_answers_never_reach_the_page_before_a_lab(self):
        client = self.open_site()
        text = client.get(f"/api/labs/{LAB}").text + client.get("/api/tracks/ccna-foundations").text
        for giveaway in (ANSWER, "VLAN 99 instead", "root_cause"):
            self.assertNotIn(giveaway, text)

    def test_a_lab_without_written_steps_is_only_a_challenge(self):
        client = self.open_site()
        self.assertFalse(client.get(f"/api/labs/{UNWRITTEN_LAB}").json()["guided"])
        answer = client.post("/api/sessions", json={"lab_id": UNWRITTEN_LAB, "mode": "guided"})
        self.assertEqual(answer.status_code, 409)
        session = self.start_without_setup(client, UNWRITTEN_LAB, "challenge")
        answer = client.patch(f"/api/sessions/{session['id']}", json={"mode": "guided"})
        self.assertEqual(answer.status_code, 409)


class DiscardTests(SiteTestCase):
    def test_discarding_removes_the_lab_and_keeps_nothing(self):
        client = self.open_site()
        session = self.start_without_setup(client)
        address = f"/api/sessions/{session['id']}"
        self.assertEqual(client.patch(address, json={"notes": "half done"}).status_code, 200)

        self.assertEqual(client.post(f"{address}/discard").status_code, 204)

        self.assertEqual(client.get(address).status_code, 404)
        self.assertEqual(client.get("/api/sessions").json(), [])
        self.assertEqual(client.post(f"{address}/discard").status_code, 404)


class TrackPathTests(SiteTestCase):
    TROUBLE = "network-troubleshooting"

    def shared_lab(self):
        """A lab that is on a CCNP path and on the troubleshooting path."""
        tracks = self.catalog["tracks"]
        labs = {
            name: [item["lab"] for module in track.get("modules", []) for item in module["items"] if "lab" in item]
            for name, track in tracks.items()
        }
        return next(lab for lab in labs[self.TROUBLE] if lab in labs["ccnp-encor"] + labs["ccnp-enarsi"])

    def test_a_shared_lab_leads_back_to_the_track_looked_at(self):
        client = self.open_site()
        lab = self.shared_lab()
        self.assertEqual(client.post(f"/api/my-tracks/{self.TROUBLE}/used").status_code, 204)

        self.assertEqual(client.get(f"/api/labs/{lab}").json()["place"]["track"], self.TROUBLE)

    def test_the_troubleshooting_track_names_no_topic_before_the_lab_is_finished(self):
        client = self.open_site()
        lab = self.shared_lab()
        client.post(f"/api/my-tracks/{self.TROUBLE}/used")

        items = [
            item for module in client.get(f"/api/tracks/{self.TROUBLE}").json()["modules"] for item in module["items"]
        ]
        self.assertEqual({item["topic"] for item in items}, {""})
        before = client.get(f"/api/labs/{lab}").json()
        self.assertEqual((before["topic"], before["teaches"], before["lesson"]), ("", "", None))

        session = self.start_without_setup(client, lab, "challenge")
        client.post(f"/api/sessions/{session['id']}/finish", json={"completed": True})

        self.assertTrue(client.get(f"/api/labs/{lab}").json()["topic"])


class ResetTests(SiteTestCase):
    def wait_for_device(self, client, session_id, device):
        deadline = time.time() + 60
        while time.time() < deadline:
            session = client.get(f"/api/sessions/{session_id}").json()
            if session["device_states"][device] in ("ready", "problem"):
                return session
            time.sleep(0.05)
        self.fail("the device was not started over in time")

    def nodes(self):
        project = self.gns3.respond("GET", "/v2/projects", None)[0]["project_id"]
        found = self.gns3.respond("GET", f"/v2/projects/{project}/nodes", None)
        return {node["name"]: node["node_id"] for node in found}

    def test_the_whole_lab_starts_over_and_keeps_the_notes(self):
        client = self.open_site()
        session = self.start_without_setup(client)
        address = f"/api/sessions/{session['id']}"
        client.patch(address, json={"step": 3, "notes": "half way"})
        before = self.nodes()

        with (
            patch("netops_labs.labs.builder.push_cisco_configs", return_value=[]),
            patch("netops_labs.labs.builder.push_endpoint_configs", return_value=[]),
        ):
            answer = client.post(f"{address}/reset", json={})
            self.assertEqual(answer.status_code, 202, answer.text)
            after = self.wait_until_built(client, session["id"])

        self.assertEqual((after["status"], after["step"], after["notes"]), ("ready", 0, "half way"))
        self.assertEqual(len(self.gns3.respond("GET", "/v2/projects", None)), 1)
        self.assertNotEqual(self.nodes(), before)

    def test_a_device_without_a_config_to_type_is_ready_once_the_lab_is(self):
        client = self.open_site()
        session = self.start_without_setup(client, "sec_asav_nat_missing", "challenge")

        self.assertEqual(set(session["device_states"].values()), {"ready"})

    def test_the_firewall_gets_its_config_on_a_disk_and_again_when_started_over(self):
        client = self.open_site()
        started = client.post("/api/sessions", json={"lab_id": "sec_asav_nat_missing", "mode": "challenge"}).json()
        session = self.wait_until_built(client, started["id"])
        self.assertEqual((session["problems"], session["device_states"]["ASAV1"]), ([], "ready"))
        self.assertEqual(len(self.gns3.images), 1)

        client.post(f"/api/sessions/{session['id']}/reset", json={"device": "ASAV1"})

        self.assertEqual(self.wait_for_device(client, session["id"], "ASAV1")["problems"], [])
        # The same config is not uploaded twice.
        self.assertEqual(len(self.gns3.images), 1)
        disks = [r["body"] for r in self.gns3.requests if r["method"] == "PUT" and "properties" in r["body"]]
        self.assertEqual([d["properties"]["cdrom_image"] for d in disks], list(self.gns3.images) * 2)

    def test_one_device_starts_over_and_the_others_stay(self):
        client = self.open_site()
        session = self.start_without_setup(client)
        address = f"/api/sessions/{session['id']}"
        before = self.nodes()

        self.assertEqual(client.post(f"{address}/reset", json={"device": "SW1"}).status_code, 202)
        after = self.wait_for_device(client, session["id"], "SW1")

        self.assertEqual((after["status"], after["problems"]), ("ready", []))
        now = self.nodes()
        self.assertNotEqual(now.pop("SW1"), before.pop("SW1"))
        self.assertEqual(now, before)
        # The console that opens now belongs to the new device.
        with client.websocket_connect(f"{CONSOLES}{address}/consoles/SW1") as switch:
            switch.send_json({"run": ["show vlan brief"]})
            self.read_until(switch, b"SW1")

    def test_a_device_that_cannot_be_set_up_says_so_and_can_be_tried_again(self):
        client = self.open_site()
        session = self.start_without_setup(client)
        address = f"/api/sessions/{session['id']}"

        with patch("netops_labs.labs.builder.push_cisco_configs", return_value=["SW1: the config was not pushed."]):
            client.post(f"{address}/reset", json={"device": "SW1"})
            failed = self.wait_for_device(client, session["id"], "SW1")
        self.assertEqual(
            (failed["device_states"]["SW1"], failed["problems"]), ("problem", ["SW1: the config was not pushed."])
        )

        client.post(f"{address}/reset", json={"device": "SW1"})
        self.assertEqual(self.wait_for_device(client, session["id"], "SW1")["problems"], [])

    def test_only_a_running_lab_and_a_known_device_start_over(self):
        client = self.open_site()
        session = self.start_without_setup(client)
        address = f"/api/sessions/{session['id']}"
        self.assertEqual(client.post(f"{address}/reset", json={"device": "R9"}).status_code, 409)
        client.post(f"{address}/finish", json={"completed": False})
        self.assertEqual(client.post(f"{address}/reset", json={}).status_code, 409)
        self.assertEqual(client.post("/api/sessions/nothing/reset", json={}).status_code, 404)


class ScreenTests(SiteTestCase):
    FIREWALL_LAB = "sec_asav_nat_missing"

    def firewall(self):
        topology = self.catalog["topologies"][self.catalog["scenarios"][self.FIREWALL_LAB]["topology"]]
        return next(name for name, node in topology["nodes"].items() if node["template"] == "asav")

    def test_the_browser_talks_to_the_screen_of_the_firewall(self):
        client = self.open_site()
        session = self.start_without_setup(client, self.FIREWALL_LAB, "challenge")
        device = self.firewall()

        address = f"{CONSOLES}/api/sessions/{session['id']}/screens/{device}"
        with client.websocket_connect(address) as screen:
            self.assertEqual(self.read_until(screen, b"\n"), b"RFB 003.008\n")
            screen.send_bytes(b"RFB 003.008\n")
            self.assertEqual(self.read_until(screen, b"\x01\x01"), b"\x01\x01")
            screen.send_bytes(b"\x01")
            self.read_until(screen, bytes(4))
            screen.send_bytes(b"\x01")
            self.assertIn(b"stand-in screen", self.read_until(screen, b"stand-in screen"))
            screen.send_bytes(b"\x04\x01\x00\x00" + (ord("a")).to_bytes(4, "big"))
            deadline = time.time() + 5
            while not self.gns3.consoles[device].keys and time.time() < deadline:
                time.sleep(0.02)
        self.assertEqual(self.gns3.consoles[device].keys, [ord("a")])

    def test_a_device_with_a_text_console_has_no_screen(self):
        client = self.open_site()
        session = self.start_without_setup(client)

        with client.websocket_connect(f"{CONSOLES}/api/sessions/{session['id']}/screens/SW1") as screen:
            closed = screen.receive()
        self.assertEqual((closed["code"], closed["reason"].count("not a screen")), (4000, 1))


class RequirementTests(SiteTestCase):
    def test_a_build_lab_says_what_to_build_and_a_troubleshooting_lab_says_nothing(self):
        client = self.open_site()

        build = client.get("/api/labs/ccnp_ospf_multi_area_abrs_filtering").json()
        fault = client.get(f"/api/labs/{LAB}").json()

        self.assertIn("router ID 1.1.1.1", build["requirements"][0])
        self.assertEqual(fault["requirements"], [])


class SearchTests(SiteTestCase):
    RESULT_KEYS = {"kind", "id", "title", "minutes", "guided", "difficulty", "type", "done", "track", "module"}
    DIFFICULTY_ALIASES = {"beginner": "intro", "intermediate": "medium", "advanced": "hard", "capstone": "hard"}

    def search(self, **filters):
        client = self.open_site()
        answer = client.get("/api/search", params=filters)
        self.assertEqual(answer.status_code, 200, answer.text)
        return answer.json()

    def ids(self, **filters):
        return {result["id"] for result in self.search(**filters)}

    def labs(self):
        return {lab_id: lab for lab_id, lab in self.catalog["scenarios"].items() if not is_legacy_scenario(lab_id, lab)}

    def test_no_parameters_returns_every_lab_that_is_not_a_legacy_variant(self):
        expected = self.labs()
        found = self.search()
        self.assertEqual(len(found), len(expected))
        self.assertEqual({result["id"] for result in found}, set(expected))

    def test_legacy_variants_are_never_found(self):
        legacy = {lab_id for lab_id, lab in self.catalog["scenarios"].items() if is_legacy_scenario(lab_id, lab)}
        self.assertTrue(legacy)
        self.assertFalse(self.ids() & legacy)
        legacy_id, legacy_lab = next(
            (lab_id, lab)
            for lab_id, lab in self.catalog["scenarios"].items()
            if is_legacy_scenario(lab_id, lab) and lab.get("title")
        )
        word = max(legacy_lab["title"].replace(":", " ").split(), key=len)
        self.assertNotIn(legacy_id, self.ids(q=word))

    def test_difficulty_filter_takes_both_vocabularies(self):
        found = self.search(difficulty="intro")
        self.assertTrue(found)
        self.assertEqual({result["difficulty"] for result in found}, {"intro"})
        expected = {
            lab_id
            for lab_id, lab in self.labs().items()
            if self.DIFFICULTY_ALIASES.get(lab["difficulty"], lab["difficulty"]) == "intro"
        }
        self.assertEqual({result["id"] for result in found}, expected)
        # A lab written with the catalog's own word for the same level.
        beginners = {lab_id for lab_id, lab in self.labs().items() if lab["difficulty"] == "beginner"}
        self.assertTrue(beginners)
        self.assertEqual(self.ids(difficulty="beginner"), {result["id"] for result in found})

    def test_type_filter_shows_design_interpretation_as_interpretation(self):
        found = self.search(type="interpretation")
        self.assertTrue(found)
        self.assertEqual({result["type"] for result in found}, {"interpretation"})
        designs = {lab_id for lab_id, lab in self.labs().items() if lab.get("lab_type") == "design-interpretation"}
        self.assertTrue(designs)
        self.assertLessEqual(designs, {result["id"] for result in found})
        expected = {
            lab_id
            for lab_id, lab in self.labs().items()
            if lab.get("lab_type") in ("interpretation", "design-interpretation")
        }
        self.assertEqual({result["id"] for result in found}, expected)
        self.assertEqual(self.ids(type="design-interpretation"), {result["id"] for result in found})

    def test_guided_filter_keeps_only_labs_with_written_steps(self):
        found = self.search(guided="true")
        self.assertTrue(found)
        self.assertTrue(all(result["guided"] for result in found))
        expected = {lab_id for lab_id, lab in self.labs().items() if lab.get("walkthrough_steps")}
        self.assertTrue(expected)
        self.assertEqual({result["id"] for result in found}, expected)
        without_steps = self.search(guided="false")
        self.assertTrue(without_steps)
        self.assertFalse(any(result["guided"] for result in without_steps))
        self.assertEqual(len(found) + len(without_steps), len(self.labs()))

    def test_guided_takes_the_words_the_address_uses(self):
        client = self.open_site()
        with_steps = self.ids(guided="yes")
        self.assertTrue(with_steps)
        for word in ("yes", "true", "on", "1", "YES"):
            with self.subTest(word=word):
                self.assertEqual(self.ids(guided=word), with_steps)
        without_steps = self.ids(guided="no")
        self.assertTrue(without_steps)
        for word in ("no", "false", "off", "0", "No"):
            with self.subTest(word=word):
                self.assertEqual(self.ids(guided=word), without_steps)
        self.assertEqual(len(with_steps) + len(without_steps), len(self.labs()))

    def test_an_empty_guided_filter_is_the_same_as_leaving_it_out(self):
        client = self.open_site()
        everything = client.get("/api/search")
        self.assertEqual(everything.status_code, 200, everything.text)
        for address in ("/api/search?guided=", "/api/search?q=&difficulty=&type=&guided="):
            with self.subTest(address):
                answer = client.get(address)
                self.assertEqual(answer.status_code, 200, answer.text)
                self.assertEqual(answer.json(), everything.json())

    def test_every_word_of_a_query_must_match(self):
        vlan_and_gateway = self.ids(q="vlan gateway")
        self.assertIn(LAB, vlan_and_gateway)
        self.assertEqual(self.ids(q="gateway vlan"), vlan_and_gateway)
        only_vlan = self.ids(q="vlan")
        self.assertLess(vlan_and_gateway, only_vlan)
        self.assertFalse(self.ids(q="vlan nosuchword"))
        # One word in the title, the other in the situation.
        self.assertIn(LAB, self.ids(q="nothing gateway"))

    def test_lan_does_not_match_inside_vlan(self):
        self.assertIn(LAB, self.ids(q="vlan"))
        self.assertNotIn(LAB, self.ids(q="lan"))
        self.assertTrue(self.ids(q="lan"))

    def test_a_title_match_sorts_first_and_easier_labs_next(self):
        order = {"intro": 0, "easy": 1, "medium": 2, "hard": 3}
        found = self.search(q="ospf")
        self.assertTrue(found)

        def in_title(result):
            return re.search(r"(?<![0-9a-z])ospf", result["title"], re.IGNORECASE) is not None

        marks = [in_title(result) for result in found]
        self.assertTrue(marks[0])
        self.assertEqual(marks, sorted(marks, reverse=True))
        for is_title_match in (True, False):
            group = [result for result, mark in zip(found, marks) if mark == is_title_match]
            keys = [(order[result["difficulty"]], result["title"].casefold()) for result in group]
            self.assertEqual(keys, sorted(keys))

    def test_a_result_holds_only_what_the_site_shows(self):
        client = self.open_site()
        answer = client.get("/api/search", params={"q": "vlan"})
        for result in answer.json():
            self.assertEqual(set(result), self.RESULT_KEYS)
        for giveaway in ('"topic"', '"tags"', '"symptom"', '"hints"', '"steps"', '"verification"', '"situation"'):
            self.assertNotIn(giveaway, answer.text)

    def test_a_lab_on_a_path_names_its_track_and_module(self):
        found = {result["id"]: result for result in self.search()}
        self.assertEqual((found[LAB]["track"], found[LAB]["module"]), ("ccna-foundations", "Network Access"))
        off_path = [result for result in found.values() if result["track"] is None]
        self.assertTrue(off_path)
        self.assertTrue(all(result["module"] is None for result in off_path))

    def test_unknown_filters_are_refused(self):
        client = self.open_site()
        for params in ({"difficulty": "expert"}, {"type": "nonsense"}, {"guided": "maybe"}):
            with self.subTest(params):
                self.assertEqual(client.get("/api/search", params=params).status_code, 422)


class PagesTests(SiteTestCase):
    def test_the_track_says_which_labs_have_steps(self):
        client = self.open_site()
        modules = client.get("/api/tracks/ccna-foundations").json()["modules"]
        guided = {item["id"]: item["guided"] for module in modules for item in module["items"]}
        self.assertTrue(guided[LAB])
        self.assertFalse(guided[UNWRITTEN_LAB])
        self.assertFalse(guided["what-a-vlan-does"])

    def test_the_path_leads_from_the_lesson_to_the_lab(self):
        client = self.open_site()
        lesson = client.get("/api/lessons/what-a-vlan-does").json()
        self.assertEqual(lesson["place"]["next"]["id"], LAB)
        self.assertEqual(len(lesson["questions"]), 3)
        client.post("/api/lessons/what-a-vlan-does/finish")
        modules = client.get("/api/tracks/ccna-foundations").json()["modules"]
        done = [item["id"] for module in modules for item in module["items"] if item["done"]]
        self.assertEqual(done, ["what-a-vlan-does"])

    def test_every_track_and_lab_can_be_described(self):
        client = self.open_site()
        for track in client.get("/api/tracks").json():
            self.assertEqual(client.get(f"/api/tracks/{track['id']}").status_code, 200)
        for lab_id in self.catalog["scenarios"]:
            with self.subTest(lab_id):
                self.assertEqual(client.get(f"/api/labs/{lab_id}").status_code, 200)

    def test_unknown_things_are_not_found(self):
        client = self.open_site()
        for path in ("tracks/x", "lessons/x", "labs/x", "sessions/x", "x"):
            with self.subTest(path):
                self.assertEqual(client.get(f"/api/{path}").status_code, 404)

    def test_explains_that_the_site_is_not_built(self):
        self.assertEqual(self.open_site().get("/").status_code, 503)

    def test_serves_the_built_site_and_nothing_next_to_it(self):
        build = self.folder / "build"
        (build / "_app" / "immutable").mkdir(parents=True)
        (build / "index.html").write_text("the site", encoding="utf-8")
        (build / "_app" / "immutable" / "page.1.js").write_text("code", encoding="utf-8")
        (self.folder / "secret.txt").write_text("secret", encoding="utf-8")
        client = self.open_site()

        script = client.get("/_app/immutable/page.1.js")
        self.assertEqual(script.text, "code")
        self.assertIn("immutable", script.headers["cache-control"])
        secret = (self.folder / "secret.txt").as_posix()
        for path in (
            "tracks/ccna-foundations",
            "..%2fsecret.txt",
            "%2e%2e%2fsecret.txt",
            "_app%2f..%2f..%2fsecret.txt",
            "..%5csecret.txt",
            secret.replace("/", "%2f"),
            "%2f" + secret.replace("/", "%2f"),
            "a%00b",
        ):
            with self.subTest(path):
                answer = client.get(f"/{path}")
                self.assertEqual((answer.status_code, answer.text), (200, "the site"))

    def test_health_can_be_asked_by_address(self):
        client = self.open_site()
        headers = {"host": "10.0.0.5:8600"}
        self.assertEqual(client.get("/health", headers=headers).json(), {"status": "ok"})
        self.assertEqual(client.get("/api/tracks", headers=headers).status_code, 403)

    def test_other_websites_cannot_use_the_service(self):
        client = self.open_site()
        self.assertEqual(client.get("/api/tracks", headers={"host": "evil.example"}).status_code, 403)
        for origin in ("http://evil.example", "null", "http://localhost:1234"):
            with self.subTest(origin):
                answer = client.post("/api/sessions", json={"lab_id": LAB}, headers={"origin": origin})
                self.assertEqual(answer.status_code, 403)
                with self.assertRaises(WebSocketDisconnect):
                    with client.websocket_connect(
                        f"{CONSOLES}/api/sessions/x/consoles/SW1", headers={"origin": origin}
                    ):
                        pass
        self.assertEqual(client.get("/api/tracks", headers={"origin": SITE}).status_code, 200)


class MyTracksTests(SiteTestCase):
    SECOND = "network-troubleshooting"

    def setUp(self):
        super().setUp()
        # A second path that shares the VLAN lab, whatever paths the real catalog has.
        path = [{"title": "Sample", "goal": "A sample.", "items": [{"lab": LAB}, {"lab": UNWRITTEN_LAB}]}]
        second = {**self.catalog["tracks"][self.SECOND], "modules": path}
        self.catalog = {**self.catalog, "tracks": {**self.catalog["tracks"], self.SECOND: second}}

    def mine(self, client):
        return [track["id"] for track in client.get("/api/my-tracks").json()]

    def test_tracks_can_be_joined_and_left_and_the_one_used_last_comes_first(self):
        client = self.open_site()
        self.assertEqual(self.mine(client), [])
        for track in ("ccna-foundations", self.SECOND):
            self.assertEqual(client.put(f"/api/my-tracks/{track}").status_code, 204)
        self.assertEqual(self.mine(client), [self.SECOND, "ccna-foundations"])
        client.post("/api/my-tracks/ccna-foundations/used")
        self.assertEqual(self.mine(client), ["ccna-foundations", self.SECOND])
        self.assertTrue(client.get(f"/api/tracks/{self.SECOND}").json()["mine"])
        # A lab in both tracks belongs to the one used last.
        self.assertEqual(client.get(f"/api/labs/{LAB}").json()["place"]["track"], "ccna-foundations")
        client.post(f"/api/my-tracks/{self.SECOND}/used")
        self.assertEqual(client.get(f"/api/labs/{LAB}").json()["place"]["track"], self.SECOND)

        client.delete(f"/api/my-tracks/{self.SECOND}")
        self.assertEqual(self.mine(client), ["ccna-foundations"])
        client.post(f"/api/my-tracks/{self.SECOND}/used")
        self.assertEqual(self.mine(client), ["ccna-foundations"])

    def test_a_track_without_a_path_cannot_be_joined(self):
        client = self.open_site()
        self.assertEqual(client.put("/api/my-tracks/it-foundations").status_code, 409)
        self.assertEqual(client.put("/api/my-tracks/nonsense").status_code, 404)

    def test_working_on_a_lab_joins_its_track_and_it_counts_as_done_in_both(self):
        client = self.open_site()
        session = self.start_without_setup(client)
        (track,) = client.get("/api/my-tracks").json()
        self.assertEqual(
            (track["id"], track["last"]["id"], track["running"]), ("ccna-foundations", LAB, [session["id"]])
        )
        client.post(f"/api/sessions/{session['id']}/finish", json={"completed": True})
        client.put(f"/api/my-tracks/{self.SECOND}")
        second, first = client.get("/api/my-tracks").json()
        self.assertEqual((first["labs_done"], second["labs_done"]), (1, 1))
        self.assertEqual(second["next"]["id"], UNWRITTEN_LAB)

    def test_progress_from_before_is_joined_once(self):
        store = LearningStore(self.folder / "learning.sqlite3")
        store.finish_lesson("what-a-vlan-does")
        with contextlib.closing(store._connect()) as connection, connection:
            connection.execute("DROP TABLE my_tracks")
        client = self.open_site()
        self.assertEqual(self.mine(client), ["ccna-foundations"])
        client.delete("/api/my-tracks/ccna-foundations")
        self.assertEqual(self.mine(self.open_site()), [])


class ProgressTestCase(SiteTestCase):
    TRACK = "ccna-foundations"

    def setUp(self):
        super().setUp()
        self.lesson = "what-a-vlan-does"
        labs = [
            item["lab"]
            for module in self.catalog["tracks"][self.TRACK]["modules"]
            for item in module["items"]
            if "lab" in item
        ]
        self.first, self.second, self.third, self.extra = labs[:4]
        modules = [
            {"title": "One", "goal": "", "items": [{"lesson": self.lesson}, {"lab": self.first}]},
            {"title": "Two", "goal": "", "items": [{"lab": self.second}, {"lab": self.third}]},
        ]
        track = {**self.catalog["tracks"][self.TRACK], "modules": modules, "extra_practice": [self.extra]}
        questions = [
            {"question": f"{number}?", "answers": ["Right", "Wrong"], "right_answer": 0, "explanation": "Because."}
            for number in range(3)
        ]
        check = {
            "title": "Where to start?",
            "introduction": "",
            "modules": [{"title": title, "questions": questions} for title in ("One", "Two")],
        }
        self.catalog = {
            **self.catalog,
            "tracks": {**self.catalog["tracks"], self.TRACK: track},
            "skill_checks": {self.TRACK: check},
        }
        self.client = self.open_site()
        self.client.put(f"/api/my-tracks/{self.TRACK}")
        self.store = LearningStore(self.folder / "learning.sqlite3")
        self.hour = 0

    def take(self, lab_id, completed, nodes=None):
        """Record a lab that was started and removed again, each one an hour after the last."""
        self.hour += 1
        session = self.store.add_session(lab_id, "main", "challenge")
        self.store.update_session(
            session["id"], status="removed", completed=completed, nodes={"R1": "1"} if nodes is None else nodes
        )
        self.store.update_session(session["id"], removed_at=f"2099-01-01T{self.hour:02}:00:00+00:00")

    def track(self):
        """Read the track from its own page, and make sure that My tracks says the same."""
        page = self.client.get(f"/api/tracks/{self.TRACK}").json()
        (mine,) = self.client.get("/api/my-tracks").json()
        for field in ("next", "module_progress", "labs_done", "lessons_done", "minutes_left", "leads_to"):
            self.assertEqual(page[field], mine[field], field)
        return page

    def suggested(self):
        following = self.track()["next"]
        return following and (following["id"], following["reason"])


class ProgressTests(ProgressTestCase):
    def test_a_new_learner_starts_at_the_beginning(self):
        self.assertEqual(self.suggested(), (self.lesson, "start"))

    def test_skipping_ahead_goes_on_from_there_and_returns_to_what_was_skipped(self):
        self.take(self.second, True)
        self.assertEqual(self.suggested(), (self.third, "next"))
        self.take(self.third, True)
        self.assertEqual(self.suggested(), (self.lesson, "skipped"))

    def test_an_unsolved_lab_is_suggested_again_until_something_else_is_done(self):
        self.take(self.first, False)
        self.assertEqual(self.suggested(), (self.first, "retry"))
        self.take(self.second, True)
        track = self.track()
        self.assertEqual((track["next"]["id"], track["next"]["reason"]), (self.third, "next"))
        items = {item["id"]: item for module in track["modules"] for item in module["items"]}
        self.assertEqual([name for name, item in items.items() if item["tried"]], [self.first])
        self.take(self.first, True)
        self.assertFalse(self.store.tried_labs())

    def test_a_lab_dropped_before_it_was_ready_does_not_count(self):
        self.take(self.third, False, nodes={})
        self.assertEqual(self.suggested(), (self.lesson, "start"))
        self.assertFalse(self.store.tried_labs())

    def test_a_running_lab_is_not_called_unsolved(self):
        self.take(self.first, False)
        session = self.store.add_session(self.first, "main", "challenge")
        self.store.update_session(session["id"], status="ready", nodes={"R1": "1"})
        self.assertFalse(self.store.tried_labs())

    def test_progress_is_counted_for_each_module(self):
        self.store.finish_lesson(self.lesson)
        self.take(self.second, True)
        track = self.track()
        self.assertEqual(
            [(module["title"], module["done"], module["count"]) for module in track["module_progress"]],
            [("One", 1, 2), ("Two", 1, 2)],
        )
        self.assertEqual((track["labs_done"], track["lab_count"]), (1, 3))
        self.assertEqual((track["lessons_done"], track["lesson_count"]), (1, 1))
        labs = self.catalog["scenarios"]
        self.assertEqual(track["minutes_left"], sum(labs[lab]["estimated_minutes"] for lab in (self.first, self.third)))

    def test_extra_practice_comes_after_the_path_and_then_nothing(self):
        self.store.finish_lesson(self.lesson)
        for lab in (self.first, self.second, self.third):
            self.take(lab, True)
        self.assertEqual(self.suggested(), (self.extra, "extra"))
        self.take(self.extra, True)
        self.assertIsNone(self.suggested())
        self.assertTrue(self.track()["leads_to"])

    def test_what_comes_after_a_lab_or_lesson_is_never_the_same_one(self):
        """The lesson page asks before the lesson is finished."""
        after = self.client.get(f"/api/lessons/{self.lesson}").json()["place"]["next"]
        self.assertEqual((after["id"], after["reason"]), (self.first, "next"))
        self.take(self.first, True)
        after = self.client.get(f"/api/lessons/{self.lesson}").json()["place"]["next"]
        self.assertEqual(after["id"], self.second)
        self.take(self.second, True)
        self.take(self.third, False)
        after = self.client.get(f"/api/labs/{self.third}").json()["place"]["next"]
        self.assertEqual((after["id"], after["reason"]), (self.lesson, "skipped"))


class SkillCheckTests(ProgressTestCase):
    def setUp(self):
        super().setUp()
        self.address = f"/api/tracks/{self.TRACK}/skill-check"

    def answer(self, *modules):
        """Take the check with this many right answers in each module, and "I'm not sure" for the rest."""
        given = [0 if index < right else None for right in modules for index in range(3)]
        response = self.client.post(self.address, json={"answers": given})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_the_right_answers_stay_hidden_until_the_check_is_taken(self):
        check = self.client.get(self.address).json()
        self.assertEqual((len(check["questions"]), check["taken"]), (6, False))
        self.assertEqual(set(check["questions"][0]), {"module", "question", "answers"})
        result = self.answer(3, 1)
        self.assertEqual(result["questions"][0]["right_answer"], 0)
        self.assertTrue(self.client.get(self.address).json()["taken"])

    def test_it_starts_at_the_first_module_with_something_new(self):
        result = self.answer(2, 1)
        self.assertEqual([module["known"] for module in result["modules"]], [True, False])
        self.assertEqual((result["start"], result["next"]["id"]), ("Two", self.second))
        self.assertEqual(self.suggested(), (self.second, "placed"))
        self.assertEqual([module["known"] for module in self.track()["modules"]], [True, False])
        self.assertEqual(self.track()["module_progress"][0]["done"], 0)

    def test_known_modules_wait_until_after_the_extra_practice(self):
        self.answer(3, 0)
        self.take(self.second, True)
        self.assertEqual(self.suggested(), (self.third, "next"))
        self.take(self.third, True)
        self.assertEqual(self.suggested(), (self.extra, "practice"))
        self.take(self.extra, True)
        self.assertEqual(self.suggested(), (self.lesson, "known"))

    def test_working_in_a_known_module_goes_on_in_there(self):
        self.answer(0, 3)
        self.take(self.second, True)
        self.assertEqual(self.suggested(), (self.third, "next"))
        self.take(self.third, True)
        self.assertEqual(self.suggested(), (self.lesson, "skipped"))

    def test_a_new_result_counts_more_than_older_work(self):
        self.store.finish_lesson(self.lesson)
        self.assertEqual(self.suggested(), (self.first, "next"))
        self.answer(3, 0)
        self.assertEqual(self.suggested(), (self.second, "placed"))

    def test_somebody_who_knows_everything_gets_practice(self):
        result = self.answer(3, 2)
        self.assertEqual((result["start"], result["next"]["id"]), ("", self.extra))
        self.assertTrue(result["leads_to"])

    def test_the_result_can_be_ignored(self):
        self.answer(3, 0)
        self.assertEqual(self.client.delete(self.address).status_code, 204)
        self.assertEqual(self.suggested(), (self.lesson, "start"))

    def test_taking_it_joins_the_track(self):
        self.client.delete(f"/api/my-tracks/{self.TRACK}")
        self.answer(0, 0)
        self.assertEqual(self.suggested(), (self.lesson, "placed"))

    def test_answers_that_do_not_fit_are_refused(self):
        for answers in ([0], [0] * 5 + [9], [0] * 5 + [-1]):
            self.assertEqual(self.client.post(self.address, json={"answers": answers}).status_code, 422)
        self.assertFalse(self.client.get(self.address).json()["taken"])

    def test_a_track_without_a_check_says_so(self):
        self.assertEqual(self.client.get("/api/tracks/ccnp-encor/skill-check").status_code, 404)
        self.assertIsNone(self.client.get("/api/tracks/ccnp-encor").json()["skill_check"])


class ServerListTests(unittest.TestCase):
    def test_reads_old_and_new_settings(self):
        self.assertEqual(ServerList.from_settings({"gns3_server": "http://one"}).choose().id, "main")
        servers = ServerList.from_settings(
            {
                "gns3_server": "http://old",
                "gns3_servers": [{"id": "a", "url": "http://a"}, {"id": "b", "url": "http://b"}],
            }
        )
        self.assertEqual(servers.choose().url, "http://a")
        self.assertEqual(servers.get("b").url, "http://b")

    def test_refuses_settings_that_would_mix_up_servers(self):
        for entries in ([{"id": "a"}], [{"id": "a", "url": "x"}, {"id": "a", "url": "y"}]):
            with self.subTest(entries), self.assertRaises(ValueError):
                ServerList.from_settings({"gns3_servers": entries})


class SeparateSitesTests(SiteTestCase):
    def test_a_named_site_puts_its_name_on_its_labs_and_reports_its_backups(self):
        settings = {"gns3_server": self.gns3.url}
        copies = self.folder / "copies"
        copies.mkdir()
        app = create_app(
            self.catalog,
            ServerList.from_settings(settings),
            settings,
            self.folder,
            self.folder / "build",
            instance="home",
            backups=BackupSchedule(Backups(self.folder, copies, "home")),
        )
        with TestClient(app, base_url=SITE) as client:
            session = self.start_without_setup(client)
            (project,) = self.gns3.respond("GET", "/v2/projects", None)
            self.assertTrue(project["name"].startswith(f"NetOpsLabs_home_{LAB}_"), project["name"])
            client.post(f"/api/sessions/{session['id']}/finish", json={"completed": True})
            status = client.get("/api/status").json()
        self.assertEqual((status["instance"], status["backups"]["working"]), ("home", True))

    def test_a_site_without_a_backup_folder_does_not_warn(self):
        self.assertIsNone(self.open_site().get("/api/status").json()["backups"])

    def test_says_whether_somebody_is_using_it(self):
        client = self.open_site()

        def activity():
            return client.get("/api/status").json()["activity"]

        self.assertEqual(activity(), {"labs_building": 0, "open_consoles": 0, "last_active": None})
        started = client.post("/api/sessions", json={"lab_id": LAB}).json()
        self.assertEqual(activity()["labs_building"], 1)
        self.wait_until_built(client, started["id"])
        self.assertEqual(activity()["labs_building"], 0)
        at_start = activity()["last_active"]

        time.sleep(1.1)
        with client.websocket_connect(f"{CONSOLES}/api/sessions/{started['id']}/consoles/USER_PC") as computer:
            self.read_until(computer, b"/ # ")
            self.assertEqual((activity()["open_consoles"], activity()["last_active"]), (1, at_start))
            computer.send_json({"type": "ip route\r"})
            self.read_until(computer, b"default via")
            self.assertGreater(activity()["last_active"], at_start)
        deadline = time.time() + 5
        while activity()["open_consoles"]:
            self.assertLess(time.time(), deadline)
            time.sleep(0.02)


class StoreTests(unittest.TestCase):
    def test_a_status_changes_only_from_the_expected_one(self):
        with tempfile.TemporaryDirectory() as folder:
            store = LearningStore(Path(folder) / "learning.sqlite3")
            session = store.add_session(LAB, "main", "guided")
            self.assertTrue(store.update_session(session["id"], only_if_status="building", status=FAILED))
            self.assertFalse(store.update_session(session["id"], only_if_status="building", status="ready"))
            store.update_session(session["id"], status=REMOVED)
            self.assertEqual(store.current_sessions(), [])
            self.assertIsNotNone(store.session(session["id"])["removed_at"])


class DeviceConsoleTests(unittest.IsolatedAsyncioTestCase):
    async def test_only_new_text_asks_where_the_cursor_is(self):
        reader = asyncio.StreamReader()
        console = DeviceConsole(reader, Mock())
        first = console.open_window()
        reader.feed_data(b"/ # \x1b[6n")
        self.assertEqual(await first.get(), b"/ # \x1b[6n")
        self.assertEqual(await console.open_window().get(), b"/ # ")
        await console.close()


class TelnetDecoderTests(unittest.TestCase):
    def test_separates_text_from_commands_wherever_the_data_is_cut(self):
        data = b"\xff\xfb\x01Hi\xff\xfd\x1f\xff\xff there\xff\xfa\x18\x01\xff\xf0!\xff\xf1"
        expected_reply = b"\xff\xfd\x01" + b"\xff\xfc\x1f"
        for cut in range(len(data) + 1):
            with self.subTest(cut):
                decoder = TelnetDecoder()
                parts = [decoder.feed(data[:cut]), decoder.feed(data[cut:])]
                self.assertEqual(b"".join(text for text, _ in parts), b"Hi\xff there!")
                self.assertEqual(b"".join(reply for _, reply in parts), expected_reply)

    def test_answers_a_repeated_request_once(self):
        decoder = TelnetDecoder()
        decoder.feed(b"\xff\xfb\x01")
        self.assertEqual(decoder.feed(b"\xff\xfb\x01"), (b"", b""))

    def test_typed_text_cannot_become_a_command(self):
        self.assertNotIn(b"\xff", encode("ÿ é"))


if __name__ == "__main__":
    unittest.main()
