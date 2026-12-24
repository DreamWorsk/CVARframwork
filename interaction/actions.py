"""Whitelist action executor. Missing subsystems stay unavailable."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from interaction.schema import (
    UNAVAILABLE_ACTIONS,
    UNAVAILABLE_REASONS,
    Action,
    ActionType,
)
from interaction.variables import VariableError, VariableStore


@dataclass
class TimerState:
    id: str
    duration: float
    remaining: float
    running: bool = False


@dataclass
class ActionResult:
    action_type: str
    status: str
    message: str = ""

    @property
    def ok(self) -> bool:
        return self.status == "ok"


@dataclass
class WorldState:
    variables: VariableStore
    known_targets: set[str] = field(default_factory=set)
    detected: set[str] = field(default_factory=set)
    visible: dict[str, bool] = field(default_factory=dict)
    overlay_text: str = ""
    score: int = 0
    completed_tasks: set[str] = field(default_factory=set)
    timers: dict[str, TimerState] = field(default_factory=dict)
    scene: Any = None
    game: Any = None

    def is_visible(self, target: str) -> bool:
        return bool(self.visible.get(target, True))

    def snapshot(self) -> dict[str, Any]:
        hidden = sorted(target for target, shown in self.visible.items() if not shown)
        transforms = {}
        if self.scene is not None:
            hidden = sorted(
                object_id for object_id, item in self.scene.objects.items() if not item.visible
            )
            transforms = {
                object_id: dict(item.transform) for object_id, item in self.scene.objects.items()
            }
        return {
            "hidden": hidden,
            "text": self.overlay_text,
            "score": int(self.score),
            "completed_tasks": sorted(self.completed_tasks),
            "variables": self.variables.as_dict(),
            "transforms": transforms,
            "game": self.game.snapshot() if self.game is not None else {},
        }


class ActionExecutor:
    def __init__(self, world: WorldState) -> None:
        self.world = world

    def execute(self, actions: list[Action]) -> list[ActionResult]:
        return [self.execute_one(action) for action in actions]

    def execute_one(self, action: Action) -> ActionResult:
        kind = action.type
        if kind == ActionType.UNKNOWN:
            raw = action.raw_type or "unknown"
            return ActionResult(raw, "error", f"Unknown action: {raw}")
        if kind in UNAVAILABLE_ACTIONS:
            return ActionResult(
                kind.value,
                "unavailable",
                UNAVAILABLE_REASONS.get(kind, "Unavailable in Phase 5."),
            )
        try:
            return self._dispatch(action)
        except (VariableError, ValueError, KeyError, TypeError) as error:
            return ActionResult(kind.value, "error", str(error))

    def _dispatch(self, action: Action) -> ActionResult:
        kind = action.type
        if kind == ActionType.SHOW_OBJECT:
            return self._set_visible(action.target, True)
        if kind == ActionType.HIDE_OBJECT:
            return self._set_visible(action.target, False)
        if kind == ActionType.SHOW_TEXT:
            text = str(action.text or "")
            self.world.overlay_text = text
            return ActionResult(kind.value, "ok", text)
        if kind == ActionType.SET_VARIABLE:
            changed = self.world.variables.set(action.name, action.value)
            return ActionResult(kind.value, "ok", "changed" if changed else "unchanged")
        if kind == ActionType.ADD_SCORE:
            amount = int(action.amount)
            self.world.variables.ensure_int("score", 0)
            current = int(self.world.variables.get("score"))
            self.world.variables.set("score", current + amount)
            self.world.score = int(self.world.variables.get("score"))
            if self.world.game is not None:
                self.world.game.score = self.world.score
            return ActionResult(kind.value, "ok", str(self.world.score))
        if kind == ActionType.START_TIMER:
            timer_id = str(action.timer or action.name or "").strip()
            if not timer_id:
                raise ValueError("start_timer requires timer id")
            duration = float(action.duration)
            if duration <= 0:
                raise ValueError("start_timer duration must be > 0")
            self.world.timers[timer_id] = TimerState(
                id=timer_id,
                duration=duration,
                remaining=duration,
                running=True,
            )
            return ActionResult(kind.value, "ok", timer_id)
        if kind == ActionType.STOP_TIMER:
            timer_id = str(action.timer or action.name or "").strip()
            timer = self.world.timers.get(timer_id)
            if timer is None:
                raise ValueError(f"Unknown timer: {timer_id}")
            timer.running = False
            return ActionResult(kind.value, "ok", timer_id)
        if kind == ActionType.MOVE_OBJECT:
            return self._move(action)
        if kind == ActionType.ROTATE_OBJECT:
            return self._rotate(action)
        if kind == ActionType.COMPLETE_TASK:
            target = str(action.target or "").strip()
            if not target:
                raise ValueError("complete_task requires target")
            if self.world.known_targets and target not in self.world.known_targets:
                raise ValueError(f"Unknown object: {target}")
            self.world.completed_tasks.add(target)
            if self.world.game is not None:
                self.world.game.complete_target(target)
            return ActionResult(kind.value, "ok", target)
        if kind == ActionType.ADD_HEALTH:
            self._require_game()
            self.world.game.add_health(int(action.amount or action.value or 0))
            return ActionResult(kind.value, "ok", str(self.world.game.health))
        if kind == ActionType.DAMAGE:
            self._require_game()
            self.world.game.damage(int(action.amount or action.value or 0))
            return ActionResult(kind.value, "ok", str(self.world.game.health))
        if kind == ActionType.ADD_ITEM:
            self._require_game()
            item_id = str(action.name or action.target or "").strip()
            changed = self.world.game.add_item(item_id)
            return ActionResult(kind.value, "ok", item_id if changed else f"{item_id} already held")
        if kind == ActionType.REMOVE_ITEM:
            self._require_game()
            item_id = str(action.name or action.target or "").strip()
            if not self.world.game.remove_item(item_id):
                raise ValueError(f"Item not in inventory: {item_id}")
            return ActionResult(kind.value, "ok", item_id)
        if kind == ActionType.COLLECT:
            self._require_game()
            collectible_id = str(action.name or "").strip()
            target = str(action.target or "").strip()
            if collectible_id:
                self.world.game.collect_id(collectible_id)
                return ActionResult(kind.value, "ok", collectible_id)
            gained = self.world.game.collect_target(target)
            if not gained:
                raise ValueError(f"Nothing to collect for {target or collectible_id}")
            return ActionResult(kind.value, "ok", ",".join(gained))
        if kind == ActionType.SAVE_CHECKPOINT:
            self._require_game()
            self.world.game.save_checkpoint()
            return ActionResult(kind.value, "ok", "saved")
        if kind == ActionType.RESTORE_CHECKPOINT:
            self._require_game()
            self.world.game.restore_checkpoint()
            self.world.score = int(self.world.game.score)
            if self.world.variables.has("score"):
                self.world.variables.set("score", self.world.score)
            return ActionResult(kind.value, "ok", "restored")
        if kind == ActionType.SET_GAME_STATE:
            self._require_game()
            status = str(action.value or action.name or action.text or "").strip()
            self.world.game.set_status(status)
            return ActionResult(kind.value, "ok", self.world.game.status)
        return ActionResult(kind.value, "error", f"Unknown action: {kind.value}")

    def _require_game(self) -> None:
        if self.world.game is None:
            raise ValueError("Game Systems are not attached")

    def _set_visible(self, target: str, visible: bool) -> ActionResult:
        target = str(target or "").strip()
        if not target:
            raise ValueError("Object target is required")
        if self.world.known_targets and target not in self.world.known_targets:
            raise ValueError(f"Unknown object: {target}")
        self.world.visible[target] = visible
        if self.world.scene is not None:
            self.world.scene.set_visible(target, visible)
        status = "shown" if visible else "hidden"
        return ActionResult("show_object" if visible else "hide_object", "ok", f"{target} {status}")

    def _vec3(self, action: Action, key: str) -> list[float]:
        raw = action.extras.get(key)
        if raw is None and isinstance(action.value, (list, tuple)) and len(action.value) == 3:
            raw = action.value
        if not isinstance(raw, (list, tuple)) or len(raw) != 3:
            raise ValueError(f"{action.type.value} requires {key} [x, y, z]")
        return [float(raw[0]), float(raw[1]), float(raw[2])]

    def _move(self, action: Action) -> ActionResult:
        target = str(action.target or "").strip()
        if self.world.scene is None:
            raise ValueError("move_object requires Runtime Scene State")
        self.world.scene.set_position(target, self._vec3(action, "position"))
        return ActionResult(action.type.value, "ok", target)

    def _rotate(self, action: Action) -> ActionResult:
        target = str(action.target or "").strip()
        if self.world.scene is None:
            raise ValueError("rotate_object requires Runtime Scene State")
        self.world.scene.set_rotation(target, self._vec3(action, "rotation"))
        return ActionResult(action.type.value, "ok", target)
