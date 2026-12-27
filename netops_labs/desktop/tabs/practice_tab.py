"""Start and end practice sessions, and keep notes."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from netops_labs.desktop.panel import WorkspaceTab
from netops_labs.desktop.widgets import configure_readable_text_edit
from netops_labs.settings import read_json

if TYPE_CHECKING:
    from netops_labs.desktop.pages.workspace_page import WorkspacePage


class PracticeTab(WorkspaceTab):
    def __init__(self, workspace: WorkspacePage):
        super().__init__(workspace)
        self.practice_state: Dict[str, Any] = {}

        layout = QVBoxLayout(self)

        top = QHBoxLayout()
        self.start_practice_button = QPushButton("Start Practice")
        self.end_practice_button = QPushButton("End Practice")
        self.open_guided_button = QPushButton("Guided Practice")
        self.open_topology_button = QPushButton("Topology")
        self.open_console_button = QPushButton("Consoles")
        self.open_lifecycle_button = QPushButton("Lifecycle")
        self.start_practice_button.clicked.connect(self.start_practice_session)
        self.end_practice_button.clicked.connect(self.end_practice_session)
        self.open_guided_button.clicked.connect(lambda: self.workspace.select_workspace_tab("Guided Learning"))
        self.open_topology_button.clicked.connect(lambda: self.workspace.select_workspace_tab("Topology"))
        self.open_console_button.clicked.connect(lambda: self.workspace.select_workspace_tab("Consoles"))
        self.open_lifecycle_button.clicked.connect(lambda: self.workspace.select_workspace_tab("Lifecycle"))
        for button in (
            self.start_practice_button,
            self.end_practice_button,
            self.open_guided_button,
            self.open_topology_button,
            self.open_console_button,
            self.open_lifecycle_button,
        ):
            button.setMinimumHeight(34)
            top.addWidget(button)
        top.addStretch(1)
        layout.addLayout(top)

        splitter = QSplitter(Qt.Horizontal)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        self.practice_status = configure_readable_text_edit(QTextEdit())
        self.practice_status.setReadOnly(True)
        self.practice_status.setMarkdown("# Practice Session\n\nLoad or generate a lab to start a practice session.")
        left_layout.addWidget(self.practice_status, 1)

        self.practice_summary = configure_readable_text_edit(QTextEdit())
        self.practice_summary.setReadOnly(True)
        self.practice_summary.setMaximumHeight(260)
        self.practice_summary.setMarkdown("# Summary\n\nNo practice summary has been created yet.")
        left_layout.addWidget(self.practice_summary)
        splitter.addWidget(left)

        right = QWidget()
        right_layout = QVBoxLayout(right)
        notes_row = QHBoxLayout()
        notes_row.addWidget(QLabel("Student Notes"))
        save_notes_btn = QPushButton("Save Notes")
        save_notes_btn.clicked.connect(self.save_practice_notes)
        notes_row.addStretch(1)
        notes_row.addWidget(save_notes_btn)
        right_layout.addLayout(notes_row)
        self.practice_notes = QPlainTextEdit()
        self.practice_notes.setPlaceholderText(
            "Record observations, commands tried, likely causes, and verification notes here."
        )
        # Without a lab there is no folder to save notes in.
        self.practice_notes.setReadOnly(True)
        right_layout.addWidget(self.practice_notes, 1)
        splitter.addWidget(right)
        splitter.setSizes([700, 700])
        layout.addWidget(splitter, 1)

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        self.practice_status.setFont(regular)
        self.practice_summary.setFont(regular)
        self.practice_notes.setFont(regular)

    def practice_state_path(self) -> Optional[Path]:
        if not self.session.lab_dir:
            return None
        return self.session.lab_dir / "practice_state.json"

    def practice_notes_path(self) -> Optional[Path]:
        if not self.session.lab_dir:
            return None
        return self.session.lab_dir / "student_notes.md"

    def practice_summary_path(self) -> Optional[Path]:
        if not self.session.lab_dir:
            return None
        return self.session.lab_dir / "practice_summary.md"

    def load_practice_state(self) -> None:
        path = self.practice_state_path()
        self.practice_state = (
            read_json(path) if path and path.exists() else {"schema_version": "3.0-beta2", "status": "not_started"}
        )
        self.load_practice_notes()
        summary_path = self.practice_summary_path()
        if summary_path and summary_path.exists():
            try:
                self.practice_summary.setMarkdown(summary_path.read_text(encoding="utf-8"))
            except Exception:
                self.practice_summary.setMarkdown("# Summary\n\nCould not read practice summary.")
        else:
            self.practice_summary.setMarkdown("# Summary\n\nNo practice summary has been created yet.")
        self.populate_practice_workspace()

    def load_practice_notes(self) -> None:
        path = self.practice_notes_path()
        self.practice_notes.setPlainText("")
        self.practice_notes.setReadOnly(path is None)
        if not path or not path.exists():
            return
        try:
            self.practice_notes.setPlainText(path.read_text(encoding="utf-8"))
        except Exception as exc:
            # Stay read-only, so that saving cannot replace notes that are not on screen.
            self.practice_notes.setReadOnly(True)
            QMessageBox.warning(self, "Could not read notes", f"{path} was left unchanged.\n\n{exc}")

    def save_practice_state(self) -> None:
        path = self.practice_state_path()
        if not path:
            return
        try:
            path.write_text(json.dumps(self.practice_state, indent=2), encoding="utf-8")
        except Exception as exc:
            self.main_window.statusBar().showMessage(f"Could not save practice state: {exc}")

    def keep_unsaved_notes(self) -> bool:
        """Save edited notes before they leave the screen. Return False to stay on the current lab."""
        path = self.practice_notes_path()
        if not path or not self.practice_notes.document().isModified():
            return True
        try:
            path.write_text(self.practice_notes.toPlainText(), encoding="utf-8")
            self.practice_notes.document().setModified(False)
            return True
        except Exception as exc:
            response = QMessageBox.question(
                self,
                "Could not save notes",
                f"Your notes could not be saved: {exc}\n\nContinue and lose the unsaved changes?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            return response == QMessageBox.Yes

    def save_practice_notes(self) -> None:
        path = self.practice_notes_path()
        if not path or self.practice_notes.isReadOnly():
            return
        try:
            path.write_text(self.practice_notes.toPlainText(), encoding="utf-8")
            self.practice_notes.document().setModified(False)
            self.main_window.statusBar().showMessage("Practice notes saved.")
        except Exception as exc:
            QMessageBox.warning(self, "Could not save notes", str(exc))

    def start_practice_session(self) -> None:
        if not self.session.lab_dir:
            QMessageBox.information(self, "No lab loaded", "Load or generate a lab before starting practice.")
            return
        now = datetime.now().isoformat(timespec="seconds")
        if not self.practice_state:
            self.practice_state = {"schema_version": "3.0-beta2"}
        self.practice_state.setdefault("started_at", now)
        self.practice_state["last_started_at"] = now
        self.practice_state["status"] = "in_progress"
        self.practice_state.pop("ended_at", None)
        self.save_practice_state()
        self.populate_practice_workspace()
        self.workspace.select_workspace_tab("Guided Learning")
        self.main_window.statusBar().showMessage("Practice session started.")

    def end_practice_session(self) -> None:
        if not self.session.lab_dir:
            QMessageBox.information(self, "No lab loaded", "Load or generate a lab first.")
            return
        self.save_practice_notes()
        now = datetime.now().isoformat(timespec="seconds")
        self.practice_state["ended_at"] = now
        self.practice_state["status"] = "ended"
        self.save_practice_state()
        summary = self.build_practice_summary()
        path = self.practice_summary_path()
        if path:
            try:
                path.write_text(summary, encoding="utf-8")
            except Exception as exc:
                QMessageBox.warning(self, "Could not save summary", str(exc))
        self.practice_summary.setMarkdown(summary)
        self.populate_practice_workspace()
        self.main_window.statusBar().showMessage("Practice session ended and summary saved.")

    def build_practice_summary(self) -> str:
        project = self.session.lab_metadata.get("project", {}) if self.session.lab_metadata else {}
        title = (
            project.get("title")
            or project.get("scenario_id")
            or (self.session.lab_dir.name if self.session.lab_dir else "Generated lab")
        )
        total_steps = len(self.workspace.guided_tab.guided_step_records) or len(self.workspace.guided_tab.guided_steps)
        completed = (
            len(self.workspace.guided_tab.completed_guided_step_ids) or self.workspace.guided_tab.completed_guided_steps
        )
        hints_used = self.workspace.guided_tab.current_hint_index
        answer_key = "yes" if self.practice_state.get("answer_key_revealed") else "no"
        return (
            f"# Practice Summary\n\n"
            f"**Lab:** {title}\n\n"
            f"**Status:** {self.practice_state.get('status', 'unknown')}\n\n"
            f"**Started:** `{self.practice_state.get('started_at') or self.practice_state.get('last_started_at') or 'not recorded'}`\n\n"
            f"**Ended:** `{self.practice_state.get('ended_at', 'not ended')}`\n\n"
            f"**Guided steps completed:** {completed}/{total_steps}\n\n"
            f"**Hints revealed in current step:** {hints_used}\n\n"
            f"**Answer key revealed:** {answer_key}\n\n"
            "## Suggested Follow-up\n\n"
            "- Review your notes and compare your final verification against the answer key.\n"
            "- Use the Lifecycle tab to stop, reset, or delete the deployed GNS3 project when you are done.\n"
        )

    def populate_practice_workspace(self) -> None:
        if not self.session.lab_dir:
            self.practice_status.setMarkdown("# Practice Session\n\nLoad or generate a lab to begin.")
            return
        project = self.session.lab_metadata.get("project", {}) if self.session.lab_metadata else {}
        title = project.get("title") or project.get("scenario_id") or self.session.lab_dir.name
        status = self.practice_state.get("status", "not_started") if self.practice_state else "not_started"
        started = self.practice_state.get("started_at") or self.practice_state.get("last_started_at") or "not started"
        ended = self.practice_state.get("ended_at") or "not ended"
        total_steps = len(self.workspace.guided_tab.guided_step_records) or len(self.workspace.guided_tab.guided_steps)
        completed = (
            len(self.workspace.guided_tab.completed_guided_step_ids) or self.workspace.guided_tab.completed_guided_steps
        )
        server = self.session.gns3_server()
        project_id = self.session.gns3_project_id()
        self.practice_status.setMarkdown(
            f"# Practice Session\n\n"
            f"**Lab:** {title}\n\n"
            f"**Status:** {status.replace('_', ' ').title()}\n\n"
            f"**Started:** `{started}`  \n**Ended:** `{ended}`\n\n"
            f"**Guided progress:** {completed}/{total_steps} step(s) complete\n\n"
            f"**GNS3 server:** `{server or 'not configured'}`  \n**Project ID:** `{project_id or 'not available'}`\n\n"
            "## Recommended Flow\n\n"
            "1. Start practice.\n"
            "2. Work through Guided Practice.\n"
            "3. Use Topology, Configs, and Consoles as needed.\n"
            "4. End practice to save a summary.\n"
            "5. Use Lifecycle to stop/reset/delete the GNS3 project when finished.\n"
        )
