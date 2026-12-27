"""Find the command that starts the lab generator."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

from netops_labs.paths import APP_DIR, is_frozen_app

PACKAGED_GENERATOR_NAMES = ["netops-lab-generator.exe", "netops-lab-generator"]


def packaged_generator_path() -> Optional[Path]:
    """Return the bundled generator executable when running from a packaged app."""
    if not is_frozen_app():
        return None
    executable_dir = Path(sys.executable).resolve().parent
    candidates: List[Path] = []
    for root in [executable_dir, APP_DIR]:
        candidates.extend(root / name for name in PACKAGED_GENERATOR_NAMES)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return None


def generator_command() -> List[str]:
    """Return the start of the command line, before any generator options."""
    packaged_generator = packaged_generator_path()
    if packaged_generator:
        return [str(packaged_generator)]
    return [sys.executable, "-u", "-m", "netops_labs.cli"]
