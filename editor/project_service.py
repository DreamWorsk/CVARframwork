"""Load existing YAML routes. No Qt, no format changes."""

from __future__ import annotations

from pathlib import Path

from framework.paths import demo_route_path, source_root
from framework.route import load_route, object_label, resolve_route_file

ROOT = source_root()
DEMO_ROUTE = demo_route_path()


def open_route(path: str | Path) -> dict:
    route = load_route(path)
    route["file"] = str(resolve_route_file(path))
    return route


def point_rows(route: dict) -> list[dict]:
    rows = []
    for point in route.get("points", []):
        rows.append({
            "marker_id": point["marker_id"],
            "title": point["title"],
            "object": object_label(point["object"]),
            "object_id": point["object"],
            "task": point.get("task", ""),
        })
    return rows
