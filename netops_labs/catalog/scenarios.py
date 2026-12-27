"""Select scenarios and describe how they relate to each other."""

from __future__ import annotations

import argparse
import random
import sys
from typing import Any, Dict, Optional, Tuple


def filter_scenarios(catalog: Dict[str, Any], args: argparse.Namespace) -> Dict[str, Dict[str, Any]]:
    result = {}
    exam_filter = getattr(args, "exam", None)
    for scenario_id, s in catalog["scenarios"].items():
        if exam_filter:
            scenario_exams = [str(e).lower() for e in s.get("exam_blueprints", [])]
            if exam_filter.lower() not in scenario_exams:
                continue
        if args.domain and s.get("domain", "").lower() != args.domain.lower():
            continue
        if args.topic and s.get("topic", "").lower() != args.topic.lower():
            continue
        if args.difficulty and s.get("difficulty", "").lower() != args.difficulty.lower():
            continue
        if args.topology and s.get("topology", "").lower() != args.topology.lower():
            continue
        result[scenario_id] = s
    return result


def topologies_for_exam(catalog: Dict[str, Any], exam: Optional[str]) -> Dict[str, Dict[str, Any]]:
    """Return topologies relevant to an exam.

    Exam relevance is scenario-driven: a topology is included when at least one
    scenario using that topology has the requested exam in exam_blueprints.
    If exam is omitted, all topologies are returned.
    """
    if not exam:
        return dict(catalog["topologies"])

    exam_lower = exam.lower()
    matching_topology_ids = {
        scenario.get("topology")
        for scenario in catalog["scenarios"].values()
        if exam_lower in [str(e).lower() for e in scenario.get("exam_blueprints", [])]
    }
    return {
        topology_id: topology
        for topology_id, topology in catalog["topologies"].items()
        if topology_id in matching_topology_ids
    }


def topology_exam_summary(catalog: Dict[str, Any], topology_id: str) -> str:
    exams = sorted(
        {
            exam
            for scenario in catalog["scenarios"].values()
            if scenario.get("topology") == topology_id
            for exam in scenario.get("exam_blueprints", [])
        }
    )
    return ",".join(exams)


def topology_scenario_count(catalog: Dict[str, Any], topology_id: str, exam: Optional[str]) -> int:
    exam_lower = exam.lower() if exam else None
    count = 0
    for scenario in catalog["scenarios"].values():
        if scenario.get("topology") != topology_id:
            continue
        if exam_lower and exam_lower not in [str(e).lower() for e in scenario.get("exam_blueprints", [])]:
            continue
        count += 1
    return count


def is_legacy_scenario(scenario_id: str, scenario: Dict[str, Any]) -> bool:
    return bool(scenario.get("legacy_variant")) or scenario_id.endswith("_iosv")


def scenario_concept_id(scenario_id: str, scenario: Dict[str, Any]) -> str:
    if scenario_id.endswith("_iosv"):
        return scenario_id[:-5]
    return str(scenario.get("concept_id", scenario_id))


def unique_scenario_count(catalog: Dict[str, Any], exam: Optional[str] = None, domain: Optional[str] = None) -> int:
    exam_lower = exam.lower() if exam else None
    domain_lower = domain.lower() if domain else None
    concepts = set()
    for scenario_id, scenario in catalog["scenarios"].items():
        if exam_lower and exam_lower not in [str(e).lower() for e in scenario.get("exam_blueprints", [])]:
            continue
        if domain_lower and str(scenario.get("domain", "")).lower() != domain_lower:
            continue
        concepts.add(scenario_concept_id(scenario_id, scenario))
    return len(concepts)


def choose_scenario(catalog: Dict[str, Any], args: argparse.Namespace) -> Tuple[str, Dict[str, Any]]:
    filtered = filter_scenarios(catalog, args)

    if args.scenario == "random":
        if not filtered:
            print("No scenarios matched the requested filters.", file=sys.stderr)
            raise SystemExit(2)
        scenario_id = random.choice(list(filtered.keys()))
        return scenario_id, filtered[scenario_id]

    if args.scenario not in catalog["scenarios"]:
        print(f"Unknown scenario: {args.scenario}", file=sys.stderr)
        print("Use --list-scenarios to see valid IDs.", file=sys.stderr)
        raise SystemExit(2)

    if args.domain or args.topic or args.difficulty or args.topology:
        if args.scenario not in filtered:
            print(f"Scenario {args.scenario!r} does not match the requested filters.", file=sys.stderr)
            raise SystemExit(2)

    return args.scenario, catalog["scenarios"][args.scenario]


def is_build_lab(scenario: Dict[str, Any]) -> bool:
    return scenario.get("lab_type") == "build"


def scenario_lookup_title(catalog: Dict[str, Any], scenario_id: str) -> str:
    scenario = catalog.get("scenarios", {}).get(scenario_id, {})
    return scenario.get("title", scenario_id)


def catalog_unique_concepts(
    catalog: Dict[str, Any], exam: Optional[str] = None, domain: Optional[str] = None
) -> Dict[str, Dict[str, Any]]:
    exam_lower = exam.lower() if exam else None
    domain_lower = domain.lower() if domain else None
    concepts: Dict[str, Dict[str, Any]] = {}

    for scenario_id, scenario in catalog["scenarios"].items():
        if exam_lower and exam_lower not in [str(e).lower() for e in scenario.get("exam_blueprints", [])]:
            continue
        if domain_lower and str(scenario.get("domain", "")).lower() != domain_lower:
            continue

        concept_id = scenario_concept_id(scenario_id, scenario)
        # Prefer non-legacy/non-fallback scenario as the display representative.
        if concept_id not in concepts or is_legacy_scenario(scenario_id, scenario):
            concepts.setdefault(concept_id, {"id": scenario_id, "scenario": scenario})
        if concept_id in concepts and not is_legacy_scenario(scenario_id, scenario):
            concepts[concept_id] = {"id": scenario_id, "scenario": scenario}

    return concepts
