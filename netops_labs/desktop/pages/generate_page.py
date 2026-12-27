"""Browse the catalog and generate the selected lab."""

from __future__ import annotations

from typing import TYPE_CHECKING, Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextOption
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from netops_labs.catalog.browsing import scenario_exam_values, scenario_study_path_values
from netops_labs.desktop.panel import Panel
from netops_labs.desktop.widgets import configure_readable_text_edit, page_header

if TYPE_CHECKING:
    from netops_labs.desktop.main_window import MainWindow


class GeneratePage(Panel):
    def __init__(self, main_window: MainWindow):
        super().__init__(main_window)

        layout = QVBoxLayout(self)
        layout.addWidget(page_header("Generate Lab"))

        layout.addWidget(self._build_filters())

        splitter = QSplitter(Qt.Horizontal)
        left = QWidget()
        left_layout = QVBoxLayout(left)
        self.scenario_table = QTableWidget(0, 7)
        self.scenario_table.setHorizontalHeaderLabels(
            ["Title", "Study Path", "Domain", "Topic", "Difficulty", "Type", "Backend ID"]
        )
        self.scenario_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.scenario_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.scenario_table.itemSelectionChanged.connect(self.show_selected_scenario)
        left_layout.addWidget(self.scenario_table)
        splitter.addWidget(left)

        right = QWidget()
        right.setMinimumWidth(560)
        right.setMaximumWidth(760)
        right_layout = QVBoxLayout(right)
        right_layout.setSpacing(6)
        right_layout.setContentsMargins(6, 0, 6, 0)

        right_layout.addWidget(self._build_details(), 5)
        right_layout.addWidget(self._build_options(), 0)
        right_layout.addLayout(self._build_actions(), 0)

        self.output_text = QPlainTextEdit()
        self.output_text.setReadOnly(True)
        self.output_text.setWordWrapMode(QTextOption.NoWrap)
        self.clear_output_button.clicked.connect(self.output_text.clear)
        output_label = QLabel("Command Output")
        right_layout.addWidget(output_label)
        self.output_text.setMinimumHeight(100)
        right_layout.addWidget(self.output_text, 1)

        splitter.addWidget(right)
        splitter.setSizes([1120, 600])
        splitter.setStretchFactor(0, 5)
        splitter.setStretchFactor(1, 2)
        layout.addWidget(splitter, 1)

    def _build_filters(self) -> QGroupBox:
        filters = QGroupBox("Scenario Filters")
        filter_layout = QGridLayout(filters)
        filter_layout.setHorizontalSpacing(10)
        filter_layout.setVerticalSpacing(6)
        self.study_path_combo = QComboBox()
        self.deployment_combo = QComboBox()
        self.deployment_combo.addItems(["Default", "Legacy", "All"])
        self.domain_combo = QComboBox()
        self.topic_combo = QComboBox()
        self.difficulty_combo = QComboBox()
        self.lab_type_combo = QComboBox()
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText(
            "Search title, symptom, study path, topic, tag, exam alignment, or command..."
        )
        filter_widgets = [
            ("Study Path", self.study_path_combo),
            ("Deployment", self.deployment_combo),
            ("Domain", self.domain_combo),
            ("Topic", self.topic_combo),
            ("Difficulty", self.difficulty_combo),
            ("Type", self.lab_type_combo),
        ]
        for idx, (label, widget) in enumerate(filter_widgets):
            row = 0 if idx < 4 else 1
            col = idx if idx < 4 else idx - 4
            widget.setMinimumWidth(190 if label == "Study Path" else (150 if label == "Deployment" else 135))
            filter_layout.addWidget(QLabel(label), row * 2, col)
            filter_layout.addWidget(widget, row * 2 + 1, col)
        self.search_box.setMinimumWidth(280)
        filter_layout.addWidget(QLabel("Search"), 2, 2)
        filter_layout.addWidget(self.search_box, 3, 2, 1, 2)
        filter_layout.setColumnStretch(2, 1)
        filter_layout.setColumnStretch(3, 1)
        for combo in [
            self.study_path_combo,
            self.deployment_combo,
            self.domain_combo,
            self.topic_combo,
            self.difficulty_combo,
            self.lab_type_combo,
        ]:
            combo.currentTextChanged.connect(self.on_filter_changed)
        self.search_box.textChanged.connect(self.refresh_scenarios)
        return filters

    def _build_details(self) -> QGroupBox:
        details_box = QGroupBox("Scenario Details")
        details_layout = QVBoxLayout(details_box)
        details_layout.setContentsMargins(8, 8, 8, 8)
        self.detail_text = configure_readable_text_edit(QTextEdit())
        self.detail_text.setReadOnly(True)
        self.detail_text.setMinimumHeight(380)
        self.detail_text.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.detail_text.document().setDocumentMargin(10)
        self.detail_text.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        details_layout.addWidget(self.detail_text, 1)
        return details_box

    def _build_options(self) -> QGroupBox:
        options_box = QGroupBox("Generation Options")
        options_layout = QGridLayout(options_box)
        options_layout.setContentsMargins(8, 6, 8, 6)
        options_layout.setHorizontalSpacing(8)
        options_layout.setVerticalSpacing(4)
        self.project_name = QLineEdit()
        self.project_name.setPlaceholderText("Optional project name")
        self.project_name.setMinimumHeight(32)
        self.project_name.setMaximumWidth(300)
        self.push_config_check = QCheckBox("Push Cisco configs")
        self.push_config_check.setChecked(bool(self.session.settings.get("push_config", True)))
        self.push_endpoints_check = QCheckBox("Push endpoints")
        self.push_endpoints_check.setChecked(bool(self.session.settings.get("push_endpoints", True)))
        self.verify_check = QCheckBox("Collect verification")
        self.verify_check.setChecked(bool(self.session.settings.get("verify", False)))
        self.start_nodes_check = QCheckBox("Start nodes")
        self.start_nodes_check.setChecked(bool(self.session.settings.get("start_nodes", True)))
        self.host_type_combo = QComboBox()
        self.host_type_combo.addItems(["alpine", "rhel9", "vpcs"])
        self.host_type_combo.setCurrentText(str(self.session.settings.get("host_type", "alpine")))
        self.host_type_combo.setMinimumHeight(32)
        self.host_type_combo.setMinimumWidth(150)
        self.host_type_combo.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        options_layout.addWidget(QLabel("Project"), 0, 0)
        options_layout.addWidget(self.project_name, 0, 1, 1, 2)
        options_layout.addWidget(QLabel("Host Type"), 0, 3)
        options_layout.addWidget(self.host_type_combo, 0, 4)
        options_layout.addWidget(self.start_nodes_check, 1, 0, 1, 2)
        options_layout.addWidget(self.push_config_check, 1, 2, 1, 2)
        options_layout.addWidget(self.push_endpoints_check, 2, 0, 1, 2)
        options_layout.addWidget(self.verify_check, 2, 2, 1, 2)
        options_layout.setColumnStretch(1, 1)
        options_layout.setColumnStretch(2, 1)
        options_layout.setColumnStretch(4, 0)
        options_box.setMaximumHeight(125)
        return options_box

    def _build_actions(self) -> QGridLayout:
        action_grid = QGridLayout()
        action_grid.setHorizontalSpacing(8)
        action_grid.setVerticalSpacing(6)
        self.preflight_button = QPushButton("Check Readiness")
        self.generate_button = QPushButton("Generate Lab")
        self.open_workspace_button = QPushButton("Open Lab Workspace")
        self.open_output_button = QPushButton("Open Output Folder")
        self.clear_output_button = QPushButton("Clear Output")
        for button in [
            self.preflight_button,
            self.generate_button,
            self.open_workspace_button,
            self.open_output_button,
            self.clear_output_button,
        ]:
            button.setMinimumHeight(34)
            button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.generate_button.setObjectName("PrimaryButton")
        self.preflight_button.clicked.connect(self.run_preflight)
        self.generate_button.clicked.connect(self.run_generate)
        self.open_workspace_button.clicked.connect(lambda: self.main_window.stack.setCurrentIndex(1))
        self.open_output_button.clicked.connect(lambda: self.main_window.open_path(self.session.output_dir()))
        action_grid.addWidget(self.preflight_button, 0, 0)
        action_grid.addWidget(self.generate_button, 0, 1)
        action_grid.addWidget(self.open_workspace_button, 1, 0)
        action_grid.addWidget(self.open_output_button, 1, 1)
        action_grid.addWidget(self.clear_output_button, 2, 0, 1, 2)
        return action_grid

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        self.detail_text.setFont(regular)
        self.output_text.setFont(regular)
        self.scenario_table.verticalHeader().setDefaultSectionSize(int(max(26, min(52, 30 * scale))))

    def current_filters(self) -> Dict[str, str]:
        return {
            "study_path": self.study_path_combo.currentText() or "All",
            "deployment": self.deployment_combo.currentText() or "Default",
            "domain": self.domain_combo.currentText() or "All",
            "topic": self.topic_combo.currentText() or "All",
            "difficulty": self.difficulty_combo.currentText() or "All",
            "lab_type": self.lab_type_combo.currentText() or "All",
            "tag": "All",
            "search": self.search_box.text(),
        }

    def set_combo_values(self, combo: QComboBox, values: List[str], keep: Optional[str] = None) -> None:
        current = keep if keep is not None else combo.currentText()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("All")
        combo.addItems(values)
        if current and current in [combo.itemText(i) for i in range(combo.count())]:
            combo.setCurrentText(current)
        else:
            combo.setCurrentText("All")
        combo.blockSignals(False)

    def refresh_filters(self) -> None:
        filters = self.current_filters()
        self.set_combo_values(
            self.study_path_combo, self.session.catalog_store.all_study_paths(), filters.get("study_path", "All")
        )
        filters = self.current_filters()
        self.set_combo_values(
            self.domain_combo, self.session.catalog_store.option_values("domain", filters), filters.get("domain", "All")
        )
        filters = self.current_filters()
        self.set_combo_values(
            self.topic_combo, self.session.catalog_store.option_values("topic", filters), filters.get("topic", "All")
        )
        filters = self.current_filters()
        self.set_combo_values(
            self.difficulty_combo,
            self.session.catalog_store.option_values("difficulty", filters),
            filters.get("difficulty", "All"),
        )
        filters = self.current_filters()
        self.set_combo_values(
            self.lab_type_combo,
            self.session.catalog_store.option_values("lab_type", filters),
            filters.get("lab_type", "All"),
        )

    def on_filter_changed(self, _text: str) -> None:
        self.refresh_filters()
        self.refresh_scenarios()

    def refresh_scenarios(self) -> None:
        rows = self.session.catalog_store.filtered_scenarios(**self.current_filters())
        self.scenario_table.setRowCount(len(rows))
        for row_idx, (scenario_id, scenario) in enumerate(rows):
            values = [
                str(scenario.get("title", "")),
                ", ".join(scenario_study_path_values(scenario)),
                str(scenario.get("domain", "")),
                str(scenario.get("topic", "")),
                str(scenario.get("difficulty", "")),
                str(scenario.get("lab_type", "")),
                scenario_id,
            ]
            for col, value in enumerate(values):
                item = QTableWidgetItem(value)
                if col == 0:
                    item.setData(Qt.UserRole, scenario_id)
                self.scenario_table.setItem(row_idx, col, item)
        self.scenario_table.resizeColumnsToContents()
        self.main_window.statusBar().showMessage(f"{len(rows)} scenarios shown")
        if rows:
            self.scenario_table.selectRow(0)
        else:
            self.detail_text.clear()

    def selected_scenario_id(self) -> Optional[str]:
        row = self.scenario_table.currentRow()
        if row < 0:
            return None
        item = self.scenario_table.item(row, 0)
        scenario_id = item.data(Qt.UserRole) if item else None
        return str(scenario_id) if scenario_id else None

    def show_selected_scenario(self) -> None:
        scenario_id = self.selected_scenario_id()
        if not scenario_id:
            self.detail_text.clear()
            return
        scenario = self.session.catalog_store.scenarios.get(scenario_id, {})
        faults = scenario.get("faults", []) or []
        fault_lines = (
            "\n".join(f"- {f.get('device', 'device')}: {f.get('fault', '')}" for f in faults)
            or "- Fault details are not listed."
        )
        verification = (
            "\n".join(f"- `{command}`" for command in scenario.get("verification", []) or [])
            or "- No verification commands listed."
        )
        hints = "\n".join(f"- {h}" for h in scenario.get("hints", []) or []) or "- No hints listed."
        self.detail_text.setMarkdown(f"""
# {scenario.get("title", scenario_id)}

**Study Path:** {", ".join(scenario_study_path_values(scenario))}  
**Exam Alignment:** {", ".join(scenario_exam_values(scenario)) or "None"}  
**Domain:** {scenario.get("domain", "")}  
**Topic:** {scenario.get("topic", "")}  
**Difficulty:** {scenario.get("difficulty", "")}  
**Lab Type:** {scenario.get("lab_type", "")}  
**Topology:** `{scenario.get("topology", "")}`  
**Deployment:** {"Legacy" if scenario.get("legacy_variant") else "Default"}  
**Backend ID:** `{scenario_id}`

## Symptom

{scenario.get("symptom", "No symptom text available.")}

## Fault Summary

{fault_lines}

## Verification Commands

{verification}

## Initial Hints

{hints}
""")

    def run_preflight(self) -> None:
        scenario_id = self.selected_scenario_id()
        if not scenario_id:
            return
        args = self.session.generator_arguments() + [
            "--scenario",
            scenario_id,
            "--preflight",
            "--no-push-config",
            "--no-push-endpoints",
        ]
        self.main_window.run_command(args, self.output_text)

    def run_generate(self) -> None:
        scenario_id = self.selected_scenario_id()
        if not scenario_id:
            return
        args = self.session.generator_arguments() + ["--scenario", scenario_id]
        name = self.project_name.text().strip()
        if name:
            args += ["--name", name]
        args += ["--host-type", self.host_type_combo.currentText()]
        if not self.start_nodes_check.isChecked():
            args += ["--no-start"]
        args += ["--push-config" if self.push_config_check.isChecked() else "--no-push-config"]
        args += ["--push-endpoints" if self.push_endpoints_check.isChecked() else "--no-push-endpoints"]
        if self.verify_check.isChecked():
            args += ["--verify"]

        self.main_window.run_command(args, self.output_text, self.main_window.open_generated_lab)
