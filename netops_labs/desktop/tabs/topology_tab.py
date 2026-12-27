"""Draw the topology of the loaded lab and list its links."""

from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import (
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from netops_labs.desktop.panel import WorkspaceTab
from netops_labs.desktop.topology_drawing import CANVAS_COLOR, TopologyDrawing
from netops_labs.desktop.topology_model import (
    read_topology,
    topology_nodes_and_links,
)
from netops_labs.desktop.widgets import configure_readable_text_edit

if TYPE_CHECKING:
    from netops_labs.desktop.pages.workspace_page import WorkspacePage


class TopologyTab(WorkspaceTab):
    def __init__(self, workspace: WorkspacePage):
        super().__init__(workspace)

        layout = QVBoxLayout(self)
        splitter = QSplitter(Qt.Vertical)

        self.topology_scene = QGraphicsScene()
        self.topology_graphics = QGraphicsView(self.topology_scene)
        self.topology_graphics.setMinimumHeight(420)
        self.topology_graphics.setBackgroundBrush(QBrush(QColor("#8b949e")))
        splitter.addWidget(self.topology_graphics)

        bottom = QWidget()
        bottom_layout = QHBoxLayout(bottom)
        self.topology_table = QTableWidget(0, 6)
        self.topology_table.setHorizontalHeaderLabels(
            ["Device A", "Interface A", "Device B", "Interface B", "GNS3 A", "GNS3 B"]
        )
        self.topology_table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.topology_table.currentCellChanged.connect(self.update_topology_detail)
        bottom_layout.addWidget(self.topology_table, 2)

        self.topology_detail = configure_readable_text_edit(QTextEdit())
        self.topology_detail.setReadOnly(True)
        self.topology_detail.setMarkdown("# Topology Details\n\nLoad a generated lab to inspect devices and links.")
        bottom_layout.addWidget(self.topology_detail, 1)

        splitter.addWidget(bottom)
        splitter.setSizes([460, 280])
        layout.addWidget(splitter, 1)

    def apply_fonts(self, regular: QFont, monospace: QFont, scale: float) -> None:
        self.topology_detail.setFont(regular)
        self.topology_table.verticalHeader().setDefaultSectionSize(int(max(24, min(48, 28 * scale))))

    def populate_topology_table(self) -> None:
        topology = read_topology(self.session.lab_dir)
        links = (topology.get("links", []) if topology else []) or (
            self.session.lab_metadata.get("links", []) if self.session.lab_metadata else []
        )
        self.topology_table.setRowCount(len(links))
        for row, link in enumerate(links):
            values = [
                str(link.get("device_a") or link.get("a") or link.get("a_node") or ""),
                str(link.get("interface_a") or link.get("a_interface") or ""),
                str(link.get("device_b") or link.get("b") or link.get("b_node") or ""),
                str(link.get("interface_b") or link.get("b_interface") or ""),
                str(
                    link.get("gns3_a")
                    or link.get("a_gns3")
                    or f"{link.get('a_gns3_adapter', link.get('a_adapter', ''))}/{link.get('a_gns3_port', link.get('a_port', ''))}"
                ),
                str(
                    link.get("gns3_b")
                    or link.get("b_gns3")
                    or f"{link.get('b_gns3_adapter', link.get('b_adapter', ''))}/{link.get('b_gns3_port', link.get('b_port', ''))}"
                ),
            ]
            for col, value in enumerate(values):
                self.topology_table.setItem(row, col, QTableWidgetItem(value))
        self.topology_table.resizeColumnsToContents()

    def populate_topology_visualization(self) -> None:
        nodes, links = topology_nodes_and_links(read_topology(self.session.lab_dir), self.session.lab_metadata)
        self.topology_graphics.setStyleSheet(f"background-color: {CANVAS_COLOR}; border: 1px solid #555555;")
        drawing = TopologyDrawing(self.topology_scene, self.main_window.ui_scale_factor(), self.session.settings)
        drawn_links = drawing.draw(nodes, links)
        if not nodes:
            self.topology_detail.setMarkdown("# Topology Details\n\nNo topology data is available for this lab yet.")
            return

        self.topology_graphics.fitInView(self.topology_scene.sceneRect(), Qt.KeepAspectRatio)
        self.topology_detail.setMarkdown(
            "# Topology Visualization\n\n"
            "The graphical view now uses bundled GNS3 symbols when available, with shape-based fallbacks for unknown device types. "
            "The table below remains the source of truth for exact interface and adapter/port mappings.\n\n"
            f"**Devices:** {len(nodes)}  \n**Links:** {len(links)}  \n**Rendered Links:** {drawn_links}"
        )

    def update_topology_detail(self, current_row: int, _current_col: int, _prev_row: int, _prev_col: int) -> None:
        if current_row < 0:
            return
        _nodes, links = topology_nodes_and_links(read_topology(self.session.lab_dir), self.session.lab_metadata)
        if current_row >= len(links):
            return
        link = links[current_row]
        a_node = link.get("device_a") or link.get("a") or link.get("a_node") or ""
        b_node = link.get("device_b") or link.get("b") or link.get("b_node") or ""
        interface_a = link.get("interface_a") or link.get("a_interface") or ""
        interface_b = link.get("interface_b") or link.get("b_interface") or ""
        purpose = link.get("purpose") or link.get("segment") or "No purpose/segment text provided."
        gns3_port_a = (
            link.get("gns3_a")
            or link.get("a_gns3")
            or f"adapter {link.get('a_gns3_adapter', link.get('a_adapter', ''))} port {link.get('a_gns3_port', link.get('a_port', ''))}"
        )
        gns3_port_b = (
            link.get("gns3_b")
            or link.get("b_gns3")
            or f"adapter {link.get('b_gns3_adapter', link.get('b_adapter', ''))} port {link.get('b_gns3_port', link.get('b_port', ''))}"
        )
        self.topology_detail.setMarkdown(
            f"# Link Detail\n\n**Endpoint A:** `{a_node}` — `{interface_a}`  \n**Endpoint B:** `{b_node}` — `{interface_b}`  \n**Purpose:** {purpose}  \n**GNS3 A:** {gns3_port_a}  \n**GNS3 B:** {gns3_port_b}"
        )

    def fit_topology(self) -> None:
        if not self.topology_scene.itemsBoundingRect().isNull():
            self.topology_graphics.fitInView(self.topology_scene.sceneRect(), Qt.KeepAspectRatio)
