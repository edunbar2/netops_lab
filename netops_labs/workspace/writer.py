"""Write every file of a generated lab."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, Optional

from netops_labs.catalog.scenarios import is_build_lab
from netops_labs.consoles.cisco import should_push_node
from netops_labs.consoles.endpoints import endpoint_push_driver
from netops_labs.workspace.answer_key import build_answer_key_details
from netops_labs.workspace.hints import build_progressive_hints
from netops_labs.workspace.reports import build_generation_summary, build_lab_metadata, build_validation_report
from netops_labs.workspace.structured_content import write_structured_workspace_content
from netops_labs.workspace.symptoms import observed_symptom_text
from netops_labs.workspace.topology_map import build_topology_map
from netops_labs.workspace.walkthrough import build_scenario_context_notes, build_student_walkthrough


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

    links = "\n".join(
        "- " + l.get("label", f"{l['a']}:{l['a_adapter']} <-> {l['b']}:{l['b_adapter']}")
        for l in clean_topology.get("links", [])
    )
    verify = "\n".join("- `" + command + "`" for command in scenario.get("verification", [])) or "- No commands listed."
    fault_text = (
        "\n".join(
            f"- Device: `{f.get('device', 'unknown')}`; Fault: {f.get('fault', 'not specified')}; Fix: {f.get('fix', 'not specified')}"
            for f in scenario.get("faults", [])
        )
        or "- No faults documented."
    )

    answer_key_obj = scenario.get("answer_key", {})
    answer_key_summary = ""
    if isinstance(answer_key_obj, dict):
        answer_key_summary = f"""## Root Cause

{answer_key_obj.get("root_cause", "Not documented.")}

## Fix Summary

{answer_key_obj.get("fix_summary", "Not documented.")}
"""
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

    lab_type = scenario.get("lab_type", "lab")
    story_action = "configuration requirements" if lab_type in {"skill-check", "build"} else "reported symptoms"
    story = (
        f"You have been assigned to investigate a {scenario.get('difficulty', 'practice')} {scenario.get('domain', 'network')} lab. "
        f"The environment has been generated in GNS3 and the initial device state represents the {story_action}. "
        f"Your job is to work from the symptom, requirements, and verification data to produce a stable, supportable network state."
    )

    guided_steps = build_student_walkthrough(scenario)

    if is_build_lab(scenario):
        story = (
            f"This is a guided configuration lab at {scenario.get('difficulty', 'practice')} level. "
            "The environment starts without the finished configuration that the requirements describe. "
            "Follow the guided steps to complete it, and prove each requirement with the verification commands."
        )

    context_notes = build_scenario_context_notes(scenario_id, scenario)

    first_time_guide = f"""This walkthrough is intentionally procedural rather than answer-oriented. Think of it as a mentor sitting next to you and asking, “What do you know, how do you know it, and what would you check next?” It should help you build the troubleshooting path without giving away the exact answer.

{context_notes}

## Suggested Order for New Users

1. Read `student_brief.md` once without opening the answer key. You are looking for the symptom, the expected behavior, and the rough technology area.
2. Open `requirements.md` and `expected_results.md`. Translate each expected result into something you can prove from a device CLI.
3. Run the commands in `verification.md` before changing anything. Save or copy the broken-state output if you want to compare it later.
4. Use the guided steps below to narrow the fault domain. Work from broad state, then neighbor/session/interface state, then specific configuration.
5. Make one small, defensible fix at a time. After each change, re-run the relevant verification command instead of changing several things at once.
6. Use `hints.md` only after your first independent pass. Hints are meant to nudge your investigation, not replace it.
7. Open `answer_key.md` only after you can explain what is wrong and why your fix should work.
8. Compare against `answer_key_configs/` as the final reference. Treat those files as a grading reference, not as the starting point."""

    brief = f"""# {scenario.get("title", scenario_id)}

## Scenario ID

`{scenario_id}`

## Project

`{project_name}`

## Scenario Story

{story}

## What You Are Seeing

{observed_symptom_text(scenario)}

## How to Approach This Lab

Treat the symptom as a clue, not as the answer. First prove what is broken, then decide whether the failure is likely control-plane, data-plane, addressing, policy, or endpoint related. The walkthrough gives you a safe path through that process without immediately revealing the fix.

## Metadata

- Topology: `{topology_id}`
- Domain: {scenario.get("domain", "Unknown")}
- Topic: {scenario.get("topic", "Unknown")}
- Difficulty: {scenario.get("difficulty", "Unknown")}
- Lab type: {scenario.get("lab_type", "Unknown")}
- Catalog: `{catalog_path}`

## Requirements

{requirements_text}

## Guided Troubleshooting Walkthrough

{guided_steps}

## Hints

{hints_text}

## Expected Results

{expected_text}

## Topology Links

{links}

## Suggested Verification

{verify}

## Generated Files

- `starter_configs/`: Starter configs intended for the learner.
- `answer_key_configs/`: Known-good answer configs.
- `endpoint_setup/`: Endpoint setup artifacts.
- `requirements.md`: Requirement summary.
- `hints.md`: Hints if you need a nudge.
- `expected_results.md`: Success indicators.
- `verification.md`: Suggested verification commands.
- `first_time_walkthrough.md`: Procedural troubleshooting walkthrough that does not reveal the answer.
- `grading_criteria.md`: Skill-check grading criteria where applicable.
- `answer_key.md`: Root cause, fix summary, and verification guidance.
- `generation_summary.md`: What was generated, automation settings used, and next steps.

## First-Time or Stuck Walkthrough

{first_time_guide}

## Notes

- Start with the student brief, requirements, and starter configs.
- Do not open the answer key until you have isolated the issue or completed the skill check.
- If endpoint auto-push was not used or did not complete, apply the files in `endpoint_setup/` manually.
"""
    (lab_dir / "student_brief.md").write_text(brief, encoding="utf-8")

    (lab_dir / "first_time_walkthrough.md").write_text(
        f"# First-Time Walkthrough - {scenario.get('title', scenario_id)}\n\n{guided_steps}\n",
        encoding="utf-8",
    )

    answer_details = build_answer_key_details(scenario)

    answer = f"""# Answer Key - {scenario.get("title", scenario_id)}

## Scenario ID

`{scenario_id}`

{answer_details}

## Project Metadata

```json
{json.dumps(project, indent=2)}
```

## Node Metadata

```json
{json.dumps({k: {"node_id": v.get("node_id"), "console": v.get("console"), "console_host": v.get("console_host")} for k, v in node_map.items()}, indent=2)}
```
"""
    (lab_dir / "answer_key.md").write_text(answer, encoding="utf-8")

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

    verification_md = f"# Verification - {scenario.get('title', scenario_id)}\n\n{verify}\n"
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
        story=story,
        context_notes=context_notes,
    )
