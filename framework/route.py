from pathlib import Path

import yaml

BUILTINS = {"cube", "pyramid", "hearthstone", "waver", "owl"}
ROUTE_NAMES = ("route.yaml", "route.yml")


def resolve_route_file(route_path: str | Path) -> Path:
    path = Path(route_path)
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
        normalized.append({
            "id": str(point.get("id", index)),
            "marker_id": marker_id,
            "title": str(point.get("title", f"Точка {index + 1}")),
            "task": str(point.get("task", "")).strip(),
            "object": normalize_object(point.get("object", "cube"), root),
            "color": [int(channel) for channel in point.get("color", [47, 111, 94])],
        })

    return {
        "title": title,
        "points": normalized,
        "path": str(path),
        "root": str(root),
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


def save_route(route_path: str | Path, title: str, points: list) -> dict:
    path = Path(route_path)
    if path.suffix.lower() not in {".yaml", ".yml"}:
        path = path / "route.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    root = path.parent
    payload = {
        "title": str(title).strip(),
        "points": [
            {
                "id": str(point.get("id") or f"point_{index}"),
                "marker_id": int(point["marker_id"]),
                "title": str(point.get("title", "")).strip(),
                "task": str(point.get("task", "")).strip(),
                "object": normalize_object(point.get("object", "cube"), root),
                "color": [int(channel) for channel in point.get("color", [47, 111, 94])],
            }
            for index, point in enumerate(points)
        ],
    }
    with path.open("w", encoding="utf-8") as handle:
        yaml.safe_dump(payload, handle, allow_unicode=True, sort_keys=False)
    return load_route(str(path))
