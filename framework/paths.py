"""Application, resource, project and user-data paths. No UI toolkit."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "ARStudio"
APP_VERSION = "0.9.0"
APP_PUBLISHER = "AR Studio"


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def source_root() -> Path:
    return Path(__file__).resolve().parents[1]


def application_path() -> Path:
    """Directory that contains the running EXE, or the source tree in development."""
    if is_frozen():
        return Path(sys.executable).resolve().parent
    return source_root()


def meipass_path() -> Path | None:
    raw = getattr(sys, "_MEIPASS", None)
    if not raw:
        return None
    return Path(raw)


def resource_path(*parts: str) -> Path:
    """Read-only application resource. Portable files next to the EXE win."""
    relative = Path(*parts) if parts else Path()
    candidates: list[Path] = []
    app = application_path()
    candidates.append(app / relative if parts else app)
    portable_root = app.parent
    if portable_root != app:
        candidates.append(portable_root / relative if parts else portable_root)
    bundled = meipass_path()
    if bundled is not None:
        candidates.append(bundled / relative if parts else bundled)
    source = source_root()
    candidates.append(source / relative if parts else source)
    seen: set[Path] = set()
    for candidate in candidates:
        resolved = candidate
        if resolved in seen:
            continue
        seen.add(resolved)
        if resolved.exists():
            return resolved
    return candidates[0]


def user_data_path() -> Path:
    """Writable settings. Frozen builds use Local AppData."""
    if is_frozen():
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        path = Path(base) / APP_NAME
    else:
        path = source_root()
    path.mkdir(parents=True, exist_ok=True)
    return path


def _writable(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def is_portable() -> bool:
    """Portable layout is marked explicitly. A writable EXE folder is not enough."""
    app = application_path()
    return (app / "portable.marker").is_file() or (app.parent / "portable.marker").is_file()


def log_dir() -> Path:
    """Portable builds may write logs/ next to the package. Installed builds use AppData.

    A writable directory next to the EXE is not treated as portable: Program Files
    can be writable for an administrator and still be the wrong place for logs.
    """
    if is_portable():
        for candidate in (application_path().parent / "logs", application_path() / "logs"):
            if _writable(candidate):
                return candidate
    if not is_frozen():
        path = source_root() / "logs"
        path.mkdir(parents=True, exist_ok=True)
        return path
    path = user_data_path() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def export_path() -> Path:
    if is_frozen():
        portable = application_path().parent / "projects"
        if _writable(portable):
            return portable
        path = user_data_path() / "exports"
    else:
        path = source_root() / "exports"
    path.mkdir(parents=True, exist_ok=True)
    return path


def projects_path() -> Path:
    portable = application_path() / "projects"
    if portable.is_dir():
        return portable
    sibling = application_path().parent / "projects"
    if sibling.is_dir():
        return sibling
    return resource_path("routes")


def demo_route_path() -> Path:
    for candidate in (
        projects_path() / "demo_museum.yaml",
        resource_path("routes", "demo_museum.yaml"),
        resource_path("projects", "demo_museum.yaml"),
    ):
        if candidate.is_file():
            return candidate
    return resource_path("routes", "demo_museum.yaml")


def demo_frame_path() -> Path:
    for candidate in (
        projects_path() / "markers" / "demo_frame.png",
        resource_path("routes", "markers", "demo_frame.png"),
        resource_path("projects", "markers", "demo_frame.png"),
    ):
        if candidate.is_file():
            return candidate
    return resource_path("routes", "markers", "demo_frame.png")


def settings_path() -> Path:
    user = user_data_path() / "settings.yaml"
    if user.is_file():
        return user
    bundled = resource_path("settings.yaml")
    if bundled.is_file() and not is_frozen():
        return bundled
    return user


def resolve_existing(path: str | Path, *, relative_to: Path | None = None) -> Path:
    """Keep old relative project paths working regardless of process cwd."""
    raw = Path(path)
    if raw.is_file() or raw.is_dir():
        return raw.resolve()
    search = []
    if relative_to is not None:
        search.append(Path(relative_to) / raw)
    search.extend(
        [
            Path.cwd() / raw,
            application_path() / raw,
            resource_path() / raw,
            source_root() / raw,
        ]
    )
    for candidate in search:
        if candidate.exists():
            return candidate.resolve()
    return raw
