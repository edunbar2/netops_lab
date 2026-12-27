"""Draw the devices and links of a lab."""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPen, QPixmap
from PySide6.QtWidgets import QGraphicsScene

from netops_labs.desktop.symbols import topology_icon_path
from netops_labs.desktop.topology_model import edge_point, short_interface_label, topology_node_kind

# The canvas keeps one neutral palette in every theme, so the drawing stays readable.
CANVAS_COLOR = "#343434"


def scaled_pen(color: str, width: float) -> QPen:
    pen = QPen(QColor(color))
    pen.setWidth(int(width))
    pen.setCosmetic(True)
    return pen


def sized_font(points: float, bold: bool = False) -> QFont:
    font = QFont()
    font.setPointSizeF(points)
    font.setBold(bold)
    return font


class TopologyDrawing:
    """Fills a scene with device icons, link lines and labels."""

    def __init__(self, scene: QGraphicsScene, ui_scale: float, settings: Dict[str, Any]):
        self.scene = scene
        self.settings = settings
        self.scale = max(1.1, min(2.4, ui_scale * 1.3))
        self.line_pen = scaled_pen("#f2f2f2", max(2, 3 * self.scale))
        self.node_pen = scaled_pen("#eeeeee", max(1, 2 * self.scale))
        self.node_brush = QBrush(QColor("#4b5563"))
        self.link_font = sized_font(max(12.0, min(24.0, 12.5 * self.scale)))
        self.name_font = sized_font(max(13.0, min(26.0, 14.0 * self.scale)), bold=True)
        self.kind_font = sized_font(max(11.0, min(20.0, 12.0 * self.scale)))

    def draw(self, nodes: List[Dict[str, Any]], links: List[Dict[str, Any]]) -> int:
        """Redraw the scene and return how many links could be drawn."""
        self.scene.clear()
        self.scene.setBackgroundBrush(QBrush(QColor(CANVAS_COLOR)))
        if not nodes:
            message = self.scene.addText("No topology visualization available.")
            message.setDefaultTextColor(QColor("#d1d5db"))
            return 0

        placed_nodes = self._place_nodes(nodes)
        drawn_links = self._draw_links(links, placed_nodes)
        for name, placed_node in placed_nodes.items():
            self._draw_node(name, placed_node)
        self.scene.setSceneRect(self.scene.itemsBoundingRect().adjusted(-110, -90, 110, 110))
        return drawn_links

    def _place_nodes(self, nodes: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
        """Arrange the devices in rows and return the position and size of each."""
        columns = max(2, min(3, int(len(nodes) ** 0.5) + 1))
        spacing_x, spacing_y = int(380 * self.scale), int(280 * self.scale)
        margin = int(90 * self.scale)
        width, height = int(132 * self.scale), int(100 * self.scale)
        placed_nodes: Dict[str, Dict[str, Any]] = {}
        for index, node in enumerate(nodes):
            row, column = divmod(index, columns)
            placed_nodes[str(node.get("name", f"Node{index + 1}"))] = {
                # Stagger alternate rows to reduce label/link overlap on dense topologies.
                "x": margin + column * spacing_x + (row % 2) * 70,
                "y": margin + row * spacing_y,
                "w": width,
                "h": height,
                "kind": topology_node_kind(node),
            }
        return placed_nodes

    def _draw_links(self, links: List[Dict[str, Any]], placed_nodes: Dict[str, Dict[str, Any]]) -> int:
        drawn_links = 0
        links_between: Dict[Tuple[str, ...], int] = {}
        for link in links:
            name_a, name_b = link["a_node"], link["b_node"]
            node_a, node_b = placed_nodes.get(name_a), placed_nodes.get(name_b)
            if not node_a or not node_b:
                continue
            start, end = edge_point(node_a, node_b), edge_point(node_b, node_a)
            self.scene.addLine(*start, *end, self.line_pen).setZValue(1)
            drawn_links += 1

            interface_a = short_interface_label(link["a_interface"])
            interface_b = short_interface_label(link["b_interface"])
            if interface_a or interface_b:
                pair = tuple(sorted((name_a, name_b)))
                self._draw_link_label(f"{interface_a} ↔ {interface_b}", start, end, links_between.get(pair, 0))
                links_between[pair] = links_between.get(pair, 0) + 1
        return drawn_links

    def _draw_link_label(
        self, text: str, start: Tuple[float, float], end: Tuple[float, float], labels_before: int
    ) -> None:
        """Write next to the middle of a link. Labels between the same two devices are stacked."""
        middle_x, middle_y = (start[0] + end[0]) / 2, (start[1] + end[1]) / 2
        dx, dy = end[0] - start[0], end[1] - start[1]
        length = max((dx * dx + dy * dy) ** 0.5, 1.0)
        distance = 22 + labels_before * 18

        label = self.scene.addText(text)
        label.setFont(self.link_font)
        label.setDefaultTextColor(QColor("#ffffff"))
        label.setZValue(4)
        label.setPos(
            middle_x - dy / length * distance - 56 * self.scale, middle_y + dx / length * distance - 16 * self.scale
        )
        box = label.boundingRect().adjusted(-5, -2, 5, 2).translated(label.pos())
        self.scene.addRect(box, QPen(QColor("#5f6368")), QBrush(QColor(CANVAS_COLOR))).setZValue(3)

    def _draw_node(self, name: str, placed_node: Dict[str, Any]) -> None:
        x, y, width, height = (placed_node[key] for key in ("x", "y", "w", "h"))
        kind = placed_node["kind"]
        icon = topology_icon_path(kind, self.settings)
        picture = QPixmap(str(icon)) if icon else QPixmap()
        if picture.isNull():
            self._draw_shape(kind, x, y, width, height)
        else:
            picture = picture.scaled(width, height, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            picture_item = self.scene.addPixmap(picture)
            picture_item.setZValue(2)
            picture_item.setPos(x + (width - picture.width()) / 2, y)

        center = x + width / 2
        name_offset = min(96 * self.scale, len(name) * (5.2 * self.scale))
        self._draw_caption(name, self.name_font, "#ffffff", center - name_offset, y + height + 10 * self.scale)
        self._draw_caption(
            kind.title(), self.kind_font, "#d1d5db", center - 46 * self.scale, y + height + 38 * self.scale
        )

    def _draw_caption(self, text: str, font: QFont, color: str, x: float, y: float) -> None:
        caption = self.scene.addText(text)
        caption.setFont(font)
        caption.setDefaultTextColor(QColor(color))
        caption.setZValue(5)
        caption.setPos(x, y)

    def _draw_shape(self, kind: str, x: float, y: float, width: float, height: float) -> None:
        """Draw a plain shape for a device that has no usable picture."""
        scene, pen, brush = self.scene, self.node_pen, self.node_brush
        if kind == "router":
            scene.addEllipse(x, y, width, height, pen, brush).setZValue(2)
        elif kind == "switch":
            scene.addRect(x, y + 10, width, height - 20, pen, brush).setZValue(2)
            scene.addLine(x + 12, y + height / 2, x + width - 12, y + height / 2, pen).setZValue(3)
        elif kind == "endpoint":
            center, bottom = x + width / 2, y + height
            scene.addRect(x + 18, y + 6, width - 36, height - 24, pen, brush).setZValue(2)
            scene.addLine(center, bottom - 18, center, bottom - 6, pen).setZValue(3)
            scene.addLine(center - 22, bottom - 6, center + 22, bottom - 6, pen).setZValue(3)
        elif kind == "cloud":
            scene.addEllipse(x + 5, y + 20, width * 0.45, height * 0.45, pen, brush).setZValue(2)
            scene.addEllipse(x + width * 0.28, y + 8, width * 0.48, height * 0.55, pen, brush).setZValue(2)
            scene.addEllipse(x + width * 0.55, y + 20, width * 0.40, height * 0.42, pen, brush).setZValue(2)
        else:
            scene.addRect(x, y, width, height, pen, brush).setZValue(2)
