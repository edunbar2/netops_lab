import asyncio
import unittest

from netops_labs.web import consoles


class _Device:
    """A console that answers a ping late and drops what is typed before that, as IOS does."""

    def __init__(self, prompt):
        self.prompt, self.busy, self.ran = prompt, False, []
        self.reader = asyncio.StreamReader()
        self.reader.feed_data(prompt.encode())

    def write(self, data):
        typed = data.decode().rstrip("\r\n\x00")
        if self.busy:
            return
        self.ran.append(typed)
        self.reader.feed_data(f"{typed}\r\n".encode())
        if typed.startswith("ping") and self.prompt.endswith("#") and " " not in self.prompt:
            self.busy = True
            asyncio.get_running_loop().call_later(0.8, self._answer)
        else:
            self._answer()

    def _answer(self):
        self.busy = False
        self.reader.feed_data(self.prompt.encode())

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

    def test_a_linux_command_is_not_waited_for(self):
        commands = ["ping 10.0.0.9", "ip a"]
        self.assertEqual(self._run("/ # ", commands), commands)


if __name__ == "__main__":
    unittest.main()
