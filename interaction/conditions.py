"""Deterministic condition checks. No eval."""

from __future__ import annotations

from typing import Any

from interaction.schema import Condition, ConditionGroup, ConditionType
from interaction.variables import VariableError, VariableStore


class ConditionEvaluator:
    def __init__(self, variables: VariableStore) -> None:
        self.variables = variables

    def evaluate(
        self,
        group: ConditionGroup,
        *,
        detected: set[str],
        visible: dict[str, bool],
        completed_tasks: set[str],
        game=None,
    ) -> bool:
        items = group.items
        if not items:
            return True
        results = [
            self._one(
                item,
                detected=detected,
                visible=visible,
                completed_tasks=completed_tasks,
                game=game,
            )
            for item in items
        ]
        if group.mode == "any":
            return any(results)
        return all(results)

    def _one(
        self,
        condition: Condition,
        *,
        detected: set[str],
        visible: dict[str, bool],
        completed_tasks: set[str],
        game=None,
    ) -> bool:
        kind = condition.type
        if kind == ConditionType.VARIABLE_EQUALS:
            return self._compare(condition.name, condition.value, "eq")
        if kind == ConditionType.VARIABLE_NOT_EQUALS:
            return self._compare(condition.name, condition.value, "ne")
        if kind == ConditionType.VARIABLE_GREATER_THAN:
            return self._compare(condition.name, condition.value, "gt")
        if kind == ConditionType.VARIABLE_LESS_THAN:
            return self._compare(condition.name, condition.value, "lt")
        if kind == ConditionType.TARGET_DETECTED:
            return bool(condition.target) and condition.target in detected
        if kind == ConditionType.TARGET_LOST:
            return bool(condition.target) and condition.target not in detected
        if kind == ConditionType.OBJECT_VISIBLE:
            if not condition.target:
                return False
            return bool(visible.get(condition.target, True))
        if kind == ConditionType.TASK_COMPLETED:
            return bool(condition.target) and condition.target in completed_tasks
        if kind == ConditionType.HAS_ITEM:
            return bool(game) and game.has_item(condition.name or condition.target)
        if kind == ConditionType.GAME_STATE_EQUALS:
            expected = str(condition.value if condition.value is not None else condition.name or "")
            return bool(game) and game.status == expected
        if kind == ConditionType.HEALTH_EQUALS:
            try:
                expected = int(condition.value)
            except (TypeError, ValueError):
                return False
            return bool(game) and int(game.health) == expected
        if kind == ConditionType.OBJECTIVE_COMPLETE:
            key = condition.name or condition.target
            return bool(game) and bool(key) and key in game.completed
        return False

    def _compare(self, name: str, expected: Any, op: str) -> bool:
        try:
            actual = self.variables.get(name)
        except VariableError:
            return False
        if op in {"eq", "ne"}:
            try:
                coerced = type(actual)(expected) if expected is not None and not isinstance(expected, bool) else expected
                if isinstance(actual, bool):
                    from interaction.schema import coerce_value

                    coerced = coerce_value(expected, "bool")
            except (TypeError, ValueError):
                coerced = expected
            equal = actual == coerced
            return (not equal) if op == "ne" else equal
        try:
            left = float(actual)
            right = float(expected)
        except (TypeError, ValueError):
            return False
        if op == "gt":
            return left > right
        return left < right
