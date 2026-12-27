"""Write the content files that each lab folder holds."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

from netops_labs.workspace.hints import build_hints_data
from netops_labs.workspace.markdown import as_list, copy_text_if_exists, write_json
from netops_labs.workspace.student_brief import build_student_brief
from netops_labs.workspace.symptoms import explain_fault_impact, observed_symptom_text
from netops_labs.workspace.topic_guidance import topic_guidance_profile
from netops_labs.workspace.topology_map import build_topology_data
from netops_labs.workspace.walkthrough import build_guided_steps_data, scenario_commands_for_guidance


def build_project_info(
    project_name: str,
    project: Dict[str, Any],
    scenario_id: str,
    scenario: Dict[str, Any],
    topology_id: str,
    host_type: str,
    catalog_path: str,
) -> Dict[str, Any]:
    return {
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


def write_content_files(
    content_dir: Path,
    scenario_id: str,
    scenario: Dict[str, Any],
    story: str,
    context_notes: str,
    steps: List[Dict[str, Any]],
    hints: List[Dict[str, Any]],
) -> None:
    """Write the scenario's own texts, each section in its own JSON file."""
    answer_obj = scenario.get("answer_key", {}) if isinstance(scenario.get("answer_key", {}), dict) else {}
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


def build_guided_practice(scenario_id: str, scenario: Dict[str, Any], steps: List[Dict[str, Any]]) -> str:
    guided_md = [f"# Guided Practice - {scenario.get('title', scenario_id)}\n"]
    for idx, step in enumerate(steps, 1):
        commands = (
            "\n".join(f"- `{command}`" for command in step.get("suggested_commands", []) if command)
            or "- No specific command required for this step."
        )
        guided_md.append(
            f"## Step {idx}: {step['title']}\n\n**Objective:** {step['objective']}\n\n{step['instructions']}\n\n### What to Look For\n\n{step.get('what_to_look_for', 'Look for operational evidence that supports or disproves your current theory.')}\n\n### Suggested Commands\n\n{commands}\n\n### Completion Criteria\n\n{step['completion_criteria']}\n"
        )
    return "\n".join(guided_md)


def copy_configs(lab_dir: Path) -> None:
    for source_name, target_name in (("starter_configs", "initial"), ("answer_key_configs", "answer_key")):
        source_dir, target_dir = lab_dir / source_name, lab_dir / "configs" / target_name
        target_dir.mkdir(parents=True, exist_ok=True)
        for source in source_dir.iterdir() if source_dir.exists() else []:
            if source.is_file():
                (target_dir / source.name).write_text(source.read_text(encoding="utf-8"), encoding="utf-8")


def copy_exports(lab_dir: Path) -> None:
    """Keep copies of the documents for people who open the folder without the app."""
    exports_dir = lab_dir / "exports"
    reports_dir = lab_dir / "reports"
    exports_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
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


def build_lab_manifest(
    project_info: Dict[str, Any], project: Dict[str, Any], node_map: Dict[str, Any]
) -> Dict[str, Any]:
    return {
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
                k: {
                    "node_id": v.get("node_id"),
                    "console": v.get("console"),
                    "console_host": v.get("console_host"),
                    "console_type": v.get("console_type"),
                }
                for k, v in node_map.items()
            },
        },
    }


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
    content_dir.mkdir(parents=True, exist_ok=True)
    copy_configs(lab_dir)

    project_info = build_project_info(
        project_name, project, scenario_id, scenario, topology_id, host_type, catalog_path
    )
    steps = build_guided_steps_data(scenario_id, scenario)
    hints = build_hints_data(scenario_id, scenario, steps)
    topology_data = build_topology_data(catalog, topology, host_type)
    write_json(content_dir / "project_info.json", project_info)
    write_content_files(content_dir, scenario_id, scenario, story, context_notes, steps, hints)
    write_json(content_dir / "topology.json", topology_data)
    write_json(lab_dir / "topology.json", topology_data)

    (lab_dir / "student_brief.md").write_text(
        build_student_brief(scenario_id, scenario, story, context_notes, requirements_text, expected_text),
        encoding="utf-8",
    )
    (lab_dir / "project_info.md").write_text(
        "# Project Info\n\n"
        + "\n".join(f"- **{k.replace('_', ' ').title()}**: `{v}`" for k, v in project_info.items() if v is not None)
        + "\n",
        encoding="utf-8",
    )
    guided_practice = build_guided_practice(scenario_id, scenario, steps)
    (lab_dir / "guided_practice.md").write_text(guided_practice, encoding="utf-8")
    (lab_dir / "first_time_walkthrough.md").write_text(guided_practice, encoding="utf-8")
    (lab_dir / "hints.md").write_text(
        "# Hints\n\n" + "\n".join(f"## {h['title']}\n\n{h['body']}\n" for h in hints), encoding="utf-8"
    )
    copy_exports(lab_dir)

    manifest = build_lab_manifest(project_info, project, node_map)
    write_json(lab_dir / "lab_manifest.json", manifest)
    write_json(lab_dir / "metadata.json", manifest)
