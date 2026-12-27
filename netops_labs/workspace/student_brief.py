"""Write the student brief, the first document a learner reads."""

from __future__ import annotations

from typing import Any, Dict

from netops_labs.catalog.scenarios import is_build_lab
from netops_labs.workspace.symptoms import observed_symptom_text
from netops_labs.workspace.walkthrough import build_student_walkthrough


def build_lab_story(scenario: Dict[str, Any]) -> str:
    if is_build_lab(scenario):
        return (
            f"This is a guided configuration lab at {scenario.get('difficulty', 'practice')} level. "
            "The environment starts without the finished configuration that the requirements describe. "
            "Follow the guided steps to complete it, and prove each requirement with the verification commands."
        )

    lab_type = scenario.get("lab_type", "lab")
    story_action = "configuration requirements" if lab_type in {"skill-check", "build"} else "reported symptoms"
    return (
        f"You have been assigned to investigate a {scenario.get('difficulty', 'practice')} {scenario.get('domain', 'network')} lab. "
        f"The environment has been generated in GNS3 and the initial device state represents the {story_action}. "
        f"Your job is to work from the symptom, requirements, and verification data to produce a stable, supportable network state."
    )


def build_first_time_guide(context_notes: str) -> str:
    return f"""This walkthrough is intentionally procedural rather than answer-oriented. Think of it as a mentor sitting next to you and asking, “What do you know, how do you know it, and what would you check next?” It should help you build the troubleshooting path without giving away the exact answer.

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


def build_student_brief(
    project_name: str,
    scenario_id: str,
    scenario: Dict[str, Any],
    topology_id: str,
    topology: Dict[str, Any],
    catalog_path: str,
    requirements_text: str,
    hints_text: str,
    expected_text: str,
    verification_text: str,
    context_notes: str,
) -> str:
    links = "\n".join(
        "- " + link.get("label", f"{link['a']}:{link['a_adapter']} <-> {link['b']}:{link['b_adapter']}")
        for link in topology.get("links", [])
    )
    return f"""# {scenario.get("title", scenario_id)}

## Scenario ID

`{scenario_id}`

## Project

`{project_name}`

## Scenario Story

{build_lab_story(scenario)}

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

{build_student_walkthrough(scenario)}

## Hints

{hints_text}

## Expected Results

{expected_text}

## Topology Links

{links}

## Suggested Verification

{verification_text}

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

{build_first_time_guide(context_notes)}

## Notes

- Start with the student brief, requirements, and starter configs.
- Do not open the answer key until you have isolated the issue or completed the skill check.
- If endpoint auto-push was not used or did not complete, apply the files in `endpoint_setup/` manually.
"""
