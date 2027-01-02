"""Connect browser terminals to device consoles.

The site keeps one connection to each device and remembers what it showed. A learner who
reloads the page or comes back later sees the same text, and two windows show the same console.

"Check My Work" uses the same connections, because a device has only one console. It types while the
console is at a prompt, and the learner sees nothing of it. See `DeviceConsole.ask`.
"""

from __future__ import annotations

import asyncio
import re
import time
from typing import Awaitable, Callable, Dict, List, Optional, Set, Tuple

from netops_labs.consoles.commands import LOG_MESSAGE, NOT_UNDERSTOOD
from netops_labs.consoles.nxos import COMMAND_REFUSAL as NXOS_COMMAND_REFUSAL
from netops_labs.consoles.screen_text import KERNEL_MESSAGE, PromptLine, read_prompt, show_text
from netops_labs.web.telnet_stream import TelnetDecoder, encode

REMEMBERED_BYTES = 200_000
# A window that stops reading is dropped once it is this many messages behind.
WAITING_MESSAGES = 1000
# Shells such as Alpine's ask the terminal where its cursor is. Repeating an old question would
# make the browser type an answer into whatever runs now.
CURSOR_QUESTION = b"\x1b[6n"
CONNECT_TIMEOUT = 10
NEVER = float("-inf")
# Devices lose characters when many lines arrive at once.
SECONDS_BETWEEN_COMMANDS = 0.2
# IOS throws away what is typed while it pings, so the next command waits for the prompt.
SENDS_PINGS = re.compile(r"(?:do )?(?:ping|traceroute)\b")
SECONDS_FOR_A_PING = 120

SECONDS_TO_REACH_A_PROMPT = 8
SECONDS_TO_ANSWER = 60
# A console that said nothing for this long has finished what it was showing.
QUIET_SECONDS = 0.3
# Keys that work on the command line of Cisco IOS and of Linux shells.
END_OF_LINE, ERASE_LINE = "\x05", "\x15"
SHOW_LINE_AGAIN = "\x12"  # Cisco only. A shell would search its history.
STOP_ON_CISCO, STOP_ON_LINUX = "\x1e", "\x03"
MORE = re.compile(r"--More--\s*$")
LOGIN = re.compile(r"(?:login|username|password):\s*$", re.IGNORECASE)
# Commands that only look, so the network needs no time to settle after them.
ONLY_LOOKS = re.compile(
    r"(?:do )?(?:sh|show|ping|traceroute|trace|terminal|ip (?:a|r|addr|route)(?: show.*)?$|cat|en|enable)\b"
)

Address = Tuple[str, int]


class ConsoleBusy(Exception):
    """Nothing could be asked, because of what is on the console now. The message says what to do about it."""


class NotUnderstood(ConsoleBusy):
    """The device refused the command."""


