"""Check My Work: the hints, sharing a console with the learner, and the whole way through the site."""

import argparse
import asyncio
import copy
import json
import time
import unittest
import unittest.mock
from pathlib import Path

from support.simulated_devices import CiscoDevice, Computer, Device, SimulatedConsole, SimulatedLab
from test_learning_site import CONSOLES, LAB, SiteTestCase

from netops_labs.catalog.checks_file import parse_checks
from netops_labs.catalog.loader import load_catalog
from netops_labs.consoles.cisco import should_push_node
from netops_labs.consoles.screen_text import read_prompt, show_text
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs
from netops_labs.labs.faults import render_start_and_finish
from netops_labs.learning import diagnosis
from netops_labs.learning.diagnosis import devices_near_first, find_cause, write_hint

try:
    from netops_labs.web import consoles, work_checks
    from netops_labs.web.consoles import ConsoleBusy, ConsoleHub
except ImportError:
    consoles = None

ROUTE = "ccna_ip_static_route_missing"
NAT = "ccna_svc_nat_inside_outside_swapped"


def a_lab_without_checks():
    """The first lab, by name, with neither automatic checks nor questions."""
    labs = Path("catalogs") / "labs"
    for folder in sorted(labs.iterdir()):
        if (
            (folder / "lab.json").is_file()
            and not (folder / "checks.json").exists()
            and not (folder / "questions.md").exists()
        ):
            return folder.name
    raise AssertionError("no lab without checks or questions")


class ScreenTextTests(unittest.TestCase):
    def test_nxos_prompts_use_the_cisco_parser(self):
        for mode in ("", "(config)", "(config-if)"):
            with self.subTest(mode=mode):
                prompt = f"NX1{mode}#"
                line = read_prompt(f"\r\n{prompt}", is_cisco=True)
                self.assertEqual((line.prompt, line.typed, line.mode), (prompt, "", mode))

    def test_reads_what_is_on_the_line(self):
        cases = {
            ("\r\nR1#", True): ("R1#", ""),
            ("\r\nSW1(config-if)#swit", True): ("SW1(config-if)#", "swit"),
            ("\r\nR1#shoe\b \b\b \bow ip", True): ("R1#", "show ip"),
            ("\r\n/ # \x1b[6n", False): ("/ # ", ""),
            ("\r\n/ # pinh\b\x1b[Jg 10.1", False): ("/ # ", "ping 10.1"),
            ("\r\n\x1b]0;root@PC1:~\x07\x1b[?2004h[root@PC1 ~]# ls", False): ("[root@PC1 ~]# ", "ls"),
            ("\r\nalpine:~# [   64.226835] block vda: ready", False): ("alpine:~# ", ""),
        }
        for (raw, is_cisco), expected in cases.items():
            with self.subTest(raw):
                line = read_prompt(raw, is_cisco)
                self.assertEqual((line.prompt, line.typed), expected)

    def test_finds_a_prompt_that_kernel_messages_covered(self):
        prompt = "[cloud-user@rhel9 ~]$ "
        raw = (
            f"\r\n{prompt}[   75.059931] hrtimer: interrupt took 3541332 ns\r\n"
            "[   77.716217] block vda: the capability attribute has been deprecated.\r\n"
        )
        line = read_prompt(raw, is_cisco=False)
        self.assertEqual((line.prompt, line.typed), (prompt, ""))
        # A command that was entered may still be running, whatever the kernel says.
        self.assertIsNone(read_prompt(f"\r\n{prompt}sleep 60\r\n[   75.059931] hrtimer: slow\r\n", is_cisco=False))
        self.assertIsNone(read_prompt(f"\r\n{prompt}\r\n[   75.059931] hrtimer: slow\r\n", is_cisco=False))

    def test_knows_when_there_is_no_prompt(self):
        for raw, is_cisco in (
            ("\r\nR1#ping 10.0.0.1\r\n!!!", True),
            ("\r\nPassword: ", True),
            (" --More-- ", True),
            ("\r\n64 bytes from 10.0.0.1: seq=3 ttl=64 time=1.1 ms\r\n", False),
            ("\r\nPC1 login: ", False),
            ("\r\n> ", False),
        ):
            with self.subTest(raw):
                self.assertIsNone(read_prompt(raw, is_cisco))

    def test_text_that_was_shown_in_pages_reads_as_one(self):
        self.assertEqual(show_text("a\n --More-- " + "\b" * 10 + " " * 10 + "\b" * 10 + " b"), "a\n b")


