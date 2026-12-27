"""Write the content files that the desktop app reads."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from netops_labs.catalog.scenarios import is_build_lab
from netops_labs.workspace.hints import build_hints_data
from netops_labs.workspace.markdown import as_list, copy_text_if_exists, markdown_bullets, write_json
from netops_labs.workspace.symptoms import explain_fault_impact, observed_symptom_text
from netops_labs.workspace.topic_guidance import topic_guidance_profile
from netops_labs.workspace.topology_map import build_topology_data
from netops_labs.workspace.walkthrough import build_guided_steps_data, scenario_commands_for_guidance


def write_structured_workspace_content(
    lab_dir: Path,
    project_name: str,
    project: Dict[str, Any],
    scenario_id: str,
    scenario: Dict[str, Any],
    topology_id: str,
    topology: Dict[str, Any],
    catalog: Dict[str, Any],
    host_type: str,
    catalog_path: str,
    node_map: Dict[str, Any],
    requirements_text: str,
    expected_text: str,
    story: str,
    context_notes: str,
) -> None:
    content_dir = lab_dir / "content"
    exports_dir = lab_dir / "exports"
    reports_dir = lab_dir / "reports"
    for d in [
        content_dir,
        exports_dir,
        reports_dir,
        lab_dir / "configs" / "initial",
        lab_dir / "configs" / "answer_key",
    ]:
        d.mkdir(parents=True, exist_ok=True)
    for src_dir, dst_dir in [
        (lab_dir / "starter_configs", lab_dir / "configs" / "initial"),
        (lab_dir / "answer_key_configs", lab_dir / "configs" / "answer_key"),
    ]:
        if src_dir.exists():
            for source in src_dir.iterdir():
                if source.is_file():
                    (dst_dir / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
    steps = build_guided_steps_data(scenario_id, scenario)
    hints = build_hints_data(scenario_id, scenario, steps)
    topology_data = build_topology_data(catalog, topology, host_type)
    answer_obj = scenario.get("answer_key", {}) if isinstance(scenario.get("answer_key", {}), dict) else {}
    project_info = {
        "schema_version": "4.0",
        "project_name": project_name,
        "project_id": project.get("project_id"),
        "scenario_id": scenario_id,
        "title": scenario.get("title", scenario_id),
        "exam": scenario.get("exam"),
        "domain": scenario.get("domain"),
        "topic": scenario.get("topic"),
        "difficulty": scenario.get("difficulty"),
        "lab_type": scenario.get("lab_type"),
        "study_paths": scenario.get("study_paths"),
        "platforms": scenario.get("platforms"),
        "skills": scenario.get("skills"),
        "audience": scenario.get("audience"),
        "exam_alignment": scenario.get("exam_blueprints"),
        "topology_id": topology_id,
        "host_type": host_type,
        "catalog_path": catalog_path,
    }
    write_json(content_dir / "project_info.json", project_info)
    observed_symptom = observed_symptom_text(scenario)
    profile = topic_guidance_profile(scenario)
    write_json(
        content_dir / "scenario.json",
        {
            "title": scenario.get("title", scenario_id),
            "story": story,
            "what_you_are_seeing": observed_symptom,
            "approach": "Confirm the user-visible symptom, narrow the fault domain, apply a minimal fix, and verify.",
        },
    )
    write_json(
        content_dir / "requirements.json",
        {
            "requirements": as_list(scenario.get("requirements")),
            "success_criteria": as_list(scenario.get("expected_results")),
        },
    )
    write_json(
        content_dir / "observations.json",
        {
            "observed_symptoms": [observed_symptom],
            "expected_results": as_list(scenario.get("expected_results")),
            "note": "Symptoms are written from the learner's point of view. They describe what users or operators observe, not the exact configuration defect.",
        },
    )
    write_json(
        content_dir / "lab_context.json",
        {
            "context_notes_markdown": context_notes,
            "technology_model": profile.get("concept"),
            "diagnostic_flow": profile.get("flow", []),
            "verification_commands": scenario_commands_for_guidance(scenario),
        },
    )
    write_json(content_dir / "guided_steps.json", steps)
    write_json(content_dir / "hints.json", hints)
    write_json(
        content_dir / "answer_key.json",
        {
            "root_cause": answer_obj.get("root_cause", "Not documented."),
            "symptom_chain": explain_fault_impact(scenario, answer_obj.get("root_cause", "")),
            "fix_summary": answer_obj.get("fix_summary", "Not documented."),
            "faults": scenario.get("faults", []),
            "verification": as_list(answer_obj.get("verification") or scenario.get("verification")),
            "common_wrong_fixes": profile.get("wrong", []),
        },
    )
    write_json(content_dir / "topology.json", topology_data)
    write_json(lab_dir / "topology.json", topology_data)
    seeing_heading = "What Users Are Seeing"
    approach = """Work like a troubleshooter, not like someone hunting for a magic command. First prove what users are reporting, then identify the affected devices and interfaces, then inspect the smallest configuration area that could explain the observed behavior.

