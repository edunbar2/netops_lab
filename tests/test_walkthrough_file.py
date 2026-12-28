import unittest

from netops_labs.catalog.walkthrough_file import parse_walkthrough, write_walkthrough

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
        steps = parse_walkthrough(TEXT)
        self.assertEqual(parse_walkthrough(write_walkthrough("Lab", steps)), steps)


if __name__ == "__main__":
    unittest.main()
