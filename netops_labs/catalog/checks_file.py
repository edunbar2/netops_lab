"""Read the `checks.json` of a lab: how to find out whether it is solved.

    {
      "settle_seconds": 60,
      "fault": [
        {"device": "R1", "command": "show ip interface brief", "shows": "Ethernet0/0 .*administratively down"}
      ],
      "checks": [
        {"title": "PC1 reaches its gateway", "device": "PC1", "command": "ping -c 4 192.168.10.1",
         "shows": "[1-9]\\d* packets received", "passes_at_start": true},
        {"title": "PC1 reaches PC2", "device": "PC1", "command": "ping -c 4 192.168.20.100",
         "shows": "[1-9]\\d* packets received"}
      ],
      "solution": [
        {"device": "R1", "commands": ["configure terminal", "interface Ethernet0/0", "no shutdown", "end"]}
      ]
    }

`checks` describe the solved lab. They test the outcome, such as a ping, so that every valid solution
passes. Each one fails on the starting lab, unless it says `passes_at_start`. Those prove that the rest
of the lab works, and that a solution breaks nothing.
`fault` proves that the starting lab has the intended fault, and not some other one.
`solution` is typed on the devices as it stands, to try the lab.
`settle_seconds` is how long the network needs to settle after it starts or changes.

`shows` and `lacks` are regular expressions, matched against what the device answers to the command.

Only the titles may ever reach a learner who has not finished. The rest gives the answer away. The hints of
"Check my work" come from netops_labs/learning/diagnosis.py, which does not read this file.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

DEFAULT_SETTLE_SECONDS = 60
FILE_FIELDS = {"settle_seconds", "fault", "checks", "solution"}
PROOF_FIELDS = {"device", "command", "shows", "lacks"}


class ChecksError(ValueError):
    pass


def parse_checks(data: Dict[str, Any]) -> Dict[str, Any]:
    """Return the file's content with its optional fields filled in, or say what is wrong with it."""
    _refuse_unknown_fields("the file", data, FILE_FIELDS)
    settle_seconds = data.get("settle_seconds", DEFAULT_SETTLE_SECONDS)
    if not isinstance(settle_seconds, int) or isinstance(settle_seconds, bool) or settle_seconds < 0:
        raise ChecksError("settle_seconds must be a whole number")
    parsed = {
        "settle_seconds": settle_seconds,
        "fault": [_parse_proof(f"fault {number}", entry) for number, entry in _entries(data, "fault")],
        "checks": [_parse_check(f"check {number}", entry) for number, entry in _entries(data, "checks")],
        "solution": [_parse_solution(f"solution {number}", entry) for number, entry in _entries(data, "solution")],
    }
    if all(check["passes_at_start"] for check in parsed["checks"]):
        raise ChecksError("at least one check has to fail on the starting lab")
    return parsed


def is_shown(proof: Dict[str, Any], answer: str) -> bool:
    """Return whether a device's answer is what the proof or check asks for."""
    # Silence proves nothing, also not that something is missing.
    found = bool(answer.strip())
    if "shows" in proof:
        found = found and bool(re.search(proof["shows"], answer, re.MULTILINE))
    if "lacks" in proof:
        found = found and not re.search(proof["lacks"], answer, re.MULTILINE)
    return found


def _entries(data: Dict[str, Any], field: str) -> List[tuple]:
    entries = data.get(field)
    if not isinstance(entries, list) or not entries or not all(isinstance(entry, dict) for entry in entries):
        raise ChecksError(f"'{field}' must be a list with at least one object")
    return list(enumerate(entries, start=1))


def _parse_proof(name: str, entry: Dict[str, Any], more_fields: frozenset = frozenset()) -> Dict[str, Any]:
    _refuse_unknown_fields(name, entry, PROOF_FIELDS | more_fields)
    _require_text(name, entry, "device", "command")
    patterns = [field for field in ("shows", "lacks") if field in entry]
    if not patterns:
        raise ChecksError(f"{name} needs 'shows' or 'lacks'")
    _require_text(name, entry, *patterns)
    for field in patterns:
        try:
            re.compile(entry[field])
        except re.error as exc:
            raise ChecksError(f"{name} has a mistake in '{field}': {exc}") from exc
    return dict(entry)


def _parse_check(name: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    check = _parse_proof(name, entry, frozenset({"title", "passes_at_start"}))
    _require_text(name, check, "title")
    if not isinstance(check.setdefault("passes_at_start", False), bool):
        raise ChecksError(f"{name}: 'passes_at_start' must be true or false")
    return check


def _parse_solution(name: str, entry: Dict[str, Any]) -> Dict[str, Any]:
    _refuse_unknown_fields(name, entry, {"device", "commands"})
    _require_text(name, entry, "device")
    commands = entry.get("commands")
    if not isinstance(commands, list) or not commands or not all(isinstance(line, str) for line in commands):
        raise ChecksError(f"{name} needs a list of commands")
    return dict(entry)


def _require_text(name: str, entry: Dict[str, Any], *fields: str) -> None:
    for field in fields:
        if not isinstance(entry.get(field), str) or not entry[field].strip():
            raise ChecksError(f"{name} needs '{field}'")


def _refuse_unknown_fields(name: str, entry: Dict[str, Any], known: set) -> None:
    unknown = sorted(entry.keys() - known)
    if unknown:
        raise ChecksError(f"{name} has an unknown field '{unknown[0]}'")