Make one focused change at a time and verify after each change. If you need to use hints, use them to improve your investigation path rather than to skip directly to the solution."""
    prerequisites_section = ""
    if is_build_lab(scenario):
        seeing_heading = "Your Goal"
        approach = "Follow the guided practice steps in order. Run the verification commands once before you change anything, so that you can see what each step adds, and check every step before you start the next one."
        prerequisites = as_list(scenario.get("prerequisites"))
        if prerequisites:
            prerequisites_section = f"\n\n## Before You Start\n\n{markdown_bullets(prerequisites)}\n"
    slim_brief = f"""# {scenario.get("title", scenario_id)}

## Scenario Story

{story}
{prerequisites_section}

## {seeing_heading}

{observed_symptom}


## Lab Context

{context_notes}


## Requirements

{requirements_text}


## Expected Outcome

{expected_text}


## How to Approach This Lab

{approach}
"""
    (lab_dir / "student_brief.md").write_text(slim_brief, encoding="utf-8")
    (lab_dir / "project_info.md").write_text(
        "# Project Info\n\n"
        + "\n".join(f"- **{k.replace('_', ' ').title()}**: `{v}`" for k, v in project_info.items() if v is not None)
        + "\n",
        encoding="utf-8",
    )
    guided_md = [f"# Guided Practice - {scenario.get('title', scenario_id)}\n"]
    for idx, step in enumerate(steps, 1):
        commands = (
            "\n".join(f"- `{command}`" for command in step.get("suggested_commands", []) if command)
            or "- No specific command required for this step."
        )
        guided_md.append(
            f"## Step {idx}: {step['title']}\n\n**Objective:** {step['objective']}\n\n{step['instructions']}\n\n### What to Look For\n\n{step.get('what_to_look_for', 'Look for operational evidence that supports or disproves your current theory.')}\n\n### Suggested Commands\n\n{commands}\n\n### Completion Criteria\n\n{step['completion_criteria']}\n"
        )
    (lab_dir / "guided_practice.md").write_text("\n".join(guided_md), encoding="utf-8")
    (lab_dir / "first_time_walkthrough.md").write_text("\n".join(guided_md), encoding="utf-8")
    (lab_dir / "hints.md").write_text(
        "# Hints\n\n" + "\n".join(f"## {h['title']}\n\n{h['body']}\n" for h in hints), encoding="utf-8"
    )
    for name in [
        "student_brief.md",
        "project_info.md",
        "guided_practice.md",
        "first_time_walkthrough.md",
        "hints.md",
        "requirements.md",
        "expected_results.md",
        "verification.md",
        "answer_key.md",
        "topology_map.md",
        "validation_report.md",
        "generation_summary.md",
    ]:
        copy_text_if_exists(lab_dir / name, exports_dir / name)
    for name in ["generation_summary.md", "validation_report.md"]:
        copy_text_if_exists(lab_dir / name, reports_dir / name)
    manifest = {
        "schema_version": "4.0",
        "lab_mode": "scenario",
        "project": project_info,
        "paths": {
            "content": "content/",
            "exports": "exports/",
            "reports": "reports/",
            "configs_initial": "configs/initial/",
            "configs_answer": "configs/answer_key/",
        },
        "sections": {
            "project_info": "content/project_info.json",
            "scenario": "content/scenario.json",
            "requirements": "content/requirements.json",
            "observations": "content/observations.json",
            "lab_context": "content/lab_context.json",
            "guided_steps": "content/guided_steps.json",
            "hints": "content/hints.json",
            "answer_key": "content/answer_key.json",
            "topology": "content/topology.json",
        },
        "documents": {
            "project_info": "project_info.md",
            "student_brief": "student_brief.md",
            "guided_practice": "guided_practice.md",
            "walkthrough": "first_time_walkthrough.md",
            "hints": "hints.md",
            "requirements": "requirements.md",
            "expected_results": "expected_results.md",
            "verification": "verification.md",
            "topology_map": "topology_map.md",
            "generation_summary": "generation_summary.md",
            "validation": "validation_report.md",
            "answer_key": "answer_key.md",
            "readme": "README.md",
        },
        "config_sets": {"initial": "configs/initial", "answer_key": "configs/answer_key"},
        "deployment": {
            "gns3_project_id": project.get("project_id"),
            "nodes": {
                k: {"node_id": v.get("node_id"), "console": v.get("console"), "console_host": v.get("console_host")}
                for k, v in node_map.items()
            },
        },
    }
    write_json(lab_dir / "lab_manifest.json", manifest)
    write_json(lab_dir / "metadata.json", manifest)