class SlowPing(Computer):
    """A computer whose ping goes on until it is stopped."""

    def run(self, command):
        if command == "ping 10.0.0.1":
            time.sleep(1.5)
        return super().run(command)


class SlowSwitch(CiscoDevice):
    def run(self, command):
        if "running-config" in command:
            time.sleep(1.5)
        return super().run(command)


class Chatty(CiscoDevice):
    def run(self, command):
        rows = super().run(command)
        return ["*Dec 28 18:00:00.123: %OSPF-5-ADJCHG: Process 1, Nbr 2.2.2.2 from LOADING to FULL", *rows]


@unittest.skipIf(consoles is None, "needs install/requirements-web.txt")
class NexusWorkCheckTests(unittest.IsolatedAsyncioTestCase):
    async def test_failed_check_reads_a_paged_nexus_config_and_hints_at_the_area(self):
        catalog = load_catalog(None)
        lab_id = "dc_nxos_vpc_feature_missing"
        lab = catalog["scenarios"][lab_id]
        topology = catalog["topologies"][lab["topology"]]
        folders = resolve_template_dirs(argparse.Namespace(template_dir=None), catalog)
        start, finish = render_start_and_finish(create_template_environment(folders), topology, lab, "alpine")

        # Use the real console client with a scripted NX-OS peer. A space is required to see the config.
        sent = []
        prompt = b"NX1(config-if)#"

        async def nexus(reader, writer):
            try:
                while data := await reader.readuntil(b"\r"):
                    sent.append(data)
                    writer.write(data + b"\n")
                    if data == b"show vpc brief\r":
                        writer.write(b"vPC is not enabled\r\n")
                    elif data == b"show running-config\r":
                        writer.write(b"!Command: show running-config\r\n--More--")
                        await writer.drain()
                        sent.append(await reader.readexactly(1))
                        if sent[-1] != b" ":
                            return
                        writer.write(b"\b" * 8 + b" " * 8 + b"\b" * 8)
                        writer.write(start["NX1"].replace("\n", "\r\n").encode() + b"\r\n")
                    elif data != b"\r":
                        writer.write(b"% Invalid command at '^' marker.\r\n")
                    writer.write(prompt)
                    await writer.drain()
            except asyncio.IncompleteReadError:
                pass
            finally:
                writer.close()
                await writer.wait_closed()

        server = await asyncio.start_server(nexus, "127.0.0.1", 0)
        async def close_server():
            server.close()
            await server.wait_closed()

        self.addAsyncCleanup(close_server)
        hub = ConsoleHub()
        self.addAsyncCleanup(hub.close_all)
        address = unittest.mock.AsyncMock(return_value=server.sockets[0].getsockname())

        # Keep NX1's real catalog node; replace the remaining devices and persistence with test doubles.
        topology = {**topology, "nodes": {"NX1": topology["nodes"]["NX1"]}, "links": []}
        catalog["topologies"][lab["topology"]] = topology
        lab["automatic_checks"] = {"settle_seconds": 0, "checks": [{
            "title": "The vPC peer link is up", "device": "NX1", "command": "show vpc brief",
            "shows": "Peer status.*adjacency formed", "passes_at_start": False,
        }]}
        store = unittest.mock.Mock()
        store.last_check.return_value = None
        store.first_settings.return_value = {}
        runner = unittest.mock.Mock()
        runner.resetting.return_value = None
        runner.start_and_finish.return_value = {"NX1": (start["NX1"], finish["NX1"])}
        work = work_checks.WorkChecks(catalog, runner, store, hub, "alpine", address)
        session = {"id": "lab", "lab_id": lab_id, "status": work_checks.READY}
        self.assertEqual(work._kind(topology, "NX1"), "nxos")

        work.start(session)
        await asyncio.wait_for(work.running("lab").task, 8)
        outcome = store.save_last_check.call_args.args[1]
        # NX-OS accepts show commands directly in configuration mode (no IOS-style "do").
        self.assertEqual(sent, [b"\r", b"show vpc brief\r", b"show running-config\r", b" "])
        self.assertEqual(outcome["results"][0]["state"], work_checks.FAILS)
        self.assertEqual(outcome["not_read"], [])
        self.assertIn("vPC on NX1", outcome["hint"])
        self.assertNotIn("feature vpc", outcome["hint"])
        console = await hub.connect("lab", "NX1", address)
        self.assertTrue(console._recent().endswith(prompt.decode()))
        self.assertNotIn("show running-config", console._recent())
        with self.assertRaisesRegex(ConsoleBusy, "NX1 did not accept"):
            await work.ask(session, "NX1", "show bananas")


