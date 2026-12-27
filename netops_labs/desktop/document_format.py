"""Turn structured lab documents into readable Markdown."""

from __future__ import annotations

from typing import Any, List


def format_structured_document(label: str, data: Any) -> str:
    """Render generated JSON content as learner-readable Markdown with generous spacing.

    The generated Markdown exports already contain whitespace, but the app's
    structured content view is generated from JSON. Keep that view just as
    readable by inserting explicit spacing between sections and list groups.
    """
    title = label or "Document"
    lines: List[str] = [f"# {title}", "", ""]

    def append_blank(count: int = 1) -> None:
        for _ in range(count):
            if lines and lines[-1] == "":
                continue
            lines.append("")

    def add_paragraph(value: Any) -> None:
        if value is None:
            return
        text = str(value).strip()
        if not text:
            return
        lines.append(text)
        lines.append("")
        lines.append("")

    def add_value(key: str, value: Any, level: int = 2) -> None:
        if value is None or value == "":
            return
        heading = str(key).replace("_", " ").replace("-", " ").title()
        if isinstance(value, dict):
            lines.append(f"{'#' * level} {heading}")
            lines.append("")
            lines.append("")
            for sub_key, sub_value in value.items():
                add_value(sub_key, sub_value, min(level + 1, 4))
            lines.append("")
        elif isinstance(value, list):
            lines.append(f"{'#' * level} {heading}")
            lines.append("")
            if not value:
                lines.append("_No entries provided._")
                lines.append("")
                lines.append("")
                return
            for item in value:
                if isinstance(item, dict):
                    item_title = item.get("title") or item.get("name") or item.get("id")
                    if item_title:
                        lines.append(f"### {item_title}")
                        lines.append("")
                        lines.append("")
                    for sub_key, sub_value in item.items():
                        if sub_key in {"title", "name", "id"} and item_title:
                            continue
                        add_value(sub_key, sub_value, 4)
                    lines.append("")
                else:
                    text = str(item).strip()
                    if text:
                        lines.append(f"- {text}")
            lines.append("")
            lines.append("")
        else:
            if level <= 2:
                lines.append(f"## {heading}")
                lines.append("")
                add_paragraph(value)
            else:
                lines.append(f"- **{heading}:** {value}")
                lines.append("")

    if isinstance(data, dict):
        for key, value in data.items():
            add_value(key, value, 2)
    elif isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                title_value = item.get("title") or item.get("name") or item.get("id")
                if title_value:
                    lines.append(f"## {title_value}")
                    lines.append("")
                    lines.append("")
                for key, value in item.items():
                    if key in {"title", "name", "id"} and title_value:
                        continue
                    add_value(key, value, 3)
            else:
                lines.append(f"- {item}")
        lines.append("")
    else:
        add_paragraph(data)

    # Collapse excessive blank runs while preserving clear section spacing.
    rendered: List[str] = []
    blank_count = 0
    for line in lines:
        if line == "":
            blank_count += 1
            if blank_count <= 2:
                rendered.append(line)
        else:
            blank_count = 0
            rendered.append(line)
    return "\n".join(rendered).strip() + "\n"
