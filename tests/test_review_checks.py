import argparse
import contextlib
import copy
import io
import unittest

from netops_labs.catalog.loader import load_catalog
from netops_labs.catalog.scenarios import is_legacy_scenario
from netops_labs.consoles.cisco import should_push_node
from netops_labs.consoles.ios_config import SECTION
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs
from netops_labs.labs.faults import render_start_and_finish
from tools import review_checks
from tools.review_checks import apply_commands, differences, read_config
from tools.try_labs import labs_with_checks

NAT = "svc_nat_acl_wrong_source"
GRE = "virt_gre_tunnel_source_wrong"
ROCKY = "rhel9_nmcli_static_ip_dns"


class ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(None)
        folders = resolve_template_dirs(argparse.Namespace(template_dir=None), cls.catalog)
        cls.environment = create_template_environment(folders)

    def mistakes(self, lab_id, change=lambda checks: None):
        catalog = {**self.catalog, "scenarios": {lab_id: copy.deepcopy(self.catalog["scenarios"][lab_id])}}
        change(catalog["scenarios"][lab_id]["automatic_checks"])
        return review_checks.review_lab(catalog, self.environment, lab_id)[0]

    def test_every_checks_file_in_the_catalog_is_right(self):
        for lab_id in labs_with_checks(self.catalog):
            with self.subTest(lab_id):
                self.assertEqual(self.mistakes(lab_id), [])

    def test_knows_every_command_that_opens_a_section(self):
        for lab_id, lab in self.catalog["scenarios"].items():
            if is_legacy_scenario(lab_id, lab):
                continue
            topology = self.catalog["topologies"][lab["topology"]]
            nodes = topology["nodes"]
            for texts in render_start_and_finish(self.environment, topology, lab, "alpine"):
                routers = [text for name, text in texts.items() if should_push_node(nodes[name])]
                lines = [line for text in routers for line in text.splitlines() if line and not line.startswith("!")]
                for line, following in zip(lines, lines[1:]):
                    if following.startswith(" ") and not line.startswith(" "):
                        self.assertRegex(line, SECTION, lab_id)

    def test_an_exit_only_leaves_the_section(self):
        config = review_checks.read_config("interface Ethernet0/0\n shutdown\nexit\nip dhcp snooping")
        self.assertEqual(config, {"interface Ethernet0/0": ["shutdown"], "": ["ip dhcp snooping"]})

    def test_finds_mistakes(self):
        def commands(*lines):
            return lambda c: c["solution"][0].update(commands=["configure terminal", *lines, "end"])

        def check(**fields):
            return lambda c: c["checks"][0].update(fields)

        right_list = "access-list 100 permit ip 10.50.50.0 0.0.0.255 any"
        cases = {
            "wrong value": (NAT, commands("no access-list 100", right_list.replace("50.50", "50.51")), "is missing"),
            "old line stays": (NAT, commands(right_list), "is left over"),
            "extra change": (NAT, commands("no access-list 100", right_list, "ip routing x"), "`ip routing x`"),
            "wrong interface": (
                GRE,
                commands("interface Tunnel1", "tunnel source Ethernet0/0"),
                "section `interface Tunnel1` is left over",
            ),
            "wrong device": (GRE, lambda c: c["solution"][0].update(device="HQ"), "BRANCH differs"),
            "nothing to remove": (NAT, commands("no access-list 101"), "removes something that is not there"),
            "never ends": (NAT, lambda c: c["solution"][0]["commands"].pop(), "has to be `end`"),
            "not configuring": (NAT, lambda c: c["solution"][0]["commands"].pop(0), "outside of `configure terminal`"),
            "fault not at the start": (GRE, lambda c: c["fault"][0].update(shows="Ethernet0/3"), "not show this at"),
            "fault never goes away": (GRE, lambda c: c["fault"][0].update(shows="Tunnel0"), "still shows this"),
            "words of another system": (
                ROCKY,
                lambda c: c["checks"][1].update(shows=r"[1-9]\d* packets received"),
                r"[1-9]\d* received",
            ),
            "unknown address": (NAT, check(command="ping -c 4 10.50.50.77"), "10.50.50.77"),
            "endless ping": (NAT, check(command="ping 10.50.50.1"), "never ends"),
            "unreadable ping": (NAT, check(command="ping 10.50.50.1 repeat 3"), "write the ping as"),
            "pattern of a router": (NAT, check(shows="Success rate is [1-9]"), "use one of these patterns"),
            "reads the answer": (NAT, check(command="show running-config"), "Ask for the outcome"),
            "nothing works at the start": (
                NAT,
                lambda c: [item.update(passes_at_start=False) for item in c["checks"]],
                "passes_at_start",
            ),
        }
        for name, (lab_id, change, message) in cases.items():
            with self.subTest(name):
                self.assertIn(message, "\n".join(self.mistakes(lab_id, change)))

    def test_the_command_reports_and_fails(self):
        with contextlib.redirect_stdout(io.StringIO()) as printed:
            self.assertEqual(review_checks.main([GRE]), 0)
        self.assertEqual(printed.getvalue(), f"{GRE}: looks right\n")
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            review_checks.main(["vlan"])


