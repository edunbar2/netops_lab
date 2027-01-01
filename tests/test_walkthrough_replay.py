import asyncio
import os
import re
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from support.scripted_lab import ANSWERS, ScriptedConsoles, scripted_devices
from support.simulated_devices import CiscoDevice, SimulatedConsole, SimulatedLab

from netops_labs.catalog.loader import load_catalog
from netops_labs.catalog.walkthrough_file import parse_walkthrough
from netops_labs.consoles import commands as console_commands
from netops_labs.consoles import session as console_session
from netops_labs.consoles.asa import ASA_LOGIN_FIELDS, management_login, management_login_steps
from netops_labs.consoles.commands import LabConsoles, NoAnswer
from netops_labs.consoles.telnet import TelnetPushError
from netops_labs.labs import replay, trial
from netops_labs.labs.config_rendering import create_template_environment, render_configs
from netops_labs.labs.faults import apply_data_patches
from netops_labs.paths import APP_DIR, DEFAULT_CATALOG
from tools.record_labs import commands_of

LAB = "ccna_nf_interface_shutdown"
HSRP = "ccna_fhrp_hsrp_gateway_redundancy"
INVALID = "% Invalid input detected at '^' marker."

# The one refusal a saved recording may keep, and only before its feature is turned on: the lab shows
# that a switch refuses commands for a feature that is off.
REFUSALS_BEFORE_FEATURE = {"dc_nxos_vpc_feature_missing.txt": ("show vpc brief", "show running-config vpc")}
FEATURE_ENABLED = re.compile(r"^\S+#\s*feature vpc\s*$")
PROMPT_COMMAND = re.compile(r"^\S+#(.*)$")


def unexpected_refusals(name, text, system):
    """Refusals in a saved recording, except the allowed ones before the feature is on."""
    allowed = REFUSALS_BEFORE_FEATURE.get(name, ())
    refused = set(replay.find_refusals(text, system))
    kept, last_command, feature_on = [], "", False
    for line in (line.rstrip() for line in text.split("\n")):
        if FEATURE_ENABLED.match(line):
            feature_on = True
        prompt = PROMPT_COMMAND.match(line)
        if prompt:
            last_command = prompt.group(1).strip()
        if line in refused and not (not feature_on and last_command in allowed):
            kept.append(line)
    return kept


def step(*commands, device="R1", title="Look at the router"):
    return {"title": title, "command_groups": [{"devices": [device], "commands": list(commands)}]}


def replay_session(console_host="127.0.0.1", port=5000, server_url="http://127.0.0.1"):
    consoles = LabConsoles(
        {"nodes": {"R1": {"device_os": "ios"}}},
        {"R1": {"console": port, "console_host": console_host}},
        {},
        server_url,
        "alpine",
    )
    return replay._Session(consoles)


class WalkthroughReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(DEFAULT_CATALOG))

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / "recordings"
        self.recording = self.folder / f"{LAB}.txt"
        self.devices = scripted_devices(self.catalog, LAB)
        self.consoles = ScriptedConsoles(self.devices)

    def scripted_replay(self, steps, lab_id=LAB, consoles=None):
        consoles = consoles or self.consoles

        async def enter(session, device, command):
            return consoles.enter(device, [command])

        with patch("netops_labs.labs.replay._Session.enter", new=enter):
            return trial.apply_walkthrough(consoles, lab_id, steps, self.folder)

    def test_waits_run_once_in_order_and_count_toward_timeout(self):
        marked, following = parse_walkthrough("""## Look at the router

Look at both routers.

On R1, R2:
```
<!-- wait 90 -->
show clock
<!-- wait 3 -->
```

### Commands to enter

On R1:
```
configure terminal
<!-- wait 90 -->
end
<!-- wait 4 -->
```

### What you should see

The routers respond.

## Check again

Check the clock again.

On R1:
```
show clock
```

### What you should see

The clock is shown.
""")
        typed = [("R1", "configure terminal"), ("R1", "end"), ("R1", "show clock"), ("R2", "show clock")]
        events = []

        async def enter(session, device, command):
            events.append((device, command))
            return f"{device}: {command}"

        async def wait(seconds):
            events.append(seconds)

        with (
            patch.object(replay._Session, "enter", new=enter),
            patch.object(console_session.asyncio, "sleep", new=wait),
            patch.object(replay, "run_on_console", wraps=replay.run_on_console) as run,
        ):
            self.assertEqual(list(replay.walkthrough_commands(marked)), typed)
            replay.replay_walkthrough(self.consoles, LAB, [marked, following], self.folder)

        self.assertEqual(events, [typed[0], 90, typed[1], 4, 90, *typed[2:], 3, ("R1", "show clock")])
        self.assertEqual(run.call_args.args[1], 2 * (replay.NXOS_LOGIN_SECONDS + 600) +
                         5 * replay.SECONDS_FOR_A_COMMAND + 187)
        lines = self.recording.read_text().splitlines()
        self.assertEqual([line for line in lines if line.startswith("[wait ")],
                         ["[wait 90 seconds]", "[wait 4 seconds]", "[wait 90 seconds]", "[wait 3 seconds]"])
        self.assertEqual([line for line in lines if line.startswith(("[wait ", "R1: ", "R2: "))], [
            "R1: configure terminal", "[wait 90 seconds]", "R1: end", "[wait 4 seconds]",
            "[wait 90 seconds]", "R1: show clock", "R2: show clock", "[wait 3 seconds]", "R1: show clock",
        ])
        self.assertNotIn("[no answer]", self.recording.read_text())

    def test_replays_catalog_commands_to_enter_in_device_major_order(self):
        lab = self.catalog["scenarios"][HSRP]
        expected = []
        for item in commands_of(HSRP, lab, self.folder):
            if item.kind == "command":
                expected.append((item.device, item.text))
                continue
            if item.text == "Configure DIST1":
                expected.extend(("DIST1", command) for command in (
                    "configure terminal", "interface Vlan10", "standby 10 ip 10.10.10.1", "standby 10 priority 110",
                    "standby 10 preempt", "interface Vlan20", "standby 20 ip 10.10.20.1", "standby 20 priority 90",
                    "standby 20 preempt", "end",
                ))
            elif item.text == "Configure DIST2":
                expected.extend(("DIST2", command) for command in (
                    "configure terminal", "interface Vlan10", "standby 10 ip 10.10.10.1", "standby 10 priority 90",
                    "standby 10 preempt", "interface Vlan20", "standby 20 ip 10.10.20.1", "standby 20 priority 110",
                    "standby 20 preempt", "end",
                ))
            elif item.text == "Track the uplink":
                for device in ("DIST1", "DIST2"):
                    expected.extend((device, command) for command in (
                        "configure terminal", "track 10 interface GigabitEthernet0/0 line-protocol",
                        "interface Vlan10", "standby 10 track 10 decrement 30", "interface Vlan20",
                        "standby 20 track 10 decrement 30", "end",
                    ))
        # The pretend console records typing; it doesn't model live HSRP or a continuous ping.
        with patch.dict(ANSWERS, {HSRP: {}}):
            devices = scripted_devices(self.catalog, HSRP)
        typed = []

        def listen(device):
            def run(command):
                typed.append((device, command))
                return []
            return run

        for name, device in devices.items():
            self.enterContext(patch.object(device, "run", new=listen(name)))
        path = self.scripted_replay(lab["walkthrough_steps"], HSRP, ScriptedConsoles(devices))
        self.assertEqual(typed, expected)
        self.assertEqual(path, self.folder / f"{HSRP}.txt")

    def test_records_headings_console_switches_and_clean_output_immediately(self):
        seen_mid_run = []
        def run(command):
            if command == "show ip interface brief":
                return ["\x1b[32mfirst output\x1b[0m\r"]
            seen_mid_run.append(self.recording.read_bytes())
            return ["second output"]

        steps = [
            step("show ip interface brief", "show clock"),
            step("ping -c 4 192.168.20.100", device="PC1", title="Check the PC"),
        ]
        with patch.object(self.devices["R1"], "run", side_effect=run):
            self.scripted_replay(steps)
        self.assertEqual(len(seen_mid_run), 1)
        self.assertIn(b"first output\n", seen_mid_run[0])
        text = self.recording.read_bytes()
        rule = b"=" * 70
        self.assertIn(rule + b"\nLook at the router\n" + rule + b"\n\n----- R1 console -----\n", text)
        self.assertIn(rule + b"\nCheck the PC\n" + rule + b"\n\n----- PC1 console -----\n", text)
        self.assertIn(b"second output\n", text)
        self.assertIn(b"100% packet loss", text)
        self.assertEqual(text.count(b"----- R1 console -----"), 1)
        self.assertNotIn(b"\x1b", text)
        self.assertNotIn(b"\r", text)

    def test_command_error_fails_with_device_command_and_device_words(self):
        with self.assertRaises(trial.TrialFailed) as caught:
            self.scripted_replay([step("show misspelled", "show ip interface brief")])
        self.assertNotIsInstance(caught.exception, trial.LabNotTested)
        for text in ("R1", "show misspelled", INVALID):
            self.assertIn(text, str(caught.exception))
            self.assertIn(text, self.recording.read_text(encoding="utf-8"))
        self.assertIn("[problem]", self.recording.read_text(encoding="utf-8"))
        self.assertEqual(self.devices["R1"].lab.last_typed, [("R1", "show misspelled")])

    def test_returned_rejection_text_also_fails(self):
        with patch.object(self.consoles, "enter", return_value=f"R1#bad\r\n\x1b[31m{INVALID}\x1b[0m  \r\nR1#"):
            with self.assertRaises(trial.TrialFailed) as caught:
                self.scripted_replay([step("bad")])
        self.assertIn(INVALID, str(caught.exception))
        self.assertIn(
            f"[problem] Look at the router: R1 did not understand `bad`: {INVALID}",
            self.recording.read_text(),
        )

    def test_the_vpc_refusal_is_allowed_only_before_the_feature_is_on(self):
        name = "dc_nxos_vpc_feature_missing.txt"
        before = "NX1#show vpc brief\n              ^\n% Invalid command at '^' marker.\nNX1#"
        after = (
            "NX1#feature vpc\nNX1#show vpc brief\n              ^\n"
            "% Invalid command at '^' marker.\nNX1#"
        )
        self.assertEqual(unexpected_refusals(name, before, "nxos"), [])
        self.assertEqual(
            unexpected_refusals(name, before.replace("show vpc brief", "show ip route"), "nxos"),
            ["% Invalid command at '^' marker."],
        )
        self.assertEqual(
            unexpected_refusals(name, after, "nxos"), ["% Invalid command at '^' marker."]
        )
        self.assertEqual(
            unexpected_refusals("ccna_other_lab.txt", before, "nxos"),
            ["% Invalid command at '^' marker."],
        )

    def test_expected_percent_messages_and_saved_recordings_are_not_refusals(self):
        harmless = (
            "% CDP is not enabled",
            "% LLDP is not enabled",
            "% No valid route for destination",
            "% Please define a domain-name first.",
            "% Key pair was generated at: 12:29:32 UTC Dec 29 2026",
            "%Please create EC or RSA keys to enable SSH (and of atleast 2048 bits for SSH v2 in case of RSA).",
            "% The key modulus size is 2048 bits",
            "% Generating 2048 bit RSA keys, keys will be non-exportable...",
        )
        for system in ("ios", "nxos", "asa", "linux"):
            for message in harmless:
                with self.subTest(system=system, message=message):
                    self.assertEqual(replay.find_refusals(message, system), [])
            with self.subTest(system=system, message=INVALID):
                self.assertEqual(replay.find_refusals(INVALID, system), [INVALID])
        recordings = sorted((APP_DIR / "docs" / "recordings").glob("*.txt"))
        self.assertTrue(recordings, "no saved recordings to check")
        for path in recordings:
            text = path.read_text(encoding="utf-8")
            for system in ("ios", "nxos", "asa", "linux"):
                with self.subTest(recording=path.name, system=system):
                    self.assertEqual(unexpected_refusals(path.name, text, system), [])
        # The replay accepts an expected % message and still stops on a refused command.
        with patch.object(self.consoles, "enter", return_value="R1#show cdp neighbors\r\n% CDP is not enabled\r\nR1#"):
            self.scripted_replay([step("show cdp neighbors")])
        self.assertNotIn("[problem]", self.recording.read_text(encoding="utf-8"))
        with patch.object(self.consoles, "enter", return_value=f"R1#bad\r\n{INVALID}\r\nR1#"):
            with self.assertRaises(trial.TrialFailed) as caught:
                self.scripted_replay([step("bad")])
        self.assertIn(INVALID, str(caught.exception))

    def test_no_answer_is_not_a_rejection_and_keeps_previous_output(self):
        run = self.devices["R1"].run

        def answer(command):
            if command == "show clock":
                raise NoAnswer("R1 went silent")
            return run(command)

        with patch.object(self.devices["R1"], "run", side_effect=answer):
            with self.assertRaisesRegex(NoAnswer, "R1 went silent"):
                self.scripted_replay([step("show ip interface brief", "show clock")])
        text = self.recording.read_text()
        self.assertIn("administratively down", text)
        self.assertIn("R1 went silent", text)
        self.assertNotIn("[problem]", text)

    def test_cisco_waits_past_a_stale_prompt_for_the_current_answer(self):
        reader = MagicMock()
        reader.at_eof.return_value = False
        output = "show clock\r\n12:00:00\r\nR1#"
        console = console_session._Console(reader, MagicMock(), "ios")
        with (
            patch.object(console_session, "read_some", AsyncMock(side_effect=["\r\nR1#", "", output, ""])),
            patch.object(console_session, "write_line", AsyncMock()),
        ):
            self.assertEqual(asyncio.run(console.enter("R1", "show clock")), "R1#show clock\n12:00:00")

    def test_ios_asks_for_a_new_prompt_when_a_log_message_hides_it(self):
        shown = "show clock\r\n12:00:00\r\n*Dec 31 15:30:00.000: %PNP-6-PNP_DISCOVERY_STOPPED: stopped\r\n"
        reader = MagicMock()
        reader.at_eof.return_value = False
        console = console_session._Console(reader, MagicMock(), "ios")
        read = AsyncMock(side_effect=[shown, "", "\r\nR1#", ""])
        with (
            patch.object(console_session, "SECONDS_QUIET_BEFORE_ENTER", 0),
            patch.object(console_session, "read_some", read),
            patch.object(console_session, "write_line", AsyncMock()) as write,
        ):
            self.assertEqual(asyncio.run(console.cisco("show clock", require_echo=True)), shown + "\r\nR1#")
        self.assertEqual([call.args[1] for call in write.await_args_list], ["show clock", ""])

    def test_asa_accepts_the_echo_it_redraws_for_a_long_line(self):
        # The shape an ASAv showed: backspace redraws, then the start of the line cut off with "$".
        command = "access-list OUTSIDE_IN extended permit tcp any host 10.80.30.100 eq 443"
        back = "\x08" * 20
        output = (
            f"{command[:-8]}{back}nded permit tcp any host 10.80.30.100 eq 443{back}"
            f"{command[:-9]}$\x08\x08\x08\x08\r\n\rDMZ-FW(config)# "
        )
        reader = MagicMock()
        reader.at_eof.return_value = True
        console = console_session._Console(reader, MagicMock(), "asa")
        console.prompt = "DMZ-FW(config)#"
        with (
            patch.object(console_session, "read_some", AsyncMock(side_effect=[output, ""])),
            patch.object(console_session, "type_line", AsyncMock()),
        ):
            self.assertEqual(asyncio.run(console.enter("DMZ-FW", command)), f"DMZ-FW(config)#{command}")
        self.assertFalse(console_session._asa_redrawn_echo("show run | include foo$", command))

    def test_the_recorder_also_gets_a_redrawn_echo_as_the_typed_line(self):
        # As recorded on the server: backspaces and several redraws on one line.
        command = "access-list OUTSIDE_IN extended permit tcp any host 10.80.30.100 eq 443"
        back = "\x08" * 63
        line = (
            f"{command[:-7]}{back}$nded permit tcp any host 10.80.30.100{' ' * 26}{chr(8) * 25}eq 443"
            f"{command[:-8]}$"
        )
        reader = MagicMock()
        reader.at_eof.return_value = True
        console = console_session._Console(reader, MagicMock(), "asa")
        console.prompt = "DMZ-FW(config)#"
        with (
            patch.object(console_session, "read_some", AsyncMock(side_effect=["", f"{line}\r\nDMZ-FW(config)# ", ""])),
            patch.object(console_session, "type_line", AsyncMock()),
        ):
            answer = asyncio.run(console.type(command))
        self.assertEqual(answer.split("\n")[0], command)

    def test_backspaces_left_at_the_end_of_an_echo_are_not_recorded(self):
        command = "packet-tracer input outside tcp 198.51.100.100 12345 203.0.113.100 443"
        text = f"{command}\x08\x08\r\nPhase: 1\r\nDMZ-FW# "
        self.assertEqual(console_session._with_typed_echo(text, command), f"{command}\nPhase: 1\r\nDMZ-FW# ")

    def test_asa_redraw_with_leftovers_after_the_dollar_is_the_same_echo(self):
        # As recorded on the server: the end of a longer redraw stays after the "$".
        command = "access-list OUTSIDE_IN extended permit tcp any host 10.150.30.10 eq 443"
        line = f"ASAV1(config)#{command[:-7]}$nded permit tcp any host 10"
        self.assertTrue(console_session._asa_redrawn_echo(line, command))
        self.assertFalse(console_session._asa_redrawn_echo(f"{command[:-7]}$ and something else", command))

    def test_ios_accepts_a_prompt_that_log_messages_keep_following(self):
        command = "show running-config | include username"
        message = "*Dec 31 22:10:31.566: %LINK-3-UPDOWN: Interface GigabitEthernet3/1, changed state to down"
        for gap in ("\r\n", ""):
            with self.subTest(gap=gap):
                output = f"{command}\r\nusername netops privilege 15\r\nACCESS1#{gap}{message}\r\n{message}\r\n"
                reader = MagicMock()
                reader.at_eof.return_value = True
                console = console_session._Console(reader, MagicMock(), "ios")
                console.prompt = "ACCESS1#"
                with (
                    patch.object(console_session, "read_some", AsyncMock(side_effect=[output, ""])),
                    patch.object(console_session, "write_line", AsyncMock()),
                ):
                    shown = asyncio.run(console.enter("ACCESS1", command))
                self.assertIn("username netops", shown)
                self.assertEqual(shown.count("%LINK-3-UPDOWN"), 2)
                self.assertEqual(console.prompt, "ACCESS1#")

    def test_a_timeout_records_the_escaped_bytes_and_what_the_extra_enter_brought(self):
        shown = "cl\x08ock\r\n%PNP-6-PNP_DISCOVERY_STOPPED: stopped\r\n"
        reader = MagicMock()
        reader.at_eof.side_effect = [False, True]
        console = console_session._Console(reader, MagicMock(), "ios")
        with (
            patch.object(console_session, "SECONDS_QUIET_BEFORE_ENTER", 0),
            patch.object(console_session, "read_some", AsyncMock(side_effect=[shown, "", "R1>", ""])),
            patch.object(console_session, "write_line", AsyncMock()),
        ):
            with self.assertRaises(TelnetPushError) as caught:
                asyncio.run(console.cisco("show clock", require_echo=True))
        self.assertIn(repr(shown), caught.exception.diagnostics)
        self.assertIn("Enter sent for a hidden prompt; received after it: 'R1>'", caught.exception.diagnostics)

    def test_ios_waits_for_prompt_after_echo_split_by_syslog(self):
        command = "no passive-interface GigabitEthernet0/1"
        prompt = "DIST1(config-router)#"
        logs = (
            "*Dec 30 14:26:55.106: %OSPF-5-ADJCHG: Gi0/0 down or detached\r\n"
            "*Dec 30 14:26:55.118: %OSPF-5-ADJCHG: Vlan20 down or detached"
        )
        reader = MagicMock()
        reader.at_eof.side_effect = [False, True]
        console = console_session._Console(reader, MagicMock(), "ios")
        partial = f"\r\n{prompt}\r\nn\r\n{logs}{command[1:]}\r\n"
        read = AsyncMock(side_effect=[partial, "", prompt, ""])
        with patch.object(console_session, "read_some", read), patch.object(console_session, "write_line", AsyncMock()) as write:
            self.assertEqual(asyncio.run(console.cisco(command, require_echo=True)), partial + prompt)
            write.assert_awaited_once_with(console.writer, command, 0.3)

    def test_ios_stale_prompt_after_syslog_without_echo_still_times_out(self):
        reader = MagicMock()
        reader.at_eof.return_value = True
        console = console_session._Console(reader, MagicMock(), "ios")
        output = "\r\n*Dec 30 14:26:55.118: %OSPF-5-ADJCHG: Vlan20 detachedo passive-interface Gi0/1\r\nDIST1#"
        with (
            patch.object(console_session, "read_some", AsyncMock(side_effect=[output, ""])),
            patch.object(console_session, "write_line", AsyncMock()),
        ):
            with self.assertRaisesRegex(TelnetPushError, "the console did not return a prompt"):
                asyncio.run(console.cisco("no passive-interface Gi0/1", require_echo=True))

    def test_linux_keeps_a_kernel_message_following_the_prompt(self):
        console = console_session._Console(None, None, "linux")
        console.prompt = console.shell_prompt = "/ #"
        reply = "echo hello\r\nhello\r\n/ # [ 1.2] link up"
        with patch.object(console_session, "run_shell_line", AsyncMock(return_value=reply)):
            result = asyncio.run(console.enter("PC1", "echo hello"))
        self.assertIn("[ 1.2] link up", result)
        self.assertEqual(console.prompt, "/ #")

    def test_wire_replay_preserves_ios_configuration_mode(self):
        router = CiscoDevice("R1", SimulatedLab())
        with SimulatedConsole(router) as console:
            self.addCleanup(console.shutdown)
            consoles = LabConsoles(
                {"nodes": {"R1": {"device_os": "ios", "type": "router"}}},
                {"R1": {"console": console.port, "console_host": "127.0.0.1"}},
                {}, "http://127.0.0.1", "alpine",
            )
            steps = [step("configure terminal", "interface Ethernet0/0", "shutdown", "end")]
            trial.apply_walkthrough(consoles, LAB, steps, self.folder)
        self.assertEqual(router.config["Ethernet0/0"], ["shutdown"])
        self.assertIn("R1(config-if)#shutdown", self.recording.read_text())

    def test_recording_folder_and_transcript_are_private_to_the_owner(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        os.chmod(self.folder, 0o755)
        self.recording.write_text("old answers\n", encoding="utf-8")
        os.chmod(self.recording, 0o644)
        self.scripted_replay([step("show ip interface brief")])
        self.assertEqual(stat.S_IMODE(self.folder.stat().st_mode), 0o700)
        self.assertEqual(stat.S_IMODE(self.recording.stat().st_mode), 0o600)
        self.assertNotIn("old answers", self.recording.read_text(encoding="utf-8"))

    def test_replay_refuses_a_symlink_at_the_recording_path(self):
        target = self.folder.parent / "target.txt"
        target.write_text("keep me\n", encoding="utf-8")
        self.folder.mkdir(mode=0o700, parents=True)
        os.symlink(target, self.recording)
        with self.assertRaises(trial.TrialFailed) as caught:
            self.scripted_replay([step("show ip interface brief")])
        self.assertNotIsInstance(caught.exception, trial.LabNotTested)
        self.assertIn("symbolic link", str(caught.exception))
        self.assertEqual(target.read_text(encoding="utf-8"), "keep me\n")
        self.assertTrue(self.recording.is_symlink())

    def test_recording_works_and_refuses_a_symlink_without_o_nofollow_or_fchmod(self):
        # Windows has neither.
        with patch.object(os, "O_NOFOLLOW", 0), patch.object(os, "fchmod"):
            del os.fchmod  # patch puts it back afterwards
            self.scripted_replay([step("show ip interface brief")])
            self.assertIn("show ip interface brief", self.recording.read_text(encoding="utf-8"))
            target = self.folder.parent / "target.txt"
            target.write_text("keep me\n", encoding="utf-8")
            self.recording.unlink()
            os.symlink(target, self.recording)
            with self.assertRaises(trial.TrialFailed) as caught:
                self.scripted_replay([step("show ip interface brief")])
            self.assertIn("symbolic link", str(caught.exception))
            self.assertEqual(target.read_text(encoding="utf-8"), "keep me\n")

    def test_recording_drops_osc_escapes_and_control_characters(self):
        with patch.object(self.devices["R1"], "run", side_effect=lambda _command: ["\x1b]0;title\x07hello\x08\x1b\x0cworld"]):
            self.scripted_replay([step("show ip interface brief")])
        text = self.recording.read_text(encoding="utf-8")
        self.assertIn("hello", text)
        self.assertIn("world", text)
        self.assertNotIn("\x1b", text)
        self.assertNotIn("\x07", text)
        self.assertNotIn("\x08", text)
        self.assertNotIn("\x0c", text)
        self.assertNotIn("]0;title", text)

    def test_walkthrough_refuses_an_empty_command(self):
        for bad in ("", "   ", "\t"):
            with self.subTest(command=bad):
                with self.assertRaises(trial.TrialFailed) as caught:
                    self.scripted_replay([step(bad)])
                self.assertNotIsInstance(caught.exception, trial.LabNotTested)
                self.assertIn("empty walkthrough command", str(caught.exception))
                self.assertFalse(self.recording.exists())

    def test_walkthrough_refuses_commands_with_control_characters(self):
        for bad in ("show clock\rreload", "show clock\nreload", "show\x1bclock", "show\x00clock"):
            with self.subTest(command=bad):
                with self.assertRaises(trial.TrialFailed) as caught:
                    self.scripted_replay([step(bad)])
                self.assertNotIsInstance(caught.exception, trial.LabNotTested)
                self.assertIn("control characters", str(caught.exception))
                self.assertFalse(self.recording.exists())
        console = console_session._Console(None, None, "ios")
        with self.assertRaises(replay.ReplayRejected):
            asyncio.run(console.enter("R1", "show clock\rreload"))
        with self.assertRaises(replay.ReplayRejected):
            asyncio.run(console.enter("R1", "   "))

    def test_console_on_another_host_is_refused(self):
        session = replay_session(console_host="10.20.30.40")
        with patch.object(console_session.telnetlib3, "open_connection", AsyncMock()) as opened:
            with self.assertRaises(console_session._UnsupportedCommand) as caught:
                asyncio.run(session._device("R1"))
        opened.assert_not_awaited()
        self.assertIn("10.20.30.40", str(caught.exception))

    def test_console_port_outside_the_valid_range_is_refused(self):
        for port in (0, 70000, None, "not-a-port"):
            with self.subTest(port=port):
                session = replay_session(port=port)
                with patch.object(console_session.telnetlib3, "open_connection", AsyncMock()) as opened:
                    with self.assertRaises(console_session._UnsupportedCommand):
                        asyncio.run(session._device("R1"))
                opened.assert_not_awaited()

    def test_console_on_the_gns3_server_still_opens(self):
        stream = _ScriptedStream([
            ("terminal length 0", "R1#terminal length 0\r\nR1#"),
            ("terminal width 511", "R1#terminal width 511\r\nR1#"),
        ])
        session = replay_session()
        with (
            patch.object(console_session.telnetlib3, "open_connection", AsyncMock(return_value=(stream, stream))) as opened,
            patch.object(console_session, "prepare_console", AsyncMock(return_value="R1#")),
        ):
            console = asyncio.run(session._device("R1"))
        self.assertEqual(opened.await_args.kwargs["host"], "127.0.0.1")
        self.assertEqual(opened.await_args.kwargs["port"], 5000)
        self.assertEqual(console.prompt, "R1#")

    def test_refused_console_is_a_failure_not_a_retry(self):
        consoles = LabConsoles(
            {"nodes": {"R1": {"device_os": "ios"}}},
            {"R1": {"console": 5000, "console_host": "10.20.30.40"}},
            {},
            "http://127.0.0.1",
            "alpine",
        )
        with patch.object(console_session.telnetlib3, "open_connection", AsyncMock()) as opened:
            with self.assertRaises(trial.TrialFailed) as caught:
                trial.apply_walkthrough(consoles, LAB, [step("show ip interface brief")], self.folder)
        opened.assert_not_awaited()
        self.assertNotIsInstance(caught.exception, trial.LabNotTested)
        self.assertIn("10.20.30.40", str(caught.exception))
        self.assertFalse(caught.exception.rejected)


class _ScriptedStream:
    """An in-memory console: it answers each line replay types with the next scripted reply.

    No socket and no device: read() returns the next queued reply, and write() is the console.
    """

    def __init__(self, replies):
        self.replies = list(replies)
        self.typed = []
        self.chunks = []
        self.closed = False

    def write(self, data):
        for line in data.replace("\r", "").split("\n"):
            if not line:
                continue
            self.typed.append(line)
            wanted, reply = self.replies.pop(0)
            if line != wanted:
                raise AssertionError(f"typed {line!r}, expected {wanted!r}")
            self.chunks.append(reply)

    async def drain(self):
        return None

    def close(self):
        self.closed = True

    async def read(self, size=4096):
        return self.chunks.pop(0) if self.chunks else ""

    def at_eof(self):
        return self.closed


ASA_LOGIN = {
    "username": "u1", "password": "p1", "enable_secret": "e1",
    "interfaces": [{"nameif": "inside", "ip": "10.80.1.1/24"}],
}
ASA_TOPOLOGY = {
    "nodes": {
        "ASAV1": {"device_os": "asa", "push_config": False, "vars": ASA_LOGIN},
        "INSIDE_R": {
            "device_os": "ios",
            "vars": {"interfaces": [{"name": "GigabitEthernet0/0", "ip": "10.80.1.2/24"}]},
        },
    },
}


class AsaReplayLoginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(DEFAULT_CATALOG))

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.consoles = LabConsoles(
            ASA_TOPOLOGY, {"INSIDE_R": {"console": 5000, "console_host": "127.0.0.1"}}, {},
            "http://127.0.0.1", "alpine",
        )

    def replay_asa(self, stream, *commands):
        with (
            patch.object(console_session.telnetlib3, "open_connection", AsyncMock(return_value=(stream, stream))),
            patch.object(console_session, "prepare_console", AsyncMock()),
        ):
            return replay.replay_walkthrough(self.consoles, LAB, [step(*commands, device="ASAV1")], self.folder)

    def login_replies(self):
        return list(zip(
            (line for line, _ in management_login_steps("10.80.1.1", ASA_LOGIN)),
            ("Username: ", "\r\nPassword: ", "\r\nASAV1> ", "enable\r\nPassword: ", "\r\nASAV1# "),
        ))

    def assert_setup_rejected(self, index, prompt):
        replies = self.login_replies()[:index + 1]
        credential = replies[-1][0]
        replies[-1] = (credential, f"\r\nechoed by console: {credential}\r\n{prompt}")
        # On a regression, EOF keeps a wait for the wrong prompt bounded.
        stream = _ScriptedStream(replies)
        with patch.object(stream, "at_eof", return_value=True):
            with self.assertRaisesRegex(replay.ReplayRejected, "authentication failed") as caught:
                self.replay_asa(stream, "show version")
        self.assertTrue(stream.typed == [line for line, _ in replies], "replay typed after login failure")
        self.assertTrue(stream.closed)
        self.assertIsNotNone(caught.exception.rejected)
        recording = (self.folder / f"{LAB}.txt").read_text()
        self.assertIn("[problem]", recording)
        self.assertNotIn("ASAV1#show version", recording)
        self.assertFalse(credential in recording or credential in str(caught.exception), "credential leaked")

    def test_wrong_setup_password_stops_before_any_walkthrough_command(self):
        self.assert_setup_rejected(2, "Password: ")

    def test_wrong_setup_enable_secret_stops_before_any_walkthrough_command(self):
        for prompt in ("Password: ", "ASAV1> "):
            with self.subTest(prompt=prompt):
                self.assert_setup_rejected(4, prompt)

    def test_trial_login_timeout_omits_credential_and_console_output(self):
        for index in (2, 4):
            with self.subTest(index=index):
                replies = self.login_replies()[:index + 1]
                credential = replies[-1][0]
                replies[-1] = (credential, f"mock console output {credential}\r\nPassword: ")
                stream = _ScriptedStream(replies + [("end", ""), ("exit", "")])

                async def type_line(writer, line, delay=0):
                    writer.write(line + "\r")

                with (
                    patch.object(console_commands, "prepare_console", AsyncMock()),
                    patch.object(console_commands, "type_line", type_line),
                    patch.object(console_commands, "time") as clock,
                ):
                    clock.monotonic.side_effect = [0, 0] * index + [0, 0, 1000]
                    with self.assertRaises(NoAnswer) as caught:
                        asyncio.run(self.consoles._type_on_asa(stream, stream, "ASAV1", ["show version"]))
                message = str(caught.exception)
                self.assertFalse(credential in message, "credential leaked")
                self.assertFalse("mock console output" in message, "login console output leaked")
                self.assertIn("login", message)

    def test_both_asav_walkthroughs_skip_only_the_already_privileged_preamble(self):
        secret = ASA_LOGIN_FIELDS["enable_secret"]
        for lab in ("senk_asav_inside_outside_nat", "senk_asav_static_nat_dmz_publishing"):
            with self.subTest(lab=lab):
                opening = next(
                    (step_ for step_ in self.catalog["scenarios"][lab]["walkthrough_steps"]
                     if [line for device, line in replay.walkthrough_commands(step_) if device == "ASAV1"][:2]
                     == ["enable", secret]),
                    None,
                )
                self.assertIsNotNone(opening, "no ASAv login preamble")
                lines = [line for device, line in replay.walkthrough_commands(opening) if device == "ASAV1"]
                self.assertTrue(lines[:2] == ["enable", secret], "unexpected ASAv login preamble")
                command = lines[2]
                stream = _ScriptedStream(self.login_replies() + [
                    ("terminal pager 0", "terminal pager 0\r\nASAV1# "),
                    (command, f"{command}\r\nreal device answer\r\nASAV1# "),
                ])
                recording = self.replay_asa(stream, *lines[:3]).read_text()
                self.assertEqual(stream.typed[-2:], ["terminal pager 0", command])
                self.assertEqual(recording.count("already privileged"), 2)
                self.assertIn("real device answer", recording)
                self.assertFalse(secret in recording, "enable secret was recorded")

    def test_management_login_falls_back_to_the_defaults(self):
        self.assertEqual(management_login({}), ASA_LOGIN_FIELDS)
        self.assertEqual(management_login({"vars": {"username": "u"}}),
                         {"username": "u", "password": "admin", "enable_secret": "admin"})
        self.assertEqual(management_login({"vars": {"username": "", "password": None}}), ASA_LOGIN_FIELDS)

    def test_management_login_defaults_are_what_the_template_renders(self):
        template = (APP_DIR / "config_templates" / "asa_firewall.j2").read_text(encoding="utf-8")
        for field, default in ASA_LOGIN_FIELDS.items():
            self.assertIn('{{ %s | default("%s") }}' % (field, default), template)
        environment = create_template_environment([APP_DIR / "config_templates"])
        scenario = self.catalog["scenarios"]["sec_asav_nat_missing"]
        topology = self.catalog["topologies"][scenario["topology"]]
        self.assertEqual(management_login(topology["nodes"]["ASAV1"]), ASA_LOGIN_FIELDS)
        config = render_configs(environment, apply_data_patches(topology, scenario), "alpine")["ASAV1"]
        self.assertIn("username admin password admin privilege 15", config)
        self.assertIn("enable password admin", config)

    def test_management_login_steps_answer_the_prompts_in_order(self):
        steps = management_login_steps("10.80.1.1", {"username": "u1", "password": "p1", "enable_secret": "e1"})
        self.assertEqual([line for line, _ in steps], ["telnet 10.80.1.1", "u1", "p1", "enable", "e1"])
        self.assertTrue(steps[0][1].search("Username: "))
        self.assertTrue(steps[1][1].search("Password: "))
        self.assertTrue(steps[2][1].search("ASAV1> "))
        self.assertTrue(steps[3][1].search("Password: "))
        self.assertTrue(steps[4][1].search("ASAV1# "))

    def test_replay_logs_in_to_the_asa_through_its_management_router(self):
        stream = _ScriptedStream([
            ("telnet 10.80.1.1", "R1#telnet 10.80.1.1\r\n\r\nUsername: "),
            ("u1", "u1\r\nPassword: "),
            ("p1", "\r\nASAV1> "),
            ("enable", "enable\r\nPassword: "),
            ("e1", "\r\nASAV1# "),
            ("terminal pager 0", "terminal pager 0\r\nASAV1# "),
        ])
        consoles = LabConsoles(
            ASA_TOPOLOGY, {"INSIDE_R": {"console": 5000, "console_host": "127.0.0.1"}}, {},
            "http://127.0.0.1", "alpine",
        )
        session = replay._Session(consoles)
        with (
            patch.object(console_session.telnetlib3, "open_connection", AsyncMock(return_value=(stream, stream))) as opened,
            patch.object(console_session, "prepare_console", AsyncMock(return_value="R1#")),
        ):
            console = asyncio.run(session._device("ASAV1"))
        self.assertEqual(opened.await_args.kwargs["port"], 5000)
        self.assertEqual(opened.await_args.kwargs["host"], "127.0.0.1")
        self.assertEqual(stream.typed, ["telnet 10.80.1.1", "u1", "p1", "enable", "e1", "terminal pager 0"])
        self.assertEqual(console.system, "asa")
        self.assertEqual(console.prompt, "ASAV1#")

    def test_asa_console_types_enable_then_its_password_as_written(self):
        stream = _ScriptedStream([
            ("enable", "ASAV1>enable\r\nPassword: "),
            ("admin", "\r\nASAV1# "),
        ])
        console = console_session._Console(stream, stream, "asa")
        console.prompt = "ASAV1>"
        self.assertEqual(asyncio.run(console.enter("ASAV1", "enable")), "ASAV1>enable")
        self.assertEqual(console.prompt, "Password:")
        asyncio.run(console.enter("ASAV1", "admin"))
        self.assertEqual(stream.typed, ["enable", "admin"])
        self.assertEqual(console.prompt, "ASAV1#")

    def test_other_consoles_still_wait_past_an_asa_password_prompt(self):
        stream = _ScriptedStream([("enable", "R1#enable\r\nPassword: ")])
        console = console_session._Console(stream, stream, "ios")
        with self.assertRaises(TelnetPushError):
            asyncio.run(console.cisco("enable", seconds=1))
