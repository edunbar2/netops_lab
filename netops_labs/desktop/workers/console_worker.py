"""Keep one device console connected in the background."""

from __future__ import annotations

import re
import socket
import threading
from typing import List, Optional

from PySide6.QtCore import QThread, Signal

ANSI_ESCAPE_RE = re.compile(r"\x1B\[[0-?]*[ -/]*[@-~]")


def sanitize_console_text(raw: bytes) -> str:
    """Decode and normalize console output for safer rendering in Qt widgets."""
    text = raw.decode("utf-8", errors="replace")
    text = ANSI_ESCAPE_RE.sub("", text)
    cleaned_chars: List[str] = []
    for ch in text:
        if ch in {"\n", "\r", "\t"}:
            cleaned_chars.append(ch)
            continue
        category = ord(ch)
        if category < 32 or category == 127:
            continue
        cleaned_chars.append(ch)
    return "".join(cleaned_chars)


class ConsoleWorker(QThread):
    output = Signal(str, str)
    status = Signal(str, str)

    def __init__(self, device_name: str, host: str, port: int):
        super().__init__()
        self.device_name = device_name
        self.host = host
        self.port = int(port)
        self._running = True
        self._socket: Optional[socket.socket] = None
        self._lock = threading.Lock()
        self._pending: List[bytes] = []

    def queue_text(self, text: str) -> None:
        if not text:
            return
        payload = text.encode("utf-8", errors="ignore")
        with self._lock:
            self._pending.append(payload)

    def stop(self) -> None:
        self._running = False
        try:
            if self._socket:
                self._socket.shutdown(socket.SHUT_RDWR)
        except Exception:
            pass
        try:
            if self._socket:
                self._socket.close()
        except Exception:
            pass

    def run(self) -> None:
        try:
            sock = socket.create_connection((self.host, self.port), timeout=8)
            sock.settimeout(0.25)
            self._socket = sock
            self.status.emit(self.device_name, f"Connected to {self.host}:{self.port}")
            while self._running:
                with self._lock:
                    pending = self._pending[:]
                    self._pending.clear()
                for payload in pending:
                    try:
                        sock.sendall(payload)
                    except Exception as exc:
                        self.status.emit(self.device_name, f"Send failed: {exc}")
                        self._running = False
                        break
                if not self._running:
                    break
                try:
                    data = sock.recv(4096)
                    if data:
                        cleaned = sanitize_console_text(data)
                        if cleaned:
                            self.output.emit(self.device_name, cleaned)
                    else:
                        self.status.emit(self.device_name, "Console closed by remote host.")
                        break
                except socket.timeout:
                    continue
                except Exception as exc:
                    self.status.emit(self.device_name, f"Console error: {exc}")
                    break
        except Exception as exc:
            self.status.emit(self.device_name, f"Connection failed: {exc}")
        finally:
            try:
                if self._socket:
                    self._socket.close()
            except Exception:
                pass
            self.status.emit(self.device_name, "Disconnected")
