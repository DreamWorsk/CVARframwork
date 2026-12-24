import json
from pathlib import Path

import numpy as np

from framework.paths import resource_path


MESH_CACHE = {}


def _models_dir() -> Path:
    return resource_path("models")


def _known_models() -> dict[str, Path]:
    root = _models_dir()
    return {
        "hearthstone": root / "hearthstone.obj",
        "owl": root / "owl.ply",
    }


def resolve_model(kind: str, route_root: str | Path | None = None) -> Path | None:
    known = _known_models()
    if kind in known:
        path = known[kind]
        return path if path.is_file() else None
    path = Path(kind)
    candidates = []
    if path.is_absolute():
        candidates.append(path)
    else:
        if route_root:
            candidates.append(Path(route_root) / path)
        candidates.append(resource_path() / path)
        candidates.append(_models_dir() / path.name)
    for candidate in candidates:
        if candidate.suffix.lower() in {".obj", ".ply"} and candidate.is_file():
            return candidate
    return None


def load_model(kind: str, route_root: str | Path | None = None) -> dict | None:
    if kind == "waver":
        return None
    path = resolve_model(kind, route_root)
    if path is None:
        return None
    if path.suffix.lower() == ".ply":
        return load_ply(path)
    return load_obj(path)


def load_ply(path: Path) -> dict:
    key = str(path.resolve())
    if key in MESH_CACHE:
        return MESH_CACHE[key]

    vertices = []
    colors = []
    faces = []
    section = None
    vertex_count = 0
    with path.open(encoding="ascii") as handle:
        for raw in handle:
            line = raw.strip()
            if section is None:
                if line.startswith("element vertex"):
                    vertex_count = int(line.split()[-1])
                elif line == "end_header":
                    section = "vertex"
                continue
            if section == "vertex":
                parts = line.split()
                vertices.append((float(parts[0]), float(parts[1]), float(parts[2])))
                colors.append((int(parts[5]), int(parts[4]), int(parts[3])))
                if len(vertices) >= vertex_count:
                    section = "face"
            elif section == "face":
                parts = line.split()
                indices = [int(value) for value in parts[1:4]]
                color = tuple(int(sum(colors[index][channel] for index in indices) / 3) for channel in range(3))
                faces.append((indices[0], indices[1], indices[2], color, False))

    mesh = {
        "vertices": np.array(vertices, dtype=np.float32),
        "faces": faces,
    }
    MESH_CACHE[key] = mesh
    return mesh


def load_owl_parts() -> dict:
    key = "owl_parts"
    if key in MESH_CACHE:
        return MESH_CACHE[key]
    mesh = load_ply(_models_dir() / "owl.ply")
    vertices = mesh["vertices"]
    left_faces = []
    right_faces = []
    body_faces = []
    for index, face in enumerate(mesh["faces"]):
        a, b, c = face[0], face[1], face[2]
        center_x = float((vertices[a, 0] + vertices[b, 0] + vertices[c, 0]) / 3)
        center_z = float((vertices[a, 2] + vertices[b, 2] + vertices[c, 2]) / 3)
        if center_z > 0.022 and center_x < -0.011:
            left_faces.append(index)
        elif center_z > 0.022 and center_x > 0.011:
            right_faces.append(index)
        else:
            body_faces.append(index)
    parts = {
        "body": _extract_faces(mesh, body_faces),
        "left_wing": _extract_faces(mesh, left_faces),
        "right_wing": _extract_faces(mesh, right_faces),
        "left_pivot": np.array([-0.009, 0.0, 0.042], dtype=np.float32),
        "right_pivot": np.array([0.009, 0.0, 0.042], dtype=np.float32),
    }
    MESH_CACHE[key] = parts
    return parts


def _extract_faces(mesh: dict, face_indices: list) -> dict:
    vertices = mesh["vertices"]
    remap = {}
    new_vertices = []
    new_faces = []
    for face_index in face_indices:
        a, b, c, color, glow = mesh["faces"][face_index]
        mapped = []
        for vertex_index in (a, b, c):
            if vertex_index not in remap:
                remap[vertex_index] = len(new_vertices)
                new_vertices.append(vertices[vertex_index])
            mapped.append(remap[vertex_index])
        new_faces.append((mapped[0], mapped[1], mapped[2], color, glow))
    return {
        "vertices": np.array(new_vertices, dtype=np.float32),
        "faces": new_faces,
    }


def load_waver() -> dict:
    key = "waver"
    if key in MESH_CACHE:
        return MESH_CACHE[key]
    models = _models_dir()
    meta_path = models / "waver.json"
    shoulder = [0.018, 0.0, 0.056]
    if meta_path.is_file():
        shoulder = json.loads(meta_path.read_text(encoding="utf-8")).get("shoulder", shoulder)
    scale = 1.35
    body = load_obj(models / "waver_body.obj")
    arm = load_obj(models / "waver_arm.obj")
    model = {
        "body": {"vertices": body["vertices"] * scale, "faces": body["faces"]},
        "arm": {"vertices": arm["vertices"] * scale, "faces": arm["faces"]},
        "shoulder": np.array(shoulder, dtype=np.float32) * scale,
    }
    MESH_CACHE[key] = model
    return model


def load_obj(path: Path) -> dict:
    key = str(path.resolve())
    if key in MESH_CACHE:
        return MESH_CACHE[key]

    materials = _load_mtl(path.with_suffix(".mtl"))
    vertices = []
    faces = []
    color = (200, 200, 200)
    glow = False
    with path.open(encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if line.startswith("v "):
                _, x, y, z, *_rest = line.split()
                vertices.append((float(x), float(y), float(z)))
            elif line.startswith("usemtl "):
                name = line.split(maxsplit=1)[1]
                color, glow = materials.get(name, ((200, 200, 200), False))
            elif line.startswith("f "):
                ids = [int(part.split("/")[0]) - 1 for part in line.split()[1:]]
                for index in range(1, len(ids) - 1):
                    faces.append((ids[0], ids[index], ids[index + 1], color, glow))

    mesh = {
        "vertices": np.array(vertices, dtype=np.float32),
        "faces": faces,
    }
    MESH_CACHE[key] = mesh
    return mesh


def _load_mtl(path: Path) -> dict:
    if not path.is_file():
        return {}
    materials = {}
    name = None
    diffuse = (0.7, 0.7, 0.7)
    emit = (0.0, 0.0, 0.0)
    with path.open(encoding="utf-8") as handle:
        for raw in handle:
            line = raw.strip()
            if line.startswith("newmtl "):
                if name:
                    materials[name] = _material_color(name, diffuse, emit)
                name = line.split(maxsplit=1)[1]
                diffuse = (0.7, 0.7, 0.7)
                emit = (0.0, 0.0, 0.0)
            elif line.startswith("Kd ") and name:
                _, r, g, b, *_rest = line.split()
                diffuse = (float(r), float(g), float(b))
            elif line.startswith("Ke ") and name:
                _, r, g, b, *_rest = line.split()
                emit = (float(r), float(g), float(b))
        if name:
            materials[name] = _material_color(name, diffuse, emit)
    return materials


def _material_color(name: str, diffuse, emit):
    glow = name.lower() in {"swirl", "swirlglow", "spark", "halo", "core"} or max(emit) > 0.2
    mix = tuple(min(1.0, d + e) for d, e in zip(diffuse, emit))
    if glow:
        mix = (min(1.0, mix[0] * 0.7 + 0.35), min(1.0, mix[1] * 0.8 + 0.45), 1.0)
    bgr = (int(mix[2] * 255), int(mix[1] * 255), int(mix[0] * 255))
    return bgr, glow
