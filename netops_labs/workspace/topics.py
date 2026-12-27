"""Recognize a scenario's technology and suggest where to look."""

from __future__ import annotations

from typing import Any, Dict, List, Set


def scenario_terms(scenario: Dict[str, Any]) -> Set[str]:
    terms: Set[str] = set()
    for field in ("domain", "topic", "lab_type", "difficulty"):
        value = scenario.get(field)
        if isinstance(value, str):
            terms.add(value.lower())
    for tag in scenario.get("tags", []) or []:
        terms.add(str(tag).lower())
    return terms


def diagnostic_focus_blocks(scenario: Dict[str, Any]) -> str:
    """Build non-answer-giving troubleshooting guidance for the student walkthrough."""
    terms = scenario_terms(scenario)
    blocks: List[str] = []

    def add(title: str, commands: List[str], purpose: str) -> None:
        command_text = "\n".join(f"   - `{command}`" for command in commands)
        blocks.append(f"""### {title}

Purpose: {purpose}

Suggested commands:

{command_text}
""")

    if {"ospf", "routing"} & terms:
        add(
            "OSPF and routing control-plane checks",
            [
                "show ip ospf neighbor",
                "show ip ospf interface brief",
                "show ip protocols",
                "show ip route ospf",
                "show running-config | section router ospf",
            ],
            "Confirm whether the expected adjacencies form, whether interfaces participate in the intended area, and whether learned routes enter the RIB.",
        )

    if {"eigrp", "routing"} & terms:
        add(
            "EIGRP and routing checks",
            [
                "show ip eigrp neighbors",
                "show ip eigrp interfaces",
                "show ip protocols",
                "show ip route eigrp",
                "show running-config | section router eigrp",
            ],
            "Validate neighbor formation, participating interfaces, autonomous-system settings, and route installation before changing configuration.",
        )

    if {"bgp", "routing"} & terms:
        add(
            "BGP checks",
            [
                "show ip bgp summary",
                "show ip bgp",
                "show ip route bgp",
                "show running-config | section router bgp",
            ],
            "Determine whether sessions establish, prefixes are advertised/received, and policy is affecting route selection.",
        )

    if {"switching", "vlan", "stp", "etherchannel", "infrastructure"} & terms:
        add(
            "Layer 2 and campus switching checks",
            [
                "show interfaces status",
                "show vlan brief",
                "show interfaces trunk",
                "show spanning-tree summary",
                "show etherchannel summary",
            ],
            "Confirm VLAN presence, trunking, spanning-tree state, and bundled-link state before modifying interfaces.",
        )

    if {"first-hop", "hsrp", "vrrp", "glbp", "gateway"} & terms:
        add(
            "First-hop redundancy checks",
            [
                "show standby brief",
                "show vrrp brief",
                "show glbp brief",
                "show ip interface brief",
                "show running-config interface",
            ],
            "Verify active/standby roles, virtual IP addressing, priorities, tracking, and interface state.",
        )

    if {"security", "acl", "access-list", "policy", "qos"} & terms:
        add(
            "Policy, ACL, and QoS checks",
            [
                "show access-lists",
                "show running-config | include access-list|ip access-group|class-map|policy-map|service-policy",
                "show policy-map interface",
                "show ip interface",
            ],
            "Look for policy attachment, direction, match conditions, counters, and unintended denies or classification misses.",
        )

    if {"dhcp", "services"} & terms:
        add(
            "DHCP and infrastructure services checks",
            [
                "show ip dhcp binding",
                "show ip dhcp pool",
                "show ip helper-address",
                "show running-config interface",
                "show ip route",
            ],
            "Determine whether clients can reach the service, whether relays are present, and whether the pool/network information matches the topology.",
        )

    if {"automation", "programmability", "assurance"} & terms:
        add(
            "Automation and management-plane checks",
            [
                "show ip interface brief",
                "show running-config | include username|aaa|line vty|transport input|ip http|netconf|restconf",
                "show users",
                "show logging",
            ],
            "Confirm management reachability, credentials/AAA behavior, enabled services, and whether automation prerequisites exist.",
        )

    if not blocks:
        add(
            "General baseline checks",
            [
                "show ip interface brief",
                "show interfaces status",
                "show running-config",
                "show ip route",
                "show logging",
            ],
            "Build a neutral baseline of device state before deciding whether the problem is physical, Layer 2, Layer 3, management, or policy related.",
        )

    return "\n".join(blocks).strip()


def content_topic_key(scenario: Dict[str, Any]) -> str:
    combined = " ".join(
        [
            str(scenario.get("topic", "")),
            str(scenario.get("domain", "")),
            str(scenario.get("symptom", "")),
            " ".join(str(t) for t in scenario.get("tags", []) or []),
            " ".join(str(f.get("fault", "")) for f in scenario.get("faults", []) or [] if isinstance(f, dict)),
        ]
    ).lower()
    if "bgp" in combined:
        return "bgp"
    if "ospf" in combined:
        return "ospf"
    if "eigrp" in combined:
        return "eigrp"
    if "etherchannel" in combined or "port-channel" in combined or "port channel" in combined:
        return "etherchannel"
    if "stp" in combined or "spanning" in combined:
        return "stp"
    if "hsrp" in combined or "vrrp" in combined or "glbp" in combined:
        return "fhrp"
    if "dhcp" in combined or "helper" in combined:
        return "dhcp"
    if "acl" in combined or "access-list" in combined or "pbr" in combined or "route-map" in combined:
        return "policy"
    if "vlan" in combined or "trunk" in combined:
        return "switching"
    if "qos" in combined or "policy" in combined:
        return "qos"
    if "automation" in combined or "netconf" in combined or "restconf" in combined or "management" in combined:
        return "automation"
    return "general"
