"""Runtime game state. YAML definition is the saved source of truth."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any


PLAYING = "playing"
WON = "won"
LOST = "lost"


@dataclass
class ObjectiveDef:
    id: str
    title: str
    target: str = ""

    def to_dict(self) -> dict[str, Any]:
        payload = {"id": self.id, "title": self.title}
        if self.target:
            payload["target"] = self.target
        return payload


@dataclass
class CollectibleDef:
    id: str
    title: str
    target: str

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "title": self.title, "target": self.target}


@dataclass
class GameDefinition:
    version: int = 1
    health: int = 3
    countdown: float = 0.0
    objectives: list[ObjectiveDef] = field(default_factory=list)
    collectibles: list[CollectibleDef] = field(default_factory=list)

    def is_empty(self) -> bool:
        return not self.objectives and not self.collectibles and self.countdown <= 0 and self.health == 3

    def to_dict(self) -> dict[str, Any]:
        if self.is_empty():
            return {}
        return {
            "version": int(self.version or 1),
            "health": int(self.health),
            "countdown": float(self.countdown or 0),
            "objectives": [item.to_dict() for item in self.objectives],
            "collectibles": [item.to_dict() for item in self.collectibles],
        }


@dataclass
class Checkpoint:
    health: int
    score: int
    inventory: list[str]
    completed: list[str]
    collected: list[str]
    remaining: float
    status: str


class GameSession:
    def __init__(self, definition: GameDefinition | None = None) -> None:
        self.definition = definition or GameDefinition()
        self.reset()

    def reset(self) -> None:
        self.health = int(self.definition.health)
        self.score = 0
        self.status = PLAYING
        self.inventory: list[str] = []
        self.completed: set[str] = set()
        self.collected: set[str] = set()
        self.remaining = float(self.definition.countdown or 0)
        self.countdown_running = self.remaining > 0
        self.checkpoint: Checkpoint | None = None
        self.last_message = ""

    def snapshot(self) -> dict[str, Any]:
        return {
            "active": not self.definition.is_empty(),
            "status": self.status,
            "health": int(self.health),
            "score": int(self.score),
            "inventory": list(self.inventory),
            "objectives": [
                {
                    "id": item.id,
                    "title": item.title,
                    "done": item.id in self.completed,
                }
                for item in self.definition.objectives
            ],
            "collected": sorted(self.collected),
            "remaining": round(float(self.remaining), 2),
            "has_checkpoint": self.checkpoint is not None,
        }

    def add_score(self, amount: int) -> None:
        self.score += int(amount)

    def set_health(self, value: int) -> None:
        self.health = max(0, int(value))
        self._evaluate_end()

    def add_health(self, amount: int) -> None:
        self.set_health(self.health + int(amount))

    def damage(self, amount: int) -> None:
        self.set_health(self.health - abs(int(amount)))

    def add_item(self, item_id: str) -> bool:
        item_id = str(item_id or "").strip()
        if not item_id:
            raise ValueError("item id is required")
        if item_id in self.inventory:
            return False
        self.inventory.append(item_id)
        return True

    def remove_item(self, item_id: str) -> bool:
        item_id = str(item_id or "").strip()
        if item_id not in self.inventory:
            return False
        self.inventory.remove(item_id)
        return True

    def has_item(self, item_id: str) -> bool:
        return str(item_id or "") in self.inventory

    def complete_objective(self, objective_id: str) -> bool:
        objective_id = str(objective_id or "").strip()
        known = {item.id for item in self.definition.objectives}
        if known and objective_id not in known:
            raise ValueError(f"Unknown objective: {objective_id}")
        if objective_id in self.completed:
            return False
        self.completed.add(objective_id)
        self._evaluate_end()
        return True

    def complete_target(self, target: str) -> list[str]:
        done: list[str] = []
        for item in self.definition.objectives:
            if item.target == target and item.id not in self.completed:
                self.completed.add(item.id)
                done.append(item.id)
        if done:
            self._evaluate_end()
        return done

    def collect_target(self, target: str) -> list[str]:
        gained: list[str] = []
        for item in self.definition.collectibles:
            if item.target != target or item.id in self.collected:
                continue
            self.collected.add(item.id)
            self.add_item(item.id)
            gained.append(item.id)
            self.complete_target(target)
        return gained

    def collect_id(self, collectible_id: str) -> bool:
        for item in self.definition.collectibles:
            if item.id == collectible_id:
                if item.id in self.collected:
                    return False
                self.collected.add(item.id)
                self.add_item(item.id)
                if item.target:
                    self.complete_target(item.target)
                self._evaluate_end()
                return True
        raise ValueError(f"Unknown collectible: {collectible_id}")

    def save_checkpoint(self) -> None:
        self.checkpoint = Checkpoint(
            health=self.health,
            score=self.score,
            inventory=list(self.inventory),
            completed=sorted(self.completed),
            collected=sorted(self.collected),
            remaining=self.remaining,
            status=self.status,
        )

    def restore_checkpoint(self) -> None:
        if self.checkpoint is None:
            raise ValueError("No checkpoint saved")
        point = self.checkpoint
        self.health = point.health
        self.score = point.score
        self.inventory = list(point.inventory)
        self.completed = set(point.completed)
        self.collected = set(point.collected)
        self.remaining = point.remaining
        self.status = point.status
        self.countdown_running = self.status == PLAYING and self.remaining > 0

    def set_status(self, status: str) -> None:
        status = str(status or "").strip().lower()
        if status not in {PLAYING, WON, LOST}:
            raise ValueError(f"Unknown game state: {status}")
        self.status = status
        if status != PLAYING:
            self.countdown_running = False

    def tick(self, dt: float) -> str | None:
        if self.status != PLAYING or not self.countdown_running:
            return None
        self.remaining = max(0.0, self.remaining - float(dt))
        if self.remaining <= 0:
            self.countdown_running = False
            self.status = LOST
            self.last_message = "Time is up"
            return LOST
        return None

    def _evaluate_end(self) -> str | None:
        if self.status != PLAYING:
            return None
        if self.health <= 0:
            self.status = LOST
            self.countdown_running = False
            self.last_message = "Health depleted"
            return LOST
        objectives = self.definition.objectives
        if objectives and all(item.id in self.completed for item in objectives):
            self.status = WON
            self.countdown_running = False
            self.last_message = "All objectives complete"
            return WON
        collectibles = self.definition.collectibles
        if not objectives and collectibles and all(item.id in self.collected for item in collectibles):
            self.status = WON
            self.countdown_running = False
            self.last_message = "All collectibles found"
            return WON
        return None
