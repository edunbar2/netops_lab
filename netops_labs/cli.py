"""Command-line options for generating and inspecting labs."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, List

from netops_labs.catalog.listings import (
    list_config_templates,
    list_scenarios,
    list_templates,
    list_topologies,
    show_catalog_statistics,
    show_coverage_summary,
)
from netops_labs.catalog.loader import apply_template_overrides, load_catalog
from netops_labs.catalog.quality_report import print_qa_report
from netops_labs.catalog.scenarios import choose_scenario
from netops_labs.catalog.study_plans import list_study_plan
from netops_labs.consoles.endpoints import LINUX_LOGIN_TIMEOUT
from netops_labs.gns3.client import GNS3_DEFAULT
from netops_labs.labs.blank_topology import build_blank_topology_project
from netops_labs.labs.builder import build_project
from netops_labs.labs.config_rendering import create_template_environment, resolve_template_dirs
from netops_labs.labs.preflight import run_preflight
from netops_labs.settings import load_app_config
from netops_labs.version import APP_VERSION


def require_server_url(args: argparse.Namespace) -> None:
    if getattr(args, "server", None):
        return
    print("GNS3 server URL is required.", file=sys.stderr)
    print("Set it with --server, GNS3_SERVER, or config/app_config.local.json.", file=sys.stderr)
    print("Example: cp config/app_config.example.json config/app_config.local.json", file=sys.stderr)
    raise SystemExit(2)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="netops-lab-generator", description="Generate fully modular CCNP ENCOR troubleshooting GNS3 labs."
    )
    parser.add_argument("--version", action="store_true", help="Print application version and exit.")
    parser.add_argument(
        "--server",
        default=None,
        help="GNS3 server URL. Can also be set in config/app_config.local.json or GNS3_SERVER.",
    )
    parser.add_argument(
        "--config", default=None, help="Path to app config JSON. Default search: config/app_config.local.json."
    )
    parser.add_argument(
        "--template-overrides",
        default=None,
        help="Path to template override JSON. Default search: config/template_overrides.local.json.",
    )
    parser.add_argument("--catalog", default=None, help="Path to a catalog folder, or a single catalog file.")
    parser.add_argument("--template-dir", default=None, help="Path to config_templates directory.")
    parser.add_argument("--scenario", default="random", help="Scenario ID, or 'random'.")
    parser.add_argument(
        "--blank-topology",
        action="store_true",
        help="Generate a topology-only project using --topology without applying a scenario.",
    )
    parser.add_argument("--list-scenarios", action="store_true", help="List scenarios and exit.")
    parser.add_argument("--list-topologies", action="store_true", help="List topologies and exit.")
    parser.add_argument(
        "--list-templates", action="store_true", help="List GNS3 template mappings from the catalog and exit."
    )
    parser.add_argument("--list-config-templates", action="store_true", help="List Jinja config templates and exit.")
    parser.add_argument("--coverage", action="store_true", help="Show ENCOR curriculum coverage summary and exit.")
    parser.add_argument(
        "--preflight",
        action="store_true",
        help="Run readiness checks for the selected scenario without creating a project.",
    )
    parser.add_argument(
        "--qa-report",
        action="store_true",
        help="Run catalog QA checks for scenario metadata, answer keys, hints, expected results, and references.",
    )
    parser.add_argument(
        "--list-study-plan",
        default=None,
        help="List guided study plan steps by name, such as encor-core or encor-complete.",
    )
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show catalog counts, including unique lab concepts excluding legacy duplicates, and exit.",
    )
    parser.add_argument("--exam", default=None, help="Filter by exam blueprint tag, such as CCNA, ENCOR, or ENARSI.")
    parser.add_argument("--domain", default=None, help="Filter by scenario domain.")
    parser.add_argument("--topic", default=None, help="Filter by scenario topic.")
    parser.add_argument("--difficulty", default=None, help="Filter by difficulty.")
    parser.add_argument("--topology", default=None, help="Filter by topology ID.")
    parser.add_argument("--name", default=None, help="Project name. Default uses scenario name.")
    parser.add_argument("--out", default="generated_labs", help="Local output directory.")
    parser.add_argument(
        "--host-type",
        choices=["rhel9", "alpine", "vpcs"],
        default="alpine",
        help="End-host type for nodes whose template is 'host'. Default: alpine.",
    )
    parser.add_argument(
        "--auto-config",
        dest="auto_config",
        action="store_true",
        default=True,
        help="Default. Start nodes and push Cisco IOS configs when a lab is created.",
    )
    parser.add_argument(
        "--no-auto-config",
        dest="auto_config",
        action="store_false",
        help="Create the GNS3 project and local files only; do not start nodes or push configs.",
    )
    parser.add_argument(
        "--start",
        dest="start",
        action="store_true",
        default=None,
        help="Start nodes after creating the project. Overrides --no-auto-config for starting.",
    )
    parser.add_argument(
        "--no-start",
        dest="start",
        action="store_false",
        default=None,
        help="Do not start nodes after creating the project.",
    )
    parser.add_argument(
        "--push-config",
        dest="push_config",
        action="store_true",
        default=None,
        help="Push Cisco IOS configs over Telnet using telnetlib3. Overrides --no-auto-config for config push.",
    )
    parser.add_argument(
        "--no-push-config",
        dest="push_config",
        action="store_false",
        default=None,
        help="Do not push Cisco IOS configs over Telnet.",
    )
    parser.add_argument("--verify", action="store_true", help="Collect verification command output.")
    parser.add_argument(
        "--push-endpoints",
        dest="push_endpoints",
        action="store_true",
        default=None,
        help="Default. Push supported endpoint configs after nodes start. VPCS, Alpine, and RHEL9 are supported.",
    )
    parser.add_argument(
        "--no-push-endpoints",
        "--skip-endpoints",
        dest="skip_endpoints",
        action="store_true",
        help="Do not push endpoint configs; only generate endpoint_setup files.",
    )
    parser.add_argument(
        "--endpoint-timeout", type=int, default=180, help="Endpoint console wait timeout in seconds. Default: 180."
    )
    parser.add_argument(
        "--linux-endpoint-username",
        default=None,
        help="Linux endpoint console username. Default: the login of the node's template, else root.",
    )
    parser.add_argument(
        "--linux-endpoint-password",
        default="",
        help="Linux endpoint console password. Default: the login of the node's template, else blank.",
    )
    parser.add_argument(
        "--linux-endpoint-login-timeout",
        type=int,
        default=LINUX_LOGIN_TIMEOUT,
        help=f"Linux endpoint login/shell wait timeout in seconds. Default: {LINUX_LOGIN_TIMEOUT}.",
    )
    parser.add_argument("--console-timeout", type=int, default=420, help="Seconds to wait for each console.")
    return parser


def apply_settings(args: argparse.Namespace, app_config: Dict[str, Any]) -> None:
    """Fill in options that were not given on the command line from the settings file."""
    if args.server is None:
        args.server = app_config.get("gns3_server") or GNS3_DEFAULT or None
    if args.catalog is None and app_config.get("catalog_path"):
        args.catalog = app_config.get("catalog_path")
    if getattr(args, "out", None) == "generated_labs" and app_config.get("output_dir"):
        args.out = app_config.get("output_dir")
    if getattr(args, "host_type", None) == "alpine" and app_config.get("host_type"):
        args.host_type = app_config.get("host_type")
    if args.linux_endpoint_username is None and app_config.get("linux_endpoint_username"):
        args.linux_endpoint_username = app_config.get("linux_endpoint_username")
    if args.linux_endpoint_password == "" and app_config.get("linux_endpoint_password"):
        args.linux_endpoint_password = app_config.get("linux_endpoint_password")
    if args.template_overrides is None and app_config.get("template_overrides_path"):
        args.template_overrides = app_config.get("template_overrides_path")
    if args.push_endpoints is None:
        args.push_endpoints = bool(app_config.get("push_endpoints", True))
    if args.skip_endpoints:
        args.push_endpoints = False


def resolve_node_actions(args: argparse.Namespace) -> None:
    """Decide whether nodes are started and configs pushed. Pushing needs running nodes."""
    if args.start is None:
        args.start = args.auto_config
    if args.push_config is None:
        args.push_config = args.auto_config

    if args.push_config and not args.start:
        print("Note: --push-config requires running nodes; enabling start for this run.", file=sys.stderr)
        args.start = True
    if args.push_endpoints and not args.start:
        print("Note: endpoint config push requires running nodes; enabling start for this run.", file=sys.stderr)
        args.start = True


def show_requested_list(args: argparse.Namespace, catalog: Dict[str, Any], template_dirs: List[Path]) -> bool:
    """Print the list or report that was asked for. Return False if none was."""
    if args.stats:
        show_catalog_statistics(catalog)
        return True

    if args.coverage:
        show_coverage_summary(catalog)
        return True

    if args.qa_report:
        print_qa_report(catalog)
        return True

    if args.list_study_plan:
        list_study_plan(catalog, args.list_study_plan)
        return True

    if args.list_templates:
        list_templates(catalog)
        return True
    if args.list_topologies:
        list_topologies(catalog, args)
        return True
    if args.list_config_templates:
        list_config_templates(template_dirs)
        return True
    if args.list_scenarios:
        list_scenarios(catalog, args)
        return True
    return False


def main() -> int:
    args = build_parser().parse_args()
    apply_settings(args, load_app_config(args.config))
    if args.version:
        print(APP_VERSION)
        return 0

    resolve_node_actions(args)

    catalog = load_catalog(args.catalog)
    apply_template_overrides(catalog, args.template_overrides)
    template_dirs = resolve_template_dirs(args, catalog)

    if show_requested_list(args, catalog, template_dirs):
        return 0

    require_server_url(args)
    if args.preflight:
        scenario_id, scenario = choose_scenario(catalog, args)
        return run_preflight(args, catalog, scenario_id, scenario)

    template_environment = create_template_environment(template_dirs)
    if args.blank_topology:
        build_blank_topology_project(args, catalog, template_environment)
        return 0

    scenario_id, scenario = choose_scenario(catalog, args)
    build_project(args, catalog, template_environment, scenario_id, scenario)
    return 0
