# Lessons the tracks still need

The paths in `catalogs/tracks/` need these 47 lessons. They are not in the path files yet, so the site shows no link to a lesson that doesn't exist. When a lesson is written, add `{"lesson": "<file name>"}` to its module, just before the lab named here, and remove its row.

A lesson with no lab goes last in its module. It explains an exam topic that has no lab yet, or one whose labs are extra practice.

The lessons still planned for CCNA Foundations are not in this list. Those on NAT and access lists also fit CCNP ENCOR and Secure Enclave Networking.

## CCNP ENCOR

| Lesson | Module | Before this lab |
| --- | --- | --- |
| How several links act as one | Campus Switching | `l2_etherchannel_lacp_mismatch` |
| How spanning tree prevents loops | Campus Switching | `svc_bpduguard_missing_on_access` |
| How two routers share one gateway | Redundant Gateways and Campus Design | `svc_hsrp_track_wrong_interface` |
| What SD-WAN and SD-Access change | Redundant Gateways and Campus Design | No lab |
| How routers become OSPF neighbors | OSPF and BGP Basics | `l3_ospf_passive_interface` |
| How networks trade routes with BGP | OSPF and BGP Basics | `bgp_wrong_remote_as` |
| How OSPF works for IPv6 | IPv6 Routing | `l3_ospfv3_missing_interface_enable` |
| Why some traffic goes first | Quality of Service | `qos_phone_port_not_trusting_cos` |
| How multicast reaches many screens | Quality of Service | No lab |
| What a GRE tunnel does | Tunnels and VRFs | `virt_gre_tunnel_destination_wrong` |
| What a VRF does | Tunnels and VRFs | `virt_vrf_interface_wrong` |
| What IPsec protects | Tunnels and VRFs | `senk_site2site_ipsec_ikev2_vti` |
| Virtual machines, virtual switches, LISP and VXLAN | Tunnels and VRFs | No lab |
| How devices report what they do | Network Assurance | `na_syslog_wrong_host` |
| Copying traffic and counting it | Network Assurance | `na_span_wrong_source_interface` |
| How a router tests a path | Network Assurance | `na_ipsla_wrong_target` |
| How a device checks who you are | Device and Network Security | `sec_aaa_method_list_wrong` |
| Protecting the router’s own processor | Device and Network Security | `sec_copp_blocks_bgp` |
| The parts of a secure network design | Device and Network Security | No lab |
| How to read JSON and YANG | Data and Scripts | `auto_json_inventory_invalid` |
| What RESTCONF and NETCONF do | APIs and Automation | `auto_restconf_disabled` |
| When a router reacts by itself | APIs and Automation | `auto_eem_wrong_syslog_pattern` |
| Controllers and automation tools | APIs and Automation | No lab |

## CCNP ENARSI

| Lesson | Module | Before this lab |
| --- | --- | --- |
| Why OSPF has areas | OSPF in Depth | `l3_ospf_stub_area_mismatch` |
| How EIGRP picks a path | EIGRP | `skill_encor_eigrp_advanced` |
| Passing routes between protocols | Redistribution and Route Filtering | `adv_route_default_originate_missing` |
| How prefix lists and route maps decide | Redistribution and Route Filtering | `adv_route_prefix_list_too_specific` |
| Which route wins, and how to overrule it | Choosing the Path | `adv_route_floating_static_ad_wrong` |
| How BGP works inside one company | BGP | `bgp_next_hop_unreachable` |
| How BGP chooses the best path | BGP | `ccnp_bgp_ebgp_ibgp_localpref_med` |
| Sharing routes between VRFs | VRFs and Tunnels | `virt_vrf_rd_duplicate` |
| What MPLS does for a provider | VRFs and Tunnels | No lab |
| How DMVPN connects many sites | VRFs and Tunnels | No lab |
| Protecting the first hop on IPv6 | Router Security and Services | No lab |

## Network Troubleshooting

| Lesson | Module | Before this lab |
| --- | --- | --- |
| A method for finding any fault | One Person Can’t Work | `l2_access_vlan_wrong` |
| Following a packet hop by hop | The Office Can’t Get Out | `svc_edge_default_route_wrong` |
| Planning a change you can undo | Change It Without Breaking It | `nt_config_golden_baseline_campus_switch` |

## Secure Enclave Networking

| Lesson | Module | Before this lab |
| --- | --- | --- |
| How a switch port protects itself | Protect the Access Ports | `svc_bpduguard_missing_on_access` |
| How a switch spots false servers | Protect the Access Ports | `svc_dhcp_snooping_vlan_missing` |
| How a firewall decides | Firewall Basics | `sec_asav_default_route_wrong` |
| What a firewall does to addresses | Publish a Service Safely | `sec_asav_static_nat_wrong_object` |
| What an auditor looks for | Ready for an Audit | `na_ntp_wrong_server` |

## RHEL9 Operations

| Lesson | Module | Before this lab |
| --- | --- | --- |
| How a Linux server gets its network settings | Put the Server on the Network | `rhel9_nmcli_static_ip_dns` |
| How systemd runs services | Keep Services Running | `rhel9_systemd_service_recovery_journalctl` |
| How firewalld uses zones | Lock It Down | `rhel9_firewalld_zones_services_richrules` |
| Why SELinux says no | Lock It Down | `rhel9_selinux_httpd_contexts_restorecon` |
| What a container is | Logs and Containers | `rhel9_podman_systemd_container_autostart` |
