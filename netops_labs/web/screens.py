"""Pass VNC screens through to the browser.

GNS3 2.2 hands only text consoles to a browser, so the site connects to a screen itself. The bytes
are not changed: noVNC in the browser speaks VNC with the device. Each window has its own connection.
"""

from __future__ import annotations

import asyncio
from contextlib import suppress
from typing import Callable

from fastapi import WebSocket, WebSocketDisconnect

# VNC message types for a key press and for the mouse. Others are sent without anyone doing anything.
USED_BY_A_PERSON = (4, 5)


async def relay_screen(
    socket: WebSocket, reader: asyncio.StreamReader, writer: asyncio.StreamWriter, used: Callable[[], None]
) -> None:
    async def from_device() -> None:
        while data := await reader.read(65536):
            await socket.send_bytes(data)

    async def from_browser() -> None:
        while True:
            data = await socket.receive_bytes()
            if data[:1] and data[0] in USED_BY_A_PERSON:
                used()
            writer.write(data)
            await writer.drain()

    tasks = [asyncio.create_task(from_device()), asyncio.create_task(from_browser())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        try:
            # Not gather: when the site cancels this while it waits, gather raises a new CancelledError,
            # which whoever cancelled does not know as theirs.
            await asyncio.wait(tasks)
        finally:
            for task in tasks:
                if task.done() and not task.cancelled():
                    # What ended them only says that one side is gone.
                    task.exception()
            writer.close()
        # A device that dropped the connection is no error either.
        with suppress(OSError):
            await writer.wait_closed()
        with suppress(RuntimeError, WebSocketDisconnect):
            await socket.close()
