"""Create a scenario lab in GNS3."""

from __future__ import annotations

import argparse
import copy
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from netops_labs.consoles.asa import attach_day0_disks, wait_for_asa_configs
from netops_labs.consoles.ios_boot_disk import attach_boot_disks
from netops_labs.consoles.cisco import push_cisco_configs
from netops_labs.consoles.endpoints import push_endpoint_configs
from netops_labs.consoles.verification import collect_verification
from netops_labs.gns3.client import create_project, delete_node, list_nodes
from netops_labs.gns3.projects import (
    create_catalog_link,
    create_links,
    create_nodes,
    refresh_created_nodes,
    shared_numbers,
    start_nodes,
)
from netops_labs.gns3.templates import validate_topology_ports_against_live_templates
from netops_labs.labs.config_rendering import render_configs
from netops_labs.labs.faults import apply_data_patches, apply_text_patches
from netops_labs.labs.progress import ProgressReporter
from netops_labs.paths import PUSH_PROBLEMS_FILE
from netops_labs.workspace.reports import build_generation_summary
from netops_labs.workspace.writer import write_lab_files


@dataclass
class BuiltLab:
    project_id: str
    project_name: str
    nodes: Dict[str, Dict[str, Any]]
    """What the server answered for each device, by name."""
    problems: List[str]


def build_project(
    args: argparse.Namespace,
    catalog: Dict[str, Any],
    template_environment: Any,
    scenario_id: str,
    scenario: Dict[str, Any],
    progress: Optional[ProgressReporter] = None,
) -> BuiltLab:
    topology_id = scenario["topology"]
    if topology_id not in catalog["topologies"]:
        raise SystemExit(f"Scenario {scenario_id} references unknown topology: {topology_id}")

    clean_topology = copy.deepcopy(catalog["topologies"][topology_id])
    faulty_topology = apply_data_patches(clean_topology, scenario)
    total_steps = (
        8
        + int(bool(args.start or args.push_config or args.push_endpoints or args.verify))
        + int(bool(args.push_config))
        + int(bool(args.push_endpoints))
        + int(bool(args.verify))
    )
    progress = progress or ProgressReporter(total_steps)
    progress.total_steps = total_steps
    progress.step("Preparing lab generation plan")
    progress.detail(f"Scenario: {scenario_id} - {scenario.get('title', '')}")
    progress.detail(f"Topology: {topology_id}")
    progress.detail(f"Nodes: {len(faulty_topology.get('nodes', {}))}; links: {len(faulty_topology.get('links', []))}")

    if not getattr(args, "skip_template_port_check", False):
        progress.step("Checking live GNS3 template port readiness")
        validate_topology_ports_against_live_templates(args.server, catalog, faulty_topology, args.host_type)
    else:
        progress.step("Skipping live GNS3 template port readiness check")

    progress.step("Rendering clean and faulty device configurations")
    faulty_topology, clean_configs, faulty_configs = render_lab(
        template_environment, clean_topology, scenario, args.host_type
    )

    project_name = args.name or f"CCNP_{scenario_id}_{random.randint(1000, 9999)}"
    out_dir = Path(args.out)

    progress.step(f"Creating GNS3 project: {project_name}")
    project = create_project(args.server, project_name)
    project_id = project["project_id"]
    progress.project_created(project_id)

    created_nodes = create_nodes(args.server, project_id, catalog, faulty_topology, args.host_type, progress)
    progress.devices_created()
    create_links(args.server, project_id, catalog, faulty_topology, args.host_type, created_nodes, progress)

    progress.step("Refreshing node runtime metadata")
    created_nodes = refresh_created_nodes(args.server, project_id, created_nodes, progress)

    progress.step("Writing generated lab workspace files")
    write_lab_files(
        out_dir=out_dir,
        project_name=project_name,
        scenario_id=scenario_id,
        scenario=scenario,
        topology_id=topology_id,
        clean_topology=clean_topology,
        faulty_topology=faulty_topology,
        project=project,
        node_map=created_nodes,
        clean_configs=clean_configs,
        faulty_configs=faulty_configs,
        host_type=args.host_type,
        catalog_path=catalog["_catalog_path"],
        catalog=catalog,
    )

    (out_dir / project_name / "generation_summary.md").write_text(
        build_generation_summary(
            project_name, scenario_id, scenario, topology_id, out_dir / project_name, faulty_topology, args
        ),
        encoding="utf-8",
    )

    attach_day0_disks(args.server, project_id, faulty_topology, created_nodes, faulty_configs)
    if args.push_config:
        attach_boot_disks(args.server, project_id, faulty_topology, created_nodes, args.host_type)

    if args.start or args.push_config or args.push_endpoints or args.verify:
        progress.before_start()
        start_nodes(args.server, project_id, created_nodes, progress)

    problems = push_configs(
        args, catalog, project_name, faulty_topology, created_nodes, faulty_configs, out_dir, progress
    )

    if problems:
        # A device that shares its number may be why. That can happen after the check made while creating.
        problems += [
            f"{name}: GNS3 gave it the same device number ({number}) as a device in the project '{other}', "
            "so it may not run. Start it over."
            for name, number, other in shared_numbers(args.server, project_id, created_nodes)
        ]

    if args.verify:
        progress.step("Collecting verification output")
        collect_verification(
            project_name, faulty_topology, scenario, created_nodes, out_dir, args.console_timeout, args.server
        )

    if problems:
        (out_dir / project_name / PUSH_PROBLEMS_FILE).write_text(
            "# Push problems\n\n" + "".join(f"- {problem}\n" for problem in problems), encoding="utf-8"
        )
    print_result(args, project_name, project_id, out_dir / project_name, problems)
    return BuiltLab(project_id, project_name, created_nodes, problems)


