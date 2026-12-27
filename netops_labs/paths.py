"""Where bundled files and personal files live, in source and packaged runs."""

from __future__ import annotations

import os
import sys
from pathlib import Path


def is_frozen_app() -> bool:
    return bool(getattr(sys, "frozen", False))


def packaged_app_dir() -> Path:
    """Return the directory that contains bundled app data in source or frozen runs."""
    if is_frozen_app():
        executable_dir = Path(sys.executable).resolve().parent
        candidates = [
            executable_dir,
            Path(getattr(sys, "_MEIPASS", executable_dir)).resolve(),
            executable_dir.parent / "Resources",
            executable_dir.parent.parent / "Resources",
        ]
        for candidate in candidates:
            if (candidate / "catalogs").exists() or (candidate / "config_templates").exists():
                return candidate
        return executable_dir
    return Path(__file__).resolve().parents[1]


def user_data_dir() -> Path:
    if sys.platform == "win32":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
        return root / "NetOps Labs"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "NetOps Labs"
    root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return root / "netops-labs"


APP_DIR = packaged_app_dir()
USER_APP_DIR = user_data_dir() if is_frozen_app() else APP_DIR

DEFAULT_CATALOG = APP_DIR / "catalogs" / "ccnp_encor_lab_catalog.json"
EXAMPLE_SETTINGS = APP_DIR / "config" / "app_config.example.json"
LOCAL_SETTINGS = USER_APP_DIR / "config" / "app_config.local.json"
SYMBOLS_DIR = APP_DIR / "assets" / "symbols"
DEFAULT_OUTPUT_DIR = USER_APP_DIR / "generated_labs"

# Written to a lab folder when some device setup did not work.
PUSH_PROBLEMS_FILE = "push_problems.md"
