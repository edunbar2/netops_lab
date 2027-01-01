import asyncio
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from netops_labs.consoles import session as console_session
from tools import record_labs

LOGIN = {"username": "admin", "password": "lab-pass", "enable_secret": "lab-enable"}


def reader():
    mock = MagicMock()
    mock.at_eof.return_value = False
    return mock


class PasswordTests(unittest.TestCase):
    def test_only_the_lab_users_login_and_enable_are_answered(self):
        answer = console_session.password_to_answer
        self.assertEqual(answer("ssh -l admin 10.80.255.1", LOGIN), "lab-pass")
        self.assertEqual(answer("enable", LOGIN), "lab-enable")
        self.assertIsNone(answer("ssh -l someone 10.80.255.1", LOGIN))
        self.assertIsNone(answer("show clock", LOGIN))
        self.assertIsNone(answer("enable", {}))

    def test_replay_answers_the_password_prompt_without_showing_the_password(self):
        console = console_session._Console(reader(), MagicMock(), "ios")
        console.login, console.prompt = LOGIN, "CORE1#"
        shown = ["ssh -l admin 10.80.255.1\r\nPassword: ", "", "\r\nEDGE1#", ""]
        with (
            patch.object(console_session, "read_some", AsyncMock(side_effect=shown)),
            patch.object(console_session, "type_line", AsyncMock()) as typed,
            patch.object(console_session, "write_line", AsyncMock()) as written,
        ):
            text = asyncio.run(console.enter("CORE1", "ssh -l admin 10.80.255.1"))
        self.assertEqual([call.args[1] for call in typed.await_args_list], ["ssh -l admin 10.80.255.1", "lab-pass"])
        written.assert_not_awaited()
        self.assertIn(console_session.ANSWERED, text)
        self.assertNotIn("lab-pass", text)
        self.assertEqual(console.prompt, "EDGE1#")

    def record(self, device, command, chunks):
        with (
            patch.object(record_labs, "read_some", AsyncMock(side_effect=chunks)),
            patch.object(record_labs, "type_line", AsyncMock()) as typed,
            patch.object(record_labs, "write_line", AsyncMock()) as written,
        ):
            text = asyncio.run(device.type(command))
        return text, [call.args[1] for call in typed.await_args_list], [call.args[1] for call in written.await_args_list]

    def test_recorder_answers_a_password_prompt_that_a_log_message_follows(self):
        message = "*Jan  1 12:00:00.000: %SYS-5-CONFIG_I: Configured from console by console"
        for after in (f"\r\n{message}\r\n", f"{message}\r\n"):
            with self.subTest(after=after):
                device = record_labs.CiscoDevice("SW1", reader(), MagicMock())
                device.login = LOGIN
                shown = f"ssh -l admin 10.80.255.1\r\nPassword: {after}"
                _, typed, written = self.record(device, "ssh -l admin 10.80.255.1", [shown, "", "\r\nEDGE1#", ""])
                self.assertEqual((typed, written), (["ssh -l admin 10.80.255.1", "lab-pass"], []))

    def test_recorder_answers_enable_and_the_questions_of_reload(self):
        device = record_labs.CiscoDevice("SW1", reader(), MagicMock())
        device.login = LOGIN
        text, typed, _ = self.record(device, "enable", ["enable\r\nPassword: ", "", "\r\nSW1#", ""])
        self.assertEqual(typed, ["enable", "lab-enable"])
        self.assertNotIn("lab-enable", text)

        _, typed, written = self.record(device, "reload", ["reload\r\nSave? [yes/no]: ", ""])
        self.assertEqual((typed, written), (["reload"], []))
        _, typed, _ = self.record(device, "no", ["no\r\nProceed with reload? [confirm]", ""])
        self.assertEqual(typed, ["no"])
        _, typed, _ = self.record(device, "", ["\r\nSW1>", ""])
        self.assertEqual(typed, [""])
        self.assertFalse(device.asking)
        text, typed, _ = self.record(device, "enable", ["enable\r\nPassword: ", "", "\r\nSW1#", ""])
        self.assertEqual(typed, ["enable", "lab-enable"])
        self.assertFalse(device.reloaded)


if __name__ == "__main__":
    unittest.main()
