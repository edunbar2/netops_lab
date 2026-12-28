import asyncio
import unittest

try:
    import anyio
    from fastapi import WebSocketDisconnect

    from netops_labs.web.screens import relay_screen
except ImportError:
    relay_screen = None


class SlowReader:
    """A screen whose connection takes a moment to let go."""

    async def read(self, _count):
        try:
            await asyncio.sleep(60)
        finally:
            await asyncio.sleep(0.2)


class Writer:
    closed = False

    def close(self):
        self.closed = True

    async def wait_closed(self):
        pass


class GoneBrowser:
    async def receive_bytes(self):
        raise WebSocketDisconnect(1000)

    async def close(self):
        pass


@unittest.skipIf(relay_screen is None, "needs install/requirements-web.txt")
class RelayScreenTests(unittest.TestCase):
    def test_being_cancelled_while_it_closes_is_an_ordinary_end(self):
        writer = Writer()

        async def close_the_window():
            with anyio.CancelScope() as scope:
                asyncio.get_running_loop().call_later(0.05, scope.cancel)
                await relay_screen(GoneBrowser(), SlowReader(), writer, lambda: None)

        # A CancelledError here would be the server's error when a browser leaves.
        asyncio.run(close_the_window())

        self.assertTrue(writer.closed)


if __name__ == "__main__":
    unittest.main()