@unittest.skipIf(consoles is None, "needs install/requirements-web.txt")
class ShareConsoleTests(unittest.IsolatedAsyncioTestCase):
    async def open(self, device: Device):
        server = SimulatedConsole(device)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        hub = ConsoleHub()
        self.addAsyncCleanup(hub.close_all)

        async def address():
            return "127.0.0.1", server.port

        self.server = server
        return await hub.connect("lab", device.name, address)

    @staticmethod
    async def screen(console):
        await asyncio.sleep(0.4)
        return bytes(console._shown).decode()

    async def test_the_learner_sees_nothing_and_keeps_a_half_typed_command_and_the_mode(self):
        console = await self.open(CiscoDevice("SW1", SimulatedLab()))
        await console.run(["configure terminal", "interface Ethernet0/1"])
        await console.type("switchport acc")
        before = await self.screen(console)
        self.assertTrue(before.endswith("SW1(config-if)#switchport acc"))

        answer = await console.ask("show running-config", "SW1", kind="cisco")
        self.assertIn("interface Ethernet0/1", answer)
        self.assertNotIn("SW1", answer)
        self.assertEqual(await self.screen(console), before)
        await console.type("ess vlan 10\r")
        await self.screen(console)
        self.assertEqual(self.server.device.lab.vlans, {"Ethernet0/1": 10})

    async def test_what_is_typed_meanwhile_comes_after_the_answer(self):
        console = await self.open(Computer("USER_PC", SimulatedLab()))
        asking = asyncio.create_task(console.ask("ping -c 4 192.168.10.1", "USER_PC", kind="computer"))
        await asyncio.sleep(0.8)
        await console.type("echo hello\r")
        self.assertIn("100% packet loss", await asking)
        shown = await self.screen(console)
        self.assertNotIn("packet loss", shown)
        self.assertIn("/ # echo hello\r\nhello\r\n", shown)

    async def test_what_is_typed_while_a_switch_is_read_arrives_whole(self):
        console = await self.open(SlowSwitch("SW1", SimulatedLab()))
        await console.run(["configure terminal", "interface Ethernet0/1"])
        await self.screen(console)
        asking = asyncio.create_task(console.ask("show running-config", "SW1", kind="cisco"))
        await asyncio.sleep(0.8)
        for key in "description test\r":
            await console.type(key)
        self.assertNotIn("description test", await asking)
        self.assertTrue((await self.screen(console)).endswith("SW1(config-if)#description test\r\nSW1(config-if)#"))
        self.assertEqual(self.server.device.config["Ethernet0/1"], ["description test"])

    async def test_nothing_is_typed_while_a_command_runs(self):
        console = await self.open(SlowPing("USER_PC", SimulatedLab()))
        await self.screen(console)
        await console.type("ping 10.0.0.1\r")
        with unittest.mock.patch.object(consoles, "SECONDS_TO_REACH_A_PROMPT", 0.6):
            with self.assertRaisesRegex(ConsoleBusy, "USER_PC is busy.*Ctrl\\+C"):
                await console.ask("ip route", "USER_PC", kind="computer")
        await asyncio.sleep(1.5)
        self.assertNotIn("ip route", await self.screen(console))

    async def test_messages_of_the_device_still_reach_the_learner(self):
        console = await self.open(Chatty("R1", SimulatedLab()))
        answer = await console.ask("show ip interface brief", "R1", kind="cisco")
        self.assertNotIn("ADJCHG", answer)
        shown = await self.screen(console)
        self.assertIn("ADJCHG", shown)
        self.assertNotIn("192.168.10.1", shown)
        self.assertTrue(shown.endswith("R1#"))

    async def test_a_refused_command_is_no_answer(self):
        console = await self.open(CiscoDevice("R1", SimulatedLab()))
        with self.assertRaisesRegex(ConsoleBusy, "did not accept"):
            await console.ask("show bananas", "R1", kind="cisco")

    async def test_only_commands_that_change_something_need_time_to_settle(self):
        console = await self.open(CiscoDevice("R1", SimulatedLab()))
        await self.screen(console)
        for key in "show ip interface brief\r":
            await console.type(key)
        await self.screen(console)
        self.assertEqual(console.last_change, consoles.NEVER)
        for key in "configure terminal\r":
            await console.type(key)
        self.assertGreater(console.last_change, consoles.NEVER)


class HintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(None)
        folders = resolve_template_dirs(argparse.Namespace(template_dir=None), cls.catalog)
        cls.environment = create_template_environment(folders)

    def rendered(self, lab_id):
        lab = self.catalog["scenarios"][lab_id]
        topology = self.catalog["topologies"][lab["topology"]]
        start, finished = render_start_and_finish(self.environment, topology, lab, "alpine")
        self.computers = {name for name, node in topology["nodes"].items() if not should_push_node(node)}
        return {device: (start[device], finished[device]) for device in start}

    def find(self, lab_id, change=lambda now: None, worked_at_start=False, with_first=True):
        """Say what is found when the devices show what the builder made, with a change."""
        rendered = self.rendered(lab_id)
        before = {device: texts[0] for device, texts in rendered.items() if device not in self.computers}
        now = dict(before)
        change(now)
        topology = self.catalog["topologies"][self.catalog["scenarios"][lab_id]["topology"]]
        return find_cause(
            rendered=rendered,
            before=before if with_first else {},
            now=now,
            computers=self.computers,
            near_first=devices_near_first(topology["links"], list(rendered), "PC1"),
            worked_at_start=worked_at_start,
        )

    def add(self, device, text):
        return lambda now: now.update({device: now[device].replace("\nend\n", "\n") + text + "\nend\n"})

    def test_every_lab_with_checks_leads_to_the_device_with_the_fault(self):
        for lab_id, lab in self.catalog["scenarios"].items():
            if "automatic_checks" not in lab:
                continue
            with self.subTest(lab_id):
                finding = self.find(lab_id)
                self.assertIn(finding.device, {part["device"] for part in lab["automatic_checks"]["solution"]})
                self.assertIsNot(finding.area, diagnosis.OTHER)
                self.assertFalse(finding.changed_by_learner)

    def test_no_hint_holds_the_repair(self):
        for lab_id, lab in self.catalog["scenarios"].items():
            if "automatic_checks" not in lab:
                continue
            finding = self.find(lab_id)
            hints = [write_hint(finding, level, lab["hints"], "B", "A", True) for level in (1, 2, 3)]
            self.assertEqual(len(set(hints)), 3, lab_id)
            for part in lab["automatic_checks"]["solution"]:
                for command in part["commands"]:
                    if command not in ("configure terminal", "end"):
                        self.assertNotIn(command.strip(), " ".join(hints), lab_id)

    def test_the_repaired_lab_has_nothing_left_to_find(self):
        for with_first in (True, False):
            solved = self.add("R1", "ip route 192.168.20.0 255.255.255.0 10.12.12.2")
            self.assertIsNone(self.find(ROUTE, solved, with_first=with_first))

    def test_rendered_nxos_vpc_and_trunk_faults_have_specific_areas(self):
        lab_id = "dc_nxos_vpc_feature_missing"
        _, finished = self.rendered(lab_id)["NX1"]
        lines = diagnosis.read_lines(finished)
        self.assertIn(("", "feature vpc"), lines)
        self.assertIn(("vpc domain 10", ""), lines)
        self.assertIn(("interface port-channel10", "vpc peer-link"), lines)
        for scenario, device, area in (
            (lab_id, "NX1", "vPC on {device}"),
            ("dc_nxos_peer_link_vlan_missing", "NX2", "the trunks on {device}"),
        ):
            with self.subTest(lab_id=scenario):
                finding = self.find(scenario, with_first=False)
                self.assertEqual((finding.device, finding.area.name), (device, area))

    def test_global_multicast_lines_have_their_own_area(self):
        finding = self.find("mcast_wrong_rp_address", with_first=False)
        self.assertEqual((finding.device, finding.area), ("R3_SOURCE", diagnosis.MULTICAST))

    def test_the_multicast_area_covers_multicast_routing(self):
        finding = self.find("mcast_multicast_routing_disabled", with_first=False)
        self.assertEqual((finding.device, finding.area), ("R2_RECEIVER", diagnosis.MULTICAST))

    def test_a_wrong_attempt_stays_in_the_same_area(self):
        finding = self.find(ROUTE, self.add("R1", "ip route 192.168.20.0 255.255.255.0 10.12.12.9"))
        self.assertEqual((finding.device, finding.area, finding.tried), ("R1", diagnosis.STATIC_ROUTES, True))
        self.assertIn("isn’t right yet", write_hint(finding, 1, ["", "", ""], "B", "A", True))

    def test_a_mistake_of_the_learner_is_told_apart(self):
        def shut(now):
            self.add("R2", "interface Ethernet0/0\n shutdown")(now)

        broken = self.find(ROUTE, shut, worked_at_start=True)
        self.assertEqual((broken.device, broken.area), ("R2", diagnosis.PORT_STATE))
        self.assertTrue(broken.changed_by_learner)
        hints = [write_hint(broken, level, ["lab"] * 3, "B", "A", True) for level in (1, 2, 3)]
        self.assertIn("changed since the lab started", hints[0])
        self.assertIn("show ip interface brief", hints[1])
        self.assertIn("Start over", hints[2])
        self.assertNotIn("lab", hints)
        # What never worked is more likely the lab's own fault.
        self.assertEqual(self.find(ROUTE, shut).device, "R1")

    def test_a_note_on_a_port_is_no_mistake(self):
        def describe(now):
            self.add("R1", "ip route 192.168.20.0 255.255.255.0 10.12.12.2")(now)
            now["R2"] = now["R2"].replace("interface Ethernet0/0\n", "interface Ethernet0/0\n description to R1\n")

        self.assertIsNone(self.find(ROUTE, describe))

    def test_a_computer_with_another_address_is_found(self):
        shown = "2: eth0: <UP>\n    inet {}/24 scope global eth0\n       valid_lft {}sec\ndefault via 10.0.0.1 dev eth0"
        found = []
        for address, seconds in (("10.0.0.5", 80), ("10.0.0.6", 80)):
            cause = find_cause(
                rendered={"PC1": ("ip addr add", "ip addr add")},
                before={"PC1": shown.format("10.0.0.5", 100)},
                now={"PC1": shown.format(address, seconds)},
                computers={"PC1"},
                near_first=["PC1"],
                worked_at_start=True,
            )
            found.append(cause and cause.area)
        self.assertEqual(found, [None, diagnosis.COMPUTER])

    def test_short_and_long_port_names_are_the_same(self):
        self.assertEqual(
            diagnosis.read_lines("interface Gi0/1\n switchport access vlan 10"),
            diagnosis.read_lines("interface GigabitEthernet0/1\n switchport access vlan 10"),
        )

    def test_without_a_finding_the_hint_follows_the_path(self):
        self.assertIn("“A” works and “B” doesn’t", write_hint(None, 1, ["1", "2", "3"], "B", "A", True))
        self.assertEqual(write_hint(None, 2, ["1", "2", "3"], "B", "A", False), "2")


