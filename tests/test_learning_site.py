import asyncio
import contextlib
import io
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from netops_labs.catalog.loader import load_catalog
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
UNWRITTEN_LAB = "ccna_na_portfast_missing"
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
        self.assertEqual(self.gns3.respond("GET", "/v2/projects", None), [])

    def test_a_lab_stays_listed_when_its_server_does_not_answer(self):
        client = self.open_site()
        session = self.start_without_setup(client)
        address = f"/api/sessions/{session['id']}"
        with patch("netops_labs.learning.lab_runner.delete_project", side_effect=RuntimeError("Too busy.")):
            answer = client.post(f"{address}/finish", json={"completed": True})
        self.assertEqual(answer.status_code, 409)
        self.assertIn("still on the server. Too busy.", answer.json()["detail"])
        self.assertEqual(client.get(address).json()["status"], "ready")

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
