"""Check the catalog for missing or inconsistent lab content."""

from __future__ import annotations

from typing import Any, Dict, List

from netops_labs.catalog.scenarios import is_legacy_scenario, scenario_concept_id


def validate_catalog_qa(catalog: Dict[str, Any]) -> Dict[str, Any]:
    policy = catalog.get("qa_policy", {})
    required = policy.get(
        "required_fields",
        [
            "title",
            "topology",
            "exam_blueprints",
            "domain",
            "topic",
            "difficulty",
            "lab_type",
            "symptom",
            "faults",
            "verification",
            "hints",
            "expected_results",
            "answer_key",
            "concept_id",
        ],
    )
    skill_required = policy.get("skill_check_required_fields", ["requirements", "grading_criteria"])

    issues: List[Dict[str, str]] = []
    concept_ids: Dict[str, List[str]] = {}
    topology_ids = set(catalog.get("topologies", {}).keys())

    for sid, scenario in catalog.get("scenarios", {}).items():
        cid = scenario_concept_id(sid, scenario)
        concept_ids.setdefault(cid, []).append(sid)

        for field in required:
            value = scenario.get(field)
            if value is None or value == "" or value == [] or value == {}:
                issues.append(
                    {
                        "severity": "error",
                        "scenario": sid,
                        "field": field,
                        "message": "Missing or empty required QA field",
                    }
                )

        topology = scenario.get("topology")
        if topology and topology not in topology_ids:
            issues.append(
                {"severity": "error", "scenario": sid, "field": "topology", "message": f"Unknown topology {topology}"}
            )

        if scenario.get("lab_type") == "skill-check":
            for field in skill_required:
                value = scenario.get(field)
                if value is None or value == "" or value == [] or value == {}:
                    issues.append(
                        {
                            "severity": "error",
                            "scenario": sid,
                            "field": field,
                            "message": "Missing skill-check QA field",
                        }
                    )

        answer_key = scenario.get("answer_key", {})
        if not isinstance(answer_key, dict):
            issues.append(
                {"severity": "error", "scenario": sid, "field": "answer_key", "message": "answer_key must be an object"}
            )
        else:
            for field in ["root_cause", "fix_summary", "verification"]:
                value = answer_key.get(field)
                if value is None or value == "" or value == []:
                    issues.append(
                        {
                            "severity": "warning",
                            "scenario": sid,
                            "field": f"answer_key.{field}",
                            "message": "Answer key field is missing or empty",
                        }
                    )

    duplicate_concepts = {cid: ids for cid, ids in concept_ids.items() if len(ids) > 1}
    expected_variant_duplicates = 0
    unexpected_duplicate_groups = {}
    for cid, ids in duplicate_concepts.items():
        non_variants = [sid for sid in ids if not is_legacy_scenario(sid, catalog["scenarios"].get(sid, {}))]
        if len(non_variants) <= 1:
            expected_variant_duplicates += 1
        else:
            unexpected_duplicate_groups[cid] = ids
            issues.append(
                {
                    "severity": "warning",
                    "scenario": ",".join(ids),
                    "field": "concept_id",
                    "message": f"Multiple non-variant scenarios share concept_id {cid}",
                }
            )

    return {
        "scenario_entries": len(catalog.get("scenarios", {})),
        "unique_concepts": len(concept_ids),
        "issue_count": len(issues),
        "error_count": sum(1 for issue in issues if issue["severity"] == "error"),
        "warning_count": sum(1 for issue in issues if issue["severity"] == "warning"),
        "issues": issues,
        "expected_variant_duplicate_groups": expected_variant_duplicates,
        "unexpected_duplicate_groups": unexpected_duplicate_groups,
    }


def print_qa_report(catalog: Dict[str, Any]) -> None:
    report = validate_catalog_qa(catalog)
    print("Catalog QA Report")
    print("=================")
    print(f"Scenario entries: {report['scenario_entries']}")
    print(f"Unique concepts:  {report['unique_concepts']}")
    print(f"Issues:           {report['issue_count']}")
    print(f"Errors:           {report['error_count']}")
    print(f"Warnings:         {report['warning_count']}")
    print(f"Expected variant duplicate groups: {report['expected_variant_duplicate_groups']}")
    print()

    if not report["issues"]:
        print("No QA issues found.")
        return

    print("Issues:")
    for issue in report["issues"][:200]:
        print(f"- [{issue['severity']}] {issue['scenario']} :: {issue['field']} :: {issue['message']}")
    if len(report["issues"]) > 200:
        print(f"... {len(report['issues']) - 200} additional issues omitted.")
