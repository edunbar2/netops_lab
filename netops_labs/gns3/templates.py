"""Check that the server's templates have the ports a topology needs."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from netops_labs.gns3.client import send_gns3_request
from netops_labs.gns3.interfaces import is_iou_template, resolve_node_template_key


def fetch_gns3_templates_by_id(server_url: str) -> Dict[str, Dict[str, Any]]:
    """Return live GNS3 templates keyed by template_id."""
    templates = send_gns3_request("GET", server_url, "/v2/templates")
    return {t.get("template_id"): t for t in templates if t.get("template_id")}


def max_logical_interface_index_for_node(topology: Dict[str, Any], node_name: str) -> int:
    max_idx = -1
    for link in topology.get("links", []):
        if link.get("a") == node_name:
            max_idx = max(max_idx, int(link["a_adapter"]))
        if link.get("b") == node_name:
            max_idx = max(max_idx, int(link["b_adapter"]))
    return max_idx


def required_ethernet_adapter_count_for_template(logical_max_index: int, catalog_template: Dict[str, Any]) -> int:
    if logical_max_index < 0:
        return 0
    if is_iou_template(catalog_template):
        return logical_max_index // 4 + 1
    return logical_max_index + 1


def template_ethernet_adapter_count(live_template: Dict[str, Any], catalog_template: Dict[str, Any]) -> Optional[int]:
    """Best-effort Ethernet adapter count from the live GNS3 template.

    IOU/IOL templates can expose both ethernet_adapters and serial_adapters.
    Adapter slots beyond ethernet_adapters may be serial interfaces.
    """
    template_type = str(live_template.get("template_type") or catalog_template.get("template_type") or "").lower()

    if template_type == "iou":
        value = live_template.get("ethernet_adapters")
        if value is not None:
            return int(value)

    value = live_template.get("adapters")
    if value is not None:
        return int(value)

    value = live_template.get("ethernet_adapters")
    if value is not None:
        return int(value)

    return None


def validate_topology_ports_against_live_templates(
    server_url: str, catalog: Dict[str, Any], topology: Dict[str, Any], host_type: str
) -> None:
    """Fail early if selected topology needs Ethernet ports the live templates lack."""
    live_templates = fetch_gns3_templates_by_id(server_url)
    errors: List[str] = []

    for node_name, spec in topology.get("nodes", {}).items():
        template_key = resolve_node_template_key(spec, host_type)
        catalog_template = catalog["templates"].get(template_key)
        if not catalog_template:
            continue

        template_id = catalog_template.get("template_id")
        live_template = live_templates.get(template_id)
        if not live_template:
            continue

        required_max_index = max_logical_interface_index_for_node(topology, node_name)
        if required_max_index < 0:
            continue

        required_adapter_count = required_ethernet_adapter_count_for_template(required_max_index, catalog_template)
        ethernet_count = template_ethernet_adapter_count(live_template, catalog_template)
        if ethernet_count is None:
            continue

        if required_adapter_count > ethernet_count:
            template_type = str(live_template.get("template_type") or catalog_template.get("template_type") or "")
            serial_count = live_template.get("serial_adapters")
            serial_text = f", serial_adapters={serial_count}" if serial_count is not None else ""
            errors.append(
                f"- Node {node_name} uses template key '{template_key}' ({catalog_template.get('name', template_key)}), "
                f"but the topology requires logical interface index {required_max_index} "
                f"({required_adapter_count} Ethernet adapter module(s) for this template type). Live GNS3 template has "
                f"{ethernet_count} Ethernet adapter(s){serial_text}; template_type={template_type}."
            )

    if errors:
        message = [
            "Template port preflight failed before project creation.",
            "",
            "At least one selected topology link needs an Ethernet adapter that the live GNS3 template does not expose.",
            "This commonly happens with IOL/IOU router templates that were imported with only 2 Ethernet adapters; "
            "adapter 2 and above may be serial, which causes GNS3 to reject Ethernet links.",
            "",
            "Fix options:",
            "1. Edit the affected GNS3 template and increase Ethernet adapters, usually to 4 or 8.",
            "2. Regenerate using the corresponding _iosv scenario variant.",
            "3. Use a topology that requires fewer router interfaces.",
            "",
            "Details:",
            *errors,
        ]
        raise SystemExit("\n".join(message))
