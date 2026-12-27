"""Write the student walkthrough and guided steps."""

from __future__ import annotations

from typing import Any, Dict, List, Set

from netops_labs.catalog.scenarios import is_build_lab
from netops_labs.workspace.markdown import as_list, markdown_bullets
from netops_labs.workspace.symptoms import learner_visible_symptom
from netops_labs.workspace.topic_guidance import topic_guidance_profile
from netops_labs.workspace.topics import diagnostic_focus_blocks


def build_student_walkthrough(scenario: Dict[str, Any]) -> str:
    verification = scenario.get("verification", []) or []
    verify_text = markdown_bullets(
        [f"`{command}`" for command in verification],
        "- Use the commands listed in `verification.md`, then add relevant `show running-config` checks for the affected feature.",
    )

    return f"""This walkthrough is meant to teach the troubleshooting process without giving away the answer.

## 1. Establish the expected behavior

Read the symptom, requirements, expected results, and topology links. Write down what should be true when the lab is fixed: which neighbors should form, which routes or VLANs should exist, which services should work, and which traffic should pass.

## 2. Confirm the failure before changing anything

Run the listed verification commands first and save the output in your notes:

{verify_text}

Do not start by pasting configuration. First prove what is currently broken.

## 3. Scope the problem

Classify the issue as one or more of the following:

- Physical or interface state
- Layer 2/VLAN/trunking
- Layer 3 addressing or routing
- Control-plane adjacency or protocol configuration
- Policy, filtering, security, or QoS
- Management-plane or automation prerequisites

Use the scope to decide which devices and interfaces deserve attention.

## 4. Inspect configuration only after observing state

After the operational commands show where the behavior diverges from the requirement, inspect the relevant running configuration. Prefer focused commands such as `show running-config interface ...`, `show running-config | section ...`, or protocol-specific show commands instead of reading the whole config from top to bottom.

{diagnostic_focus_blocks(scenario)}

## 5. Make the smallest defensible change

Change only the configuration needed to satisfy the requirement. After each change, re-run the same verification command that proved the failure. If the output improves, continue. If it does not, revert or re-check your assumption.

## 6. Prove the fix

A lab is not complete when the command is entered; it is complete when the expected operational state is visible. Confirm the expected results, then optionally compare your finished configuration with `answer_key_configs/`.

## 7. Use the answer key correctly

Open `answer_key.md` only after you have isolated the likely fault or completed the skill check. Use it to compare reasoning, not just to copy commands."""


def scenario_commands_for_guidance(scenario: Dict[str, Any]) -> List[str]:
    commands: List[str] = []
    commands.extend(str(command) for command in scenario.get("verification", []) if command)
    answer_key = scenario.get("answer_key", {}) if isinstance(scenario.get("answer_key", {}), dict) else {}
    commands.extend(str(command) for command in answer_key.get("verification", []) if command)
    seen: Set[str] = set()
    result: List[str] = []
    for command in commands:
        if command not in seen:
            seen.add(command)
            result.append(command)
    return result


def build_scenario_context_notes(scenario_id: str, scenario: Dict[str, Any]) -> str:
    tags = ", ".join(scenario.get("tags", []) or []) or "No detailed tags supplied."
    requirements = markdown_bullets(
        scenario.get("requirements", []) or [],
        "- No explicit requirements were listed; work from the symptom, topology, and expected results.",
    )
    expected = markdown_bullets(
        scenario.get("expected_results", []) or [],
        "- No explicit expected result was listed; use the verification section and answer key after you finish.",
    )
    commands = markdown_bullets(
        [f"`{command}`" for command in scenario_commands_for_guidance(scenario)],
        "- No scenario-specific verification commands were listed.",
    )
    intro = "This lab is meant to be approached like a real troubleshooting ticket. Start by proving the symptom, then narrow the fault domain before changing configuration. Avoid jumping straight into the answer key: the goal is to build a repeatable diagnostic process you can use on an unfamiliar network."
    if is_build_lab(scenario):
        intro = "This is a configuration lab. Work through the guided steps in order, and check the result of each step before starting the next one. Use the answer key to compare your finished configuration, not as a starting point."
    return f"""## Lab Context

{intro}

- Scenario ID: `{scenario_id}`
- Domain: {scenario.get("domain", "Unknown")}
- Topic: {scenario.get("topic", "Unknown")}
- Difficulty: {scenario.get("difficulty", "Unknown")}
- Lab type: {scenario.get("lab_type", "Unknown")}
- Tags: {tags}

## Requirements or Success Criteria

{requirements}

## Expected End State

{expected}

## Useful Commands to Start With

{commands}
"""


