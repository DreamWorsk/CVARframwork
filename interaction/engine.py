"""InteractionEngine: start / process_event / update / stop. No UI."""

from __future__ import annotations

from typing import Any

from interaction.actions import ActionExecutor, ActionResult, WorldState
from interaction.conditions import ConditionEvaluator
from interaction.schema import EventType, InteractionDocument, InteractionEvent, Rule
from interaction.serializer import document_from_route, load_document
from interaction.validator import InteractionValidator, ValidationIssue
from interaction.variables import VariableStore

MAX_CASCADE = 16


class InteractionEngine:
    """Executes authored rules. Safe: whitelist only, no eval/exec."""

    def __init__(
        self,
        document: InteractionDocument | None = None,
        *,
        known_targets: set[str] | None = None,
    ) -> None:
        self.document = document or InteractionDocument()
        self.known_targets = set(known_targets or [])
        self.variables = VariableStore(self.document.variables)
        self.world = WorldState(
            variables=self.variables,
            known_targets=set(self.known_targets),
        )
        if self.variables.has("score"):
            try:
                self.world.score = int(self.variables.get("score"))
            except (TypeError, ValueError):
                self.world.score = 0
        self.conditions = ConditionEvaluator(self.variables)
        self.actions = ActionExecutor(self.world)
        self._running = False
        self._processed_uids: set[str] = set()
        self._emitted_tasks: set[str] = set()
        self._cascade = 0
        self.last_results: list[ActionResult] = []
        self.variables.subscribe(self._on_variable_changed)

    @classmethod
    def from_route(cls, route: dict[str, Any]) -> InteractionEngine:
        targets = {str(point["id"]) for point in route.get("points") or []}
        return cls(document_from_route(route), known_targets=targets)

    @classmethod
    def from_mapping(cls, data: dict[str, Any], *, known_targets: set[str] | None = None) -> InteractionEngine:
        return cls(load_document(data), known_targets=known_targets)

    @property
    def running(self) -> bool:
        return self._running

    def rules(self) -> list[Rule]:
        return list(self.document.rules)

    def validate(self) -> list[ValidationIssue]:
        return InteractionValidator(self.known_targets, set(self.variables.names())).validate(self.document)

    def bind_scene(self, scene) -> None:
        self.world.scene = scene

    def bind_game(self, game) -> None:
        self.world.game = game

    def start(self) -> list[ActionResult]:
        if self._running:
            return []
        if self.world.scene is not None:
            self.world.scene.reset()
        if self.world.game is not None:
            self.world.game.reset()
        self.variables.reset(self.document.variables)
        if self.variables.has("score"):
            try:
                self.world.score = int(self.variables.get("score"))
            except (TypeError, ValueError):
                self.world.score = 0
        else:
            self.world.score = 0
        self._running = True
        self._processed_uids.clear()
        self._emitted_tasks: set[str] = set()
        self._emitted_game: set[str] = set()
        self.world.detected = set()
        self.world.overlay_text = ""
        self.world.completed_tasks = set()
        self.world.visible = {target: True for target in self.known_targets}
        if self.world.scene is not None:
            for object_id in self.world.scene.objects:
                self.world.scene.set_visible(object_id, True)
        self.world.timers = {}
        self.last_results = []
        return self.process_event(InteractionEvent(type=EventType.ON_SCENE_START))

    def stop(self) -> None:
        self._running = False
        self._processed_uids.clear()
        self._cascade = 0
        self._emitted_tasks = set()
        self._emitted_game = set()

    def process_event(self, event: InteractionEvent) -> list[ActionResult]:
        if not self._running:
            return []
        if event.uid in self._processed_uids:
            return []
        if self._cascade >= MAX_CASCADE:
            return [ActionResult("engine", "error", "Event cascade limit reached")]
        self._processed_uids.add(event.uid)
        self._cascade += 1
        results: list[ActionResult] = []
        try:
            for rule in self.document.rules:
                if not rule.enabled:
                    continue
                if not event.matches(rule.event):
                    continue
                if not self.conditions.evaluate(
                    rule.conditions,
                    detected=self.world.detected,
                    visible=self.world.visible,
                    completed_tasks=self.world.completed_tasks,
                    game=self.world.game,
                ):
                    continue
                fired = self.actions.execute(rule.actions)
                results.extend(fired)
                for item in fired:
                    if item.status != "ok" or item.action_type != "complete_task":
                        continue
                    target = item.message
                    if not target or target in self._emitted_tasks:
                        continue
                    self._emitted_tasks.add(target)
                    results.extend(
                        self.process_event(
                            InteractionEvent(type=EventType.ON_TASK_COMPLETED, target=target)
                        )
                    )
        finally:
            self._cascade -= 1
        results.extend(self._emit_game_outcome())
        self.last_results.extend(results)
        return results

    def notify_detected(self, targets: set[str]) -> list[ActionResult]:
        if not self._running or self.world.game is None:
            return []
        results: list[ActionResult] = []
        for target in sorted(targets):
            gained = self.world.game.collect_target(target)
            for item_id in gained:
                results.extend(
                    self.process_event(InteractionEvent(type=EventType.ON_ITEM_COLLECTED, target=item_id))
                )
            self.world.game.complete_target(target)
        results.extend(self._emit_game_outcome())
        return results

    def _emit_game_outcome(self) -> list[ActionResult]:
        game = self.world.game
        if game is None or not self._running:
            return []
        status = game.status
        emitted = getattr(self, "_emitted_game", set())
        if status in emitted or status == "playing":
            self._emitted_game = emitted
            return []
        emitted.add(status)
        self._emitted_game = emitted
        event_type = EventType.ON_GAME_WON if status == "won" else EventType.ON_GAME_LOST
        if game.last_message:
            self.world.overlay_text = game.last_message
        return self.process_event(InteractionEvent(type=event_type))

    def update(self, dt: float, detected: set[str] | None = None) -> list[ActionResult]:
        if not self._running:
            return []
        if detected is not None:
            self.world.detected = set(detected)
        results: list[ActionResult] = []
        expired: list[str] = []
        for timer in self.world.timers.values():
            if not timer.running:
                continue
            timer.remaining -= float(dt)
            if timer.remaining <= 0:
                timer.running = False
                timer.remaining = 0.0
                expired.append(timer.id)
        for timer_id in expired:
            results.extend(
                self.process_event(InteractionEvent(type=EventType.ON_TIMER, timer=timer_id))
            )
        if self.world.game is not None:
            lost = self.world.game.tick(dt)
            if lost:
                results.extend(self._emit_game_outcome())
        return results

    def view(self) -> dict[str, Any]:
        return self.world.snapshot()

    def _on_variable_changed(self, name: str, _previous: Any, _current: Any) -> None:
        if name == "score":
            try:
                self.world.score = int(self.variables.get("score"))
            except (TypeError, ValueError):
                pass
            if self.world.game is not None:
                self.world.game.score = self.world.score
        if not self._running:
            return
        self.process_event(InteractionEvent(type=EventType.ON_VARIABLE_CHANGED, variable=name))
