"""Shared telnet helpers for device consoles."""

from __future__ import annotations

import asyncio
import socket
import sys
import time
from typing import Any, Dict, Optional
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


def require_telnetlib3() -> None:
    if telnetlib3 is None:
        print("telnetlib3 is required for --push-config or --verify.", file=sys.stderr)
        print("Install it with: /usr/bin/python3 -m pip install telnetlib3", file=sys.stderr)
        raise SystemExit(2)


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
