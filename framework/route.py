from pathlib import Path

import yaml

BUILTINS = {"cube", "pyramid", "hearthstone", "waver", "owl"}
ROUTE_NAMES = ("route.yaml", "route.yml")
POINT_FIELDS = ("id", "marker_id", "title", "task", "object", "color", "transform")
ROUTE_FIELDS = ("title", "points")
IDENTITY_TRANSFORM = {
    "position": [0.0, 0.0, 0.0],
    "rotation": [0.0, 0.0, 0.0],
    "scale": [1.0, 1.0, 1.0],
}


def resolve_route_file(route_path: str | Path) -> Path:
    path = Path(route_path)
    if not path.exists():
        from framework.paths import resolve_existing

        path = resolve_existing(path)
    if path.is_dir():
        for name in ROUTE_NAMES:
            candidate = path / name
            if candidate.is_file():
                return candidate
        yaml_files = sorted(path.glob("*.yaml")) + sorted(path.glob("*.yml"))
        if len(yaml_files) == 1:
            return yaml_files[0]
        raise FileNotFoundError(f"В папке {path} нет route.yaml")
    if not path.is_file():
        raise FileNotFoundError(f"Маршрут не найден: {route_path}")
    return path


def load_route(route_path: str | Path) -> dict:
    path = resolve_route_file(route_path)
    with path.open(encoding="utf-8") as handle:
        route = yaml.safe_load(handle) or {}

    title = str(route.get("title", "")).strip()
    points = route.get("points") or []
    if not title:
        raise ValueError(f"В маршруте {path} не задано название")
    if not points:
        raise ValueError(f"В маршруте {path} нет точек")

    root = path.parent
    seen_markers = set()
    normalized = []
    for index, point in enumerate(points):
        marker_id = int(point["marker_id"])
        if marker_id in seen_markers:
            raise ValueError(f"Метка {marker_id} повторяется в маршруте {path}")
        seen_markers.add(marker_id)
        extras = {key: value for key, value in point.items() if key not in POINT_FIELDS}
        normalized.append({
            "id": str(point.get("id", index)),
            "marker_id": marker_id,
            "title": str(point.get("title", f"Точка {index + 1}")),
            "task": str(point.get("task", "")).strip(),
            "object": normalize_object(point.get("object", "cube"), root),
            "color": [int(channel) for channel in point.get("color", [47, 111, 94])],
            "transform": normalize_transform(point.get("transform")),
            "extras": extras,
        })

    route_extras = {key: value for key, value in route.items() if key not in ROUTE_FIELDS}
    return {
        "title": title,
        "points": normalized,
        "path": str(path),
        "root": str(root),
        "extras": route_extras,
    }


def normalize_vec3(value, default: list[float]) -> list[float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        return [float(item) for item in default]
    return [float(value[0]), float(value[1]), float(value[2])]


def normalize_transform(value) -> dict:
    if not isinstance(value, dict):
        return {
            "position": list(IDENTITY_TRANSFORM["position"]),
            "rotation": list(IDENTITY_TRANSFORM["rotation"]),
            "scale": list(IDENTITY_TRANSFORM["scale"]),
        }
    return {
        "position": normalize_vec3(value.get("position"), IDENTITY_TRANSFORM["position"]),
        "rotation": normalize_vec3(value.get("rotation"), IDENTITY_TRANSFORM["rotation"]),
        "scale": normalize_vec3(value.get("scale"), IDENTITY_TRANSFORM["scale"]),
    }


def is_identity_transform(value) -> bool:
    transform = normalize_transform(value)
    for key in ("position", "rotation", "scale"):
        for left, right in zip(transform[key], IDENTITY_TRANSFORM[key]):
            if abs(left - right) > 1e-9:
                return False
    return True


def dump_transform(value) -> dict:
    transform = normalize_transform(value)
    return {
        "position": transform["position"],
        "rotation": transform["rotation"],
        "scale": transform["scale"],
    }


def normalize_object(value, root: str | Path | None = None) -> str:
    name = str(value or "cube").strip().replace("\\", "/")
    lowered = name.lower()
    if lowered.endswith("hearthstone.obj") or lowered == "hearthstone":
        return "hearthstone"
    if lowered.endswith("waver_body.obj") or lowered == "waver":
        return "waver"
    if lowered.endswith("owl.ply") or lowered == "owl":
        return "owl"
    if lowered in BUILTINS:
        return lowered
    if root and name and lowered not in BUILTINS:
        path = Path(name)
        if not path.is_absolute():
            path = Path(root) / path
        if path.is_file():
            try:
                return path.resolve().relative_to(Path(root).resolve()).as_posix()
            except ValueError:
                return str(path.resolve())
    return name or "cube"


def is_builtin(kind: str) -> bool:
    return normalize_object(kind) in BUILTINS


def object_label(kind: str) -> str:
    from framework.i18n import t

    name = normalize_object(kind)
    key = f"object.{name}"
    if name in BUILTINS:
        return t(key)
    return Path(kind).name or name


def points_by_marker(route: dict) -> dict:
    return {point["marker_id"]: point for point in route["points"]}


def point_to_yaml(point: dict, root: str | Path, index: int = 0) -> dict:
    item = {
        "id": str(point.get("id") or f"point_{index}"),
        "marker_id": int(point["marker_id"]),
        "title": str(point.get("title", "")).strip(),
        "task": str(point.get("task", "")).strip(),
        "object": normalize_object(point.get("object", "cube"), root),
        "color": [int(channel) for channel in point.get("color", [47, 111, 94])],
    }
    if not is_identity_transform(point.get("transform")):
        item["transform"] = dump_transform(point.get("transform"))
    extras = dict(point.get("extras") or {})
    for key, value in point.items():
        if key in POINT_FIELDS or key in {"extras", "path", "root"}:
            continue
        extras.setdefault(key, value)
    for key, value in extras.items():
        if key not in item:
            item[key] = value
    return item


def save_route(route_path: str | Path, title: str, points: list, extras: dict | None = None) -> dict:
    path = Path(route_path)
    if path.suffix.lower() not in {".yaml", ".yml"}:
        path = path / "route.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    root = path.parent
    payload: dict = {"title": str(title).strip()}
    for key, value in (extras or {}).items():
        if key not in ROUTE_FIELDS and key not in {"path", "root", "extras"}:
            payload[key] = value
    payload["points"] = [point_to_yaml(point, root, index) for index, point in enumerate(points)]
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, allow_unicode=True, sort_keys=False)
    return load_route(str(path))
