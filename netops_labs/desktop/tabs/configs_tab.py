"""Read the device configs of the loaded lab."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QLabel, QPlainTextEdit, QVBoxLayout

from netops_labs.desktop.panel import WorkspaceTab

if TYPE_CHECKING:
    from netops_labs.desktop.pages.workspace_page import WorkspacePage


class ConfigsTab(WorkspaceTab):
    def __init__(self, workspace: WorkspacePage):
        super().__init__(workspace)

        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.config_set_combo = QComboBox()
        self.device_combo = QComboBox()
        controls.addWidget(QLabel("Config Set:"))
        controls.addWidget(self.config_set_combo)
        controls.addWidget(QLabel("Device:"))
        controls.addWidget(self.device_combo)
        controls.addStretch(1)
        self.config_set_combo.currentTextChanged.connect(self.populate_devices)
        self.device_combo.currentTextChanged.connect(self.load_selected_config)
        layout.addLayout(controls)
        self.config_view = QPlainTextEdit()
        self.config_view.setReadOnly(True)
        font = QFont("Courier New")
        font.setStyleHint(QFont.Monospace)
        self.config_view.setFont(font)
        layout.addWidget(self.config_view, 1)

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        self.config_view.setFont(monospace)

    def populate_config_sets(self) -> None:
        self.config_set_combo.blockSignals(True)
        self.config_set_combo.clear()
        config_sets = self.session.lab_metadata.get("config_sets", {}) if self.session.lab_metadata else {}
        if not config_sets and self.session.lab_dir:
            for name in ["startup_configs", "starter_configs", "answer_key_configs", "blank_topology_configs"]:
                if (self.session.lab_dir / name).exists():
                    config_sets[name] = name
        for key, relative_path in config_sets.items():
            if (self.session.lab_dir / relative_path).exists():
                self.config_set_combo.addItem(key, relative_path)
        self.config_set_combo.blockSignals(False)
        self.populate_devices()
        self.workspace.compare_tab.populate_compare_devices()

    def populate_devices(self) -> None:
        # Preserve the selected device filename when switching between Initial
        # and Answer Key config sets. This keeps the learner anchored on the
        # same device while comparing config versions.
        previous_name = self.device_combo.currentText()
        self.device_combo.blockSignals(True)
        self.device_combo.clear()
        relative_path = self.config_set_combo.currentData()
        config_dir = self.session.lab_dir / relative_path if self.session.lab_dir and relative_path else None
        names = []
        if config_dir and config_dir.exists():
            files = sorted(
                [p for p in config_dir.iterdir() if p.is_file() and p.suffix.lower() in {".cfg", ".txt", ".sh"}]
            )
            for path in files:
                names.append(path.name)
                self.device_combo.addItem(path.name, str(path))
        if previous_name and previous_name in names:
            self.device_combo.setCurrentText(previous_name)
        self.device_combo.blockSignals(False)
        self.load_selected_config()

    def load_selected_config(self) -> None:
        path_text = self.device_combo.currentData()
        if not path_text:
            self.config_view.setPlainText("No configs found for this set.")
            return
        path = Path(path_text)
        try:
            self.config_view.setPlainText(path.read_text(encoding="utf-8"))
        except Exception as exc:
            self.config_view.setPlainText(f"Could not read {path}: {exc}")
