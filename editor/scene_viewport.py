"""QGraphicsView projection of a real ArUco marker and OBJ/PLY mesh."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QImage, QPainter, QPen, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import (
    QGraphicsItem,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
    QLabel,
)

from editor.scene_mesh import MeshLoadError, PreviewMesh, apply_transform, load_preview_mesh
from editor.scene_model import SceneNode
from framework.i18n import t
from framework.markers import marker_sheet
from framework.route import object_label

PIXELS_PER_M = 2200.0
MARKER_LENGTH = 0.08


def project_point(x: float, y: float, z: float) -> QPointF:
    """Elevation view: X right, Z up, Y into the screen. Not a 3D editor camera."""
    return QPointF(
        (x + y * 0.42) * PIXELS_PER_M,
        (-z + y * 0.42) * PIXELS_PER_M,
    )


class MeshGraphicsItem(QGraphicsItem):
    def __init__(self, mesh: PreviewMesh, transform: dict) -> None:
        super().__init__()
        vertices = apply_transform(mesh.vertices, transform)
        projected = [project_point(float(x), float(y), float(z)) for x, y, z in vertices]
        triangles: list[tuple[float, QPolygonF, QColor]] = []
        for a, b, c, rgb in mesh.faces:
            if max(a, b, c) >= len(vertices):
                continue
            depth = float(vertices[a, 1] + vertices[b, 1] + vertices[c, 1])
            polygon = QPolygonF([projected[a], projected[b], projected[c]])
            triangles.append((depth, polygon, QColor(*rgb)))
        triangles.sort(key=lambda item: item[0], reverse=True)
        self._triangles = triangles
        if projected:
            xs = [point.x() for point in projected]
            ys = [point.y() for point in projected]
            self._bounds = QRectF(min(xs), min(ys), max(xs) - min(xs) or 1.0, max(ys) - min(ys) or 1.0)
        else:
            self._bounds = QRectF(-10, -10, 20, 20)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self._bounds.adjusted(-2, -2, 2, 2)

    def paint(self, painter: QPainter, _option, _widget=None) -> None:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        pen = QPen(QColor(20, 20, 28, 80))
        pen.setWidthF(0.0)
        painter.setPen(pen)
        for _depth, polygon, color in self._triangles:
            painter.setBrush(QBrush(color))
            painter.drawPolygon(polygon)


class SceneViewport(QGraphicsView):
    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setBackgroundBrush(QBrush(QColor("#0B0B14")))
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self._status = ""
        self._caption = QLabel(self)
        self._caption.setWordWrap(True)
        self._caption.setStyleSheet("color: #A1A1B5; background: transparent; padding: 8px;")
        self._caption.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.show_empty(t("scene.empty"))

    def wheelEvent(self, event) -> None:  # noqa: N802
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._caption.setGeometry(8, self.height() - 56, max(40, self.width() - 16), 48)

    def _set_caption(self, message: str, error: bool = False) -> None:
        self._status = message
        self._caption.setText(message)
        self._caption.setStyleSheet(
            "color: #EF4444; background: transparent; padding: 8px;"
            if error
            else "color: #A1A1B5; background: transparent; padding: 8px;"
        )

    def show_empty(self, message: str) -> None:
        scene = self.scene()
        scene.clear()
        self._set_caption(message)
        text = scene.addText(message)
        text.setDefaultTextColor(QColor("#A1A1B5"))
        text.setFont(QFont("Segoe UI", 11))
        self._fit(text.boundingRect())

    def show_node(self, node: SceneNode | None, route_root: Path | None) -> None:
        if node is None:
            self.show_empty(t("scene.select_point"))
            return
        scene = self.scene()
        scene.clear()
        self._draw_ground(scene)
        marker_item, marker_error = self._draw_marker(scene, node.marker_id)
        mesh_item, mesh_error = self._draw_mesh(scene, node, route_root)
        error = marker_error or mesh_error
        caption = error or t("scene.caption", id=node.marker_id, object=object_label(node.object))
        self._set_caption(caption, error=bool(error))
        focus = QRectF()
        if marker_item is not None:
            focus = marker_item.sceneBoundingRect()
        if mesh_item is not None:
            mesh_rect = mesh_item.sceneBoundingRect()
            focus = mesh_rect if focus.isNull() else focus.united(mesh_rect)
        if focus.isNull():
            self._fit(scene.itemsBoundingRect())
        else:
            self._fit(focus)
        self._caption.setGeometry(8, self.height() - 56, max(40, self.width() - 16), 48)

    def _draw_ground(self, scene: QGraphicsScene) -> None:
        pen = QPen(QColor(41, 41, 64, 160))
        pen.setWidthF(1.0)
        extent = 0.18
        step = 0.03
        values = np.arange(-extent, extent + 1e-6, step)
        for value in values:
            start_h = project_point(-extent, float(value), 0.0)
            end_h = project_point(extent, float(value), 0.0)
            start_v = project_point(float(value), -extent, 0.0)
            end_v = project_point(float(value), extent, 0.0)
            scene.addLine(start_h.x(), start_h.y(), end_h.x(), end_h.y(), pen)
            scene.addLine(start_v.x(), start_v.y(), end_v.x(), end_v.y(), pen)
        axis_x = QPen(QColor("#EF4444"), 2)
        axis_z = QPen(QColor("#22C55E"), 2)
        origin = project_point(0.0, 0.0, 0.0)
        x_end = project_point(0.08, 0.0, 0.0)
        z_end = project_point(0.0, 0.0, 0.08)
        scene.addLine(origin.x(), origin.y(), x_end.x(), x_end.y(), axis_x)
        scene.addLine(origin.x(), origin.y(), z_end.x(), z_end.y(), axis_z)

    def _draw_marker(self, scene: QGraphicsScene, marker_id: int):
        try:
            sheet = np.ascontiguousarray(marker_sheet(int(marker_id), side=320, border=28))
        except Exception as error:
            return None, t("scene.marker_fail", id=marker_id, error=error)
        height, width = sheet.shape[:2]
        image = QImage(sheet.data, width, height, int(sheet.strides[0]), QImage.Format.Format_Grayscale8).copy()
        pixmap_item = QGraphicsPixmapItem(QPixmap.fromImage(image))
        half = MARKER_LENGTH / 2.0
        corners = [
            project_point(-half, -half, 0.0),
            project_point(half, -half, 0.0),
            project_point(half, half, 0.0),
            project_point(-half, half, 0.0),
        ]
        source = QPolygonF(
            [QPointF(0, 0), QPointF(width, 0), QPointF(width, height), QPointF(0, height)]
        )
        mapped = QPolygonF(corners)
        transform = QTransform()
        if QTransform.quadToQuad(source, mapped, transform):
            pixmap_item.setTransform(transform)
        else:
            pixmap_item.setOffset(-width / 2, -height / 2)
        pixmap_item.setZValue(-1)
        scene.addItem(pixmap_item)
        return pixmap_item, None

    def _draw_mesh(self, scene: QGraphicsScene, node: SceneNode, route_root: Path | None):
        try:
            mesh = load_preview_mesh(node.object, route_root, node.color)
        except MeshLoadError as error:
            return None, str(error)
        except Exception as error:
            return None, t("scene.mesh_fail", object=node.object, error=error)
        item = MeshGraphicsItem(mesh, node.transform)
        item.setZValue(1)
        scene.addItem(item)
        return item, None

    def _fit(self, rect: QRectF) -> None:
        if rect.isNull() or not rect.isValid():
            rect = QRectF(-200, -200, 400, 400)
        self.resetTransform()
        self.fitInView(rect.adjusted(-40, -40, 40, 40), Qt.AspectRatioMode.KeepAspectRatio)
