"""Optional YAML `game` block. Old routes without it stay valid."""

from __future__ import annotations

from typing import Any

from game.state import CollectibleDef, GameDefinition, ObjectiveDef

GAME_KEY = "game"


class GameSerializeError(ValueError):
    """Malformed game payload."""


def load_definition(data: dict[str, Any] | None) -> GameDefinition:
    payload = data or {}
    raw = payload.get(GAME_KEY, payload if "objectives" in payload or "collectibles" in payload else None)
    if not raw:
        return GameDefinition()
    if not isinstance(raw, dict):
        raise GameSerializeError("game must be a mapping")
    objectives = []
    for item in raw.get("objectives") or []:
        if not isinstance(item, dict) or not item.get("id"):
            raise GameSerializeError("objective requires id")
        objectives.append(
            ObjectiveDef(
                id=str(item["id"]),
                title=str(item.get("title") or item["id"]),
                target=str(item.get("target") or ""),
            )
        )
    collectibles = []
    for item in raw.get("collectibles") or []:
        if not isinstance(item, dict) or not item.get("id") or not item.get("target"):
            raise GameSerializeError("collectible requires id and target")
        collectibles.append(
            CollectibleDef(
                id=str(item["id"]),
                title=str(item.get("title") or item["id"]),
                target=str(item["target"]),
            )
        )
    health_raw = raw.get("health", 3)
    countdown_raw = raw.get("countdown", 0)
    health = 3 if health_raw is None else int(health_raw)
    countdown = 0.0 if countdown_raw is None else float(countdown_raw)
    if health < 0:
        raise GameSerializeError("health must be >= 0")
    if countdown < 0:
        raise GameSerializeError("countdown must be >= 0")
    return GameDefinition(
        version=int(raw.get("version", 1) or 1),
        health=health,
        countdown=countdown,
        objectives=objectives,
        collectibles=collectibles,
    )


def dump_definition(definition: GameDefinition) -> dict[str, Any]:
    payload = definition.to_dict()
    return payload


def definition_from_route(route: dict[str, Any]) -> GameDefinition:
    extras = dict(route.get("extras") or {})
    if GAME_KEY in extras:
        return load_definition({GAME_KEY: extras[GAME_KEY]})
    if GAME_KEY in route:
        return load_definition({GAME_KEY: route[GAME_KEY]})
    return GameDefinition()


def merge_into_extras(extras: dict[str, Any], definition: GameDefinition) -> dict[str, Any]:
    merged = dict(extras)
    merged.pop(GAME_KEY, None)
    dumped = dump_definition(definition)
    if dumped:
        merged[GAME_KEY] = dumped
    return merged
