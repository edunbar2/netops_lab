"""Build links and collect node details inside a GNS3 project."""

from __future__ import annotations

from typing import Any, Dict, Optional

from netops_labs.gns3.client import create_link, read_node
from netops_labs.gns3.interfaces import link_endpoint_for_template, resolve_node_template_key
from netops_labs.labs.progress import ProgressReporter


def create_catalog_link(
    server_url: str,
    project_id: str,
    catalog: Dict[str, Any],
    topology: Dict[str, Any],
    host_type: str,
    created_nodes: Dict[str, Any],
    link: Dict[str, Any],
) -> Dict[str, Any]:
    a_name = link["a"]
    b_name = link["b"]
    a_spec = topology["nodes"][a_name]
    b_spec = topology["nodes"][b_name]
    a_template = catalog["templates"][resolve_node_template_key(a_spec, host_type)]
    b_template = catalog["templates"][resolve_node_template_key(b_spec, host_type)]
    a_adapter, a_port = link_endpoint_for_template(a_template, int(link["a_adapter"]))
    b_adapter, b_port = link_endpoint_for_template(b_template, int(link["b_adapter"]))
    return create_link(
        server_url,
        project_id,
        created_nodes[a_name]["node_id"],
        a_adapter,
        created_nodes[b_name]["node_id"],
        b_adapter,
        a_port,
        b_port,
    )


def created_node_has_runtime_metadata(node: Dict[str, Any]) -> bool:
    return bool(node.get("node_id")) and node.get("console") is not None


def refresh_created_nodes(
    server_url: str, project_id: str, created_nodes: Dict[str, Any], progress: Optional[ProgressReporter] = None
) -> Dict[str, Any]:
    """Fetch node details only when create responses did not include console data."""
    refreshed: Dict[str, Any] = {}
    skipped = 0
    for name, node in created_nodes.items():
        if created_node_has_runtime_metadata(node):
            refreshed[name] = node
            skipped += 1
            continue
        if progress:
            progress.detail(f"Refreshing metadata for {name}")
        refreshed[name] = read_node(server_url, project_id, node["node_id"])
    if progress and skipped:
        progress.detail(f"Used create responses for {skipped} node(s); skipped redundant node-detail reads")
    return refreshed
