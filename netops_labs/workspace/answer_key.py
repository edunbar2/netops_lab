"""Write the explanations in the answer key."""

from __future__ import annotations

from typing import Any, Dict, List

from netops_labs.workspace.markdown import markdown_bullets, spaced_sections
from netops_labs.workspace.symptoms import explain_fault_impact
from netops_labs.workspace.topic_guidance import topic_guidance_profile


def build_answer_key_details(scenario: Dict[str, Any]) -> str:
    answer_key = scenario.get("answer_key", {}) if isinstance(scenario.get("answer_key", {}), dict) else {}
    faults = scenario.get("faults", []) or []
    verification = answer_key.get("verification") or scenario.get("verification", []) or []
    profile = topic_guidance_profile(scenario)

    root_cause = (
        answer_key.get("root_cause")
        or "The scenario does not provide a dedicated root-cause summary. Review the documented faults below and connect them to the reported symptom."
    )
    fix_summary = (
        answer_key.get("fix_summary")
        or "Apply the documented fault remediation below, then verify the expected results."
    )

    fault_sections: List[str] = []
    for idx, fault in enumerate(faults, start=1):
        device = fault.get("device", "unknown")
        fault_desc = fault.get("fault", "Not specified.")
        fix = fault.get("fix", "Not specified.")
        impact = explain_fault_impact(scenario, fault_desc)
        fault_sections.append(
            spaced_sections(
                f"### Fault {idx}: {device}",
                f"**What is wrong:** {fault_desc}",
                f"**Why it causes the reported symptom:** {impact}",
                f"**How to fix it:** {fix}",
                "**Why this fix is correct:** The fix restores the intended design element that the fault broke. It should be limited to the affected device, interface, protocol relationship, or policy attachment unless the lab requirements explicitly call for a broader design change.",
            )
        )

    if not fault_sections:
        fault_sections.append(
            spaced_sections(
                "### Documented Faults",
                "No explicit per-device faults are documented for this scenario. Use the root-cause and fix summary as the authoritative answer for this lab.",
            )
        )

    verify_items = [
        f"`{command}` — run this after the corrective action and compare the output against the expected behavior."
        for command in verification
    ]
    verify_text = markdown_bullets(verify_items, "- No verification commands documented.")
    expected_text = markdown_bullets(scenario.get("expected_results", []) or [], "- No expected results documented.")
    grading_text = markdown_bullets(scenario.get("grading_criteria", []) or [], "- No grading criteria documented.")
    wrong_fix_text = markdown_bullets(
        profile.get("wrong", []),
        "- Do not make broad configuration changes unless you can tie them directly to the observed symptom.",
    )
    proof_commands = markdown_bullets(
        [f"`{command}`" for command in (profile.get("commands", []) or verification)],
        "- Use the scenario verification commands and focused show commands for this technology area.",
    )

    return spaced_sections(
        "## Root Cause",
        root_cause,
        "## Why This Caused the Reported Symptoms",
        explain_fault_impact(scenario, root_cause),
        "## How to Prove It",
        "Before applying or accepting the fix, prove where the behavior diverges from the requirement. These commands are useful evidence points:",
        proof_commands,
        "## Corrective Action Summary",
        fix_summary,
        "## Detailed Fault Analysis",
        "".join(fault_sections).strip(),
        "## Common Wrong Fixes",
        wrong_fix_text,
        "## Verification Procedure",
        "After applying the fix, run the verification commands again. The point is not only that the command succeeds; the output should prove that the original user-facing symptom is gone.",
        verify_text,
        "## Expected Successful Outcomes",
        expected_text,
        "## What a Complete Fix Should Demonstrate",
        "A complete solution shows that the original symptom is gone, the relevant control-plane or data-plane state is stable, and the configuration change is limited to the actual fault. Avoid broad rewrites that mask the issue without explaining it.",
        "## Grading Criteria",
        grading_text,
        "## Configuration Reference",
        "The files in `answer_key_configs/` contain the known-good final configurations. Use them after completing the lab to compare your solution against the generated reference state.",
    )
