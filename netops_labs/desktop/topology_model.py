"""Read the devices and links of a lab for the topology tab."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from netops_labs.settings import read_json


def read_topology(lab_dir: Optional[Path]) -> Dict[str, Any]:
    if not lab_dir:
        return {}
    for relative_path in ("content/topology.json", "topology.json"):
        path = lab_dir / relative_path
        if path.exists():
            return read_json(path)
    return {}


def topology_nodes_and_links(
    topology: Dict[str, Any], lab_metadata: Dict[str, Any]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    raw_links = (
        (topology.get("links", []) if isinstance(topology, dict) else [])
        or (lab_metadata.get("links", []) if lab_metadata else [])
        or []
    )
    raw_nodes = (topology.get("nodes", []) if isinstance(topology, dict) else []) or []
    links: List[Dict[str, Any]] = []
    for link in raw_links:
        if not isinstance(link, dict):
            continue
        norm = dict(link)
        norm["a_node"] = str(
            link.get("a_node")
            or link.get("device_a")
            or link.get("a")
            or link.get("source")
            or link.get("source_node")
            or ""
        )
        norm["b_node"] = str(
            link.get("b_node")
            or link.get("device_b")
            or link.get("b")
            or link.get("target")
            or link.get("target_node")
            or ""
        )
        norm["a_interface"] = str(
            link.get("a_interface") or link.get("interface_a") or link.get("source_interface") or ""
        )
        norm["b_interface"] = str(
            link.get("b_interface") or link.get("interface_b") or link.get("target_interface") or ""
        )
        if norm["a_node"] and norm["b_node"]:
            links.append(norm)
    nodes: List[Dict[str, Any]] = []
    if isinstance(raw_nodes, dict):
        for name, info in raw_nodes.items():
            nodes.append({"name": str(name), **(info if isinstance(info, dict) else {"role": "device"})})
    elif isinstance(raw_nodes, list):
        for idx, node in enumerate(raw_nodes):
            if isinstance(node, dict):
                name = node.get("name") or node.get("id") or f"Node{idx + 1}"
                nodes.append({"name": str(name), **node})
            elif node:
                nodes.append({"name": str(node), "role": "device"})
    seen = {str(n.get("name")) for n in nodes if n.get("name")}
    for link in links:
        for key in ("a_node", "b_node"):
            name = link.get(key)
            if name and str(name) not in seen:
                seen.add(str(name))
                nodes.append({"name": str(name), "role": "device"})
    return nodes, links


def topology_node_kind(node: Dict[str, Any]) -> str:
    text = " ".join(
        str(node.get(key, "")) for key in ("name", "role", "type", "platform", "template", "template_name")
    ).lower()
    if any(token in text for token in ("switch", "sw", "l2")):
        return "switch"
    if any(
        token in text for token in ("pc", "host", "endpoint", "client", "server", "alpine", "linux", "vpcs", "mgmt")
    ):
        return "endpoint"
    if any(token in text for token in ("firewall", "fw", "asa", "ftd", "fortinet", "pan")):
        return "firewall"
    if any(token in text for token in ("cloud", "internet", "isp")):
        return "cloud"
    return "router"


def short_interface_label(value: Any) -> str:
    """Return a compact topology label while preserving full names in tables/details."""
    text = str(value or "").strip()
    if not text:
        return ""
    compact = re.sub(r"\s+", "", text)
    replacements = [
        (r"(?i)^TwentyFiveGigabitEthernet", "twe"),
        (r"(?i)^TwentyFiveGigE", "twe"),
        (r"(?i)^TwentyFiveGig", "twe"),
        (r"(?i)^FortyGigabitEthernet", "fo"),
        (r"(?i)^FortyGigE", "fo"),
        (r"(?i)^TenGigabitEthernet", "te"),
        (r"(?i)^TenGigE", "te"),
        (r"(?i)^GigabitEthernet", "g"),
        (r"(?i)^GigabyteEthernet", "g"),
        (r"(?i)^FastEthernet", "f"),
        (r"(?i)^Ethernet", "e"),
        (r"(?i)^Serial", "s"),
        (r"(?i)^Loopback", "lo"),
        (r"(?i)^Port-channel", "po"),
        (r"(?i)^PortChannel", "po"),
        (r"(?i)^Vlan", "vlan"),
        (r"(?i)^Management", "mgmt"),
        (r"(?i)^Mgmt", "mgmt"),
    ]
    for pattern, prefix in replacements:
        if re.match(pattern, compact):
            return re.sub(pattern, prefix, compact, count=1)
    # Common already-short forms should simply be normalized to lower case.
    if re.match(r"(?i)^(e|g|gi|ge|te|f|fa|s|lo|po|vlan|mgmt)\d", compact):
        return compact.lower().replace("gi", "g", 1).replace("ge", "g", 1).replace("fa", "f", 1)
    return compact


def edge_point(a: Dict[str, Any], b: Dict[str, Any]) -> Tuple[float, float]:
    ax = a["x"] + a["w"] / 2
    ay = a["y"] + a["h"] / 2
    bx = b["x"] + b["w"] / 2
    by = b["y"] + b["h"] / 2
    dx = bx - ax
    dy = by - ay
    if abs(dx) < 0.001 and abs(dy) < 0.001:
        return ax, ay
    # Intersect ray with the node bounding rectangle. This keeps link lines
    # outside device icons instead of running through their centers.
    scale_x = (a["w"] / 2) / abs(dx) if abs(dx) > 0.001 else float("inf")
    scale_y = (a["h"] / 2) / abs(dy) if abs(dy) > 0.001 else float("inf")
    scale = min(scale_x, scale_y)
    return ax + dx * scale, ay + dy * scale
