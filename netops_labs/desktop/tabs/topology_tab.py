"""Draw the topology of the loaded lab and list its links."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPen, QPixmap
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
from netops_labs.desktop.symbols import topology_icon_path
from netops_labs.desktop.topology_model import (
    edge_point,
    read_topology,
    short_interface_label,
    topology_node_kind,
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
        scene = self.topology_scene
        scene.clear()
        nodes, links = topology_nodes_and_links(read_topology(self.session.lab_dir), self.session.lab_metadata)
        canvas_color = "#343434"
        scene.setBackgroundBrush(QBrush(QColor(canvas_color)))
        self.topology_graphics.setStyleSheet(f"background-color: {canvas_color}; border: 1px solid #555555;")
        if not nodes:
            self.topology_detail.setMarkdown("# Topology Details\n\nNo topology data is available for this lab yet.")
            text_item = scene.addText("No topology visualization available.")
            text_item.setDefaultTextColor(QColor("#d1d5db"))
            return

        node_map: Dict[str, Dict[str, Any]] = {}
        cols = max(2, min(3, int(len(nodes) ** 0.5) + 1))
        scale = self.main_window.ui_scale_factor()
        topo_scale = max(1.1, min(2.4, scale * 1.3))
        spacing_x = int(380 * topo_scale)
        spacing_y = int(280 * topo_scale)
        origin_x = int(90 * topo_scale)
        origin_y = int(90 * topo_scale)
        width = int(132 * topo_scale)
        height = int(100 * topo_scale)

        line_pen = QPen(QColor("#f2f2f2"))
        line_pen.setWidth(max(2, int(3 * topo_scale)))
        line_pen.setCosmetic(True)
        node_pen = QPen(QColor("#eeeeee"))
        node_pen.setWidth(max(1, int(2 * topo_scale)))
        node_pen.setCosmetic(True)
        node_brush = QBrush(QColor("#4b5563"))
        label_bg = QBrush(QColor("#343434"))
        link_font = QFont()
        link_font.setPointSizeF(max(12.0, min(24.0, 12.5 * topo_scale)))
        node_name_font = QFont()
        node_name_font.setPointSizeF(max(13.0, min(26.0, 14.0 * topo_scale)))
        node_name_font.setBold(True)
        node_kind_font = QFont()
        node_kind_font.setPointSizeF(max(11.0, min(20.0, 12.0 * topo_scale)))

        for idx, node in enumerate(nodes):
            name = str(node.get("name", f"Node{idx + 1}"))
            row = idx // cols
            col = idx % cols
            # Stagger alternate rows to reduce label/link overlap on dense topologies.
            x = origin_x + col * spacing_x + (row % 2) * 70
            y = origin_y + row * spacing_y
            kind = topology_node_kind(node)
            node_map[name] = {"x": x, "y": y, "w": width, "h": height, "data": node, "kind": kind}

        drawn_links = 0
        label_offsets: Dict[Tuple[int, int], int] = {}
        for link in links:
            a_name = str(link.get("a_node") or link.get("device_a") or link.get("a") or "")
            b_name = str(link.get("b_node") or link.get("device_b") or link.get("b") or "")
            a = node_map.get(a_name)
            b = node_map.get(b_name)
            if not a or not b:
                continue
            x1, y1 = edge_point(a, b)
            x2, y2 = edge_point(b, a)
            line_item = scene.addLine(x1, y1, x2, y2, line_pen)
            line_item.setZValue(1)
            drawn_links += 1
            a_label = short_interface_label(link.get("a_interface", link.get("interface_a", "")))
            b_label = short_interface_label(link.get("b_interface", link.get("interface_b", "")))
            label = f"{a_label} ↔ {b_label}"
            if label.strip() != "↔":
                # Offset labels perpendicular to the link. If multiple links share
                # the same node pair, stack their labels rather than overlapping.
                mx = (x1 + x2) / 2
                my = (y1 + y2) / 2
                dx = x2 - x1
                dy = y2 - y1
                length = max((dx * dx + dy * dy) ** 0.5, 1.0)
                nx = -dy / length
                ny = dx / length
                key = tuple(sorted((hash(a_name), hash(b_name))))
                idx = label_offsets.get(key, 0)
                label_offsets[key] = idx + 1
                offset = 22 + (idx * 18)
                label_item = scene.addText(label)
                label_item.setFont(link_font)
                label_item.setDefaultTextColor(QColor("#ffffff"))
                label_item.setZValue(4)
                label_item.setPos(mx + nx * offset - (56 * topo_scale), my + ny * offset - (16 * topo_scale))
                rect = label_item.boundingRect().adjusted(-5, -2, 5, 2)
                bg_item = scene.addRect(rect.translated(label_item.pos()), QPen(QColor("#5f6368")), label_bg)
                bg_item.setZValue(3)

        for name, entry in node_map.items():
            x, y, w, h = entry["x"], entry["y"], entry["w"], entry["h"]
            node = entry.get("data") or {}
            kind = entry.get("kind", "device")
            icon = topology_icon_path(kind, self.session.settings)
            if icon:
                pixmap = QPixmap(str(icon))
                if not pixmap.isNull():
                    pixmap = pixmap.scaled(int(w), int(h), Qt.KeepAspectRatio, Qt.SmoothTransformation)
                    item = scene.addPixmap(pixmap)
                    item.setZValue(2)
                    item.setPos(x + (w - pixmap.width()) / 2, y)
                else:
                    self.draw_topology_fallback_node(scene, kind, x, y, w, h, node_pen, node_brush)
            else:
                self.draw_topology_fallback_node(scene, kind, x, y, w, h, node_pen, node_brush)
            name_item = scene.addText(name)
            name_item.setFont(node_name_font)
            name_item.setDefaultTextColor(QColor("#ffffff"))
            name_item.setZValue(5)
            name_item.setPos(
                x + w / 2 - min((96 * topo_scale), len(name) * (5.2 * topo_scale)), y + h + (10 * topo_scale)
            )
            kind_item = scene.addText(kind.title())
            kind_item.setFont(node_kind_font)
            kind_item.setDefaultTextColor(QColor("#d1d5db"))
            kind_item.setZValue(5)
            kind_item.setPos(x + w / 2 - (46 * topo_scale), y + h + (38 * topo_scale))

        rect = scene.itemsBoundingRect()
        scene.setSceneRect(rect.adjusted(-110, -90, 110, 110))
        self.topology_graphics.fitInView(scene.sceneRect(), Qt.KeepAspectRatio)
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

    def draw_topology_fallback_node(
        self, scene: QGraphicsScene, kind: str, x: float, y: float, w: float, h: float, pen: QPen, brush: QBrush
    ) -> None:
        if kind == "router":
            scene.addEllipse(x, y, w, h, pen, brush).setZValue(2)
        elif kind == "switch":
            scene.addRect(x, y + 10, w, h - 20, pen, brush).setZValue(2)
            scene.addLine(x + 12, y + h / 2, x + w - 12, y + h / 2, pen).setZValue(3)
        elif kind == "endpoint":
            scene.addRect(x + 18, y + 6, w - 36, h - 24, pen, brush).setZValue(2)
            scene.addLine(x + w / 2, y + h - 18, x + w / 2, y + h - 6, pen).setZValue(3)
            scene.addLine(x + w / 2 - 22, y + h - 6, x + w / 2 + 22, y + h - 6, pen).setZValue(3)
        elif kind == "cloud":
            scene.addEllipse(x + 5, y + 20, w * 0.45, h * 0.45, pen, brush).setZValue(2)
            scene.addEllipse(x + w * 0.28, y + 8, w * 0.48, h * 0.55, pen, brush).setZValue(2)
            scene.addEllipse(x + w * 0.55, y + 20, w * 0.40, h * 0.42, pen, brush).setZValue(2)
        else:
            scene.addRect(x, y, w, h, pen, brush).setZValue(2)
