"""Get a Cisco Nexus (NX-OS) switch to its prompt, from its first boot onwards."""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any

from netops_labs.consoles.telnet import TelnetPushError, read_some, type_line

# A fresh NX-OSv 9000 needs about 11 minutes from power-on until it is configured (server test, 2026-12-28).
SECONDS_TO_LOG_IN = 900
RETRY_SECONDS = 30  # Don't answer the same question again sooner than this.
BUSY_SECONDS = 5  # A console that never goes quiet is answered after this long anyway.
NUDGE_SECONDS = 90  # Press Enter after this long without a word, for a switch that is already waiting.

FIRST_BOOT_QUESTION = "(yes/skip/no)"  # "Abort Power On Auto Provisioning". Enter alone means "no".
# A fresh switch that skipped its setup has no password. Ours then sets "admin".
PASSWORDS = ("", "admin")

PROMPT = re.compile(r"[\r\n][A-Za-z0-9_.-]+#\s*$")
CONFIG_PROMPT = re.compile(r"[\r\n][A-Za-z0-9_.-]+\([^)\r\n]*\)#\s*$")
COMMAND_PROMPT_TEXT = r"[A-Za-z0-9_.-]+(?:\([^)\r\n]*\))?#"
COMMAND_PROMPT = re.compile(rf"\n{COMMAND_PROMPT_TEXT}[ \t\n]*\Z")
# A VDC log record can start right after the prompt, with no prompt redraw.
# Match complete records only, preserving any prompt in front of the timestamp.
COMMAND_SYSLOG = re.compile(
    rf"^({COMMAND_PROMPT_TEXT}[ \t]+)?"
    r"\d{4} [A-Z][a-z]{2} +\d{1,2} \d{2}:\d{2}:\d{2} [A-Za-z0-9_.-]+ "
    r"%\$ VDC-\d+ %\$ (?:%[A-Z0-9_]+(?:-[A-Z0-9_]+)*-[0-7]-[A-Z0-9_]+:|stp:)[^\n]*(?=\n)",
    re.MULTILINE,
)
COMMAND_REFUSAL = re.compile(r"^% (?:Invalid|Incomplete) command at '\^' marker\.$", re.MULTILINE)


async def prepare_nxos_console(reader: Any, writer: Any, hostname: str, timeout: int = SECONDS_TO_LOG_IN) -> str:
    """Skip first-boot provisioning, log in, and return what the console showed."""
    deadline = time.time() + timeout
    seen = ""
    fresh = ""  # What arrived since the last thing typed.
    heard = time.time()
    skipped = 0.0
    unanswered = 0.0  # When output that hasn't been acted on began to arrive.
    attempt = 0

    async def answer(line: str) -> None:
        nonlocal fresh, heard
        await type_line(writer, line, 0.5)
        fresh = ""
        heard = time.time()

    # One Enter for a console that is already at a prompt. At the first-boot question it only repeats it.
    await answer("")
    while time.time() < deadline:
        out = await read_some(reader, 1.0)
        now = time.time()
        if out:
            heard = now
            unanswered = unanswered or now
            seen += out
            fresh += out
            # Read everything first, so that a question shown twice is answered once.
            if now - unanswered < BUSY_SECONDS:
                continue
        elif not unanswered:
            if now - heard >= NUDGE_SECONDS:
                await answer("")
            await asyncio.sleep(0.1)
            continue
        unanswered = 0.0
        lowered = fresh.lower()

        if CONFIG_PROMPT.search(fresh):
            await answer("end")
        elif PROMPT.search(fresh):
            return seen
        elif FIRST_BOOT_QUESTION in lowered:
            if now - skipped >= RETRY_SECONDS:
                await answer("skip")
                skipped = time.time()
        elif re.search(r"password:\s*$", lowered):
            await answer(PASSWORDS[attempt % len(PASSWORDS)])
            attempt += 1
        elif re.search(r"login:\s*$", lowered):
            await answer("admin")

    raise TelnetPushError(f"{hostname}: console did not get through first boot and log in", seen)
