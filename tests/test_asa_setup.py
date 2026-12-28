import io
import unittest

try:
    from pycdlib import PyCdlib
except ImportError:
    PyCdlib = None

from netops_labs.consoles.asa import day0_config, day0_disk, neighbors_of


class Day0Tests(unittest.TestCase):
    def test_the_config_leaves_out_saving(self):
        text = day0_config("hostname ASAV1\n!\nwrite memory\n")

        self.assertEqual(text, "hostname ASAV1\n!\n")

    @unittest.skipIf(PyCdlib is None, "needs pycdlib")
    def test_the_disk_holds_the_file_under_the_name_an_asav_looks_for(self):
        disk = PyCdlib()
        disk.open_fp(io.BytesIO(day0_disk("hostname ASAV1\n")))
        self.addCleanup(disk.close)
        found = io.BytesIO()

        disk.get_file_from_iso_fp(found, rr_path="/day0-config")

        self.assertEqual(found.getvalue(), b"hostname ASAV1\n")


class NeighborTests(unittest.TestCase):
    def test_only_routers_on_a_shared_network_are_asked_to_ping(self):
        topology = {
            "nodes": {
                "ASAV1": {"device_os": "asa"},
                "EDGE": {"device_os": "ios"},
                "FAR": {"device_os": "ios"},
                "PC": {"device_os": "linux"},
            }
        }
        configs = {
            "ASAV1": "interface GigabitEthernet0/2\n ip address 10.0.0.1 255.255.255.0\n",
            "EDGE": "interface Ethernet0/0\n ip address 10.0.0.2 255.255.255.0\n",
            "FAR": "interface Ethernet0/0\n ip address 10.9.0.2 255.255.255.0\n",
            "PC": "ip address 10.0.0.3 255.255.255.0\n",
        }

        self.assertEqual(neighbors_of("ASAV1", topology, configs), [("EDGE", ["10.0.0.1"])])


if __name__ == "__main__":
    unittest.main()
