"""Create a topology in GNS3 without a scenario."""

from __future__ import annotations

import argparse
import copy
import json
import random
import sys
from pathlib import Path
from typing import Any, Dict

import requests

from netops_labs.gns3.client import create_node, create_project, start_node
from netops_labs.gns3.interfaces import resolve_node_template_key
from netops_labs.gns3.projects import create_catalog_link, refresh_created_nodes
from netops_labs.gns3.templates import validate_topology_ports_against_live_templates
from netops_labs.labs.config_rendering import render_configs
from netops_labs.labs.progress import ProgressReporter
from netops_labs.workspace.reports import build_generation_summary, build_lab_metadata, build_validation_report
from netops_labs.workspace.topology_map import build_topology_map


def build_blank_topology_project(args: argparse.Namespace, catalog: Dict[str, Any], template_environment: Any) -> None:
    if not args.topology:
        raise SystemExit("--blank-topology requires --topology <topology_id>")
    topology_id = args.topology
    if topology_id not in catalog["topologies"]:
        raise SystemExit(f"Unknown topology: {topology_id}")

    topology = copy.deepcopy(catalog["topologies"][topology_id])
    progress = ProgressReporter(8 + int(bool(args.start)))
    progress.step("Preparing blank topology generation plan")
    progress.detail(f"Topology: {topology_id}")
    progress.detail(f"Nodes: {len(topology.get('nodes', {}))}; links: {len(topology.get('links', []))}")

    if not getattr(args, "skip_template_port_check", False):
        progress.step("Checking live GNS3 template port readiness")
        validate_topology_ports_against_live_templates(args.server, catalog, topology, args.host_type)
    else:
        progress.step("Skipping live GNS3 template port readiness check")

    progress.step("Rendering baseline topology configurations")
    configs = render_configs(template_environment, topology, args.host_type)
    project_name = args.name or f"BLANK_{topology_id}_{random.randint(1000, 9999)}"
    out_dir = Path(args.out)

    progress.step(f"Creating blank GNS3 topology project: {project_name}")
    progress.detail("No scenario faults or answer-key artifacts will be applied")
    project = create_project(args.server, project_name)
    project_id = project["project_id"]

    progress.step(f"Creating {len(topology['nodes'])} GNS3 node(s)")
    created_nodes: Dict[str, Any] = {}
    for name, spec in topology["nodes"].items():
        template_key = resolve_node_template_key(spec, args.host_type)
        if template_key not in catalog["templates"]:
            raise SystemExit(f"Unknown template key {template_key!r} for node {name}")
        template = catalog["templates"][template_key]
        progress.detail(f"Creating node {name} from template {template_key}")
        created_nodes[name] = create_node(args.server, project_id, name, template, int(spec["x"]), int(spec["y"]))

    progress.step(f"Creating {len(topology.get('links', []))} GNS3 link(s)")
    for link in topology.get("links", []):
        label = link.get("label", f"{link['a']}:{link['a_adapter']} <-> {link['b']}:{link['b_adapter']}")
        progress.detail(f"Linking {label}")
        create_catalog_link(
            args.server,
            project_id,
            catalog,
            topology,
            args.host_type,
            created_nodes,
            link,
        )

    progress.step("Refreshing node runtime metadata")
    created_nodes = refresh_created_nodes(args.server, project_id, created_nodes, progress)

    progress.step("Writing blank topology workspace files")
    lab_dir = out_dir / project_name
    config_dir = lab_dir / "blank_topology_configs"
    config_dir.mkdir(parents=True, exist_ok=True)
    for device, config in configs.items():
        (config_dir / f"{device}.cfg").write_text(config, encoding="utf-8")

    manifest = {
        "project_name": project_name,
        "project_id": project_id,
        "mode": "blank-topology",
        "topology_id": topology_id,
        "host_type": args.host_type,
        "catalog_path": catalog.get("_catalog_path"),
        "nodes": created_nodes,
        "links": topology.get("links", []),
    }
    (lab_dir / "blank_topology_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (lab_dir / "README.md").write_text(
        f"# Blank Topology: {topology_id}\n\n"
        f"Project: `{project_name}`\n\n"
        "This project was generated in blank-topology mode. Nodes and links were created, but no scenario faults were applied.\n\n"
        "Generated baseline configuration files are in `blank_topology_configs/`.\n",
        encoding="utf-8",
    )
    blank_scenario = {"title": f"Blank Topology: {topology_id}", "lab_type": "blank-topology"}
    (lab_dir / "topology_map.md").write_text(
        build_topology_map(project_name, topology_id, catalog, topology, args.host_type),
        encoding="utf-8",
    )
    (lab_dir / "generation_summary.md").write_text(
        build_generation_summary(project_name, "blank-topology", blank_scenario, topology_id, lab_dir, topology, args),
        encoding="utf-8",
    )
    (lab_dir / "validation_report.md").write_text(
        build_validation_report(project_name, "blank-topology", blank_scenario, topology, lab_dir, configs),
        encoding="utf-8",
    )
    (lab_dir / "metadata.json").write_text(
        json.dumps(
            build_lab_metadata(
                project_name,
                {"project_id": project_id},
                "blank-topology",
                blank_scenario,
                topology_id,
                topology,
                catalog,
                args.host_type,
                created_nodes,
                lab_mode="blank-topology",
            ),
            indent=2,
        ),
        encoding="utf-8",
    )

    if args.start:
        progress.step(f"Starting {len(created_nodes)} GNS3 node(s)")
        for name, node in created_nodes.items():
            progress.detail(f"Starting {name}")
            try:
                start_node(args.server, project_id, node["node_id"])
            except requests.HTTPError as exc:
                print(f"Warning: failed to start {name}: {exc}", file=sys.stderr)

    print(flush=True)
    print("Done.", flush=True)
    print(f"GNS3 project: {project_name}", flush=True)
    print(f"Project ID: {project_id}", flush=True)
    print(f"Local files: {lab_dir}", flush=True)