class DeviceConsole:
    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self._reader = reader
        self._writer = writer
        self._shown = bytearray()
        # How much was ever shown, which goes on counting when the start of `_shown` is cut off.
        self._shown_ever = 0
        self._windows: Set[asyncio.Queue] = set()
        self._typing = asyncio.Lock()
        # One list of commands at a time, also while a ping is waited for.
        self._sending = asyncio.Lock()
        # What the device says while the site asks it something. None while the learner sees everything.
        self._hidden: Optional[bytearray] = None
        # What the learner typed since they last pressed Enter.
        self._typed = ""
        self._heard = time.monotonic()
        self.last_change = NEVER
        """When something was last entered that can change the device."""
        self.closed = False
        self._reading = asyncio.create_task(self._read())

    async def _read(self) -> None:
        decoder = TelnetDecoder()
        try:
            while data := await self._reader.read(4096):
                text, reply = decoder.feed(data)
                if reply:
                    self._writer.write(reply)
                if text:
                    self._show(text)
        except OSError:
            pass
        finally:
            self.closed = True
            self._writer.close()
            for window in list(self._windows):
                self._send(window, None)

    def _show(self, text: bytes) -> None:
        self._heard = time.monotonic()
        if self._hidden is not None:
            self._hidden += text
            return
        self._shown += text
        self._shown_ever += len(text)
        if len(self._shown) > REMEMBERED_BYTES:
            # Cut at a line, so that the start is not half a character or color code.
            cut = self._shown.find(b"\n", len(self._shown) - REMEMBERED_BYTES)
            del self._shown[: cut + 1]
        for window in list(self._windows):
            self._send(window, text)

    def _send(self, window: asyncio.Queue, text: Optional[bytes]) -> None:
        try:
            window.put_nowait(text)
        except asyncio.QueueFull:
            self._windows.discard(window)
            window.get_nowait()
            window.put_nowait(None)

    def open_window(self) -> asyncio.Queue:
        """Return a queue that starts with the text so far. None means that the console closed."""
        window: asyncio.Queue = asyncio.Queue(WAITING_MESSAGES)
        if self._shown:
            window.put_nowait(bytes(self._shown).replace(CURSOR_QUESTION, b""))
        self._windows.add(window)
        return window

    def close_window(self, window: asyncio.Queue) -> None:
        self._windows.discard(window)

    @property
    def window_count(self) -> int:
        return len(self._windows)

    async def type(self, text: str) -> None:
        async with self._typing:
            if "\r" in text:
                self._note_change(text)
                self._typed = text.rpartition("\r")[2]
            else:
                self._typed += text
            await self._write(text)

    async def run(self, commands: List[str]) -> None:
        async with self._sending:
            if not all(ONLY_LOOKS.match(command.strip()) for command in commands):
                self.last_change = time.monotonic()
            # Asked once, before anything is typed: between commands the last line may be half an answer.
            on_cisco = read_prompt(self._recent(), is_cisco=True) is not None
            for number, command in enumerate(commands, 1):
                async with self._typing:
                    before = self._shown_ever
                    await self._write(f"{command}\r")
                await asyncio.sleep(SECONDS_BETWEEN_COMMANDS)
                if number < len(commands) and on_cisco and SENDS_PINGS.match(command.strip()):
                    # The lock is free meanwhile, so that Ctrl+Shift+6 still stops the ping.
                    await self._until(lambda: self._ping_answered(command.strip(), before), SECONDS_FOR_A_PING)

    def _ping_answered(self, command: str, before: int) -> bool:
        """Whether the ping was shown and the prompt came back after it. Older prompts don't count."""
        new = self._shown_ever - before
        shown = self._shown[-new:].decode("utf-8", "replace") if new else ""
        typed_at = shown.find(command)
        if typed_at < 0 or "\n" not in shown[typed_at:]:
            return False
        line = read_prompt(shown, is_cisco=True)
        return bool(line) and not line.typed and self._quiet()

    def _note_change(self, text: str) -> None:
        """Enter was pressed. Remember when, unless the commands only look at something."""
        typed = f"{self._typed}{text}"
        if not typed.replace("\r", "").isprintable():
            # The line was edited or recalled, so only the screen knows what is on it.
            line = read_prompt(self._recent(), is_cisco=True) or read_prompt(self._recent(), is_cisco=False)
            typed = line.typed if line else ""
        commands = [each.strip() for each in typed.split("\r")]
        if not all(ONLY_LOOKS.match(command) for command in commands if command):
            self.last_change = time.monotonic()

    def _recent(self) -> str:
        return bytes(self._shown[-4000:]).decode("utf-8", "replace")

    # ---------- Asking without disturbing ----------

    async def ask(self, command: str, device: str, kind: str) -> str:
        """Run a command that only looks, and return its answer. The learner's screen stays as it is.

        What the learner types meanwhile waits until the answer is there. A command that they have half
        typed is taken off the line and put back afterwards. In configuration mode, IOS needs "do"
        but NX-OS accepts show commands directly, so neither has to leave the mode.
        Raise ConsoleBusy, without typing anything, if the console is not at a prompt.
        """
        is_cisco = kind in ("cisco", "nxos")
        async with self._typing:
            line = await self._wait_for_prompt(device, is_cisco)
            self._hidden = bytearray()
            messages: List[str] = []
            try:
                if line.typed:
                    await self._write(END_OF_LINE + ERASE_LINE)
                    # The prompt was printed before, so only the end of what follows it is heard.
                    if not await self._until(lambda: not self._line_now(is_cisco, "x").typed, 3):
                        raise ConsoleBusy(f"{device} has a half-typed command. Enter it or clear it first.")
                    self._hidden.clear()
                asked = f"do {command}" if kind == "cisco" and line.mode else command
                await self._write(f"{asked}\r")
                text = await self._read_answer(asked, line, device, is_cisco)
                lines = show_text(text).split("\n")
                typed_at = max(number for number, shown in enumerate(lines) if shown.endswith(asked))
                messages = [shown for shown in lines[typed_at + 1 :] if LOG_MESSAGE.search(shown)]
                answer = "\n".join(
                    shown
                    for shown in lines[typed_at + 1 : -1]
                    # A kernel message can leave the next prompt above the last line.
                    if not LOG_MESSAGE.search(shown)
                    and not (shown.startswith(line.prompt) and KERNEL_MESSAGE.search(shown))
                )
                if line.typed:
                    self._hidden.clear()
                    await self._write(line.typed)
                    await self._until(lambda: self._quiet() and len(self._hidden or b"") > 0, 3)
            except ConsoleBusy:
                # Something is on the console that the learner has to see.
                heard, self._hidden = bytes(self._hidden), None
                self._show(heard)
                raise
            finally:
                self._hidden = None
            if messages:
                shown_again = "\r\n".join(["", *messages, f"{line.prompt}{line.typed}"])
                self._show(shown_again.encode())
        if NOT_UNDERSTOOD.search(answer) or (kind == "nxos" and NXOS_COMMAND_REFUSAL.search(answer)):
            enable = " Type “enable” on its console, then try again." if line.prompt.endswith(">") else ""
            raise NotUnderstood(f"{device} did not accept a command that the site needs.{enable}")
        return answer

    def _quiet(self) -> bool:
        return time.monotonic() - self._heard >= QUIET_SECONDS

    async def _until(self, happened: Callable[[], bool], seconds: float) -> bool:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline and not self.closed:
            if happened():
                return True
            await asyncio.sleep(0.05)
        return False

    async def _wait_for_prompt(self, device: str, is_cisco: bool) -> PromptLine:
        found: Optional[PromptLine] = None

        def at_prompt() -> bool:
            nonlocal found
            found = read_prompt(self._recent(), is_cisco)
            return bool(found) and self._quiet()

        if not await self._until(at_prompt, SECONDS_TO_REACH_A_PROMPT / 2):
            end = self._recent().rpartition("\n")[2].strip()
            # A message can push the prompt off the line. IOS shows it again on request.
            if is_cisco and not end:
                await self._write(SHOW_LINE_AGAIN)
            await self._until(at_prompt, SECONDS_TO_REACH_A_PROMPT / 2)
        if found and self._quiet() and not self.closed:
            return found
        end = self._recent().rpartition("\n")[2]
        if self.closed:
            raise ConsoleBusy(f"The connection to {device} was closed. Try again in a moment.")
        if MORE.search(show_text(end)):
            raise ConsoleBusy(f"{device} is waiting to show more text. Press Q on its console, then try again.")
        if LOGIN.search(show_text(end)):
            raise ConsoleBusy(f"{device} is waiting for a login. Log in on its console, then try again.")
        if is_cisco and "press return to get started" in self._recent()[-300:].lower():
            raise ConsoleBusy(f"Nobody is logged in on {device}. Press Enter on its console, then try again.")
        stop = "Ctrl+Shift+6" if is_cisco else "Ctrl+C"
        raise ConsoleBusy(f"{device} is busy. Finish what runs on its console or stop it with {stop}, then try again.")

    def _line_now(self, is_cisco: bool, otherwise: str) -> PromptLine:
        """Read the line while the learner sees nothing: what was on the screen, and what came after it."""
        text = self._recent() + bytes(self._hidden or b"").decode("utf-8", "replace")
        return read_prompt(text, is_cisco) or PromptLine("", otherwise)

    async def _read_answer(self, asked: str, line: PromptLine, device: str, is_cisco: bool) -> str:
        """Read until the prompt is back. If it does not come, stop the command."""

        def heard() -> str:
            return bytes(self._hidden or b"").decode("utf-8", "replace")

        def finished() -> bool:
            # The first line is the command itself, after the prompt that was there before.
            typed, line_end, _answer = heard().partition("\n")
            if not line_end or not self._quiet():
                return False
            now = read_prompt(heard(), is_cisco)
            return bool(now) and now.prompt == line.prompt and not now.typed

        def more() -> bool:
            return is_cisco and self._quiet() and bool(MORE.search(show_text(heard().rpartition("\n")[2])))

        deadline = time.monotonic() + SECONDS_TO_ANSWER
        while time.monotonic() < deadline:
            if not await self._until(lambda: finished() or more(), deadline - time.monotonic()):
                break
            if finished():
                if any(shown.endswith(asked) for shown in show_text(heard()).split("\n")):
                    return heard()
                break
            self._heard = time.monotonic()
            await self._write(" ")
        await self._write(STOP_ON_CISCO if is_cisco else STOP_ON_LINUX)
        await self._until(finished, 5)
        raise ConsoleBusy(f"{device} did not answer in time. Look at its console, then try again.")

    async def _write(self, text: str) -> None:
        if not self.closed:
            # What was typed takes a moment to appear, so the console isn't quiet yet.
            self._heard = time.monotonic()
            self._writer.write(encode(text))
            await self._writer.drain()

    async def close(self) -> None:
        self._reading.cancel()
        await asyncio.gather(self._reading, return_exceptions=True)


