"""Work out what a console shows, from the raw text a device sent.

Before the site types anything on a console that a learner may be using, it has to know what is on the
line now: a prompt, a half-typed command, or the output of a program that is still running.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional

ESCAPE = re.compile(
    r"\x1b\[(?P<numbers>[0-9;?]*)[ -/]*(?P<action>[@-~])"  # Such as "erase to the end of the line".
    r"|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)"  # A window title.
    r"|\x1b[()][A-Z0-9]|\x1b[=>78]"
)
IOS_LINE = re.compile(r"(?P<prompt>[A-Za-z0-9_.-]+(?P<mode>\([^()]*\))?[#>])(?P<typed>.*)$")
# Such as "/ # ", "alpine:~# ", "[root@server ~]# " and "user@host:~$ ".
SHELL_LINE = re.compile(r"(?P<prompt>(?:\[[^\]]+\]|[\w.@:~/+-]+ ?)[#$] )(?P<typed>.*)$")
KERNEL_MESSAGE = re.compile(r"\[ *\d+\.\d+\] .*$")


@dataclass
class PromptLine:
    prompt: str
    typed: str = ""
    """A command that was started and not entered yet."""
    mode: str = ""
    """The configuration mode of a Cisco device, such as "(config-if)"."""


def show_line(raw: str) -> Optional[str]:
    """Return what one line of the console looks like, or None if that is not clear.

    Devices move the cursor back and overwrite text when somebody edits a command.
    """
    cells: List[str] = []
    column = position = 0
    while position < len(raw):
        character = raw[position]
        if character == "\x1b":
            escape = ESCAPE.match(raw, position)
            if not escape:
                return None
            position = escape.end()
            action = escape["action"]
            if action is None or action in "mhlnr":
                continue
            first = (escape["numbers"] or "").split(";")[0]
            count = int(first) if first.isdigit() else 0
            if action == "C":
                column += count or 1
            elif action == "D":
                column = max(column - (count or 1), 0)
            elif action == "G":
                column = max(count - 1, 0)
            elif action == "P":
                del cells[column : column + (count or 1)]
            elif action == "@":
                cells[column:column] = " " * (count or 1)
            elif action in "KJ" and count == 0:
                del cells[column:]
            else:
                return None
            continue
        position += 1
        if character == "\b":
            column = max(column - 1, 0)
        elif character == "\r":
            column = 0
        elif character >= " " and character != "\x7f":
            cells += " " * (column + 1 - len(cells))
            cells[column] = character
            column += 1
    return "".join(cells)


def show_text(raw: str) -> str:
    """Return text of several lines as it looks on the screen, without spaces at the line ends."""
    return "\n".join((show_line(line) or "").rstrip() for line in raw.split("\n"))


def read_prompt(raw: str, is_cisco: bool) -> Optional[PromptLine]:
    """Return the prompt that the console waits at, with what is typed there. None if it is not at a prompt."""
    line = show_line(raw.rpartition("\n")[2])
    if not is_cisco and line is not None and (not line.strip() or KERNEL_MESSAGE.match(line)):
        pushed = _prompt_above_kernel_messages(raw)
        if pushed:
            return pushed
    if line is None:
        return None
    if is_cisco:
        found = IOS_LINE.match(line)
        # IOS shifts a long command to the left and shows a "$" where it is cut off.
        if not found or found["typed"].startswith("$"):
            return None
        return PromptLine(found["prompt"], found["typed"].strip(), found["mode"] or "")
    found = SHELL_LINE.match(line)
    if not found:
        return None
    return PromptLine(found["prompt"], KERNEL_MESSAGE.sub("", found["typed"]).strip())


def _prompt_above_kernel_messages(raw: str) -> Optional[PromptLine]:
    """Find an empty shell prompt that the kernel wrote over. The cursor is then below its messages."""
    for earlier in reversed(raw.split("\n")[:-1]):
        line = show_line(earlier)
        if line is None:
            break
        if not line.strip() or KERNEL_MESSAGE.match(line):
            continue
        found = SHELL_LINE.match(line)
        # Without a message on its own line, the prompt may have been entered and something runs now.
        if found and KERNEL_MESSAGE.match(found["typed"]):
            return PromptLine(found["prompt"])
        break
    return None
