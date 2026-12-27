"""Start, stop, reset or delete the deployed project of the loaded lab."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)

from netops_labs.desktop.panel import WorkspaceTab
from netops_labs.desktop.widgets import configure_readable_text_edit
from netops_labs.desktop.workers.lifecycle_worker import LifecycleWorker

if TYPE_CHECKING:
    from netops_labs.desktop.pages.workspace_page import WorkspacePage


class LifecycleTab(WorkspaceTab):
    def __init__(self, workspace: WorkspacePage):
        super().__init__(workspace)

        layout = QVBoxLayout(self)
        layout.addWidget(
            QLabel(
                "Manage the deployed GNS3 project for the currently loaded lab. Local lab files are preserved unless you delete them manually."
            )
        )

        actions = QHBoxLayout()
        refresh_btn = QPushButton("Refresh Deployment Status")
        start_btn = QPushButton("Start Nodes")
        stop_btn = QPushButton("Stop Nodes")
        reset_btn = QPushButton("Reset Nodes")
        delete_btn = QPushButton("Delete GNS3 Project")
        delete_btn.setObjectName("DangerButton")
        refresh_btn.clicked.connect(lambda: self.run_lifecycle_action("status"))
        start_btn.clicked.connect(lambda: self.run_lifecycle_action("start"))
        stop_btn.clicked.connect(lambda: self.run_lifecycle_action("stop"))
        reset_btn.clicked.connect(lambda: self.run_lifecycle_action("reset"))
        delete_btn.clicked.connect(self.confirm_delete_gns3_project)
        for button in (refresh_btn, start_btn, stop_btn, reset_btn, delete_btn):
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)

        self.lifecycle_status = configure_readable_text_edit(QTextEdit())
        self.lifecycle_status.setReadOnly(True)
        self.lifecycle_status.setMarkdown(
            "# Deployment Lifecycle\n\nLoad or generate a deployed lab to manage its GNS3 project lifecycle."
        )
        layout.addWidget(self.lifecycle_status, 1)

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        self.lifecycle_status.setFont(regular)

    def populate_lifecycle_status(self, details: Optional[Dict[str, Any]] = None, message: str = "") -> None:
        server = self.session.gns3_server_for_lab()
        project_id = self.session.gns3_project_id_for_lab()
        node_ids = self.session.gns3_node_ids_for_lab()
        lines = ["# Deployment Lifecycle"]
        if message:
            lines.append(f"\n**Last action:** {message}")
        lines.append(f"\n**GNS3 server:** `{server or 'not configured'}`")
        lines.append(f"**Project ID:** `{project_id or 'not available'}`")
        lines.append(f"**Tracked nodes:** {len(node_ids)}")
        if not project_id:
            lines.append(
                "\nThis lab does not currently have a GNS3 project ID in its metadata. Generate/deploy the lab first, then reload the workspace."
            )
        if details:
            project = details.get("project") or {}
            if project:
                lines.append("\n## Project")
                lines.append(f"- Name: `{project.get('name', project.get('project_name', 'unknown'))}`")
                lines.append(f"- Status: `{project.get('status', 'unknown')}`")
            nodes = details.get("nodes") or {}
            if nodes:
                lines.append("\n## Nodes")
                for node_id, info in nodes.items():
                    if isinstance(info, dict):
                        name = info.get("name") or info.get("node_name") or node_id
                        status = info.get("status") or info.get("error") or "requested"
                        lines.append(f"- `{name}` / `{node_id}`: {status}")
                    else:
                        lines.append(f"- `{node_id}`: {info}")
        self.lifecycle_status.setMarkdown("\n".join(lines))

    def run_lifecycle_action(self, action: str) -> None:
        if not self.session.last_lab_dir:
            QMessageBox.information(self, "No lab loaded", "Load or generate a deployed lab first.")
            return
        server = self.session.gns3_server_for_lab()
        project_id = self.session.gns3_project_id_for_lab()
        node_ids = self.session.gns3_node_ids_for_lab()
        if not server or not project_id:
            QMessageBox.warning(
                self,
                "Deployment metadata missing",
                "The loaded lab does not include enough GNS3 deployment metadata for lifecycle control.",
            )
            return
        self.lifecycle_status.setMarkdown(
            f"# Deployment Lifecycle\n\nRunning `{action}` against project `{project_id}`..."
        )
        worker = LifecycleWorker(action, server, project_id, node_ids)
        self.main_window.track_thread(worker)
        worker.finished.connect(self.on_lifecycle_finished)
        worker.start()

    def on_lifecycle_finished(self, ok: bool, message: str, details: Dict[str, Any]) -> None:
        self.populate_lifecycle_status(details, message)
        self.main_window.statusBar().showMessage(message)
        if not ok:
            QMessageBox.warning(self, "Lifecycle action failed", message)

    def confirm_delete_gns3_project(self) -> None:
        project_id = self.session.gns3_project_id_for_lab()
        if not project_id:
            QMessageBox.information(self, "No deployed project", "No GNS3 project ID is available for the loaded lab.")
            return
        response = QMessageBox.question(
            self,
            "Delete GNS3 project?",
            "This deletes the deployed GNS3 project from the configured server. Local generated lab files will be kept. Continue?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if response == QMessageBox.Yes:
            self.run_lifecycle_action("delete")
