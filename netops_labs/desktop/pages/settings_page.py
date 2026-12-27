"""Edit and save the application settings."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from netops_labs.catalog.browsing import CatalogStore
from netops_labs.desktop.panel import Panel
from netops_labs.desktop.symbol_dialog import SymbolMappingDialog
from netops_labs.desktop.symbols import available_symbol_paths, merged_symbol_mappings
from netops_labs.desktop.theme import normalize_qt_theme, qt_theme_names
from netops_labs.desktop.widgets import configure_readable_text_edit, page_header
from netops_labs.paths import DEFAULT_OUTPUT_DIR, LOCAL_SETTINGS, SYMBOLS_DIR, is_frozen_app
from netops_labs.settings import save_settings
from netops_labs.version import APP_VERSION

if TYPE_CHECKING:
    from netops_labs.desktop.main_window import MainWindow


class SettingsPage(Panel):
    def __init__(self, main_window: MainWindow):
        super().__init__(main_window)

        layout = QVBoxLayout(self)
        layout.addWidget(
            page_header(
                "Settings",
                "Configure Qt appearance, GNS3 connection defaults, generation behavior, and endpoint credentials.",
            )
        )

        box = QGroupBox("Application Settings")
        form = QFormLayout(box)
        self.settings_theme = QComboBox()
        self.settings_theme.addItems(qt_theme_names())
        self.settings_theme.setCurrentText(normalize_qt_theme(self.session.settings.get("theme", "darkly")))
        self.settings_server = QLineEdit(str(self.session.settings.get("gns3_server", "")))
        default_output = str(DEFAULT_OUTPUT_DIR if is_frozen_app() else "generated_labs")
        self.settings_output = QLineEdit(str(self.session.settings.get("output_dir", default_output)))
        out_browse = QPushButton("Browse")
        out_browse.clicked.connect(self.browse_output_dir)
        out_row = QWidget()
        out_l = QHBoxLayout(out_row)
        out_l.setContentsMargins(0, 0, 0, 0)
        out_l.addWidget(self.settings_output, 1)
        out_l.addWidget(out_browse)
        self.settings_host_type = QComboBox()
        self.settings_host_type.addItems(["alpine", "rhel9", "vpcs"])
        self.settings_host_type.setCurrentText(str(self.session.settings.get("host_type", "alpine")))
        self.settings_push_config = QCheckBox("Push Cisco configs by default")
        self.settings_push_config.setChecked(bool(self.session.settings.get("push_config", True)))
        self.settings_push_endpoints = QCheckBox("Push supported endpoint configs by default")
        self.settings_push_endpoints.setChecked(bool(self.session.settings.get("push_endpoints", True)))
        self.settings_verify = QCheckBox("Collect verification output by default")
        self.settings_verify.setChecked(bool(self.session.settings.get("verify", False)))
        self.settings_linux_user = QLineEdit(str(self.session.settings.get("linux_endpoint_username", "root")))
        self.settings_linux_password = QLineEdit(str(self.session.settings.get("linux_endpoint_password", "")))
        self.settings_linux_password.setEchoMode(QLineEdit.Password)
        self.settings_endpoint_timeout = QSpinBox()
        self.settings_endpoint_timeout.setRange(10, 1800)
        self.settings_endpoint_timeout.setValue(int(self.session.settings.get("endpoint_timeout", 180)))
        self.settings_console_timeout = QSpinBox()
        self.settings_console_timeout.setRange(30, 3600)
        self.settings_console_timeout.setValue(int(self.session.settings.get("console_timeout", 420)))

        form.addRow("Qt Theme", self.settings_theme)
        form.addRow("GNS3 Server", self.settings_server)
        form.addRow("Output Directory", out_row)
        form.addRow("Host Type", self.settings_host_type)
        form.addRow("Cisco Configs", self.settings_push_config)
        form.addRow("Endpoints", self.settings_push_endpoints)
        form.addRow("Verification", self.settings_verify)
        form.addRow("Linux Endpoint User", self.settings_linux_user)
        form.addRow("Linux Endpoint Password", self.settings_linux_password)
        form.addRow("Endpoint Timeout", self.settings_endpoint_timeout)
        form.addRow("Console Timeout", self.settings_console_timeout)
        symbol_button = QPushButton("Choose Topology Symbols…")
        symbol_button.clicked.connect(self.open_symbol_mapping_dialog)
        form.addRow("Topology Icons", symbol_button)
        layout.addWidget(box)

        actions = QHBoxLayout()
        save_btn = QPushButton("Save Settings")
        apply_theme_btn = QPushButton("Apply Theme")
        reload_btn = QPushButton("Reload Catalog")
        save_btn.clicked.connect(self.save_form)
        apply_theme_btn.clicked.connect(lambda: self.main_window.apply_qt_theme(self.settings_theme.currentText()))
        reload_btn.clicked.connect(self.reload_catalog)
        actions.addWidget(save_btn)
        actions.addWidget(apply_theme_btn)
        actions.addWidget(reload_btn)
        actions.addStretch(1)
        layout.addLayout(actions)

        notes = configure_readable_text_edit(QTextEdit())
        notes.setReadOnly(True)
        notes.setMarkdown(f"""
