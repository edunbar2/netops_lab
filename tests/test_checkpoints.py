"""Checkpoints: what is typed into the new device, and putting one device back on the site."""

import time
import unittest.mock

from support.simulated_devices import CiscoDevice
from test_learning_site import CONSOLES, LAB, SiteTestCase
from test_work_checks import SimulatedLabTestCase

from netops_labs.consoles.ios_checkpoint import is_complete, settings_to_type
from netops_labs.consoles.ios_config import missing_settings
from netops_labs.learning.store import DATABASE_NAME, LearningStore

# Shortened from a real IOSv switch, with parts of other devices added.
SWITCH = """Building configuration...

Current configuration : 4738 bytes
!
! Last configuration change at 04:23:40 UTC Mon Dec 28 2026
!
version 15.2
service timestamps log datetime msec
!
hostname ACCESS1
!
boot-start-marker
boot-end-marker
!
enable secret 5 $1$abcd$efgh
!
username admin privilege 15 secret 5 $1$ijkl$mnop
aaa new-model
!
aaa authentication login default local
aaa authorization exec default local
!
ip domain-name lab.local
crypto pki trustpoint TP-self-signed-1
 enrollment selfsigned
!
crypto pki certificate chain TP-self-signed-1
 certificate self-signed 01
  30820229 30820192 A0030201
  \tquit
!
interface GigabitEthernet0/0
 switchport trunk encapsulation dot1q
 switchport mode trunk
 negotiation auto
!
interface GigabitEthernet0/1
 switchport access vlan 10
 shutdown
!
interface GigabitEthernet0/2
!
ip http server
!
banner exec ^C
****
* IOSv is strictly limited to use for evaluation, demonstration and IOS  *
****^C
banner motd ^C
 Only for ~staff~
interface to the lab ^C
!
line con 0
 exec-timeout 0 0
!
end
"""
VLANS = """
VLAN Name                             Status    Ports
---- -------------------------------- --------- -------------------------------
1    default                          active    Gi0/2
10   USERS                            active    Gi0/1
20   IP phones                        act/lshut
30   OLD                              suspended
1002 fddi-default                     act/unsup
"""
KEYS = """% Key pair was generated at: 04:23:40 UTC Dec 28 2026
Key name: ACCESS1.lab.local
Key type: RSA KEYS
% Key pair was generated at: 04:23:41 UTC Dec 28 2026
Key name: ACCESS1.lab.local.server
Key name: VPN
"""


class SettingsToTypeTests(unittest.TestCase):
    def test_a_switch_gets_everything_that_can_be_typed_in_an_order_that_works(self):
        self.assertEqual(
            settings_to_type(SWITCH, VLANS, KEYS),
            """service timestamps log datetime msec
hostname ACCESS1
enable secret 5 $1$abcd$efgh
username admin privilege 15 secret 5 $1$ijkl$mnop
aaa new-model
aaa authentication login default local
ip domain-name lab.local
vlan 10
 name USERS
exit
vlan 20
 name IP phones
 shutdown
exit
vlan 30
 name OLD
 state suspend
exit
interface GigabitEthernet0/0
 switchport trunk encapsulation dot1q
 switchport mode trunk
 negotiation auto
 no shutdown
interface GigabitEthernet0/1
 switchport access vlan 10
 shutdown
interface GigabitEthernet0/2
 no shutdown
ip http server
banner motd `
 Only for ~staff~
interface to the lab `
line con 0
 exec-timeout 0 0
crypto key generate rsa modulus 2048
crypto key generate rsa general-keys label VPN modulus 2048
aaa authorization exec default local
end
""",
        )

    def test_half_a_configuration_is_not_kept(self):
        self.assertTrue(is_complete(SWITCH))
        self.assertFalse(is_complete(SWITCH[:900]))
        self.assertFalse(is_complete(""))

    def test_a_log_line_and_prompt_after_end_keep_the_configuration_complete(self):
        pki = (
            "*Dec 31 14:15:22.317: %PKI-2-NON_AUTHORITATIVE_CLOCK: PKI functions can not be initialized "
            "until an authoritative time source, like NTP, can be obtained."
        )
        self.assertTrue(is_complete(SWITCH + f"CORE1#\r\n{pki}\r\nCORE1#\r\n"))
        self.assertTrue(is_complete(SWITCH + "%SYS-5-CONFIG_I: Configured from console by console\r\nACCESS1#\r\n"))

    def test_a_cut_off_configuration_with_a_prompt_is_still_not_kept(self):
        cut_off = SWITCH[: SWITCH.index("interface GigabitEthernet0/0") + 40]
        self.assertFalse(is_complete(cut_off))
        self.assertFalse(is_complete(cut_off + "ACCESS1#\r\n"))

    def test_a_log_line_in_the_middle_of_a_configuration_is_left_out_of_the_settings(self):
        log_line = "*Dec 31 14:15:22.317: %LINK-3-UPDOWN: Interface GigabitEthernet0/1, changed state to up"
        config = (
            "hostname R1\ninterface GigabitEthernet0/0\n description uplink\n"
            " ip address 10.0.0.1 255.255.255.0\nend\n"
        )
        with_log = config.replace(" description uplink\n", f"{log_line}\n description uplink\n")
        expected = (
            "hostname R1\ninterface GigabitEthernet0/0\n description uplink\n"
            " ip address 10.0.0.1 255.255.255.0\n no shutdown\nend\n"
        )
        self.assertEqual(settings_to_type(with_log), expected)
        self.assertEqual(settings_to_type(with_log), settings_to_type(config))
        self.assertEqual(missing_settings(config, with_log), [])