class SimulatedLabTestCase(SiteTestCase):
    """A lab whose devices answer, with checks for it."""

    def setUp(self):
        super().setUp()
        checks = {
            "settle_seconds": 0,
            "fault": [{"device": "SW1", "command": "show running-config", "shows": "access vlan 99"}],
            "checks": [
                {
                    "title": "MGMT_PC reaches its gateway",
                    "device": "MGMT_PC",
                    "command": "ping -c 4 192.168.99.1",
                    "shows": r"[1-9]\d* packets received",
                    "passes_at_start": True,
                },
                {
                    "title": "USER_PC reaches its gateway",
                    "device": "USER_PC",
                    "command": "ping -c 4 192.168.10.1",
                    "shows": r"[1-9]\d* packets received",
                },
            ],
            "solution": [{"device": "SW1", "commands": ["configure terminal", "switchport access vlan 10", "end"]}],
        }
        self.catalog = copy.deepcopy(self.catalog)
        self.catalog["scenarios"][LAB]["automatic_checks"] = parse_checks(checks)

        # Typing the settings over telnet, as the lab builder does, takes most of a minute.
        for name, result in (("push_cisco_configs", self.set_up), ("push_endpoint_configs", lambda *_, **__: [])):
            patcher = unittest.mock.patch(f"netops_labs.labs.builder.{name}", side_effect=result)
            patcher.start()
            self.addCleanup(patcher.stop)

    def set_up(self, _name, _topology, _nodes, configs, *_args, **_options):
        for device in ("R1", "SW1"):
            for line in ["configure terminal", *configs[device].splitlines(), "end"]:
                self.gns3.consoles[device].device.run(line.strip())
        return []

    def start_lab(self, client, mode="challenge"):
        session = client.post("/api/sessions", json={"lab_id": LAB, "mode": mode}).json()
        session = self.wait_until_built(client, session["id"])
        self.assertEqual((session["status"], session["problems"]), ("ready", []))
        return f"/api/sessions/{session['id']}"

    def check(self, client, address):
        answer = client.post(f"{address}/check")
        self.assertEqual(answer.status_code, 202, answer.text)
        deadline = time.time() + 60
        while time.time() < deadline:
            answer = client.get(address)
            if answer.json()["check"]["state"] != "running":
                return answer
            time.sleep(0.05)
        self.fail("the check did not end")

    def type(self, client, address, device, *commands):
        with client.websocket_connect(f"{CONSOLES}{address}/consoles/{device}") as console:
            # A comment that was not on the screen before shows that everything has been typed.
            done = f"! {time.monotonic()}"
            console.send_json({"run": [*commands, done]})
            self.read_until(console, done.encode() + b"\r\n")


