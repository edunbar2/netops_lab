# How to write a walkthrough

Readers are students and interns. Write the way you would explain it beside them: friendly, plain and short sentences.
The format of the file is described at the top of `netops_labs/catalog/walkthrough_file.py`.

## Where the facts come from

Commands and output come from a recording made with `tools/record_labs.py`. Don't invent output, and don't
change a command, an address, a device name or a number from the recording.

## Explain each thing once

A learner works through a track in order, so explain a command or an idea where the path first uses it.

- **First time:** what the command does, what each part of it means, how it works, and how to read its output.
- **Later:** don't explain the command again. Say why you are running it here and what this output shows.
- **A new part of a known command** (a new option, a new filter, a new column): explain only that part.
- A learner may start in the middle. A short pointer is fine, such as "`ping` is explained in
  “I can print, but no websites open”." Never repeat the explanation itself.
- A lesson earlier on the path also counts. Don't teach again what it taught.

Before you write, read the table below. After you write, add what your walkthrough explained for the first time.

## Each step

1. Why you are doing this, in a sentence or two.
2. The commands.
3. `How it works`, only if there is something new to explain.
4. `What you should see`: only the lines that matter, and what they tell you. See [Showing output](#showing-output).
5. `Why this matters`.
6. A wait mark, if the learner has to pause for the network to settle. See [Waiting for the network](#waiting-for-the-network).

Keep to the lab's task. Don't add side trips or extra commands to explore.

In a build lab, the configuration that a step asks for goes under `### Commands to enter`, so that the learner
can try first. See the [authoring guide](LLM_AUTHORING_GUIDE.md#writing-a-walkthrough).

In such a step, the commands above `### Commands to enter` check the result. The walkthrough replay types the
configuration first and those commands after it.

## Showing output

Don't paste the whole output of a command. The learner runs it to see the rest. Show the part they should
look for: the line that proves the fault or the fix, with just enough around it to find it, such as the
section heading or the object's name.

- Put `...` on its own line where you leave lines out.
- Keep each line you show exactly as the recording has it.
- Start the first example with a line the command really prints. A full track run looks for it on the console.
- If the proof is that a line is missing, show what is there instead and say which line is not.

## Waiting for the network

When a step asks the learner to wait before checking, put a wait mark in the step. The walkthrough replay
reads it and sleeps there, so a recording shows the same pause the learner takes.

The mark is `<!-- wait 30 -->`.

Put it on its own line inside a plain fenced command block that has at least one command. It may sit under
`### Commands to enter` as well. Use exactly the spaces shown, with no indentation and nothing after it.
Put it straight after the command the learner runs before pausing, and the replay sleeps there before it
types the next step's commands.

In a block for one device it can go before, between or after the commands. In a block for several devices
(`On DIST1, DIST2:`) it can go only before the first command or after the last one, because the replay
waits once for the whole group.

The number is the seconds to wait: a whole number from 1 to 120, with no leading zero.

The site does not show the mark to the learner, so the prose still has to say the wait: "Wait about 30
seconds before you check." In a recording the pause is a line of its own, `[wait 30 seconds]`.

Use a wait only where the walkthrough asks the learner to wait for the network to settle or change state:
neighbours to form, a group to preempt, an interface to come up, spanning tree to converge, a route to come
back. Do not add one for a command that takes its own time, such as a `ping` with no replies. Do not use
the mark instead of saying the wait in the prose.

Here is the end of the commands in "Configure DIST2" of `ccna_fhrp_hsrp_gateway_redundancy`:

```
standby 20 preempt
end
<!-- wait 30 -->
```

A mark that is malformed or longer than 120 seconds is refused when the walkthrough is read, with an error
that names the step.

## Answering a question the device asks

When a command stops at a question, such as `? [no]:`, make the answer the very next command for that
device: `y`, `yes`, `n` or `no`. The replay then types the command without a line feed, so the question
stays open for the answer. Without an answer line, a `[confirm]` or `[no]:` prompt takes its default.

## A command that is meant to be refused

Some labs show that a device refuses a command, such as `show vpc brief` while the vPC feature is off.
Put `<!-- refused -->` on its own line right above that command, inside its command block. The replay
goes on when the device refuses the command and stops when the device accepts it. The site does not show
the mark, so the prose still has to say that the command is refused. Mark only the command, each time it
is meant to fail.

## Checking what a command printed

The replay only stops for a refused command or a console that does not answer. When a step proves
something that a later step changes again, such as a rollback, nothing else checks it. Put
`<!-- shows PATTERN -->` on its own line right above the command that proves it:

```
<!-- shows ^Gi0/1 .* 1 +B?DR -->
show ip ospf interface brief
```

PATTERN is a regular expression, as `shows` is in `checks.json`. The replay stops when no line of the
output matches it. The site does not show the mark.

Inside a step, any other line that starts with `<!` is an error, so that a misspelled mark is not missed.

## What has been explained, in path order

The order of labs is in `catalogs/tracks/ccna-foundations.json`. Where a walkthrough isn't written yet, the
row says what that lab is to explain.

| Lab | Explains for the first time |
| --- | --- |
| `ccna_nf_wrong_default_gateway` | `ping` and `-c`; reading ping replies and loss; `ip addr show`; `ip route` and the default route; `show` commands; `show ip interface brief`; the `#` prompt |
| `ccna_nf_wrong_subnet_mask` | what a subnet mask does; `ip addr del` and `add`; `ip route add default via`; `show ip interface` |
| `ccna_ipv6_address_wrong_prefix` | `ip -6 addr show` and `ip -6 route`; `show ipv6 interface brief`; keeping `ipv6 ospf` on a port when its address changes |
| `ccna_nf_interface_shutdown` | `traceroute`; `show interfaces` for one interface; up, down and administratively down; `show ip route`; `ping` from a router; configuration levels and their prompts; `interface`; `no` in front of a command; `end`; running and saved settings |
| `ccna_nf_mac_table_learning` | MAC addresses and how a switch learns them; `show mac address-table dynamic`; VLANs, briefly; `show vlan brief`; `show running-config interface`; `switchport access vlan` |
| `ccna_nf_ipv6_wrong_prefix` | `ping ipv6`; `show ipv6 interface brief`; `show ipv6 neighbors`; `ipv6 address`, and removing the wrong one first |
| `ccna_nf_speed_duplex_mismatch` | speed, duplex and negotiation; `show interfaces status`; `no speed`, `no duplex`, `negotiation auto` |
| `ccna_wifi_wpa2_psk_mismatch` | `cat`; WLAN, WPA2-PSK and AES |
| `ccna_na_cdp_neighbor_discovery` | what CDP is; `show cdp neighbors` and its columns; `detail`; `show cdp`; `cdp run`; checking network documentation with CDP; `\|` and `include` |
| `ccna_na_lldp_neighbor_discovery` | LLDP against CDP; `show lldp neighbors`; `lldp run` |
| `ccna_na_portfast_missing` | spanning tree, briefly; the port states `BLK`, `LRN` and `FWD`; `shutdown` and `no shutdown`; PortFast and the `Edge` type |
| `ccna_na_lacp_basic_mismatch` | EtherChannel and port-channels; LACP; `show etherchannel summary` and its flags; `channel-group` modes; `interface range` |
| `ccna_na_intervlan_subinterface_missing` | trunks and 802.1Q tags; `show interfaces trunk`; router subinterfaces; `encapsulation dot1Q` |
| `ccna_na_bpduguard_errdisable_easy` | `err-disabled`; `show interfaces status err-disabled`; BPDUs and BPDU Guard |
| `ccna_na_native_vlan_easy` | the native VLAN; `no switchport trunk native vlan` |
| `ccna_na_trunk_mode_missing` | access mode and trunk mode; `switchport trunk encapsulation`, `mode` and `allowed vlan` |
| `ccna_na_voice_vlan_missing` | `show interfaces ... switchport`; voice VLANs; `switchport voice vlan` |
| `ccna_ip_static_route_missing` | `ip route`; the `S` line and `[1/0]`; `!H` in `traceroute` |
| `ccna_ip_default_route_missing` | “Gateway of last resort”; a default route on a router and `S*` |
| `ccna_ip_ipv6_static_route_missing` | `show ipv6 route` (`LC`, `/128`, `FF00::/8`); `ipv6 route`; `ping ipv6 ... source` |
| `ccna_ip_ospf_network_missing` | OSPF, briefly; `show ip ospf neighbor`; `show ip protocols`; `\| section`; `show ip ospf interface brief`; `router ospf` and `network` with wildcard and area; `show ip route ospf` |
| `ccna_ip_ospf_passive_wrong_link` | passive interfaces; `show ip ospf interface`; `no passive-interface` |
| `ccna_ip_static_route_wrong_next_hop` | a next hop the router can't reach; `show ip route static`; removing a route with `no ip route` |
| `ccna_ip_floating_static_ad_wrong` | administrative distance; floating static routes; `show ip route <network>` |
| `ccna_ip_ospf_router_id_duplicate` | the OSPF router ID; `router-id` |
| `ccna_svc_dhcp_excluded_missing` | DHCP; excluded addresses; `show ip dhcp binding`; `clear ip dhcp binding *`; `udhcpc` |
| `ccna_svc_ssh_transport_missing` | VTY lines; `show ip ssh`; `line vty 0 4`; `transport input ssh` |
| `ccna_svc_syslog_wrong_host` | syslog; `show logging`; `logging host`; `nc`, `timeout` and `&` |
| `ccna_svc_dhcp_pool_wrong_gateway` | DHCP pools and `default-router` |
| `ccna_svc_nat_acl_wrong_source` | NAT, briefly; access lists for NAT; wildcard masks; `show access-lists`; `ip access-list standard` |
| `ccna_svc_nat_inside_outside_swapped` | NAT, briefly; `ip nat inside` and `outside`; `show ip nat statistics` and `translations`; `exit` |
| `ccna_svc_pat_overload_missing` | NAT pools; `overload` (PAT); `clear ip nat translation *` |
| `ccna_svc_snmp_community_mismatch` | what SNMP is for; community strings; `show snmp community` |
| `ccna_svc_ssh_domain_name_missing` | `ip domain name`; `crypto key generate rsa`; `show crypto key mypubkey rsa` |
| `ccna_svc_syslog_severity_too_high` | severity levels and facilities; `logging trap` |
| `ccna_sec_enable_secret_missing` | privilege levels; `show privilege`; `enable secret` and hashing |
| `ccna_sec_local_user_missing` | local users; `username ... privilege 15 secret`; `login local` |
| `ccna_sec_vty_telnet_enabled` | why Telnet is unsafe and SSH is not |
| `ccna_sec_unused_ports_not_shutdown` | why unused ports are a risk |
| `ccna_sec_extended_acl_wrong_direction_easy` | extended access lists; `in` and `out`; `show ip interface`; `ip access-group`; `nc -vz -w 3` |
| `ccna_sec_standard_acl_wrong_source` | standard access lists and the unwritten deny |
| `ccna_sec_dhcp_snooping_trust_easy` | DHCP snooping, trusted ports and the binding table |
| `ccna_sec_port_security_shutdown_easy` | port security; `show port-security` |
| `ccna_sec_dai_without_snooping` | ARP; Dynamic ARP Inspection; `ip arp inspection trust` |
| `ccna_auto_iac_config_drift` | desired and observed state; configuration drift |
| `ccna_auto_ansible_inventory_basic` | Ansible inventories; `sh`; `sed -i` |
| `ccna_auto_ai_ml_ops_interpretation` | anomaly detection against fixed rules |
| `l2_access_vlan_wrong` | losing the first ping replies while devices learn each other’s hardware addresses |
| `svc_edge_default_route_wrong` | `^` at the start of an `\| include` filter; `% Network not in table` from `show ip route 0.0.0.0`; `show ip cef <address>` |
| `bgp_wrong_remote_as` | `show ip bgp summary` and its columns (`local AS number`, `State/PfxRcd`); `router bgp` and `neighbor ... remote-as`; `%BGP-3-NOTIFICATION` (`peer in wrong AS`) and ignoring `%BGP-4-MSGDUMP`; `show ip route bgp` (`B`, `[20/0]`) |
| `l2_allowed_vlan_missing` | keeping existing VLANs when replacing `switchport trunk allowed vlan`; reading `none` in the spanning tree forwarding table on a standby port-channel |
| `l2_native_vlan_mismatch` | `Trunking Native Mode VLAN` (`(NATIVE)` and `(Inactive)`); `switchport trunk native vlan <vlan>` |
| `l2_etherchannel_lacp_mismatch` | `SD`, `SU` and `(s)` in `show etherchannel summary`; removing a static channel group with `no channel-group` before switching to `mode active` |
| `l2_stp_root_wrong` | `show spanning-tree vlan <vlan>`; `Root ID` against `Bridge ID` and `sys-id-ext`; `no spanning-tree vlan <vlan> priority` |
| `fhrp_hsrp_no_preempt` | `show standby brief` and its columns (including `P`); `standby <group> preempt` |
| `l3_ospf_passive_interface` | `passive-interface default` |
| `l3_ospf_area_mismatch` | `%OSPF-4-ERRRCV` (`mismatched area ID`); `ip ospf <process> area <area>` on an interface |
| `bgp_missing_network_statement` | `show ip bgp` (key columns, `*`, `>`, `i`, `Path`); `show ip bgp summary` (`State/PfxRcd`); BGP `network ... mask` |
| `svc_nat_inside_outside_reversed` | `CEF Translated packets` in `show ip nat statistics` |
| `svc_static_nat_wrong_inside_local` | `ip nat inside source static` and the `---` static row in `show ip nat translations` |
| `virt_gre_tunnel_destination_wrong` | `tunnel source` and `tunnel destination` on a tunnel interface; why GRE can show `up`/`up` while broken; `FULL/  -` on a point-to-point link |
| `svc_hsrp_track_wrong_interface` | HSRP, briefly; `show standby brief` and its columns; `show track 10`; `show interfaces description`; `track ... interface ... line-protocol` and `no track` |
| `svc_hsrp_decrement_too_low` | `show standby <interface>`; track decrement values and priority math; `standby ... track ... decrement` |
| `l3_dual_stack_ipv4_works_ipv6_fails` | `show ipv6 route ospf`; `show ipv6 route <prefix>`; `ipv6 enable` vs a global `ipv6 address`; `% No valid route for destination` in `ping ipv6` |
| `l3_ipv6_unicast_routing_missing` | `ipv6 unicast-routing`; `show ipv6 ospf neighbor`; `ipv6 router ospf` and `ipv6 ospf ... area`; IOS keeping no OSPFv3 settings while IPv6 routing is off; `ping` recognizing an IPv6 address without `ipv6` |
| `l3_ospfv3_missing_interface_enable` | the `Interface ID` column in `show ipv6 ospf neighbor`; enabling OSPFv3 per interface |
| `l3_ospfv3_area_mismatch` | `%OSPFv3-4-AREA_MISMATCH` and reading mismatched area IDs; changing an interface’s OSPFv3 area |
| `l3_ospf_cost_suboptimal` | OSPF interface cost and route metric; `Cost` in `show ip ospf interface brief` and `show ip ospf interface`; `no ip ospf cost` |
| `na_syslog_wrong_host` | `Logging Source-Interface` and the per-host counter resetting when `logging host` changes; `ip addr` |
| `na_syslog_trap_level_wrong` | `link down` vs `link up` under `Logging to` in `show logging`; `emergencies` (level `0`) blocking operational logs |
| `virt_gre_recursive_routing` | GRE tunnels and `show interfaces Tunnel0`; recursive routing and `%TUN-5-RECURDOWN`; `% Subnet not in table` from `show ip route <address>` when only a default route covers it |
| `mcast_multicast_routing_disabled` | `show ip pim neighbor` (columns, `v2`, `DR`); `show ip mroute <group>` (`(*,G)`, `RP`, `S`/`J`/`C`/`L`, `Incoming interface`, `RPF nbr`, `Outgoing interface list`, `Forward/Sparse`); `ip multicast-routing` (and PIM neighbors still showing while it is off); waiting about 70 seconds for PIM’s periodic join |
| `mcast_pim_missing_on_transit` | `ip pim sparse-mode` on a transit link; `%PIM-5-NBRCHG` and `%PIM-5-DRCHG` |
| `mcast_receiver_lan_missing_pim` | `show ip igmp groups` (columns, `never` while PIM is off, `224.0.1.40`); `P` (Pruned) and `Outgoing interface list: Null` in `show ip mroute`; `ip pim sparse-mode` on a receiver LAN |
| `mcast_igmp_join_wrong_group` | `ip igmp join-group <group>` and removing a wrong join with `no ip igmp join-group` |
| `mcast_wrong_rp_address` | `show ip pim rp mapping` (`Static`, `(?)`); `ip pim rp-address <ip>` and replacing a wrong static RP; `Tunnel0` coming up for PIM registers |
| `mcast_remote_receiver_lan_missing_join` | comparing a working receiver router against one missing `ip igmp join-group` (no new commands) |
| `mcast_source_lan_missing_pim` | `show ip pim interface` (columns, `v2/S`, `Nbr Count` `0` on a host-facing LAN); `ip pim sparse-mode` on a source LAN |
| `mcast_multicast_boundary_blocks_group` | `ip multicast boundary <acl>`; `Incoming interface: Null` on the RP itself; `no ip multicast boundary` and `no ip access-list standard` |
| `fhrp_hsrp_wrong_virtual_ip` | recognizing split HSRP groups (both switches `Active`, `Standby` shown as `unknown`); replacing a virtual IP with `no standby <group> ip` and `standby <group> ip` |
| `qos_priority_queue_missing` | `show policy-map <name>`; `class-map` (`match-any`, `match dscp`) in `show running-config \| section class-map`; `policy-map`, `class`, `no bandwidth percent`, and `priority percent` |
| `na_snmp_community_wrong` | an ACL number attached to `snmp-server community ... RO <acl>` (`access-list: 70` in `show snmp community`); getting the expected community string from the ticket or hints rather than device output |
| `na_snmp_acl_blocks_collector` | removing and adding a subnet entry in a numbered standard ACL with `no access-list <num> permit` and `access-list <num> permit` |
| `na_span_wrong_source_interface` | `show monitor session all` (`Local Session`, `Remote Source Session`, `Source Ports`, `Destination Ports`, `Encapsulation: Native`); `cat /sys/class/net/eth0/statistics/rx_bytes`; extended router `ping <ip> size <bytes> repeat <count>`; `no monitor session <id> source interface` and `monitor session <id> source interface` |
| `na_rspan_vlan_not_remote_span` | `show vlan remote-span`; `Remote Destination Session` and `Source RSPAN VLAN` in `show monitor session all`; marking a VLAN with `vlan <id>` and `remote-span` |
| `na_netflow_missing_interface_monitor` | `show flow interface` (empty output when unapplied); `show flow monitor <name> cache` (summary counts, timeouts, and table columns); `ip flow monitor <name> input` |
| `na_netflow_exporter_wrong_destination` | `show flow exporter` (destination, source, UDP port `2055`); `flow exporter <name>`, `no destination`, and `destination` |
| `na_ipsla_wrong_target` | `show track <num>` for IP SLA reachability (`Latest operation return code`, `Latest RTT`, `Tracked by: Static IP Routing 0`); `show ip sla configuration <num>`; `ping <ip> source <interface>`; replacing and scheduling an IP SLA entry (`no ip sla`, `ip sla`, `icmp-echo ... source-interface`, `frequency`, `ip sla schedule ... life forever start-time now`) |
| `na_ipsla_track_wrong_object` | `show running-config \| include track`; empty output from `show track <num>` when the object does not exist; missing `Tracked by:` until a route references the track; replacing `ip route ... track` |
| `svc_port_security_violation_shutdown` | `switchport port-security violation` omitted from `show running-config interface` at the default `shutdown`; changing the mode with `switchport port-security violation restrict` |
| `svc_port_security_maximum_too_low` | `switchport port-security maximum` omitted from `show running-config interface` at the default `1`; `no switchport port-security maximum` and `switchport port-security maximum <count>`; `MaxSecureAddr` vs `CurrentAddr` when a dual-VLAN phone port blocks the second VLAN without raising `SecurityViolation` |
| `svc_errdisable_recovery_missing` | `show errdisable recovery` (`ErrDisable Reason`, `Timer Status`, `Timer interval: 300 seconds`, `Interfaces that will be enabled at the next timeout:`); `errdisable recovery cause psecure-violation` and `errdisable recovery cause bpduguard`; empty output from `show running-config \| include errdisable` at default settings |
| `svc_bpduguard_missing_on_access` | `portfast edge` and `portfast edge trunk` wording in IOSvL2 output; `Bpdu guard is enabled` in `show spanning-tree interface <port> detail`; turning BPDU Guard on with `spanning-tree bpduguard enable` |
| `sec_acl_wrong_direction` | built-in access lists (`implicit_deny`, `implicit_permit`, `meraki-fqdn-dns`, `implicit_deny_v6`, `implicit_permit_v6`) in `show access-lists`; deleting a named extended access list with `no ip access-list extended <name>` |
| `sec_vty_transport_telnet_enabled` | testing SSH (`22`) and Telnet (`23`) with `nc -vz -w 3` (empty output after timeout when Telnet is blocked); `access-class`, `authorization exec`, and `login authentication` on `line vty 0 4` |
| `na_syslog_wrong_source_interface` | `logging source-interface` and `no logging source-interface`; setting `Loopback0` (`Lo0`) for a stable syslog sender address; leaving `no logging btrace` and `logging synchronous` alone |
| `sec_asav_nat_missing` | reaching an ASAv command line over `telnet` from a neighboring router; `packet-tracer input inside icmp` (reading phases, `Subtype: per-session` with empty `Config:`/`Additional Information:`, and `Action: allow`); `show nat` (empty output when unconfigured); `show running-config object` (normal subnet mask); `object network` and `nat (inside,outside) dynamic interface` (Object NAT / Auto NAT); `show xlate` (`ICMP PAT`, flags `r` and `i`, 30-second ICMP timeout) |
| `auto_json_inventory_invalid` | `python3 -m json.tool <file>` and reading its line/column error; `$` matching the end of a line in `sed` |
| `auto_python_parse_show_output_bug` | running a Python script with `python3 <script.py>`; Python list indexing from `0` vs negative indices (`-2`, `-1`); escaping `[` and `]` with `\` in `sed` |
| `auto_workflow_event_correlation_severity_case` | double quotes around a `sed` expression containing single quotes |
| `auto_restconf_disabled` | enabling `restconf` on IOS XE; `| head -1` to show only the HTTP status line printed by `restconf_get.py` |
| `auto_restconf_auth_missing_local_user` | applying a privilege-15 local user to RESTCONF authentication (no new commands) |
| `auto_rest_status_401_auth_failure` | reading a RESTCONF `401` JSON error (`error-tag: "access-denied"`, `error-type: "protocol"`); `ip http authentication local` and `ip http secure-server`; salted `secret 9` hashes |
| `auto_rest_status_404_wrong_endpoint` | reading a RESTCONF `404` JSON error (`"uri keypath not found"`, `error-tag: "invalid-value"`, `error-type: "application"`); using `#` as the `sed` delimiter when the pattern contains `/` |
| `auto_yang_interface_payload_interpret` | `<module>:<container>` prefix in a RESTCONF JSON payload (`Cisco-IOS-XE-native:interface`); numeric interface `name` values (`"1"`, `"2"`); finding an entry by `"description"` before reading a nested IP address (`ip` → `address` → `primary` → `address`) |
| `sec_asav_default_route_wrong` | reaching an ASAv command line over `telnet` from a neighboring router; ASA `show route` (normal subnet masks, interface names); `show interface ip brief`; `packet-tracer input inside icmp` (reading phases, `Action: allow` even with an unreachable next hop); `no route` and `route <nameif> <network> <mask> <next-hop>` |
| `sec_asa_icmp_inspection_missing` | `show service-policy` (`global_policy`, `inspection_default`, inspection counters); `show running-config policy-map`; ASA `show access-list` (`extended`, `any4`, `hitcnt`); `policy-map global_policy`, `class inspection_default`, and `inspect icmp` |
| `sec_asav_static_nat_wrong_object` | `show nat` (`Auto NAT Policies (Section 2)`, `translate_hits`, `untranslate_hits`); `show running-config object` (`host`, `subnet` with normal masks); `packet-tracer input outside tcp` (`UN-NAT`, `Untranslate`, `ACCESS-LIST` `Result: DROP`, `acl-drop`); replacing `host` inside `object network` |
| `sec_asa_nat_order_shadowed` | `show nat detail` (`Source - Origin`, `Translated`, `Destination` lines in `Manual NAT Policies (Section 1)` vs `Auto NAT Policies (Section 2)`); removing a manual NAT rule with `no nat (dmz,outside) source dynamic ...` |
| `l3_ospf_auth_mismatch` | `Cryptographic authentication enabled` and `Youngest key id` in `show ip ospf interface`; `ip ospf authentication message-digest` and `ip ospf message-digest-key <id> md5 <key>`; removing them with `no` on both ends |
| `l3_ospf_network_type_mismatch` | `Network Type` (`NON_BROADCAST` vs `BROADCAST`), `State WAITING` (`WAIT`), and `Timer intervals configured` (`Hello`, `Dead`, `Wait`) in `show ip ospf interface`; `no ip ospf network non-broadcast` |
| `l3_ospf_stub_area_mismatch` | `show ip ospf` (`It is an area border router`, `normal`/`stub`/`nssa`, `It is a stub area`, `Area ranges`); `area <area> stub` and `no area <area> stub`; `O IA` and `O E2` in `show ip route ospf` |
| `l3_ospf_summary_too_broad` | `area <area> range <network> <mask>` and `no area <area> range`; `is a summary, ..., Null0` discard route; `show ip ospf database summary` (`Summary Net Link States`, `Link State ID`, `Advertising Router`, `Network Mask`, `Metric`) |
| `igp_ospf_to_edge_passive` | equal-cost multipath (two next hops listed under one `O` route in `show ip route ospf`) |
| `l3_ospfv3_passive_interface` | `show ipv6 ospf interface brief` (`Intf ID` column); `show ipv6 protocols`; `passive-interface` and `no passive-interface` under `ipv6 router ospf` |
| `l3_ospfv3_router_id_duplicate` | `show ipv6 ospf`; distinguishing the two `router-id` lines from `show running-config \| include router-id` (first is IPv4 OSPF, second is OSPFv3); `%OSPFv3-6-NEW_RTRID` taking effect immediately |
| `l3_ospfv3_network_type_mismatch` | `show ipv6 ospf interface <interface>`; `ipv6 ospf network point-to-point` and `no ipv6 ospf network point-to-point`; why `POINT_TO_POINT` vs `BROADCAST` reaches `FULL` (`FULL/  -` vs `FULL/BDR`) yet routes go the long way |
| `adv_route_default_originate_missing` | `default-information originate` under `router ospf`; `O*E2  0.0.0.0/0 [110/1]` (candidate default, seed metric `1`) |
| `arch_qos_marking_at_wrong_layer` | `show policy-map interface <interface>` (empty output when unapplied, `Service-policy input`, `QoS Set`, `Packets marked`); `dscp default`; `(config-subif)#`; `service-policy input` and `no service-policy input`; `no policy-map` |
| `sec_acl_sequence_shadowing` | sequence numbers in `show running-config \| section ip access-list extended <name>` (kept unchanged when one rule is deleted); the `log` keyword and `%SEC-6-IPACCESSLOGP`; `nc -vv -w 5`; `Host is unreachable` vs `Connection refused`; `ip access-list extended <name>` (`config-ext-nacl`) and removing one rule with `no deny ...` |
| `sec_copp_blocks_bgp` | `show policy-map control-plane` (`Control Plane`, `Match: access-group name`, `police:` `cir`/`bc`, `conformed`/`exceeded` `actions: drop`); `permit` inside a class-map ACL selecting traffic rather than allowing it; `eq bgp` as source and destination port; `control-plane` (`config-cp`) and removing a CoPP chain in dependency order (`no service-policy input`, `no policy-map`, `no class-map match-any`, `no ip access-list extended`); `%BGP-5-ADJCHANGE` printing mid-command |
| `arch_single_point_of_failure_access` | `show spanning-tree` without `vlan <vlan>`; `Trunking VLANs Enabled`, `Trunking Encapsulation` and `Negotiation of Trunking` in `show interfaces <port> switchport`; `no spanning-tree portfast` and `no switchport access vlan <vlan>` when turning an access port into a trunk; uplink redundancy against single-switch failure |
| `sec_ios_vty_acl_too_broad` | `show ip access-lists <name>`; `access-class <name> in` on VTY lines (against `ip access-group`); `no permit any` inside named ACL mode |
| `sec_ios_missing_explicit_deny_log` | `show running-config \| include ip access-list\|deny`; `ip access-list extended <name>`; `deny ip any any log` (sequence number, hit count, logging, and CPU note) |
| `qos_phone_port_not_trusting_cos` | `show policy-map interface <interface>` (`Service-policy input`, `match-any`, `QoS Set`, `Packets marked`, `5 minute offered rate`); replacing an input policy with `no service-policy input` and `service-policy input` |
| `qos_access_port_trust_boundary_wrong` | empty output from `show policy-map interface <interface>` when no policy is attached |
| `qos_wan_policy_missing` | `service-policy output`; outbound queueing lines in `show policy-map interface` (`queue stats for all priority classes`, `queue limit`, `Priority`, `bandwidth`, `Fair-queue`, `flowdrops`, `af41 (34)`, `af31 (26)`) |
| `qos_voice_class_matches_wrong_dscp` | `show class-map <name>` (`match-any`, `id`, `Match dscp`); changing a class map with `class-map match-any`, `no match dscp`, and `match dscp` |
| `arch_wrong_default_gateway_placement` | `(default 100)` vs `(configured ...)` and `(MAC In Use)` vs `(MAC Not In Use)` in `show standby <interface>`; changing HSRP priority with `standby <group> priority <value>` |
| `sec_local_user_privilege_low` | Cisco IOS omitting `privilege 1` from a `username` line in `show running-config` because level `1` is the default |
| `l3_ospf_redistribution_missing_subnets` | `show ip route connected`; `static, includes subnets in redistribution` in `show ip protocols`; pointing an inactive static route at `Null0` (`is directly connected, Null0`); `O E2` in `show ip route ospf` |
| `adv_route_metric_type_wrong` | `O E1` and `type extern 1` (seed metric plus internal cost); `show ip ospf database external` (Type-5 LSAs, `Metric Type`, `Metric`, ignoring `0.0.0.0`); `show route-map <name>` (`Match clauses:`, `Set clauses:`); `no redistribute connected` and replacing with `redistribute connected subnets route-map <name>` (IOS omitting `subnets` in running config) |
| `adv_route_summary_mask_wrong` | `Area ranges are` in `show ip ospf`; `area <area> range <prefix> <mask>` and `no area <area> range`; automatic `is a summary, ..., Null0` discard route on an ABR |
| `adv_route_bgp_network_mask_wrong` | BGP `network` requiring an exact prefix and mask match in the RIB (contrasted with OSPF wildcard masks in `\| include network`); `Next Hop 0.0.0.0` and `Weight 32768` for locally originated routes; classful display omitting `/24` in `show ip bgp`; replacing with `no network ... mask ...` and `network ... mask ...` |
| `bgp_next_hop_unreachable` | `* i` without `>` in `show ip bgp` (valid iBGP route not chosen as best); `show ip bgp <prefix>`; administrative distance `200` (iBGP) vs `20` (eBGP) in `show ip route bgp`; `neighbor <ip> next-hop-self` |
| `bgp_redistribution_missing` | `redistribute ospf <process>` under `router bgp`; `Origin incomplete` matching `?` in `show ip bgp <prefix>`; `Paths: (2 available, best #1, table default)` when an eBGP path (`external, best`) joins an existing iBGP path |
| `l3_ipv6_acl_blocks_traffic` | `show ipv6 access-list` (named IPv6 ACL, prefix lengths, trailing `sequence`, `(N matches)`); `ipv6 traffic-filter <name> in` and `no ipv6 traffic-filter`; `no ipv6 access-list <name>` |
| `svc_pat_missing_overload` | using `overload` with a single-address pool for two LANs (no new commands; reuses NAT pools, `overload`, and `clear ip nat translation *` from `ccna_svc_pat_overload_missing`) |
| `virt_vrf_interface_wrong` | `show ip vrf interfaces` and its columns; `show ip route vrf <name>` (including `B ... is directly connected` for a locally leaked route); `ip vrf forwarding <name>` and its address-removal notice |
| `virt_vrf_route_leak_missing` | `show running-config \| section ip vrf` (including matching `ip vrf forwarding` lines); reading `rd`, `route-target export`, and `route-target import`; `ip vrf <name>` (`(config-vrf)#`) and `route-target import <rt>` |
| `auto_workflow_invalid_api_json` | `python3 -m json.tool <file>` (`-m` runs a module); reading a JSON trailing-comma line/column error; `$` end-of-line anchor in `sed -i 's/},$/}/'` |
| `auto_workflow_inventory_wrong_key` | `python3 <script>`; reading a Python `Traceback` and `KeyError` |
| `auto_workflow_filter_logic_wrong` | flipping `==` and `and` to `!=` and `or` to catch non-`up/up` interfaces; escaping `\[` and `\]` in a `sed` search pattern |
| `mcast_rpf_path_wrong` | `show ip rpf <source-ip>` and `failed, no route exists` |
| `sec_aaa_method_list_wrong` | `aaa new-model`, `aaa authentication login <list> none` vs `local`, `aaa authorization exec <list> local`, and `login authentication` / `authorization exec` under `line vty` |
| `sec_ios_urpf_strict_breaks_asymmetry` | strict uRPF (`ip verify unicast source reachable-via rx`), `verification drops` in `show ip interface`, and `allow-default` |
| `svc_dhcp_snooping_vlan_missing` | reading trusted-port rows (`Trusted`, `Allow option`, `Rate limit (pps)`) in `show ip dhcp snooping`; indented interface lines in `show running-config \| include`; replacing the VLAN list with `no ip dhcp snooping vlan` and `ip dhcp snooping vlan 10,20` |
| `svc_dhcp_snooping_untrusted_uplink` | checking the trusted-port table in `show ip dhcp snooping` against both redundant uplinks (no new commands) |
| `svc_dai_trust_missing_on_uplink` | `show ip arp inspection interfaces` (`Trust State`, `Rate (pps)`, `Burst Interval`); reading `%SW_DAI-4-DHCP_SNOOPING_DENY` on an untrusted uplink |
| `l3_pbr_wrong_next_hop` | `show ip policy`; `show route-map` (`Match clauses`, `Set clauses`, `Policy routing matches`); editing an existing sequence with `route-map <name> permit <seq>`, `no set ip next-hop`, and `set ip next-hop` |
| `virt_vrf_rd_duplicate` | `show ip vrf` (`Name`, `Default RD`, `Interfaces`, `<not set>`); `ip vrf <name>` and `rd <asn:num>`; indented `ip vrf forwarding` lines in `show running-config \| section ip vrf`; `address-family ipv4 vrf <name>`, `redistribute connected`, and `exit-address-family` under `router bgp` |
| `adv_route_bgp_redistribute_ospf_missing` | `redistribute ospf <process> match internal external 1 external 2` under `router bgp` (why the `match` keywords are needed for OSPF external routes); OSPF cost carried into BGP’s `Metric` column |
| `adv_route_floating_static_ad_wrong` | `type extern 2` and `forward metric` in `show ip route <network>`; `O E2` and `O*E2` in `show ip route` |
| `arch_wan_path_selection_suboptimal` | comparing `show ip ospf interface brief` across primary and backup routers with `traceroute` (no new commands; `no ip ospf cost` without the number) |
| `bgp_bestpath_local_pref_wrong` | `show ip bgp <prefix>` (path details, `localpref`, `internal` vs `external`, `best`); `distance 200` (iBGP) vs `20` (eBGP) in `show ip route <network>`; `show running-config \| section route-map`; `no neighbor ... route-map ... in` and `no route-map ... permit 10` |
| `mcast_rp_loopback_not_pim_enabled` | enabling `ip pim sparse-mode` on a loopback RP interface (and seeing `%PIM-5-DRCHG` on `Loopback0`; no new commands) |
| `adv_route_prefix_list_too_specific` | `show route-map <name>` (match/set clauses and `Policy routing matches` showing `0` during redistribution); `show ip prefix-list <name>` (entry count, `seq`, exact mask matching); `no ip prefix-list ... seq` and `ip prefix-list ... seq`; `O E2` in `show ip route ospf` |
| `svc_dhcp_relay_missing` | `;` to chain shell commands in sequence; `ip -4 addr show`; `ip helper-address <server-ip>` for DHCP relay |
| `sec_asav_security_level_wrong` | `nc -vv` (`Operation timed out` vs `Connection refused`); `packet-tracer` with `tcp` ports and `Implicit Rule` drops; `show nameif`; ASAv `show access-list` (singular, `any4`, `hitcnt`, name hash); `security-level <num>` |
| `sec_asav_acl_blocks_icmp` | `show running-config access-group`; replacing an ASAv ACL rule with `access-list ... extended permit` and `no access-list ... extended deny` |
| `sec_ios_acl_permit_any_shadow` | `show ip access-lists <name>`; `log` on a deny ACL entry; rebuilding a named extended ACL with `no ip access-list extended` and `ip access-list extended`; `eq 80` displaying as `eq www` |
| `sec_aaa_no_local_fallback` | `aaa new-model`, `aaa authentication login default group tacacs+` (and adding `local`), and `aaa session-id common` in `show running-config \| section aaa`; replacing a default login method list |
| `l3_pbr_acl_mismatch` | `show route-map` (`permit`, `sequence`, `Match clauses:`, `Set clauses:`, `Policy routing matches:`); replacing a numbered extended ACL with `no access-list <num>` and `access-list <num> permit ip` |
| `sec_asa_acl_real_vs_mapped_ip` | `nc -vv -w 5` (and `Connection refused` vs `Operation timed out` when no service listens); ASA `show access-list` (`line`, `any4`, `eq https`, `hitcnt`), `show nat detail`, `show running-config object`, and `packet-tracer` (`UN-NAT`, `ACCESS-LIST`, `FLOW-CREATION`, `Action:`, `Drop-reason:`); replacing an ASA ACL line |
| `sec_asa_access_group_wrong_interface` | `nc -vv` (`sent 0, rcvd 0`) and `Operation timed out` vs `Connection refused`; ASA `show running-config access-group` and `access-group <name> in interface <interface>`; ASA `show access-list` (`any4`, `hitcnt`, `eq https`, hashes); `packet-tracer input` and reading its phases (`UN-NAT`, `ACCESS-LIST`, `Implicit Rule`, `FLOW-CREATION`, `Action`, `Drop-reason`); `no access-group` and `access-group` on an ASA |
| `sec_copp_blocks_ospf` | using `permit` in a CoPP ACL to classify traffic rather than permit it straight through; `show policy-map control-plane` and `police` output (`cir`, `bc`, `conformed`, `exceeded`, `actions:`); `no police` and `police ... conform-action transmit exceed-action drop`; the `(config-pmap-c-police)#` prompt |
| `auto_netconf_yang_disabled` | `nc -zvv -w 3` (`sent 0, rcvd 0`) and `; echo exit=$?`; enabling NETCONF with `netconf-yang` and waiting about 60 seconds for TCP port `830` |
| `auto_workflow_restconf_http_disabled` | `no ip http secure-server` and enabling the HTTPS server for RESTCONF with `ip http secure-server` |
| `auto_workflow_netconf_no_session` | `Host is unreachable` vs `Connection refused` from `nc`; `show ip access-lists <name>`; removing an access list with `no ip access-group` before `no ip access-list extended` |
| `sec_acl_wrong_direction_deep` | reading `%SEC-6-IPACCESSLOGDP` ICMP `(0/0)` echo replies to spot a return-traffic ACL drop; moving an inbound ACL from a server-facing interface to a user-facing interface |
| `sec_asav_outside_acl_missing_https` | `show access-list` (`hitcnt`) and `show running-config access-group` on ASA; `show nat` (`translate_hits` and `untranslate_hits`); `packet-tracer input` (`UN-NAT` before `ACCESS-LIST`, `Action: drop` vs `Action: allow`); permitting a published server’s real address with `access-list ... extended permit tcp any host <real-ip> eq 443` (`eq https`); `Operation timed out` vs `Connection refused` from `nc -vv -w 5` |
| `sec_asa_management_ssh_wrong_interface` | `show running-config \| include ssh` on ASA (`ssh <network> <mask> <interface>` and `0.0.0.0 0.0.0.0`); `nc -vz -w 3 ... \|\| echo closed`; `no ssh 0.0.0.0 0.0.0.0 outside` and `ssh <subnet> <mask> inside` |
| `virt_gre_tunnel_source_wrong` | `show interface tunnel0` (`Tunnel source`, `src-track`, `Tunnel transport MTU 1476 bytes`, and input/output packet counters); changing `tunnel source <interface>` |
| `adv_route_redistribution_missing_subnets` | `O IA`, `O E2` and `O*E2` codes in `show ip route ospf`; `show ip ospf database external` (Type-5 AS External LSAs, `Link State ID`, `Advertising Router`, `Network Mask`, `Metric Type`, `Metric`); `show route-map` (action, sequence, `Match clauses`, `Set clauses`, `Policy routing matches` at `0` during redistribution); IOS omitting `subnets` from `show running-config`; replacing `redistribute static` with `redistribute connected subnets route-map` |
| `adv_route_redistribution_route_map_denies` | `show route-map <name>`; changing a route map clause from `deny` to `permit` (`no route-map ... deny` and `route-map ... permit`) and an empty `Match clauses:` matching all routes |
| `adv_route_ospf_distribute_list_blocks` | `show ip ospf database summary` (Type-3 Summary Net Link States, distinct from Type-5 external LSAs); `show ip prefix-list` (`seq`, `le 32`, empty output when removed); removing `distribute-list prefix ... in` and `no ip prefix-list` |
| `bgp_prefix_filter_blocks_route` | pairing a prefix list `permit` with a route map `deny` (and a trailing empty `permit` clause); `neighbor ... route-map ... out` and removing it; `clear ip bgp <ip> out`; `BGP table version` advancing |
| `dc_nxos_vpc_feature_missing` | vPC, peer-link and peer-keepalive on NX-OS; `show feature \| include vpc` and disabled features refusing commands with `% Invalid command at '^' marker.`; `show vpc brief` (`vPC domain id`, `Peer status`, `vPC keep-alive status`, consistency checks, `vPC role`, `Active vlans`); `show running-config vpc`; `feature vpc`, `vpc domain`, `peer-keepalive ... vrf default`, and `vpc peer-link` |
| `dc_nxos_peer_link_vlan_missing` | NX-OS `show vlan brief` listing `Po10`; NX-OS `show interface trunk` (singular `interface`, `trnk-bndl`, `Vlans Err-disabled on Trunk`, `STP Forwarding`, `Feature VTP is not enabled`); updating `switchport trunk allowed vlan` on a Nexus `port-channel` so its member port updates too |
| `svc_nat_acl_wrong_source` | `[Id: 1] access-list 100 ... refcount` in `show ip nat statistics`; numbered extended ACL entry `permit ip <source> <wildcard> any` for NAT and replacing it with `no access-list 100 permit ...` and `access-list 100 permit ...` |
| `assurance_netflow_json_wrong_field` | the `g` (global) flag in `sed -i 's/.../.../g'`; `octets` as another name for bytes and `dport` in a NetFlow JSON summary |
| `assurance_snmp_community_mismatch_workflow` | no new commands or ideas; replaces `WRONGRO` with `LABRO` using `no snmp-server community WRONGRO RO` and `snmp-server community LABRO RO` without an ACL |
| `assurance_syslog_correlation_wrong_device` | `python3 <script.py>`; ISO 8601 UTC timestamps (`T`, `Z`); correlating a link-down event with the routing neighbor loss right after it |
| `assurance_syslog_severity_too_high` | `logging trap notifications` (level `5`), which sends `%OSPF-5-ADJCHG`, `%LINEPROTO-5-UPDOWN` and `%SYS-5-CONFIG_I` as well as more serious messages |
| `auto_eem_interface_event` | `show event manager policy registered` and its columns (`No.`, `Class`, `Type`, `Event Type`, `Trap`, `Time Registered`, `Name`, `pattern`, `maxrun`, `action`); `event manager applet`, `no event syslog pattern`, and `event syslog pattern "..."` |

`ccna_na_access_vlan_wrong` is the approved sample of the style. It comes later on the path, so it does not
repeat what the labs above explain. What is new in it: `show interfaces status`, and `|` inside a filter meaning “or”.

Recordings that a walkthrough is written from are kept in `docs/recordings/`.
