"""Find and read the app's settings files."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from netops_labs.paths import APP_DIR, EXAMPLE_SETTINGS, LOCAL_SETTINGS

DEFAULT_APP_CONFIG_NAMES = ["config/app_config.local.json", "app_config.local.json"]


def find_optional_file(path: Optional[str], default_names: List[str]) -> Optional[Path]:
    if path:
        p = Path(path)
        if not p.exists():
            print(f"Configured file not found: {p}", file=sys.stderr)
            raise SystemExit(2)
        return p

    cwd = Path.cwd()
    for name in default_names:
        for p in [cwd / name, APP_DIR / name]:
            if p.exists():
                return p
    return None


def load_json_file(path: Path, label: str) -> Dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"{label} has invalid JSON: {path}", file=sys.stderr)
        print(exc, file=sys.stderr)
        raise SystemExit(2) from exc


def load_app_config(path: Optional[str]) -> Dict[str, Any]:
    p = find_optional_file(path, DEFAULT_APP_CONFIG_NAMES)
    if not p:
        return {}
    data = load_json_file(p, "App config")
    data["_config_path"] = str(p)
    return data


def read_json(path: Path) -> Dict[str, Any]:
    """Read a JSON file, treating a missing or broken file as empty."""
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def load_settings() -> Dict[str, Any]:
    """Return the example settings with the saved local settings on top."""
    settings = read_json(EXAMPLE_SETTINGS)
    settings.update(read_json(LOCAL_SETTINGS))
    return settings


def save_settings(settings: Dict[str, Any]) -> None:
    LOCAL_SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    LOCAL_SETTINGS.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
