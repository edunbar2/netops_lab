"""Work out which template, adapter and interface name each link uses."""

from __future__ import annotations

from typing import Any, Dict, List, Optional


def resolve_node_template_key(node: Dict[str, Any], host_type: str) -> str:
    key = node.get("template")
    if key == "host":
        return host_type
    return key


def is_iou_template(template: Dict[str, Any]) -> bool:
    """Return True for GNS3 IOU/IOL templates.

    The catalog treats link adapter values as a logical interface index. For IOU/IOL,
    GNS3's link API expects an adapter/port pair where Ethernet0/1 is adapter 0,
    port 1 and Ethernet1/0 is adapter 1, port 0. Other templates used by this
    project expose one useful Ethernet port per adapter, so their logical index maps
    directly to adapter N, port 0.
    """
    return str(template.get("template_type") or "").lower() == "iou"


def iou_logical_index_to_adapter_port(index: int) -> tuple[int, int]:
    return index // 4, index % 4


def link_endpoint_for_template(template: Dict[str, Any], logical_index: int) -> tuple[int, int]:
    if is_iou_template(template):
        return iou_logical_index_to_adapter_port(logical_index)
    return logical_index, 0


def iou_interface_name_for_index(index: int) -> str:
    adapter, port = iou_logical_index_to_adapter_port(index)
    return f"Ethernet{adapter}/{port}"


def interface_name_from_node_vars(node: Dict[str, Any], logical_index: int) -> Optional[str]:
    vars_obj = node.get("vars", {}) if isinstance(node.get("vars", {}), dict) else {}
    interfaces = vars_obj.get("interfaces", []) or []
    if 0 <= logical_index < len(interfaces):
        entry = interfaces[logical_index]
        if isinstance(entry, dict) and entry.get("name"):
            return str(entry["name"])
    return None


def interface_name_from_port_format(template: Dict[str, Any], logical_index: int) -> Optional[str]:
    """Name a port on templates whose adapter 0 is a dedicated management port.

    GNS3 gives adapter 0 the `first_port_name` and starts numbering the other
    adapters at zero, so adapter 2 on an ASAv is Gi0/1.
    """
    first_port_name = template.get("first_port_name")
    port_name_format = template.get("port_name_format")
    if not first_port_name or not port_name_format:
        return None
    if logical_index == 0:
        return str(first_port_name)
    # GNS3 formats accept {0}, or {port0} to {port8} to start counting at that number.
    interface_number = logical_index - 1
    offsets = {f"port{offset}": interface_number + offset for offset in range(9)}
    return str(port_name_format).format(interface_number, **offsets)


def interface_name_for_template(template: Dict[str, Any], logical_index: int) -> str:
    if is_iou_template(template):
        return iou_interface_name_for_index(logical_index)
    return f"Ethernet{logical_index}/0"


def interface_name_for_topology_endpoint(node: Dict[str, Any], template: Dict[str, Any], logical_index: int) -> str:
    return (
        interface_name_from_port_format(template, logical_index)
        or interface_name_from_node_vars(node, logical_index)
        or interface_name_for_template(template, logical_index)
    )


def topology_link_rows(catalog: Dict[str, Any], topology: Dict[str, Any], host_type: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for idx, link in enumerate(topology.get("links", []), start=1):
        a_name = str(link.get("a", ""))
        b_name = str(link.get("b", ""))
        a_spec = topology.get("nodes", {}).get(a_name, {})
        b_spec = topology.get("nodes", {}).get(b_name, {})
        a_template = catalog.get("templates", {}).get(resolve_node_template_key(a_spec, host_type), {})
        b_template = catalog.get("templates", {}).get(resolve_node_template_key(b_spec, host_type), {})
        a_idx = int(link.get("a_adapter", 0))
        b_idx = int(link.get("b_adapter", 0))
        a_adapter, a_port = link_endpoint_for_template(a_template, a_idx)
        b_adapter, b_port = link_endpoint_for_template(b_template, b_idx)
        rows.append(
            {
                "index": idx,
                "a": a_name,
                "a_logical_index": a_idx,
                "a_interface": interface_name_for_topology_endpoint(a_spec, a_template, a_idx),
                "a_gns3_adapter": a_adapter,
                "a_gns3_port": a_port,
                "b": b_name,
                "b_logical_index": b_idx,
                "b_interface": interface_name_for_topology_endpoint(b_spec, b_template, b_idx),
                "b_gns3_adapter": b_adapter,
                "b_gns3_port": b_port,
                "label": link.get("label", ""),
            }
        )
    return rows
