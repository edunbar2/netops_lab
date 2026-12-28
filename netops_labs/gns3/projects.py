"""Build links and collect node details inside a GNS3 project."""

from __future__ import annotations

import random
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import requests

from netops_labs.gns3.client import (
    create_link,
    create_node,
    delete_node,
    read_node,
    request_json,
    set_node_console_type,
    start_node,
)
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


# GNS3 gives every IOL device a number, and its MAC addresses come from it. It can give the same
# number to devices of two projects that are created at the same moment, and then the devices of one
# of them do not run. So one lab at a time has its devices created.
_CREATING_DEVICES = threading.Lock()
# Looks at the numbers, and how many of them a lab waits for the other project to move before it
# moves a device itself, although it is not its turn.
NUMBER_ATTEMPTS = 8
NUMBER_PATIENCE = 3


class SharedDeviceNumber(RuntimeError):
    """GNS3 kept giving a device the number of a device in another project."""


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
    with _CREATING_DEVICES:
        for name, node in topology["nodes"].items():
            created_nodes[name] = _create_one(server_url, project_id, catalog, name, node, host_type, progress)
        _give_own_numbers(server_url, project_id, catalog, topology, host_type, created_nodes, progress)
    return created_nodes


def _give_own_numbers(
    server_url: str,
    project_id: str,
    catalog: Dict[str, Any],
    topology: Dict[str, Any],
    host_type: str,
    created_nodes: Dict[str, Any],
    progress: ProgressReporter,
) -> None:
    """Create devices again until none shares its number with a device of another open project.

    Something else on the server, such as another site, may have created devices meanwhile. If both
    sides replaced theirs at once, they would get the same new numbers again. So the project with the
    lowest id keeps its devices and the others give way, after pauses of random, growing length. A
    project that waited in vain gives way too, because the other side may not look at all.
    """
    for attempt in range(1, NUMBER_ATTEMPTS + 1):
        shared = _shared(server_url, project_id, created_nodes)
        if not shared:
            return
        if attempt == NUMBER_ATTEMPTS:
            break
        _pause(attempt)
        for name, number, other_id, other in shared:
            if project_id < other_id and attempt < NUMBER_PATIENCE:
                continue
            progress.detail(f"{name} shares device number {number} with project {other}; creating it again")
            delete_node(server_url, project_id, created_nodes[name]["node_id"])
            created_nodes[name] = _create_one(
                server_url, project_id, catalog, name, topology["nodes"][name], host_type, progress
            )
    name, number, _other_id, other = shared[0]
    raise SharedDeviceNumber(
        f"{name} got the same device number ({number}) from GNS3 as a device in the project '{other}', "
        "also after trying again. Something else is creating labs on this server. Try again in a few minutes."
    )


def _pause(attempt: int) -> None:
    time.sleep(random.uniform(0.2, 1.0) * min(attempt, 4))


def _create_one(
    server_url: str,
    project_id: str,
    catalog: Dict[str, Any],
    name: str,
    node: Dict[str, Any],
    host_type: str,
    progress: ProgressReporter,
) -> Dict[str, Any]:
    template_key = resolve_node_template_key(node, host_type)
    if template_key not in catalog["templates"]:
        raise SystemExit(f"Unknown template key {template_key!r} for node {name}")
    progress.device(name, "creating")
    progress.detail(f"Creating node {name} from template {template_key}")
    template = catalog["templates"][template_key]
    created = create_node(server_url, project_id, name, template, int(node["x"]), int(node["y"]))
    # Some images only show their console on one type, whatever the server's template says.
    console_type = template.get("node_console_type")
    if console_type and created.get("console_type") != console_type:
        progress.detail(f"Switching the console of {name} to {console_type}")
        try:
            created = set_node_console_type(server_url, project_id, created["node_id"], console_type)
        except requests.HTTPError as exc:
            print(f"Warning: could not switch the console of {name} to {console_type}: {exc}", file=sys.stderr)
    return created


def _device_number(node: Dict[str, Any]) -> Optional[Tuple[str, int]]:
    """Return the compute and number of an IOL device, or None for another kind of device."""
    number = (node.get("properties") or {}).get("application_id")
    if node.get("node_type") != "iou" or number is None:
        return None
    return str(node.get("compute_id")), int(number)


def shared_numbers(server_url: str, project_id: str, nodes: Dict[str, Any]) -> List[Tuple[str, int, str]]:
    """Return (device, number, other project) for each device that has another open project's number."""
    return [(name, number, other) for name, number, _id, other in _shared(server_url, project_id, nodes)]


def _shared(server_url: str, project_id: str, nodes: Dict[str, Any]) -> List[Tuple[str, int, str, str]]:
    """Return (device, number, other project's id and name) for each shared number.

    Of several projects with one number, the one with the lowest id is named.

    This only looks for trouble, so a server that does not answer is not a reason to stop.
    """
    own = {name: number for name, node in nodes.items() if (number := _device_number(node))}
    if not own:
        return []
    others: Dict[Tuple[str, int], Tuple[str, str]] = {}
    try:
        projects = request_json("GET", server_url, "/v2/projects")
    except requests.RequestException:
        return []
    for project in sorted(projects, key=lambda item: item["project_id"], reverse=True):
        if project["project_id"] == project_id or project.get("status") != "opened":
            continue
        try:
            theirs = request_json("GET", server_url, f"/v2/projects/{project['project_id']}/nodes")
        except requests.RequestException:
            continue  # It was removed while we looked.
        for node in theirs:
            number = _device_number(node)
            if number:
                others[number] = (project["project_id"], project.get("name", project["project_id"]))
    return [(name, number[1], *others[number]) for name, number in own.items() if number in others]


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