def push_configs(
    args: argparse.Namespace,
    catalog: Dict[str, Any],
    project_name: str,
    topology: Dict[str, Any],
    node_map: Dict[str, Dict[str, Any]],
    configs: Dict[str, str],
    out_dir: Path,
    progress: ProgressReporter,
    lab_nodes: Optional[Dict[str, Dict[str, Any]]] = None,
) -> List[str]:
    """Type the configs of the devices in node_map into their consoles. Return what did not work."""
    problems: List[str] = []
    if args.push_config:
        progress.step("Waiting for Cisco consoles and pushing faulty configs")
        problems += push_cisco_configs(
            project_name, topology, node_map, configs, out_dir, args.console_timeout, args.server, progress
        )

    if args.push_config:
        problems += wait_for_asa_configs(
            project_name, topology, node_map, configs, out_dir, args.server, progress, lab_nodes
        )

    if args.push_endpoints:
        progress.step("Waiting for supported endpoint consoles and pushing endpoint configs")
        problems += push_endpoint_configs(
            project_name,
            topology,
            node_map,
            configs,
            out_dir,
            args.endpoint_timeout,
            args.server,
            args.host_type,
            catalog["templates"],
            linux_username=args.linux_endpoint_username,
            linux_password=args.linux_endpoint_password or "",
            linux_login_timeout=args.linux_endpoint_login_timeout,
            progress=progress,
        )
    return problems


def render_lab(
    template_environment: Any, clean_topology: Dict[str, Any], scenario: Dict[str, Any], host_type: str
) -> Tuple[Dict[str, Any], Dict[str, str], Dict[str, str]]:
    """Return the lab's topology with its fault, then the working configs and the faulty ones."""
    faulty_topology = apply_data_patches(clean_topology, scenario)
    solution_topology = apply_data_patches(clean_topology, scenario, "solution_data_patches")
    clean_configs = render_configs(template_environment, solution_topology, host_type)
    faulty_configs = render_configs(template_environment, faulty_topology, host_type)
    return faulty_topology, clean_configs, apply_text_patches(faulty_configs, scenario)


def rebuild_device(
    args: argparse.Namespace,
    catalog: Dict[str, Any],
    template_environment: Any,
    scenario: Dict[str, Any],
    project_id: str,
    node_ids: Dict[str, str],
    device: str,
    progress: ProgressReporter,
    settings: Optional[str] = None,
) -> List[str]:
    """Replace one device of a running lab with a new one, set up as the lab first had it, or with other settings.

    A new device is the only way to also lose what was saved on the old one. Its node id is
    reported through node_ids as soon as it exists.
    """
    topology, _clean, configs = render_lab(
        template_environment, catalog["topologies"][scenario["topology"]], scenario, args.host_type
    )
    if settings is not None:
        configs = {**configs, device: settings}
    # By name, so that a device left over from a failed attempt goes too.
    for node in list_nodes(args.server, project_id):
        if node["name"] == device:
            delete_node(args.server, project_id, node["node_id"])
    only = {**topology, "nodes": {device: topology["nodes"][device]}}
    created = create_nodes(args.server, project_id, catalog, only, args.host_type, progress)
    node_ids[device] = created[device]["node_id"]
    nodes = {name: {"node_id": node_id} for name, node_id in node_ids.items()}
    for link in topology.get("links", []):
        if device in (link["a"], link["b"]):
            create_catalog_link(args.server, project_id, catalog, topology, args.host_type, nodes, link)
    created = refresh_created_nodes(args.server, project_id, created, progress)
    attach_day0_disks(args.server, project_id, topology, created, configs)
    if args.push_config:
        attach_boot_disks(args.server, project_id, topology, created, args.host_type)
    start_nodes(args.server, project_id, created, progress)
    # An ASAv is checked from a router next to it, which may not be the device being redone.
    lab_nodes = {node["name"]: node for node in list_nodes(args.server, project_id)}
    return push_configs(args, catalog, args.name, topology, created, configs, Path(args.out), progress, lab_nodes)


def print_result(
    args: argparse.Namespace, project_name: str, project_id: str, lab_dir: Path, problems: List[str]
) -> None:
    print(flush=True)
    print("Done, but with problems." if problems else "Done.", flush=True)
    print(f"GNS3 project: {project_name}", flush=True)
    print(f"Project ID: {project_id}", flush=True)
    print(f"Local files: {lab_dir}", flush=True)
    print(f"Generation summary: {lab_dir / 'generation_summary.md'}", flush=True)
    if problems:
        print(f"Some device setup did not work. This list is also in {lab_dir / PUSH_PROBLEMS_FILE}:", flush=True)
        for problem in problems:
            print(f"- {problem}", flush=True)
        return
    if args.push_config:
        print("Cisco configs were pushed automatically where supported.", flush=True)
    else:
        print("Cisco configs were not pushed because config push was disabled.", flush=True)
    if args.push_endpoints:
        print("Supported endpoint configs were pushed automatically where supported.", flush=True)
    else:
        print("Endpoint setup files were generated; endpoint push was not requested.", flush=True)
