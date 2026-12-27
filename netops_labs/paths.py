"""Where the app's files live."""

from __future__ import annotations

from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]

DEFAULT_CATALOG = APP_DIR / "catalogs"
EXAMPLE_SETTINGS = APP_DIR / "config" / "app_config.example.json"
LOCAL_SETTINGS = APP_DIR / "config" / "app_config.local.json"

# Written to a lab folder when some device setup did not work.
PUSH_PROBLEMS_FILE = "push_problems.md"