class CheckpointTests(SimulatedLabTestCase):
    def save(self, client, address, device="SW1", name=""):
        return client.post(f"{address}/checkpoints", json={"device": device, "name": name})

    def put_back(self, client, address, checkpoint):
        answer = client.post(f"{address}/checkpoints/{checkpoint['id']}/put-back")
        self.assertEqual(answer.status_code, 202, answer.text)
        self.assertNotEqual(answer.json()["device_states"]["SW1"], "ready")
        deadline = time.time() + 60
        while time.time() < deadline:
            session = client.get(address).json()
            if session["device_states"]["SW1"] in ("ready", "problem"):
                return session
            time.sleep(0.05)
        self.fail("the device was not put back in time")

    def set_up(self, _name, _topology, nodes, configs, *_args, **_options):
        # Only the devices that are new, as the real one does.
        for device in {"R1", "SW1"} & set(nodes):
            for line in ["configure terminal", *configs[device].splitlines(), "end"]:
                self.gns3.consoles[device].device.run(line.strip())
        return []

    def set_vlan(self, client, address, vlan, *more):
        port = ("configure terminal", "interface Ethernet0/1")
        self.type(client, address, "SW1", *port, f"switchport access vlan {vlan}", *more, "end")

    def first_settings(self, address):
        return LearningStore(self.folder / DATABASE_NAME).first_settings(address.rsplit("/", 1)[1])

    def test_one_device_goes_back_and_the_others_keep_their_changes(self):
        client = self.open_site()
        address = self.start_lab(client)
        self.set_vlan(client, address, 10)
        self.type(client, address, "R1", "configure terminal", "interface Ethernet0/3", "description mine", "end")
        with client.websocket_connect(f"{CONSOLES}{address}/consoles/SW1") as switch:
            switch.send_json({"type": "sh cl"})
            self.read_until(switch, b"sh cl")
            answer = self.save(client, address, name=" VLAN is right ")
            self.assertEqual(answer.status_code, 201, answer.text)
        with client.websocket_connect(f"{CONSOLES}{address}/consoles/SW1") as switch:
            self.assertNotIn(b"running-config", self.read_until(switch, b"sh cl"))
        (checkpoint,) = answer.json()["checkpoints"]
        self.assertEqual((checkpoint["device"], checkpoint["name"]), ("SW1", "VLAN is right"))
        self.assertNotIn("settings", checkpoint)

        self.type(client, address, "SW1", "")
        self.set_vlan(client, address, 20)
        self.assertEqual(self.check(client, address).json()["check"]["state"], "failed")
        router = self.gns3.consoles["R1"]
        first = self.first_settings(address)

        session = self.put_back(client, address, checkpoint)
        self.assertEqual((session["status"], session["problems"]), ("ready", []))
        self.assertIs(self.gns3.consoles["R1"], router)
        self.assertIn("description mine", router.device.config["Ethernet0/3"])
        self.assertEqual(self.check(client, address).json()["check"]["state"], "solved")
        # Hints still compare with how the lab began, not with the checkpoint.
        self.assertEqual(self.first_settings(address), first)
        # It can be used again.
        self.assertEqual(session["checkpoints"], [checkpoint])

    def test_the_network_gets_time_to_settle_after_a_device_is_put_back(self):
        self.catalog["scenarios"][LAB]["automatic_checks"]["settle_seconds"] = 400
        client = self.open_site()
        address = self.start_lab(client)
        self.set_vlan(client, address, 10, "switchport voice vlan 20")
        checkpoint = self.save(client, address).json()["checkpoints"][0]
        self.put_back(client, address, checkpoint)
        with (
            unittest.mock.patch("netops_labs.web.work_checks.LONGEST_WAIT", 0),
            unittest.mock.patch("support.simulated_devices.SimulatedLab.can_reach", return_value=False),
        ):
            self.assertEqual(self.check(client, address).json()["check"]["state"], "settling")

    def test_each_device_keeps_its_newest_five_until_the_lab_is_finished(self):
        client = self.open_site()
        address = self.start_lab(client)
        self.save(client, address, "R1", "router")
        for number in range(6):
            session = self.save(client, address, name=str(number)).json()
        self.assertEqual([each["name"] for each in session["checkpoints"]], ["5", "4", "3", "2", "1", "router"])
        # A device or a lab that starts over can still go back to them.
        client.post(f"{address}/reset", json={})
        session = self.wait_until_built(client, address.rsplit("/", 1)[1])
        self.assertEqual(len(session["checkpoints"]), 6)
        finished = client.post(f"{address}/finish", json={"completed": False}).json()
        self.assertEqual(finished["checkpoints"], [])

    def test_a_console_that_cannot_be_read_says_what_to_do_and_saves_nothing(self):
        client = self.open_site()
        address = self.start_lab(client)
        self.type(client, address, "SW1", "disable")
        answer = self.save(client, address)
        self.assertEqual(answer.status_code, 409)
        self.assertRegex(answer.json()["detail"], "Nothing was saved. SW1 .* Type “enable” on its console, then try")
        self.type(client, address, "SW1", "enable")
        with unittest.mock.patch.object(CiscoDevice, "_show_all", return_value=["hostname SW1", "interface Eth"]):
            self.assertIn("did not show all", self.save(client, address).json()["detail"])
        self.assertEqual(client.get(address).json()["checkpoints"], [])

    def test_a_device_that_does_not_take_the_settings_says_so(self):
        client = self.open_site()
        address = self.start_lab(client)
        checkpoint = self.save(client, address).json()["checkpoints"][0]
        with unittest.mock.patch("netops_labs.labs.builder.push_cisco_configs", side_effect=OSError("gone")):
            session = self.put_back(client, address, checkpoint)
        self.assertEqual(session["device_states"]["SW1"], "problem")
        self.assertRegex(session["problems"][0], "^SW1: it could not be put back")
        self.assertEqual(self.put_back(client, address, checkpoint)["problems"], [])

    def test_refuses_what_has_no_checkpoints(self):
        client = self.open_site()
        address = self.start_lab(client)
        kinds = {each["name"]: each["checkpoints"] for each in client.get(address).json()["lab"]["diagram"]["devices"]}
        self.assertEqual(kinds, {"R1": True, "SW1": True, "USER_PC": False, "MGMT_PC": False})
        self.assertIn("can’t have checkpoints", self.save(client, address, "USER_PC").json()["detail"])
        self.assertEqual(self.save(client, address, "R9").status_code, 409)
        self.assertEqual(client.post(f"{address}/checkpoints/nothing/put-back").status_code, 404)


class RunningConfigOfTheLabTests(SiteTestCase):
    def test_what_the_builder_types_into_a_device_survives_a_checkpoint(self):
        """The settings of every Cisco device in the catalog, as if the device showed them, lose no line."""
        from netops_labs.cli import build_parser
        from netops_labs.consoles.ios_checkpoint import can_keep_checkpoints
        from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs
        from netops_labs.labs.faults import render_start_and_finish

        args = build_parser().parse_args([])
        environment = create_template_environment(resolve_template_dirs(args, self.catalog))
        for lab_id, lab in self.catalog["scenarios"].items():
            topology = self.catalog["topologies"][lab["topology"]]
            _start, finished = render_start_and_finish(environment, topology, lab, "alpine")
            for device, text in finished.items():
                if not can_keep_checkpoints(topology["nodes"][device]):
                    continue
                kept = settings_to_type(text).split("\n")
                lost = [
                    line.rstrip()
                    for line in text.splitlines()
                    if line.strip() and not line.startswith("!") and line.rstrip() not in kept
                ]
                self.assertEqual(lost, [], f"{device} in {lab_id}")


if __name__ == "__main__":
    unittest.main()
