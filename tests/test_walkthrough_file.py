import unittest

from netops_labs.catalog.walkthrough_file import WalkthroughError, parse_walkthrough, write_walkthrough
from netops_labs.learning.student_view import StudentView

TEXT = """# Lab

## Look

List the
ports.

On SW1:

```
show interfaces status
```

### How it works

- `show` displays something
  and changes nothing.
- `status` is one line per port.

### What you should see

```text
Et0/1  USER_PC

Et0/2  MGMT_PC
```

Both ports.

### Why this matters

A port can be in only one access VLAN.
"""


class WalkthroughSectionTests(unittest.TestCase):
    def test_keeps_lists_and_examples_and_does_not_take_an_example_for_commands(self):
        step = parse_walkthrough(TEXT)[0]
        self.assertEqual(step["instructions"], "List the ports.")
        self.assertEqual(step["commands"], ["show interfaces status"])
        self.assertEqual(
            step["how"], "- `show` displays something and changes nothing.\n- `status` is one line per port."
        )
        self.assertEqual(step["done_when"], "```text\nEt0/1  USER_PC\n\nEt0/2  MGMT_PC\n```\n\nBoth ports.")
        self.assertEqual(step["why"], "A port can be in only one access VLAN.")

    def test_what_is_written_reads_back_the_same(self):
        marked = TEXT.replace("show interfaces status", "show interfaces status\n<!-- wait 90 -->")
        marked += "\n### Commands to enter\n\nOn SW2:\n\n```\n<!-- wait 1 -->\n<!-- wait 2 -->\nshow clock\n```\n"
        step = parse_walkthrough(marked)[0]
        self.assertEqual(step["replay_waits"]["solution"], {0: [(0, 1), (0, 2)]})
        self.assertEqual(StudentView._step(step)["solution"]["command_groups"],
                         [{"devices": ["SW2"], "commands": ["show clock"]}])
        for text in (TEXT, marked):
            with self.subTest(text=text):
                steps = parse_walkthrough(text)
                self.assertEqual(parse_walkthrough(write_walkthrough("Lab", steps)), steps)

    def test_wait_is_positional_metadata_and_not_in_the_learner_payload(self):
        text = TEXT.replace("List the\nports.", "Wait about 90 seconds, then list the ports.")
        text = text.replace("show interfaces status", "show interfaces status\nshow clock")
        baseline = parse_walkthrough(text)[0]
        marked = parse_walkthrough(text.replace("show clock", "<!-- wait 90 -->\nshow clock"))[0]
        waits = {"main": {0: [(1, 90)]}}
        self.assertNotIn("replay_waits", baseline)
        self.assertEqual(marked, {**baseline, "replay_waits": waits})
        self.assertEqual(baseline["instructions"], "Wait about 90 seconds, then list the ports.")
        self.assertEqual(StudentView._step(marked), StudentView._step(baseline))

    def test_bad_waits_name_the_step(self):
        for mark in (
            "<!-- wait 90 seconds -->", "<!-- wait a minute -->", "<!-- wait -->",
            "<!-- wait 0 -->", "<!-- wait -1 -->", "<!-- wait 1.5 -->", "<!-- wait  1 -->",
            "<!-- WAIT 1 -->", "<!--\u00a0wait 1 -->", "<!-- wait 1", " <!-- wait 1 -->", "<!-- wait 1 --> ",
            "<!-- wait " + "9" * 5000 + " -->",
        ):
            with self.subTest(mark=mark[:50]), self.assertRaisesRegex(WalkthroughError, "step 'Look'.*wait"):
                parse_walkthrough(TEXT.replace("show interfaces status", f"{mark}\nshow interfaces status"))

    def test_waits_outside_command_blocks_are_refused(self):
        for location in ("List the", "Et0/1  USER_PC", "On SW1:", "## Look"):
            with self.subTest(location=location), self.assertRaisesRegex(WalkthroughError, "step 'Look.*wait"):
                replacement = f"{location} <!-- wait 1 -->" if location == "## Look" else f"<!-- wait 1 -->\n{location}"
                parse_walkthrough(TEXT.replace(location, replacement))

    def test_wait_before_first_step_is_refused_even_if_split(self):
        for mark in ("<!-- wait 1 -->", "<!--\nwait 1 -->"):
            with self.subTest(mark=mark), self.assertRaisesRegex(WalkthroughError, "wait mark is outside a step"):
                parse_walkthrough(f"{mark}\n{TEXT}")

    def test_wait_typos_cannot_become_commands_or_prose(self):
        for text in (
            TEXT.replace("show interfaces status", "<!-- wait1 -->\nshow interfaces status"),
            TEXT.replace("List the", "<!--\nwait 1 -->\nList the"),
            TEXT.replace("show interfaces status\n```", "<!-- wait 1 -->\nshow interfaces status\n```text"),
        ):
            with self.subTest(text=text), self.assertRaisesRegex(WalkthroughError, "step 'Look'.*wait"):
                parse_walkthrough(text)

    def test_wait_duration_limit(self):
        template = TEXT.replace("show interfaces status", "<!-- wait {seconds} -->\nshow interfaces status")
        self.assertEqual(parse_walkthrough(template.format(seconds=120))[0]["replay_waits"], {"main": {0: [(0, 120)]}})
        with self.assertRaisesRegex(WalkthroughError, "step 'Look'.*120"):
            parse_walkthrough(template.format(seconds=121))

    def test_wait_requires_commands_and_mid_block_requires_one_device(self):
        for text in (
            TEXT.replace("show interfaces status", "<!-- wait 1 -->"),
            TEXT.replace("On SW1:", "On SW1, SW2:").replace(
                "show interfaces status", "show interfaces status\n<!-- wait 1 -->\nshow clock"
            ),
        ):
            with self.assertRaisesRegex(WalkthroughError, "step 'Look'.*wait"):
                parse_walkthrough(text)


if __name__ == "__main__":
    unittest.main()
