"""Write the student brief, the first document a learner reads."""

from __future__ import annotations

from typing import Any, Dict

from netops_labs.catalog.scenarios import is_build_lab
from netops_labs.workspace.markdown import as_list, markdown_bullets
from netops_labs.workspace.symptoms import observed_symptom_text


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


def build_student_brief(
    scenario_id: str,
    scenario: Dict[str, Any],
    story: str,
    context_notes: str,
    requirements_text: str,
    expected_text: str,
) -> str:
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
    return f"""# {scenario.get("title", scenario_id)}

## Scenario Story

{story}
{prerequisites_section}

## {seeing_heading}

{observed_symptom_text(scenario)}


## Lab Context

{context_notes}


## Requirements

{requirements_text}


## Expected Outcome

{expected_text}


## How to Approach This Lab

{approach}
"""
