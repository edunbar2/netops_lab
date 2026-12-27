"""Describe what the student observes and why the fault causes it."""

from __future__ import annotations

import re
from typing import Any, Dict

from netops_labs.catalog.scenarios import is_build_lab
from netops_labs.workspace.topics import scenario_terms


def explain_fault_impact(scenario: Dict[str, Any], fault_text: str) -> str:
    if is_build_lab(scenario):
        return (
            "The lab leaves this out of the starting state on purpose. The requirements cannot be met until you add it."
        )

    terms = scenario_terms(scenario)
    combined = " ".join([fault_text, scenario.get("symptom", ""), scenario.get("topic", "")]).lower()

    if "ospf" in combined or "ospf" in terms:
        if "area" in combined:
            return "OSPF requires matching area information on a link for the adjacency and LSDB exchange to behave correctly. A mismatched area prevents the expected neighbor state and keeps the associated routes from being learned through the intended path."
        if "network" in combined or "passive" in combined:
            return "OSPF only forms adjacencies on participating, non-passive interfaces. If the interface is excluded or suppressed, the device may have correct IP reachability but no routing-protocol relationship."
        return "The OSPF control plane is not matching the intended design, so neighbor state, LSDB exchange, or route installation does not converge as expected."

    if "eigrp" in combined or "eigrp" in terms:
        return "EIGRP depends on matching autonomous-system/K-values, reachable neighbors, and participating interfaces. A mismatch prevents the adjacency or blocks route exchange, so the RIB does not contain the expected EIGRP-learned paths."

    if "bgp" in combined or "bgp" in terms:
        return "BGP requires a valid neighbor relationship and correct prefix/policy handling. When the session or policy is wrong, prefixes are not exchanged or selected, even if basic IP reachability exists."

    if "vlan" in combined or "trunk" in combined:
        return "VLAN and trunk inconsistencies break Layer 2 reachability. Hosts or routed SVIs may look correctly configured locally, but frames are not carried across the expected path."

    if "spanning" in combined or "stp" in combined:
        return "Spanning Tree controls which Layer 2 paths forward. A wrong STP setting can block the intended path, elect the wrong root, or leave access connectivity unstable."

    if "etherchannel" in combined or "port-channel" in combined:
        return "EtherChannel requires compatible member settings. A mismatch prevents links from bundling or causes traffic to use an unintended path."

    if "acl" in combined or "access-list" in combined:
        return "ACLs are directional packet filters. A wrong match, order, or interface direction can silently block traffic that the rest of the topology would otherwise route correctly."

    if "dhcp" in combined or "helper" in combined:
        return "DHCP relay depends on the client-facing interface forwarding broadcasts to the correct server. If relay or pool information is wrong, clients cannot obtain valid addressing even when the routed network is otherwise healthy."

    if "hsrp" in combined or "vrrp" in combined or "glbp" in combined:
        return "First-hop redundancy protocols rely on matching virtual gateway settings and healthy participating interfaces. A mismatch causes hosts to use an unavailable or incorrect default gateway."

    if "qos" in combined or "policy" in combined:
        return "QoS and policy features depend on correct classification and attachment. If the policy is attached incorrectly or matches the wrong traffic, the intended treatment is never applied."

    if "automation" in terms or "management" in combined:
        return "Automation depends on management-plane reachability and enabled services. If credentials, transport, API services, or reachability are wrong, tooling fails even when the data plane may be healthy."

    return "The configured state does not match the intended design. That mismatch prevents the observed operational state from satisfying the lab requirements."


def learner_visible_symptom(scenario: Dict[str, Any]) -> str:
    """Return symptom text suitable for student-facing sections.

    Catalog symptom fields sometimes include a useful root-cause clause such as
    "because X is missing on Y". That is appropriate for internal generation
    and answer keys, but it gives away the lab in the Student Brief and
    Observed Symptoms sections. Strip causal/root-cause clauses while keeping
    the user-visible failure description.
    """
    symptom = str(scenario.get("symptom") or "The reported behavior does not match the expected network state.").strip()
    if not symptom:
        return "The reported behavior does not match the expected network state."

    # Remove common trailing causal clauses that expose the answer. Keep this
    # intentionally conservative so ordinary symptom wording remains intact.
    patterns = [
        r"\s*(?:,|;)\s*because\b.*$",
        r"\s+because\b.*$",
        r"\s*(?:,|;)\s*due to\b.*$",
        r"\s+due to\b.*$",
        r"\s*(?:,|;)\s*caused by\b.*$",
        r"\s+caused by\b.*$",
        r"\s*(?:,|;)\s*as a result of\b.*$",
        r"\s+as a result of\b.*$",
    ]
    cleaned = symptom
    for pattern in patterns:
        cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE).strip()

    # Remove parenthetical causal notes, for example "(... caused by X)".
    cleaned = re.sub(
        r"\s*\((?:because|due to|caused by|as a result of)\b[^)]*\)", "", cleaned, flags=re.IGNORECASE
    ).strip()
    cleaned = cleaned.rstrip(" ,;:-")
    if cleaned and cleaned[-1] not in ".!?":
        cleaned += "."
    return cleaned or "The reported behavior does not match the expected network state."


def observed_symptom_text(scenario: Dict[str, Any]) -> str:
    symptom = learner_visible_symptom(scenario)
    if is_build_lab(scenario):
        return (
            f"This is a build lab. It starts without the finished configuration, and you add what is missing. {symptom}"
        )
    lower = symptom.lower()
    if lower.startswith(("users report", "operators report", "the help desk reports", "network users report")):
        return symptom
    return f"Users or operators report that {symptom[0].lower() + symptom[1:] if symptom else 'the service is not behaving as expected.'}"
