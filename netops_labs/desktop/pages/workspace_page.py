"""Load a generated lab and show it in the workspace tabs."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, List

from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
)

from netops_labs.desktop.panel import Panel
from netops_labs.desktop.tabs.compare_tab import CompareTab
from netops_labs.desktop.tabs.configs_tab import ConfigsTab
from netops_labs.desktop.tabs.consoles_tab import ConsolesTab
from netops_labs.desktop.tabs.documents_tab import DocumentsTab
from netops_labs.desktop.tabs.guided_tab import GuidedTab
from netops_labs.desktop.tabs.lifecycle_tab import LifecycleTab
from netops_labs.desktop.tabs.practice_tab import PracticeTab
from netops_labs.desktop.tabs.reports_tab import ReportsTab
from netops_labs.desktop.tabs.topology_tab import TopologyTab
from netops_labs.desktop.widgets import page_header
from netops_labs.settings import read_json

if TYPE_CHECKING:
    from netops_labs.desktop.main_window import MainWindow


class WorkspacePage(Panel):
    def __init__(self, main_window: MainWindow):
        super().__init__(main_window)

        layout = QVBoxLayout(self)
        layout.addWidget(page_header("Lab Workspace"))

        top_row = QHBoxLayout()
        self.workspace_title = QLabel("No generated lab loaded.")
        self.workspace_title.setObjectName("Muted")
        self.workspace_title.setWordWrap(False)
        self.workspace_title.setMinimumHeight(28)
        browse_btn = QPushButton("Browse Lab Folder")
        refresh_btn = QPushButton("Refresh")
        open_btn = QPushButton("Open Folder")
        browse_btn.clicked.connect(self.browse_lab_folder)
        refresh_btn.clicked.connect(self.refresh_workspace)
        open_btn.clicked.connect(self.open_lab_folder)
        top_row.addWidget(self.workspace_title, 1)
        top_row.addWidget(browse_btn)
        top_row.addWidget(refresh_btn)
        top_row.addWidget(open_btn)
        layout.addLayout(top_row)

        self.workspace_tabs = QTabWidget()
        self.practice_tab = PracticeTab(self)
        self.guided_tab = GuidedTab(self)
        self.documents_tab = DocumentsTab(self)
        self.configs_tab = ConfigsTab(self)
        self.compare_tab = CompareTab(self)
        self.topology_tab = TopologyTab(self)
        self.consoles_tab = ConsolesTab(self)
        self.lifecycle_tab = LifecycleTab(self)
        self.reports_tab = ReportsTab(self)
        self.workspace_tabs.addTab(self.practice_tab, "Practice")
        self.workspace_tabs.addTab(self.guided_tab, "Guided Learning")
        self.workspace_tabs.addTab(self.documents_tab, "Documents")
        self.workspace_tabs.addTab(self.configs_tab, "Configs")
        self.workspace_tabs.addTab(self.compare_tab, "Config Compare")
        self.workspace_tabs.addTab(self.topology_tab, "Topology")
        self.workspace_tabs.addTab(self.consoles_tab, "Consoles")
        self.workspace_tabs.addTab(self.lifecycle_tab, "Lifecycle")
        self.workspace_tabs.addTab(self.reports_tab, "Reports")
        layout.addWidget(self.workspace_tabs, 1)

    def select_workspace_tab(self, tab_name: str) -> None:
        for idx in range(self.workspace_tabs.count()):
            if self.workspace_tabs.tabText(idx) == tab_name:
                self.workspace_tabs.setCurrentIndex(idx)
                return

    def browse_lab_folder(self) -> None:
        start = str(self.session.lab_dir or self.session.output_dir())
        path = QFileDialog.getExistingDirectory(self, "Select generated lab folder", start)
        if path:
            self.load_workspace(Path(path))
            self.main_window.stack.setCurrentIndex(1)

    def open_lab_folder(self) -> None:
        if not self.session.lab_dir:
            QMessageBox.information(self, "No lab loaded", "Load or generate a lab first.")
            return
        self.main_window.open_path(self.session.lab_dir)

    def refresh_workspace(self) -> None:
        if self.session.lab_dir:
            self.load_workspace(self.session.lab_dir)

    def load_workspace(self, lab_dir: Path) -> None:
        if not self.practice_tab.keep_unsaved_notes():
            return
        self.consoles_tab.close_all_consoles()
        self.session.lab_dir = lab_dir.expanduser().resolve()
        metadata_path = self.session.lab_dir / "metadata.json"
        self.session.lab_metadata = read_json(metadata_path)
        title = self.session.lab_metadata.get("title") or self.session.lab_dir.name
        mode = self.session.lab_metadata.get("lab_mode", "generated lab")
        self.workspace_title.setText(f"Lab: {title}  |  Mode: {mode}")
        self.workspace_title.setToolTip(str(self.session.lab_dir))
        self.documents_tab.populate_documents()
        self.configs_tab.populate_config_sets()
        self.guided_tab.parse_guided_steps()
        self.guided_tab.load_guided_progress()
        self.guided_tab.render_guided_learning()
        workspace_warnings: List[str] = []
        for label, callback in [
            ("practice session", self.practice_tab.load_practice_state),
            ("topology table", self.topology_tab.populate_topology_table),
            ("topology visualization", self.topology_tab.populate_topology_visualization),
            ("console endpoints", self.consoles_tab.populate_console_devices),
            ("lifecycle status", self.lifecycle_tab.populate_lifecycle_status),
            ("reports", self.reports_tab.populate_reports),
        ]:
            try:
                callback()
            except Exception as exc:
                workspace_warnings.append(f"{label}: {exc}")
        if workspace_warnings:
            self.main_window.statusBar().showMessage(
                "Loaded workspace with warnings: " + "; ".join(workspace_warnings[:2])
            )
        else:
            self.main_window.statusBar().showMessage(f"Loaded workspace: {self.session.lab_dir.name}")
