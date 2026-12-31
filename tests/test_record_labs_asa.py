import argparse
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_walkthrough_replay import ASA_LOGIN, ASA_TOPOLOGY, _ScriptedStream

from netops_labs.consoles import session as console_session
from tools import record_labs


class RecordAsaTests(unittest.IsolatedAsyncioTestCase):
    def login_replies(self):
        return [
            ("telnet 10.80.1.1", "Username: "),
            (ASA_LOGIN["username"], "\r\nPassword: "),
            (ASA_LOGIN["password"], "\r\nASAV1> "),
            ("enable", "enable\r\nPassword: "),
            (ASA_LOGIN["enable_secret"], "\r\nASAV1# "),
            ("terminal pager 0", "terminal pager 0\r\nASAV1# "),
        ]

    async def record(self, commands, *streams):
        args = argparse.Namespace(
            server="http://127.0.0.1:3080", host_type="alpine",
            linux_endpoint_username=None, linux_endpoint_password=None,
        )
        topology = {"nodes": {**ASA_TOPOLOGY["nodes"], "SWITCH": {"device_os": "ethernet_switch"}}}
        catalog = {"topologies": {"edge": topology}, "templates": {}}
        nodes = {"INSIDE_R": {"console": 5000, "console_host": "127.0.0.1"}}
        connections = iter(streams)
        opened = []

        async def connect(*, host, port, **kwargs):
            self.assertEqual((host, port), ("127.0.0.1", 5000))
            self.assertTrue(all(stream.closed for stream in opened), "management router opened twice")
            stream = next(connections)
            opened.append(stream)
            return stream, stream

        with (
            tempfile.TemporaryDirectory() as temporary,
            contextlib.redirect_stdout(io.StringIO()) as printed,
            patch.object(console_session.telnetlib3, "open_connection", side_effect=connect),
        ):
            file = Path(temporary) / "recording.txt"
            recording = record_labs.Recording(file, ["test lab"])
            session = record_labs.LabSession(args, catalog, {"topology": "edge"}, nodes)
            await session.record(record_labs.parse_commands(commands), recording)
            return file.read_text(encoding="utf-8"), printed.getvalue()

    def assert_no_login_exchange(self, text):
        for private in ("Username:", "Password:", ASA_LOGIN["username"], ASA_LOGIN["password"], ASA_LOGIN["enable_secret"]):
            self.assertNotIn(private, text)

    async def test_records_asa_output_under_the_current_prompt(self):
        replies = [
            ("", "\r\nINSIDE_R#"),
            *self.login_replies(),
            ("show nat", "show nat\r\n\x1b[32mNo NAT rules\x1b[0m\r\nASAV1# "),
            ("configure terminal", "configure terminal\r\nASAV1(config)# "),
            ("end", "end\r\nASAV1# "),
        ]
        stream = _ConsoleStream(replies)
        text, printed = await self.record(
            f"ASAV1> enable\nASAV1> {ASA_LOGIN['enable_secret']}\n"
            "ASAV1> show nat\nASAV1> configure terminal\nASAV1> end\n", stream,
        )
        self.assertIn("ASAV1#show nat\nNo NAT rules\nASAV1#configure terminal\nASAV1(config)#end\n", text)
        self.assertNotIn("[problem]", text)
        self.assert_no_login_exchange(text + printed)
        self.assertEqual(stream.typed, [line for line, _ in replies])
        self.assertTrue(stream.closed)

    async def test_wrong_setup_password_records_only_a_safe_problem(self):
        for index in (2, 4):
            with self.subTest(login_step=index):
                replies = self.login_replies()[:index + 1]
                credential = replies[-1][0]
                replies[-1] = (credential, f"\r\nechoed by console: {credential}\r\nPassword: ")
                stream = _ConsoleStream([("", "\r\nINSIDE_R#"), *replies])
                with patch.object(stream, "at_eof", return_value=True):
                    text, printed = await self.record("ASAV1> show nat\nASAV1> show xlate\n", stream)
                self.assertRegex(text, r"\[problem\] ASAV1.*authentication failed")
                self.assertIn("[problem] ASAV1: ASAv setup did not finish", text)
                self.assertNotIn("echoed by console", text)
                self.assert_no_login_exchange(text + printed)
                self.assertEqual(stream.typed, ["", *[line for line, _ in replies]])
                self.assertTrue(stream.closed)

    async def test_records_ios_then_asa_via_the_same_router_in_order(self):
        ios = _ConsoleStream([
            ("", "\r\nINSIDE_R#"),
            ("terminal length 0", "terminal length 0\r\nINSIDE_R#"),
            ("terminal width 511", "terminal width 511\r\nINSIDE_R#"),
            ("", "\r\nINSIDE_R#"),
            ("show clock", "show clock\r\n00:00:00 UTC\r\nINSIDE_R#"),
        ])
        asa = _ConsoleStream([
            ("", "\r\nINSIDE_R#"),
            *self.login_replies(),
            ("show nat", "show nat\r\nNo NAT rules\r\nASAV1# "),
        ])
        text, _ = await self.record("INSIDE_R> show clock\nASAV1> show nat\nINSIDE_R> show version\n", ios, asa)
        self.assertIn(
            "----- INSIDE_R console -----\nINSIDE_R#show clock\n00:00:00 UTC\n\n"
            "----- ASAV1 console -----\nASAV1#show nat\nNo NAT rules\n", text,
        )
        self.assertIn("[problem] INSIDE_R> show version: INSIDE_R's console is in use by ASAV1", text)
        self.assertTrue(asa.closed)

    async def test_unsupported_device_keeps_existing_problem(self):
        text, _ = await self.record("SWITCH> show clock\n")
        self.assertIn("[problem] SWITCH> show clock: SWITCH is a kind of device that can't be recorded yet", text)


class _ConsoleStream(_ScriptedStream):
    def write(self, data):
        # IOS setup also presses Enter without a command.
        if data == "\r\n":
            self.typed.append("")
            wanted, reply = self.replies.pop(0)
            if wanted:
                raise AssertionError(f"pressed Enter, expected {wanted!r}")
            self.chunks.append(reply)
        else:
            super().write(data)
