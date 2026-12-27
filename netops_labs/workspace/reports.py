"""Write the generation summary, validation report and metadata."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List

from netops_labs.consoles.cisco import should_push_node
from netops_labs.gns3.interfaces import topology_link_rows
from netops_labs.workspace.markdown import markdown_bullets, validation_markdown
from netops_labs.workspace.walkthrough import scenario_commands_for_guidance


def validate_generated_lab_files(
    lab_dir: Path, topology: Dict[str, Any], faulty_configs: Dict[str, str]
) -> List[Dict[str, str]]:
    results: List[Dict[str, str]] = []

    def add(status: str, message: str) -> None:
        results.append({"status": status, "message": message})

    for dirname in ["starter_configs", "answer_key_configs"]:
        path = lab_dir / dirname
        add("PASS" if path.exists() else "WARN", f"{dirname}/ {'exists' if path.exists() else 'was not found'}.")
    for name, node in topology.get("nodes", {}).items():
        if should_push_node(node) and faulty_configs and name not in faulty_configs:
            add("WARN", f"Cisco/config-push node {name} does not have a rendered starter config.")
    for link in topology.get("links", []):
        for side in ["a", "b"]:
            node = link.get(side)
            if not node or node not in topology.get("nodes", {}):
                add("FAIL", f"Topology link references missing or unknown endpoint: {node}")
    if not any(r["status"] == "FAIL" for r in results):
        add("PASS", "Topology link endpoints reference known nodes.")
    return results


def build_validation_report(
    project_name: str,
    scenario_id: str,
    scenario: Dict[str, Any],
    topology: Dict[str, Any],
    lab_dir: Path,
    faulty_configs: Dict[str, str],
) -> str:
    results = validate_generated_lab_files(lab_dir, topology, faulty_configs)
    fail_count = sum(1 for r in results if r["status"] == "FAIL")
    warn_count = sum(1 for r in results if r["status"] == "WARN")
    pass_count = sum(1 for r in results if r["status"] == "PASS")
    overall = "PASS" if fail_count == 0 else "FAIL"
    return f"""# Validation Report - {scenario.get("title", scenario_id)}

## Summary

- Overall status: **{overall}**
- Project: `{project_name}`
- Scenario ID: `{scenario_id}`
- Lab folder: `{lab_dir}`
- Pass checks: {pass_count}
- Warnings: {warn_count}
- Failures: {fail_count}

## What This Report Checks

This generated report is a local consistency check. It is intended to catch lab-construction problems before the learner spends time troubleshooting a broken scaffold. It does not prove that the learner has solved the scenario; it proves that the generated files and topology references look internally consistent.

## Details

{validation_markdown(results)}

## Suggested Use

If this report shows a failure, treat the generated lab as suspect and fix the generator/catalog issue before using the lab for study. If it shows warnings only, review them and decide whether they are expected for the topology.
"""


def build_lab_metadata(
    project_name: str,
    project: Dict[str, Any],
    scenario_id: str,
    scenario: Dict[str, Any],
    topology_id: str,
    topology: Dict[str, Any],
    catalog: Dict[str, Any],
    host_type: str,
    node_map: Dict[str, Any],
    lab_mode: str = "scenario",
) -> Dict[str, Any]:
    docs = {
        "readme": "README.md",
        "student_brief": "student_brief.md",
        "walkthrough": "first_time_walkthrough.md",
        "hints": "hints.md",
        "topology_map": "topology_map.md",
        "generation_summary": "generation_summary.md",
        "validation": "validation_report.md",
        "answer_key": "answer_key.md",
        "requirements": "requirements.md",
        "expected_results": "expected_results.md",
        "verification": "verification.md",
    }
    if lab_mode == "blank-topology":
        docs = {
            "readme": "README.md",
            "topology_map": "topology_map.md",
            "generation_summary": "generation_summary.md",
            "validation": "validation_report.md",
        }
    return {
        "schema_version": "1.0",
        "lab_mode": lab_mode,
        "project_name": project_name,
        "project_id": project.get("project_id"),
        "scenario_id": scenario_id,
        "title": scenario.get("title", scenario_id),
        "domain": scenario.get("domain"),
        "topic": scenario.get("topic"),
        "difficulty": scenario.get("difficulty"),
        "lab_type": scenario.get("lab_type"),
        "topology_id": topology_id,
        "host_type": host_type,
        "documents": docs,
        "config_sets": {"initial": "starter_configs", "answer_key": "answer_key_configs"}
        if lab_mode != "blank-topology"
        else {"baseline": "blank_topology_configs"},
        "nodes": [
            {
                "name": name,
                "role": topology.get("nodes", {}).get(name, {}).get("role", "node"),
                "node_id": node.get("node_id") if isinstance(node, dict) else None,
                "console": node.get("console") if isinstance(node, dict) else None,
            }
            for name, node in node_map.items()
        ],
        "links": topology_link_rows(catalog, topology, host_type),
    }


def build_generation_summary(
    project_name: str,
    scenario_id: str,
    scenario: Dict[str, Any],
    topology_id: str,
    lab_dir: Path,
    topology: Dict[str, Any],
    args: argparse.Namespace,
) -> str:
    cisco_nodes = [name for name, node in topology.get("nodes", {}).items() if should_push_node(node)]
    endpoint_nodes = [name for name, node in topology.get("nodes", {}).items() if not should_push_node(node)]
    verification = scenario_commands_for_guidance(scenario)
    validation_text = validation_markdown(validate_generated_lab_files(lab_dir, topology, {}))
    is_blank = str(scenario.get("lab_type", "")) == "blank-topology"
    generated_content = (
        """- README: `README.md`
