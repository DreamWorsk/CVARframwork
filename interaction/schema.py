"""Typed EVENT → CONDITION → ACTION data. No Python in user logic."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from uuid import uuid4


class EventType(str, Enum):
    ON_SCENE_START = "on_scene_start"
    ON_TARGET_DETECTED = "on_target_detected"
    ON_TARGET_LOST = "on_target_lost"
    ON_OBJECT_CLICKED = "on_object_clicked"
    ON_ENTERED = "on_entered"
    ON_EXITED = "on_exited"
    ON_TIMER = "on_timer"
    ON_VARIABLE_CHANGED = "on_variable_changed"
    ON_TASK_COMPLETED = "on_task_completed"
    ON_ITEM_COLLECTED = "on_item_collected"
    ON_GAME_WON = "on_game_won"
    ON_GAME_LOST = "on_game_lost"
    UNKNOWN = "unknown"


class ConditionType(str, Enum):
    VARIABLE_EQUALS = "variable_equals"
    VARIABLE_NOT_EQUALS = "variable_not_equals"
    VARIABLE_GREATER_THAN = "variable_greater_than"
    VARIABLE_LESS_THAN = "variable_less_than"
    TARGET_DETECTED = "target_detected"
    TARGET_LOST = "target_lost"
    OBJECT_VISIBLE = "object_visible"
    TASK_COMPLETED = "task_completed"
    HAS_ITEM = "has_item"
    GAME_STATE_EQUALS = "game_state_equals"
    HEALTH_EQUALS = "health_equals"
    OBJECTIVE_COMPLETE = "objective_complete"
    UNKNOWN = "unknown"


class ActionType(str, Enum):
    SHOW_OBJECT = "show_object"
    HIDE_OBJECT = "hide_object"
    PLAY_ANIMATION = "play_animation"
    STOP_ANIMATION = "stop_animation"
    PLAY_SOUND = "play_sound"
    STOP_SOUND = "stop_sound"
    SHOW_TEXT = "show_text"
    CHANGE_MATERIAL = "change_material"
    MOVE_OBJECT = "move_object"
    ROTATE_OBJECT = "rotate_object"
    SET_VARIABLE = "set_variable"
    ADD_SCORE = "add_score"
    START_TIMER = "start_timer"
    STOP_TIMER = "stop_timer"
    COMPLETE_TASK = "complete_task"
    LOAD_SCENE = "load_scene"
    ADD_HEALTH = "add_health"
    DAMAGE = "damage"
    ADD_ITEM = "add_item"
    REMOVE_ITEM = "remove_item"
    COLLECT = "collect"
    SAVE_CHECKPOINT = "save_checkpoint"
    RESTORE_CHECKPOINT = "restore_checkpoint"
    SET_GAME_STATE = "set_game_state"
    UNKNOWN = "unknown"


# Runtime can actually emit these in Phase 5.
EVENTS_WITH_SOURCE = frozenset({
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
})

# Schema exists; no spatial / region tracker yet.
EVENTS_WITHOUT_SOURCE = frozenset({
    EventType.ON_ENTERED,
    EventType.ON_EXITED,
})

AVAILABLE_ACTIONS = frozenset({
    ActionType.SHOW_OBJECT,
    ActionType.HIDE_OBJECT,
    ActionType.SHOW_TEXT,
    ActionType.SET_VARIABLE,
    ActionType.ADD_SCORE,
    ActionType.START_TIMER,
    ActionType.STOP_TIMER,
    ActionType.COMPLETE_TASK,
    ActionType.MOVE_OBJECT,
    ActionType.ROTATE_OBJECT,
    ActionType.ADD_HEALTH,
    ActionType.DAMAGE,
    ActionType.ADD_ITEM,
    ActionType.REMOVE_ITEM,
    ActionType.COLLECT,
    ActionType.SAVE_CHECKPOINT,
    ActionType.RESTORE_CHECKPOINT,
    ActionType.SET_GAME_STATE,
})

UNAVAILABLE_ACTIONS = frozenset({
    ActionType.PLAY_ANIMATION,
    ActionType.STOP_ANIMATION,
    ActionType.PLAY_SOUND,
    ActionType.STOP_SOUND,
    ActionType.CHANGE_MATERIAL,
    ActionType.LOAD_SCENE,
})

UNAVAILABLE_REASONS = {
    ActionType.PLAY_ANIMATION: "No Animation System in Phase 5.",
    ActionType.STOP_ANIMATION: "No Animation System in Phase 5.",
    ActionType.PLAY_SOUND: "No Audio Engine in Phase 5.",
    ActionType.STOP_SOUND: "No Audio Engine in Phase 5.",
    ActionType.CHANGE_MATERIAL: "No material system in Phase 7.",
    ActionType.LOAD_SCENE: "Runtime does not swap YAML routes mid-play.",
}

SCALAR_TYPES = ("bool", "int", "float", "str")
LOGIC_VERSION = 1
MAX_RULES = 128
MAX_ITEMS = 32


def parse_event_type(value: str) -> EventType:
    try:
        return EventType(str(value).strip())
    except ValueError:
        return EventType.UNKNOWN


def parse_condition_type(value: str) -> ConditionType:
    try:
        return ConditionType(str(value).strip())
    except ValueError:
        return ConditionType.UNKNOWN


def parse_action_type(value: str) -> ActionType:
    try:
        return ActionType(str(value).strip())
    except ValueError:
        return ActionType.UNKNOWN


def is_scalar(value: Any) -> bool:
    return isinstance(value, (bool, int, float, str)) or value is None


def infer_type(value: Any) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    return "str"


def coerce_value(value: Any, type_name: str) -> Any:
    if type_name == "bool":
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            lowered = value.strip().lower()
            if lowered in {"true", "1", "yes"}:
                return True
            if lowered in {"false", "0", "no"}:
                return False
        if isinstance(value, (int, float)) and value in (0, 1):
            return bool(value)
        raise ValueError(f"Cannot coerce {value!r} to bool")
    if type_name == "int":
        if isinstance(value, bool):
            raise ValueError("Cannot coerce bool to int")
        return int(value)
    if type_name == "float":
        if isinstance(value, bool):
            raise ValueError("Cannot coerce bool to float")
        return float(value)
    return str(value if value is not None else "")


@dataclass
class EventSpec:
    type: EventType
    target: str = ""
    variable: str = ""
    timer: str = ""
    raw_type: str = ""

    def to_dict(self) -> dict[str, Any]:
        type_name = self.raw_type if self.type == EventType.UNKNOWN and self.raw_type else self.type.value
        payload: dict[str, Any] = {"type": type_name}
        if self.target:
            payload["target"] = self.target
        if self.variable:
            payload["variable"] = self.variable
        if self.timer:
            payload["timer"] = self.timer
        return payload

    @classmethod
    def from_dict(cls, data: Any) -> EventSpec:
        if not isinstance(data, dict):
            raise ValueError("Event must be a mapping")
        raw = str(data.get("type", "") or "")
        return cls(
            type=parse_event_type(raw),
            target=str(data.get("target", "") or ""),
            variable=str(data.get("variable", "") or ""),
            timer=str(data.get("timer", "") or ""),
            raw_type=raw,
        )


@dataclass
class InteractionEvent:
    type: EventType
    target: str = ""
    variable: str = ""
    timer: str = ""
    uid: str = field(default_factory=lambda: uuid4().hex)

    def matches(self, spec: EventSpec) -> bool:
        if self.type != spec.type:
            return False
        if spec.target and spec.target != self.target:
            return False
        if spec.variable and spec.variable != self.variable:
            return False
        if spec.timer and spec.timer != self.timer:
            return False
        return True


@dataclass
class Condition:
    type: ConditionType
    name: str = ""
    value: Any = None
    target: str = ""
    raw_type: str = ""

    def to_dict(self) -> dict[str, Any]:
        type_name = self.raw_type if self.type == ConditionType.UNKNOWN and self.raw_type else self.type.value
        payload: dict[str, Any] = {"type": type_name}
        if self.name:
            payload["name"] = self.name
        if self.value is not None:
            payload["value"] = self.value
        if self.target:
            payload["target"] = self.target
        return payload

    @classmethod
    def from_dict(cls, data: Any) -> Condition:
        if not isinstance(data, dict):
            raise ValueError("Condition must be a mapping")
        value = data.get("value")
        if value is not None and not is_scalar(value):
            raise ValueError("Condition value must be a scalar")
        raw = str(data.get("type", "") or "")
        return cls(
            type=parse_condition_type(raw),
            name=str(data.get("name", "") or ""),
            value=value,
            target=str(data.get("target", "") or ""),
            raw_type=raw,
        )


@dataclass
class ConditionGroup:
    mode: str = "all"
    items: list[Condition] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": "any" if self.mode == "any" else "all",
            "items": [item.to_dict() for item in self.items],
        }

    @classmethod
    def from_dict(cls, data: Any) -> ConditionGroup:
        if data is None:
            return cls()
        if isinstance(data, list):
            return cls(mode="all", items=[Condition.from_dict(item) for item in data])
        if not isinstance(data, dict):
            raise ValueError("Conditions must be a mapping or list")
        mode = str(data.get("mode", "all") or "all").lower()
        if mode not in {"all", "any"}:
            raise ValueError("Condition mode must be all or any")
        items = data.get("items") or []
        if not isinstance(items, list):
            raise ValueError("Condition items must be a list")
        return cls(mode=mode, items=[Condition.from_dict(item) for item in items])


@dataclass
class Action:
    type: ActionType
    target: str = ""
    name: str = ""
    value: Any = None
    text: str = ""
    amount: float | int = 0
    timer: str = ""
    duration: float = 0.0
    animation: str = ""
    raw_type: str = ""
    extras: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        type_name = self.raw_type if self.type == ActionType.UNKNOWN and self.raw_type else self.type.value
        payload: dict[str, Any] = {"type": type_name}
        if self.target:
            payload["target"] = self.target
        if self.name:
            payload["name"] = self.name
        if self.value is not None:
            payload["value"] = self.value
        if self.text:
            payload["text"] = self.text
        if self.amount:
            payload["amount"] = self.amount
        if self.timer:
            payload["timer"] = self.timer
        if self.duration:
            payload["duration"] = self.duration
        if self.animation:
            payload["animation"] = self.animation
        for key, value in self.extras.items():
            payload.setdefault(key, value)
        return payload

    @classmethod
    def from_dict(cls, data: Any) -> Action:
        if not isinstance(data, dict):
            raise ValueError("Action must be a mapping")
        known = {
            "type", "target", "name", "value", "text", "amount",
            "timer", "duration", "animation",
        }
        value = data.get("value")
        if value is not None and not is_scalar(value):
            raise ValueError("Action value must be a scalar")
        extras = {key: item for key, item in data.items() if key not in known}
        raw = str(data.get("type", "") or "")
        return cls(
            type=parse_action_type(raw),
            target=str(data.get("target", "") or ""),
            name=str(data.get("name", "") or ""),
            value=value,
            text=str(data.get("text", "") or ""),
            amount=data.get("amount", 0) or 0,
            timer=str(data.get("timer", "") or ""),
            duration=float(data.get("duration", 0) or 0),
            animation=str(data.get("animation", "") or ""),
            raw_type=raw,
            extras=extras,
        )


@dataclass
class Rule:
    id: str
    enabled: bool = True
    event: EventSpec = field(default_factory=lambda: EventSpec(EventType.ON_SCENE_START))
    conditions: ConditionGroup = field(default_factory=ConditionGroup)
    actions: list[Action] = field(default_factory=list)
    layout: dict[str, Any] = field(default_factory=dict)
    extras: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "id": self.id,
            "enabled": bool(self.enabled),
            "event": self.event.to_dict(),
            "conditions": self.conditions.to_dict(),
            "actions": [action.to_dict() for action in self.actions],
        }
        if self.layout:
            payload["layout"] = self.layout
        for key, value in self.extras.items():
            payload.setdefault(key, value)
        return payload

    @classmethod
    def from_dict(cls, data: Any) -> Rule:
        if not isinstance(data, dict):
            raise ValueError("Rule must be a mapping")
        rule_id = str(data.get("id", "") or "").strip()
        if not rule_id:
            raise ValueError("Rule id is required")
        actions = data.get("actions") or []
        if not isinstance(actions, list):
            raise ValueError("Rule actions must be a list")
        known = {"id", "enabled", "event", "conditions", "actions", "layout"}
        extras = {key: value for key, value in data.items() if key not in known}
        layout = data.get("layout") if isinstance(data.get("layout"), dict) else {}
        return cls(
            id=rule_id,
            enabled=bool(data.get("enabled", True)),
            event=EventSpec.from_dict(data.get("event") or {"type": EventType.ON_SCENE_START.value}),
            conditions=ConditionGroup.from_dict(data.get("conditions")),
            actions=[Action.from_dict(item) for item in actions],
            layout=dict(layout),
            extras=extras,
        )


@dataclass
class VariableDef:
    name: str
    type: str
    value: Any

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type, "value": self.value}


@dataclass
class InteractionDocument:
    version: int = LOGIC_VERSION
    variables: list[VariableDef] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not self.variables and not self.rules

    def variable_map(self) -> dict[str, Any]:
        return {item.name: item.value for item in self.variables}

    def get_rule(self, rule_id: str) -> Rule:
        for rule in self.rules:
            if rule.id == rule_id:
                return rule
        raise KeyError(rule_id)
