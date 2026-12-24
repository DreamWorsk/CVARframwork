"""Load/save interaction logic as optional YAML route extras."""

from __future__ import annotations

from typing import Any

from interaction.schema import (
    LOGIC_VERSION,
    InteractionDocument,
    Rule,
    VariableDef,
    coerce_value,
    infer_type,
    is_scalar,
)

VERSION_KEY = "interaction_version"
VARIABLES_KEY = "variables"
RULES_KEY = "interactions"
LOGIC_KEYS = (VERSION_KEY, VARIABLES_KEY, RULES_KEY)


class SerializeError(ValueError):
    """Malformed interaction payload."""


def parse_variables(raw: Any) -> list[VariableDef]:
    if raw is None:
        return []
    if not isinstance(raw, dict):
        raise SerializeError("variables must be a mapping")
    items: list[VariableDef] = []
    for name, value in raw.items():
        if isinstance(value, dict):
            type_name = str(value.get("type") or infer_type(value.get("value")))
            payload = value.get("value")
        else:
            payload = value
            type_name = infer_type(payload)
        if not is_scalar(payload):
            raise SerializeError(f"Variable {name} must be a scalar")
        items.append(VariableDef(name=str(name), type=type_name, value=coerce_value(payload, type_name)))
    return items


def dump_variables(items: list[VariableDef]) -> dict[str, Any]:
    return {item.name: {"type": item.type, "value": item.value} for item in items}


def load_document(data: dict[str, Any] | None) -> InteractionDocument:
    payload = data or {}
    version = int(payload.get(VERSION_KEY, LOGIC_VERSION) or LOGIC_VERSION)
    variables = parse_variables(payload.get(VARIABLES_KEY))
    raw_rules = payload.get(RULES_KEY) or []
    if raw_rules and not isinstance(raw_rules, list):
        raise SerializeError("interactions must be a list")
    rules = [Rule.from_dict(item) for item in raw_rules]
    return InteractionDocument(version=version, variables=variables, rules=rules)


def dump_document(document: InteractionDocument) -> dict[str, Any]:
    if document.is_empty():
        return {}
    return {
        VERSION_KEY: int(document.version or LOGIC_VERSION),
        VARIABLES_KEY: dump_variables(document.variables),
        RULES_KEY: [rule.to_dict() for rule in document.rules],
    }


def merge_into_extras(extras: dict[str, Any], document: InteractionDocument) -> dict[str, Any]:
    merged = dict(extras)
    for key in LOGIC_KEYS:
        merged.pop(key, None)
    merged.update(dump_document(document))
    return merged


def document_from_route(route: dict[str, Any]) -> InteractionDocument:
    extras = dict(route.get("extras") or {})
    for key in LOGIC_KEYS:
        if key in route and key not in extras:
            extras[key] = route[key]
    return load_document(extras)
