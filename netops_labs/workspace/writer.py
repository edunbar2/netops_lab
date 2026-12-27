"""Write every file of a generated lab."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Optional

from netops_labs.consoles.cisco import should_push_node
from netops_labs.consoles.endpoints import endpoint_push_driver
from netops_labs.workspace.answer_key import build_answer_key_details
from netops_labs.workspace.hints import build_progressive_hints
from netops_labs.workspace.reports import build_generation_summary, build_lab_metadata, build_validation_report
from netops_labs.workspace.structured_content import write_structured_workspace_content
from netops_labs.workspace.student_brief import build_lab_story, build_student_brief
from netops_labs.workspace.topology_map import build_topology_map
from netops_labs.workspace.walkthrough import build_scenario_context_notes, build_student_walkthrough


def write_config_files(
    lab_dir: Path,
    faulty_topology: Dict[str, Any],
    clean_configs: Dict[str, str],
    faulty_configs: Dict[str, str],
    host_type: str,
) -> None:
    """Write the starter and answer configs, and a setup script for each endpoint."""
    config_dir = lab_dir / "configs"
    clean_dir = lab_dir / "clean_configs"
    starter_dir = lab_dir / "starter_configs"
    answer_dir = lab_dir / "answer_key_configs"
    endpoint_dir = lab_dir / "endpoint_setup"
    config_dir.mkdir(parents=True, exist_ok=True)
    clean_dir.mkdir(parents=True, exist_ok=True)
    starter_dir.mkdir(parents=True, exist_ok=True)
    answer_dir.mkdir(parents=True, exist_ok=True)
    endpoint_dir.mkdir(parents=True, exist_ok=True)

    for device, config in faulty_configs.items():
        (config_dir / f"{device}.cfg").write_text(config, encoding="utf-8")
        (starter_dir / f"{device}.cfg").write_text(config, encoding="utf-8")
    for device, config in clean_configs.items():
        (clean_dir / f"{device}.cfg").write_text(config, encoding="utf-8")
        (answer_dir / f"{device}.cfg").write_text(config, encoding="utf-8")

    for node_name, node_def in faulty_topology.get("nodes", {}).items():
        if should_push_node(node_def):
            continue
        if node_name in faulty_configs:
            driver = endpoint_push_driver(node_def, host_type) or "generated"
            suffix = ".vpcs" if driver == "vpcs" else ".sh"
            (endpoint_dir / f"{node_name}{suffix}").write_text(faulty_configs[node_name], encoding="utf-8")


def build_answer_key(
    scenario_id: str, scenario: Dict[str, Any], project: Dict[str, Any], node_map: Dict[str, Any]
) -> str:
    return f"""# Answer Key - {scenario.get("title", scenario_id)}

## Scenario ID

`{scenario_id}`

{build_answer_key_details(scenario)}

## Project Metadata

```json
{json.dumps(project, indent=2)}
```

## Node Metadata

