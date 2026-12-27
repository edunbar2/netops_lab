"""Base classes of the pages and tabs."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QWidget

if TYPE_CHECKING:
    from netops_labs.desktop.main_window import MainWindow
    from netops_labs.desktop.pages.workspace_page import WorkspacePage


class Panel(QWidget):
    """One page of the main window, with access to what the pages share."""

    def __init__(self, main_window: MainWindow):
        super().__init__()
        self.main_window = main_window
        self.session = main_window.session

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        """Resize text when the window size changes. Panels with text areas override this."""


class WorkspaceTab(Panel):
    """One tab of the lab workspace page."""

    def __init__(self, workspace: WorkspacePage):
        super().__init__(workspace.main_window)
        self.workspace = workspace
