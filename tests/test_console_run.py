import asyncio
import unittest

from netops_labs.web import consoles


class _Device:
    """A console like IOS: it keeps what is typed while it shows something, and drops it while it pings.

    A `show` answers late and in two halves, so the last line is half an answer for a while.
    """

    def __init__(self, prompt):
        self.prompt, self.busy, self.ran = prompt, None, []
        self.waiting = []
        self.reader = asyncio.StreamReader()
        self.reader.feed_data(prompt.encode())

    def write(self, data):
        typed = data.decode().rstrip("\r\n\x00")
        if self.busy == "ping":
            return
        if self.busy:
            self.waiting.append(typed)
        else:
            self._start(typed)

    def _start(self, typed):
        self.ran.append(typed)
        self.reader.feed_data(f"{typed}\r\n".encode())
        ios = self.prompt.endswith("#") and " " not in self.prompt
        if ios and typed.startswith(("ping", "show")):
            self.busy = typed.split()[0]
            self.reader.feed_data(b"half an answer")
            asyncio.get_running_loop().call_later(0.8, self._answer)
        else:
            self._answer()

    def _answer(self):
        self.busy = None
        self.reader.feed_data(f"\r\n{self.prompt}".encode())
        while self.waiting and not self.busy:
            self._start(self.waiting.pop(0))

    async def drain(self):
        pass

    def close(self):
        pass


class RunCommandsTests(unittest.TestCase):
    def _run(self, prompt, commands):
        async def play():
            device = _Device(prompt)
            console = consoles.DeviceConsole(device.reader, device)
            await asyncio.sleep(0.4)
            await console.run(commands)
            await console.close()
            return device.ran

        return asyncio.run(play())

    def test_the_command_after_an_ios_ping_is_not_lost(self):
        commands = ["ping 10.0.0.9", "ping 10.0.0.2", "show ip route"]
        self.assertEqual(self._run("R1#", commands), commands)

    def test_a_ping_typed_behind_a_slow_answer_is_still_waited_for(self):
        commands = ["show ip route", "ping 10.0.0.9", "ping 10.0.0.2"]
        self.assertEqual(self._run("R1#", commands), commands)

    def test_a_linux_command_is_not_waited_for(self):
        commands = ["ping 10.0.0.9", "ip a"]
        self.assertEqual(self._run("/ # ", commands), commands)


if __name__ == "__main__":
    unittest.main()
