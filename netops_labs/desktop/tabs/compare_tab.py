"""Compare a starter config with its answer key."""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import TYPE_CHECKING, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
)

from netops_labs.desktop.panel import WorkspaceTab
from netops_labs.desktop.widgets import configure_readable_text_edit

if TYPE_CHECKING:
    from netops_labs.desktop.pages.workspace_page import WorkspacePage


class CompareTab(WorkspaceTab):
    def __init__(self, workspace: WorkspacePage):
        super().__init__(workspace)

        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.compare_device_combo = QComboBox()
        refresh_btn = QPushButton("Refresh Devices")
        refresh_btn.clicked.connect(self.populate_compare_devices)
        controls.addWidget(QLabel("Device:"))
        controls.addWidget(self.compare_device_combo)
        controls.addWidget(refresh_btn)
        controls.addStretch(1)
        layout.addLayout(controls)
        splitter = QSplitter(Qt.Horizontal)
        self.compare_left = QPlainTextEdit()
        self.compare_left.setReadOnly(True)
        self.compare_right = QPlainTextEdit()
        self.compare_right.setReadOnly(True)
        self.compare_diff = configure_readable_text_edit(QTextEdit())
        self.compare_diff.setReadOnly(True)
        font = QFont("Courier New")
        font.setStyleHint(QFont.Monospace)
        self.compare_left.setFont(font)
        self.compare_right.setFont(font)
        splitter.addWidget(self.compare_left)
        splitter.addWidget(self.compare_right)
        splitter.setSizes([800, 800])
        layout.addWidget(splitter, 1)
        layout.addWidget(QLabel("Highlighted Diff"))
        layout.addWidget(self.compare_diff, 1)
        self.compare_device_combo.currentTextChanged.connect(self.load_compare_device)

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        self.compare_left.setFont(monospace)
        self.compare_right.setFont(monospace)

    def populate_compare_devices(self) -> None:
        if not self.session.last_lab_dir:
            return
        initial_dirs = [self.session.last_lab_dir / "startup_configs", self.session.last_lab_dir / "starter_configs"]
        answer_dir = self.session.last_lab_dir / "answer_key_configs"
        names = set()
        for d in initial_dirs + [answer_dir]:
            if d.exists():
                names.update(p.name for p in d.iterdir() if p.is_file() and p.suffix.lower() in {".cfg", ".txt", ".sh"})
        self.compare_device_combo.blockSignals(True)
        current = self.compare_device_combo.currentText()
        self.compare_device_combo.clear()
        for name in sorted(names):
            self.compare_device_combo.addItem(name)
        if current in names:
            self.compare_device_combo.setCurrentText(current)
        self.compare_device_combo.blockSignals(False)
        self.load_compare_device()

    def load_compare_device(self) -> None:
        if not self.session.last_lab_dir:
            return
        name = self.compare_device_combo.currentText()
        if not name:
            self.compare_left.setPlainText("No comparable configs found.")
            self.compare_right.setPlainText("No comparable configs found.")
            return
        left_path = None
        for d in [
            self.session.last_lab_dir / "startup_configs",
            self.session.last_lab_dir / "starter_configs",
            self.session.last_lab_dir / "blank_topology_configs",
        ]:
            if (d / name).exists():
                left_path = d / name
                break
        right_path = self.session.last_lab_dir / "answer_key_configs" / name

        def read_or_note(path: Optional[Path], label: str) -> str:
            if path and path.exists():
                try:
                    return f"# {label}: {path.name}\n" + path.read_text(encoding="utf-8")
                except Exception as exc:
                    return f"Could not read {path}: {exc}"
            return f"No {label} config found for {name}."

        left_text = read_or_note(left_path, "starter")
        right_text = read_or_note(right_path if right_path.exists() else None, "answer-key")
        self.compare_left.setPlainText(left_text)
        self.compare_right.setPlainText(right_text)
        diff = difflib.HtmlDiff(wrapcolumn=120).make_table(
            left_text.splitlines(),
            right_text.splitlines(),
            fromdesc="Starter",
            todesc="Answer Key",
            context=True,
            numlines=3,
        )
        self.compare_diff.setHtml(
            "<style>table.diff{font-family:monospace;font-size:12px;} .diff_add{background:#14532d;} .diff_chg{background:#854d0e;} .diff_sub{background:#7f1d1d;}</style>"
            + diff
        )
