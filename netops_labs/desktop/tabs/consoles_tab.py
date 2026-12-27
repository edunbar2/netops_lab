"""Open device consoles of the deployed lab."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QTextCursor, QTextOption
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from netops_labs.desktop.panel import WorkspaceTab
from netops_labs.desktop.workers.console_worker import ConsoleWorker

if TYPE_CHECKING:
    from netops_labs.desktop.pages.workspace_page import WorkspacePage


class ConsolesTab(WorkspaceTab):
    def __init__(self, workspace: WorkspacePage):
        super().__init__(workspace)
        self.console_workers: Dict[str, ConsoleWorker] = {}
        self.console_tabs: Dict[str, Dict[str, Any]] = {}

        layout = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.console_device_list = QListWidget()
        self.console_device_list.setMaximumWidth(280)
        self.console_device_list.currentItemChanged.connect(self.console_device_selected)

        left = QVBoxLayout()
        left.addWidget(QLabel("Available Console Endpoints"))
        left.addWidget(self.console_device_list, 1)
        left_btn_row = QHBoxLayout()
        self.console_open_btn = QPushButton("Open Console")
        self.console_reconnect_btn = QPushButton("Reconnect")
        self.console_close_btn = QPushButton("Close Console")
        self.console_open_btn.clicked.connect(self.open_selected_console)
        self.console_reconnect_btn.clicked.connect(self.reconnect_selected_console)
        self.console_close_btn.clicked.connect(self.close_selected_console)
        left_btn_row.addWidget(self.console_open_btn)
        left_btn_row.addWidget(self.console_reconnect_btn)
        left_btn_row.addWidget(self.console_close_btn)
        left.addLayout(left_btn_row)
        left_widget = QWidget()
        left_widget.setLayout(left)

        right_split = QSplitter(Qt.Vertical)
        self.console_tab_widget = QTabWidget()
        self.console_tab_widget.setTabsClosable(True)
        self.console_tab_widget.tabCloseRequested.connect(self.close_console_tab_index)
        right_split.addWidget(self.console_tab_widget)

        send_panel = QWidget()
        send_layout = QVBoxLayout(send_panel)
        self.console_status = QLabel("No console connected.")
        self.console_status.setObjectName("Muted")
        send_layout.addWidget(self.console_status)
        input_row = QHBoxLayout()
        self.console_input = QLineEdit()
        self.console_input.setPlaceholderText("Type a command for the active console tab and press Send")
        send_btn = QPushButton("Send")
        send_enter_btn = QPushButton("Send + Enter")
        ctrl_l_btn = QPushButton("Send Ctrl+L")
        send_btn.clicked.connect(lambda: self.send_console_text(add_newline=False))
        send_enter_btn.clicked.connect(lambda: self.send_console_text(add_newline=True))
        ctrl_l_btn.clicked.connect(self.send_console_ctrl_l)
        self.console_input.returnPressed.connect(lambda: self.send_console_text(add_newline=True))
        input_row.addWidget(self.console_input, 1)
        input_row.addWidget(send_btn)
        input_row.addWidget(send_enter_btn)
        input_row.addWidget(ctrl_l_btn)
        send_layout.addLayout(input_row)
        right_split.addWidget(send_panel)
        right_split.setSizes([720, 120])

        controls.addWidget(left_widget, 1)
        controls.addWidget(right_split, 3)
        layout.addLayout(controls, 1)

    def populate_console_devices(self) -> None:
        self.console_device_list.clear()
        for name, info in sorted(self.session.console_nodes().items()):
            kind = ", VNC" if info.get("console_type") == "vnc" else ""
            item = QListWidgetItem(f"{name}  ({info['host']}:{info['port']}{kind})")
            item.setData(Qt.UserRole, name)
            self.console_device_list.addItem(item)
        if self.console_device_list.count():
            self.console_device_list.setCurrentRow(0)
        else:
            self.console_status.setText(
                "No console endpoints are available in this lab metadata yet. Generate/deploy with node start enabled, then reload the workspace if needed."
            )

    def console_device_selected(self, current: Optional[QListWidgetItem], _previous: Optional[QListWidgetItem]) -> None:
        if not current:
            return
        name = current.data(Qt.UserRole)
        info = self.session.console_nodes().get(name, {})
        self.console_status.setText(f"Selected {name} — {info.get('host', '?')}:{info.get('port', '?')}")

    def active_console_name(self) -> Optional[str]:
        widget = self.console_tab_widget.currentWidget()
        if not widget:
            return None
        return widget.property("device_name")

    def open_selected_console(self) -> None:
        item = self.console_device_list.currentItem()
        if not item:
            QMessageBox.information(self, "No device selected", "Select a device with an available console first.")
            return
        self.open_console_for_device(str(item.data(Qt.UserRole)))

    def open_console_for_device(self, device_name: str) -> None:
        info = self.session.console_nodes().get(device_name)
        if not info:
            QMessageBox.warning(self, "Console unavailable", f"No console metadata found for {device_name}.")
            return
        if info.get("console_type") == "vnc":
            QMessageBox.information(
                self,
                "VNC console",
                f"{device_name} shows its console on a VNC screen, which this window cannot display. "
                f"Open {info['host']}:{info['port']} in a VNC viewer, or open the console from GNS3.",
            )
            return
        if device_name in self.console_tabs:
            self.console_tab_widget.setCurrentWidget(self.console_tabs[device_name]["widget"])
            return
        widget = QWidget()
        layout = QVBoxLayout(widget)
        header = QLabel(f"{device_name} — {info['host']}:{info['port']}")
        header.setObjectName("Muted")
        output = QPlainTextEdit()
        output.setReadOnly(True)
        output.setWordWrapMode(QTextOption.NoWrap)
        output.setFont(QFont("Courier New"))
        layout.addWidget(header)
        layout.addWidget(output, 1)
        widget.setProperty("device_name", device_name)
        idx = self.console_tab_widget.addTab(widget, device_name)
        self.console_tab_widget.setCurrentIndex(idx)
        self.console_tabs[device_name] = {"widget": widget, "output": output, "header": header, "info": info}
        self.start_console_worker(device_name, info["host"], info["port"])

    def start_console_worker(self, device_name: str, host: str, port: int) -> None:
        if device_name in self.console_workers:
            self.stop_console_worker(device_name, remove_tab=False)
        worker = ConsoleWorker(device_name, host, int(port))
        worker.output.connect(self.on_console_output)
        worker.status.connect(self.on_console_status)
        self.main_window.track_thread(worker)
        self.console_workers[device_name] = worker
        worker.start()

    def stop_console_worker(self, device_name: str, remove_tab: bool = True) -> None:
        worker = self.console_workers.pop(device_name, None)
        if worker:
            worker.stop()
            worker.wait(3000)
        if remove_tab:
            tab = self.console_tabs.pop(device_name, None)
            if tab:
                idx = self.console_tab_widget.indexOf(tab["widget"])
                if idx >= 0:
                    self.console_tab_widget.removeTab(idx)

    def on_console_output(self, device_name: str, text: str) -> None:
        tab = self.console_tabs.get(device_name)
        if not tab:
            return
        output_widget = tab["output"]
        cursor = output_widget.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(text)
        output_widget.setTextCursor(cursor)
        output_widget.ensureCursorVisible()

    def on_console_status(self, device_name: str, status: str) -> None:
        if self.active_console_name() == device_name:
            self.console_status.setText(f"{device_name}: {status}")
        tab = self.console_tabs.get(device_name)
        if tab:
            tab["header"].setText(f"{device_name} — {status}")

    def send_console_text(self, add_newline: bool = False) -> None:
        name = self.active_console_name()
        if not name or name not in self.console_workers:
            self.console_status.setText("Open a console tab first.")
            return
        text = self.console_input.text()
        if add_newline:
            text += "\n"
        if not text:
            return
        self.console_workers[name].queue_text(text)
        self.console_input.clear()

    def send_console_ctrl_l(self) -> None:
        name = self.active_console_name()
        if not name or name not in self.console_workers:
            self.console_status.setText("Open a console tab first.")
            return
        self.console_workers[name].queue_text(chr(12))

    def reconnect_selected_console(self) -> None:
        name = self.active_console_name()
        if not name:
            self.open_selected_console()
            return
        info = self.session.console_nodes().get(name)
        if not info:
            return
        self.start_console_worker(name, info["host"], info["port"])

    def close_selected_console(self) -> None:
        name = self.active_console_name()
        if not name:
            return
        self.close_console_tab(name)

    def close_console_tab_index(self, index: int) -> None:
        widget = self.console_tab_widget.widget(index)
        name = widget.property("device_name") if widget else None
        if name:
            self.close_console_tab(name)

    def close_console_tab(self, device_name: str) -> None:
        self.stop_console_worker(device_name, remove_tab=True)
        self.console_status.setText(f"Closed console for {device_name}.")

    def close_all_consoles(self) -> None:
        for name in list(self.console_tabs.keys()):
            self.close_console_tab(name)