class ConsoleHub:
    def __init__(self) -> None:
        self._consoles: Dict[Tuple[str, str], DeviceConsole] = {}
        self._connecting = asyncio.Lock()
        self._put_back: Dict[str, float] = {}

    async def connect(
        self, session_id: str, device: str, find_address: Callable[[], Awaitable[Address]]
    ) -> DeviceConsole:
        async with self._connecting:
            console = self._consoles.get((session_id, device))
            if console is None or console.closed:
                host, port = await find_address()
                reader, writer = await asyncio.wait_for(asyncio.open_connection(host, port), CONNECT_TIMEOUT)
                console = self._consoles[(session_id, device)] = DeviceConsole(reader, writer)
                # A console shows nothing until something is typed. Enter brings up its prompt.
                await console.type("\r")
            return console

    def open_windows(self) -> int:
        """Count the consoles that a browser shows now."""
        return sum(console.window_count for console in self._consoles.values())

    def last_change(self, session_id: str) -> float:
        """Say when a learner last entered something that can change a device of this lab, or NEVER."""
        times = [console.last_change for (owner, _device), console in self._consoles.items() if owner == session_id]
        return max([*times, self._put_back.get(session_id, NEVER)])

    def note_put_back(self, session_id: str) -> None:
        """A device got other settings without anybody typing them, so the network has to settle again."""
        self._put_back[session_id] = time.monotonic()

    async def close_session(self, session_id: str) -> None:
        self._put_back.pop(session_id, None)
        for key in [key for key in self._consoles if key[0] == session_id]:
            await self._consoles.pop(key).close()

    async def close_device(self, session_id: str, device: str) -> None:
        console = self._consoles.pop((session_id, device), None)
        if console:
            await console.close()

    async def close_all(self) -> None:
        for session_id in {session_id for session_id, _device in self._consoles}:
            await self.close_session(session_id)