```json
{json.dumps({k: {"node_id": v.get("node_id"), "console": v.get("console"), "console_host": v.get("console_host")} for k, v in node_map.items()}, indent=2)}
```
"""


def write_lab_files(
    out_dir: Path,
    project_name: str,
    scenario_id: str,
    scenario: Dict[str, Any],
    topology_id: str,
    clean_topology: Dict[str, Any],
    faulty_topology: Dict[str, Any],
    project: Dict[str, Any],
    node_map: Dict[str, Any],
    clean_configs: Dict[str, str],
    faulty_configs: Dict[str, str],
    host_type: str,
    catalog_path: str,
    catalog: Optional[Dict[str, Any]] = None,
) -> None:
    lab_dir = out_dir / project_name
    write_config_files(lab_dir, faulty_topology, clean_configs, faulty_configs, host_type)

    verification_text = (
        "\n".join("- `" + command + "`" for command in scenario.get("verification", [])) or "- No commands listed."
    )
    grading = scenario.get("grading_criteria", [])
    grading_text = "\n".join(f"- {item}" for item in grading) or "- No grading criteria documented."

    requirements = scenario.get("requirements", [])
    requirements_text = (
        "\n".join(f"{idx}. {item}" for idx, item in enumerate(requirements, start=1))
        or "No explicit requirements listed."
    )

    hints = scenario.get("hints", [])
    hints_text = (
        "\n".join(f"{idx}. {item}" for idx, item in enumerate(hints, start=1))
        or "No hints are documented for this scenario yet."
    )

    expected = scenario.get("expected_results", [])
    expected_text = (
        "\n".join(f"- {item}" for item in expected)
        or "Use the verification commands and answer key to confirm success."
    )

    guided_steps = build_student_walkthrough(scenario)

    context_notes = build_scenario_context_notes(scenario_id, scenario)

    (lab_dir / "student_brief.md").write_text(
        build_student_brief(
            project_name,
            scenario_id,
            scenario,
            topology_id,
            clean_topology,
            catalog_path,
            requirements_text,
            hints_text,
            expected_text,
            verification_text,
            context_notes,
        ),
        encoding="utf-8",
    )

    (lab_dir / "first_time_walkthrough.md").write_text(
        f"# First-Time Walkthrough - {scenario.get('title', scenario_id)}\n\n{guided_steps}\n",
        encoding="utf-8",
    )

    (lab_dir / "answer_key.md").write_text(build_answer_key(scenario_id, scenario, project, node_map), encoding="utf-8")

    summary_args = argparse.Namespace(
        start=False, push_config=False, push_endpoints=False, verify=False, host_type=host_type
    )
    (lab_dir / "generation_summary.md").write_text(
        build_generation_summary(
            project_name, scenario_id, scenario, topology_id, lab_dir, faulty_topology, summary_args
        ),
        encoding="utf-8",
    )

    (lab_dir / "requirements.md").write_text(
        f"# Requirements - {scenario.get('title', scenario_id)}\n\n{requirements_text}\n",
        encoding="utf-8",
    )

    (lab_dir / "hints.md").write_text(
        build_progressive_hints(scenario_id, scenario),
        encoding="utf-8",
    )

    (lab_dir / "expected_results.md").write_text(
        f"# Expected Results - {scenario.get('title', scenario_id)}\n\n{expected_text}\n",
        encoding="utf-8",
    )

    verification_md = f"# Verification - {scenario.get('title', scenario_id)}\n\n{verification_text}\n"
    (lab_dir / "verification.md").write_text(verification_md, encoding="utf-8")

    (lab_dir / "grading_criteria.md").write_text(
        f"# Grading Criteria - {scenario.get('title', scenario_id)}\n\n{grading_text}\n",
        encoding="utf-8",
    )

    active_catalog = catalog or {"templates": {}}
    (lab_dir / "topology_map.md").write_text(
        build_topology_map(project_name, topology_id, active_catalog, faulty_topology, host_type),
        encoding="utf-8",
    )
    (lab_dir / "validation_report.md").write_text(
        build_validation_report(project_name, scenario_id, scenario, faulty_topology, lab_dir, faulty_configs),
        encoding="utf-8",
    )
    (lab_dir / "metadata.json").write_text(
        json.dumps(
            build_lab_metadata(
                project_name,
                project,
                scenario_id,
                scenario,
                topology_id,
                faulty_topology,
                active_catalog,
                host_type,
                node_map,
            ),
            indent=2,
        ),
        encoding="utf-8",
    )

    # 3.0 alpha1 structured workspace model. This runs after the legacy
    # markdown files are generated, then reorganizes and slims workspace content
    # while preserving export copies for users who open the folder directly.
    write_structured_workspace_content(
        lab_dir=lab_dir,
        project_name=project_name,
        project=project,
        scenario_id=scenario_id,
        scenario=scenario,
        topology_id=topology_id,
        topology=faulty_topology,
        catalog=active_catalog,
        host_type=host_type,
        catalog_path=catalog_path,
        node_map=node_map,
        requirements_text=requirements_text,
        expected_text=expected_text,
        story=build_lab_story(scenario),
        context_notes=context_notes,
    )
