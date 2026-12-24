"""Preview geometry from the existing OBJ/PLY loader. No Qt."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from framework.transform import apply_local_transform, rotation_matrix as _rotation_matrix
from renderers.obj_mesh import load_model, load_waver, resolve_model

MARKER_LENGTH = 0.08
MAX_PREVIEW_FACES = 4000


class MeshLoadError(Exception):
    """Model is missing or cannot be parsed."""


@dataclass
class PreviewMesh:
    vertices: np.ndarray
    faces: list[tuple[int, int, int, tuple[int, int, int]]]
    source: str


def rotation_matrix(degrees: list[float]) -> np.ndarray:
    return _rotation_matrix(degrees)


def apply_transform(vertices: np.ndarray, transform: dict) -> np.ndarray:
    return apply_local_transform(vertices, transform)


def _bgr_to_rgb(color: tuple[int, int, int] | list[int]) -> tuple[int, int, int]:
    blue, green, red = int(color[0]), int(color[1]), int(color[2])
    return red, green, blue


def _from_loader_mesh(mesh: dict, source: str) -> PreviewMesh:
    vertices = np.array(mesh["vertices"], dtype=np.float32)
    faces: list[tuple[int, int, int, tuple[int, int, int]]] = []
    raw_faces = mesh["faces"]
    step = max(1, len(raw_faces) // MAX_PREVIEW_FACES)
    for entry in raw_faces[::step]:
        a, b, c = int(entry[0]), int(entry[1]), int(entry[2])
        color = entry[3] if len(entry) > 3 else (180, 180, 180)
        faces.append((a, b, c, _bgr_to_rgb(color)))
    return PreviewMesh(vertices=vertices, faces=faces, source=source)


def primitive_cube(color: tuple[int, int, int] = (200, 200, 200)) -> PreviewMesh:
    half = MARKER_LENGTH / 2.0
    height = MARKER_LENGTH
    vertices = np.array(
        [
            [-half, -half, 0.0],
            [half, -half, 0.0],
            [half, half, 0.0],
            [-half, half, 0.0],
            [-half, -half, height],
            [half, -half, height],
            [half, half, height],
            [-half, half, height],
        ],
        dtype=np.float32,
    )
    quads = (
        (0, 1, 2, 3),
        (4, 5, 6, 7),
        (0, 1, 5, 4),
        (1, 2, 6, 5),
        (2, 3, 7, 6),
        (3, 0, 4, 7),
    )
    faces = []
    for a, b, c, d in quads:
        faces.append((a, b, c, color))
        faces.append((a, c, d, color))
    return PreviewMesh(vertices=vertices, faces=faces, source="primitive:cube")


def primitive_pyramid(color: tuple[int, int, int] = (200, 200, 200)) -> PreviewMesh:
    half = MARKER_LENGTH / 2.0
    height = MARKER_LENGTH
    vertices = np.array(
        [
            [-half, -half, 0.0],
            [half, -half, 0.0],
            [half, half, 0.0],
            [-half, half, 0.0],
            [0.0, 0.0, height],
        ],
        dtype=np.float32,
    )
    faces = [
        (0, 1, 2, color),
        (0, 2, 3, color),
        (0, 1, 4, color),
        (1, 2, 4, color),
        (2, 3, 4, color),
        (3, 0, 4, color),
    ]
    return PreviewMesh(vertices=vertices, faces=faces, source="primitive:pyramid")


def _merge_meshes(parts: list[dict], source: str) -> PreviewMesh:
    vertices = []
    faces: list[tuple[int, int, int, tuple[int, int, int]]] = []
    offset = 0
    for part in parts:
        chunk = np.array(part["vertices"], dtype=np.float32)
        vertices.append(chunk)
        for entry in part["faces"]:
            a, b, c = int(entry[0]) + offset, int(entry[1]) + offset, int(entry[2]) + offset
            color = entry[3] if len(entry) > 3 else (180, 180, 180)
            faces.append((a, b, c, _bgr_to_rgb(color)))
        offset += len(chunk)
    merged = np.concatenate(vertices, axis=0) if vertices else np.zeros((0, 3), dtype=np.float32)
    step = max(1, len(faces) // MAX_PREVIEW_FACES)
    return PreviewMesh(vertices=merged, faces=faces[::step], source=source)


def load_preview_mesh(kind: str, route_root: str | Path | None, color: list[int] | None = None) -> PreviewMesh:
    rgb = _bgr_to_rgb(color or [180, 180, 180])
    name = str(kind or "").strip()
    if not name:
        raise MeshLoadError("Object kind is empty.")
    if name == "cube":
        return primitive_cube(rgb)
    if name == "pyramid":
        return primitive_pyramid(rgb)
    if name == "waver":
        try:
            model = load_waver()
        except Exception as error:
            raise MeshLoadError(f"Cannot load waver model: {error}") from error
        body_path = resolve_model("models/waver_body.obj")
        source = str(body_path) if body_path else "waver"
        return _merge_meshes([model["body"], model["arm"]], source)
    path = resolve_model(name, route_root)
    try:
        mesh = load_model(name, route_root)
    except Exception as error:
        location = path or name
        raise MeshLoadError(f"Cannot load model {location}: {error}") from error
    if mesh is None:
        raise MeshLoadError(f"Model not found: {name}")
    source = str(path) if path is not None else name
    return _from_loader_mesh(mesh, source)
