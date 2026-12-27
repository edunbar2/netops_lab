#!/usr/bin/env python3
"""Check that two copies of the app behave the same.

Runs the same commands in both copies against a stand-in GNS3 server and
compares printed text, generated files, GNS3 requests and console input.

    python tests/compare_behavior.py --baseline ../baseline          # quick sample
    python tests/compare_behavior.py --baseline ../baseline --all    # every lab
"""

from __future__ import annotations

import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict, List, Tuple

sys.path[:0] = [str(folder) for folder in Path(__file__).resolve().parents[:2]]
from support.app_runner import CommandRecord, load_catalog, run_command  # noqa: E402

APP_DIR = Path(__file__).resolve().parents[1]
FILES_ONLY = ["--no-auto-config", "--no-push-endpoints"]
SAMPLE_INTERVAL = 25
# Console logs hold whatever text had arrived at each read, so only their presence is compared.
TIMING_DEPENDENT_DIRS = ("/push_logs/", "/endpoint_push_logs/", "/verification_output/")

Case = Tuple[str, List[str], bool]


def small_labs_with_consoles(catalog: Dict[str, Any]) -> List[str]:
    """Pick a few of the smallest labs that have both a Cisco device and an endpoint."""
    chosen = []
    for scenario_id, scenario in catalog["scenarios"].items():
        nodes = catalog["topologies"][scenario["topology"]]["nodes"].values()
        systems = {node.get("device_os") for node in nodes}
        if "ios" in systems and "linux" in systems:
            chosen.append((len(nodes), scenario_id))
    return [scenario_id for _count, scenario_id in sorted(chosen)[:2]]


def build_cases(catalog: Dict[str, Any], every_lab: bool) -> List[Case]:
    step = 1 if every_lab else SAMPLE_INTERVAL
    scenario_ids = list(catalog["scenarios"])[::step]
    topology_ids = list(catalog["topologies"])[::step]
    cases: List[Case] = [
        (" ".join(arguments), arguments, False)
        for arguments in (
            ["--version"],
            ["--help"],
            ["--stats"],
            ["--coverage"],
            ["--qa-report"],
            ["--list-scenarios"],
            ["--list-scenarios", "--exam", "CCNA", "--difficulty", "easy"],
            ["--list-topologies"],
            ["--list-templates"],
            ["--list-config-templates"],
            ["--list-study-plan", "encor-core"],
            ["--list-study-plan", "unknown"],
            ["--scenario", "unknown"],
            ["--blank-topology"],
        )
    ]
    for host_type in ("alpine", "rhel9", "vpcs"):
        scenario_id = scenario_ids[1]
        cases.append(
            (
                f"{host_type} lab {scenario_id}",
                ["--scenario", scenario_id, "--name", "LAB", "--host-type", host_type, *FILES_ONLY],
                False,
            )
        )
    for scenario_id in scenario_ids:
        cases.append((f"lab {scenario_id}", ["--scenario", scenario_id, "--name", "LAB", *FILES_ONLY], False))
    for scenario_id in scenario_ids[::10]:
        cases.append((f"preflight {scenario_id}", ["--scenario", scenario_id, "--preflight"], False))
    for topology_id in topology_ids:
        cases.append(
            (
                f"blank {topology_id}",
                ["--blank-topology", "--topology", topology_id, "--name", "LAB", *FILES_ONLY],
                False,
            )
        )
    for scenario_id in small_labs_with_consoles(catalog):
        for host_type in ("alpine", "vpcs"):
            cases.append(
                (
                    f"consoles {scenario_id} {host_type}",
                    ["--scenario", scenario_id, "--name", "LAB", "--host-type", host_type, "--verify"],
                    True,
                )
            )
    return cases


def differences(expected: CommandRecord, actual: CommandRecord) -> List[str]:
    found = []
    if expected.exit_code != actual.exit_code:
        found.append(f"exit code {expected.exit_code} became {actual.exit_code}: {actual.printed[-400:]}")
    if expected.printed != actual.printed:
        found.append("printed text")
    if expected.requests != actual.requests:
        found.append("GNS3 requests")
    if expected.console_input != actual.console_input:
        found.append("console input")
    for name in sorted(expected.files.keys() | actual.files.keys()):
        if name not in actual.files:
            found.append(f"missing file {name}")
        elif name not in expected.files:
            found.append(f"extra file {name}")
        elif expected.files[name] != actual.files[name]:
            if not any(part in f"/{name}" for part in TIMING_DEPENDENT_DIRS):
                found.append(f"changed file {name}")
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description="Check that two copies of the app behave the same.")
    parser.add_argument("--baseline", required=True, type=Path, help="Copy of the app from before the change.")
    parser.add_argument("--current", type=Path, default=APP_DIR, help="Copy to check. Default: this one.")
    parser.add_argument("--all", action="store_true", help="Generate every lab and topology instead of a sample.")
    parser.add_argument("--workers", type=int, default=max(2, (os.cpu_count() or 2)))
    options = parser.parse_args()

    catalog = load_catalog(options.baseline)
    cases = build_cases(catalog, options.all)

    def check(case: Case) -> Tuple[str, List[str], CommandRecord]:
        label, arguments, with_consoles = case
        expected = run_command(options.baseline, catalog, arguments, with_consoles)
        actual = run_command(options.current, catalog, arguments, with_consoles)
        return label, differences(expected, actual), expected

    changed = 0
    totals = {"files": 0, "requests": 0, "console lines": 0}
    with ThreadPoolExecutor(options.workers) as pool:
        for label, found, expected in pool.map(check, cases):
            totals["files"] += len(expected.files)
            totals["requests"] += len(expected.requests)
            totals["console lines"] += sum(
                len(lines) for sessions in expected.console_input.values() for lines in sessions
            )
            if found:
                changed += 1
                print(f"CHANGED {label}")
                for item in found[:8]:
                    print(f"    {item}")
    summary = ", ".join(f"{count} {name}" for name, count in totals.items())
    print(f"{len(cases)} commands compared, {changed} changed ({summary}).")
    return 1 if changed else 0


if __name__ == "__main__":
    raise SystemExit(main())