def build_authored_steps_data(scenario: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Convert a scenario's written `walkthrough_steps` to guided steps.

    A step is either plain text or an object with `title`, `instructions`,
    `commands`, `devices` and `done_when`.
    """
    goal = learner_visible_symptom(scenario)
    steps: List[Dict[str, Any]] = []
    for idx, raw in enumerate(scenario.get("walkthrough_steps") or [], start=1):
        step = raw if isinstance(raw, dict) else {"title": str(raw).rstrip("."), "instructions": str(raw)}
        done_when = str(step.get("done_when") or "The result of this step matches the lab requirements.")
        steps.append(
            {
                "id": f"build-step-{idx}",
                "title": str(step.get("title") or f"Step {idx}"),
                "objective": str(step.get("objective") or goal),
                "instructions": str(step.get("instructions") or ""),
                "what_to_look_for": done_when,
                "suggested_commands": as_list(step.get("commands")),
                "related_devices": as_list(step.get("devices")),
                "completion_criteria": done_when,
            }
        )
    return steps


def build_guided_steps_data(scenario_id: str, scenario: Dict[str, Any]) -> List[Dict[str, Any]]:
    if scenario.get("walkthrough_steps"):
        return build_authored_steps_data(scenario)

    commands = scenario_commands_for_guidance(scenario)
    profile = topic_guidance_profile(scenario)
    profile_commands = profile.get("commands", [])
    combined_commands: List[str] = []
    for command in list(profile_commands) + list(commands):
        if command and command not in combined_commands:
            combined_commands.append(str(command))

    return [
        {
            "id": "understand-scenario",
            "title": "Understand the ticket",
            "objective": "Build a plain-language picture of what users are experiencing and what the network is supposed to do.",
            "instructions": "Read the Scenario Brief, Requirements, and Observed Symptoms. Do not treat the symptom as the named root cause. Treat it as the user-facing problem that your troubleshooting must explain.",
            "what_to_look_for": "Identify the affected service, path, users, VLAN, routing relationship, or management function before opening configuration.",
            "suggested_commands": [],
            "related_devices": [],
            "completion_criteria": "You can summarize the user-visible problem and the expected behavior in your own words.",
        },
        {
            "id": "confirm-symptom",
            "title": "Confirm the symptom from device state",
            "objective": "Prove the reported behavior from the CLI before making any change.",
            "instructions": "Use operational commands to observe the broken state. This step is about evidence, not configuration edits.",
            "what_to_look_for": "Look for a neighbor that is not formed, a route that is missing, a VLAN/path that is not forwarding, a policy counter that is not matching, or endpoint behavior that does not meet the requirement.",
            "suggested_commands": combined_commands[:5],
            "related_devices": [],
            "completion_criteria": "You have CLI evidence that matches the reported symptom.",
        },
        {
            "id": "map-topology",
            "title": "Map the affected topology",
            "objective": "Tie the symptom to specific devices, links, interfaces, and protocol relationships.",
            "instructions": "Use the topology view and topology table to identify the path or relationship that must work for the requirement to pass.",
            "what_to_look_for": "Focus on the devices and links that sit between the user-visible symptom and the expected outcome. Ignore unrelated nodes until evidence brings them into scope.",
            "suggested_commands": ["show ip interface brief", "show interfaces description"],
            "related_devices": [],
            "completion_criteria": "You know which devices, interfaces, and relationships are in scope.",
        },
        {
            "id": "inspect-topic-state",
            "title": "Inspect the relevant control/data plane",
            "objective": profile.get("concept", "Narrow the likely fault domain using protocol and interface state."),
            "instructions": "Follow the technology-specific diagnostic flow for this topic before reading configuration line by line.",
            "what_to_look_for": " ".join(profile.get("flow", [])),
            "suggested_commands": combined_commands[:8],
            "related_devices": [],
            "completion_criteria": "You can state whether the failure is most likely reachability, adjacency/control-plane, Layer 2 forwarding, policy, addressing, or service enablement.",
        },
        {
            "id": "compare-intended-actual",
            "title": "Compare intended state to actual configuration",
            "objective": "Find the smallest configuration mismatch that explains the observed symptom.",
            "instructions": "Inspect focused configuration sections only after operational state points you there. Do not rewrite broad sections of config just because they look unfamiliar.",
            "what_to_look_for": "Compare the requirement, topology, interface role, protocol relationship, and policy attachment against the actual running configuration.",
            "suggested_commands": [
                "show running-config interface",
                "show running-config | section router",
                "show running-config | include access-list|route-map|neighbor|network|standby|channel-group",
            ],
            "related_devices": [],
            "completion_criteria": "You have a specific theory for what is wrong and why it explains the symptom.",
        },
        {
            "id": "apply-minimal-fix",
            "title": "Apply the smallest defensible fix",
            "objective": "Correct the root cause while preserving the intended design.",
            "instructions": "Make one targeted change, then stop. Avoid broad cleanups or design changes unless the lab explicitly requires them.",
            "what_to_look_for": "The fix should directly address the mismatch you identified, not merely work around the symptom.",
            "suggested_commands": [],
            "related_devices": [],
            "completion_criteria": "Your change directly addresses the suspected root cause and does not modify unrelated behavior.",
        },
        {
            "id": "verify-result",
            "title": "Verify the result",
            "objective": "Prove that the original user-visible problem is gone.",
            "instructions": "Re-run the commands that proved the failure and compare the new state against the requirements and expected results.",
            "what_to_look_for": "The expected operational state should now be visible: neighbors formed, routes installed, traffic permitted, clients addressed, policies matching, or services reachable as appropriate.",
            "suggested_commands": combined_commands[:8],
            "related_devices": [],
            "completion_criteria": "The expected behavior is visible and the original symptom is no longer present.",
        },
        {
            "id": "review-answer-key",
            "title": "Review the answer key for understanding",
            "objective": "Use the answer key to validate your reasoning, not just to copy a command.",
            "instructions": "After you finish or get stuck, read the answer key as an explanation: what happened, why it caused the symptom, how to prove it, and why the fix is correct.",
            "what_to_look_for": "Compare the answer key reasoning against your own notes. Pay attention to common wrong fixes and any verification step you missed.",
            "suggested_commands": [],
            "related_devices": [],
            "completion_criteria": "You can explain the root cause, symptom chain, fix, and verification procedure without reading the answer key aloud.",
        },
    ]