- Topology map: `topology_map.md`
- Generation summary: `generation_summary.md`
- Validation report: `validation_report.md`
- Workspace metadata: `metadata.json`
- Baseline configs: `blank_topology_configs/`"""
        if is_blank
        else """- Student brief: `student_brief.md`
- First-time walkthrough: `first_time_walkthrough.md`
- Requirements: `requirements.md`
- Hints: `hints.md`
- Expected results: `expected_results.md`
- Verification commands: `verification.md`
- Answer key: `answer_key.md`
- Starter configs: `starter_configs/`
- Answer configs: `answer_key_configs/`
- Endpoint setup files: `endpoint_setup/`
- Topology map: `topology_map.md`
- Validation report: `validation_report.md`
- Workspace metadata: `metadata.json`"""
    )
    next_actions = (
        """1. Open `topology_map.md` and compare the interface map against GNS3 interface labels.
2. Use `blank_topology_configs/` as baseline examples if you want starter configuration.
3. Customize the topology manually for your own lab design."""
        if is_blank
        else """1. Open `student_brief.md` and read the scenario story and symptom.
2. Use `first_time_walkthrough.md` to guide your first pass without revealing the exact fix.
3. Confirm the failure from the CLI before editing configuration.
4. Make the smallest change that explains the symptom.
5. Use `verification.md` to prove the fix.
6. Open `answer_key.md` only after you can explain the root cause in your own words."""
    )
    return f"""# Generation Summary - {scenario.get("title", scenario_id)}

## What Was Generated

- Project name: `{project_name}`
- Scenario ID: `{scenario_id}`
- Topology: `{topology_id}`
- Local lab folder: `{lab_dir}`
- Device count: {len(topology.get("nodes", {}))}
- Link count: {len(topology.get("links", []))}

## Generated Content

{generated_content}

## Push / Automation Settings Used

- Start nodes: {"yes" if getattr(args, "start", False) else "no"}
- Push Cisco configs: {"yes" if getattr(args, "push_config", False) else "no"}
- Push supported endpoint configs: {"yes" if getattr(args, "push_endpoints", False) else "no"}
- Collect verification output: {"yes" if getattr(args, "verify", False) else "no"}
- Host type: `{getattr(args, "host_type", "unknown")}`

## Node Groups

Cisco/config-push nodes:
{markdown_bullets(cisco_nodes, "- None identified.")}

Endpoint/manual or endpoint-push nodes:
{markdown_bullets(endpoint_nodes, "- None identified.")}

## Generation Validation

{validation_text}

## Suggested Next Actions

{next_actions}

## Primary Verification Commands

{markdown_bullets([f"`{command}`" for command in verification], "- No scenario-specific verification commands were listed.")}
"""
