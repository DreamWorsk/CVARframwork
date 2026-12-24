"""Scene Editor page: hierarchy, viewport, inspector. No runtime/camera changes."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from editor.scene_model import MarkerPoolFullError, SceneDocument, SceneError, SceneNode
from editor.scene_viewport import SceneViewport
from framework.i18n import t
from framework.package import import_model
from framework.route import object_label

OBJECT_CHOICES = ("cube", "pyramid", "hearthstone", "waver", "owl")


class SceneEditorWidget(QWidget):
    document_changed = Signal()
    status_message = Signal(str)
    open_logic_requested = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.document = SceneDocument()
        self._selected_id: str | None = None
        self._updating = False

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._build_hierarchy())
        split.addWidget(self._build_viewport())
        split.addWidget(self._build_inspector())
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 5)
        split.setStretchFactor(2, 3)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(split)
        self.retranslate_ui()

    def set_document(self, document: SceneDocument) -> None:
        self.document = document
        self._selected_id = document.nodes[0].id if document.nodes else None
        self.refresh()

    def selected_node(self) -> SceneNode | None:
        if self._selected_id is None:
            return None
        try:
            return self.document.get(self._selected_id)
        except SceneError:
            return None

    def refresh(self) -> None:
        self._updating = True
        try:
            self._rebuild_tree()
            self._fill_inspector()
            self.viewport.show_node(self.selected_node(), self.document.root)
            if self.viewport._status:
                self.status_message.emit(self.viewport._status)
        finally:
            self._updating = False
        self.document_changed.emit()

    def _build_hierarchy(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 8, 12)
        self.hierarchy_title = QLabel()
        self.hierarchy_title.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
        layout.addWidget(self.hierarchy_title)
        self.hierarchy_hint = QLabel()
        self.hierarchy_hint.setObjectName("Muted")
        self.hierarchy_hint.setWordWrap(True)
        layout.addWidget(self.hierarchy_hint)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemSelectionChanged.connect(self._on_tree_selection)
        layout.addWidget(self.tree, 1)

        buttons = QHBoxLayout()
        self.add_button = QPushButton()
        self.add_button.clicked.connect(self._add_node)
        self.dup_button = QPushButton()
        self.dup_button.clicked.connect(self._duplicate_node)
        self.del_button = QPushButton()
        self.del_button.clicked.connect(self._delete_node)
        buttons.addWidget(self.add_button)
        buttons.addWidget(self.dup_button)
        buttons.addWidget(self.del_button)
        layout.addLayout(buttons)
        return panel

    def _build_viewport(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 12, 0, 12)
        self.viewport_title = QLabel()
        self.viewport_title.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
        layout.addWidget(self.viewport_title)
        self.viewport = SceneViewport()
        layout.addWidget(self.viewport, 1)
        return panel

    def _build_inspector(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 12, 12, 12)
        self.inspector_title = QLabel()
        self.inspector_title.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
        layout.addWidget(self.inspector_title)

        self.inspector_form = QFormLayout()
        self.title_edit = QLineEdit()
        self.title_edit.editingFinished.connect(self._apply_title)
        self.name_label = QLabel()
        self.inspector_form.addRow(self.name_label, self.title_edit)

        self.marker_spin = QSpinBox()
        self.marker_spin.setRange(0, 49)
        self.marker_spin.valueChanged.connect(self._apply_marker)
        self.marker_label = QLabel()
        self.inspector_form.addRow(self.marker_label, self.marker_spin)

        self.object_box = QComboBox()
        for kind in OBJECT_CHOICES:
            self.object_box.addItem(object_label(kind), kind)
        self.object_box.addItem("", "custom")
        self.object_box.currentIndexChanged.connect(self._apply_object)
        self.mesh_label = QLabel()
        self.inspector_form.addRow(self.mesh_label, self.object_box)
        layout.addLayout(self.inspector_form)

        self.import_btn = QPushButton()
        self.import_btn.clicked.connect(self._import_model)
        layout.addWidget(self.import_btn)

        self.transform_box = QGroupBox()
        self.transform_form = QFormLayout(self.transform_box)
        self.pos_edits = self._vec_row("Position")
        self.rot_edits = self._vec_row("Rotation")
        self.scale_edits = self._vec_row("Scale", default=1.0, minimum=0.01)
        self.transform_labels: dict[str, QLabel] = {}
        for prefix, group in (("position", self.pos_edits), ("rotation", self.rot_edits), ("scale", self.scale_edits)):
            for axis, spin in group.items():
                label = QLabel()
                self.transform_labels[f"{prefix}.{axis}"] = label
                self.transform_form.addRow(label, spin)
        layout.addWidget(self.transform_box)

        self.task_heading = QLabel()
        layout.addWidget(self.task_heading)
        self.task_edit = QPlainTextEdit()
        self.task_edit.setFixedHeight(80)
        self.task_edit.textChanged.connect(self._apply_task)
        layout.addWidget(self.task_edit)

        self.interaction_box = QGroupBox()
        interaction_layout = QVBoxLayout(self.interaction_box)
        self.interaction_label = QLabel()
        self.interaction_label.setObjectName("Muted")
        self.interaction_label.setWordWrap(True)
        interaction_layout.addWidget(self.interaction_label)
        self.open_logic_btn = QPushButton()
        self.open_logic_btn.clicked.connect(self.open_logic_requested.emit)
        interaction_layout.addWidget(self.open_logic_btn)
        layout.addWidget(self.interaction_box)

        self.animation_box = QGroupBox()
        animation_layout = QVBoxLayout(self.animation_box)
        self.animation_label = QLabel()
        animation_layout.addWidget(self.animation_label)
        self.animation_box.setEnabled(False)
        layout.addWidget(self.animation_box)

        layout.addStretch(1)
        return panel

    def retranslate_ui(self) -> None:
        self.hierarchy_title.setText(t("scene.hierarchy"))
        self.hierarchy_hint.setText(t("scene.hierarchy_hint"))
        self.add_button.setText(t("scene.add"))
        self.dup_button.setText(t("scene.duplicate"))
        self.del_button.setText(t("scene.delete"))
        self.viewport_title.setText(t("scene.viewport"))
        self.inspector_title.setText(t("panel.inspector").title())
        self.name_label.setText(t("scene.name"))
        self.marker_label.setText(t("scene.marker"))
        self.mesh_label.setText(t("scene.mesh"))
        for index, kind in enumerate(OBJECT_CHOICES):
            self.object_box.setItemText(index, object_label(kind))
        custom_index = self.object_box.findData("custom")
        node = self.selected_node()
        if node is not None and self.object_box.findData(node.object) < 0:
            self.object_box.setItemText(custom_index, t("scene.custom_named", name=node.object))
        else:
            self.object_box.setItemText(custom_index, t("scene.custom"))
        self.import_btn.setText(t("scene.import"))
        self.transform_box.setTitle(t("scene.transform"))
        for axis in self.pos_edits:
            self.transform_labels[f"position.{axis}"].setText(t("scene.position", axis=axis.upper()))
        for axis in self.rot_edits:
            self.transform_labels[f"rotation.{axis}"].setText(t("scene.rotation", axis=axis.upper()))
        for axis in self.scale_edits:
            self.transform_labels[f"scale.{axis}"].setText(t("scene.scale", axis=axis.upper()))
        self.task_heading.setText(t("scene.task"))
        self.interaction_box.setTitle(t("scene.interaction"))
        self.open_logic_btn.setText(t("scene.open_logic"))
        self.animation_box.setTitle(t("scene.animation"))
        self.animation_label.setText(t("scene.animation_unavailable"))
        self._rebuild_tree()
        self._fill_inspector()
        self.viewport.show_node(self.selected_node(), self.document.root)

    def _set_form_label(self, form: QFormLayout, field, text: str) -> None:
        label = form.labelForField(field)
        if label is not None:
            label.setText(text)

    def _vec_row(self, _name: str, default: float = 0.0, minimum: float = -1000.0) -> dict[str, QDoubleSpinBox]:
        spins = {}
        for axis in ("x", "y", "z"):
            spin = QDoubleSpinBox()
            spin.setRange(minimum, 1000.0)
            spin.setDecimals(3)
            spin.setSingleStep(0.01)
            spin.setValue(default)
            spin.valueChanged.connect(self._apply_transform)
            spins[axis] = spin
        return spins

    def _rebuild_tree(self) -> None:
        self.tree.clear()
        root = QTreeWidgetItem([t("scene.tree_scene", title=self.document.title)])
        root.setData(0, Qt.ItemDataRole.UserRole, None)
        self.tree.addTopLevelItem(root)
        selected_item = None
        for node in self.document.nodes:
            item = QTreeWidgetItem([node.title])
            item.setData(0, Qt.ItemDataRole.UserRole, node.id)
            target = QTreeWidgetItem([t("scene.tree_marker", id=f"{node.marker_id:02d}")])
            target.setData(0, Qt.ItemDataRole.UserRole, node.id)
            mesh = QTreeWidgetItem([t("scene.tree_mesh", name=object_label(node.object))])
            mesh.setData(0, Qt.ItemDataRole.UserRole, node.id)
            item.addChild(target)
            item.addChild(mesh)
            root.addChild(item)
            if node.id == self._selected_id:
                selected_item = item
        root.setExpanded(True)
        for index in range(root.childCount()):
            root.child(index).setExpanded(True)
        if selected_item is not None:
            self.tree.setCurrentItem(selected_item)
        elif root.childCount():
            self.tree.setCurrentItem(root.child(0))
            self._selected_id = root.child(0).data(0, Qt.ItemDataRole.UserRole)

    def _on_tree_selection(self) -> None:
        if self._updating:
            return
        item = self.tree.currentItem()
        if item is None:
            return
        node_id = item.data(0, Qt.ItemDataRole.UserRole)
        if not node_id:
            return
        if node_id == self._selected_id:
            self._fill_inspector()
            self.viewport.show_node(self.selected_node(), self.document.root)
            return
        self._selected_id = node_id
        self._fill_inspector()
        self.viewport.show_node(self.selected_node(), self.document.root)
        if self.viewport._status:
            self.status_message.emit(self.viewport._status)

    def _fill_inspector(self) -> None:
        node = self.selected_node()
        enabled = node is not None
        for widget in (
            self.title_edit,
            self.marker_spin,
            self.object_box,
            self.task_edit,
            *self.pos_edits.values(),
            *self.rot_edits.values(),
            *self.scale_edits.values(),
        ):
            widget.setEnabled(enabled)
        self.dup_button.setEnabled(enabled)
        self.del_button.setEnabled(enabled)
        if node is None:
            return
        previous = self._updating
        self._updating = True
        try:
            self.title_edit.setText(node.title)
            self.marker_spin.setValue(int(node.marker_id))
            index = self.object_box.findData(node.object)
            if index < 0:
                custom_index = self.object_box.findData("custom")
                self.object_box.setItemText(custom_index, t("scene.custom_named", name=node.object))
                self.object_box.setCurrentIndex(custom_index)
            else:
                custom_index = self.object_box.findData("custom")
                self.object_box.setItemText(custom_index, t("scene.custom"))
                self.object_box.setCurrentIndex(index)
            transform = node.transform
            for axis, key in zip(("x", "y", "z"), range(3)):
                self.pos_edits[axis].setValue(float(transform["position"][key]))
                self.rot_edits[axis].setValue(float(transform["rotation"][key]))
                self.scale_edits[axis].setValue(float(transform["scale"][key]))
            if self.task_edit.toPlainText() != node.task:
                self.task_edit.setPlainText(node.task)
            matching = 0
            for rule in self.document.logic().rules:
                if rule.event.target == node.id:
                    matching += 1
            self.interaction_label.setText(t("scene.rules_here", count=matching))
        finally:
            self._updating = previous

    def _add_node(self) -> None:
        try:
            node = self.document.add_node()
        except MarkerPoolFullError as error:
            QMessageBox.warning(self, t("scene.dialog"), str(error))
            return
        self._selected_id = node.id
        self.refresh()
        self.status_message.emit(t("scene.added", title=node.title, marker=node.marker_id))

    def _duplicate_node(self) -> None:
        if self._selected_id is None:
            return
        try:
            node = self.document.duplicate_node(self._selected_id)
        except MarkerPoolFullError as error:
            QMessageBox.warning(self, t("scene.dialog"), str(error))
            return
        except SceneError as error:
            QMessageBox.warning(self, t("scene.dialog"), str(error))
            return
        self._selected_id = node.id
        self.refresh()
        self.status_message.emit(t("scene.duplicated", title=node.title, marker=node.marker_id))

    def _delete_node(self) -> None:
        if self._selected_id is None:
            return
        node_id = self._selected_id
        try:
            self.document.delete_node(node_id)
        except SceneError as error:
            QMessageBox.warning(self, t("scene.dialog"), str(error))
            return
        self._selected_id = self.document.nodes[0].id if self.document.nodes else None
        self.refresh()
        self.status_message.emit(t("scene.deleted"))

    def _apply_title(self) -> None:
        if self._updating or self._selected_id is None:
            return
        self.document.set_title(self._selected_id, self.title_edit.text())
        self._rebuild_tree()
        self.document_changed.emit()

    def _apply_marker(self, value: int) -> None:
        if self._updating or self._selected_id is None:
            return
        try:
            self.document.set_marker_id(self._selected_id, value)
        except SceneError as error:
            QMessageBox.warning(self, t("scene.dialog"), str(error))
            self._updating = True
            self.marker_spin.setValue(self.document.get(self._selected_id).marker_id)
            self._updating = False
            return
        self.refresh()

    def _apply_object(self) -> None:
        if self._updating or self._selected_id is None:
            return
        kind = self.object_box.currentData()
        if kind == "custom":
            self._import_model()
            return
        self.document.set_object(self._selected_id, kind)
        self.refresh()

    def _apply_transform(self) -> None:
        if self._updating or self._selected_id is None:
            return
        self.document.set_transform(
            self._selected_id,
            position=[self.pos_edits[axis].value() for axis in ("x", "y", "z")],
            rotation=[self.rot_edits[axis].value() for axis in ("x", "y", "z")],
            scale=[self.scale_edits[axis].value() for axis in ("x", "y", "z")],
        )
        self.viewport.show_node(self.selected_node(), self.document.root)
        self.document_changed.emit()

    def _apply_task(self) -> None:
        if self._updating or self._selected_id is None:
            return
        self.document.set_task(self._selected_id, self.task_edit.toPlainText())
        self.document_changed.emit()

    def _import_model(self) -> None:
        if self._selected_id is None:
            return
        path, _filter = QFileDialog.getOpenFileName(
            self,
            t("scene.import"),
            str(self.document.root or ""),
            "Meshes (*.obj *.ply);;All files (*.*)",
        )
        if not path:
            self._fill_inspector()
            return
        try:
            if self.document.root is None:
                raise SceneError(t("scene.save_before_import"))
            relative = import_model(path, self.document.root)
            self.document.set_object(self._selected_id, relative)
        except Exception as error:
            QMessageBox.critical(self, t("scene.import_dialog"), str(error))
            self._fill_inspector()
            return
        self.refresh()
        self.status_message.emit(t("scene.imported", path=relative))
