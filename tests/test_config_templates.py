"""Render every lab's configs and check them for commands a device would not run."""

import ipaddress
import re
import unittest

from netops_labs.catalog.loader import load_catalog
from netops_labs.labs.config_rendering import create_template_environment, render_configs
from netops_labs.labs.faults import apply_data_patches, apply_text_patches
from netops_labs.paths import APP_DIR


class RenderedConfigTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_catalog(str(APP_DIR / "catalogs"))
        environment = create_template_environment([APP_DIR / "config_templates"])
        cls.labs = {}
        for scenario_id, scenario in cls.catalog["scenarios"].items():
            topology = cls.catalog["topologies"][scenario["topology"]]
            starting = render_configs(environment, apply_data_patches(topology, scenario), "alpine")
            finished = apply_data_patches(topology, scenario, "solution_data_patches")
            cls.labs[scenario_id] = (
                apply_text_patches(starting, scenario),
                render_configs(environment, finished, "alpine"),
            )

    def test_each_mirror_session_copies_a_port_of_its_own(self):
        for suffix in ("", "_iosv"):
            start, finished = (s["SW1"] for s in self.labs[f"na_span_wrong_source_interface{suffix}"])
            sources = re.findall(r"^monitor session (\d) source interface (\S+)$", finished, re.MULTILINE)
            self.assertEqual(len({port for _, port in sources}), 2, finished)
            self.assertNotEqual(start, finished)

    def test_no_command_is_hidden_in_a_comment(self):
        for scenario_id, lab in self.labs.items():
            for configs in lab:
                for device, config in configs.items():
                    self.assertIsNone(re.search(r"^!\S", config, re.MULTILINE), f"{scenario_id} {device}")

    def test_every_computer_has_a_cable_and_a_gateway(self):
        labs = {scenario["topology"]: scenario_id for scenario_id, scenario in self.catalog["scenarios"].items()}
        for topology_id, scenario_id in labs.items():
            topology = self.catalog["topologies"][topology_id]
            if not topology["links"]:
                continue  # A lab about reading output, without a network.
            network = "\n".join(self.labs[scenario_id][1].values())
            cabled = {link[side] for link in topology["links"] for side in "ab"}
            for name, node in topology["nodes"].items():
                self.assertIn(name, cabled, topology_id)
                if node["template"] == "host" and node["vars"].get("gateway"):
                    gateway = re.escape(node["vars"]["gateway"])
                    self.assertRegex(
                        network, rf"(?m)^ +(ip address|standby \d+ ip) {gateway}\b", f"{topology_id} {name}"
                    )

    def test_trunk_routers_give_each_vlan_a_shared_gateway(self):
        for scenario_id, lab in self.labs.items():
            topology = self.catalog["scenarios"][scenario_id]["topology"]
            if not topology.startswith(("access_edge_services_lab", "qos_architecture_lab")):
                continue
            for configs in lab:
                active = re.findall(r"^ standby (\d+) ip (\S+)$", configs["DIST1"], re.MULTILINE)
                standby = re.findall(r"^ standby (\d+) ip (\S+)$", configs["DIST2"], re.MULTILINE)
                self.assertGreaterEqual(len(active), 3, scenario_id)
                self.assertEqual(active, standby, scenario_id)

    def test_switches_get_only_commands_that_their_image_has(self):
        """IOL2 and IOSvL2 both refuse these, and IOL2 also refuses ARP access lists."""
        for scenario_id, scenario in self.catalog["scenarios"].items():
            nodes = self.catalog["topologies"][scenario["topology"]]["nodes"]
            for device, config in self.labs[scenario_id][0].items():
                if nodes[device]["template"] in {"iol2", "iosvl2"}:
                    self.assertNotRegex(config, r"(?m)^ *(mls qos|storm-control)\b", f"{scenario_id} {device}")
                if nodes[device]["template"] == "iol2":
                    self.assertNotIn("\narp access-list ", config, f"{scenario_id} {device}")

    def test_every_attached_policy_is_defined(self):
        """IOS refuses to attach a policy that does not exist."""
        for scenario_id, states in self.labs.items():
            for configs in states:
                for device, config in configs.items():
                    defined = set(re.findall(r"^policy-map (?:type \S+ (?:\S+ )?)?(\S+)$", config, re.MULTILINE))
                    for name in re.findall(r"^ service-policy (?:input|output) (\S+)$", config, re.MULTILINE):
                        self.assertIn(name, defined, f"{scenario_id} {device}")

    def test_wrong_gateway_placement_lab_moves_one_vlan(self):
        for scenario_id in ("arch_wrong_default_gateway_placement", "arch_wrong_default_gateway_placement_iosv"):
            starting, finished = (configs["DIST1"] for configs in self.labs[scenario_id])
            self.assertIn("\n standby 10 priority 90\n", starting)
            self.assertIn("\n standby 10 priority 110\n", finished)

    def test_restconf_runs_only_where_the_image_has_it(self):
        for scenario_id in ("auto_workflow_restconf_http_disabled", "auto_workflow_netconf_no_session"):
            topology = self.catalog["topologies"][self.catalog["scenarios"][scenario_id]["topology"]]
            self.assertEqual(topology["nodes"]["EDGE1"]["template"], "cat8000v")
            self.assertIn("\nrestconf\nnetconf-yang\n", self.labs[scenario_id][1]["EDGE1"])
        # The image turns the HTTPS server on by itself, so the fault has to turn it off.
        start = self.labs["auto_workflow_restconf_http_disabled"][0]["EDGE1"]
        self.assertIn("\nno ip http secure-server\n", start)
        start, finished = (states["EDGE1"] for states in self.labs["auto_workflow_netconf_no_session"])
        self.assertIn("\n deny tcp any any eq 830\n", start)
        self.assertIn("\n ip access-group MGMT-IN in\n", start)
        self.assertNotIn("MGMT-IN", finished)

    def test_first_router_sets_the_trust_boundary(self):
        """IOSvL2 accepts an input policy but does not change the marks of traffic that it only switches."""
        for suffix, port in (("", "Ethernet0/1"), ("_iosv", "Gi0/1")):
            finished = self.labs[f"qos_wan_policy_missing{suffix}"][1]
            self.assertNotIn("service-policy", finished["ACCESS1"])
            policies = re.findall(r"^interface (\S+)\n service-policy input (\S+)$", finished["DIST1"], re.MULTILINE)
            expected = [(f"{port}.10", "FROM-USERS"), (f"{port}.20", "FROM-PHONE"), (f"{port}.30", "FROM-VIDEO")]
            self.assertEqual(policies, expected)
            user = self.labs[f"qos_access_port_trust_boundary_wrong{suffix}"][0]["DIST1"]
            self.assertNotIn("input FROM-USERS", user)
            phone = self.labs[f"qos_phone_port_not_trusting_cos{suffix}"][0]["DIST1"]
            self.assertNotIn("input FROM-PHONE", phone)

    def test_cef_is_on_for_iol3_only_and_off_in_the_vti_lab(self):
        for scenario_id, scenario in self.catalog["scenarios"].items():
            nodes = self.catalog["topologies"][scenario["topology"]]["nodes"]
            for configs in self.labs[scenario_id]:
                for device, config in configs.items():
                    wanted = nodes[device]["template"] == "iol3" and scenario_id != "senk_site2site_ipsec_ikev2_vti"
                    self.assertEqual("\nip cef\n" in config, wanted, f"{scenario_id} {device}")

    def test_cef_is_on_before_the_interfaces(self):
        config = self.labs["virt_vrf_interface_wrong"][0]["VRF_RTR"]
        self.assertLess(config.index("\nip cef\n"), config.index("\ninterface "))

    def test_domain_name_is_missing_only_where_that_is_the_fault(self):
        for scenario_id, (starting, finished) in self.labs.items():
            for device, config in starting.items():
                if "\nservice timestamps log" not in config:
                    continue
                missing = scenario_id.startswith("ccna_svc_ssh_domain_name_missing") and device == "EDGE"
                self.assertEqual("ip domain name" in config, not missing, f"{scenario_id} {device}")
                self.assertIn("ip domain name", finished[device])

    def test_local_user_is_missing_only_where_that_is_the_fault(self):
        for scenario_id, (starting, finished) in self.labs.items():
            for device, config in starting.items():
                if "\nservice timestamps log" not in config:
                    continue
                missing = "local_user_missing" in scenario_id or "missing_local_user" in scenario_id
                missing = missing and device in {"EDGE", "AUTO_R1"}
                self.assertEqual("\nusername admin " in config, not missing, f"{scenario_id} {device}")
                self.assertIn("\nenable secret admin\n", config, f"{scenario_id} {device}")
                self.assertIn("\nusername admin privilege 15 secret admin\n", finished[device])

    def test_a_missing_overload_uses_a_pool(self):
        """IOS adds overload by itself to a NAT rule that names an interface."""
        pat_labs = set()
        for scenario_id, (starting, finished) in self.labs.items():
            for device, config in starting.items():
                rules = re.findall(r"^ip nat inside source list .*$", config, re.MULTILINE)
                for rule in rules:
                    if not rule.endswith(" overload"):
                        self.assertIn(" pool ", rule, f"{scenario_id} {device}")
                        self.assertIn(rule + " overload", finished[device], f"{scenario_id} {device}")
                        self.assertGreaterEqual(config.count("\n ip nat inside\n"), 2, f"{scenario_id} {device}")
                        pat_labs.add(scenario_id.removesuffix("_iosv"))
        self.assertEqual(pat_labs, {"svc_pat_missing_overload", "ccna_svc_pat_overload_missing"})

    def test_asav_reaches_the_networks_behind_its_neighbors(self):
        for scenario_id in ("sec_asav_nat_missing", "sec_asav_acl_blocks_icmp", "sec_asav_default_route_wrong"):
            starting, finished = self.labs[scenario_id]
            self.assertNotRegex(starting["OUTSIDE_R"], r"ip route 10\.10\.1[01]\.")
            for config in (starting["ASAV1"], finished["ASAV1"]):
                self.assertIn("\nroute inside 10.10.11.0 255.255.255.0 10.10.10.254\n", config)
                self.assertIn("\nroute dmz 10.10.21.0 255.255.255.0 10.10.20.254\n", config)
            self.assertIn(" subnet 10.10.10.0 255.255.254.0\n nat (inside,outside)", finished["ASAV1"])

    def test_no_device_has_overlapping_addresses(self):
        for topology_id, topology in self.catalog["topologies"].items():
            for name, node in topology["nodes"].items():
                networks = []
                for interface in node.get("vars", {}).get("interfaces", []):
                    if "/" not in str(interface.get("ip", "")):
                        continue
                    vrf = [line for line in interface.get("lines", []) if "vrf forwarding" in line]
                    network = ipaddress.ip_interface(interface["ip"]).network
                    for other_vrf, other in networks:
                        self.assertFalse(
                            vrf == other_vrf and network.overlaps(other), f"{topology_id} {name} {network}"
                        )
                    networks.append((vrf, network))

    def test_asav_access_lists_use_real_addresses(self):
        for scenario_id, (starting, finished) in self.labs.items():
            published = re.findall(r"static (203\.\S+)", finished.get("ASAV1", ""))
            for address in published:
                rule = rf"access-list OUTSIDE_IN .*host {re.escape(address)}\b"
                self.assertNotRegex(finished["ASAV1"], rule, scenario_id)
                if not scenario_id.startswith("sec_asa_acl_real_vs_mapped_ip"):
                    self.assertNotRegex(starting["ASAV1"], rule, scenario_id)

    def test_nat_order_lab_lets_the_web_server_connect_out(self):
        for scenario_id in ("sec_asa_nat_order_shadowed", "sec_asa_nat_order_shadowed_iosv"):
            starting, finished = (configs["ASAV1"] for configs in self.labs[scenario_id])
            for config in (starting, finished):
                permit = config.index("access-list DMZ_IN extended permit tcp host 10.150.30.100 any eq https\n")
                self.assertLess(permit, config.index("access-list DMZ_IN extended deny ip any any log\n"))
            manual_rule = "\nnat (dmz,outside) source dynamic INSIDE_NET interface\n"
            self.assertIn(manual_rule, starting)
            self.assertNotIn(manual_rule, finished)

    def test_manual_nat_rules_are_outside_objects(self):
        for scenario_id, lab in self.labs.items():
            for configs in lab:
                self.assertNotRegex(configs.get("ASAV1", ""), r"(?m)^ nat .* destination ", scenario_id)

    def test_lacp_ports_connect_to_another_switch(self):
        for scenario_id, scenario in self.catalog["scenarios"].items():
            topology = self.catalog["topologies"][scenario["topology"]]
            for device, config in self.labs[scenario_id][1].items():
                if "\n channel-group " not in config:
                    continue
                members = re.findall(r"^interface \D+\d+/(\d)\n(?: .*\n)*? channel-group", config, re.MULTILINE)
                self.assertTrue(members, f"{scenario_id} {device}")
                for port in map(int, members):
                    peers = [
                        link[other]
                        for link in topology["links"]
                        for side, other in ("ab", "ba")
                        if link[side] == device and link[f"{side}_adapter"] == port
                    ]
                    self.assertEqual(len(peers), 1, f"{scenario_id} {device}")
                    self.assertIn("\n channel-group ", self.labs[scenario_id][1][peers[0]], f"{scenario_id} {device}")

    def test_bpdu_guard_lab_guards_a_port_to_another_switch(self):
        for scenario_id in ("ccna_na_bpduguard_errdisable_easy", "ccna_na_bpduguard_errdisable_easy_iosv"):
            topology = self.catalog["topologies"][self.catalog["scenarios"][scenario_id]["topology"]]
            starting, finished = self.labs[scenario_id]
            interfaces = [part for part in starting["SW1"].split("\ninterface ") if "bpduguard enable" in part]
            self.assertEqual(len(interfaces), 1)
            self.assertIn("description DESK_SW", interfaces[0])
            self.assertEqual(topology["nodes"]["DESK_SW"]["role"], "switch")
            self.assertNotIn("bpduguard", finished["SW1"])

    def test_missing_subinterface_is_not_configured_at_all(self):
        for suffix in ("", "_iosv"):
            starting, finished = self.labs[f"ccna_na_intervlan_subinterface_missing{suffix}"]
            self.assertNotIn("0/0.99", starting["R1"])
            self.assertIn("0/0.99", finished["R1"])

    def test_a_port_that_is_shut_down_stays_down(self):
        for scenario_id, lab in self.labs.items():
            for configs in lab:
                for device, config in configs.items():
                    for interface in re.findall(r"^interface .*?^!", config, re.MULTILINE | re.DOTALL):
                        commands = [line.strip() for line in interface.splitlines()]
                        both = {"shutdown", "no shutdown"}.issubset(commands)
                        self.assertFalse(both, f"{scenario_id} {device} {commands[0]}")

    def test_the_port_is_off_only_at_the_start_of_the_interface_lab(self):
        for scenario_id in ("ccna_nf_interface_shutdown", "ccna_nf_interface_shutdown_iosv"):
            starting, finished = self.labs[scenario_id]
            self.assertIn("\n shutdown\n", starting["R1"])
            self.assertNotIn("\n shutdown\n", finished["R1"])

    def test_the_isp_can_reach_the_static_nat_address(self):
        for scenario_id in ("svc_static_nat_wrong_inside_local", "svc_static_nat_wrong_inside_local_iosv"):
            starting, finished = self.labs[scenario_id]
            for configs in (starting, finished):
                self.assertIn("\nip route 203.0.113.50 255.255.255.255 203.0.113.2\n", configs["ISP"])
            mapping = "ip nat inside source static 10.50.50.101 203.0.113.50"
            self.assertNotIn(mapping, starting["EDGE"])
            self.assertIn(mapping, finished["EDGE"])

    def test_isps_do_not_route_to_private_networks(self):
        """Such a route lets the PCs connect without the tunnel or NAT, which hides the fault."""
        checked = 0
        for topology_id, topology in self.catalog["topologies"].items():
            if not re.match(r"gre_branch_wan|nat_edge|ccna_services_edge", topology_id):
                continue
            for name, node in topology["nodes"].items():
                if name.startswith("ISP"):
                    checked += 1
                    for route in node["vars"].get("static_routes", []):
                        self.assertNotRegex(route, r"^(10|192\.168)\.", f"{topology_id} {name}")
        self.assertEqual(checked, 8)

    def test_vrfs_are_complete_before_anything_uses_them(self):
        for scenario_id, lab in self.labs.items():
            if not scenario_id.startswith("virt_vrf_"):
                continue
            for config in (configs["VRF_RTR"] for configs in lab):
                self.assertLess(config.rindex("\nip vrf "), config.index("\ninterface "), scenario_id)
                self.assertNotRegex(config, r"\n ip address .*\n(?: .*\n)* ip vrf forwarding ", scenario_id)
                self.assertNotRegex(config, r"\nip route vrf ", scenario_id)

    def test_no_vrf_gets_a_route_distinguisher_twice(self):
        """Each VRF gets one route distinguisher, and the solution gives SERVERS its own with its address family."""
        for scenario_id, lab in self.labs.items():
            for configs in lab:
                for device, config in configs.items():
                    values = re.findall(r"^ rd (\S+)$", config, re.MULTILINE)
                    self.assertEqual(len(values), len(set(values)), f"{scenario_id} {device}")
        for scenario_id in ("virt_vrf_rd_duplicate", "virt_vrf_rd_duplicate_iosv"):
            starting, finished = (configs["VRF_RTR"] for configs in self.labs[scenario_id])
            self.assertIn("\nip vrf SERVERS\n route-target ", starting)
            self.assertNotIn("address-family ipv4 vrf SERVERS", starting)
            self.assertIn("\nip vrf SERVERS\n rd 65000:20\n", finished)
            self.assertIn("address-family ipv4 vrf SERVERS", finished)

    def test_policies_are_attached_after_they_are_defined(self):
        definitions = {
            r"^ service-policy (?:input|output) (\S+)": "policy-map {}",
            r"^ ip flow monitor (\S+)": "flow monitor {}",
        }
        checked = 0
        for scenario_id, lab in self.labs.items():
            for configs in lab:
                for device, config in configs.items():
                    for pattern, definition in definitions.items():
                        for match in re.finditer(pattern, config, re.MULTILINE):
                            defined = config.find("\n" + definition.format(match[1]) + "\n")
                            if defined >= 0:
                                self.assertLess(defined, match.start(), f"{scenario_id} {device}")
                                checked += 1
        self.assertGreater(checked, 0)

    def test_isp_routers_pass_on_usable_next_hops(self):
        for scenario_id, lab in self.labs.items():
            if self.catalog["scenarios"][scenario_id]["topology"].startswith("enterprise_wan_isp"):
                for state, configs in zip(("starting", "finished"), lab):
                    broken = scenario_id.startswith("bgp_next_hop_unreachable") and state == "starting"
                    self.assertIn("\n neighbor 198.51.100.2 next-hop-self\n", configs["ISP1"], scenario_id)
                    self.assertEqual("next-hop-self" not in configs["ISP2"], broken, scenario_id)

    def test_branch_networks_enter_ospf_only_by_redistribution(self):
        for scenario_id, lab in self.labs.items():
            if not self.catalog["scenarios"][scenario_id]["topology"].startswith("advanced_routing_lab"):
                continue
            finished = lab[1]
            covered = re.findall(r"^ network (\S+) (\S+) area", finished["R4_BRANCH"], re.MULTILINE)
            self.assertEqual([address for address, _ in covered], ["10.140.34.0", "10.140.4.4"], scenario_id)
            self.assertNotRegex(finished["R1_CORE"], r"ip route 10\.140\.200\.0 \S+ \S+\n", scenario_id)
            self.assertIn("redistribute ospf 10 match internal external", finished["R2_EDGE"], scenario_id)

    def test_server_access_list_is_applied_where_users_enter(self):
        for name in ("sec_acl_sequence_shadowing", "sec_acl_wrong_direction_deep"):
            for scenario_id in (name, f"{name}_iosv"):
                config = self.labs[scenario_id][1]["CORE1"]
                applied = re.findall(
                    r"^ ip address (\S+) .*\n ip access-group USER_TO_SERVER in$", config, re.MULTILINE
                )
                self.assertEqual(applied, ["10.80.10.1"], scenario_id)

    def test_dhcp_hosts_ask_for_their_address(self):
        configs = self.labs["ccna_sec_dhcp_snooping_trust_easy"][0]
        self.assertIn("\nip dhcp pool USERS\n", configs["R1"])
        for host in ("PC1", "PC2"):
            self.assertIn("udhcpc -i eth0", configs[host])
            self.assertNotIn("ip addr add", configs[host])

    def test_switch_global_commands_leave_interface_mode(self):
        for scenario_id, states in self.labs.items():
            nodes = self.catalog["topologies"][self.catalog["scenarios"][scenario_id]["topology"]]["nodes"]
            for configs in states:
                for device, config in configs.items():
                    if nodes[device].get("config_template") != "ios_l2_switch_campus.j2":
                        continue
                    for match in re.finditer(r"^ip dhcp snooping$", config, re.MULTILINE):
                        before = config[: match.start()]
                        self.assertGreater(
                            before.rfind("\nexit\n"), before.rfind("\ninterface "), f"{scenario_id} {device}"
                        )


if __name__ == "__main__":
    unittest.main()
