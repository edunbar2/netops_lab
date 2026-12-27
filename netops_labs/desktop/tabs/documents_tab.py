"""Read the documents of the loaded lab."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, List

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QHBoxLayout, QListWidget, QMessageBox, QTextEdit

from netops_labs.desktop.document_format import format_structured_document
from netops_labs.desktop.panel import WorkspaceTab
from netops_labs.desktop.widgets import configure_readable_text_edit

if TYPE_CHECKING:
    from netops_labs.desktop.pages.workspace_page import WorkspacePage


class DocumentsTab(WorkspaceTab):
    def __init__(self, workspace: WorkspacePage):
        super().__init__(workspace)
        self.doc_paths: List[Path] = []

        layout = QHBoxLayout(self)
        self.doc_list = QListWidget()
        self.doc_list.setMaximumWidth(300)
        self.doc_view = configure_readable_text_edit(QTextEdit())
        self.doc_view.setReadOnly(True)
        self.doc_list.currentRowChanged.connect(self.load_selected_document)
        layout.addWidget(self.doc_list)
        layout.addWidget(self.doc_view, 1)

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        self.doc_view.setFont(regular)

    def populate_documents(self) -> None:
        self.doc_list.clear()
        self.doc_paths: List[Path] = []
        docs = self.session.lab_metadata.get("documents", {}) if self.session.lab_metadata else {}
        labels = [
            ("Project Info", docs.get("project_info") or "project_info.md"),
            ("Scenario Brief", docs.get("student_brief") or "student_brief.md"),
            ("Requirements", docs.get("requirements") or "requirements.md"),
            ("Observed Symptoms", docs.get("observations") or "content/observations.json"),
            ("Lab Context", docs.get("lab_context") or "content/lab_context.json"),
            ("Guided Practice", docs.get("guided_practice") or "guided_practice.md"),
            ("Hints", docs.get("hints") or "hints.md"),
            ("Topology Map", docs.get("topology_map") or "topology_map.md"),
            ("Generation Summary", docs.get("generation_summary") or "generation_summary.md"),
            ("README", docs.get("readme") or "README.md"),
            ("Answer Key", docs.get("answer_key") or "answer_key.md"),
            ("Validation", docs.get("validation") or "validation_report.md"),
        ]
        for label, relative_path in labels:
            if not relative_path:
                continue
            path = self.session.lab_dir / relative_path
            if path.exists():
                self.doc_list.addItem(label)
                self.doc_paths.append(path)
        if self.doc_paths:
            self.doc_list.setCurrentRow(0)
        else:
            self.doc_view.setPlainText("No generated documents found in this lab folder.")

    def load_selected_document(self, row: int) -> None:
        if row < 0 or row >= len(self.doc_paths):
            return
        path = self.doc_paths[row]
        label = self.doc_list.item(row).text()
        if "Answer Key" in label and self.workspace.guided_tab.learning_mode != "Instructor":
            response = QMessageBox.question(
                self,
                "Reveal answer key?",
                "This opens the full solution. Continue?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if response != QMessageBox.Yes:
                return
        try:
            text = path.read_text(encoding="utf-8")
        except Exception as exc:
            text = f"Could not read {path}: {exc}"
        if path.suffix.lower() == ".md":
            self.doc_view.setMarkdown(text)
        elif path.suffix.lower() == ".json":
            try:
                data = json.loads(text)
                self.doc_view.setMarkdown(format_structured_document(label, data))
            except Exception:
                self.doc_view.setPlainText(text)
        else:
            self.doc_view.setPlainText(text)
