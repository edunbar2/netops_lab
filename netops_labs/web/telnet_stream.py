"""Take the telnet commands out of a console's bytes, so that only terminal text is left."""

from __future__ import annotations

from typing import Set, Tuple

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
ECHO, SUPPRESS_GO_AHEAD, BINARY = 1, 3, 0
ACCEPTED_FROM_DEVICE = {ECHO, SUPPRESS_GO_AHEAD, BINARY}
ACCEPTED_FROM_US = {SUPPRESS_GO_AHEAD, BINARY}


class TelnetDecoder:
    def __init__(self) -> None:
        self._waiting = b""
        self._answered: Set[Tuple[int, int]] = set()

    def feed(self, data: bytes) -> Tuple[bytes, bytes]:
        """Return the text in the data, and what to send back. Keep an unfinished command for next time."""
        data = self._waiting + data
        self._waiting = b""
        text, reply = bytearray(), bytearray()
        position = 0
        while position < len(data):
            command_at = data.find(IAC, position)
            if command_at < 0:
                text += data[position:]
                break
            text += data[position:command_at]
            end = self._end_of_command(data, command_at)
            if end is None:
                self._waiting = data[command_at:]
                break
            command = data[command_at + 1]
            if command == IAC:
                text.append(IAC)
            elif command in (WILL, DO):
                reply += self._answer(command, data[command_at + 2])
            position = end
        return bytes(text), bytes(reply)

    @staticmethod
    def _end_of_command(data: bytes, start: int) -> int | None:
        if start + 1 >= len(data):
            return None
        command = data[start + 1]
        if command == SB:
            end = data.find(bytes([IAC, SE]), start)
            return None if end < 0 else end + 2
        length = 3 if command in (WILL, WONT, DO, DONT) else 2
        return start + length if start + length <= len(data) else None

    def _answer(self, command: int, option: int) -> bytes:
        """Answer each request once, because answering an answer can go on forever."""
        if (command, option) in self._answered:
            return b""
        self._answered.add((command, option))
        if command == WILL:
            return bytes([IAC, DO if option in ACCEPTED_FROM_DEVICE else DONT, option])
        return bytes([IAC, WILL if option in ACCEPTED_FROM_US else WONT, option])


def encode(text: str) -> bytes:
    return text.encode("utf-8").replace(bytes([IAC]), bytes([IAC, IAC]))
