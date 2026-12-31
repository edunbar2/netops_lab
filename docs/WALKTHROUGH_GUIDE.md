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
4. `What you should see`: the lines that matter, and what they tell you.
5. `Why this matters`.

Keep to the lab's task. Don't add side trips or extra commands to explore.

In a build lab, the configuration that a step asks for goes under `### Commands to enter`, so that the learner
can try first. See the [authoring guide](LLM_AUTHORING_GUIDE.md#writing-a-walkthrough).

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
| `mcast_multicast_routing_disabled` | `show ip pim neighbor` (columns, `v2`, `DR`); `show ip mroute <group>` (`(*,G)`, `RP`, `S`/`J`/`C`/`L`, `Incoming interface`, `RPF nbr`, `Outgoing interface list`, `Forward/Sparse`); `ip multicast-routing` (and PIM neighbors still showing while it is off); waiting about 70 seconds for PIM’s periodic join |
| `mcast_pim_missing_on_transit` | `ip pim sparse-mode` on a transit link; `%PIM-5-NBRCHG` and `%PIM-5-DRCHG` |
| `mcast_receiver_lan_missing_pim` | `show ip igmp groups` (columns, `never` while PIM is off, `224.0.1.40`); `P` (Pruned) and `Outgoing interface list: Null` in `show ip mroute`; `ip pim sparse-mode` on a receiver LAN |
| `mcast_igmp_join_wrong_group` | `ip igmp join-group <group>` and removing a wrong join with `no ip igmp join-group` |
| `mcast_wrong_rp_address` | `show ip pim rp mapping` (`Static`, `(?)`); `ip pim rp-address <ip>` and replacing a wrong static RP; `Tunnel0` coming up for PIM registers |
| `mcast_remote_receiver_lan_missing_join` | comparing a working receiver router against one missing `ip igmp join-group` (no new commands) |
| `mcast_source_lan_missing_pim` | `show ip pim interface` (columns, `v2/S`, `Nbr Count` `0` on a host-facing LAN); `ip pim sparse-mode` on a source LAN |
| `mcast_multicast_boundary_blocks_group` | `ip multicast boundary <acl>`; `Incoming interface: Null` on the RP itself; `no ip multicast boundary` and `no ip access-list standard` |

`ccna_na_access_vlan_wrong` is the approved sample of the style. It comes later on the path, so it does not
repeat what the labs above explain. What is new in it: `show interfaces status`, and `|` inside a filter meaning “or”.

Recordings that a walkthrough is written from are kept in `docs/recordings/`.
