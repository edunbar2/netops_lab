"""Connect browser terminals to device consoles.

The site keeps one connection to each device and remembers what it showed. A learner who
reloads the page or comes back later sees the same text, and two windows show the same console.
"""

from __future__ import annotations

import asyncio
from typing import Awaitable, Callable, Dict, List, Optional, Set, Tuple

from netops_labs.web.telnet_stream import TelnetDecoder, encode

REMEMBERED_BYTES = 200_000
# A window that stops reading is dropped once it is this many messages behind.
WAITING_MESSAGES = 1000
# Shells such as Alpine's ask the terminal where its cursor is. Repeating an old question would
# make the browser type an answer into whatever runs now.
CURSOR_QUESTION = b"\x1b[6n"
CONNECT_TIMEOUT = 10
# Devices lose characters when many lines arrive at once.
SECONDS_BETWEEN_COMMANDS = 0.2

Address = Tuple[str, int]


class DeviceConsole:
    def __init__(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        self._reader = reader
        self._writer = writer
        self._shown = bytearray()
        self._windows: Set[asyncio.Queue] = set()
        self._typing = asyncio.Lock()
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
        self._shown += text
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
            await self._write(text)

    async def run(self, commands: List[str]) -> None:
        async with self._typing:
            for command in commands:
                await self._write(f"{command}\r")
                await asyncio.sleep(SECONDS_BETWEEN_COMMANDS)

    async def _write(self, text: str) -> None:
        if not self.closed:
            self._writer.write(encode(text))
            await self._writer.drain()

    async def close(self) -> None:
        self._reading.cancel()
        await asyncio.gather(self._reading, return_exceptions=True)


class ConsoleHub:
    def __init__(self) -> None:
        self._consoles: Dict[Tuple[str, str], DeviceConsole] = {}
        self._connecting = asyncio.Lock()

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

    async def close_session(self, session_id: str) -> None:
        for key in [key for key in self._consoles if key[0] == session_id]:
            await self._consoles.pop(key).close()

    async def close_device(self, session_id: str, device: str) -> None:
        console = self._consoles.pop((session_id, device), None)
        if console:
            await console.close()

    async def close_all(self) -> None:
        for session_id in {session_id for session_id, _device in self._consoles}:
            await self.close_session(session_id)
