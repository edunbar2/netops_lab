"""Build links and collect node details inside a GNS3 project."""

from __future__ import annotations

import sys
from typing import Any, Dict, Optional

import requests

from netops_labs.gns3.client import create_link, create_node, read_node, set_node_console_type, start_node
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


def create_nodes(
    server_url: str,
    project_id: str,
    catalog: Dict[str, Any],
    topology: Dict[str, Any],
    host_type: str,
    progress: ProgressReporter,
) -> Dict[str, Any]:
    """Create every node of a topology and return the server's answer for each, by name."""
    progress.step(f"Creating {len(topology['nodes'])} GNS3 node(s)")
    created_nodes: Dict[str, Any] = {}
    for name, node in topology["nodes"].items():
        template_key = resolve_node_template_key(node, host_type)
        if template_key not in catalog["templates"]:
            raise SystemExit(f"Unknown template key {template_key!r} for node {name}")
        progress.device(name, "creating")
        progress.detail(f"Creating node {name} from template {template_key}")
        template = catalog["templates"][template_key]
        created_nodes[name] = create_node(server_url, project_id, name, template, int(node["x"]), int(node["y"]))
        # Some images only show their console on one type, whatever the server's template says.
        console_type = template.get("node_console_type")
        if console_type and created_nodes[name].get("console_type") != console_type:
            progress.detail(f"Switching the console of {name} to {console_type}")
            try:
                created_nodes[name] = set_node_console_type(
                    server_url, project_id, created_nodes[name]["node_id"], console_type
                )
            except requests.HTTPError as exc:
                print(f"Warning: could not switch the console of {name} to {console_type}: {exc}", file=sys.stderr)
    return created_nodes


def create_links(
    server_url: str,
    project_id: str,
    catalog: Dict[str, Any],
    topology: Dict[str, Any],
    host_type: str,
    created_nodes: Dict[str, Any],
    progress: ProgressReporter,
) -> None:
    links = topology.get("links", [])
    progress.step(f"Creating {len(links)} GNS3 link(s)")
    for link in links:
        label = link.get("label", f"{link['a']}:{link['a_adapter']} <-> {link['b']}:{link['b_adapter']}")
        progress.detail(f"Linking {label}")
        create_catalog_link(server_url, project_id, catalog, topology, host_type, created_nodes, link)


def start_nodes(server_url: str, project_id: str, created_nodes: Dict[str, Any], progress: ProgressReporter) -> None:
    progress.step(f"Starting {len(created_nodes)} GNS3 node(s)")
    for name, node in created_nodes.items():
        progress.device(name, "starting")
        progress.detail(f"Starting {name}")
        try:
            start_node(server_url, project_id, node["node_id"])
        except requests.HTTPError as exc:
            print(f"Warning: failed to start {name}: {exc}", file=sys.stderr)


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
