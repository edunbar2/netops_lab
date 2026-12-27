"""Small building blocks shared by the pages and tabs."""

from __future__ import annotations

from PySide6.QtGui import QTextOption
from PySide6.QtWidgets import QLabel, QTextEdit, QVBoxLayout, QWidget

READABLE_DOCUMENT_CSS = """
h1 { margin-top: 18px; margin-bottom: 14px; }
h2 { margin-top: 24px; margin-bottom: 12px; }
h3 { margin-top: 18px; margin-bottom: 10px; }
h4 { margin-top: 14px; margin-bottom: 8px; }
p { margin-top: 8px; margin-bottom: 14px; line-height: 135%; }
ul, ol { margin-top: 8px; margin-bottom: 16px; }
li { margin-bottom: 6px; }
pre { margin-top: 10px; margin-bottom: 16px; padding: 8px; }
"""


def configure_readable_text_edit(widget: QTextEdit, margin: int = 12) -> QTextEdit:
    """Apply document-level readability spacing to Markdown-backed text panes."""
    widget.setWordWrapMode(QTextOption.WordWrap)
    widget.document().setDocumentMargin(margin)
    try:
        widget.document().setDefaultStyleSheet(READABLE_DOCUMENT_CSS)
    except Exception:
        pass
    return widget


def page_header(title: str, subtitle: str = "") -> QWidget:
    box = QWidget()
    layout = QVBoxLayout(box)
    layout.setContentsMargins(12, 10, 12, 2)
    h = QLabel(title)
    h.setObjectName("PageTitle")
    layout.addWidget(h)
    if subtitle:
        s = QLabel(subtitle)
        s.setObjectName("Muted")
        layout.addWidget(s)
    return box
