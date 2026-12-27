"""Render device configs from the Jinja templates."""

from __future__ import annotations

import argparse
import copy
import ipaddress
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from netops_labs.paths import APP_DIR

try:
    from jinja2 import Environment, FileSystemLoader, StrictUndefined
except ImportError:
    Environment = None
    FileSystemLoader = None
    StrictUndefined = None


DEFAULT_TEMPLATE_DIRS = ["config_templates"]


def resolve_template_dirs(args: argparse.Namespace, catalog: Dict[str, Any]) -> List[Path]:
    dirs: List[Path] = []

    if args.template_dir:
        dirs.append(Path(args.template_dir))

    catalog_dir = Path(catalog["_catalog_dir"])

    for entry in catalog.get("config_template_dirs", DEFAULT_TEMPLATE_DIRS):
        endpoint = Path(entry)
        dirs.append(endpoint if endpoint.is_absolute() else catalog_dir / endpoint)
        dirs.append(endpoint if endpoint.is_absolute() else APP_DIR / endpoint)

    # Preserve order but dedupe and require existing dirs.
    seen = set()
    final = []
    for d in dirs:
        rd = str(d.resolve()) if d.exists() else str(d)
        if rd in seen:
            continue
        seen.add(rd)
        if d.exists():
            final.append(d)

    if not final:
        print("No config template directory found. Use --template-dir.", file=sys.stderr)
        raise SystemExit(2)

    return final


def create_template_environment(template_dirs: List[Path]) -> Any:
    if Environment is None:
        print("Jinja2 is required. Install with: /usr/bin/python3 -m pip install Jinja2", file=sys.stderr)
        raise SystemExit(2)

    template_environment = Environment(
        loader=FileSystemLoader([str(p) for p in template_dirs]),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
        keep_trailing_newline=True,
    )

    def ip_addr(cidr_or_addr: str) -> str:
        text = str(cidr_or_addr)
        if "/" in text:
            return str(ipaddress.ip_interface(text).ip)
        return text

    def ip_mask(cidr_or_addr: str) -> str:
        return str(ipaddress.ip_interface(str(cidr_or_addr)).network.netmask)

    def wildcard(cidr: str) -> str:
        net = ipaddress.ip_network(str(cidr), strict=False)
        return str(ipaddress.IPv4Address(int(net.hostmask)))

    def network_addr(cidr: str) -> str:
        return str(ipaddress.ip_network(str(cidr), strict=False).network_address)

    template_environment.filters["ip_addr"] = ip_addr
    template_environment.filters["ip_mask"] = ip_mask
    template_environment.filters["wildcard"] = wildcard
    template_environment.filters["network_addr"] = network_addr
    return template_environment


def resolve_config_template(node: Dict[str, Any], host_type: str) -> Optional[str]:
    if "config_template_by_host_type" in node:
        return node["config_template_by_host_type"].get(host_type)
    return node.get("config_template")


def render_configs(template_environment: Any, topology: Dict[str, Any], host_type: str) -> Dict[str, str]:
    configs = {}
    topology_vars = topology.get("vars", {})

    for node_name, node in topology["nodes"].items():
        template_name = resolve_config_template(node, host_type)
        if not template_name:
            continue

        template = template_environment.get_template(template_name)
        node_vars = copy.deepcopy(node.get("vars", {}))
        node_vars.setdefault("hostname", node_name)
        rendered = template.render(
            node=node,
            topology=topology,
            topology_vars=topology_vars,
            host_type=host_type,
            **node_vars,
        )
        configs[node_name] = rendered

    return configs
