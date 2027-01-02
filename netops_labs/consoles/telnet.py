"""Shared telnet helpers for device consoles."""

from __future__ import annotations

import asyncio
import socket
import sys
import threading
import time
from typing import Any, Coroutine, Dict, List, Optional
from urllib.parse import urlparse

try:
    import telnetlib3
except ImportError:
    telnetlib3 = None


class TelnetPushError(RuntimeError):
    """A device could not be set up. `console_log` holds what its console showed."""

    def __init__(self, message: str, console_log: str = ""):
        super().__init__(message)
        self.console_log = console_log
        # Escaped console bytes and what was tried, for a failure that needs explaining.
        self.diagnostics = ""


def require_telnetlib3() -> None:
    if telnetlib3 is None:
        # A string, so the site shows this and not its general "GNS3 stopped answering".
        raise SystemExit(
            "The telnetlib3 package is missing, so the lab's devices can't be configured. "
            f"Install it with: {sys.executable} -m pip install telnetlib3"
        )


def wait_for_console_port(host: str, port: int, timeout: int = 420) -> None:
    deadline = time.time() + timeout
    last_error: Optional[BaseException] = None
    while time.time() < deadline:
        try:
            with socket.create_connection((host, port), timeout=5):
                return
        except OSError as exc:
            last_error = exc
            time.sleep(3)
    raise TelnetPushError(f"Timed out waiting for {host}:{port}: {last_error}")


def run_on_console(work: Coroutine[Any, Any, str], seconds: float, grace: float = 15) -> str:
    """Run work on a console, but never longer than the given seconds. Raise TelnetPushError if they are over.

    The work has time limits of its own, but one of its steps can still get stuck, also while it is cancelled.
    It runs in a thread, which is then left behind, so that one device can't hold up everything else.
    """
    results: List[str] = []
    errors: List[BaseException] = []

    def run() -> None:
        try:
            results.append(asyncio.run(asyncio.wait_for(work, seconds)))
        except BaseException as exc:
            errors.append(exc)

    thread = threading.Thread(target=run, daemon=True)
    deadline = time.monotonic() + seconds + grace
    thread.start()
    # In short steps, because Windows can't interrupt a longer wait with Ctrl+C.
    while thread.is_alive() and time.monotonic() < deadline:
        thread.join(0.5)
    if results:
        return results[0]
    if errors and not isinstance(errors[0], (asyncio.TimeoutError, asyncio.CancelledError)):
        raise errors[0]
    raise TelnetPushError(f"The console was stuck, so it was given up after {seconds:.0f} seconds")


async def read_some(reader: Any, timeout: float = 1.0) -> str:
    chunks = []
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            chunk = await asyncio.wait_for(reader.read(4096), timeout=0.2)
            if not chunk:
                break
            chunks.append(chunk)
        except asyncio.TimeoutError:
            break
    return "".join(chunks)


async def write_line(writer: Any, line: str, delay: float = 0.1) -> None:
    writer.write(line + "\r\n")
    await writer.drain()
    await asyncio.sleep(delay)


async def type_line(writer: Any, line: str, delay: float = 0.1) -> None:
    """Type a line on a Linux or NX-OS console and press Enter.

    Enter is a carriage return only. They take the "\\r\\n" of `write_line` as pressing Enter
    twice, which puts an empty line after every line of a here-document.
    """
    writer.write(line + "\r")
    await writer.drain()
    await asyncio.sleep(delay)


def gns3_server_host(server_url: str) -> str:
    parsed = urlparse(server_url)
    if parsed.hostname:
        return parsed.hostname
    # Accept bare host strings as a convenience.
    return server_url.split("/")[0].split(":")[0]


def resolve_console_host(node: Dict[str, Any], server_url: str) -> str:
    """Return a client-reachable console host.

    GNS3 often reports console_host as 0.0.0.0 when the server listens on all
    interfaces. That address is not a valid remote destination for a client, so
    use the host from --server instead.
    """
    host = str(node.get("console_host") or "").strip()
    if host in ("", "0.0.0.0", "::", "[::]"):
        return gns3_server_host(server_url)
    return host
