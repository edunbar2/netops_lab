import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from netops_labs.catalog.walkthrough_file import (
    WalkthroughError,
    parse_walkthrough,
    write_walkthrough,
)
from netops_labs.consoles import session as console_session
from netops_labs.labs import replay

REFUSAL = "% Invalid input detected at '^' marker."


def walkthrough(commands, device="NX1"):
    return f"""## Look

Look at the switch.

On {device}:

```
{commands}
```

### What you should see

The answer.
"""


class ReplayPromptTests(unittest.TestCase):
    def replay(self, commands, answers=None):
        typed = []

        async def enter(session, device, command, hold=False):
            typed.append((command, hold))
            return (answers or {}).get(command, f"{device}#{command}")

        folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / "recordings"
        with patch.object(replay._Session, "enter", new=enter):
            path = replay.replay_walkthrough(MagicMock(), "lab", parse_walkthrough(walkthrough(commands)), folder)
        return typed, path.read_text()

    def test_only_a_command_followed_by_its_answer_is_held(self):
        typed, _ = self.replay("configure replace flash0:a list\n<!-- wait 1 -->\ny\nclear counters\nshow clock")
        self.assertEqual(typed, [("configure replace flash0:a list", True), ("y", False),
                                 ("clear counters", False), ("show clock", False)])

    def test_a_held_command_and_its_answer_are_typed_without_a_line_feed(self):
        console = console_session._Console(MagicMock(), MagicMock(), "ios")
        console.reader.at_eof.return_value = False
        console.prompt = "R1#"
        question = "configure replace flash0:a\r\nAre you sure? [no]: "
        with (
            patch.object(console_session, "read_some", AsyncMock(side_effect=[question, "", "y\r\nR1#", ""])),
            patch.object(console_session, "type_line", AsyncMock()) as held,
            patch.object(console_session, "write_line", AsyncMock()) as fed,
        ):
            asyncio.run(console.enter("R1", "configure replace flash0:a", hold=True))
            asyncio.run(console.enter("R1", "y"))
        self.assertEqual([call.args[1] for call in held.await_args_list], ["configure replace flash0:a", "y"])
        fed.assert_not_awaited()
        self.assertEqual(console.prompt, "R1#")

    def test_nxos_asks_for_a_new_prompt_when_a_log_message_follows_it(self):
        for message in ("%STP-2-VPC_PEERSWITCH_CONFIG_DISABLED: peer-switch is disabled.", "stp: Please note"):
            with self.subTest(message=message):
                shown = f"vpc domain 10\r\nNX1(config-vpc-domain)# 2027 Jan  1 11:17:39 NX1 %$ VDC-1 %$ {message}\r\n"
                reader = MagicMock()
                reader.at_eof.return_value = False
                console = console_session._Console(reader, MagicMock(), "nxos")
                read = AsyncMock(side_effect=[shown, "", "\r\nNX1(config-vpc-domain)# ", ""])
                with (
                    patch.object(console_session, "SECONDS_QUIET_BEFORE_ENTER", 0),
                    patch.object(console_session, "read_some", read),
                    patch.object(console_session, "type_line", AsyncMock()) as typed,
                    patch.object(console_session, "write_line", AsyncMock()) as fed,
                ):
                    asyncio.run(console.cisco("vpc domain 10", require_echo=True))
                self.assertEqual([call.args[1] for call in typed.await_args_list], ["vpc domain 10", ""])
                fed.assert_not_awaited()

    def test_a_command_marked_refused_goes_on_when_the_device_refuses_it(self):
        typed, recording = self.replay("<!-- refused -->\nshow vpc brief\nshow clock", {"show vpc brief": REFUSAL})
        self.assertEqual([command for command, _ in typed], ["show vpc brief", "show clock"])
        self.assertIn(replay.REFUSED_TRANSCRIPT_LINE, recording)
        self.assertNotIn("[problem]", recording)

    def test_a_command_marked_refused_stops_the_replay_when_it_is_accepted(self):
        with self.assertRaisesRegex(replay.ReplayRejected, "accepted `show vpc brief`"):
            self.replay("<!-- refused -->\nshow vpc brief")

    def test_the_mark_covers_one_command_only(self):
        with self.assertRaisesRegex(replay.ReplayRejected, "did not understand `show clock`"):
            self.replay("<!-- refused -->\nshow vpc brief\nshow clock", {"show vpc brief": REFUSAL,
                                                                        "show clock": REFUSAL})

    def test_a_shows_mark_stops_the_replay_when_the_output_does_not_match(self):
        commands = "<!-- shows ^Gi0/1 .* 1 +B?DR -->\nshow ip ospf interface brief\nshow clock"
        good = "NX1#show ip ospf interface brief\nGi0/1        10    0    10.0.0.14/30       1     BDR   1/1"
        typed, _ = self.replay(commands, {"show ip ospf interface brief": good})
        self.assertEqual(len(typed), 2)
        with self.assertRaisesRegex(replay.ReplayRejected, "did not show"):
            self.replay(commands, {"show ip ospf interface brief": good.replace(" 1     BDR", " 100   BDR")})

    def test_a_shows_mark_is_hidden_and_survives_rewriting(self):
        steps = parse_walkthrough(walkthrough("show a\n<!-- shows up$ -->\nshow b"))
        self.assertEqual(steps[0]["commands"], ["show a", "show b"])
        self.assertEqual(parse_walkthrough(write_walkthrough("Lab", steps)), steps)
        for bad in ("show a\n<!-- shows x -->", "<!-- shows ( -->\nshow a", "<!--shows x-->\nshow a"):
            with self.subTest(text=bad), self.assertRaises(WalkthroughError):
                parse_walkthrough(walkthrough(bad))

    def test_a_shows_mark_does_not_pass_on_the_typed_command(self):
        commands = "<!-- shows 10\\.1\\.1\\.1 -->\nshow ip route 10.1.1.1"
        echo = "NX1#show ip route 10.1.1.1\n"
        with self.assertRaisesRegex(replay.ReplayRejected, "did not show"):
            self.replay(commands, {"show ip route 10.1.1.1": echo + "% Subnet not in table"})
        self.replay(commands, {"show ip route 10.1.1.1": echo + "Routing entry for 10.1.1.1/32"})

    def test_a_misspelled_mark_is_an_error(self):
        for line in ("<!-- refuse -->", "<!-- show x -->", "<!- shows x -->", "<!-- note -->"):
            for text in (walkthrough(f"{line}\nshow a"), walkthrough("show a").replace("Look at the switch.", line)):
                with self.subTest(text=text), self.assertRaisesRegex(WalkthroughError, "not a known mark"):
                    parse_walkthrough(text)
        parse_walkthrough(walkthrough("show a").replace("Look at the switch.", "Look.\n\n```text\n<!-- xml -->\n```"))

    def test_the_mark_is_hidden_and_survives_rewriting(self):
        steps = parse_walkthrough(walkthrough("show a\n<!-- wait 5 -->\n<!-- refused -->\nshow b"))
        self.assertEqual(steps[0]["commands"], ["show a", "show b"])
        self.assertEqual(steps[0]["replay_refused"], {"main": {0: [1]}})
        self.assertEqual(parse_walkthrough(write_walkthrough("Lab", steps)), steps)

    def test_a_misplaced_mark_is_an_error(self):
        for bad in (
            walkthrough("show a\n<!-- refused -->"),
            walkthrough("<!--refused-->\nshow a"),
            walkthrough("<!-- refused -->\n<!-- refused -->\nshow a"),
            walkthrough("show a").replace("Look at the switch.", "<!-- refused -->"),
            "<!-- refused -->\n" + walkthrough("show a"),
        ):
            with self.subTest(text=bad), self.assertRaises(WalkthroughError):
                parse_walkthrough(bad)


if __name__ == "__main__":
    unittest.main()
