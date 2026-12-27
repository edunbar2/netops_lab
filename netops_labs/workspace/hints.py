"""Write progressive hints."""

from __future__ import annotations

from typing import Any, Dict, List

from netops_labs.workspace.markdown import as_list
from netops_labs.workspace.topic_guidance import topic_guidance_profile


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
