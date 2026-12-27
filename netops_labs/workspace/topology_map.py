"""Describe the lab topology as a document and as data."""

from __future__ import annotations

from typing import Any, Dict

from netops_labs.gns3.interfaces import resolve_node_template_key, topology_link_rows
from netops_labs.workspace.markdown import markdown_bullets


def build_topology_map(
    project_name: str, topology_id: str, catalog: Dict[str, Any], topology: Dict[str, Any], host_type: str
) -> str:
    rows = topology_link_rows(catalog, topology, host_type)
    table = [
        "| # | Device A | Interface A | GNS3 A/P | Device B | Interface B | GNS3 A/P | Purpose / Label |",
        "|---:|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        table.append(
            f"| {row['index']} | `{row['a']}` | `{row['a_interface']}` | `{row['a_gns3_adapter']}/{row['a_gns3_port']}` | "
            f"`{row['b']}` | `{row['b_interface']}` | `{row['b_gns3_adapter']}/{row['b_gns3_port']}` | {row['label'] or '-'} |"
        )
    if len(table) == 2:
        table.append("| - | - | - | - | - | - | - | No links documented. |")
    node_lines = []
    for name, node in topology.get("nodes", {}).items():
        template_key = resolve_node_template_key(node, host_type)
        node_lines.append(f"`{name}`: template `{template_key}`, role `{node.get('role', 'node')}`")
    return f"""# Topology Map - {project_name}

Topology: `{topology_id}`

This map is the reference point for comparing generated GNS3 links against the interfaces used in device configurations. In the GNS3 application, enable interface labels and compare them to the device/interface pairs below.

## Nodes

{markdown_bullets(node_lines, "- No nodes documented.")}

## Links

{chr(10).join(table)}

## Notes

- For IOL/IOU templates, catalog interface indexes are logical Ethernet indexes. For example, logical index `4` maps to `Ethernet1/0`.
- The GNS3 adapter/port columns show the API endpoint used to create the link.
- Use this file when a lab appears fixed from the CLI but traffic still fails; it helps distinguish a configuration issue from a topology/interface mismatch.
"""


def build_topology_data(catalog: Dict[str, Any], topology: Dict[str, Any], host_type: str) -> Dict[str, Any]:
    """Return the machine-readable topology used by the 3.0 workspace.

    `topology_link_rows()` returns normalized rows for the markdown map with
    keys such as `a`, `b`, `a_gns3_adapter`, and `a_gns3_port`. Earlier 3.0
    alpha builds accidentally looked for `a_node`, `a_adapter`, etc. and wrote
    `null` endpoint values into `topology.json`, which meant the topology table
    and graphics renderer had no usable endpoints. Keep this mapping explicit.
    """
    links = []
    for r in topology_link_rows(catalog, topology, host_type):
        links.append(
            {
                "a_node": r.get("a"),
                "a_interface": r.get("a_interface"),
                "a_adapter": r.get("a_gns3_adapter"),
                "a_port": r.get("a_gns3_port"),
                "a_logical_index": r.get("a_logical_index"),
                "b_node": r.get("b"),
                "b_interface": r.get("b_interface"),
                "b_adapter": r.get("b_gns3_adapter"),
                "b_port": r.get("b_gns3_port"),
                "b_logical_index": r.get("b_logical_index"),
                "purpose": r.get("label") or "lab link",
            }
        )
    return {
        "schema_version": "4.0",
        "nodes": [
            {
                "name": n,
                "role": d.get("role", "node"),
                "template": d.get("template"),
                "platform": d.get("platform") or d.get("template"),
            }
            for n, d in topology.get("nodes", {}).items()
        ],
        "links": links,
    }
