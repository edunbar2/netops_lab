"""Create a scenario lab in GNS3."""

from __future__ import annotations

import argparse
import copy
import random
import sys
from pathlib import Path
from typing import Any, Dict

import requests

from netops_labs.consoles.cisco import push_cisco_configs
from netops_labs.consoles.endpoints import push_endpoint_configs
from netops_labs.consoles.verification import collect_verification
from netops_labs.gns3.client import create_node, create_project, start_node
from netops_labs.gns3.interfaces import resolve_node_template_key
from netops_labs.gns3.projects import create_catalog_link, refresh_created_nodes
from netops_labs.gns3.templates import validate_topology_ports_against_live_templates
from netops_labs.labs.config_rendering import render_configs
from netops_labs.labs.faults import apply_data_patches, apply_text_patches
from netops_labs.labs.progress import ProgressReporter
from netops_labs.workspace.reports import build_generation_summary
from netops_labs.workspace.writer import write_lab_files


def build_project(
    args: argparse.Namespace,
    catalog: Dict[str, Any],
    template_environment: Any,
    scenario_id: str,
    scenario: Dict[str, Any],
) -> None:
    topology_id = scenario["topology"]
    if topology_id not in catalog["topologies"]:
        raise SystemExit(f"Scenario {scenario_id} references unknown topology: {topology_id}")

    clean_topology = copy.deepcopy(catalog["topologies"][topology_id])
    faulty_topology = apply_data_patches(clean_topology, scenario)
    progress = ProgressReporter(
        8
        + int(bool(args.start or args.push_config or args.push_endpoints or args.verify))
        + int(bool(args.push_config))
        + int(bool(args.push_endpoints))
        + int(bool(args.verify))
    )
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
    solution_topology = apply_data_patches(clean_topology, scenario, "solution_data_patches")
    clean_configs = render_configs(template_environment, solution_topology, args.host_type)
    faulty_configs = render_configs(template_environment, faulty_topology, args.host_type)
    faulty_configs = apply_text_patches(faulty_configs, scenario)

    project_name = args.name or f"CCNP_{scenario_id}_{random.randint(1000, 9999)}"
    out_dir = Path(args.out)

    progress.step(f"Creating GNS3 project: {project_name}")
    project = create_project(args.server, project_name)
    project_id = project["project_id"]

    progress.step(f"Creating {len(faulty_topology['nodes'])} GNS3 node(s)")
    created_nodes: Dict[str, Any] = {}
    for name, spec in faulty_topology["nodes"].items():
        template_key = resolve_node_template_key(spec, args.host_type)
        if template_key not in catalog["templates"]:
            raise SystemExit(f"Unknown template key {template_key!r} for node {name}")
        template = catalog["templates"][template_key]
        progress.detail(f"Creating node {name} from template {template_key}")
        created_nodes[name] = create_node(args.server, project_id, name, template, int(spec["x"]), int(spec["y"]))

    progress.step(f"Creating {len(faulty_topology.get('links', []))} GNS3 link(s)")
    for link in faulty_topology.get("links", []):
        label = link.get("label", f"{link['a']}:{link['a_adapter']} <-> {link['b']}:{link['b_adapter']}")
        progress.detail(f"Linking {label}")
        create_catalog_link(
            args.server,
            project_id,
            catalog,
            faulty_topology,
            args.host_type,
            created_nodes,
            link,
        )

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

    if args.start or args.push_config or args.push_endpoints or args.verify:
        progress.step(f"Starting {len(created_nodes)} GNS3 node(s)")
        for name, node in created_nodes.items():
            progress.detail(f"Starting {name}")
            try:
                start_node(args.server, project_id, node["node_id"])
            except requests.HTTPError as exc:
                print(f"Warning: failed to start {name}: {exc}", file=sys.stderr)

    if args.push_config:
        progress.step("Waiting for Cisco consoles and pushing faulty configs")
        push_cisco_configs(
            project_name, faulty_topology, created_nodes, faulty_configs, out_dir, args.console_timeout, args.server
        )

    if args.push_endpoints:
        progress.step("Waiting for supported endpoint consoles and pushing endpoint configs")
        push_endpoint_configs(
            project_name,
            faulty_topology,
            created_nodes,
            faulty_configs,
            out_dir,
            args.endpoint_timeout,
            args.server,
            args.host_type,
            linux_username=args.linux_endpoint_username,
            linux_password=args.linux_endpoint_password or "",
            linux_login_timeout=args.linux_endpoint_login_timeout,
        )

    if args.verify:
        progress.step("Collecting verification output")
        collect_verification(
            project_name, faulty_topology, scenario, created_nodes, out_dir, args.console_timeout, args.server
        )

    print(flush=True)
    print("Done.", flush=True)
    print(f"GNS3 project: {project_name}", flush=True)
    print(f"Project ID: {project_id}", flush=True)
    print(f"Local files: {out_dir / project_name}", flush=True)
    print(f"Generation summary: {out_dir / project_name / 'generation_summary.md'}", flush=True)
    if args.push_config:
        print("Cisco configs were pushed automatically where supported.", flush=True)
    else:
        print("Cisco configs were not pushed because config push was disabled.", flush=True)
    if args.push_endpoints:
        print("Supported endpoint configs were pushed automatically where supported.", flush=True)
    else:
        print("Endpoint setup files were generated; endpoint push was not requested.", flush=True)
