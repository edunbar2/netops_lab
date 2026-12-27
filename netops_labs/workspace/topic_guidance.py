"""Explain each technology and how to investigate it."""

from __future__ import annotations

from typing import Any, Dict

from netops_labs.catalog.scenarios import is_build_lab
from netops_labs.workspace.markdown import safe_list
from netops_labs.workspace.symptoms import learner_visible_symptom
from netops_labs.workspace.topics import content_topic_key


def topic_guidance_profile(scenario: Dict[str, Any]) -> Dict[str, Any]:
    if is_build_lab(scenario):
        # Build labs carry their own guidance, so do not guess it from topic keywords.
        steps = scenario.get("walkthrough_steps") or []
        return {
            "concept": learner_visible_symptom(scenario),
            "flow": [str(step.get("title")) if isinstance(step, dict) else str(step) for step in steps],
            "commands": safe_list(scenario.get("verification")),
            "wrong": safe_list(scenario.get("coaching_notes")),
        }
    key = content_topic_key(scenario)
    profiles = {
        "bgp": {
            "concept": "BGP troubleshooting starts with the neighbor session. Route policy and prefix selection only matter after the session is established.",
            "flow": [
                "Confirm IP reachability to the neighbor.",
                "Check BGP neighbor state.",
                "Compare neighbor IP, remote AS, source/update-source, and expected AS ownership.",
                "Only then inspect route policy or prefix advertisement.",
            ],
            "commands": [
                "show ip bgp summary",
                "show ip route",
                "show ip interface brief",
                "show running-config | section router bgp",
            ],
            "wrong": [
                "Changing the local AS before proving the router itself is in the wrong AS.",
                "Troubleshooting route maps before the neighbor session is Established.",
                "Clearing BGP repeatedly without fixing the underlying neighbor parameter or reachability issue.",
            ],
        },
        "ospf": {
            "concept": "OSPF failures usually show up as missing neighbors, incorrect neighbor state, missing LSAs, or routes not entering the RIB.",
            "flow": [
                "Confirm participating interfaces and IP reachability.",
                "Check OSPF neighbor state.",
                "Compare area, network type, authentication, passive-interface, and timers where relevant.",
                "Verify OSPF routes after the adjacency or LSDB issue is corrected.",
            ],
            "commands": [
                "show ip ospf neighbor",
                "show ip ospf interface brief",
                "show ip route ospf",
                "show running-config | section router ospf",
            ],
            "wrong": [
                "Changing interface addressing before proving reachability is wrong.",
                "Redistributing or adding static routes to hide an OSPF adjacency problem.",
                "Changing every OSPF parameter instead of isolating the specific mismatch.",
            ],
        },
        "eigrp": {
            "concept": "EIGRP depends on correct neighbor formation, participating interfaces, and compatible process settings before routes can be exchanged.",
            "flow": [
                "Confirm the expected neighbors exist.",
                "Check interface participation and autonomous system or named-mode settings.",
                "Inspect route tables and topology entries.",
                "Verify EIGRP routes are installed after the fix.",
            ],
            "commands": [
                "show ip eigrp neighbors",
                "show ip eigrp interfaces",
                "show ip route eigrp",
                "show running-config | section router eigrp",
            ],
            "wrong": [
                "Adding static routes instead of restoring the EIGRP relationship.",
                "Changing unrelated K-values or timers without evidence.",
                "Assuming IP reachability means the routing process is participating correctly.",
            ],
        },
        "etherchannel": {
            "concept": "EtherChannel requires compatible member settings. The bundle must form cleanly before VLAN or routing behavior through the bundle can be trusted.",
            "flow": [
                "Check the port-channel summary.",
                "Compare member interface mode, trunking, allowed VLANs, speed/duplex, and LACP/PAgP mode.",
                "Fix the mismatch on the intended member interface.",
                "Verify the bundle is up and forwarding.",
            ],
            "commands": [
                "show etherchannel summary",
                "show interfaces trunk",
                "show running-config interface",
                "show spanning-tree",
            ],
            "wrong": [
                "Removing the port-channel and rebuilding it from scratch without identifying the mismatch.",
                "Fixing only one side of a negotiation mismatch.",
                "Troubleshooting routing before the Layer 2 bundle is up.",
            ],
        },
        "stp": {
            "concept": "Spanning Tree determines which Layer 2 links forward. The right question is often whether the intended root and port roles match the design.",
            "flow": [
                "Identify the root bridge.",
                "Inspect port roles and blocked ports.",
                "Compare bridge priority/path cost/guard settings to the expected design.",
                "Verify forwarding is stable after the fix.",
            ],
            "commands": [
                "show spanning-tree",
                "show spanning-tree root",
                "show spanning-tree blockedports",
                "show running-config | include spanning-tree",
            ],
            "wrong": [
                "Disabling STP to make a link forward.",
                "Changing VLAN trunks before checking root placement and port roles.",
                "Removing guard features without understanding why they triggered.",
            ],
        },
        "fhrp": {
            "concept": "First-hop redundancy depends on matching virtual gateway settings and healthy active/standby behavior.",
            "flow": [
                "Confirm host default-gateway expectations.",
                "Check FHRP state on participating routers.",
                "Compare virtual IP, group, priority, preemption, and tracked interfaces.",
                "Verify hosts use the restored virtual gateway.",
            ],
            "commands": ["show standby brief", "show vrrp brief", "show glbp brief", "show ip interface brief"],
            "wrong": [
                "Changing host addressing before proving the virtual gateway is wrong.",
                "Making both routers active with inconsistent group settings.",
                "Ignoring interface tracking or priority behavior.",
            ],
        },
        "dhcp": {
            "concept": "DHCP relay problems often appear as endpoint addressing failures even when routing between infrastructure devices is otherwise healthy.",
            "flow": [
                "Confirm the client is not receiving correct addressing.",
                "Identify the client-facing gateway/interface.",
                "Check relay/helper and server/pool reachability.",
                "Verify the client receives an address and can reach required destinations.",
            ],
            "commands": [
                "show ip interface brief",
                "show running-config interface",
                "show ip dhcp binding",
                "show ip route",
            ],
            "wrong": [
                "Changing the client VLAN before proving the relay path is wrong.",
                "Fixing the DHCP server while the relay interface is missing or incorrect.",
                "Assuming an APIPA/no-address symptom is a Layer 1 issue.",
            ],
        },
        "policy": {
            "concept": "ACL, PBR, and route-map problems require attention to match logic, order, direction, and attachment point.",
            "flow": [
                "Confirm the traffic or route behavior that is failing.",
                "Identify where policy is applied.",
                "Check match order and direction.",
                "Verify the intended traffic is permitted, denied, or redirected as required.",
            ],
            "commands": ["show access-lists", "show route-map", "show running-config interface", "show ip policy"],
            "wrong": [
                "Deleting the whole policy instead of correcting the specific match or direction.",
                "Changing routing when an attached policy is filtering or redirecting traffic.",
                "Ignoring ACL order and implicit deny behavior.",
            ],
        },
        "switching": {
            "concept": "Switching and VLAN faults often come from an allowed VLAN, access VLAN, native VLAN, or trunking state mismatch.",
            "flow": [
                "Confirm which VLAN or host path is affected.",
                "Check access/trunk state.",
                "Compare allowed VLANs and native/access VLAN settings.",
                "Verify Layer 2 reachability and any SVI/routed behavior after the fix.",
            ],
            "commands": [
                "show vlan brief",
                "show interfaces trunk",
                "show interfaces switchport",
                "show mac address-table",
            ],
            "wrong": [
                "Changing IP routing before proving the VLAN is carried correctly.",
                "Adding all VLANs to a trunk without understanding the requirement.",
                "Changing native VLANs to hide an access VLAN mismatch.",
            ],
        },
        "qos": {
            "concept": "QoS and policy labs depend on the right classification, attachment point, and direction before any treatment can occur.",
            "flow": [
                "Identify the traffic class or behavior under test.",
                "Confirm policy attachment and direction.",
                "Inspect class-map/policy-map matches.",
                "Verify counters or expected treatment after the fix.",
            ],
            "commands": [
                "show policy-map interface",
                "show class-map",
                "show running-config | section policy-map",
                "show running-config | section class-map",
            ],
            "wrong": [
                "Changing DSCP/CoS values before proving classification is wrong.",
                "Attaching a policy in the wrong direction.",
                "Editing the policy while traffic is not matching the class.",
            ],
        },
        "automation": {
            "concept": "Automation and management-plane labs depend on reachability, enabled services, credentials, and API/transport behavior.",
            "flow": [
                "Confirm the management endpoint is reachable.",
                "Check whether the required service or API is enabled.",
                "Validate credentials, source interface, and control-plane policy.",
                "Verify the tool can complete the intended action.",
            ],
            "commands": [
                "show ip interface brief",
                "show running-config | include netconf|restconf|username|aaa",
                "show control-plane",
                "show logging",
            ],
            "wrong": [
                "Troubleshooting data-plane routing while the service is disabled.",
                "Changing credentials without verifying the transport/API state.",
                "Ignoring ACL or control-plane restrictions on management access.",
            ],
        },
    }
    return profiles.get(
        key,
        {
            "concept": "The lab should be approached as an evidence-driven troubleshooting exercise: observe, isolate, change minimally, and verify.",
            "flow": [
                "Confirm the reported symptom.",
                "Map affected devices and links.",
                "Inspect relevant operational state.",
                "Compare intended and actual configuration.",
                "Apply and verify a minimal fix.",
            ],
            "commands": ["show ip interface brief", "show running-config", "show ip route"],
            "wrong": [
                "Changing multiple unrelated settings at once.",
                "Opening the answer key before proving the symptom.",
                "Applying a broad workaround instead of correcting the actual mismatch.",
            ],
        },
    )