class ConfigurationTests(unittest.TestCase):
    def changed(self, before, after, *commands):
        config = read_config(before)
        problems = apply_commands(config, ["configure terminal", *commands, "end"], read_config(after))
        return problems + differences(config, read_config(after), read_config(before))

    def test_archive_config_is_typed_outside_the_configuration(self):
        config = read_config("")
        self.assertEqual(apply_commands(config, ["archive config"], config), [])
        self.assertTrue(apply_commands(config, ["archive log"], config))

    def test_no_shutdown_and_replaced_values(self):
        before = "interface Ethernet0/0\n ip address 10.0.0.1 255.255.255.0\n shutdown\n"
        after = "interface Ethernet0/0\n ip address 10.0.0.2 255.255.255.0\n no shutdown\n"
        commands = ["interface Ethernet0/0", "ip address 10.0.0.2 255.255.255.0", "no shutdown"]
        self.assertEqual(self.changed(before, after, *commands), [])

    def test_lines_inside_an_address_family(self):
        before = "router bgp 1\n address-family ipv4 vrf A\n  redistribute static\n exit-address-family\n"
        after = before.replace("static", "connected")
        commands = ["router bgp 1", "address-family ipv4 vrf A", "no redistribute static", "redistribute connected"]
        self.assertEqual(self.changed(before, after, *commands), [])

    def test_lines_that_turn_something_off(self):
        self.assertEqual(self.changed("no cdp run\n", "", "cdp run"), [])
        self.assertIn("left over", "".join(self.changed("no cdp run\n", "")))
        self.assertEqual(self.changed("", "no ip http server\n", "no ip http server"), [])
        self.assertIn("is missing", "".join(self.changed("", "no ip http server\n")))
        before = "ip dhcp snooping\nip dhcp snooping vlan 10\n"
        self.assertEqual(self.changed(before, "ip dhcp snooping vlan 10\n", "no ip dhcp snooping"), [])

    def test_an_ipv6_ping_needs_an_address_of_the_lab(self):
        addresses = review_checks.known_addresses(["interface Ethernet0/0\n ipv6 address 2001:db8:12:0::2/64\n"])
        ping = {"device": "R1", "command": "ping 2001:DB8:12::2", "shows": "Success rate is [1-9]"}
        self.assertEqual(review_checks.review_check(ping, {"R1"}, set(), addresses), [])
        ping["command"] = "ping 2001:db8:12::3"
        self.assertIn("2001:db8:12::3", review_checks.review_check(ping, {"R1"}, set(), addresses)[0])

    def test_shows_ipv6_addresses_like_a_router_does(self):
        config = review_checks.read_config("ipv6 route 2001:db8:20::/64 2001:db8:12::2\nntp server 10.0.0.1\n")
        shown = review_checks.show_running_config(config, "show running-config | include route")
        self.assertEqual(shown, "ipv6 route 2001:DB8:20::/64 2001:DB8:12::2")

    def test_a_router_id_does_not_open_a_section(self):
        before = "router ospf 1\n router-id 1.1.1.1\n network 10.0.0.0 0.0.0.255 area 0\n"
        after = f"{before} passive-interface Ethernet0/1\n"
        self.assertEqual(self.changed(before, after, "router ospf 1", "passive-interface Ethernet0/1"), [])

    def test_a_global_command_inside_a_section_is_noticed(self):
        after = "interface Ethernet0/0\n description x\n!\nip route 0.0.0.0 0.0.0.0 10.0.0.1\n"
        before = "interface Ethernet0/0\n description x\n"
        route = "ip route 0.0.0.0 0.0.0.0 10.0.0.1"
        self.assertTrue(self.changed(before, after, "interface Ethernet0/0", route))
        self.assertEqual(self.changed(before, after, "interface Ethernet0/0", "exit", route), [])

    def test_a_no_line_takes_back_an_earlier_line(self):
        config = read_config("enable secret admin\nno enable secret\n")
        self.assertEqual(config[""], ["no enable secret"])

    def test_a_secret_value_is_the_learners(self):
        self.assertEqual(
            self.changed("no enable secret\n", "enable secret admin\n", "enable secret Lab-Secret-1"), [])
        self.assertIn("is missing", "".join(self.changed("no enable secret\n", "enable secret admin\n")))

    def test_the_order_of_an_access_list_counts(self):
        before = "ip access-list extended WEB\n deny ip any any\n"
        after = "ip access-list extended WEB\n permit tcp any any eq 80\n deny ip any any\n"
        found = self.changed(before, after, "ip access-list extended WEB", "permit tcp any any eq 80")
        self.assertIn("another order", "".join(found))


if __name__ == "__main__":
    unittest.main()
