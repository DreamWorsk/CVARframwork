"""Structural checks for authored rules. Does not execute Python."""

from __future__ import annotations

from dataclasses import dataclass

from interaction.schema import (
    AVAILABLE_ACTIONS,
    EVENTS_WITHOUT_SOURCE,
    EVENTS_WITH_SOURCE,
    MAX_ITEMS,
    MAX_RULES,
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
)


@dataclass
class ValidationIssue:
    level: str
    message: str
    rule_id: str = ""

    def __str__(self) -> str:
        prefix = self.rule_id + ": " if self.rule_id else ""
        return f"{self.level}: {prefix}{self.message}"


class InteractionValidator:
    def __init__(self, known_targets: set[str] | None = None, known_variables: set[str] | None = None) -> None:
        self.known_targets = known_targets or set()
        self.known_variables = known_variables or set()

    def validate(self, document: InteractionDocument) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        if len(document.rules) > MAX_RULES:
            issues.append(ValidationIssue("error", f"Too many rules ({len(document.rules)} > {MAX_RULES})"))
        seen: set[str] = set()
        declared = {item.name for item in document.variables} | set(self.known_variables)
        for item in document.variables:
            if not item.name:
                issues.append(ValidationIssue("error", "Variable name is required"))
        for rule in document.rules:
            if rule.id in seen:
                issues.append(ValidationIssue("error", f"Duplicate rule id: {rule.id}", rule.id))
            seen.add(rule.id)
            issues.extend(self._rule(rule, declared))
        return issues

    def _rule(self, rule: Rule, declared: set[str]) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        issues.extend(self._event(rule.event, rule.id, declared))
        if len(rule.conditions.items) > MAX_ITEMS:
            issues.append(ValidationIssue("error", "Too many conditions", rule.id))
        for condition in rule.conditions.items:
            issues.extend(self._condition(condition, rule.id, declared))
        if len(rule.actions) > MAX_ITEMS:
            issues.append(ValidationIssue("error", "Too many actions", rule.id))
        if not rule.actions:
            issues.append(ValidationIssue("warning", "Rule has no actions", rule.id))
        for action in rule.actions:
            issues.extend(self._action(action, rule.id, declared))
        return issues

    def _event(self, spec: EventSpec, rule_id: str, declared: set[str]) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        if spec.type == EventType.UNKNOWN:
            issues.append(ValidationIssue("error", f"Unknown event: {spec.raw_type}", rule_id))
            return issues
        if spec.type in EVENTS_WITHOUT_SOURCE:
            issues.append(
                ValidationIssue(
                    "warning",
                    f"{spec.type.value} has no runtime source in Phase 5 and will never fire.",
                    rule_id,
                )
            )
        elif spec.type not in EVENTS_WITH_SOURCE:
            issues.append(ValidationIssue("error", f"Unknown event: {spec.type.value}", rule_id))
        if spec.type in {
            EventType.ON_TARGET_DETECTED,
            EventType.ON_TARGET_LOST,
            EventType.ON_OBJECT_CLICKED,
            EventType.ON_TASK_COMPLETED,
        }:
            issues.extend(self._target(spec.target, rule_id, required=False))
        if spec.type == EventType.ON_ITEM_COLLECTED and spec.target:
            if not spec.target.strip():
                issues.append(ValidationIssue("error", "on_item_collected target must be an item id", rule_id))
        if spec.type == EventType.ON_VARIABLE_CHANGED and spec.variable and spec.variable not in declared:
            issues.append(ValidationIssue("error", f"Unknown variable: {spec.variable}", rule_id))
        if spec.type == EventType.ON_TIMER and not spec.timer:
            issues.append(ValidationIssue("error", "on_timer requires timer id", rule_id))
        return issues

    def _condition(self, condition: Condition, rule_id: str, declared: set[str]) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        if condition.type == ConditionType.UNKNOWN:
            return [ValidationIssue("error", f"Unknown condition: {condition.raw_type}", rule_id)]
        if condition.type in {
            ConditionType.VARIABLE_EQUALS,
            ConditionType.VARIABLE_NOT_EQUALS,
            ConditionType.VARIABLE_GREATER_THAN,
            ConditionType.VARIABLE_LESS_THAN,
        }:
            if not condition.name:
                issues.append(ValidationIssue("error", "Condition requires variable name", rule_id))
            elif condition.name not in declared:
                issues.append(ValidationIssue("error", f"Unknown variable: {condition.name}", rule_id))
        if condition.type in {
            ConditionType.TARGET_DETECTED,
            ConditionType.TARGET_LOST,
            ConditionType.OBJECT_VISIBLE,
            ConditionType.TASK_COMPLETED,
        }:
            issues.extend(self._target(condition.target, rule_id, required=True))
        if condition.type == ConditionType.HAS_ITEM and not (condition.name or condition.target):
            issues.append(ValidationIssue("error", "has_item requires item id", rule_id))
        if condition.type == ConditionType.GAME_STATE_EQUALS and condition.value is None and not condition.name:
            issues.append(ValidationIssue("error", "game_state_equals requires a state value", rule_id))
        if condition.type == ConditionType.HEALTH_EQUALS and condition.value is None:
            issues.append(ValidationIssue("error", "health_equals requires a value", rule_id))
        if condition.type == ConditionType.OBJECTIVE_COMPLETE and not (condition.name or condition.target):
            issues.append(ValidationIssue("error", "objective_complete requires objective id", rule_id))
        return issues

    def _action(self, action: Action, rule_id: str, declared: set[str]) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        if action.type == ActionType.UNKNOWN:
            return [ValidationIssue("error", f"Unknown action: {action.raw_type}", rule_id)]
        if action.type in UNAVAILABLE_ACTIONS:
            issues.append(
                ValidationIssue(
                    "warning",
                    f"{action.type.value} is unavailable. {UNAVAILABLE_REASONS[action.type]}",
                    rule_id,
                )
            )
        elif action.type not in AVAILABLE_ACTIONS:
            issues.append(ValidationIssue("error", f"Unknown action: {action.type.value}", rule_id))
        if action.type in {
            ActionType.SHOW_OBJECT,
            ActionType.HIDE_OBJECT,
            ActionType.COMPLETE_TASK,
        }:
            issues.extend(self._target(action.target, rule_id, required=True))
        if action.type == ActionType.SET_VARIABLE:
            if not action.name:
                issues.append(ValidationIssue("error", "set_variable requires name", rule_id))
            elif action.name not in declared:
                issues.append(ValidationIssue("error", f"Unknown variable: {action.name}", rule_id))
        if action.type == ActionType.SHOW_TEXT and not action.text:
            issues.append(ValidationIssue("warning", "show_text has empty text", rule_id))
        if action.type == ActionType.START_TIMER:
            if not (action.timer or action.name):
                issues.append(ValidationIssue("error", "start_timer requires timer id", rule_id))
            if float(action.duration or 0) <= 0:
                issues.append(ValidationIssue("error", "start_timer duration must be > 0", rule_id))
        if action.type == ActionType.STOP_TIMER and not (action.timer or action.name):
            issues.append(ValidationIssue("error", "stop_timer requires timer id", rule_id))
        if action.type in {ActionType.ADD_HEALTH, ActionType.DAMAGE} and int(action.amount or action.value or 0) == 0:
            issues.append(ValidationIssue("error", f"{action.type.value} requires a non-zero amount", rule_id))
        if action.type in {ActionType.ADD_ITEM, ActionType.REMOVE_ITEM} and not (action.name or action.target):
            issues.append(ValidationIssue("error", f"{action.type.value} requires item id", rule_id))
        if action.type == ActionType.COLLECT and not (action.name or action.target):
            issues.append(ValidationIssue("error", "collect requires collectible id or target", rule_id))
        if action.type == ActionType.SET_GAME_STATE:
            status = str(action.value or action.name or action.text or "").strip().lower()
            if status not in {"playing", "won", "lost"}:
                issues.append(ValidationIssue("error", "set_game_state requires playing, won or lost", rule_id))
        return issues

    def _target(self, target: str, rule_id: str, *, required: bool) -> list[ValidationIssue]:
        if not target:
            if required:
                return [ValidationIssue("error", "Target is required", rule_id)]
            return []
        if self.known_targets and target not in self.known_targets:
            return [ValidationIssue("error", f"Unknown object: {target}", rule_id)]
        return []
