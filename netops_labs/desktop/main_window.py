"""The main window: navigation, menus, themes and background work."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import QThread
from PySide6.QtGui import QAction, QColor, QFont, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from netops_labs.desktop.pages.advanced_page import AdvancedPage
from netops_labs.desktop.pages.generate_page import GeneratePage
from netops_labs.desktop.pages.projects_page import ProjectsPage
from netops_labs.desktop.pages.settings_page import SettingsPage
from netops_labs.desktop.pages.workspace_page import WorkspacePage
from netops_labs.desktop.panel import Panel
from netops_labs.desktop.session import LabSession
from netops_labs.desktop.theme import (
    DEFAULT_STYLE_SHEET,
    THEME_STYLE_SHEETS,
    normalize_theme_name,
    theme_role_styles,
    theme_selection_colors,
    theme_selection_styles,
)
from netops_labs.desktop.workers.console_worker import ConsoleWorker
from netops_labs.desktop.workers.process_worker import ProcessWorker
from netops_labs.paths import APP_DIR, PUSH_PROBLEMS_FILE
from netops_labs.version import APP_NAME, APP_VERSION


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.session = LabSession()
        # Keep QThread objects strongly referenced until they have fully stopped.
        # This prevents Qt from aborting if refresh/action/exit paths occur while
        # a worker is still running.
        self._active_threads: List[QThread] = []

        self.setWindowTitle(f"{APP_NAME} {APP_VERSION}")
        self.resize(1760, 1120)
        self.setMinimumSize(1400, 900)
        self._apply_theme_colors(normalize_theme_name(self.session.settings.get("theme", "darkly")))

        self._build_ui()
        self._build_menus()
        self.apply_ui_scale()
        self.statusBar().showMessage(
            f"{APP_VERSION} ready. NetOps Labs now organizes practice by study path and lab type."
        )
        self.generate_page.refresh_filters()
        self.generate_page.refresh_scenarios()

    def _build_ui(self) -> None:
        root = QWidget()
        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(0, 0, 0, 0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(190)
        self.navigation = sidebar
        side_layout = QVBoxLayout(sidebar)
        title = QLabel("NetOps\nLabs")
        title.setObjectName("PageTitle")
        subtitle = QLabel("4.0 Study Paths")
        subtitle.setObjectName("Muted")
        side_layout.addWidget(title)
        side_layout.addWidget(subtitle)
        side_layout.addSpacing(20)

        self.nav_buttons: List[QPushButton] = []
        for label, index in [
            ("Generate", 0),
            ("Lab Workspace", 1),
            ("GNS3 Projects", 2),
            ("Advanced Tools", 3),
            ("Settings", 4),
        ]:
            button = QPushButton(label)
            button.clicked.connect(lambda _checked=False, i=index: self.stack.setCurrentIndex(i))
            side_layout.addWidget(button)
            self.nav_buttons.append(button)
        side_layout.addStretch(1)

        self.generate_page = GeneratePage(self)
        self.workspace_page = WorkspacePage(self)
        self.projects_page = ProjectsPage(self)
        self.advanced_page = AdvancedPage(self)
        self.settings_page = SettingsPage(self)
        self.stack = QStackedWidget()
        for page in (
            self.generate_page,
            self.workspace_page,
            self.projects_page,
            self.advanced_page,
            self.settings_page,
        ):
            self.stack.addWidget(page)

        main_layout.addWidget(sidebar)
        main_layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.setStatusBar(QStatusBar())

    def _build_menus(self) -> None:
        menu = self.menuBar()
        file_menu = menu.addMenu("File")
        open_action = QAction("Open Generated Lab Folder...", self)
        open_action.triggered.connect(self.workspace_page.browse_lab_folder)
        file_menu.addAction(open_action)
        file_menu.addSeparator()
        quit_action = QAction("Quit", self)
        quit_action.triggered.connect(self.close)
        file_menu.addAction(quit_action)

        tools_menu = menu.addMenu("Tools")
        gen_action = QAction("Generate Selected Lab", self)
        gen_action.triggered.connect(self.generate_page.run_generate)
        tools_menu.addAction(gen_action)
        preflight_action = QAction("Check Selected Lab Readiness", self)
        preflight_action.triggered.connect(self.generate_page.run_preflight)
        tools_menu.addAction(preflight_action)
        tools_menu.addSeparator()
        audit_action = QAction("Run Offline Lab Audit", self)
        audit_action.triggered.connect(self.advanced_page.run_audit)
        tools_menu.addAction(audit_action)

        help_menu = menu.addMenu("Help")
        about = QAction("About", self)
        about.triggered.connect(self.show_about)
        help_menu.addAction(about)

    def panels(self) -> List[Panel]:
        """Return every page, and every tab of the lab workspace."""
        return self.findChildren(Panel)

    def track_thread(self, worker: QThread) -> None:
        """Retain a QThread until it has finished and been cleaned up."""
        self._active_threads.append(worker)

        def cleanup() -> None:
            if worker in self._active_threads:
                self._active_threads.remove(worker)
            worker.deleteLater()

        worker.finished.connect(cleanup)

    def stop_thread_safely(self, worker: Optional[QThread], timeout_ms: int = 5000) -> None:
        if not worker:
            return
        if isinstance(worker, ConsoleWorker):
            worker.stop()
        elif worker.isRunning():
            worker.requestInterruption()
        if worker.isRunning() and not worker.wait(timeout_ms):
            if worker not in self._active_threads:
                self._active_threads.append(worker)

    def closeEvent(self, event) -> None:
        if not self.workspace_page.practice_tab.keep_unsaved_notes():
            event.ignore()
            return
        self.workspace_page.consoles_tab.close_all_consoles()
        for worker in list(self._active_threads):
            self.stop_thread_safely(worker, timeout_ms=35000)
        super().closeEvent(event)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.apply_ui_scale()
        self.workspace_page.topology_tab.fit_topology()

    def ui_scale_factor(self) -> float:
        width_factor = self.width() / 1760.0
        dpi_factor = max(0.9, min(1.6, self.logicalDpiX() / 96.0))
        scale = width_factor * (0.8 + 0.2 * dpi_factor)
        return max(0.95, min(1.9, scale))

    def apply_ui_scale(self) -> None:
        scale = self.ui_scale_factor()
        regular = QFont()
        regular.setPointSizeF(max(11.5, min(22.0, 13.0 * scale)))
        monospace = QFont("Courier New")
        monospace.setStyleHint(QFont.Monospace)
        monospace.setPointSizeF(max(11.0, min(20.0, 12.0 * scale)))

        QApplication.instance().setFont(regular)
        self.menuBar().setFont(regular)
        self.statusBar().setFont(regular)
        self.navigation.setFixedWidth(int(max(190, min(340, 220 * scale))))
        for panel in self.panels():
            panel.apply_fonts(regular, monospace, scale)

    def apply_theme(self, theme: str) -> None:
        self._apply_theme_colors(normalize_theme_name(theme))
        self.workspace_page.topology_tab.populate_topology_visualization()

    def _apply_theme_colors(self, theme: str) -> None:
        self.setStyleSheet(
            THEME_STYLE_SHEETS.get(theme, DEFAULT_STYLE_SHEET)
            + theme_selection_styles(theme)
            + theme_role_styles(theme)
        )
        highlight, highlighted_text = theme_selection_colors(theme)
        palette = self.palette()
        palette.setColor(QPalette.Highlight, QColor(highlight))
        palette.setColor(QPalette.HighlightedText, QColor(highlighted_text))
        QApplication.instance().setPalette(palette)
        self.setPalette(palette)

    def open_path(self, path: Path) -> None:
        path = path.expanduser().resolve()
        path.mkdir(parents=True, exist_ok=True) if not path.exists() and path.suffix == "" else None
        if sys.platform.startswith("darwin"):
            subprocess.Popen(["open", str(path)])
        elif os.name == "nt":
            os.startfile(str(path))  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", str(path)])

    def run_command(self, args: List[str], target: QPlainTextEdit, on_done=None) -> None:
        target.setPlainText("Running:\n" + " ".join(args) + "\n\n")
        self.statusBar().showMessage("Running command...")
        worker = ProcessWorker(args, APP_DIR)
        self.track_thread(worker)

        def output_ready(text: str) -> None:
            target.appendPlainText(text.rstrip("\n"))

        def finished(code: int, output: str) -> None:
            target.appendPlainText(f"\nExit code: {code}")
            self.statusBar().showMessage("Command completed" if code == 0 else f"Command failed with exit code {code}")
            if on_done:
                on_done(code, output)

        worker.output.connect(output_ready)
        worker.finished.connect(finished)
        worker.start()

    def open_generated_lab(self, exit_code: int, output: str) -> None:
        """Show the lab that a finished generator command created."""
        if exit_code != 0:
            return
        lab_dir = self.session.find_generated_lab_dir(output)
        if lab_dir:
            self.workspace_page.load_workspace(lab_dir)
            self.stack.setCurrentIndex(1)
            problems_file = lab_dir / PUSH_PROBLEMS_FILE
            if problems_file.is_file():
                QMessageBox.warning(
                    self,
                    "Lab created with problems",
                    "Some device setup did not work. The full list is in "
                    f"{problems_file}\n\n{problems_file.read_text(encoding='utf-8')[:1500]}",
                )

    def show_about(self) -> None:
        QMessageBox.information(
            self,
            "About NetOps Labs",
            f"NetOps Labs {APP_VERSION} Qt GUI. The legacy Tk GUI remains packaged as a fallback.",
        )
