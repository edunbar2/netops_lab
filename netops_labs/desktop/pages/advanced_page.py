"""Blank topologies and the offline lab audit."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

from netops_labs.desktop.panel import Panel
from netops_labs.desktop.widgets import page_header
from netops_labs.paths import APP_DIR, is_frozen_app

if TYPE_CHECKING:
    from netops_labs.desktop.main_window import MainWindow


class AdvancedPage(Panel):
    def __init__(self, main_window: MainWindow):
        super().__init__(main_window)

        layout = QVBoxLayout(self)
        layout.addWidget(
            page_header(
                "Advanced Tools", "Power-user workflows that should remain available outside the guided lab path."
            )
        )

        blank = QGroupBox("Generate Blank Topology")
        form = QFormLayout(blank)
        self.blank_topology_combo = QComboBox()
        self.blank_topology_combo.addItems(self.session.catalog_store.topologies_list())
        self.blank_name = QLineEdit()
        self.blank_name.setPlaceholderText("Optional project name")
        self.blank_no_auto = QCheckBox("Generate local/project scaffold only; do not start or push configs")
        self.blank_no_auto.setChecked(True)
        form.addRow("Topology", self.blank_topology_combo)
        form.addRow("Project Name", self.blank_name)
        form.addRow("Mode", self.blank_no_auto)
        blank_button = QPushButton("Generate Blank Topology")
        blank_button.clicked.connect(self.run_blank_topology)
        form.addRow(blank_button)
        layout.addWidget(blank)

        tools = QGroupBox("Validation")
        tools_layout = QVBoxLayout(tools)
        audit_btn = QPushButton("Run Offline Lab Audit")
        audit_btn.clicked.connect(self.run_audit)
        tools_layout.addWidget(audit_btn)
        layout.addWidget(tools)
        self.advanced_output = QPlainTextEdit()
        self.advanced_output.setReadOnly(True)
        layout.addWidget(QLabel("Tool Output"))
        layout.addWidget(self.advanced_output, 1)

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        self.advanced_output.setFont(regular)

    def run_blank_topology(self) -> None:
        topology = self.blank_topology_combo.currentText()
        if not topology:
            return
        args = self.session.generator_arguments() + ["--blank-topology", "--topology", topology]
        name = self.blank_name.text().strip()
        if name:
            args += ["--name", name]
        if self.blank_no_auto.isChecked():
            args += ["--no-auto-config", "--no-start", "--no-push-config", "--no-push-endpoints"]

        def done(code: int, output: str) -> None:
            if code == 0:
                lab_dir = self.session.find_generated_lab_dir(output)
                if lab_dir:
                    self.main_window.workspace_page.load_workspace(lab_dir)
                    self.main_window.stack.setCurrentIndex(1)

        self.main_window.run_command(args, self.advanced_output, done)

    def run_audit(self) -> None:
        audit_script = APP_DIR / "tools" / "audit_labs.py"
        if audit_script.exists() and not is_frozen_app():
            args = [sys.executable, str(audit_script)]
        else:
            args = self.session.generator_arguments() + ["--qa-report"]
        self.main_window.run_command(args, self.advanced_output)
