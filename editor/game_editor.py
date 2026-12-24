"""Phase 8 Game Systems editor. YAML `game` block, explicit Save."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from editor.scene_model import SceneDocument
from framework.i18n import t
from game.state import CollectibleDef, GameDefinition, ObjectiveDef


class GameSystemsWidget(QWidget):
    document_changed = Signal()
    status_message = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.document = SceneDocument()
        self._game = GameDefinition()
        self._updating = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        self.title_label = QLabel()
        self.title_label.setFont(QFont("Segoe UI", 16, QFont.Weight.DemiBold))
        layout.addWidget(self.title_label)
        self.hint_label = QLabel()
        self.hint_label.setObjectName("Muted")
        self.hint_label.setWordWrap(True)
        layout.addWidget(self.hint_label)

        self.header_form = QFormLayout()
        self.health_spin = QSpinBox()
        self.health_spin.setRange(0, 99)
        self.health_spin.valueChanged.connect(self._apply_header)
        self.health_label = QLabel()
        self.header_form.addRow(self.health_label, self.health_spin)
        self.countdown_spin = QDoubleSpinBox()
        self.countdown_spin.setRange(0.0, 3600.0)
        self.countdown_spin.setDecimals(1)
        self.countdown_spin.valueChanged.connect(self._apply_header)
        self.countdown_label = QLabel()
        self.header_form.addRow(self.countdown_label, self.countdown_spin)
        layout.addLayout(self.header_form)

        columns = QHBoxLayout()
        columns.addWidget(self._objective_panel(), 1)
        columns.addWidget(self._collectible_panel(), 1)
        layout.addLayout(columns, 1)

        self.note_label = QLabel()
        self.note_label.setObjectName("Muted")
        self.note_label.setWordWrap(True)
        layout.addWidget(self.note_label)
        self.retranslate_ui()

    def set_document(self, document: SceneDocument) -> None:
        self.document = document
        self.refresh()

    def refresh(self) -> None:
        self._updating = True
        try:
            self._game = self.document.game()
            self.health_spin.setValue(int(self._game.health))
            self.countdown_spin.setValue(float(self._game.countdown or 0))
            self._rebuild_objectives()
            self._rebuild_collectibles()
        finally:
            self._updating = False

    def _commit(self) -> None:
        self.document.set_game(self._game)
        self.document_changed.emit()

    def _objective_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.objectives_heading = QLabel()
        layout.addWidget(self.objectives_heading)
        self.objective_list = QListWidget()
        self.objective_list.itemSelectionChanged.connect(self._fill_objective)
        layout.addWidget(self.objective_list, 1)
        self.obj_form = QFormLayout()
        self.obj_id = QLineEdit()
        self.obj_id.editingFinished.connect(self._apply_objective)
        self.obj_id_label = QLabel()
        self.obj_form.addRow(self.obj_id_label, self.obj_id)
        self.obj_title = QLineEdit()
        self.obj_title.editingFinished.connect(self._apply_objective)
        self.obj_title_label = QLabel()
        self.obj_form.addRow(self.obj_title_label, self.obj_title)
        self.obj_target = QLineEdit()
        self.obj_target.editingFinished.connect(self._apply_objective)
        self.obj_target_label = QLabel()
        self.obj_form.addRow(self.obj_target_label, self.obj_target)
        layout.addLayout(self.obj_form)
        buttons = QHBoxLayout()
        self.add_objective_btn = QPushButton()
        self.add_objective_btn.clicked.connect(self._add_objective)
        self.del_objective_btn = QPushButton()
        self.del_objective_btn.clicked.connect(self._delete_objective)
        buttons.addWidget(self.add_objective_btn)
        buttons.addWidget(self.del_objective_btn)
        layout.addLayout(buttons)
        return panel

    def _collectible_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        self.collectibles_heading = QLabel()
        layout.addWidget(self.collectibles_heading)
        self.collectible_list = QListWidget()
        self.collectible_list.itemSelectionChanged.connect(self._fill_collectible)
        layout.addWidget(self.collectible_list, 1)
        self.col_form = QFormLayout()
        self.col_id = QLineEdit()
        self.col_id.editingFinished.connect(self._apply_collectible)
        self.col_id_label = QLabel()
        self.col_form.addRow(self.col_id_label, self.col_id)
        self.col_title = QLineEdit()
        self.col_title.editingFinished.connect(self._apply_collectible)
        self.col_title_label = QLabel()
        self.col_form.addRow(self.col_title_label, self.col_title)
        self.col_target = QLineEdit()
        self.col_target.editingFinished.connect(self._apply_collectible)
        self.col_target_label = QLabel()
        self.col_form.addRow(self.col_target_label, self.col_target)
        layout.addLayout(self.col_form)
        buttons = QHBoxLayout()
        self.add_collectible_btn = QPushButton()
        self.add_collectible_btn.clicked.connect(self._add_collectible)
        self.del_collectible_btn = QPushButton()
        self.del_collectible_btn.clicked.connect(self._delete_collectible)
        buttons.addWidget(self.add_collectible_btn)
        buttons.addWidget(self.del_collectible_btn)
        layout.addLayout(buttons)
        return panel

    def retranslate_ui(self) -> None:
        self.title_label.setText(t("game.title"))
        self.hint_label.setText(t("game.hint"))
        self.health_label.setText(t("game.health"))
        self.countdown_label.setText(t("game.countdown"))
        self.objectives_heading.setText(t("game.objectives"))
        self.obj_id_label.setText(t("game.id"))
        self.obj_title_label.setText(t("game.title_field"))
        self.obj_target_label.setText(t("game.target"))
        self.add_objective_btn.setText(t("game.add_objective"))
        self.del_objective_btn.setText(t("scene.delete"))
        self.collectibles_heading.setText(t("game.collectibles"))
        self.col_id_label.setText(t("game.id"))
        self.col_title_label.setText(t("game.title_field"))
        self.col_target_label.setText(t("game.target"))
        self.add_collectible_btn.setText(t("game.add_collectible"))
        self.del_collectible_btn.setText(t("scene.delete"))
        self.note_label.setText(t("game.note"))

    def _set_form_label(self, form: QFormLayout, field, text: str) -> None:
        label = form.labelForField(field)
        if label is not None:
            label.setText(text)

    def _rebuild_objectives(self) -> None:
        self.objective_list.blockSignals(True)
        self.objective_list.clear()
        for item in self._game.objectives:
            row = QListWidgetItem(f"{item.id}  ·  {item.title}  →  {item.target or '—'}")
            row.setData(Qt.ItemDataRole.UserRole, item.id)
            self.objective_list.addItem(row)
        self.objective_list.blockSignals(False)
        if self._game.objectives:
            self.objective_list.setCurrentRow(0)

    def _rebuild_collectibles(self) -> None:
        self.collectible_list.blockSignals(True)
        self.collectible_list.clear()
        for item in self._game.collectibles:
            row = QListWidgetItem(f"{item.id}  ·  {item.title}  →  {item.target}")
            row.setData(Qt.ItemDataRole.UserRole, item.id)
            self.collectible_list.addItem(row)
        self.collectible_list.blockSignals(False)
        if self._game.collectibles:
            self.collectible_list.setCurrentRow(0)

    def _apply_header(self) -> None:
        if self._updating:
            return
        self._game.health = int(self.health_spin.value())
        self._game.countdown = float(self.countdown_spin.value())
        self._commit()

    def _fill_objective(self) -> None:
        item = self.objective_list.currentItem()
        if item is None:
            return
        objective_id = item.data(Qt.ItemDataRole.UserRole)
        for objective in self._game.objectives:
            if objective.id == objective_id:
                self._updating = True
                try:
                    self.obj_id.setText(objective.id)
                    self.obj_title.setText(objective.title)
                    self.obj_target.setText(objective.target)
                finally:
                    self._updating = False
                return

    def _fill_collectible(self) -> None:
        item = self.collectible_list.currentItem()
        if item is None:
            return
        collectible_id = item.data(Qt.ItemDataRole.UserRole)
        for collectible in self._game.collectibles:
            if collectible.id == collectible_id:
                self._updating = True
                try:
                    self.col_id.setText(collectible.id)
                    self.col_title.setText(collectible.title)
                    self.col_target.setText(collectible.target)
                finally:
                    self._updating = False
                return

    def _unique_id(self, prefix: str, used: set[str]) -> str:
        index = 1
        while f"{prefix}_{index}" in used:
            index += 1
        return f"{prefix}_{index}"

    def _add_objective(self) -> None:
        used = {item.id for item in self._game.objectives}
        objective_id = self._unique_id("objective", used)
        target = self.document.nodes[0].id if self.document.nodes else ""
        self._game.objectives.append(ObjectiveDef(id=objective_id, title=objective_id.replace("_", " ").title(), target=target))
        self._commit()
        self._rebuild_objectives()
        self.status_message.emit(t("game.added_objective"))

    def _delete_objective(self) -> None:
        item = self.objective_list.currentItem()
        if item is None:
            return
        objective_id = item.data(Qt.ItemDataRole.UserRole)
        self._game.objectives = [entry for entry in self._game.objectives if entry.id != objective_id]
        self._commit()
        self._rebuild_objectives()

    def _apply_objective(self) -> None:
        if self._updating:
            return
        item = self.objective_list.currentItem()
        if item is None:
            return
        old_id = item.data(Qt.ItemDataRole.UserRole)
        new_id = self.obj_id.text().strip() or old_id
        for index, objective in enumerate(self._game.objectives):
            if objective.id == old_id:
                self._game.objectives[index] = ObjectiveDef(
                    id=new_id,
                    title=self.obj_title.text().strip() or new_id,
                    target=self.obj_target.text().strip(),
                )
                break
        self._commit()
        self._rebuild_objectives()

    def _add_collectible(self) -> None:
        used = {item.id for item in self._game.collectibles}
        item_id = self._unique_id("item", used)
        target = self.document.nodes[0].id if self.document.nodes else "entrance"
        self._game.collectibles.append(
            CollectibleDef(id=item_id, title=item_id.replace("_", " ").title(), target=target)
        )
        self._commit()
        self._rebuild_collectibles()
        self.status_message.emit(t("game.added_collectible"))

    def _delete_collectible(self) -> None:
        item = self.collectible_list.currentItem()
        if item is None:
            return
        collectible_id = item.data(Qt.ItemDataRole.UserRole)
        self._game.collectibles = [entry for entry in self._game.collectibles if entry.id != collectible_id]
        self._commit()
        self._rebuild_collectibles()

    def _apply_collectible(self) -> None:
        if self._updating:
            return
        item = self.collectible_list.currentItem()
        if item is None:
            return
        old_id = item.data(Qt.ItemDataRole.UserRole)
        new_id = self.col_id.text().strip() or old_id
        target = self.col_target.text().strip()
        if not target:
            return
        for index, collectible in enumerate(self._game.collectibles):
            if collectible.id == old_id:
                self._game.collectibles[index] = CollectibleDef(
                    id=new_id,
                    title=self.col_title.text().strip() or new_id,
                    target=target,
                )
                break
        self._commit()
        self._rebuild_collectibles()
