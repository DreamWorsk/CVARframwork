"""QGraphicsView node editor for Interaction Logic. Does not execute rules."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QGraphicsEllipseItem,
    QGraphicsItem,
    QGraphicsPathItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsTextItem,
    QGraphicsView,
)

from interaction.graph import (
    KIND_ACTION,
    KIND_CONDITION,
    KIND_EVENT,
    GraphEdge,
    GraphNode,
    RuleGraph,
    can_connect,
    validate_graph,
)
from framework.i18n import action_label, condition_label, event_label, t
from interaction.schema import UNAVAILABLE_ACTIONS

NODE_W = 210.0
NODE_H = 78.0
PIN_R = 7.0

KIND_COLORS = {
    KIND_EVENT: QColor("#8B5CF6"),
    KIND_CONDITION: QColor("#22D3EE"),
    KIND_ACTION: QColor("#22C55E"),
}


class PinItem(QGraphicsEllipseItem):
    def __init__(self, incoming: bool, parent: NodeItem) -> None:
        super().__init__(-PIN_R, -PIN_R, PIN_R * 2, PIN_R * 2, parent)
        self.incoming = incoming
        self.setBrush(QColor("#F8FAFC"))
        self.setPen(QPen(QColor("#292940"), 1.5))
        self.setZValue(2)
        self.setCursor(Qt.CursorShape.CrossCursor)
        x = 0.0 if incoming else NODE_W
        self.setPos(x, NODE_H / 2)


class NodeItem(QGraphicsRectItem):
    def __init__(self, node: GraphNode) -> None:
        super().__init__(0, 0, NODE_W, NODE_H)
        self.node = node
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setPos(node.x, node.y)
        self.setZValue(1)
        self._apply_style(False)
        self._title = QGraphicsTextItem(self)
        self._title.setDefaultTextColor(QColor("#F8FAFC"))
        self._title.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        self._title.setPos(12, 8)
        self._subtitle = QGraphicsTextItem(self)
        self._subtitle.setDefaultTextColor(QColor("#A1A1B5"))
        self._subtitle.setFont(QFont("Segoe UI", 8))
        self._subtitle.setPos(12, 32)
        self.in_pin = None if node.kind == KIND_EVENT else PinItem(True, self)
        self.out_pin = PinItem(False, self)
        self.refresh_labels()

    def refresh_labels(self) -> None:
        kind = t(f"logic.kind.{self.node.kind}")
        if self.node.kind == KIND_EVENT:
            title = event_label(self.node.title)
        elif self.node.kind == KIND_CONDITION:
            title = condition_label(self.node.title)
        else:
            title = action_label(self.node.title)
        extra = ""
        if self.node.action is not None and self.node.action.type in UNAVAILABLE_ACTIONS:
            extra = f" · {t('logic.unavailable')}"
            self._set_fill(QColor("#F59E0B"))
        self._title.setPlainText(f"{kind}{extra}")
        self._subtitle.setPlainText(title[:28])

    def _set_fill(self, color: QColor) -> None:
        fill = QColor(color)
        fill.setAlpha(40)
        self.setBrush(fill)
        self.setPen(QPen(color, 2))

    def _apply_style(self, selected: bool) -> None:
        color = KIND_COLORS.get(self.node.kind, QColor("#A1A1B5"))
        if self.node.action is not None and self.node.action.type in UNAVAILABLE_ACTIONS:
            color = QColor("#F59E0B")
        fill = QColor(color)
        fill.setAlpha(70 if selected else 38)
        self.setBrush(fill)
        pen = QPen(color, 2.4 if selected else 1.6)
        self.setPen(pen)

    def itemChange(self, change, value):  # noqa: N802
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            view = self.scene().views()[0] if self.scene() and self.scene().views() else None
            if isinstance(view, LogicGraphView):
                view._sync_edges()
                view._moved = True
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self._apply_style(bool(value))
        return super().itemChange(change, value)

    def pin_scene_pos(self, incoming: bool) -> QPointF:
        pin = self.in_pin if incoming else self.out_pin
        if pin is None:
            return self.scenePos() + QPointF(0, NODE_H / 2)
        return pin.scenePos()


class EdgeItem(QGraphicsPathItem):
    def __init__(self, source: NodeItem, target: NodeItem) -> None:
        super().__init__()
        self.source = source
        self.target = target
        self.setZValue(0)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.update_path()

    def update_path(self) -> None:
        start = self.source.pin_scene_pos(False)
        end = self.target.pin_scene_pos(True)
        path = QPainterPath(start)
        dx = max(80.0, abs(end.x() - start.x()) * 0.45)
        path.cubicTo(start + QPointF(dx, 0), end - QPointF(dx, 0), end)
        self.setPath(path)
        color = QColor("#8B5CF6") if self.isSelected() else QColor("#A1A1B5")
        pen = QPen(color, 2.4 if self.isSelected() else 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        self.setPen(pen)
        self.setBrush(Qt.BrushStyle.NoBrush)

    def itemChange(self, change, value):  # noqa: N802
        if change == QGraphicsItem.GraphicsItemChange.ItemSelectedHasChanged:
            self.update_path()
        return super().itemChange(change, value)


class LogicGraphView(QGraphicsView):
    node_selected = Signal(str)
    graph_changed = Signal()
    node_moved = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setBackgroundBrush(QColor("#0B0B14"))
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self._nodes: dict[str, NodeItem] = {}
        self._edges: list[EdgeItem] = []
        self._temp_path: QGraphicsPathItem | None = None
        self._drag_source: NodeItem | None = None
        self._search = ""
        self._moved = False

    def wheelEvent(self, event) -> None:  # noqa: N802
        factor = 1.12 if event.angleDelta().y() > 0 else 1 / 1.12
        self.scale(factor, factor)

    def set_graph(self, graph: RuleGraph) -> None:
        scene = self.scene()
        scene.clear()
        self._nodes = {}
        self._edges = []
        self._temp_path = None
        self._drag_source = None
        for node in graph.nodes:
            item = NodeItem(node)
            scene.addItem(item)
            self._nodes[node.id] = item
        known = set(self._nodes)
        for edge in graph.edges:
            if edge.source in known and edge.target in known:
                self._add_edge(self._nodes[edge.source], self._nodes[edge.target], emit=False)
        self._fit()
        self.apply_search(self._search)

    def current_graph(self) -> RuleGraph:
        nodes: list[GraphNode] = []
        for node_id, item in self._nodes.items():
            data = item.node
            data.x = item.pos().x()
            data.y = item.pos().y()
            data.id = node_id
            nodes.append(data)
        edges = [
            GraphEdge(item.source.node.id, item.target.node.id)
            for item in self._edges
        ]
        return RuleGraph(nodes=nodes, edges=edges)

    def connection_issues(self) -> list[str]:
        return validate_graph(self.current_graph())

    def selected_node_id(self) -> str | None:
        for item in self.scene().selectedItems():
            if isinstance(item, NodeItem):
                return item.node.id
        return None

    def select_node(self, node_id: str) -> None:
        self.scene().clearSelection()
        item = self._nodes.get(node_id)
        if item is not None:
            item.setSelected(True)
            self.node_selected.emit(node_id)

    def apply_search(self, query: str) -> None:
        self._search = query.strip().lower()
        for item in self._nodes.values():
            haystack = f"{item.node.kind} {item.node.title} {item._subtitle.toPlainText()}".lower()
            match = not self._search or self._search in haystack
            item.setOpacity(1.0 if match else 0.28)

    def add_node(self, node: GraphNode, connect_from: str | None = None) -> None:
        item = NodeItem(node)
        self.scene().addItem(item)
        self._nodes[node.id] = item
        if connect_from and connect_from in self._nodes:
            source = self._nodes[connect_from]
            if can_connect(source.node.kind, node.kind):
                self._add_edge(source, item, emit=False)
        self.graph_changed.emit()

    def delete_selected(self) -> bool:
        selected = list(self.scene().selectedItems())
        changed = False
        for item in selected:
            if isinstance(item, EdgeItem):
                self._remove_edge(item)
                changed = True
            elif isinstance(item, NodeItem) and item.node.kind != KIND_EVENT:
                self._remove_node(item)
                changed = True
        if changed:
            self.graph_changed.emit()
        return changed

    def mousePressEvent(self, event) -> None:  # noqa: N802
        pin = self._pin_at(event.pos())
        if pin is not None and not pin.incoming:
            self._drag_source = pin.parentItem()
            self._temp_path = QGraphicsPathItem()
            pen = QPen(QColor("#8B5CF6"), 1.6, Qt.PenStyle.DashLine)
            self._temp_path.setPen(pen)
            self.scene().addItem(self._temp_path)
            event.accept()
            return
        super().mousePressEvent(event)
        node = self._node_at(event.pos())
        if node is not None:
            self.node_selected.emit(node.node.id)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._temp_path is not None and self._drag_source is not None:
            start = self._drag_source.pin_scene_pos(False)
            end = self.mapToScene(event.pos())
            path = QPainterPath(start)
            dx = max(40.0, abs(end.x() - start.x()) * 0.4)
            path.cubicTo(start + QPointF(dx, 0), end - QPointF(dx, 0), end)
            self._temp_path.setPath(path)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if self._temp_path is not None:
            self.scene().removeItem(self._temp_path)
            self._temp_path = None
            source = self._drag_source
            self._drag_source = None
            pin = self._pin_at(event.pos())
            if source is not None and pin is not None and pin.incoming:
                target = pin.parentItem()
                if isinstance(target, NodeItem):
                    self._try_connect(source, target)
            event.accept()
            return
        super().mouseReleaseEvent(event)
        if self._moved:
            self._moved = False
            self.node_moved.emit("")

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            if self.delete_selected():
                event.accept()
                return
        super().keyPressEvent(event)

    def _try_connect(self, source: NodeItem, target: NodeItem) -> None:
        if source is target:
            return
        if not can_connect(source.node.kind, target.node.kind):
            return
        if any(edge.source is source and edge.target is target for edge in self._edges):
            return
        incoming = [edge for edge in self._edges if edge.target is target]
        if incoming:
            return
        self._add_edge(source, target, emit=True)

    def _add_edge(self, source: NodeItem, target: NodeItem, *, emit: bool) -> None:
        edge = EdgeItem(source, target)
        self.scene().addItem(edge)
        self._edges.append(edge)
        if emit:
            self.graph_changed.emit()

    def _remove_edge(self, edge: EdgeItem) -> None:
        if edge in self._edges:
            self._edges.remove(edge)
        self.scene().removeItem(edge)

    def _remove_node(self, item: NodeItem) -> None:
        for edge in list(self._edges):
            if edge.source is item or edge.target is item:
                self._remove_edge(edge)
        self._nodes.pop(item.node.id, None)
        self.scene().removeItem(item)

    def _sync_edges(self) -> None:
        for edge in self._edges:
            edge.update_path()

    def _fit(self) -> None:
        if not self._nodes:
            self.scene().setSceneRect(QRectF(-40, -40, 800, 400))
            return
        rect = self.scene().itemsBoundingRect().adjusted(-80, -80, 80, 80)
        self.scene().setSceneRect(rect.adjusted(-600, -400, 600, 400))
        self.resetTransform()
        self.centerOn(rect.center())

    def _pin_at(self, view_pos) -> PinItem | None:
        for item in self.items(view_pos):
            if isinstance(item, PinItem):
                return item
        return None

    def _node_at(self, view_pos) -> NodeItem | None:
        for item in self.items(view_pos):
            if isinstance(item, NodeItem):
                return item
            if isinstance(item, PinItem) and isinstance(item.parentItem(), NodeItem):
                return item.parentItem()
        return None
