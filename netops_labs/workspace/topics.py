"""Recognize a scenario's technology and suggest where to look."""

from __future__ import annotations

from typing import Any, Dict, Set


def scenario_terms(scenario: Dict[str, Any]) -> Set[str]:
    terms: Set[str] = set()
    for field in ("domain", "topic", "lab_type", "difficulty"):
        value = scenario.get(field)
        if isinstance(value, str):
            terms.add(value.lower())
    for tag in scenario.get("tags", []) or []:
        terms.add(str(tag).lower())
    return terms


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
