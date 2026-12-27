"""Walk through the guided steps and hints of the loaded lab."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QGridLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QTextEdit,
    QVBoxLayout,
)

from netops_labs.desktop.panel import WorkspaceTab
from netops_labs.desktop.widgets import configure_readable_text_edit
from netops_labs.settings import read_json

if TYPE_CHECKING:
    from netops_labs.desktop.pages.workspace_page import WorkspacePage


class GuidedTab(WorkspaceTab):
    def __init__(self, workspace: WorkspacePage):
        super().__init__(workspace)
        self.learning_mode = "Student"
        self.guided_step_records: List[Dict[str, Any]] = []
        self.hint_records: List[Dict[str, Any]] = []
        self.guided_steps: List[Tuple[str, str]] = []
        self.current_hint_index = 0
        self.current_guided_step_index = 0
        self.completed_guided_step_ids: set[str] = set()
        self.completed_guided_steps = 0

        layout = QVBoxLayout(self)
        layout.addLayout(self._build_controls())

        splitter = QSplitter(Qt.Horizontal)
        self.guided_step_list = QListWidget()
        self.guided_step_list.setMinimumWidth(280)
        self.guided_step_list.setMaximumWidth(420)
        self.guided_step_list.currentRowChanged.connect(self.on_guided_step_selected)
        splitter.addWidget(self.guided_step_list)

        right = QSplitter(Qt.Vertical)
        self.guided_view = configure_readable_text_edit(QTextEdit())
        self.guided_view.setReadOnly(True)
        self.guided_view.setMarkdown(
            "# Guided Practice\n\n"
            "Generate or load a lab to begin. The guided practice view presents explicit steps, "
            "suggested commands, revealable hints, and visible completion state."
        )
        right.addWidget(self.guided_view)

        self.guided_hint_view = configure_readable_text_edit(QTextEdit())
        self.guided_hint_view.setReadOnly(True)
        self.guided_hint_view.setMaximumHeight(220)
        self.guided_hint_view.setMarkdown("# Hints\n\nHints appear here as you reveal them for the current step.")
        right.addWidget(self.guided_hint_view)
        right.setSizes([620, 180])
        splitter.addWidget(right)
        splitter.setSizes([320, 1000])
        layout.addWidget(splitter, 1)

    def _build_controls(self) -> QGridLayout:
        controls = QGridLayout()
        controls.setHorizontalSpacing(8)
        controls.setVerticalSpacing(6)
        self.learning_mode_combo = QComboBox()
        self.learning_mode_combo.addItems(["Student", "Explorer", "Instructor"])
        self.learning_mode_combo.setCurrentText(self.learning_mode)
        self.learning_mode_combo.setMinimumWidth(180)
        self.learning_mode_combo.setMinimumHeight(38)
        self.learning_mode_combo.view().setMinimumWidth(180)
        self.learning_mode_combo.currentTextChanged.connect(self.on_learning_mode_changed)

        self.prev_step_button = QPushButton("Previous Step")
        self.next_step_button = QPushButton("Next Step")
        self.reveal_hint_button = QPushButton("Reveal Hint")
        self.mark_step_button = QPushButton("Mark Step Complete")
        self.copy_commands_button = QPushButton("Copy Suggested Commands")
        self.open_answer_key_button = QPushButton("Open Answer Key")
        self.guided_open_console_button = QPushButton("Open Consoles")
        self.guided_open_topology_button = QPushButton("Open Topology")
        self.prev_step_button.clicked.connect(self.previous_guided_step)
        self.next_step_button.clicked.connect(self.next_guided_step)
        self.reveal_hint_button.clicked.connect(self.reveal_next_hint)
        self.mark_step_button.clicked.connect(self.mark_guided_step_complete)
        self.copy_commands_button.clicked.connect(self.copy_current_step_commands)
        self.open_answer_key_button.clicked.connect(self.open_answer_key_from_guided)
        self.guided_open_console_button.clicked.connect(lambda: self.workspace.select_workspace_tab("Consoles"))
        self.guided_open_topology_button.clicked.connect(lambda: self.workspace.select_workspace_tab("Topology"))

        controls.addWidget(QLabel("Learning Mode:"), 0, 0)
        controls.addWidget(self.learning_mode_combo, 0, 1)
        buttons = [
            self.prev_step_button,
            self.next_step_button,
            self.reveal_hint_button,
            self.mark_step_button,
            self.copy_commands_button,
            self.guided_open_console_button,
            self.guided_open_topology_button,
            self.open_answer_key_button,
        ]
        for idx, button in enumerate(buttons):
            button.setMinimumHeight(38)
            button.setMinimumWidth(150 if button is not self.copy_commands_button else 210)
            button.setSizePolicy(QSizePolicy.MinimumExpanding, QSizePolicy.Fixed)
            row = 0 if idx < 4 else 1
            # Keep the second row aligned with the first button column instead
            # of starting under the Learning Mode label/dropdown.
            col = idx + 2 if idx < 4 else idx - 2
            controls.addWidget(button, row, col)
        controls.setColumnStretch(5, 1)
        return controls

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        self.guided_view.setFont(regular)
        self.guided_hint_view.setFont(regular)

    def guided_progress_path(self) -> Optional[Path]:
        if not self.session.lab_dir:
            return None
        return self.session.lab_dir / ".guided_progress.json"

    def load_guided_progress(self) -> None:
        path = self.guided_progress_path()
        data = read_json(path) if path and path.exists() else {}
        saved_mode = str(data.get("learning_mode", self.learning_mode or "Student"))
        if saved_mode in {"Student", "Explorer", "Instructor"}:
            self.learning_mode = saved_mode
            self.learning_mode_combo.blockSignals(True)
            self.learning_mode_combo.setCurrentText(saved_mode)
            self.learning_mode_combo.blockSignals(False)
        try:
            self.current_hint_index = int(data.get("current_hint_index", self.current_hint_index))
        except Exception:
            self.current_hint_index = 0
        try:
            self.current_guided_step_index = int(data.get("current_step_index", self.current_guided_step_index))
        except Exception:
            self.current_guided_step_index = 0
        completed_ids = data.get("completed_step_ids", [])
        self.completed_guided_step_ids = (
            set(str(item) for item in completed_ids if item) if isinstance(completed_ids, list) else set()
        )
        try:
            self.completed_guided_steps = int(data.get("completed_guided_steps", len(self.completed_guided_step_ids)))
        except Exception:
            self.completed_guided_steps = len(self.completed_guided_step_ids)
        if self.learning_mode != "Student":
            self.current_hint_index = len(self.hint_records) or len(self.guided_steps)
        max_steps = max(0, len(self.guided_steps) - 1)
        self.current_guided_step_index = max(0, min(self.current_guided_step_index, max_steps))

    def save_guided_progress(self) -> None:
        path = self.guided_progress_path()
        if not path:
            return
        data = {
            "schema_version": "3.0-beta1",
            "learning_mode": self.learning_mode,
            "current_hint_index": self.current_hint_index,
            "current_step_index": self.current_guided_step_index,
            "completed_guided_steps": len(self.completed_guided_step_ids),
            "completed_step_ids": sorted(self.completed_guided_step_ids),
        }
        try:
            path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception as exc:
            self.main_window.statusBar().showMessage(f"Could not save guided progress: {exc}")

    def on_learning_mode_changed(self, mode: str) -> None:
        self.learning_mode = mode or "Student"
        if self.learning_mode != "Student":
            self.current_hint_index = len(self.hint_records) or len(self.guided_steps)
        self.save_guided_progress()
        self.render_guided_learning()

    def parse_guided_steps(self) -> None:
        """Load explicit 3.0 guided steps/hints when available, falling back to generated defaults."""
        self.guided_step_records = []
        self.hint_records = []
        if self.session.lab_dir:
            steps_path = self.session.lab_dir / "content" / "guided_steps.json"
            hints_path = self.session.lab_dir / "content" / "hints.json"
            try:
                if steps_path.exists():
                    data = json.loads(steps_path.read_text(encoding="utf-8"))
                    if isinstance(data, list):
                        self.guided_step_records = [item for item in data if isinstance(item, dict)]
                if hints_path.exists():
                    data = json.loads(hints_path.read_text(encoding="utf-8"))
                    if isinstance(data, list):
                        self.hint_records = [item for item in data if isinstance(item, dict)]
            except Exception as exc:
                self.main_window.statusBar().showMessage(f"Could not parse structured guided content: {exc}")

        if not self.guided_step_records:
            fallback = [
                {
                    "id": "understand-scenario",
                    "title": "Understand the scenario",
                    "objective": "Read the scenario brief and identify the intended behavior.",
                    "instructions": "Start by reviewing the scenario, requirements, and topology before changing configuration.",
                    "suggested_commands": [],
                    "completion_criteria": "You can summarize the reported issue and success criteria.",
                },
                {
                    "id": "confirm-symptom",
                    "title": "Confirm the symptom",
                    "objective": "Prove the failure from the device CLI.",
                    "instructions": "Use show and ping commands to confirm what is broken before editing config.",
                    "suggested_commands": ["show ip interface brief", "show ip route", "ping <destination>"],
                    "completion_criteria": "You have confirmed the failure from at least one relevant device.",
                },
                {
                    "id": "inspect-state",
                    "title": "Inspect relevant state",
                    "objective": "Narrow the fault domain.",
                    "instructions": "Use the topology map and configuration viewer to decide which device, link, or protocol relationship deserves attention.",
                    "suggested_commands": ["show running-config", "show protocols"],
                    "completion_criteria": "You can name the likely fault area and explain why.",
                },
                {
                    "id": "fix-and-verify",
                    "title": "Apply and verify the fix",
                    "objective": "Make the smallest defensible change and prove recovery.",
                    "instructions": "Apply a minimal correction, then run verification commands from more than one point of view.",
                    "suggested_commands": [
                        "show ip route",
                        "ping <destination>",
                        "show running-config | section <feature>",
                    ],
                    "completion_criteria": "The required reachability or control-plane behavior is restored.",
                },
            ]
            self.guided_step_records = fallback
        # Normalize IDs/titles and legacy tuple list.
        for idx, step in enumerate(self.guided_step_records, start=1):
            step.setdefault("id", f"step-{idx}")
            step.setdefault("title", f"Step {idx}")
            step.setdefault("objective", "")
            step.setdefault("instructions", "")
            step.setdefault("suggested_commands", [])
            step.setdefault("completion_criteria", "")
        self.guided_steps = [(str(s.get("title")), str(s.get("instructions"))) for s in self.guided_step_records]
        self.current_guided_step_index = max(
            0, min(self.current_guided_step_index, max(0, len(self.guided_step_records) - 1))
        )
        if self.learning_mode != "Student":
            self.current_hint_index = len(self.hint_records) or len(self.guided_step_records)
        else:
            self.current_hint_index = max(
                0, min(self.current_hint_index, len(self.hint_records) or len(self.guided_step_records))
            )
        self.completed_guided_steps = len(self.completed_guided_step_ids)

    def current_guided_step(self) -> Dict[str, Any]:
        if not self.guided_step_records:
            return {}
        idx = max(0, min(self.current_guided_step_index, len(self.guided_step_records) - 1))
        return self.guided_step_records[idx]

    def hint_matches_step(self, hint: Dict[str, Any], step: Dict[str, Any]) -> bool:
        step_id = str(step.get("id", ""))
        return str(hint.get("step_id", "")) in {"", step_id} or str(hint.get("step", "")) in {"", step_id}

    def populate_guided_step_list(self) -> None:
        self.guided_step_list.blockSignals(True)
        self.guided_step_list.clear()
        completed = self.completed_guided_step_ids
        for idx, step in enumerate(self.guided_step_records, start=1):
            step_id = str(step.get("id", f"step-{idx}"))
            marker = "✅" if step_id in completed else "⬜"
            self.guided_step_list.addItem(f"{marker} {idx}. {step.get('title', f'Step {idx}')}")
        if self.guided_step_records:
            self.guided_step_list.setCurrentRow(self.current_guided_step_index)
        self.guided_step_list.blockSignals(False)

    def render_guided_learning(self) -> None:
        self.populate_guided_step_list()
        total = len(self.guided_step_records)
        completed = len(self.completed_guided_step_ids)
        step = self.current_guided_step()
        if not step:
            self.guided_view.setMarkdown("# Guided Practice\n\nLoad or generate a lab to begin.")
            return
        idx = self.current_guided_step_index + 1
        commands = step.get("suggested_commands") or []
        command_text = (
            "\n".join(f"- `{command}`" for command in commands if command)
            or "- No specific commands are attached to this step. Use the scenario context and topology to decide what to inspect."
        )
        devices = step.get("devices") or step.get("related_devices") or []
        device_text = (
            ", ".join(str(d) for d in devices)
            if devices
            else "Use the topology and configs to choose the relevant device(s)."
        )
        criteria = (
            step.get("completion_criteria") or "You can explain what you checked and why you are ready to move on."
        )
        mode_note = {
            "Student": "Student mode reveals hints progressively and guards full solutions.",
            "Explorer": "Explorer mode keeps the workspace open while still tracking progress.",
            "Instructor": "Instructor mode exposes solution material more directly.",
        }.get(self.learning_mode, "")
        self.guided_view.setMarkdown(f"""# Guided Practice Step {idx} of {total}: {step.get("title", "Untitled step")}


