"""Open the desktop window and load a generated lab into every tab."""

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    import gns3_ccnp_lab_gui_qt as qt_gui
except Exception as exc:  # pragma: no cover - environment-dependent skip
    qt_gui = None
    QT_IMPORT_ERROR = exc
else:
    QT_IMPORT_ERROR = None

from support.app_runner import load_catalog, run_command

APP_DIR = Path(__file__).resolve().parents[1]


@unittest.skipIf(qt_gui is None, f"PySide6 GUI import unavailable: {QT_IMPORT_ERROR}")
class DesktopWindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = qt_gui.QApplication.instance() or qt_gui.QApplication([])
        cls.folder = tempfile.TemporaryDirectory()
        lab = run_command(
            APP_DIR, load_catalog(APP_DIR),
            ["--scenario", "l3_ospf_area_mismatch", "--name", "LAB", "--no-auto-config", "--no-push-endpoints"],
        )
        for name, content in lab.files.items():
            path = Path(cls.folder.name) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        # Refreshing the project list would contact a real server.
        with patch.object(qt_gui, "read_json", side_effect=lambda path: {} if path == qt_gui.LOCAL_SETTINGS else cls._read(path)):
            cls.window = qt_gui.MainWindow()
        cls.window.load_workspace(Path(cls.folder.name) / "LAB")

    @staticmethod
    def _read(path):
        import json

        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}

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
        tabs = self.window.workspace_tabs
        for index in range(tabs.count()):
            tabs.setCurrentIndex(index)
            self.app.processEvents()
        self.assertEqual(
            [tabs.tabText(index) for index in range(tabs.count())],
            ["Practice", "Guided Learning", "Documents", "Configs", "Config Compare",
             "Topology", "Consoles", "Lifecycle", "Reports"],
        )

    def test_lab_loads_without_warnings(self):
        self.assertEqual(self.window.statusBar().currentMessage(), "Loaded workspace: LAB")

    def test_guided_steps_and_topology_are_filled(self):
        self.assertTrue(self.window.guided_steps)
        self.assertTrue(self.window.console_nodes())
        self.assertGreater(self.window.topology_table.rowCount(), 0)

    def test_scenario_filters_list_labs(self):
        self.assertTrue(self.window.catalog_store.filtered_scenarios())

    def test_themes_apply(self):
        for theme in qt_gui.qt_theme_names():
            self.window.apply_qt_theme(theme)


if __name__ == "__main__":
    unittest.main()
