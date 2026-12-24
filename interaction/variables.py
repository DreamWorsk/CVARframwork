"""Project variables. Scalars only. No eval."""

from __future__ import annotations

from typing import Any, Callable

from interaction.schema import VariableDef, coerce_value, infer_type, is_scalar


class VariableError(ValueError):
    """Invalid variable name, type, or value."""


class VariableStore:
    def __init__(self, definitions: list[VariableDef] | None = None) -> None:
        self._values: dict[str, Any] = {}
        self._types: dict[str, str] = {}
        self._listeners: list[Callable[[str, Any, Any], None]] = []
        for item in definitions or []:
            self.define(item.name, item.value, item.type)

    def reset(self, definitions: list[VariableDef] | None = None) -> None:
        self._values.clear()
        self._types.clear()
        for item in definitions or []:
            self.define(item.name, item.value, item.type)

    def define(self, name: str, value: Any, type_name: str | None = None) -> None:
        name = str(name or "").strip()
        if not name:
            raise VariableError("Variable name is required")
        if not name.replace("_", "").isalnum():
            raise VariableError(f"Invalid variable name: {name}")
        if not is_scalar(value):
            raise VariableError(f"Variable {name} must be a scalar")
        declared = type_name or infer_type(value)
        if declared not in {"bool", "int", "float", "str"}:
            raise VariableError(f"Unsupported variable type: {declared}")
        self._types[name] = declared
        self._values[name] = coerce_value(value, declared)

    def names(self) -> list[str]:
        return list(self._values)

    def has(self, name: str) -> bool:
        return name in self._values

    def get(self, name: str) -> Any:
        if name not in self._values:
            raise VariableError(f"Unknown variable: {name}")
        return self._values[name]

    def type_of(self, name: str) -> str:
        if name not in self._types:
            raise VariableError(f"Unknown variable: {name}")
        return self._types[name]

    def set(self, name: str, value: Any) -> bool:
        """Set a value. Returns True if it changed."""
        if name not in self._values:
            raise VariableError(f"Unknown variable: {name}")
        coerced = coerce_value(value, self._types[name])
        previous = self._values[name]
        if previous == coerced:
            return False
        self._values[name] = coerced
        for listener in list(self._listeners):
            listener(name, previous, coerced)
        return True

    def ensure_int(self, name: str, default: int = 0) -> None:
        if not self.has(name):
            self.define(name, default, "int")

    def subscribe(self, listener: Callable[[str, Any, Any], None]) -> None:
        self._listeners.append(listener)

    def as_dict(self) -> dict[str, Any]:
        return dict(self._values)

    def definitions(self) -> list[VariableDef]:
        return [
            VariableDef(name=name, type=self._types[name], value=self._values[name])
            for name in self._values
        ]
