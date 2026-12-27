"""Small helpers for writing Markdown and files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List


def markdown_bullets(items: List[str], fallback: str = "- Not documented.") -> str:
    clean = [str(item).strip() for item in items if str(item).strip()]
    return "\n".join(f"- {item}" for item in clean) if clean else fallback


def markdown_numbered_list(items: List[str], fallback: str = "No items documented.") -> str:
    clean = [str(item).strip() for item in items if str(item).strip()]
    return "\n".join(f"{idx}. {item}" for idx, item in enumerate(clean, start=1)) if clean else fallback


def validation_markdown(results: List[Dict[str, str]]) -> str:
    return (
        "\n".join(f"- **{r['status']}**: {r['message']}" for r in results) or "- No validation results were produced."
    )


def as_list(value: Any) -> List[str]:
    if isinstance(value, list):
        return [str(v) for v in value if str(v).strip()]
    if value:
        return [str(value)]
    return []


def spaced_sections(*sections: str) -> str:
    return "\n\n".join(section.strip() for section in sections if str(section).strip()) + "\n"


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def copy_text_if_exists(source: Path, destination: Path) -> None:
    if source.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