class CheckMyWorkTests(SimulatedLabTestCase):
    def test_from_the_first_failure_to_the_solved_lab(self):
        client = self.open_site()
        address = self.start_lab(client)
        self.assertIsNone(client.get(address).json()["check"])
        hints = self.catalog["scenarios"][LAB]["hints"]

        first = self.check(client, address).json()["check"]
        self.assertEqual(first["state"], "failed")
        self.assertEqual([each["state"] for each in first["results"]], ["works", "fails"])
        self.assertEqual(first["hint"]["text"], "Look closer at how SW1 puts its ports into VLANs.")
        texts = [self.check(client, address).json()["check"]["hint"]["text"] for _ in range(3)]
        self.assertEqual(texts, [hints[1], hints[2], hints[2]])

        # A wrong attempt, and then the right one.
        port = ("configure terminal", "interface Ethernet0/1")
        self.type(client, address, "SW1", *port, "switchport access vlan 20", "end")
        self.assertEqual(self.check(client, address).json()["check"]["state"], "failed")
        self.type(client, address, "SW1", *port, "switchport access vlan 10", "end")
        solved = self.check(client, address).json()["check"]
        self.assertEqual((solved["state"], solved["hint"]), ("solved", None))
        self.assertEqual(self.open_site().get(address).json()["check"], solved)

    def test_a_mistake_of_the_learner_gets_its_own_hint(self):
        client = self.open_site()
        address = self.start_lab(client)
        self.type(client, address, "SW1", "configure terminal", "interface e0/2", "switchport access vlan 1", "end")
        result = self.check(client, address).json()["check"]
        self.assertEqual([each["state"] for each in result["results"]], ["fails", "fails"])
        self.assertIn("Something there has changed since the lab started", result["hint"]["text"])

    def test_nothing_but_titles_and_the_hint_reaches_a_challenge(self):
        client = self.open_site()
        address = self.start_lab(client)
        shown = json.dumps(self.check(client, address).json()["check"]) + client.get("/api/sessions").text
        for giveaway in ("ping -c", "packets received", "vlan 10", "vlan 99", "access vlan", "passes_at_start"):
            self.assertNotIn(giveaway, shown)
        self.assertIsNone(client.get(address).json()["check"]["hint"]["step"])
        guided = client.patch(address, json={"mode": "guided"}).json()
        step = guided["steps"][guided["check"]["hint"]["step"]]
        self.assertIn("switchport access vlan 10", str(step["command_groups"]))

    def test_a_slow_lab_says_not_yet_once_nothing_is_left_to_repair(self):
        self.catalog["scenarios"][LAB]["automatic_checks"]["settle_seconds"] = 400
        client = self.open_site()
        address = self.start_lab(client)
        port = ("configure terminal", "interface Ethernet0/1")
        with (
            unittest.mock.patch.object(work_checks, "LONGEST_WAIT", 0),
            unittest.mock.patch.object(SimulatedLab, "can_reach", return_value=False),
        ):
            self.type(client, address, "SW1", *port, "switchport access vlan 20", "end")
            wrong = self.check(client, address).json()["check"]
            self.type(client, address, "SW1", *port, "switchport access vlan 10", "switchport voice vlan 20", "end")
            right = self.check(client, address).json()["check"]
        self.assertEqual(wrong["state"], "failed")
        self.assertEqual((right["state"], right["minutes_left"], right["hint"]), ("settling", 20, None))

    def test_a_lab_without_checks_says_so(self):
        client = self.open_site()
        session = self.start_without_setup(client, a_lab_without_checks(), mode="challenge")
        self.assertFalse(session["lab"]["checked"])
        answer = client.post(f"/api/sessions/{session['id']}/check")
        self.assertEqual((answer.status_code, answer.json()["detail"]), (409, "This lab can’t check your work yet."))

    def test_a_busy_console_is_named_and_costs_no_hint(self):
        client = self.open_site()
        address = self.start_lab(client)
        with unittest.mock.patch.object(consoles.DeviceConsole, "ask", side_effect=ConsoleBusy("USER_PC is busy.")):
            result = self.check(client, address).json()["check"]
        self.assertEqual((result["state"], result["hint"]), ("unclear", None))
        self.assertEqual(result["results"][1]["note"], "USER_PC is busy.")
        self.assertEqual(self.check(client, address).json()["check"]["hint"]["level"], 1)

    def test_a_switch_that_cannot_be_read_is_named_beside_the_hint(self):
        client = self.open_site()
        address = self.start_lab(client)
        self.type(client, address, "SW1", "disable")
        result = self.check(client, address).json()["check"]
        self.assertEqual(result["state"], "failed")
        self.assertEqual(len(result["hint"]["not_read"]), 1)
        self.assertRegex(result["hint"]["not_read"][0], "^SW1 did not accept .* Type “enable” on its console")
        self.assertIn("it is admin", str(client.get(address).json()["lab"]["notes"]))
        self.type(client, address, "SW1", "enable")
        self.assertEqual(self.check(client, address).json()["check"]["hint"]["not_read"], [])

        # The same for a console that waits at --More--.
        advice = "SW1 is waiting to show more text."
        ask = consoles.DeviceConsole.ask

        async def more_on_the_switch(console, command, device, kind):
            if device == "SW1":
                raise ConsoleBusy(advice)
            return await ask(console, command, device, kind)

        with unittest.mock.patch.object(consoles.DeviceConsole, "ask", more_on_the_switch):
            result = self.check(client, address).json()["check"]
        self.assertEqual(result["hint"]["not_read"], [advice])

    def test_a_lab_can_be_removed_or_started_over_during_a_check(self):
        client = self.open_site()
        address = self.start_lab(client)
        client.post(f"{address}/check")
        self.assertEqual(client.post(f"{address}/reset", json={}).status_code, 202)
        session = self.wait_until_built(client, address.rsplit("/", 1)[1])
        self.assertEqual((session["status"], session["check"]), ("ready", None))
        client.post(f"{address}/check")
        finished = client.post(f"{address}/finish", json={"completed": False}).json()
        self.assertEqual((finished["status"], finished["check"]), ("removed", None))


if __name__ == "__main__":
    unittest.main()
