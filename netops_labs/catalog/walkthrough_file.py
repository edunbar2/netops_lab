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
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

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
            title, current = line[len(STEP_HEADING) :].strip(), []
        else:
            current.append(line)
    if in_code:
        raise WalkthroughError("a block of commands is not closed")
    if title is None:
        raise WalkthroughError("there are no steps. Start each one with a '## ' heading")
    steps.append(_parse_step(title, current))
    return steps


def _parse_step(title: str, lines: List[str]) -> Dict[str, Any]:
    text: Dict[str, List[str]] = {"": []}
    groups: List[Dict[str, List[str]]] = []
    solution: List[Dict[str, List[str]]] = []
    section = ""
    devices: Optional[List[str]] = None
    commands: Optional[List[str]] = None
    in_example = False
    for line in lines:
        if in_example or (commands is None and line.startswith(FENCE) and line.rstrip() != FENCE):
            text[section].append(line.rstrip())
            in_example = not (in_example and line.startswith(FENCE))
        elif commands is not None:
            if line.startswith(FENCE):
                target = solution if section == SOLUTION_SECTION else groups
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
        parts += _write_groups(groups)
        if step.get("solution"):
            parts.append(f"{SECTION_HEADING}{SOLUTION_SECTION}")
            if step["solution"]["why"]:
                parts.append(step["solution"]["why"])
            parts += _write_groups(step["solution"]["command_groups"])
        if step.get("how"):
            parts += [f"{SECTION_HEADING}{HOW_SECTION}", step["how"]]
        parts += [f"{SECTION_HEADING}{SEE_SECTION}", step["done_when"]]
        if step.get("why"):
            parts += [f"{SECTION_HEADING}{WHY_SECTION}", step["why"]]
    return "\n\n".join(parts) + "\n"


def _write_groups(groups: List[Dict[str, List[str]]]) -> List[str]:
    parts: List[str] = []
    for group in groups:
        parts += [f"On {', '.join(group['devices'])}:", "\n".join([FENCE, *group["commands"], FENCE])]
    return parts
