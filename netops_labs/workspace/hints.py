"""Write progressive hints."""

from __future__ import annotations

from typing import Any, Dict, List

from netops_labs.workspace.markdown import as_list, markdown_bullets
from netops_labs.workspace.topic_guidance import topic_guidance_profile
from netops_labs.workspace.walkthrough import scenario_commands_for_guidance


def build_progressive_hints(scenario_id: str, scenario: Dict[str, Any]) -> str:
    supplied = [str(h) for h in scenario.get("hints", []) if h]
    title = scenario.get("title", scenario_id)
    commands = scenario_commands_for_guidance(scenario)[:8]
    command_text = markdown_bullets(
        [f"`{command}`" for command in commands],
        "- Use the verification commands listed for this lab, then inspect the relevant configuration section.",
    )
    if supplied:
        specific = "\n\n".join(f"### Hint {idx}\n\n{hint}" for idx, hint in enumerate(supplied, start=1))
    else:
        specific = "### Hint 1\n\nStart by proving the symptom from the CLI before changing anything. Compare the expected behavior in `expected_results.md` with the current operational state."
    return f"""# Progressive Hints - {title}

Use these hints gradually. The goal is to help you build the habit of proving each step instead of jumping straight to a configuration edit.

## How to Use This File

1. Read one hint.
2. Run the related verification command.
3. Write down what changed or what failed to change.
4. Only reveal the next hint when you are stuck or when your current theory does not explain the evidence.

## Scenario-Specific Hints

{specific}

## Diagnostic Command Nudge

These commands are useful starting points for this scenario. They are diagnostic, not just answer-revealing:

{command_text}

## Final Nudge Before the Answer Key

Before opening `answer_key.md`, make sure you can state three things in your own words: what is broken, why that breaks the expected behavior, and what minimal change should fix it.
"""


def build_hints_data(scenario_id: str, scenario: Dict[str, Any], steps: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    profile = topic_guidance_profile(scenario)
    supplied = as_list(scenario.get("hints"))
    defaults = [
        "Start by proving the user-visible symptom. Do not assume the named technology is the root cause yet.",
        "Use the topology map to identify the smallest set of devices and interfaces that could explain the report.",
        profile.get("concept", "Separate operational evidence from configuration assumptions."),
        "Compare the expected relationship or forwarding path with the actual state shown by focused show commands.",
        "The fix should be small enough that you can explain exactly why it resolves the reported symptom.",
    ]
    hint_bodies = supplied or defaults
    if scenario.get("walkthrough_steps"):
        # Spread the hints over the authored steps, in order.
        step_cycle = [steps[idx * len(steps) // len(hint_bodies)]["id"] for idx in range(len(hint_bodies))]
    else:
        step_cycle = [
            "confirm-symptom",
            "map-topology",
            "inspect-topic-state",
            "compare-intended-actual",
            "apply-minimal-fix",
        ]
    result = []
    for idx, body in enumerate(hint_bodies, 1):
        result.append(
            {
                "id": f"hint-{idx}",
                "step_id": step_cycle[min(idx - 1, len(step_cycle) - 1)],
                "level": idx,
                "title": f"Hint {idx}: "
                + [
                    "Start with evidence",
                    "Narrow the scope",
                    "Use the topic model",
                    "Compare intended vs actual",
                    "Strong nudge",
                ][min(idx - 1, 4)],
                "body": str(body),
            }
        )
    return result
