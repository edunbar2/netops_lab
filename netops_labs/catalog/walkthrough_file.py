"""Read and write the `walkthrough.md` of a lab.

Each step is a second-level heading, followed by what to do:

    ## Find the PC's port on the switch

    List the ports on SW1. The Name column says what each one connects to.

    On SW1:

    ```
    show interfaces status
    ```

    ### How it works

    - `show` displays something and changes nothing.

    ### What you should see

    USER_PC is on Et0/1 and the port says "connected".

    ### Commands to enter

    A short reason for these commands.

    On SW1:

    ```
    configure terminal
    ...
    end
    ```

    ### Why this matters

    A connected port rules out a bad cable.

"Commands to enter" holds what the learner is asked to configure. The site keeps it closed until the
learner opens it, so the commands above it are the ones that are shown at once.

The commands, "How it works" and "Why this matters" are optional. One step can have commands for several
groups of devices, and one group can name several devices: "On DIST1, DIST2:".
The site shows the text as Markdown, so it can have lists and `code`. A block that names a
language, such as ```text, is an example to read, not commands to type.
Text above the first step is for people who edit the file, and is not shown to students.

To pause a replay, put `<!-- wait N -->` on its own line inside a plain fenced command block
with at least one command, including under "Commands to enter". Use exactly the spaces shown,
with no indentation or trailing spaces. N is an ASCII decimal integer from 1 through 120 seconds
(no leading zeroes). In a single-device block it can go before, between, or after commands.
In a multi-device block it can go before the first or after the last command only: replay waits
once, before or after the entire group. The mark is not sent to consoles or shown to learners.

Some commands are meant to be refused, such as a command for a feature that is still off. Put
`<!-- refused -->` on its own line right above such a command. The replay then goes on when the
device refuses it, and stops when the device accepts it.

To have the replay look at what a command printed, put `<!-- shows PATTERN -->` on its own line right
above it. PATTERN is a regular expression, as "shows" is in checks.json. The replay stops when no line
of the output matches.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

STEP_HEADING = "## "
SECTION_HEADING = "### "
SEE_SECTION = "What you should see"
WHY_SECTION = "Why this matters"
SOLUTION_SECTION = "Commands to enter"
HOW_SECTION = "How it works"
# Sections a step can leave out, and the fields that hold them.
OPTIONAL_SECTIONS = {HOW_SECTION: "how", WHY_SECTION: "why"}
DEVICES_LINE = re.compile(r"^On (?P<devices>[^:]+):$")
FENCE = "```"
WAIT_PREFIX = re.compile(r"<!--\s*wait(?:\b|[0-9_])", re.IGNORECASE)
WAIT_MARK = re.compile(r"<!-- wait ([1-9][0-9]{0,2}) -->")
MAX_WAIT_SECONDS = 120
REFUSED_PREFIX = re.compile(r"<!--\s*refused", re.IGNORECASE)
REFUSED_MARK = "<!-- refused -->"
# Block index -> positions, among its command lines, of the commands a device should refuse.
BlockRefused = Dict[int, List[int]]
SHOWS_PREFIX = re.compile(r"<!--\s*shows\b", re.IGNORECASE)
SHOWS_MARK = re.compile(r"<!-- shows (\S(?:.*\S)?) -->")
# Block index -> (position of the command among its lines, pattern its output should match).
BlockShows = Dict[int, List[Tuple[int, str]]]
# Block index -> (number of preceding command lines, seconds), in source order.
BlockWaits = Dict[int, List[Tuple[int, int]]]


class WalkthroughError(ValueError):
    pass


def parse_walkthrough(text: str) -> List[Dict[str, Any]]:
    """Return the steps in order.

    `command_groups` keeps which commands belong to which devices. `commands` and `devices`
    list the same things without that link, for the files in the lab folder and the catalog checks.
    """
    steps: List[Dict[str, Any]] = []
    current: List[str] = []
    title: Optional[str] = None
    in_code = False
    for line in text.splitlines():
        if line.startswith(FENCE):
            in_code = not in_code
        if line.startswith(STEP_HEADING) and not in_code:
            if title is not None:
                steps.append(_parse_step(title, current))
            elif WAIT_PREFIX.search("\n".join(current)):
                raise WalkthroughError("a replay wait mark is outside a step")
            elif REFUSED_PREFIX.search("\n".join(current)):
                raise WalkthroughError("a refused mark is outside a step")
            elif SHOWS_PREFIX.search("\n".join(current)):
                raise WalkthroughError("a shows mark is outside a step")
            title, current = line[len(STEP_HEADING) :].strip(), []
        else:
            current.append(line)
    if in_code:
        location = f"step '{title}': " if title is not None else ""
        raise WalkthroughError(f"{location}a block of commands is not closed")
    if title is None:
        raise WalkthroughError("there are no steps. Start each one with a '## ' heading")
    steps.append(_parse_step(title, current))
    return steps


def _parse_step(title: str, lines: List[str]) -> Dict[str, Any]:
    if WAIT_PREFIX.search(title):
        raise WalkthroughError(f"step '{title}' has a wait mark in its heading")
    if REFUSED_PREFIX.search(title):
        raise WalkthroughError(f"step '{title}' has a refused mark in its heading")
    if SHOWS_PREFIX.search(title):
        raise WalkthroughError(f"step '{title}' has a shows mark in its heading")
    if any("\n" in mark[0] for mark in WAIT_PREFIX.finditer("\n".join(lines))):
        raise WalkthroughError(f"step '{title}' has a wait mark split across lines")
    text: Dict[str, List[str]] = {"": []}
    groups: List[Dict[str, List[str]]] = []
    solution: List[Dict[str, List[str]]] = []
    section = ""
    devices: Optional[List[str]] = None
    commands: Optional[List[str]] = None
    in_example = False
    waits: Dict[str, BlockWaits] = {}
    block_waits: List[Tuple[int, int]] = []
    refused: Dict[str, BlockRefused] = {}
    block_refused: List[int] = []
    shows: Dict[str, BlockShows] = {}
    block_shows: List[Tuple[int, str]] = []
    for line in lines:
        if WAIT_PREFIX.search(line):
            if commands is None or line.startswith(FENCE):
                raise WalkthroughError(f"step '{title}' has a wait mark outside a command block")
            mark = WAIT_MARK.fullmatch(line)
            if not mark or int(mark[1]) > MAX_WAIT_SECONDS:
                raise WalkthroughError(
                    f"step '{title}' needs a wait mark of the form '<!-- wait N -->' (1–{MAX_WAIT_SECONDS} seconds)"
                )
            block_waits.append((len(commands), int(mark[1])))
        elif REFUSED_PREFIX.search(line):
            if commands is None or line.startswith(FENCE):
                raise WalkthroughError(f"step '{title}' has a refused mark outside a command block")
            if line != REFUSED_MARK or len(commands) in block_refused:
                raise WalkthroughError(f"step '{title}' needs one refused mark of the form '{REFUSED_MARK}'")
            block_refused.append(len(commands))
        elif SHOWS_PREFIX.search(line):
            if commands is None or line.startswith(FENCE):
                raise WalkthroughError(f"step '{title}' has a shows mark outside a command block")
            mark = SHOWS_MARK.fullmatch(line)
            if not mark or any(offset == len(commands) for offset, _ in block_shows):
                raise WalkthroughError(f"step '{title}' needs one shows mark of the form '<!-- shows PATTERN -->'")
            try:
                re.compile(mark[1])
            except re.error as exc:
                raise WalkthroughError(f"step '{title}' has a shows mark with a bad pattern: {exc}") from None
            block_shows.append((len(commands), mark[1]))
        elif not in_example and line.lstrip().startswith("<!"):
            # A misspelled mark would be typed, or shown to learners, and what it asks for never checked.
            raise WalkthroughError(f"step '{title}' has a line that is not a known mark: '{line.strip()}'")
        elif in_example or (commands is None and line.startswith(FENCE) and line.rstrip() != FENCE):
            text[section].append(line.rstrip())
            in_example = not (in_example and line.startswith(FENCE))
        elif commands is not None:
            if line.startswith(FENCE):
                target = solution if section == SOLUTION_SECTION else groups
                if block_waits:
                    if line.rstrip() != FENCE:
                        raise WalkthroughError(f"step '{title}' needs a plain closing fence for a block with a wait")
                    if not commands:
                        raise WalkthroughError(f"step '{title}' has a wait in a block without commands")
                    if devices and len(devices) > 1 and any(0 < offset < len(commands) for offset, _ in block_waits):
                        raise WalkthroughError(f"step '{title}' has a wait between commands in a multi-device block")
                    key = "solution" if section == SOLUTION_SECTION else "main"
                    waits.setdefault(key, {})[len(target)] = block_waits
                    block_waits = []
                if block_refused:
                    if block_refused[-1] >= len(commands):
                        raise WalkthroughError(f"step '{title}' has a refused mark without a command below it")
                    key = "solution" if section == SOLUTION_SECTION else "main"
                    refused.setdefault(key, {})[len(target)] = block_refused
                    block_refused = []
                if block_shows:
                    if block_shows[-1][0] >= len(commands):
                        raise WalkthroughError(f"step '{title}' has a shows mark without a command below it")
                    key = "solution" if section == SOLUTION_SECTION else "main"
                    shows.setdefault(key, {})[len(target)] = block_shows
                    block_shows = []
                target.append({"devices": devices or [], "commands": commands})
                devices = commands = None
            elif line.strip():
                commands.append(line.rstrip())
        elif line.startswith(FENCE):
            if devices is None:
                raise WalkthroughError(f"step '{title}' has commands without a line such as 'On SW1:' above them")
            commands = []
        elif line.startswith(SECTION_HEADING):
            section = line[len(SECTION_HEADING) :].strip()
            if section not in (SEE_SECTION, SOLUTION_SECTION) and section not in OPTIONAL_SECTIONS:
                raise WalkthroughError(f"step '{title}' has an unknown section '{section}'")
            text[section] = []
        elif DEVICES_LINE.match(line):
            named = DEVICES_LINE.match(line).group("devices")
            devices = [name.strip() for name in named.split(",")]
        else:
            if devices is not None and line.strip():
                raise WalkthroughError(f"step '{title}' needs its commands right after 'On {', '.join(devices)}:'")
            text[section].append(line)
    if devices is not None:
        raise WalkthroughError(f"step '{title}' names {', '.join(devices)} but gives no commands")

    step: Dict[str, Any] = {
        "title": title,
        "instructions": _as_text(text[""]),
        "commands": [command for group in groups for command in group["commands"]],
        "devices": list(dict.fromkeys(device for group in groups + solution for device in group["devices"])),
        "done_when": _as_text(text.get(SEE_SECTION, [])),
        "command_groups": groups,
    }
    if waits:
        step["replay_waits"] = waits
    if refused:
        step["replay_refused"] = refused
    if shows:
        step["replay_shows"] = shows
    for name, field in OPTIONAL_SECTIONS.items():
        if name in text:
            step[field] = _as_text(text[name])
    if SOLUTION_SECTION in text:
        if not solution:
            raise WalkthroughError(f"step '{title}' has '{SOLUTION_SECTION}' but no commands under it")
        step["solution"] = {"why": _as_text(text[SOLUTION_SECTION]), "command_groups": solution}
    for name, field in ((SEE_SECTION, "done_when"), ("description of what to do", "instructions")):
        if not step[field]:
            raise WalkthroughError(f"step '{title}' has no {name}")
    return step


def _as_text(lines: List[str]) -> str:
    """Join wrapped lines. Blank lines separate paragraphs. Lists and examples keep their lines."""
    paragraphs: List[List[str]] = [[]]
    in_example = False
    for line in lines:
        if line.startswith(FENCE):
            in_example = not in_example
        if line.strip() or in_example:
            paragraphs[-1].append(line)
        elif paragraphs[-1]:
            paragraphs.append([])
    return "\n\n".join(_as_paragraph(part) for part in paragraphs if part)


def _as_paragraph(lines: List[str]) -> str:
    if any(line.startswith(FENCE) for line in lines):
        return "\n".join(lines)
    if not lines[0].startswith("- "):
        return " ".join(" ".join(lines).split())
    items: List[str] = []
    for line in lines:
        if line.startswith("- "):
            items.append(line)
        else:
            items[-1] += f" {line}"
    return "\n".join(" ".join(item.split()) for item in items)


def write_walkthrough(heading: str, steps: List[Dict[str, Any]]) -> str:
    """Return the text of a walkthrough file for the given steps."""
    parts = [f"# {heading}"]
    for step in steps:
        parts += [f"{STEP_HEADING}{step['title']}", step["instructions"]]
        groups = step.get("command_groups")
        if groups is None:
            groups = [{"devices": step["devices"], "commands": step["commands"]}]
        waits = step.get("replay_waits", {})
        refused = step.get("replay_refused", {})
        shows = step.get("replay_shows", {})
        parts += _write_groups(groups, waits.get("main", {}), refused.get("main", {}), shows.get("main", {}))
        if step.get("solution"):
            parts.append(f"{SECTION_HEADING}{SOLUTION_SECTION}")
            if step["solution"]["why"]:
                parts.append(step["solution"]["why"])
            parts += _write_groups(step["solution"]["command_groups"], waits.get("solution", {}), refused.get("solution", {}),
                                   shows.get("solution", {}))
        if step.get("how"):
            parts += [f"{SECTION_HEADING}{HOW_SECTION}", step["how"]]
        parts += [f"{SECTION_HEADING}{SEE_SECTION}", step["done_when"]]
        if step.get("why"):
            parts += [f"{SECTION_HEADING}{WHY_SECTION}", step["why"]]
    return "\n\n".join(parts) + "\n"


def _write_groups(
    groups: List[Dict[str, List[str]]], waits: BlockWaits, refused: BlockRefused, shows: BlockShows
) -> List[str]:
    parts: List[str] = []
    for index, group in enumerate(groups):
        lines = list(group["commands"])
        # From the end, so the positions stay right; at one position the wait comes before the refused mark.
        marks = [(offset, 1, REFUSED_MARK) for offset in refused.get(index, [])]
        marks += [(offset, 0, f"<!-- wait {seconds} -->") for offset, seconds in waits.get(index, [])]
        marks += [(offset, 2, f"<!-- shows {pattern} -->") for offset, pattern in shows.get(index, [])]
        for offset, _, mark in reversed(sorted(marks, key=lambda each: each[:2])):
            lines.insert(offset, mark)
        parts += [f"On {', '.join(group['devices'])}:", "\n".join([FENCE, *lines, FENCE])]
    return parts
