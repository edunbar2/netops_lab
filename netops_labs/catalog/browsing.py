"""Filter the catalog for the desktop windows."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

from netops_labs.paths import DEFAULT_CATALOG
from netops_labs.settings import read_json

DIFFICULTY_ORDER = {"intro": 1, "easy": 2, "medium": 3, "hard": 4, "capstone": 5}

STUDY_PATH_LABELS = {
    "ccna-foundations": "CCNA Foundations",
    "ccnp-enterprise": "CCNP Enterprise",
    "secure-enclave-networking": "Secure Enclave Networking",
    "rhel9-operations": "RHEL9 Operations",
    "network-troubleshooting": "Network Troubleshooting",
    "automation-netdevops": "Automation / NetDevOps",
}


def normalize_token(value: Any) -> str:
    return str(value or "").strip().lower().replace("_", "-").replace(" ", "-")


def format_label(value: Any) -> str:
    text = str(value or "").strip()
    return text.replace("_", " ").replace("-", " ").title() if text else ""


def scenario_topic_values(scenario: Dict[str, Any]) -> List[str]:
    values: List[str] = []
    if scenario.get("topic"):
        values.append(format_label(scenario.get("topic")))
    for tag in scenario.get("tags", []) or []:
        tag_token = normalize_token(tag)
        if tag_token in {
            "routing",
            "switching",
            "infrastructure",
            "automation",
            "security",
            "services",
            "wireless",
            "architecture",
            "assurance",
            "management",
        }:
            values.append(format_label(tag))
    seen: set[str] = set()
    result: List[str] = []
    for item in values:
        token = normalize_token(item)
        if token and token not in seen:
            seen.add(token)
            result.append(item)
    return result


def scenario_exam_values(scenario: Dict[str, Any]) -> List[str]:
    """Return exam labels available for secondary exam-alignment metadata."""
    values: List[str] = []
    primary = scenario.get("primary_exam")
    if primary:
        values.append(str(primary).strip().upper())
    blueprints = scenario.get("exam_blueprints") or []
    if isinstance(blueprints, str):
        blueprints = [blueprints]
    for exam in blueprints:
        if exam:
            values.append(str(exam).strip().upper())
    seen: set[str] = set()
    result: List[str] = []
    for item in values:
        token = normalize_token(item)
        if token and token not in seen:
            seen.add(token)
            result.append(item)
    return result


def normalize_study_path_label(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    token = normalize_token(text)
    return STUDY_PATH_LABELS.get(token, format_label(text))


def scenario_study_path_values(scenario: Dict[str, Any]) -> List[str]:
    """Return user-facing study path labels.

    4.0 makes study paths the primary catalog filter while preserving 3.x
    catalog compatibility. New catalogs can set study_paths directly. Older
    catalogs fall back to exam alignment.
    """
    raw_paths = scenario.get("study_paths") or []
    if isinstance(raw_paths, str):
        raw_paths = [raw_paths]
    values = [normalize_study_path_label(path) for path in raw_paths if path]

    if not values:
        exams = {normalize_token(e) for e in scenario_exam_values(scenario)}
        if "ccna" in exams:
            values.append("CCNA Foundations")
        if exams.intersection({"encor", "enarsi", "ccnp"}):
            values.append("CCNP Enterprise")

    if not values:
        tags = {normalize_token(t) for t in scenario.get("tags", []) or []}
        lab_type = normalize_token(scenario.get("lab_type", ""))
        if "security" in tags:
            values.append("Secure Enclave Networking")
        if lab_type == "troubleshoot":
            values.append("Network Troubleshooting")

    if not values:
        values.append("CCNP Enterprise")

    seen: set[str] = set()
    result: List[str] = []
    for item in values:
        token = normalize_token(item)
        if token and token not in seen:
            seen.add(token)
            result.append(item)
    return result


class CatalogStore:
    def __init__(self, catalog_path: Path = DEFAULT_CATALOG):
        self.catalog_path = catalog_path
        self.catalog: Dict[str, Any] = read_json(catalog_path)
        self.scenarios: Dict[str, Dict[str, Any]] = self.catalog.get("scenarios", {})
        self.topologies: Dict[str, Dict[str, Any]] = self.catalog.get("topologies", {})

    def all_domains(self) -> List[str]:
        return sorted({str(s.get("domain", "")) for s in self.scenarios.values() if s.get("domain")})

    def all_study_paths(self) -> List[str]:
        values: set[str] = set()
        for scenario in self.scenarios.values():
            values.update(scenario_study_path_values(scenario))
        preferred = {
            "CCNA Foundations": 1,
            "CCNP Enterprise": 2,
            "Secure Enclave Networking": 3,
            "RHEL9 Operations": 4,
            "Network Troubleshooting": 5,
            "Automation / NetDevOps": 6,
        }
        return sorted(values, key=lambda item: (preferred.get(item, 99), item))

    def all_exams(self) -> List[str]:
        values: set[str] = set()
        for scenario in self.scenarios.values():
            values.update(scenario_exam_values(scenario))
        preferred = {"ENCOR": 1, "ENARSI": 2, "CCNA": 3}
        return sorted(values, key=lambda item: (preferred.get(item, 99), item))

    def topologies_list(self) -> List[str]:
        return sorted(self.topologies.keys())

    def filtered_scenarios(
        self,
        study_path: str = "All",
        exam: str = "All",
        deployment: str = "Default",
        domain: str = "All",
        topic: str = "All",
        difficulty: str = "All",
        lab_type: str = "All",
        tag: str = "All",
        search: str = "",
    ) -> List[Tuple[str, Dict[str, Any]]]:
        search_l = search.strip().lower()
        rows: List[Tuple[str, Dict[str, Any]]] = []
        for scenario_id, scenario in self.scenarios.items():
            if study_path != "All":
                study_paths = {normalize_token(v) for v in scenario_study_path_values(scenario)}
                if normalize_token(study_path) not in study_paths:
                    continue
            if exam != "All":
                exams = {normalize_token(v) for v in scenario_exam_values(scenario)}
                if normalize_token(exam) not in exams:
                    continue
            is_legacy = bool(scenario.get("legacy_variant"))
            if deployment == "Default" and is_legacy:
                continue
            if deployment == "Legacy" and not is_legacy:
                continue
            if domain != "All" and str(scenario.get("domain")) != domain:
                continue
            if difficulty != "All" and str(scenario.get("difficulty")) != difficulty:
                continue
            if lab_type != "All" and str(scenario.get("lab_type")) != lab_type:
                continue
            if topic != "All":
                topic_tokens = {normalize_token(v) for v in scenario_topic_values(scenario)}
                if normalize_token(topic) not in topic_tokens:
                    continue
            if tag != "All":
                tags = {normalize_token(t) for t in scenario.get("tags", []) or []}
                if normalize_token(tag) not in tags:
                    continue
            if search_l:
                haystack = " ".join(
                    [
                        scenario_id,
                        str(scenario.get("title", "")),
                        str(scenario.get("symptom", "")),
                        str(scenario.get("domain", "")),
                        str(scenario.get("topic", "")),
                        " ".join(scenario_study_path_values(scenario)),
                        " ".join(scenario_exam_values(scenario)),
                        " ".join(map(str, scenario.get("tags", []) or [])),
                        " ".join(map(str, scenario.get("verification", []) or [])),
                    ]
                ).lower()
                if search_l not in haystack:
                    continue
            rows.append((scenario_id, scenario))
        return sorted(
            rows,
            key=lambda item: (
                str(item[1].get("domain", "")),
                DIFFICULTY_ORDER.get(str(item[1].get("difficulty", "")).lower(), 99),
                str(item[1].get("topic", "")),
                str(item[1].get("title", item[0])),
            ),
        )

    def option_values(self, field: str, current_filters: Dict[str, str]) -> List[str]:
        # Cascading options based on higher-level filters only.
        kwargs = dict(current_filters)
        if field == "study_path":
            kwargs.update(
                study_path="All", domain="All", topic="All", difficulty="All", lab_type="All", tag="All", search=""
            )
            values: set[str] = set()
            for _scenario_id, scenario in self.filtered_scenarios(**kwargs):
                values.update(scenario_study_path_values(scenario))
            return sorted(values)
        if field == "domain":
            kwargs.update(domain="All", topic="All", difficulty="All", lab_type="All", tag="All", search="")
            return sorted(
                {str(s.get("domain", "")) for _scenario_id, s in self.filtered_scenarios(**kwargs) if s.get("domain")}
            )
        if field == "topic":
            kwargs.update(topic="All", difficulty="All", lab_type="All", tag="All", search="")
            values: set[str] = set()
            for _scenario_id, scenario in self.filtered_scenarios(**kwargs):
                values.update(scenario_topic_values(scenario))
            return sorted(values)
        if field == "difficulty":
            kwargs.update(difficulty="All", lab_type="All", tag="All", search="")
            return sorted(
                {
                    str(s.get("difficulty"))
                    for _scenario_id, s in self.filtered_scenarios(**kwargs)
                    if s.get("difficulty")
                },
                key=lambda x: DIFFICULTY_ORDER.get(x.lower(), 99),
            )
        if field == "lab_type":
            kwargs.update(lab_type="All", tag="All", search="")
            return sorted(
                {str(s.get("lab_type")) for _scenario_id, s in self.filtered_scenarios(**kwargs) if s.get("lab_type")}
            )
        if field == "tag":
            kwargs.update(tag="All", search="")
            values: set[str] = set()
            for _scenario_id, scenario in self.filtered_scenarios(**kwargs):
                values.update(str(t) for t in scenario.get("tags", []) or [])
            return sorted(values)
        return []
