"""Choose the picture for each kind of device."""

from __future__ import annotations

from typing import Dict, List

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from netops_labs.desktop.symbols import SYMBOL_ROLE_DEFAULTS, SYMBOL_ROLE_LABELS


class SymbolMappingDialog(QDialog):
    def __init__(self, parent: QWidget, symbols: List[str], current_mappings: Dict[str, str]):
        super().__init__(parent)
        self.symbols = symbols
        self.role_combos: Dict[str, QComboBox] = {}
        self.setWindowTitle("Topology Symbol Mapping")
        layout = QVBoxLayout(self)
        intro = QLabel("Select the icon used for each topology device role. Classic GNS3 symbols are the defaults.")
        intro.setWordWrap(True)
        layout.addWidget(intro)

        form = QFormLayout()
        for role, label in SYMBOL_ROLE_LABELS.items():
            combo = QComboBox()
            combo.addItems(symbols)
            combo.setMinimumWidth(360)
            self.role_combos[role] = combo
            form.addRow(label, combo)
        self.restore_defaults()
        for role, symbol in current_mappings.items():
            if symbol in symbols:
                self.role_combos[role].setCurrentText(symbol)
        layout.addLayout(form)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel | QDialogButtonBox.RestoreDefaults)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.RestoreDefaults).clicked.connect(self.restore_defaults)
        layout.addWidget(buttons)

    def restore_defaults(self) -> None:
        for role, combo in self.role_combos.items():
            default = SYMBOL_ROLE_DEFAULTS.get(role, "")
            if default in self.symbols:
                combo.setCurrentText(default)

    def selected_symbols(self) -> Dict[str, str]:
        return {role: combo.currentText() for role, combo in self.role_combos.items()}
