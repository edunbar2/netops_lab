"""Open the desktop window and load a generated lab into every tab."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtWidgets import QApplication

    from netops_labs.desktop.main_window import MainWindow
    from netops_labs.desktop.theme import qt_theme_names
except Exception as exc:  # pragma: no cover - environment-dependent skip
    MainWindow = None
    QT_IMPORT_ERROR = exc
else:
    QT_IMPORT_ERROR = None

from support.app_runner import load_catalog, run_command

from netops_labs import settings

APP_DIR = Path(__file__).resolve().parents[1]


@unittest.skipIf(MainWindow is None, f"PySide6 GUI import unavailable: {QT_IMPORT_ERROR}")
class DesktopWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.folder = tempfile.TemporaryDirectory()
        lab = run_command(
            APP_DIR,
            load_catalog(APP_DIR),
            ["--scenario", "l3_ospf_area_mismatch", "--name", "LAB", "--no-auto-config", "--no-push-endpoints"],
        )
        for name, content in lab.files.items():
            path = Path(cls.folder.name) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        # Refreshing the project list would contact a real server.
        with patch.object(settings, "LOCAL_SETTINGS", Path(cls.folder.name) / "no_settings.json"):
            cls.window = MainWindow()
        cls.window.workspace_page.load_workspace(Path(cls.folder.name) / "LAB")

    @classmethod
    def tearDownClass(cls):
        cls.window.close()
        cls.folder.cleanup()

    def test_all_pages_open(self):
        for index in range(self.window.stack.count()):
            self.window.stack.setCurrentIndex(index)
            self.app.processEvents()
        self.assertEqual(self.window.stack.count(), 5)

    def test_workspace_tabs(self):
        tabs = self.window.workspace_page.workspace_tabs
        for index in range(tabs.count()):
            tabs.setCurrentIndex(index)
            self.app.processEvents()
        self.assertEqual(
            [tabs.tabText(index) for index in range(tabs.count())],
            [
                "Practice",
                "Guided Learning",
                "Documents",
                "Configs",
                "Config Compare",
                "Topology",
                "Consoles",
                "Lifecycle",
                "Reports",
            ],
        )

    def test_lab_loads_without_warnings(self):
        self.assertEqual(self.window.statusBar().currentMessage(), "Loaded workspace: LAB")

    def test_guided_steps_and_topology_are_filled(self):
        self.assertTrue(self.window.workspace_page.guided_tab.guided_steps)
        self.assertTrue(self.window.session.console_nodes())
        self.assertGreater(self.window.workspace_page.topology_tab.topology_table.rowCount(), 0)

    def test_scenario_filters_list_labs(self):
        self.assertTrue(self.window.session.catalog_store.filtered_scenarios())

    def test_themes_apply(self):
        for theme in qt_theme_names():
            self.window.apply_qt_theme(theme)


if __name__ == "__main__":
    unittest.main()
