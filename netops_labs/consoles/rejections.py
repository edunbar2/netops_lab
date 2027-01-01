"""Find the commands that a Cisco device refused, from its console log."""

from __future__ import annotations

import re
from typing import List, Tuple

PROMPT = re.compile(r"^[A-Za-z0-9_.-]+(?:\([^)]*\))?[#>]\s*(\S.*)$")
# Log messages look like %LINK-3-UPDOWN: they report events, not answers to a command.
LOG_MESSAGE = re.compile(r"^%[A-Z0-9_]+(?:-[A-Z0-9_]+)*-[0-7]-")
# Remarks that IOS prints although it accepted the command.
REMARKS = re.compile(
    r"^%\s*(?:"
    r"Warning"
    r"|Generating "
    r"|The key modulus size is "
    r"|Portfast (?:has been|will be) configured"
    r"|Default route without gateway"
    r"|OSPF: Reference bandwidth is changed"
    r"|OSPF: Reload or use "
    r"|Only classful networks will be redistributed"
    r"|Access VLAN does not exist\. Creating"
    r"|Interface \S+ IPv[46] disabled and address"
    r"|You already have RSA keys defined|They will be replaced"
    r")",
    re.IGNORECASE,
)
# IOS says this when a lab that already has keys makes them again. Nothing else may say it.
KEYS_AGAIN = re.compile(r"^crypto key generate rsa modulus \d+$")
KEYS_AGAIN_REMARKS = re.compile(r"^% (?:You already have RSA keys defined named \S+\.|They will be replaced\.)$")


def find_rejected_commands(log: str, device_os: str = "ios") -> List[Tuple[str, str]]:
    """Return (command, device message) for every error in the log, in order.

    IOS starts an error with % and prints it below the command it refused. NX-OS and ASA also use "ERROR:".
    """
    errors = ("%", "ERROR:") if device_os in ("nxos", "asa") else ("%",)
    rejected: List[Tuple[str, str]] = []
    command = "unknown command"
    for raw_line in re.split(r"[\r\n]+", log):
        line = raw_line.strip()
        typed = PROMPT.match(line)
        if typed:
            command = typed.group(1).strip()
        elif line.startswith(errors) and not LOG_MESSAGE.match(line) and not REMARKS.match(line):
            if KEYS_AGAIN.match(command) and KEYS_AGAIN_REMARKS.match(line):
                continue
            rejected.append((command, line))
    return rejected