# NetOps Labs {APP_VERSION}

Version: `{APP_VERSION}`

NetOps Labs {APP_VERSION} is a stabilization patch for generation visibility, GNS3 API efficiency, and release workflow guardrails.

- The application now presents itself as NetOps Labs.
- Study Path is the primary catalog filter.
- Exam alignment is preserved as secondary metadata.
- Lab Type remains a first-class filter for build, troubleshoot, verify, mixed, hardening, and explore workflows.
- Lab generation output now streams while the generator is running.
- Existing 3.x generated labs and workspace metadata remain compatible.
- The GNS3 Projects page continues to manage existing server projects and stale generated projects.
""")
        layout.addWidget(notes, 1)

    def browse_output_dir(self) -> None:
        path = QFileDialog.getExistingDirectory(self, "Select output directory", str(self.session.output_dir()))
        if path:
            self.settings_output.setText(path)

    def open_symbol_mapping_dialog(self) -> None:
        symbols = available_symbol_paths()
        if not symbols:
            QMessageBox.warning(self, "No symbols found", f"No symbol files were found under {SYMBOLS_DIR}.")
            return
        dialog = SymbolMappingDialog(self, symbols, merged_symbol_mappings(self.session.settings))
        if dialog.exec() == QDialog.Accepted:
            self.session.settings["topology_symbol_map"] = dialog.selected_symbols()
            save_settings(self.session.settings)
            self.main_window.workspace_page.topology_tab.populate_topology_visualization()
            QMessageBox.information(
                self, "Topology symbols saved", "Topology symbol mappings were saved to local settings."
            )

    def save_form(self) -> None:
        self.session.settings.update(
            {
                "theme": normalize_qt_theme(self.settings_theme.currentText()),
                "gns3_server": self.settings_server.text().strip(),
                "output_dir": self.settings_output.text().strip()
                or str(DEFAULT_OUTPUT_DIR if is_frozen_app() else "generated_labs"),
                "host_type": self.settings_host_type.currentText(),
                "push_config": self.settings_push_config.isChecked(),
                "push_endpoints": self.settings_push_endpoints.isChecked(),
                "verify": self.settings_verify.isChecked(),
                "linux_endpoint_username": self.settings_linux_user.text().strip() or "root",
                "linux_endpoint_password": self.settings_linux_password.text(),
                "endpoint_timeout": self.settings_endpoint_timeout.value(),
                "console_timeout": self.settings_console_timeout.value(),
            }
        )
        save_settings(self.session.settings)
        self.main_window.apply_qt_theme(self.session.settings["theme"])
        self.main_window.generate_page.host_type_combo.setCurrentText(
            str(self.session.settings.get("host_type", "alpine"))
        )
        self.main_window.generate_page.push_config_check.setChecked(
            bool(self.session.settings.get("push_config", True))
        )
        self.main_window.generate_page.push_endpoints_check.setChecked(
            bool(self.session.settings.get("push_endpoints", True))
        )
        self.main_window.generate_page.verify_check.setChecked(bool(self.session.settings.get("verify", False)))
        self.main_window.statusBar().showMessage("Settings saved")
        QMessageBox.information(self, "Settings saved", f"Settings saved to {LOCAL_SETTINGS}")

    def reload_catalog(self) -> None:
        self.session.catalog_store = CatalogStore()
        self.main_window.generate_page.refresh_filters()
        self.main_window.generate_page.refresh_scenarios()
        self.main_window.advanced_page.blank_topology_combo.clear()
        self.main_window.advanced_page.blank_topology_combo.addItems(self.session.catalog_store.topologies_list())
        self.main_window.statusBar().showMessage("Catalog reloaded")
