"""Walks through the desktop window like a person and records what it shows.

Run in a copy of the app:  python desktop_tour.py APP_DIR SERVER_URL OUTPUT_DIR
Widgets are found by their visible text, so the tour works for any code layout.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any, Callable, Dict, List

app_dir, server_url, output_dir = Path(sys.argv[1]).resolve(), sys.argv[2], Path(sys.argv[3]).resolve()
os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(app_dir))
os.chdir(app_dir)

from PySide6.QtCore import QObject  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QCheckBox,
    QComboBox,
    QGraphicsView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTabWidget,
    QTextEdit,
    QWidget,
)

try:
    from netops_labs.desktop.main_window import MainWindow
except ImportError:
    from gns3_ccnp_lab_gui_qt import MainWindow

log: List[Dict[str, Any]] = []
messages: List[str] = []


def clean(text: str) -> str:
    for actual, placeholder in ((str(output_dir), "<output>"), (str(app_dir), "<app>"), (server_url, "<server>")):
        text = text.replace(actual, placeholder)
    text = re.sub(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d", "<time>", text)
    # The two layouts start the generator differently but with the same options.
    return re.sub(r"(-u )(<app>/gns3_ccnp_lab_generator\.py|-m netops_labs)", r"\1<generator>", text)


def record_message(kind: str, answer: Any) -> Callable[..., Any]:
    def show(_parent: QObject, title: str, text: str, *_rest: Any) -> Any:
        messages.append(clean(f"{kind}: {title}: {text}"))
        return answer

    return show


QMessageBox.information = record_message("information", QMessageBox.Ok)
QMessageBox.warning = record_message("warning", QMessageBox.Ok)
QMessageBox.question = record_message("question", QMessageBox.Yes)

app = QApplication([])
window = MainWindow()
window.show()


def settle(seconds: float = 0.05) -> None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        app.processEvents()
        time.sleep(0.005)


def wait_for(condition: Callable[[], bool], what: str) -> None:
    deadline = time.time() + 60
    while not condition():
        if time.time() > deadline:
            raise SystemExit(f"Timed out waiting for {what}")
        settle()


def describe(widget: QWidget) -> Any:
    """Describe one widget and its children in a way both layouts share."""
    entry: Dict[str, Any] = {"kind": "QWidget"}
    for kind in (
        QTextEdit,
        QPlainTextEdit,
        QComboBox,
        QTableWidget,
        QListWidget,
        QTabWidget,
        QGraphicsView,
        QLineEdit,
        QLabel,
        QPushButton,
        QCheckBox,
        QSpinBox,
    ):
        if isinstance(widget, kind):
            entry["kind"] = kind.__name__
            break
    geometry = widget.geometry()
    entry["geometry"] = [geometry.x(), geometry.y(), geometry.width(), geometry.height()]
    entry["font"] = widget.font().toString()
    entry["enabled"] = widget.isEnabled()
    if isinstance(widget, QTextEdit):
        entry["text"] = clean(widget.toMarkdown())
    elif isinstance(widget, QPlainTextEdit):
        entry["text"] = clean(widget.toPlainText())
    elif isinstance(widget, QComboBox):
        entry["text"] = [widget.currentText(), [widget.itemText(i) for i in range(widget.count())]]
    elif isinstance(widget, QTableWidget):
        entry["text"] = [
            [clean(widget.item(r, c).text()) if widget.item(r, c) else None for c in range(widget.columnCount())]
            for r in range(widget.rowCount())
        ]
        entry["row"] = widget.currentRow()
    elif isinstance(widget, QListWidget):
        entry["text"] = [clean(widget.item(i).text()) for i in range(widget.count())]
        entry["row"] = widget.currentRow()
    elif isinstance(widget, QTabWidget):
        entry["text"] = [widget.tabText(i) for i in range(widget.count())]
    elif isinstance(widget, QGraphicsView):
        entry["items"] = len(widget.scene().items())
        entry["area"] = [round(value) for value in widget.scene().sceneRect().getRect()]
    elif isinstance(widget, (QLineEdit, QLabel, QPushButton, QCheckBox)):
        entry["text"] = clean(widget.text())
        entry["checked"] = widget.isChecked() if isinstance(widget, QCheckBox) else None
    children = [child for child in widget.children() if isinstance(child, QWidget)]
    if widget is window:
        # The menu bar, pages and status bar may be created in any order.
        children.sort(key=lambda child: (child.geometry().y(), -child.width()))
    entry["children"] = [describe(child) for child in children]
    return entry


def record(name: str, picture: bool = True) -> None:
    settle()
    log.append(
        {
            "step": name,
            "status": clean(window.statusBar().currentMessage()),
            "messages": list(messages),
            "window": describe(window),
        }
    )
    messages.clear()
    if picture:
        window.grab().save(str(output_dir / f"{len(log):02d}_{re.sub(r'[^a-z0-9]+', '_', name.lower())}.png"))


def find(kind: type, text: str) -> Any:
    matches = [
        w
        for w in window.findChildren(kind)
        if text in (getattr(w, "text", lambda: "")(), getattr(w, "placeholderText", lambda: "")())
    ]
    visible = [w for w in matches if w.isVisible()]
    if not matches:
        raise SystemExit(f"No {kind.__name__} with the text {text!r}")
    return (visible or matches)[0]


def click(text: str) -> None:
    find(QPushButton, text).click()
    settle()


def open_tab(title: str) -> None:
    tabs = next(t for t in window.findChildren(QTabWidget) if t.count() and t.tabText(0) == "Practice")
    tabs.setCurrentIndex([tabs.tabText(i) for i in range(tabs.count())].index(title))
    settle()


def visible(kind: type) -> List[Any]:
    return [w for w in window.findChildren(kind) if w.isVisible()]


def show_scenario(search: str) -> None:
    click("Generate")
    find(QLineEdit, "Search title, symptom, study path, topic, tag, exam alignment, or command...").setText(search)
    settle()


record("start")
combos = visible(QComboBox)
for combo, choice in zip(combos, ["CCNA Foundations", "All"]):
    combo.setCurrentText(choice)
    record(f"filter {choice}", picture=False)
combos[0].setCurrentText("All")
combos[1].setCurrentText("Default")
click("Advanced Tools")
record("advanced")
click("GNS3 Projects")
record("projects before connecting")
click("Settings")
record("settings")

themes = next(c for c in visible(QComboBox) if c.findText("woodland") >= 0)
server_box = next(e for e in visible(QLineEdit) if "http" in e.placeholderText() or e.text() == "")
server_box.setText(server_url)
for theme in ("mist", "evergreen", "darkly"):
    themes.setCurrentText(theme)
    click("Save Settings")
    record(f"theme {theme}")

show_scenario("l3_ospf_area_mismatch")
click("Check Readiness")
wait_for(lambda: any("Exit code" in t.toPlainText() for t in visible(QPlainTextEdit)), "readiness")
record("readiness")
find(QLineEdit, "Optional project name").setText("TOUR_LAB")
for box in ("Push Cisco configs", "Push endpoints", "Start nodes"):
    find(QCheckBox, box).setChecked(False)
click("Generate Lab")
wait_for(lambda: window.statusBar().currentMessage().startswith("Loaded workspace"), "the generated lab")
for title in (
    "Practice",
    "Guided Learning",
    "Documents",
    "Configs",
    "Config Compare",
    "Topology",
    "Consoles",
    "Lifecycle",
    "Reports",
):
    open_tab(title)
    record(f"tab {title}")

open_tab("Practice")
click("Start Practice")
record("practice started")
for step in ("Reveal Hint", "Next Step", "Mark Step Complete", "Previous Step", "Copy Suggested Commands"):
    click(step)
    record(step)
click("Open Answer Key")
record("answer key")
documents = visible(QListWidget)[0]
for row in range(documents.count()):
    documents.setCurrentRow(row)
    record(f"document {row}", picture=False)
for mode in ("Instructor", "Student"):
    open_tab("Guided Learning")
    visible(QComboBox)[0].setCurrentText(mode)
    record(f"mode {mode}")
open_tab("Configs")
for combo in visible(QComboBox):
    combo.setCurrentIndex(combo.count() - 1)
record("last config")
open_tab("Config Compare")
visible(QComboBox)[0].setCurrentIndex(1)
record("compare second device")
open_tab("Topology")
visible(QTableWidget)[0].setCurrentCell(1, 0)
record("link detail")
open_tab("Consoles")
visible(QListWidget)[0].setCurrentRow(2)
click("Open Console")
wait_for(lambda: any("DEVICE#" in t.toPlainText() for t in visible(QPlainTextEdit)), "the console")
find(QLineEdit, "Type a command for the active console tab and press Send").setText("show version")
before = visible(QPlainTextEdit)[0].toPlainText()
click("Send + Enter")
wait_for(lambda: visible(QPlainTextEdit)[0].toPlainText() != before, "the console reply")
record("console")
click("Close Console")
record("console closed")
open_tab("Lifecycle")
for button in ("Refresh Deployment Status", "Start Nodes", "Stop Nodes"):
    click(button)
    wait_for(
        lambda: (
            "running `" not in visible(QTextEdit)[0].toPlainText().lower()
            and "Running " not in visible(QTextEdit)[0].toPlainText()
        ),
        button,
    )
    record(button)
open_tab("Practice")
visible(QPlainTextEdit)[0].setPlainText("My notes")
click("Save Notes")
click("End Practice")
record("practice ended", picture=False)  # The picture would show the time.
click("Refresh")
record("workspace refreshed", picture=False)

click("GNS3 Projects")
find(QLineEdit, "http://gns3-server:3080").setText(server_url)
click("Refresh Server Projects")
wait_for(lambda: visible(QTableWidget)[0].rowCount() > 0, "server projects")
record("server projects")
for choice in ("Generated by this app", "Running projects only", "All server projects"):
    visible(QComboBox)[0].setCurrentText(choice)
    record(f"projects {choice}", picture=False)
click("Start Selected")
wait_for(lambda: window.statusBar().currentMessage().startswith("Loaded"), "project refresh")
record("project started")
click("Connect/Open Selected")
record("project connected")

click("Advanced Tools")
for button in visible(QPushButton):
    if "Audit" in button.text() or "Reload" in button.text():
        button.click()
        settle(0.2)
        wait_for(lambda: "Running command" not in window.statusBar().currentMessage(), button.text())
        record(button.text())
window.resize(1400, 900)
record("smaller window")
click("Lab Workspace")
open_tab("Topology")
record("smaller topology")
next(a for menu in window.menuBar().actions() for a in menu.menu().actions() if a.text() == "About").trigger()
record("about")
window.close()
(output_dir / "tour.json").write_text(json.dumps(log, indent=1), encoding="utf-8")
print(f"{len(log)} steps recorded.")
