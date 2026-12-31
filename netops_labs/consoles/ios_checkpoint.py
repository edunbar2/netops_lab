"""Turn what a Cisco IOS device shows about itself into settings that can be typed into a new one.

`show running-config` is not quite that: it leaves out the VLANs of a switch, the keys for SSH, and that a port
is on, which a new router needs to be told.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List

from netops_labs.consoles.cisco import should_push_node
from netops_labs.consoles.ios_config import without_log_messages

RUNNING_CONFIG = "show running-config"
# Not every device knows these. Without VLANs or keys, there is nothing to keep.
VLANS = "show vlan brief"
SSH_KEYS = "show crypto key mypubkey rsa"

VLAN = re.compile(r"^(\d+)\s+(\S.*?)\s+(active|suspended|act/\S+|sus/\S+)(?:\s|$)", re.MULTILINE)
BUILT_IN_VLANS = {1, 1002, 1003, 1004, 1005}
KEY_NAME = re.compile(r"^\s*Key name: (\S+)", re.MULTILINE)
BANNER = re.compile(r"^banner \S+ \^C.*?\^C$\n?", re.MULTILINE | re.DOTALL)
BANNER_START = re.compile(r"banner \S+ (?P<sign>\S)")
# IOSv comes with this banner, so a new device already has it.
IOSV_BANNER = "IOSv is strictly limited to use for evaluation"
# What the device writes by itself. A new one refuses it or makes its own.
NOT_TYPED = re.compile(
    r"Building configuration|Current configuration|version |boot-(?:start|end)-marker|license udi|end$"
    r"|crypto pki (?:trustpoint|certificate chain) (?:TP-self-signed|SLA-TrustPoint)"
)
# From here on, a server that can't be reached may have to allow each command. So these are typed last.
TYPED_LAST = re.compile(r"aaa (?:authorization|accounting) ")
# A console prompt alone on a line, such as "CORE1#" or "CORE1(config)#".
PROMPT_LINE = re.compile(r"^[A-Za-z0-9_.-]+(?:\([^)]*\))?[#>]\s*$")


def can_keep_checkpoints(node: Dict[str, Any]) -> bool:
    return should_push_node(node) and node.get("device_os") != "nxos"


def is_complete(running_config: str) -> bool:
    lines = without_log_messages(running_config).splitlines()
    while lines and (not lines[-1].strip() or PROMPT_LINE.match(lines[-1].strip())):
        lines.pop()
    return (
        bool(lines)
        and lines[-1].strip() == "end"
        and bool(re.search(r"^hostname \S+", running_config, re.MULTILINE))
    )


def without_banners(text: str) -> str:
    """Keep exact command lines, dropping multiline text whose contents are not commands."""
    lines = []
    delimiter = ""
    macro = False
    for raw in text.splitlines():
        if delimiter:
            if (raw.strip() == "@" if delimiter == "@" and macro else delimiter in raw):
                delimiter = ""
            continue
        if banner := re.match(r"\s*ban(?:n(?:e(?:r)?)?)?\s+\S+\s+(\^C|\S)(.*)", raw, re.IGNORECASE):
            sign, body = banner.groups()
            macro = False
            if sign not in body:
                delimiter = sign
        elif re.match(r"\s*macro name\s", raw, re.IGNORECASE):
            delimiter = "@"
            macro = True
        else:
            lines.append(raw)
    return "\n" + "\n".join(lines)


def settings_to_type(running_config: str, vlans: str = "", ssh_keys: str = "") -> str:
    """Return the settings as the lab builder types them into a new device."""
    text = BANNER.sub(_retype_banner, without_log_messages(running_config))
    first: List[str] = []
    ports: List[str] = []
    last: List[str] = []
    for section in _sections(text):
        if NOT_TYPED.match(section[0]):
            continue
        if section[0].startswith("interface ") and " shutdown" not in section:
            section.append(" no shutdown")
        if TYPED_LAST.match(section[0]):
            last += section
        elif ports or section[0].startswith("interface "):
            ports += section
        else:
            first += section
    return "\n".join([*first, *_vlans(vlans), *ports, *_ssh_keys(ssh_keys, running_config), *last, "end", ""])


def _sections(text: str) -> List[List[str]]:
    """Split a configuration into commands, each with the lines that belong to it."""
    sections: List[List[str]] = []
    banner_end = ""
    for raw in text.splitlines():
        line = raw.rstrip()
        if banner_end:
            sections[-1].append(line)
            banner_end = "" if line.endswith(banner_end) else banner_end
            continue
        banner = BANNER_START.match(line)
        if banner:
            sections.append([line])
            banner_end = "" if line.count(banner["sign"]) > 1 else banner["sign"]
            continue
        if not line or line.startswith("!"):
            continue
        if line.startswith(" ") and sections:
            sections[-1].append(line)
        else:
            sections.append([line])
    return sections


def _retype_banner(banner: "re.Match[str]") -> str:
    """Use a sign that can be typed. The device shows Ctrl+C, which ends the text, as two characters."""
    if IOSV_BANNER in banner.group():
        return ""
    sign = next(each for each in "~`|@%$" if each not in banner.group())
    return banner.group().replace("^C", sign)


def _vlans(shown: str) -> List[str]:
    lines: List[str] = []
    for number, name, state in VLAN.findall(shown):
        if int(number) in BUILT_IN_VLANS:
            continue
        lines += [f"vlan {number}", f" name {name}"]
        if state.startswith("sus"):
            lines.append(" state suspend")
        if state.endswith("lshut"):
            lines.append(" shutdown")
        lines.append("exit")
    return lines


def _ssh_keys(shown: str, running_config: str) -> List[str]:
    """Make new keys under the same names, because a device never shows its private ones."""
    host = re.search(r"^hostname (\S+)", running_config, re.MULTILINE)
    domain = re.search(r"^ip domain[ -]name (\S+)", running_config, re.MULTILINE)
    usual_name = f"{host.group(1)}.{domain.group(1)}" if host and domain else ""
    lines = []
    for name in KEY_NAME.findall(shown):
        if name.endswith(".server"):
            continue  # The device makes this one itself.
        label = "" if name == usual_name else f"general-keys label {name} "
        lines.append(f"crypto key generate rsa {label}modulus 2048")
    return lines
