"""Pictures used for the devices in the topology drawing."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional

from netops_labs.paths import SYMBOLS_DIR

SYMBOL_ROLE_DEFAULTS = {
    "router": "classic/router.svg",
    "switch": "classic/ethernet_switch.svg",
    "endpoint": "classic/computer.svg",
    "firewall": "classic/firewall.svg",
    "cloud": "classic/cloud.svg",
    "unknown": "classic/qemu_guest.svg",
}

SYMBOL_ROLE_LABELS = {
    "router": "Router",
    "switch": "Switch",
    "endpoint": "PC / Endpoint",
    "firewall": "Firewall",
    "cloud": "Cloud / ISP",
    "unknown": "Unknown / Fallback",
}


def available_symbol_paths() -> List[str]:
    if not SYMBOLS_DIR.exists():
        return []
    result: List[str] = []
    for path in SYMBOLS_DIR.rglob("*"):
        if not path.is_file():
            continue
        if path.name.startswith(".") or path.name.startswith("._"):
            continue
        if path.suffix.lower() not in {".svg", ".png", ".jpg", ".jpeg"}:
            continue
        result.append(path.relative_to(SYMBOLS_DIR).as_posix())
    return sorted(result, key=lambda item: (0 if item.startswith("classic/") else 1, item.lower()))


def merged_symbol_mappings(settings: Dict[str, Any]) -> Dict[str, str]:
    mappings = dict(SYMBOL_ROLE_DEFAULTS)
    saved = settings.get("topology_symbol_map") or settings.get("symbol_mappings") or {}
    if isinstance(saved, dict):
        for role, relative_path in saved.items():
            if role in mappings and isinstance(relative_path, str) and relative_path.strip():
                mappings[role] = relative_path.strip().replace("\\", "/")
    return mappings


def topology_icon_path(kind: str, settings: Dict[str, Any]) -> Optional[Path]:
    mappings = merged_symbol_mappings(settings)
    relative_path = mappings.get(kind) or mappings.get("unknown") or SYMBOL_ROLE_DEFAULTS.get(kind)
    candidates = []
    if relative_path:
        candidates.append(relative_path)
    candidates.extend(
        {
            "router": ["classic/router.svg", "router_red.svg", "vyos.svg", "juniper-vmx.svg"],
            "switch": ["classic/ethernet_switch.svg", "classic/multilayer_switch.svg", "juniper-vqfx.svg"],
            "endpoint": ["classic/computer.svg", "classic/vpcs_guest.svg", "mgmt_station.svg", "linux_guest.svg"],
            "firewall": ["classic/firewall.svg", "classic/asa.svg", "fortinet.svg", "pan-vm-fw.svg"],
            "cloud": ["classic/cloud.svg", "vRIN.svg", "loadbalancer.svg"],
            "unknown": ["classic/qemu_guest.svg", "router_red.svg"],
        }.get(kind, ["classic/qemu_guest.svg", "router_red.svg"])
    )
    seen: set[str] = set()
    for name in candidates:
        if not name or name in seen:
            continue
        seen.add(name)
        path = SYMBOLS_DIR / name
        if path.exists():
            return path
    return None
