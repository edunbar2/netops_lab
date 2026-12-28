"""A stand-in for the VNC screen of a device: a plain picture, and a record of the keys pressed."""

from __future__ import annotations

import socketserver
import struct
import threading
from typing import List

WIDTH, HEIGHT = 640, 400
NAME = b"stand-in screen"
# Bytes of each message a viewer sends, after its type. SetEncodings and cut text say their own length.
LENGTHS = {0: 19, 3: 9, 4: 7, 5: 5}


class _ScreenHandler(socketserver.BaseRequestHandler):
    def read(self, count: int) -> bytes:
        data = b""
        while len(data) < count:
            more = self.request.recv(count - len(data))
            if not more:
                raise ConnectionError
            data += more
        return data

    def handle(self) -> None:
        try:
            self.request.sendall(b"RFB 003.008\n")
            self.read(12)
            self.request.sendall(b"\x01\x01")  # One way to sign in: none.
            self.read(1)
            self.request.sendall(struct.pack(">I", 0))
            self.read(1)
            pixels = struct.pack(">BBBBHHHBBB3x", 32, 24, 0, 1, 255, 255, 255, 16, 8, 0)
            self.request.sendall(struct.pack(">HH", WIDTH, HEIGHT) + pixels + struct.pack(">I", len(NAME)) + NAME)
            while True:
                kind = self.read(1)[0]
                if kind == 2:
                    _padding, count = struct.unpack(">BH", self.read(3))
                    self.read(4 * count)
                elif kind == 6:
                    self.read(struct.unpack(">3xI", self.read(7))[0])
                else:
                    message = self.read(LENGTHS[kind])
                    if kind == 3 and not message[0]:
                        self.draw()
                    elif kind == 4 and message[0]:
                        self.server.keys.append(struct.unpack(">I", message[3:])[0])
        except (ConnectionError, OSError, KeyError):
            pass

    def draw(self) -> None:
        rectangle = struct.pack(">BxHHHHHi", 0, 1, 0, 0, WIDTH, HEIGHT, 0)
        self.request.sendall(rectangle + b"\x30\x20\x10\x00" * (WIDTH * HEIGHT))


class FakeScreen(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, port: int = 0):
        super().__init__(("127.0.0.1", port), _ScreenHandler)
        # The key symbols that were pressed, in order.
        self.keys: List[int] = []
        threading.Thread(target=self.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()

    @property
    def port(self) -> int:
        return self.server_address[1]
