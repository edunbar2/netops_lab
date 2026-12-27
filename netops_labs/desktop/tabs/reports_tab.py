"""Show the generation and validation reports of the loaded lab."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QPushButton, QTextEdit, QVBoxLayout

from netops_labs.desktop.panel import WorkspaceTab
from netops_labs.desktop.widgets import configure_readable_text_edit

if TYPE_CHECKING:
    from netops_labs.desktop.pages.workspace_page import WorkspacePage


class ReportsTab(WorkspaceTab):
    def __init__(self, workspace: WorkspacePage):
        super().__init__(workspace)

        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        refresh_btn = QPushButton("Refresh Reports")
        refresh_btn.clicked.connect(self.populate_reports)
        open_validation_btn = QPushButton("Open Validation Report")
        open_validation_btn.clicked.connect(
            lambda: self.main_window.open_path(
                (self.session.last_lab_dir / "validation_report.md")
                if self.session.last_lab_dir
                else self.session.output_dir()
            )
        )
        controls.addWidget(refresh_btn)
        controls.addWidget(open_validation_btn)
        controls.addStretch(1)
        layout.addLayout(controls)
        self.reports_view = configure_readable_text_edit(QTextEdit())
        self.reports_view.setReadOnly(True)
        self.reports_view.setMarkdown(
            "# Reports\n\nLoad a generated lab to view its generation and validation reports."
        )
        layout.addWidget(self.reports_view, 1)

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        self.reports_view.setFont(regular)

    def populate_reports(self) -> None:
        if not self.session.last_lab_dir:
            self.reports_view.setMarkdown("# Reports\n\nNo generated lab is loaded.")
            return
        sections = []
        for title, filename in [
            ("Validation Report", "validation_report.md"),
            ("Generation Summary", "generation_summary.md"),
            ("Metadata", "metadata.json"),
        ]:
            path = self.session.last_lab_dir / filename
            if not path.exists():
                continue
            try:
                content = path.read_text(encoding="utf-8")
            except Exception as exc:
                content = f"Could not read {filename}: {exc}"
            if filename.endswith(".json"):
                content = "```json\n" + content + "\n```"
            sections.append(f"# {title}\n\n{content}")
        if sections:
            self.reports_view.setMarkdown("\n\n---\n\n".join(sections))
        else:
            self.reports_view.setMarkdown(
                "# Reports\n\nNo validation or generation reports were found in this lab folder."
            )