**Mode:** {self.learning_mode} — {mode_note}

**Progress:** {completed}/{total} step(s) complete.


## Objective

{step.get("objective", "")}


## What to do

{step.get("instructions", "")}


## Suggested commands

{command_text}


## Related devices

{device_text}


## Completion criteria

{criteria}


## Helpful workspace actions

- Use the **Topology** tab to confirm device/interface relationships.
- Use the **Configs** tab to inspect starter or answer-key configs.
- Use the **Consoles** tab to connect to deployed devices.
- Use **Copy Suggested Commands** to copy this step's commands to your clipboard.
""")
        self.render_guided_hints()

    def render_guided_hints(self) -> None:
        step = self.current_guided_step()
        hints = [h for h in self.hint_records if self.hint_matches_step(h, step)]
        if not hints:
            # Fall back to all hints when step-specific mapping is unavailable.
            hints = list(self.hint_records)
        visible_count = len(hints) if self.learning_mode != "Student" else min(self.current_hint_index, len(hints))
        parts = [f"# Hints for: {step.get('title', 'Current Step')}"]
        if visible_count <= 0:
            parts.append(
                "No hints revealed yet. Use **Reveal Hint** when you want a nudge without opening the answer key."
            )
        else:
            for hint in hints[:visible_count]:
                parts.append(f"## {hint.get('title', 'Hint')}\n\n{hint.get('body') or hint.get('text') or ''}")
        hidden = max(0, len(hints) - visible_count)
        if hidden and self.learning_mode == "Student":
            parts.append(f"*{hidden} hint(s) still hidden for this step.*")
        self.guided_hint_view.setMarkdown("\n\n".join(parts))

    def on_guided_step_selected(self, row: int) -> None:
        if row < 0 or row >= len(self.guided_step_records):
            return
        self.current_guided_step_index = row
        if self.learning_mode == "Student":
            self.current_hint_index = 0
        self.save_guided_progress()
        self.render_guided_learning()

    def previous_guided_step(self) -> None:
        if self.current_guided_step_index > 0:
            self.current_guided_step_index -= 1
            self.save_guided_progress()
            self.render_guided_learning()

    def next_guided_step(self) -> None:
        if self.current_guided_step_index < len(self.guided_step_records) - 1:
            self.current_guided_step_index += 1
            self.save_guided_progress()
            self.render_guided_learning()

    def reveal_next_hint(self) -> None:
        step = self.current_guided_step()
        hints = [h for h in self.hint_records if self.hint_matches_step(h, step)]
        if not hints:
            hints = list(self.hint_records)
        if self.current_hint_index < len(hints):
            self.current_hint_index += 1
        self.save_guided_progress()
        self.render_guided_learning()

    def mark_guided_step_complete(self) -> None:
        step = self.current_guided_step()
        if step:
            self.completed_guided_step_ids.add(str(step.get("id", f"step-{self.current_guided_step_index + 1}")))
        self.completed_guided_steps = len(self.completed_guided_step_ids)
        self.main_window.statusBar().showMessage("Guided practice step marked complete for this generated lab.")
        if self.current_guided_step_index < len(self.guided_step_records) - 1:
            self.current_guided_step_index += 1
            self.current_hint_index = 0
        self.save_guided_progress()
        self.render_guided_learning()
        self.workspace.practice_tab.populate_practice_workspace()

    def copy_current_step_commands(self) -> None:
        step = self.current_guided_step()
        commands = [str(command) for command in (step.get("suggested_commands") or []) if command]
        if not commands:
            QMessageBox.information(self, "No commands", "This step does not have specific suggested commands.")
            return
        QApplication.clipboard().setText("\n".join(commands))
        self.main_window.statusBar().showMessage("Suggested commands copied to clipboard.")

    def open_answer_key_from_guided(self) -> None:
        if self.learning_mode != "Instructor":
            response = QMessageBox.question(
                self,
                "Reveal answer key?",
                "This opens the full solution. Continue?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if response != QMessageBox.Yes:
                return
            self.workspace.practice_tab.practice_state["answer_key_revealed"] = True
            self.workspace.practice_tab.save_practice_state()
            self.workspace.practice_tab.populate_practice_workspace()
        if not self.session.lab_dir:
            return
        self.workspace.practice_tab.practice_state["answer_key_revealed"] = True
        self.workspace.practice_tab.save_practice_state()
        self.workspace.practice_tab.populate_practice_workspace()
        path = self.session.lab_dir / "answer_key.md"
        try:
            self.workspace.documents_tab.doc_view.setMarkdown(path.read_text(encoding="utf-8"))
        except Exception as exc:
            QMessageBox.warning(self, "Answer key unavailable", str(exc))
