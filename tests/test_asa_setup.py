import io
import socketserver
import threading
import unittest
from unittest import mock

try:
    from pycdlib import PyCdlib
except ImportError:
    PyCdlib = None

from netops_labs.consoles import asa
from netops_labs.consoles.asa import day0_config, day0_disk, read_until_configured
from netops_labs.consoles.telnet import TelnetPushError, run_on_console, telnetlib3


class Day0Tests(unittest.TestCase):
    def test_the_config_turns_on_the_serial_console_and_leaves_out_saving(self):
        text = day0_config("hostname ASAV1\n!\nwrite memory\n")

        self.assertEqual(text, "console serial\nhostname ASAV1\n!\n")

    @unittest.skipIf(PyCdlib is None, "needs pycdlib")
    def test_the_disk_holds_the_file_under_the_name_an_asav_looks_for(self):
        disk = PyCdlib()
        disk.open_fp(io.BytesIO(day0_disk("hostname ASAV1\n")))
        self.addCleanup(disk.close)
        found = io.BytesIO()

        disk.get_file_from_iso_fp(found, rr_path="/day0-config")

        self.assertEqual(found.getvalue(), b"hostname ASAV1\n")


@unittest.skipIf(telnetlib3 is None, "needs telnetlib3")
class BootTests(unittest.TestCase):
    def console(self, prompt: str) -> int:
        class Answer(socketserver.BaseRequestHandler):
            def handle(self):
                while self.request.recv(1024):
                    self.request.sendall(f"\r\n{prompt}> ".encode("ascii"))

        server = socketserver.ThreadingTCPServer(("127.0.0.1", 0), Answer)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_address[1]

    def test_the_firewall_is_ready_once_it_shows_its_name(self):
        port = self.console("ASAV1")

        log = run_on_console(read_until_configured("127.0.0.1", port, "ASAV1", timeout=10), 20)

        self.assertIn("ASAV1>", log)

    def test_a_firewall_that_stays_blank_is_reported(self):
        port = self.console("ciscoasa")

        with mock.patch.object(asa, "UNCONFIGURED_SECONDS", 1), mock.patch.object(asa, "NUDGE_SECONDS", 0.5):
            with self.assertRaisesRegex(TelnetPushError, "without its configuration"):
                run_on_console(read_until_configured("127.0.0.1", port, "ASAV1", timeout=20), 30)


if __name__ == "__main__":
    unittest.main()
