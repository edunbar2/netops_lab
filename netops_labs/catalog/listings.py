"""Print catalog contents for the command line."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List, Tuple

from netops_labs.catalog.scenarios import (
    catalog_unique_concepts,
    filter_scenarios,
    is_legacy_scenario,
    scenario_concept_id,
    topologies_for_exam,
    topology_exam_summary,
    topology_scenario_count,
    unique_scenario_count,
)


def list_table(rows: List[Tuple[str, ...]], headers: Tuple[str, ...]) -> None:
    if not rows:
        print("No entries matched.")
        return
    widths = [max(len(str(row[i])) for row in rows + [headers]) for i in range(len(headers))]
    print("  ".join(headers[i].ljust(widths[i]) for i in range(len(headers))))
    print("  ".join("-" * widths[i] for i in range(len(headers))))
    for row in rows:
        print("  ".join(str(row[i]).ljust(widths[i]) for i in range(len(headers))))


def list_scenarios(catalog: Dict[str, Any], args: argparse.Namespace) -> None:
    rows = []
    for scenario_id, s in sorted(filter_scenarios(catalog, args).items()):
        rows.append(
            (
                scenario_id,
                scenario_concept_id(scenario_id, s),
                "yes" if is_legacy_scenario(scenario_id, s) else "no",
                ",".join(s.get("exam_blueprints", [])),
                s.get("topology", ""),
                s.get("domain", ""),
                s.get("topic", ""),
                s.get("difficulty", ""),
                s.get("title", ""),
            )
        )
    list_table(rows, ("ID", "Concept", "Legacy", "Exams", "Topology", "Domain", "Topic", "Difficulty", "Title"))


def list_topologies(catalog: Dict[str, Any], args: argparse.Namespace) -> None:
    rows = []
    topologies = topologies_for_exam(catalog, getattr(args, "exam", None))
    for topology_id, t in sorted(topologies.items()):
        rows.append(
            (
                topology_id,
                topology_exam_summary(catalog, topology_id),
                str(topology_scenario_count(catalog, topology_id, getattr(args, "exam", None))),
                str(len(t.get("nodes", {}))),
                str(len(t.get("links", []))),
                t.get("description", ""),
            )
        )
    list_table(rows, ("ID", "Exams", "Scenarios", "Nodes", "Links", "Description"))


def list_templates(catalog: Dict[str, Any]) -> None:
    rows = []
    for topology_id, t in sorted(catalog["templates"].items()):
        rows.append(
            (
                topology_id,
                t.get("name", ""),
                t.get("template_type", ""),
                t.get("template_id", ""),
                t.get("create_mode", "template"),
            )
        )
    list_table(rows, ("Key", "Name", "Type", "Template ID", "Create Mode"))


def list_config_templates(template_dirs: List[Path]) -> None:
    found = []
    for d in template_dirs:
        for p in sorted(d.glob("*.j2")):
            found.append((p.name, str(p.parent)))
    list_table(found, ("Template", "Directory"))


def show_coverage_summary(catalog: Dict[str, Any]) -> None:
    concepts = catalog_unique_concepts(catalog)
    print(f"Templates: {len(catalog['templates'])}")
    print(f"Topologies: {len(catalog['topologies'])}")
    print(f"Scenario entries: {len(catalog['scenarios'])}")
    print(f"Unique lab concepts: {len(concepts)}")
    print()

    domain_counts: Dict[str, int] = {}
    topic_counts: Dict[str, int] = {}
    difficulty_counts: Dict[str, int] = {}
    for item in concepts.values():
        s = item["scenario"]
        domain_counts[s.get("domain", "Unspecified")] = domain_counts.get(s.get("domain", "Unspecified"), 0) + 1
        topic_counts[s.get("topic", "Unspecified")] = topic_counts.get(s.get("topic", "Unspecified"), 0) + 1
        difficulty_counts[s.get("difficulty", "Unspecified")] = (
            difficulty_counts.get(s.get("difficulty", "Unspecified"), 0) + 1
        )

    print("Unique concepts by domain:")
    for key, value in sorted(domain_counts.items(), key=lambda kv: (-kv[1], kv[0])):
        print(f"  {key}: {value}")

    print()
    print("Unique concepts by difficulty:")
    for key, value in sorted(difficulty_counts.items(), key=lambda kv: kv[0]):
        print(f"  {key}: {value}")

    print()
    print("Top topics by unique concept count:")
    for key, value in sorted(topic_counts.items(), key=lambda kv: (-kv[1], kv[0]))[:20]:
        print(f"  {key}: {value}")

    plans = catalog.get("study_plans", {})
    if plans:
        print()
        print("Study plans:")
        for plan_id, plan in sorted(plans.items()):
            print(f"  {plan_id}: {plan.get('title', plan_id)} ({len(plan.get('steps', []))} steps)")


def show_catalog_statistics(catalog: Dict[str, Any]) -> None:
    total_entries = len(catalog["scenarios"])
    unique_concepts = unique_scenario_count(catalog)
    print(f"Templates: {len(catalog['templates'])}")
    print(f"Topologies: {len(catalog['topologies'])}")
    print(f"Scenario entries: {total_entries}")
    print(f"Unique lab concepts: {unique_concepts}")
    print(f"Legacy duplicate entries: {total_entries - unique_concepts}")
    exams = sorted({e for s in catalog["scenarios"].values() for e in s.get("exam_blueprints", [])})
    for exam in exams:
        entries = sum(1 for s in catalog["scenarios"].values() if exam in s.get("exam_blueprints", []))
        print(f"{exam} scenario entries: {entries}")
        print(f"{exam} unique lab concepts: {unique_scenario_count(catalog, exam=exam)}")
