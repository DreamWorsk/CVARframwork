"""Phase 6 Interaction Logic: visual graph over the Phase 5 engine."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from editor.logic_graph import LogicGraphView
from editor.scene_model import SceneDocument
from framework.i18n import action_label, condition_label, event_label, t
from interaction.graph import (
    KIND_ACTION,
    KIND_CONDITION,
    KIND_EVENT,
    GraphNode,
    action_node_id,
    condition_node_id,
    graph_to_rule,
    rule_to_graph,
)
from interaction.schema import (
    UNAVAILABLE_ACTIONS,
    UNAVAILABLE_REASONS,
    Action,
    ActionType,
    Condition,
    ConditionType,
    EventSpec,
    EventType,
    InteractionDocument,
    Rule,
    VariableDef,
    infer_type,
)
from interaction.validator import InteractionValidator

EVENT_KINDS = (
    EventType.ON_SCENE_START,
    EventType.ON_TARGET_DETECTED,
    EventType.ON_TARGET_LOST,
    EventType.ON_OBJECT_CLICKED,
    EventType.ON_TIMER,
    EventType.ON_VARIABLE_CHANGED,
    EventType.ON_TASK_COMPLETED,
    EventType.ON_ITEM_COLLECTED,
    EventType.ON_GAME_WON,
    EventType.ON_GAME_LOST,
    EventType.ON_ENTERED,
    EventType.ON_EXITED,
)

CONDITION_KINDS = (
    ConditionType.VARIABLE_EQUALS,
    ConditionType.VARIABLE_NOT_EQUALS,
    ConditionType.VARIABLE_GREATER_THAN,
    ConditionType.VARIABLE_LESS_THAN,
    ConditionType.TARGET_DETECTED,
    ConditionType.TARGET_LOST,
    ConditionType.OBJECT_VISIBLE,
    ConditionType.TASK_COMPLETED,
    ConditionType.HAS_ITEM,
    ConditionType.GAME_STATE_EQUALS,
    ConditionType.HEALTH_EQUALS,
    ConditionType.OBJECTIVE_COMPLETE,
)

UNAVAILABLE_KEYS = {
    ActionType.PLAY_ANIMATION: "unavail.animation",
    ActionType.STOP_ANIMATION: "unavail.animation",
    ActionType.PLAY_SOUND: "unavail.audio",
    ActionType.STOP_SOUND: "unavail.audio",
    ActionType.CHANGE_MATERIAL: "unavail.material",
    ActionType.LOAD_SCENE: "unavail.load_scene",
}


def _action_label(kind: ActionType) -> str:
    name = action_label(kind.value)
    if kind in UNAVAILABLE_ACTIONS:
        return f"{name}  ·  {t('logic.unavailable')}"
    return name


def _unavailable_text(kind: ActionType) -> str:
    key = UNAVAILABLE_KEYS.get(kind)
    return t(key) if key else UNAVAILABLE_REASONS.get(kind, "")


def parse_scalar(text: str):
    raw = str(text).strip()
    lowered = raw.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    try:
        if raw.startswith("0") and raw not in {"0", "0.0"} and "." not in raw:
            return raw
        if "." in raw:
            return float(raw)
        return int(raw)
    except ValueError:
        return raw


class InteractionLogicWidget(QWidget):
    document_changed = Signal()
    status_message = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.document = SceneDocument()
        self._logic = InteractionDocument()
        self._selected_id: str | None = None
        self._updating = 0
        self._inspector_kind = KIND_EVENT
        self._inspector_index = 0

        split = QSplitter(Qt.Orientation.Horizontal)
        split.addWidget(self._build_rules())
        split.addWidget(self._build_graph_panel())
        right = QSplitter(Qt.Orientation.Vertical)
        right.addWidget(self._build_inspector())
        right.addWidget(self._build_variables())
        right.setStretchFactor(0, 3)
        right.setStretchFactor(1, 2)
        split.addWidget(right)
        split.setStretchFactor(0, 2)
        split.setStretchFactor(1, 5)
        split.setStretchFactor(2, 3)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(split)
        self.retranslate_ui()

    def set_document(self, document: SceneDocument) -> None:
        self.document = document
        self._logic = document.logic()
        self._selected_id = self._logic.rules[0].id if self._logic.rules else None
        self.refresh()

    def refresh(self) -> None:
        self._updating += 1
        try:
            self._logic = self.document.logic()
            if self._selected_id and not any(rule.id == self._selected_id for rule in self._logic.rules):
                self._selected_id = self._logic.rules[0].id if self._logic.rules else None
            self._rebuild_rule_list()
            self._rebuild_variable_list()
            self._fill_editor()
            self._show_validation()
        finally:
            self._updating -= 1

    def _commit(self) -> None:
        self.document.set_logic(self._logic)
        self.document_changed.emit()
        self._show_validation()

    def _targets(self) -> list[str]:
        return [node.id for node in self.document.nodes]

    def _variable_names(self) -> list[str]:
        return [item.name for item in self._logic.variables]

    def _selected_rule(self) -> Rule | None:
        if self._selected_id is None:
            return None
        try:
            return self._logic.get_rule(self._selected_id)
        except KeyError:
            return None

    def _build_rules(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 12, 8, 12)
        self.rules_title = QLabel()
        self.rules_title.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
        layout.addWidget(self.rules_title)
        self.rules_hint = QLabel()
        self.rules_hint.setObjectName("Muted")
        self.rules_hint.setWordWrap(True)
        layout.addWidget(self.rules_hint)
        self.search_edit = QLineEdit()
        self.search_edit.textChanged.connect(self._on_search)
        layout.addWidget(self.search_edit)
        self.rule_list = QListWidget()
        self.rule_list.itemSelectionChanged.connect(self._on_rule_selected)
        layout.addWidget(self.rule_list, 1)
        buttons = QHBoxLayout()
        self.add_rule_btn = QPushButton()
        self.add_rule_btn.clicked.connect(self._add_rule)
        self.delete_rule_btn = QPushButton()
        self.delete_rule_btn.clicked.connect(self._delete_rule)
        buttons.addWidget(self.add_rule_btn)
        buttons.addWidget(self.delete_rule_btn)
        layout.addLayout(buttons)
        return panel

    def _build_graph_panel(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 12, 8, 12)
        self.graph_heading = QLabel()
        self.graph_heading.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
        layout.addWidget(self.graph_heading)
        tools = QHBoxLayout()
        self.add_condition_btn = QPushButton()
        self.add_condition_btn.clicked.connect(self._add_condition)
        self.add_action_btn = QPushButton()
        self.add_action_btn.clicked.connect(self._add_action)
        self.delete_node_btn = QPushButton()
        self.delete_node_btn.clicked.connect(self._delete_graph_selection)
        tools.addWidget(self.add_condition_btn)
        tools.addWidget(self.add_action_btn)
        tools.addWidget(self.delete_node_btn)
        tools.addStretch(1)
        layout.addLayout(tools)
        self.graph_view = LogicGraphView()
        self.graph_view.node_selected.connect(self._on_graph_node_selected)
        self.graph_view.graph_changed.connect(self._on_graph_changed)
        self.graph_view.node_moved.connect(self._on_graph_moved)
        layout.addWidget(self.graph_view, 1)
        self.graph_issues = QLabel("")
        self.graph_issues.setWordWrap(True)
        self.graph_issues.setObjectName("Muted")
        layout.addWidget(self.graph_issues)
        return panel

    def _build_inspector(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 12, 12, 8)
        self.inspector_heading = QLabel()
        self.inspector_heading.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
        layout.addWidget(self.inspector_heading)

        self.rule_form = QFormLayout()
        self.id_edit = QLineEdit()
        self.id_edit.editingFinished.connect(self._apply_id)
        self.rule_id_label = self._add_row(self.rule_form, self.id_edit)
        self.enabled_box = QCheckBox()
        self.enabled_box.toggled.connect(self._apply_enabled)
        self.rule_form.addRow(self.enabled_box)
        self.mode_box = QComboBox()
        self.mode_box.addItem("", "all")
        self.mode_box.addItem("", "any")
        self.mode_box.currentIndexChanged.connect(self._apply_mode)
        self.mode_label = self._add_row(self.rule_form, self.mode_box)
        layout.addLayout(self.rule_form)

        self.event_box_group = QGroupBox()
        self.event_form = QFormLayout(self.event_box_group)
        self.event_box = QComboBox()
        for kind in EVENT_KINDS:
            self.event_box.addItem(event_label(kind.value), kind.value)
        self.event_box.currentIndexChanged.connect(self._apply_event)
        self.event_type_label = self._add_row(self.event_form, self.event_box)
        self.event_target = QComboBox()
        self.event_target.currentIndexChanged.connect(self._apply_event)
        self.event_target_label = self._add_row(self.event_form, self.event_target)
        self.event_variable = QComboBox()
        self.event_variable.setEditable(True)
        self.event_variable.currentTextChanged.connect(self._apply_event)
        self.event_variable_label = self._add_row(self.event_form, self.event_variable)
        self.event_timer = QLineEdit()
        self.event_timer.editingFinished.connect(self._apply_event)
        self.event_timer_label = self._add_row(self.event_form, self.event_timer)
        layout.addWidget(self.event_box_group)

        self.cond_box_group = QGroupBox()
        self.cond_form = QFormLayout(self.cond_box_group)
        self.cond_type = QComboBox()
        for kind in CONDITION_KINDS:
            self.cond_type.addItem(condition_label(kind.value), kind.value)
        self.cond_type.currentIndexChanged.connect(self._apply_condition)
        self.cond_type_label = self._add_row(self.cond_form, self.cond_type)
        self.cond_name = QComboBox()
        self.cond_name.setEditable(True)
        self.cond_name.currentTextChanged.connect(self._apply_condition)
        self.cond_name_label = self._add_row(self.cond_form, self.cond_name)
        self.cond_value = QLineEdit()
        self.cond_value.editingFinished.connect(self._apply_condition)
        self.cond_value_label = self._add_row(self.cond_form, self.cond_value)
        self.cond_target = QComboBox()
        self.cond_target.currentIndexChanged.connect(self._apply_condition)
        self.cond_target_label = self._add_row(self.cond_form, self.cond_target)
        layout.addWidget(self.cond_box_group)

        self.action_box_group = QGroupBox()
        self.act_form = QFormLayout(self.action_box_group)
        self.action_type = QComboBox()
        for kind in ActionType:
            if kind == ActionType.UNKNOWN:
                continue
            self.action_type.addItem(_action_label(kind), kind.value)
        self.action_type.currentIndexChanged.connect(self._apply_action)
        self.action_type_label = self._add_row(self.act_form, self.action_type)
        self.action_target = QComboBox()
        self.action_target.currentIndexChanged.connect(self._apply_action)
        self.action_target_label = self._add_row(self.act_form, self.action_target)
        self.action_name = QComboBox()
        self.action_name.setEditable(True)
        self.action_name.currentTextChanged.connect(self._apply_action)
        self.action_name_label = self._add_row(self.act_form, self.action_name)
        self.action_value = QLineEdit()
        self.action_value.editingFinished.connect(self._apply_action)
        self.action_value_label = self._add_row(self.act_form, self.action_value)
        self.action_text = QPlainTextEdit()
        self.action_text.setFixedHeight(56)
        self.action_text.textChanged.connect(self._apply_action)
        self.action_text_label = self._add_row(self.act_form, self.action_text)
        self.action_amount = QSpinBox()
        self.action_amount.setRange(-100000, 100000)
        self.action_amount.valueChanged.connect(self._apply_action)
        self.action_amount_label = self._add_row(self.act_form, self.action_amount)
        self.action_duration = QDoubleSpinBox()
        self.action_duration.setRange(0.0, 3600.0)
        self.action_duration.setDecimals(2)
        self.action_duration.valueChanged.connect(self._apply_action)
        self.action_duration_label = self._add_row(self.act_form, self.action_duration)
        self.action_timer = QLineEdit()
        self.action_timer.editingFinished.connect(self._apply_action)
        self.action_timer_label = self._add_row(self.act_form, self.action_timer)
        self.unavailable_label = QLabel("")
        self.unavailable_label.setObjectName("Muted")
        self.unavailable_label.setWordWrap(True)
        self.act_form.addRow(self.unavailable_label)
        layout.addWidget(self.action_box_group)

        self.validation_label = QLabel("")
        self.validation_label.setWordWrap(True)
        layout.addWidget(self.validation_label)
        layout.addStretch(1)
        return panel

    def _build_variables(self) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(8, 8, 12, 12)
        self.variables_title = QLabel()
        self.variables_title.setFont(QFont("Segoe UI", 11, QFont.Weight.DemiBold))
        layout.addWidget(self.variables_title)
        self.var_list = QListWidget()
        self.var_list.itemSelectionChanged.connect(self._fill_variable_form)
        layout.addWidget(self.var_list, 1)
        self.var_form = QFormLayout()
        self.var_name = QLineEdit()
        self.var_name.editingFinished.connect(self._apply_variable)
        self.var_name_label = self._add_row(self.var_form, self.var_name)
        self.var_type = QComboBox()
        for type_name in ("bool", "int", "float", "str"):
            self.var_type.addItem(type_name, type_name)
        self.var_type.currentIndexChanged.connect(self._apply_variable)
        self.var_type_label = self._add_row(self.var_form, self.var_type)
        self.var_value = QLineEdit()
        self.var_value.editingFinished.connect(self._apply_variable)
        self.var_value_label = self._add_row(self.var_form, self.var_value)
        layout.addLayout(self.var_form)
        buttons = QHBoxLayout()
        self.add_var_btn = QPushButton()
        self.add_var_btn.clicked.connect(self._add_variable)
        self.del_var_btn = QPushButton()
        self.del_var_btn.clicked.connect(self._delete_variable)
        buttons.addWidget(self.add_var_btn)
        buttons.addWidget(self.del_var_btn)
        layout.addLayout(buttons)
        self.logic_note = QLabel()
        self.logic_note.setObjectName("Muted")
        self.logic_note.setWordWrap(True)
        layout.addWidget(self.logic_note)
        return panel

    def retranslate_ui(self) -> None:
        self.rules_title.setText(t("logic.title"))
        self.rules_hint.setText(t("logic.hint"))
        self.search_edit.setPlaceholderText(t("logic.search"))
        self.add_rule_btn.setText(t("logic.add_rule"))
        self.delete_rule_btn.setText(t("scene.delete"))
        self.graph_heading.setText(t("logic.graph"))
        self.add_condition_btn.setText(t("logic.add_condition"))
        self.add_action_btn.setText(t("logic.add_action"))
        self.delete_node_btn.setText(t("logic.delete_node"))
        self.inspector_heading.setText(t("panel.inspector").title())
        self.rule_id_label.setText(t("logic.rule_id"))
        self.enabled_box.setText(t("logic.enabled"))
        self.mode_label.setText(t("logic.conditions"))
        self.mode_box.setItemText(0, t("logic.mode_all"))
        self.mode_box.setItemText(1, t("logic.mode_any"))
        self.event_box_group.setTitle(t("logic.event"))
        self.event_type_label.setText(t("logic.type"))
        self.event_target_label.setText(t("logic.target"))
        self.event_variable_label.setText(t("logic.variable"))
        self.event_timer_label.setText(t("logic.timer"))
        for index in range(self.event_box.count()):
            self.event_box.setItemText(index, event_label(str(self.event_box.itemData(index))))
        self.cond_box_group.setTitle(t("logic.condition"))
        self.cond_type_label.setText(t("logic.type"))
        self.cond_name_label.setText(t("logic.variable"))
        self.cond_value_label.setText(t("logic.value"))
        self.cond_target_label.setText(t("logic.target"))
        for index in range(self.cond_type.count()):
            self.cond_type.setItemText(index, condition_label(str(self.cond_type.itemData(index))))
        self.action_box_group.setTitle(t("logic.action"))
        self.action_type_label.setText(t("logic.type"))
        self.action_target_label.setText(t("logic.target"))
        self.action_name_label.setText(t("logic.variable"))
        self.action_value_label.setText(t("logic.value"))
        self.action_text_label.setText(t("logic.text"))
        self.action_amount_label.setText(t("logic.amount"))
        self.action_duration_label.setText(t("logic.duration"))
        self.action_timer_label.setText(t("logic.timer_clip"))
        for index in range(self.action_type.count()):
            kind = ActionType(self.action_type.itemData(index))
            self.action_type.setItemText(index, _action_label(kind))
        self.variables_title.setText(t("logic.variables"))
        self.var_name_label.setText(t("scene.name"))
        self.var_type_label.setText(t("logic.type"))
        self.var_value_label.setText(t("logic.value"))
        self.add_var_btn.setText(t("scene.add"))
        self.del_var_btn.setText(t("scene.delete"))
        self.logic_note.setText(t("logic.note"))
        for item in self.graph_view._nodes.values():
            item.refresh_labels()
        self._rebuild_rule_list()
        self._show_validation()
        rule = self._selected_rule()
        if rule is not None:
            selected = self.graph_view.selected_node_id()
            if selected:
                self._on_graph_node_selected(selected)

    def _add_row(self, form: QFormLayout, field) -> QLabel:
        label = QLabel()
        form.addRow(label, field)
        return label

    def _rebuild_rule_list(self) -> None:
        self.rule_list.blockSignals(True)
        self.rule_list.clear()
        selected_row = 0
        for index, rule in enumerate(self._logic.rules):
            mark = "●" if rule.enabled else "○"
            item = QListWidgetItem(f"{mark}  {rule.id}  ·  {event_label(rule.event.type.value)}")
            item.setData(Qt.ItemDataRole.UserRole, rule.id)
            self.rule_list.addItem(item)
            if rule.id == self._selected_id:
                selected_row = index
        self.rule_list.blockSignals(False)
        if self._logic.rules:
            self.rule_list.setCurrentRow(selected_row)

    def _rebuild_variable_list(self) -> None:
        current = self.var_list.currentItem()
        current_name = current.data(Qt.ItemDataRole.UserRole) if current else None
        self.var_list.blockSignals(True)
        self.var_list.clear()
        selected_row = 0
        for index, item in enumerate(self._logic.variables):
            row = QListWidgetItem(f"{item.name}  =  {item.value!r}  ({item.type})")
            row.setData(Qt.ItemDataRole.UserRole, item.name)
            self.var_list.addItem(row)
            if item.name == current_name:
                selected_row = index
        self.var_list.blockSignals(False)
        if self._logic.variables:
            self.var_list.setCurrentRow(selected_row)

    def _fill_target_combo(self, combo: QComboBox, selected: str, *, optional: bool = False) -> None:
        combo.blockSignals(True)
        combo.clear()
        if optional:
            combo.addItem(t("logic.any"), "")
        for node_id in self._targets():
            combo.addItem(node_id, node_id)
        index = combo.findData(selected)
        combo.setCurrentIndex(index if index >= 0 else 0)
        combo.blockSignals(False)

    def _fill_variable_combo(self, combo: QComboBox, selected: str) -> None:
        combo.blockSignals(True)
        combo.clear()
        for name in self._variable_names():
            combo.addItem(name, name)
        if selected:
            index = combo.findData(selected)
            if index >= 0:
                combo.setCurrentIndex(index)
            else:
                combo.setEditText(selected)
        combo.blockSignals(False)

    def _fill_editor(self) -> None:
        rule = self._selected_rule()
        enabled = rule is not None
        self.graph_view.setEnabled(enabled)
        for widget in (self.id_edit, self.enabled_box, self.event_box, self.mode_box):
            widget.setEnabled(enabled)
        if rule is None:
            self.id_edit.clear()
            self.graph_view.set_graph(rule_to_graph(Rule(id="empty")))
            return
        self.id_edit.setText(rule.id)
        self.enabled_box.setChecked(rule.enabled)
        event_index = self.event_box.findData(rule.event.type.value)
        self.event_box.setCurrentIndex(event_index if event_index >= 0 else 0)
        self._fill_target_combo(self.event_target, rule.event.target, optional=True)
        self._fill_variable_combo(self.event_variable, rule.event.variable)
        self.event_timer.setText(rule.event.timer)
        mode_index = self.mode_box.findData(rule.conditions.mode)
        self.mode_box.setCurrentIndex(mode_index if mode_index >= 0 else 0)
        self.graph_view.set_graph(rule_to_graph(rule))
        self.graph_view.select_node("event")
        self._on_graph_node_selected("event")

    def _on_graph_node_selected(self, node_id: str) -> None:
        item = self.graph_view._nodes.get(node_id)
        if item is None:
            return
        node = item.node
        self._inspector_kind = node.kind
        if node.kind == KIND_CONDITION:
            rule = self._selected_rule()
            self._inspector_index = 0
            if rule and node.condition in rule.conditions.items:
                self._inspector_index = rule.conditions.items.index(node.condition)
            self._fill_condition_form()
        elif node.kind == KIND_ACTION:
            rule = self._selected_rule()
            self._inspector_index = 0
            if rule and node.action in rule.actions:
                self._inspector_index = rule.actions.index(node.action)
            self._fill_action_form()
        else:
            self._fill_event_enabled(True)
            self._fill_condition_enabled(False)
            self._fill_action_enabled(False)

    def _fill_event_enabled(self, enabled: bool) -> None:
        for widget in (self.event_box, self.event_target, self.event_variable, self.event_timer):
            widget.setEnabled(enabled)

    def _fill_condition_enabled(self, enabled: bool) -> None:
        for widget in (self.cond_type, self.cond_name, self.cond_value, self.cond_target):
            widget.setEnabled(enabled)

    def _fill_action_enabled(self, enabled: bool) -> None:
        for widget in (
            self.action_type, self.action_target, self.action_name, self.action_value,
            self.action_text, self.action_amount, self.action_duration, self.action_timer,
        ):
            widget.setEnabled(enabled)

    def _fill_condition_form(self) -> None:
        rule = self._selected_rule()
        has = rule is not None and 0 <= self._inspector_index < len(rule.conditions.items)
        self._fill_event_enabled(False)
        self._fill_condition_enabled(has)
        self._fill_action_enabled(False)
        if not has:
            return
        condition = rule.conditions.items[self._inspector_index]
        self._updating += 1
        try:
            index = self.cond_type.findData(condition.type.value)
            self.cond_type.setCurrentIndex(index if index >= 0 else 0)
            self._fill_variable_combo(self.cond_name, condition.name)
            self.cond_value.setText("" if condition.value is None else str(condition.value))
            self._fill_target_combo(self.cond_target, condition.target)
        finally:
            self._updating -= 1

    def _fill_action_form(self) -> None:
        rule = self._selected_rule()
        has = rule is not None and 0 <= self._inspector_index < len(rule.actions)
        self._fill_event_enabled(False)
        self._fill_condition_enabled(False)
        self._fill_action_enabled(has)
        if not has:
            self.unavailable_label.setText("")
            return
        action = rule.actions[self._inspector_index]
        self._updating += 1
        try:
            index = self.action_type.findData(action.type.value)
            self.action_type.setCurrentIndex(index if index >= 0 else 0)
            self._fill_target_combo(self.action_target, action.target)
            self._fill_variable_combo(self.action_name, action.name)
            self.action_value.setText("" if action.value is None else str(action.value))
            if self.action_text.toPlainText() != action.text:
                self.action_text.setPlainText(action.text)
            self.action_amount.setValue(int(action.amount or 0))
            self.action_duration.setValue(float(action.duration or 0))
            self.action_timer.setText(action.timer or action.animation)
            if action.type in UNAVAILABLE_ACTIONS:
                self.unavailable_label.setText(_unavailable_text(action.type))
            else:
                self.unavailable_label.setText("")
        finally:
            self._updating -= 1

    def _fill_variable_form(self) -> None:
        item = self.var_list.currentItem()
        if item is None:
            return
        name = item.data(Qt.ItemDataRole.UserRole)
        for variable in self._logic.variables:
            if variable.name == name:
                self._updating += 1
                try:
                    self.var_name.setText(variable.name)
                    index = self.var_type.findData(variable.type)
                    self.var_type.setCurrentIndex(index if index >= 0 else 0)
                    self.var_value.setText(str(variable.value))
                finally:
                    self._updating -= 1
                return

    def _show_validation(self) -> None:
        issues = InteractionValidator(set(self._targets()), set(self._variable_names())).validate(self._logic)
        graph_issues = []
        if self._selected_rule() is not None:
            graph_issues = self.graph_view.connection_issues()
        if graph_issues:
            self.graph_issues.setText(t("logic.connections", issues="; ".join(graph_issues)))
            self.graph_issues.setStyleSheet("color: #F59E0B;")
        else:
            self.graph_issues.setText(t("logic.valid_chain"))
            self.graph_issues.setStyleSheet("color: #22C55E;")
        if not issues:
            self.validation_label.setText(t("logic.validation_ok"))
            self.validation_label.setStyleSheet("color: #22C55E;")
            return
        self.validation_label.setText("\n".join(self._issue_text(issue) for issue in issues))
        if any(issue.level == "error" for issue in issues):
            self.validation_label.setStyleSheet("color: #EF4444;")
        else:
            self.validation_label.setStyleSheet("color: #F59E0B;")

    def _issue_text(self, issue) -> str:
        message = issue.message
        for kind, key in UNAVAILABLE_KEYS.items():
            if kind.value in message and "unavailable" in message:
                prefix = f"{issue.rule_id}: " if issue.rule_id else ""
                return f"{issue.level}: {prefix}{kind.value} · {t('logic.unavailable')}. {t(key)}"
        prefix = f"{issue.rule_id}: " if issue.rule_id else ""
        return f"{issue.level}: {prefix}{message}"

    def _on_search(self, text: str) -> None:
        self.graph_view.apply_search(text)

    def _on_rule_selected(self) -> None:
        item = self.rule_list.currentItem()
        if item is None:
            return
        self._selected_id = item.data(Qt.ItemDataRole.UserRole)
        if self._updating:
            return
        self._updating += 1
        try:
            self._fill_editor()
            self._show_validation()
        finally:
            self._updating -= 1

    def _sync_graph(self, *, reload: bool = False) -> None:
        rule = self._selected_rule()
        if rule is None or self._updating:
            return
        graph_to_rule(rule, self.graph_view.current_graph())
        self._commit()
        if reload:
            selected = self.graph_view.selected_node_id()
            self._updating += 1
            try:
                self.graph_view.set_graph(rule_to_graph(rule))
                if selected:
                    canonical = selected
                    if selected.startswith("condition_"):
                        canonical = selected
                    self.graph_view.select_node(canonical if canonical in self.graph_view._nodes else "event")
            finally:
                self._updating -= 1

    def _on_graph_changed(self) -> None:
        self._sync_graph(reload=True)

    def _on_graph_moved(self, _node_id: str) -> None:
        self._sync_graph(reload=False)

    def _chain_end_id(self) -> str | None:
        graph = self.graph_view.current_graph()
        if not graph.nodes:
            return None
        incoming = {edge.target for edge in graph.edges}
        outgoing = {edge.source for edge in graph.edges}
        ends = [node.id for node in graph.nodes if node.id in outgoing or node.id not in incoming]
        actions = [node.id for node in graph.nodes if node.kind == KIND_ACTION]
        if actions:
            return actions[-1]
        conditions = [node.id for node in graph.nodes if node.kind == KIND_CONDITION]
        if conditions:
            return conditions[-1]
        return KIND_EVENT if any(node.kind == KIND_EVENT for node in graph.nodes) else (ends[-1] if ends else None)

    def _unique_rule_id(self, base: str = "rule") -> str:
        existing = {rule.id for rule in self._logic.rules}
        if base not in existing:
            return base
        suffix = 2
        while f"{base}_{suffix}" in existing:
            suffix += 1
        return f"{base}_{suffix}"

    def _add_rule(self) -> None:
        target = self._targets()[0] if self._targets() else ""
        rule = Rule(
            id=self._unique_rule_id("rule"),
            event=EventSpec(type=EventType.ON_TARGET_DETECTED, target=target),
            actions=[Action(type=ActionType.SHOW_TEXT, text="New rule")],
        )
        self._logic.rules.append(rule)
        self._selected_id = rule.id
        self._commit()
        self.refresh()
        self.status_message.emit(t("logic.added_rule", id=rule.id))

    def _delete_rule(self) -> None:
        rule = self._selected_rule()
        if rule is None:
            return
        self._logic.rules = [item for item in self._logic.rules if item.id != rule.id]
        self._selected_id = self._logic.rules[0].id if self._logic.rules else None
        self._commit()
        self.refresh()

    def _apply_id(self) -> None:
        if self._updating:
            return
        rule = self._selected_rule()
        if rule is None:
            return
        new_id = self.id_edit.text().strip()
        if not new_id or new_id == rule.id:
            return
        if any(item.id == new_id for item in self._logic.rules):
            QMessageBox.warning(self, t("logic.dialog"), t("logic.rule_exists", id=new_id))
            self.id_edit.setText(rule.id)
            return
        rule.id = new_id
        self._selected_id = new_id
        self._commit()
        self._rebuild_rule_list()

    def _apply_enabled(self, checked: bool) -> None:
        if self._updating:
            return
        rule = self._selected_rule()
        if rule is None:
            return
        rule.enabled = bool(checked)
        self._commit()
        self._rebuild_rule_list()

    def _apply_event(self) -> None:
        if self._updating:
            return
        rule = self._selected_rule()
        if rule is None:
            return
        rule.event = EventSpec(
            type=EventType(self.event_box.currentData()),
            target=str(self.event_target.currentData() or ""),
            variable=self.event_variable.currentText().strip(),
            timer=self.event_timer.text().strip(),
        )
        event_item = self.graph_view._nodes.get("event")
        if event_item is not None:
            event_item.node.event = rule.event
            event_item.node.title = rule.event.type.value
            event_item.refresh_labels()
        self._commit()
        self._rebuild_rule_list()

    def _apply_mode(self) -> None:
        if self._updating:
            return
        rule = self._selected_rule()
        if rule is None:
            return
        rule.conditions.mode = str(self.mode_box.currentData() or "all")
        self._commit()

    def _add_condition(self) -> None:
        rule = self._selected_rule()
        if rule is None:
            return
        name = self._variable_names()[0] if self._variable_names() else "score"
        condition = Condition(type=ConditionType.VARIABLE_EQUALS, name=name, value=False)
        graph = self.graph_view.current_graph()
        index = sum(1 for node in graph.nodes if node.kind == KIND_CONDITION)
        node_id = condition_node_id(index)
        while any(item.id == node_id for item in graph.nodes):
            index += 1
            node_id = condition_node_id(index)
        node = GraphNode(
            id=node_id,
            kind=KIND_CONDITION,
            title=condition.type.value,
            x=260.0,
            y=index * 96.0,
            condition=condition,
        )
        self.graph_view.add_node(node, connect_from=self._chain_end_id())
        self.status_message.emit(t("logic.added_condition"))

    def _add_action(self) -> None:
        rule = self._selected_rule()
        if rule is None:
            return
        target = self._targets()[0] if self._targets() else ""
        action = Action(type=ActionType.SHOW_TEXT, text="Text", target=target)
        graph = self.graph_view.current_graph()
        index = sum(1 for node in graph.nodes if node.kind == KIND_ACTION)
        node_id = action_node_id(index)
        while any(item.id == node_id for item in graph.nodes):
            index += 1
            node_id = action_node_id(index)
        node = GraphNode(
            id=node_id,
            kind=KIND_ACTION,
            title=action.type.value,
            x=520.0 + (index % 3) * 240.0,
            y=(index // 3) * 96.0,
            action=action,
        )
        self.graph_view.add_node(node, connect_from=self._chain_end_id())
        self.status_message.emit(t("logic.added_action"))

    def _delete_graph_selection(self) -> None:
        if self.graph_view.delete_selected():
            self.status_message.emit(t("logic.removed"))

    def _apply_condition(self) -> None:
        if self._updating:
            return
        rule = self._selected_rule()
        if rule is None or self._inspector_kind != KIND_CONDITION:
            return
        if not (0 <= self._inspector_index < len(rule.conditions.items)):
            return
        updated = Condition(
            type=ConditionType(self.cond_type.currentData()),
            name=self.cond_name.currentText().strip(),
            value=parse_scalar(self.cond_value.text()),
            target=str(self.cond_target.currentData() or ""),
        )
        rule.conditions.items[self._inspector_index] = updated
        for item in self.graph_view._nodes.values():
            if item.node.kind == KIND_CONDITION and item.node.condition is not None:
                if rule.conditions.items[self._inspector_index] is updated:
                    pass
            if item.node.kind == KIND_CONDITION and self.graph_view.selected_node_id() == item.node.id:
                item.node.condition = updated
                item.node.title = updated.type.value
                item.refresh_labels()
        self._commit()

    def _apply_action(self) -> None:
        if self._updating:
            return
        rule = self._selected_rule()
        if rule is None or self._inspector_kind != KIND_ACTION:
            return
        if not (0 <= self._inspector_index < len(rule.actions)):
            return
        kind = ActionType(self.action_type.currentData())
        updated = Action(
            type=kind,
            target=str(self.action_target.currentData() or ""),
            name=self.action_name.currentText().strip(),
            value=parse_scalar(self.action_value.text()),
            text=self.action_text.toPlainText(),
            amount=self.action_amount.value(),
            duration=float(self.action_duration.value()),
            timer=self.action_timer.text().strip(),
            animation=self.action_timer.text().strip() if kind == ActionType.PLAY_ANIMATION else "",
        )
        rule.actions[self._inspector_index] = updated
        selected = self.graph_view.selected_node_id()
        if selected and selected in self.graph_view._nodes:
            item = self.graph_view._nodes[selected]
            item.node.action = updated
            item.node.title = updated.type.value
            item.refresh_labels()
        if kind in UNAVAILABLE_ACTIONS:
            self.unavailable_label.setText(_unavailable_text(kind))
        else:
            self.unavailable_label.setText("")
        self._commit()

    def _add_variable(self) -> None:
        existing = {item.name for item in self._logic.variables}
        name = "flag"
        suffix = 1
        while name in existing:
            suffix += 1
            name = f"flag_{suffix}"
        self._logic.variables.append(VariableDef(name=name, type="bool", value=False))
        self._commit()
        self._rebuild_variable_list()
        self.var_list.setCurrentRow(len(self._logic.variables) - 1)

    def _delete_variable(self) -> None:
        item = self.var_list.currentItem()
        if item is None:
            return
        name = item.data(Qt.ItemDataRole.UserRole)
        self._logic.variables = [entry for entry in self._logic.variables if entry.name != name]
        self._commit()
        self._rebuild_variable_list()

    def _apply_variable(self) -> None:
        if self._updating:
            return
        item = self.var_list.currentItem()
        if item is None:
            return
        old_name = item.data(Qt.ItemDataRole.UserRole)
        new_name = self.var_name.text().strip()
        if not new_name:
            return
        value = parse_scalar(self.var_value.text())
        type_name = str(self.var_type.currentData() or infer_type(value))
        for index, entry in enumerate(self._logic.variables):
            if entry.name == old_name:
                self._logic.variables[index] = VariableDef(name=new_name, type=type_name, value=value)
                break
        self._commit()
        self._rebuild_variable_list()
