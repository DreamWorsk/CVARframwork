"""Scene document for the editor. No Qt. YAML remains the source of truth."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path

from framework.route import (
    IDENTITY_TRANSFORM,
    is_identity_transform,
    load_route,
    normalize_transform,
    object_label,
    save_route,
)
from game.serializer import load_definition, merge_into_extras as merge_game
from game.state import GameDefinition
from interaction.schema import InteractionDocument
from interaction.serializer import load_document, merge_into_extras

MARKER_MIN = 0
MARKER_MAX = 49


class MarkerPoolFullError(ValueError):
    """No unused ArUco id remains in 0–49."""


class SceneError(ValueError):
    """Invalid scene operation."""


def identity_transform() -> dict:
    return {
        "position": list(IDENTITY_TRANSFORM["position"]),
        "rotation": list(IDENTITY_TRANSFORM["rotation"]),
        "scale": list(IDENTITY_TRANSFORM["scale"]),
    }


def next_free_marker(used: set[int]) -> int:
    for marker_id in range(MARKER_MIN, MARKER_MAX + 1):
        if marker_id not in used:
            return marker_id
    raise MarkerPoolFullError(
        "No free ArUco marker IDs left (0–49). Delete a point before adding another."
    )


@dataclass
class SceneNode:
    id: str
    marker_id: int
    title: str
    object: str
    color: list[int] = field(default_factory=lambda: [47, 111, 94])
    task: str = ""
    transform: dict = field(default_factory=identity_transform)
    extras: dict = field(default_factory=dict)

    def to_point(self) -> dict:
        return {
            "id": self.id,
            "marker_id": int(self.marker_id),
            "title": self.title,
            "task": self.task,
            "object": self.object,
            "color": [int(channel) for channel in self.color],
            "transform": normalize_transform(self.transform),
            "extras": deepcopy(self.extras),
        }

    def label(self) -> str:
        return f"{self.title}  ·  marker {self.marker_id:02d}  ·  {object_label(self.object)}"


@dataclass
class SceneDocument:
    title: str = "Untitled route"
    path: Path | None = None
    root: Path | None = None
    nodes: list[SceneNode] = field(default_factory=list)
    extras: dict = field(default_factory=dict)
    dirty: bool = False

    @classmethod
    def from_route(cls, route: dict) -> SceneDocument:
        path = Path(route["path"]) if route.get("path") else None
        root = Path(route["root"]) if route.get("root") else (path.parent if path else None)
        nodes = [
            SceneNode(
                id=str(point["id"]),
                marker_id=int(point["marker_id"]),
                title=str(point["title"]),
                object=str(point["object"]),
                color=[int(channel) for channel in point.get("color", [47, 111, 94])],
                task=str(point.get("task", "")),
                transform=normalize_transform(point.get("transform")),
                extras=deepcopy(point.get("extras") or {}),
            )
            for point in route.get("points", [])
        ]
        return cls(
            title=str(route.get("title") or "Untitled route"),
            path=path,
            root=root,
            nodes=nodes,
            extras=deepcopy(route.get("extras") or {}),
            dirty=False,
        )

    @classmethod
    def load(cls, path: str | Path) -> SceneDocument:
        return cls.from_route(load_route(path))

    def used_markers(self) -> set[int]:
        return {node.marker_id for node in self.nodes}

    def node_ids(self) -> set[str]:
        return {node.id for node in self.nodes}

    def get(self, node_id: str) -> SceneNode:
        for node in self.nodes:
            if node.id == node_id:
                return node
        raise SceneError(f"Unknown scene node: {node_id}")

    def index_of(self, node_id: str) -> int:
        for index, node in enumerate(self.nodes):
            if node.id == node_id:
                return index
        raise SceneError(f"Unknown scene node: {node_id}")

    def mark_dirty(self) -> None:
        self.dirty = True

    def _unique_id(self, base: str) -> str:
        existing = self.node_ids()
        candidate = base or "point"
        if candidate not in existing:
            return candidate
        suffix = 2
        while f"{candidate}_{suffix}" in existing:
            suffix += 1
        return f"{candidate}_{suffix}"

    def add_node(self, *, object_kind: str = "cube") -> SceneNode:
        marker_id = next_free_marker(self.used_markers())
        index = len(self.nodes) + 1
        node = SceneNode(
            id=self._unique_id(f"point_{index}"),
            marker_id=marker_id,
            title=f"Point {index}",
            object=object_kind,
        )
        self.nodes.append(node)
        self.mark_dirty()
        return node

    def delete_node(self, node_id: str) -> None:
        index = self.index_of(node_id)
        del self.nodes[index]
        self.mark_dirty()

    def duplicate_node(self, node_id: str) -> SceneNode:
        source = self.get(node_id)
        marker_id = next_free_marker(self.used_markers())
        copy = SceneNode(
            id=self._unique_id(f"{source.id}_copy"),
            marker_id=marker_id,
            title=f"{source.title} copy",
            object=source.object,
            color=list(source.color),
            task=source.task,
            transform=normalize_transform(source.transform),
            extras=deepcopy(source.extras),
        )
        insert_at = self.index_of(node_id) + 1
        self.nodes.insert(insert_at, copy)
        self.mark_dirty()
        return copy

    def set_marker_id(self, node_id: str, marker_id: int) -> None:
        marker_id = int(marker_id)
        if marker_id < MARKER_MIN or marker_id > MARKER_MAX:
            raise SceneError(f"Marker ID must be between {MARKER_MIN} and {MARKER_MAX}.")
        node = self.get(node_id)
        if marker_id != node.marker_id and marker_id in self.used_markers():
            raise SceneError(f"Marker ID {marker_id} is already used. Choose a free ID in 0–49.")
        node.marker_id = marker_id
        self.mark_dirty()

    def set_transform(self, node_id: str, *, position=None, rotation=None, scale=None) -> None:
        node = self.get(node_id)
        current = normalize_transform(node.transform)
        if position is not None:
            current["position"] = [float(position[0]), float(position[1]), float(position[2])]
        if rotation is not None:
            current["rotation"] = [float(rotation[0]), float(rotation[1]), float(rotation[2])]
        if scale is not None:
            current["scale"] = [float(scale[0]), float(scale[1]), float(scale[2])]
        node.transform = current
        self.mark_dirty()

    def set_title(self, node_id: str, title: str) -> None:
        self.get(node_id).title = title.strip() or self.get(node_id).title
        self.mark_dirty()

    def set_object(self, node_id: str, kind: str) -> None:
        self.get(node_id).object = kind
        self.mark_dirty()

    def set_task(self, node_id: str, task: str) -> None:
        self.get(node_id).task = task
        self.mark_dirty()

    def set_scene_title(self, title: str) -> None:
        self.title = title.strip() or self.title
        self.mark_dirty()

    def logic(self) -> InteractionDocument:
        return load_document(self.extras)

    def set_logic(self, document: InteractionDocument) -> None:
        self.extras = merge_into_extras(self.extras, document)
        self.mark_dirty()

    def game(self) -> GameDefinition:
        return load_definition(self.extras)

    def set_game(self, definition: GameDefinition) -> None:
        self.extras = merge_game(self.extras, definition)
        self.mark_dirty()

    def to_points(self) -> list[dict]:
        return [node.to_point() for node in self.nodes]

    def save(self, path: str | Path | None = None) -> Path:
        if not self.nodes:
            raise SceneError("Cannot save an empty route. Add at least one point.")
        target = Path(path) if path is not None else self.path
        if target is None:
            raise SceneError("Choose a file path before saving.")
        save_route(target, self.title, self.to_points(), extras=self.extras)
        loaded = load_route(target)
        self.path = Path(loaded["path"])
        self.root = Path(loaded["root"])
        self.dirty = False
        return self.path

    def transform_is_identity(self, node_id: str) -> bool:
        return is_identity_transform(self.get(node_id).transform)
