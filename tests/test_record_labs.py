import argparse
import asyncio
import contextlib
import io
import itertools
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

from support.fake_gns3 import FakeGns3Server
from support.simulated_devices import simulated_consoles

from netops_labs.catalog.loader import load_catalog
from netops_labs.paths import DEFAULT_CATALOG
from tools import record_labs

LAB = "ccna_na_access_vlan_wrong"

# The two log lines from the recordings in issue #307, verbatim.
GLUED_LOG_LINE = "*Dec 31 15:20:11.211: %SYS-5-CONFIG_I: Configured from console by consoleline vty 0 4"
SSH_CLOSE_LOG_LINE = (
    "*Dec 31 15:23:47.135: %SSH-5-SSH_CLOSE: SSH Session from 10.80.99.100 (tty = 0) "
    "for user '' using crypto cipher '' closed"
)


class StandInConsole:
    """A console that answers each command with the lines it is given, then its prompt."""

    def __init__(self, name: str, prompt: str, answers):
        self.name, self.prompt, self.answers = name, prompt, list(answers)
        self.typed = []
        self.writer = Mock()

    async def waiting(self) -> str:
        return ""

    async def type(self, command: str) -> str:
        self.typed.append(command)
        lines = self.answers.pop(0) if self.answers else []
        return "\r\n".join([command, *lines, self.prompt]) + "\r\n"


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
                self.assertLessEqual({item.device for item in items if item.kind in ("command", "wait_until")}, set(nodes))

    def test_refuses_a_line_it_does_not_understand(self):
        with self.assertRaisesRegex(ValueError, "line 2"):
            record_labs.parse_commands("== Look\nshow vlan brief\n")

    def test_leaves_out_lines_that_are_only_a_prompt(self):
        lines = ["configure terminal", "Enter configuration commands.", "R1(config)#", "R1#", "! a line #"]
        self.assertEqual(
            record_labs.without_empty_prompts(lines),
            ["configure terminal", "Enter configuration commands.", "! a line #"],
        )

    def test_leaves_out_console_log_lines_from_an_answer(self):
        # The glued first line from the report, where the device left no newline before the log message.
        self.assertTrue(record_labs.has_console_log_line(GLUED_LOG_LINE))
        self.assertEqual(
            record_labs.without_console_log_lines([GLUED_LOG_LINE, " login local", " transport input telnet ssh"]),
            [" login local", " transport input telnet ssh"],
        )
        # The mid-answer line from the report.
        self.assertTrue(record_labs.has_console_log_line(SSH_CLOSE_LOG_LINE))
        self.assertEqual(
            record_labs.without_console_log_lines(
                ["line vty 0 4", " transport input ssh", SSH_CLOSE_LOG_LINE, " transport input ssh"]
            ),
            ["line vty 0 4", " transport input ssh", " transport input ssh"],
        )
        # A log line without a stamp is the same thing.
        self.assertTrue(record_labs.has_console_log_line("%SYS-5-CONFIG_I: Configured from console by console"))
        self.assertTrue(record_labs.has_console_log_line("Dec 31 15:20:11.211: %LINK-3-UPDOWN: Interface Et0/1"))
        # Ordinary output that only looks a little like a stamp stays.
        ordinary = [
            "Clock is unsynchronized, stratum 4, reference is 10.70.100.60",
            "                ^",
            "% Invalid input detected at '^' marker.",
            "Syslog logging: enabled (0 messages dropped, 2 messages rate-limited)",
            "Logging to 10.70.100.50  (udp port 514, audit disabled,",
            "Dec 31 15:20:11",
        ]
        self.assertFalse(any(record_labs.has_console_log_line(line) for line in ordinary))
        self.assertEqual(record_labs.without_console_log_lines(ordinary), ordinary)

    def record_one_command(self, name, prompt, command, answers, *, console=None, device_os="ios"):
        """Type one command on a stand-in console. Return the console, the recording and its text."""
        with tempfile.TemporaryDirectory() as temporary:
            console = console if console is not None else StandInConsole(name, prompt, answers)
            recording = record_labs.Recording(Path(temporary) / "lab.txt", ["lab"])
            session = record_labs.LabSession(
                argparse.Namespace(host_type=None, server="http://gns3.invalid",
                                   linux_endpoint_username=None, linux_endpoint_password=None),
                self.catalog,
                self.catalog["scenarios"][LAB],
                {},
            )
            session.topology = {**session.topology, "nodes": {**session.topology["nodes"], name: {"device_os": device_os}}}
            session.devices[name] = console
            asyncio.run(session._command(record_labs.Item("command", command, name), "", recording))
            text = recording.file.read_text(encoding="utf-8")
        return console, recording, text

    def test_polluted_password_answers_do_not_retype_or_resend_the_secret(self):
        login = dict(username="fixture", password="fixture-login", enable_secret="fixture-enable")
        for command, secret in (("enable", login["enable_secret"]),
                                ("ssh -l fixture 192.0.2.1", login["password"])):
            with self.subTest(command=command):
                console = record_labs.CiscoDevice("R1", Mock(), Mock())
                console.prompt, console.login = "R1#", login
                chunks = [f"{command}\r\nPassword: {SSH_CLOSE_LOG_LINE}", "", "\r\nR1#", ""]
                with (
                    patch.object(console, "waiting", AsyncMock(return_value="")),
                    patch.object(record_labs, "read_some", AsyncMock(side_effect=chunks)),
                    patch.object(record_labs, "type_line", AsyncMock()) as typed,
                    patch.object(record_labs, "write_line", AsyncMock()) as written,
                ):
                    _, recording, text = self.record_one_command("R1", "R1#", command, [], console=console)
                self.assertEqual([call.args[1] for call in typed.await_args_list], [command, secret])
                written.assert_not_awaited()
                self.assertEqual(len(recording.problems), 1)
                self.assertIn("not retried", text)
                self.assertNotIn(secret, text)
                self.assertNotIn(SSH_CLOSE_LOG_LINE, text)

    def test_polluted_answer_is_not_retried_during_a_dialogue(self):
        for command, was_asking, prompt, reloaded, reason in (
            ("no", True, "R1#", False, "already asking"),
            ("show clock", False, "Save? [yes/no]:", False, "open question"),
            ("show clock", False, "R1#", True, "reload dialogue"),
            ("reload", False, "R1#", False, "reload command"),
        ):
            with self.subTest(reason=reason):
                console = StandInConsole("R1", "R1#", [])
                console.asking = was_asking

                async def reply(_):
                    console.asking = prompt.endswith(":")
                    console.reloaded = reloaded
                    return f"{command}\r\n{SSH_CLOSE_LOG_LINE}\r\n{prompt}"

                with patch.object(console, "type", AsyncMock(side_effect=reply)) as typed:
                    _, recording, text = self.record_one_command("R1", "R1#", command, [], console=console)
                typed.assert_awaited_once_with(command)
                self.assertEqual(len(recording.problems), 1)
                self.assertIn("not retried", text)
                self.assertIn(reason, text)
                self.assertNotIn(SSH_CLOSE_LOG_LINE, text)

    def test_polluted_answer_is_not_retried_when_a_question_opens_during_retry_sleep(self):
        command = "show clock"
        console = StandInConsole("R1", "R1#", [["12:00 UTC", SSH_CLOSE_LOG_LINE], ["12:01 UTC"]])

        async def open_question(_):
            console.asking = True

        with patch.object(record_labs.asyncio, "sleep", AsyncMock(side_effect=open_question)) as sleep:
            _, recording, text = self.record_one_command("R1", "R1#", command, [], console=console)
        sleep.assert_awaited_once_with(record_labs.SECONDS_BETWEEN_ATTEMPTS)
        self.assertEqual(console.typed, [command])
        self.assertEqual(len(recording.problems), 1)
        self.assertIn("not retried", recording.problems[0])
        self.assertIn(f"R1#{command}\n12:00 UTC\n", text)
        self.assertNotIn(SSH_CLOSE_LOG_LINE, text)

    def test_polluted_answer_is_not_retried_after_the_console_changes_mode(self):
        console = StandInConsole("R1", "R1(config-if)#", [])
        with patch.object(console, "type", AsyncMock(return_value=f"exit\r\n{SSH_CLOSE_LOG_LINE}\r\nR1(config)#")) as typed:
            _, recording, text = self.record_one_command("R1", console.prompt, "exit", [], console=console)
        typed.assert_awaited_once_with("exit")
        self.assertEqual(len(recording.problems), 1)
        self.assertIn("the console prompt changed", text)
        self.assertEqual(console.prompt, "R1(config)#")

    def test_polluted_answer_is_not_retried_for_unsafe_commands(self):
        for device_os, command in (
            ("ios", "clear counters"),
            ("ios", "show running-config | redirect flash:snapshot"),
            ("ios", "show clock | include UTC | append flash:snapshot"),
            ("ios", "show clock; clear counters"),
            ("linux", "show clock"),
        ):
            with self.subTest(device_os=device_os, command=command), patch.object(record_labs, "SECONDS_BETWEEN_ATTEMPTS", 0):
                console, recording, text = self.record_one_command(
                    "R1", "R1#", command, [[SSH_CLOSE_LOG_LINE], []], device_os=device_os,
                )
                self.assertEqual(console.typed, [command])
                self.assertEqual(len(recording.problems), 1)
                self.assertIn("not retried", text)

    def test_stripping_a_leading_log_keeps_one_intact_or_rebuilt_echo(self):
        command = "show clock"
        for first_lines in (f"{SSH_CLOSE_LOG_LINE}\r\n{command}", f"{command}{SSH_CLOSE_LOG_LINE}",
                            f"{SSH_CLOSE_LOG_LINE}\r\nR1#{command}", f"{SSH_CLOSE_LOG_LINE}\r\nR1# {command}"):
            with self.subTest(first_lines=first_lines), patch.object(record_labs, "SECONDS_BETWEEN_ATTEMPTS", 0):
                console = StandInConsole("R1", "R1#", [])
                console.type = AsyncMock(return_value=f"{first_lines}\r\n12:00 UTC\r\nR1#")
                _, recording, text = self.record_one_command("R1", "R1#", command, [], console=console)
                self.assertEqual(len(recording.problems), 1)
                self.assertEqual(text.splitlines()[-2:], [f"R1#{command}", "12:00 UTC"], text)
                self.assertEqual(text.count(command), 2, text)  # Problem notice and command echo.

    def test_wait_until_ignores_a_command_echo_after_a_pending_log(self):
        item = record_labs.Item("wait_until", "ready", "R1", 60, command="show clock | include ready")

        async def reply(console, command):
            console.typed.append(command)
            if len(console.typed) == 1:
                return f"{SSH_CLOSE_LOG_LINE}\r\n{command}\r\nR1#"
            return f"{command}\r\nready\r\nR1#"

        with patch.object(StandInConsole, "type", reply):
            console, recording, text, _ = self.wait_until("R1", "R1#", item, [], 0.01)
        self.assertEqual(console.typed, [item.command] * 2)
        self.assertEqual(recording.problems, [])
        self.assertIn("until R1 showed ready", text)

    def test_wait_until_stops_when_the_first_poll_opens_a_question(self):
        item = record_labs.Item("wait_until", "ready", "R1", 60, command="show clock")

        async def reply(console, command):
            console.typed.append(command)
            console.asking = True
            return f"{command}\r\nready\r\nContinue? [confirm]"

        with patch.object(StandInConsole, "type", reply):
            console, recording, text, _ = self.wait_until("R1", "R1#", item, [], 0.01)
        self.assertEqual(console.typed, [item.command])
        self.assertEqual(len(recording.problems), 1)
        self.assertIn("open question", text)
        self.assertNotIn("[waited", text)

    def test_wait_until_refuses_reload_and_password_commands_before_typing(self):
        for command in ("reload", "RELOAD", "enable", "ssh -l fixture 192.0.2.1"):
            with self.subTest(command=command):
                item = record_labs.Item("wait_until", "ready", "R1", 60, command=command)
                console = StandInConsole("R1", "R1#", [["ready"]])
                console.login = dict(username="fixture", password="fixture-login", enable_secret="fixture-enable")
                _, recording, text, _ = self.wait_until("R1", "R1#", item, [], 0.01, console=console)
                self.assertEqual(console.typed, [])
                self.assertEqual(len(recording.problems), 1)
                self.assertIn("[problem]", text)
                self.assertNotIn("[waited", text)

    def test_wait_until_refuses_unsafe_commands_and_non_ios_devices_before_typing(self):
        for device_os, command in (
            ("ios", "configure terminal"),
            ("ios", "show running-config | redirect flash:snapshot"),
            ("linux", "touch fixture"),
            ("linux", "show clock"),
            ("asa", "clear counters"),
            ("asa", "show clock"),
        ):
            with self.subTest(device_os=device_os, command=command):
                item = record_labs.Item("wait_until", "ready", "R1", 60, command=command)
                console, recording, text, _ = self.wait_until(
                    "R1", "R1#", item, [["ready"]], 0.01, device_os=device_os,
                )
                self.assertEqual(console.typed, [])
                self.assertEqual(len(recording.problems), 1)
                self.assertNotIn("[waited", text)

    def test_wait_until_stops_and_keeps_a_changed_prompt_without_dialogue_flags(self):
        item = record_labs.Item("wait_until", "ready", "R1", 60, command="show clock")
        console = StandInConsole("R1", "R1#", [])
        console.type = AsyncMock(return_value=f"{item.command}\r\nready\r\nR2#")
        _, recording, text, _ = self.wait_until("R1", "R1#", item, [], 0.01, console=console)
        console.type.assert_awaited_once_with(item.command)
        self.assertEqual(console.prompt, "R2#")
        self.assertEqual(len(recording.problems), 1)
        self.assertIn("prompt changed", text)
        self.assertNotIn("[waited", text)

    def test_wait_until_drops_the_connection_on_poll_errors(self):
        for error in (record_labs.TelnetPushError("reply timed out", "partial reply"), OSError("connection failed")):
            with self.subTest(error=error):
                item = record_labs.Item("wait_until", "ready", "R1", 60, command="show clock")
                console = StandInConsole("R1", "R1#", [])
                console.type = AsyncMock(side_effect=error)
                _, recording, text, session = self.wait_until("R1", "R1#", item, [], 0.01, console=console)
                console.type.assert_awaited_once_with(item.command)
                self.assertEqual(len(recording.problems), 1)
                self.assertIn(str(error), text)
                self.assertNotIn("[waited", text)
                self.assertNotIn("R1", session.devices)
                console.writer.close.assert_called_once_with()

    def test_wait_until_stops_on_user_exec_without_sending_enter(self):
        item = record_labs.Item("wait_until", "ready", "R1", 1, command="show clock")
        console = record_labs.CiscoDevice("R1", Mock(), Mock())
        console.prompt = "R1#"
        reads = AsyncMock(side_effect=["", f"{item.command}\r\nready\r\nR1>", ""])
        with patch.object(record_labs, "read_some", reads), patch.object(record_labs, "type_line", AsyncMock()) as typed:
            _, recording, text, _ = self.wait_until("R1", "R1#", item, [], 0.01, console=console)
        typed.assert_awaited_once_with(console.writer, item.command, 0.3)
        self.assertEqual(console.prompt, "R1>")
        self.assertEqual(len(recording.problems), 1)
        self.assertIn("prompt changed", text)

    def test_wait_until_does_not_type_into_a_pending_question(self):
        item = record_labs.Item("wait_until", "ready", "R1", 1, command="show clock")
        console = record_labs.CiscoDevice("R1", Mock(), Mock())
        console.prompt = "R1#"
        reads = AsyncMock(side_effect=["\r\nContinue? [confirm]\r\n*Jan  1 12:00:00.000: message", ""])
        with patch.object(record_labs, "read_some", reads), patch.object(record_labs, "type_line", AsyncMock()) as typed:
            _, recording, text, _ = self.wait_until("R1", "R1#", item, [], 0.01, console=console)
        typed.assert_not_awaited()
        console.writer.write.assert_not_called()
        self.assertTrue(console.asking)
        self.assertIn("open question", text)
        self.assertEqual(len(recording.problems), 1)

    def test_wait_until_stops_when_pending_output_changes_the_prompt(self):
        item = record_labs.Item("wait_until", "ready", "R1", 60, command="show clock")
        console = record_labs.CiscoDevice("R1", Mock(), Mock())
        console.prompt = "R1#"
        console.waiting = AsyncMock(return_value="\r\nR1>\r\n")
        console.type = AsyncMock(return_value=f"{item.command}\r\nready\r\nR1>")

        _, recording, text, _ = self.wait_until("R1", "R1#", item, [], 0.01, console=console)
        console.type.assert_not_awaited()
        self.assertEqual(console.prompt, "R1>")
        self.assertEqual(len(recording.problems), 1)
        self.assertIn("console prompt changed", recording.problems[0])
        self.assertNotIn("[waited", text)

    def test_records_a_command_again_when_a_console_log_line_is_glued_to_its_answer(self):
        command = "show running-config | section line vty"
        clean = ["line vty 0 4", " login local", " transport input telnet ssh"]
        console, recording, text = self.record_one_command(
            "CORE1", "CORE1#", command, [["", GLUED_LOG_LINE, " login local", " transport input telnet ssh"], clean]
        )
        self.assertEqual(console.typed, [command] * 2)
        self.assertEqual(recording.problems, [])
        self.assertNotIn("%SYS-5-CONFIG_I", text)
        self.assertEqual(text.count(f"CORE1#{command}\n" + "\n".join(clean)), 1, text)

    def test_records_a_command_again_when_a_console_log_line_lands_in_its_answer(self):
        answer = [
            "line vty 0 4",
            " access-class MGMT_ONLY in",
            " authorization exec VTY_AUTH",
            " login authentication VTY_AUTH",
            " transport input ssh",
        ]
        command = "show running-config | section line vty"
        console, recording, text = self.record_one_command(
            "EDGE1", "EDGE1#", command, [[*answer, SSH_CLOSE_LOG_LINE], answer]
        )
        self.assertEqual(console.typed, [command] * 2)
        self.assertEqual(recording.problems, [])
        self.assertNotIn("%SSH-5-SSH_CLOSE", text)
        self.assertEqual(text.count(f"EDGE1#{command}\n" + "\n".join(answer)), 1, text)

    def test_a_console_log_line_left_after_three_attempts_is_a_problem(self):
        answer = ["", GLUED_LOG_LINE, " login local"]
        command = "show running-config | section line vty"
        console, recording, text = self.record_one_command(
            "CORE1", "CORE1#", command, [answer, answer, answer, answer]
        )
        self.assertEqual(len(console.typed), 3)
        self.assertEqual(len(recording.problems), 1)
        self.assertTrue(recording.problems[0].startswith("console log line inside the answer"), recording.problems)
        self.assertNotIn("%SYS-5-CONFIG_I", text)

    def test_show_logging_does_not_call_the_console_log_detector(self):
        with patch.object(record_labs, "has_console_log_line", wraps=record_labs.has_console_log_line) as detect:
            self.record_one_command("R1", "R1#", "show logging", [["Syslog logging: enabled"]])
        detect.assert_not_called()

    def test_show_logging_records_the_whole_buffer(self):
        answer = [
            "Syslog logging: enabled",
            "Log Buffer (4096 bytes):",
            "",
            "*Jan  1 13:41:02.115: %LINK-3-UPDOWN: Interface Ethernet6/0, changed state to down",
            "%SYS-5-CONFIG_I: Configured from console by console",
        ]
        for command in ("show logging", "show log", "  SHOW LOGGING | include UPDOWN"):
            with self.subTest(command=command), patch.object(record_labs, "SECONDS_BETWEEN_ATTEMPTS", 0):
                console, recording, text = self.record_one_command("R1", "R1#", command, [answer] * 3)
                self.assertEqual(recording.problems, [], text)
                self.assertEqual(console.typed, [command])
                self.assertNotIn("[problem]", text)
                self.assertNotIn("[typed ", text)
                self.assertIn(f"R1#{command}\n" + "\n".join(answer) + "\n", text)

    def test_show_logging_keeps_waiting_console_output_separate(self):
        with patch.object(StandInConsole, "waiting", return_value=SSH_CLOSE_LOG_LINE):
            _, _, text = self.record_one_command("R1", "R1#", "show logging", [["Syslog logging: enabled"]])
        self.assertIn(
            f"[appeared by itself]\n{SSH_CLOSE_LOG_LINE}\n[end of what appeared by itself]\n"
            "R1#show logging\nSyslog logging: enabled\n",
            text,
        )

    def test_an_unstamped_config_log_in_a_normal_answer_is_retried_and_flagged(self):
        command = "show running-config"
        answer = ["Building configuration...", "%SYS-5-CONFIG_I: Configured from console by console", "end"]
        with patch.object(record_labs, "SECONDS_BETWEEN_ATTEMPTS", 0):
            console, recording, text = self.record_one_command("R1", "R1#", command, [answer] * 3)
        self.assertEqual(console.typed, [command] * 3)
        self.assertEqual(recording.problems, [f"console log line inside the answer to `{command}` on R1 after 3 attempts"])
        self.assertIn("[typed 3 times:", text)
        self.assertIn("[problem]", text)
        self.assertNotIn("%SYS-5-CONFIG_I", text)

    def test_a_command_with_no_output_is_recorded_as_no_output(self):
        console, recording, text = self.record_one_command("CORE1", "CORE1#", "show access-lists", [[]])
        self.assertEqual(console.typed, ["show access-lists"])
        self.assertEqual(recording.problems, [])
        self.assertIn("CORE1#show access-lists\n(no output)\n", text)

    def test_asa_empty_answers_and_skip_notices_keep_shared_session_format(self):
        for command, answer in (
            ("configure terminal", "configure terminal"),
            ("enable", "[skipped] enable (already privileged)"),
        ):
            with self.subTest(command=command):
                device = record_labs.AsaDevice()
                device.console = Mock(prompt="ASAV1#")
                device.console.command_label.return_value = command
                device.console.type = AsyncMock(return_value=f"{answer}\r\nASAV1#")
                _, recording, text = self.record_one_command(
                    "ASAV1", "ASAV1#", command, [], console=device, device_os="asa",
                )
                self.assertEqual(recording.problems, [])
                device.console.type.assert_awaited_once_with(command)
                self.assertTrue(text.endswith(f"ASAV1#{answer}\n"), text)

    def wait_until(self, name, prompt, item, answers, interval, *, console=None, device_os="ios"):
        """Run one wait-until item on a stand-in console and return the console, recording, text and session."""
        with tempfile.TemporaryDirectory() as temporary:
            console = console if console is not None else StandInConsole(name, prompt, answers)
            recording = record_labs.Recording(Path(temporary) / "lab.txt", ["lab"])
            session = record_labs.LabSession(
                argparse.Namespace(host_type=None, server="http://gns3.invalid",
                                   linux_endpoint_username=None, linux_endpoint_password=None),
                self.catalog,
                self.catalog["scenarios"][LAB],
                {},
            )
            session.topology = {**session.topology, "nodes": {**session.topology["nodes"], name: {"device_os": device_os}}}
            session.devices[name] = console
            with patch.object(record_labs, "SECONDS_BETWEEN_POLLS", interval, create=True):
                asyncio.run(session._wait_until(item, recording))
            text = recording.file.read_text(encoding="utf-8")
        return console, recording, text, session

    def test_parses_a_wait_until_line_and_keeps_a_plain_wait(self):
        items = record_labs.parse_commands(
            "wait 2400 for R1> show ntp status to show Clock is synchronized\nwait 40\n"
        )
        self.assertEqual(len(items), 2, items)
        wait_until, wait = items
        self.assertEqual((wait_until.kind, wait_until.device, wait_until.seconds), ("wait_until", "R1", 2400))
        self.assertEqual((wait_until.command, wait_until.text), ("show ntp status", "Clock is synchronized"))
        self.assertEqual((wait.kind, wait.seconds), ("wait", 40))

    def test_refuses_a_malformed_wait_until_line(self):
        with self.assertRaisesRegex(ValueError, "line 2"):
            record_labs.parse_commands("== Look\nwait for R1> show ntp status to show clock\n")

    def test_refuses_a_whitespace_only_wait_until_command(self):
        with self.assertRaisesRegex(ValueError, "line 2 is not a heading, a wait or a command"):
            record_labs.parse_commands("== Look\nwait 10 for R1>  \t  to show clock\n")

    def test_a_wait_until_counts_its_whole_cap_in_the_run_budget(self):
        items = [record_labs.Item("wait_until", "Clock is synchronized", "R1", 2400, command="show ntp status")]
        self.assertEqual(record_labs.budget_seconds(items), 600 + 2400)

    def test_waiting_until_a_device_shows_the_text_stops_as_soon_as_it_does(self):
        item = record_labs.Item("wait_until", "Clock is synchronized", "R1", 60, command="show ntp status")
        unsynchronized = ["Clock is unsynchronized, stratum 4, reference is 10.70.100.60"]
        console, recording, text, _ = self.wait_until(
            "R1",
            "R1#",
            item,
            [unsynchronized, unsynchronized, ["Clock is synchronized, stratum 3, reference is 10.70.100.60"]],
            0.01,
        )
        self.assertEqual(console.typed, ["show ntp status"] * 3)
        self.assertEqual(recording.problems, [])
        waited = [line for line in text.splitlines() if "[waited" in line]
        self.assertEqual(len(waited), 1, text)
        self.assertRegex(waited[0], r"^\[waited \d+ seconds until R1 showed Clock is synchronized\]$")
        self.assertNotIn("Clock is unsynchronized", text)
        self.assertNotIn("stratum 3", text)

    def test_wait_until_ignores_a_match_in_an_unsolicited_console_log(self):
        item = record_labs.Item("wait_until", "Clock is synchronized", "R1", 60, command="show ntp status")
        console, recording, text, _ = self.wait_until(
            "R1",
            "R1#",
            item,
            [["%SYS-5-NOTICE: Clock is synchronized"], [SSH_CLOSE_LOG_LINE, "Clock is synchronized"]],
            0.01,
        )
        self.assertEqual(console.typed, ["show ntp status"] * 2)
        self.assertEqual(recording.problems, [])
        self.assertIn("until R1 showed Clock is synchronized", text)

    def test_a_wait_that_never_matches_reports_a_problem_and_writes_no_wait_line(self):
        item = record_labs.Item("wait_until", "Clock is synchronized", "R1", 3, command="show ntp status")
        console, recording, text, session = self.wait_until("R1", "R1#", item, [], 1)
        self.assertGreaterEqual(len(console.typed), 3)
        console.writer.close.assert_not_called()
        self.assertIs(session.devices["R1"], console)
        self.assertEqual(len(recording.problems), 1, recording.problems)
        self.assertIn("R1", recording.problems[0])
        self.assertIn("show ntp status", recording.problems[0])
        self.assertIn("3 seconds", recording.problems[0])
        self.assertNotIn("[waited", text)
        self.assertIn("[problem]", text)

    def test_a_reply_after_the_wait_cap_is_not_a_match_and_drops_the_console(self):
        cancelled = []

        async def late_reply(console, command):
            try:
                await asyncio.sleep(0.05)
            except asyncio.CancelledError:
                cancelled.append(command)
                raise
            return "show ntp status\r\nClock is synchronized\r\nR1#"

        item = record_labs.Item("wait_until", "Clock is synchronized", "R1", 0.02, command="show ntp status")
        with patch.object(StandInConsole, "type", late_reply):
            console, recording, text, session = self.wait_until("R1", "R1#", item, [], 0.01)
        self.assertEqual(len(recording.problems), 1, text)
        self.assertIn("within 0.02 seconds", text)
        self.assertNotIn("[waited", text)
        self.assertEqual(cancelled, ["show ntp status"])
        self.assertNotIn("R1", session.devices)
        console.writer.close.assert_called_once_with()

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
