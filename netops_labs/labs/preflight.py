"""Check that a lab can be generated before creating anything."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List

from netops_labs.gns3.client import send_gns3_request
from netops_labs.gns3.interfaces import iou_interface_name_for_index, is_iou_template, resolve_node_template_key
from netops_labs.gns3.templates import fetch_gns3_templates_by_id, validate_topology_ports_against_live_templates


def preflight_required_template_keys(topology: Dict[str, Any], host_type: str) -> List[str]:
    keys: List[str] = []
    for node in topology.get("nodes", {}).values():
        key = resolve_node_template_key(node, host_type)
        if key not in keys:
            keys.append(key)
    return keys


def validate_iol_interface_alignment(catalog: Dict[str, Any], topology: Dict[str, Any], host_type: str) -> List[str]:
    """Return catalog/link/config alignment errors for IOL/IOU nodes.

    Link entries use a logical interface index. For IOL/IOU, logical index 0 is
    Ethernet0/0, 1 is Ethernet0/1, 2 is Ethernet0/2, 3 is Ethernet0/3, and 4 is
    Ethernet1/0. This check prevents a generated lab from linking one interface
    while configuring another.
    """
    errors: List[str] = []
    for node_name, node in topology.get("nodes", {}).items():
        template_key = resolve_node_template_key(node, host_type)
        template = catalog.get("templates", {}).get(template_key, {})
        if not is_iou_template(template):
            continue
        configured = {
            str(item.get("name", "")).strip()
            for item in node.get("vars", {}).get("interfaces", [])
            if str(item.get("name", "")).strip()
        }
        linked_indices: set[int] = set()
        for link in topology.get("links", []):
            if link.get("a") == node_name:
                linked_indices.add(int(link["a_adapter"]))
            if link.get("b") == node_name:
                linked_indices.add(int(link["b_adapter"]))
        for logical_index in sorted(linked_indices):
            expected_name = iou_interface_name_for_index(logical_index)
            if expected_name in configured:
                continue
            legacy_wrong_name = f"Ethernet{logical_index}/0"
            old_qemu_style_name = f"Ethernet0/{logical_index}"
            if legacy_wrong_name in configured or old_qemu_style_name in configured:
                errors.append(
                    f"Node {node_name} uses IOL logical link index {logical_index}, which should configure "
                    f"{expected_name}; found likely-mismatched interface config instead."
                )
    return errors


def check_output_folder(out_path: Path, failures: List[str]) -> None:
    try:
        out_path.mkdir(parents=True, exist_ok=True)
        test_file = out_path / ".gns3_generator_write_test"
        test_file.write_text("ok", encoding="utf-8")
        test_file.unlink(missing_ok=True)
        print(f"[PASS] Output directory is writable: {out_path}")
    except Exception as exc:
        failures.append(f"Output directory is not writable: {out_path} ({exc})")


def check_template_mappings(
    catalog: Dict[str, Any], required_keys: List[str], failures: List[str], warnings: List[str]
) -> None:
    for key in required_keys:
        template = catalog.get("templates", {}).get(key)
        if not template:
            failures.append(f"Missing catalog template mapping for key: {key}")
            continue
        if template.get("create_mode") != "direct_vpcs" and not template.get("template_id"):
            warnings.append(f"Template key {key} has no template_id. It may require local overrides before generation.")


def check_server_reachable(server_url: str, failures: List[str]) -> None:
    try:
        version = send_gns3_request("GET", server_url, "/v2/version")
        print(
            f"[PASS] GNS3 API reachable: {version.get('version', 'unknown version') if isinstance(version, dict) else version}"
        )
    except SystemExit:
        failures.append("GNS3 API is not reachable. Confirm the server URL and that GNS3 is running.")
    except Exception as exc:
        failures.append(f"GNS3 API check failed: {exc}")


def check_templates_on_server(
    server_url: str, catalog: Dict[str, Any], required_keys: List[str], failures: List[str], warnings: List[str]
) -> None:
    try:
        live_templates = fetch_gns3_templates_by_id(server_url)
        missing_live: List[str] = []
        for key in required_keys:
            template = catalog.get("templates", {}).get(key, {})
            if template.get("create_mode") == "direct_vpcs":
                continue
            template_id = template.get("template_id")
            if template_id and template_id not in live_templates:
                missing_live.append(f"{key} ({template.get('name', key)} / {template_id})")
        if missing_live:
            failures.append("Required GNS3 templates were not found on the server: " + "; ".join(missing_live))
        else:
            print("[PASS] Required GNS3 templates were found by template_id where applicable.")
        if "alpine" in required_keys:
            alpine = live_templates.get(catalog.get("templates", {}).get("alpine", {}).get("template_id"))
            if alpine and "python" not in f"{alpine.get('name', '')} {alpine.get('image', '')}".lower():
                warnings.append(
                    "The Alpine template on the server does not seem to have Python, which some labs need. "
                    "See 'The Alpine lab PC' in README.md."
                )
    except Exception as exc:
        warnings.append(f"Could not complete live template lookup: {exc}")


def check_template_ports(
    args: argparse.Namespace,
    catalog: Dict[str, Any],
    topology: Dict[str, Any],
    failures: List[str],
    warnings: List[str],
) -> None:
    try:
        validate_topology_ports_against_live_templates(args.server, catalog, topology, args.host_type)
        print("[PASS] Template port/adapters check passed.")
    except SystemExit as exc:
        failures.append(str(exc))
    except Exception as exc:
        warnings.append(f"Template port/adapters check could not be completed: {exc}")


def run_preflight(args: argparse.Namespace, catalog: Dict[str, Any], scenario_id: str, scenario: Dict[str, Any]) -> int:
    topology_id = scenario.get("topology")
    print("Preflight Readiness Check")
    print("=========================")
    print(f"Scenario: {scenario_id} - {scenario.get('title', '')}")
    print(f"Topology: {topology_id}")
    print(f"GNS3 server: {args.server}")
    print(f"Output directory: {args.out}")
    print(f"Host type: {args.host_type}")
    print()

    failures: List[str] = []
    warnings: List[str] = []
    topology = catalog.get("topologies", {}).get(topology_id)
    if not topology:
        failures.append(f"Scenario references missing topology: {topology_id}")
        topology = {"nodes": {}, "links": []}

    check_output_folder(Path(args.out), failures)

    required_keys = preflight_required_template_keys(topology, args.host_type)
    print(f"[INFO] Required template keys: {', '.join(required_keys) if required_keys else 'none'}")
    check_template_mappings(catalog, required_keys, failures, warnings)

    interface_alignment_errors = validate_iol_interface_alignment(catalog, topology, args.host_type)
    if interface_alignment_errors:
        failures.extend(interface_alignment_errors)
    else:
        print("[PASS] IOL link/interface alignment check passed.")

    check_server_reachable(args.server, failures)
    if not failures:
        check_templates_on_server(args.server, catalog, required_keys, failures, warnings)

    if not failures:
        check_template_ports(args, catalog, topology, failures, warnings)

    print()
    if warnings:
        print("Warnings:")
        for item in warnings:
            print(f"- {item}")
        print()
    if failures:
        print("Result: NOT READY")
        print("Fix these items before generating:")
        for item in failures:
            print(f"- {item}")
        return 1
    print("Result: READY")
    print("This scenario appears ready to generate with the current server, template, output, and host settings.")
    return 0
