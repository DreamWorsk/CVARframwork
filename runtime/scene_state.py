"""Runtime Scene State. YAML stays the saved source of truth."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from framework.route import IDENTITY_TRANSFORM, normalize_transform
from framework.transform import clamp_transform


@dataclass
class ObjectState:
    id: str
    name: str
    model: str
    marker_id: int
    base_transform: dict
    transform: dict
    visible: bool = True
    properties: dict[str, Any] = field(default_factory=dict)

    def reset(self) -> None:
        self.transform = clamp_transform(self.base_transform)
        self.visible = True
        self.properties = {}


@dataclass
class RuntimeSceneState:
    title: str = ""
    objects: dict[str, ObjectState] = field(default_factory=dict)

    @classmethod
    def from_route(cls, route: dict) -> RuntimeSceneState:
        objects: dict[str, ObjectState] = {}
        for point in route.get("points") or []:
            object_id = str(point["id"])
            base = clamp_transform(point.get("transform") or IDENTITY_TRANSFORM)
            objects[object_id] = ObjectState(
                id=object_id,
                name=str(point.get("title") or object_id),
                model=str(point.get("object") or "cube"),
                marker_id=int(point.get("marker_id", 0)),
                base_transform=deepcopy(base),
                transform=deepcopy(base),
            )
        return cls(title=str(route.get("title") or ""), objects=objects)

    def reset(self) -> None:
        for item in self.objects.values():
            item.reset()

    def get(self, object_id: str) -> ObjectState:
        if object_id not in self.objects:
            raise KeyError(f"Unknown object: {object_id}")
        return self.objects[object_id]

    def set_visible(self, object_id: str, visible: bool) -> None:
        self.get(object_id).visible = bool(visible)

    def set_position(self, object_id: str, position) -> None:
        item = self.get(object_id)
        current = normalize_transform(item.transform)
        current["position"] = [float(position[0]), float(position[1]), float(position[2])]
        item.transform = clamp_transform(current)

    def set_rotation(self, object_id: str, rotation) -> None:
        item = self.get(object_id)
        current = normalize_transform(item.transform)
        current["rotation"] = [float(rotation[0]), float(rotation[1]), float(rotation[2])]
        item.transform = clamp_transform(current)

    def snapshot(self) -> dict[str, Any]:
        return {
            "title": self.title,
            "objects": {
                object_id: {
                    "id": item.id,
                    "name": item.name,
                    "model": item.model,
                    "marker_id": item.marker_id,
                    "transform": deepcopy(item.transform),
                    "visible": item.visible,
                }
                for object_id, item in self.objects.items()
            },
        }
