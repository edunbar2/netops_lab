"""Print the steps of a guided study plan."""

from __future__ import annotations

from typing import Any, Dict

from netops_labs.catalog.scenarios import scenario_lookup_title


def list_study_plan(catalog: Dict[str, Any], plan_id: str) -> None:
    plans = catalog.get("study_plans", {})
    if plan_id not in plans:
        print(f"Study plan not found: {plan_id}")
        if plans:
            print("Available study plans:")
            for pid, plan in sorted(plans.items()):
                print(f"  {pid}: {plan.get('title', pid)}")
        raise SystemExit(1)

    plan = plans[plan_id]
    print(f"{plan.get('title', plan_id)}")
    print("=" * len(plan.get("title", plan_id)))
    if plan.get("description"):
        print(plan["description"])
        print()

    for idx, step in enumerate(plan.get("steps", []), start=1):
        print(f"{idx}. {step.get('title', 'Untitled step')}")
        print(f"   Objective: {step.get('objective', '')}")
        if step.get("scenario_ids"):
            print("   Labs:")
            for sid in step["scenario_ids"]:
                marker = ""
                if sid not in catalog.get("scenarios", {}):
                    marker = " [missing]"
                print(f"     - {sid}: {scenario_lookup_title(catalog, sid)}{marker}")
        if step.get("notes"):
            print(f"   Notes: {step['notes']}")
        print()
