import re
import shutil
from pathlib import Path

from framework.markers import save_print_sheet, save_route_markers
from framework.paths import application_path, is_frozen, resource_path
from framework.route import is_builtin, load_route, save_route

PLATFORM_ROOT = resource_path()
BUILTIN_FILES = {
    "hearthstone": ["models/hearthstone.obj", "models/hearthstone.mtl"],
    "waver": [
        "models/waver_body.obj",
        "models/waver_body.mtl",
        "models/waver_arm.obj",
        "models/waver_arm.mtl",
        "models/waver.json",
    ],
    "owl": ["models/owl.ply"],
}


def import_model(source: str | Path, project_root: Path) -> str:
    source = Path(source)
    if source.suffix.lower() not in {".obj", ".ply"}:
        raise ValueError("Нужен файл .obj или .ply")
    if not source.is_file():
        raise FileNotFoundError(f"Модель не найдена: {source}")
    models = Path(project_root) / "models"
    models.mkdir(parents=True, exist_ok=True)
    destination = models / source.name
    shutil.copy2(source, destination)
    if source.suffix.lower() == ".obj":
        material = source.with_suffix(".mtl")
        if material.is_file():
            shutil.copy2(material, models / material.name)
    return f"models/{source.name}"


def collect_model_files(kind: str, route_root: Path) -> list[Path]:
    if is_builtin(kind):
        files = []
        for relative in BUILTIN_FILES.get(kind, []):
            path = resource_path(*Path(relative).parts)
            if path.is_file():
                files.append(path)
        return files
    path = Path(kind)
    if not path.is_absolute():
        path = route_root / path
    files = []
    if path.is_file():
        files.append(path)
        material = path.with_suffix(".mtl")
        if material.is_file():
            files.append(material)
    return files


def missing_assets(route_path: str | Path) -> list[str]:
    route = load_route(route_path)
    route_root = Path(route["root"])
    missing: list[str] = []
    for point in route["points"]:
        kind = point["object"]
        files = collect_model_files(kind, route_root)
        if is_builtin(kind):
            if kind in BUILTIN_FILES and not files:
                missing.append(f"{point['id']}: builtin model {kind}")
            continue
        if kind in {"cube", "pyramid"}:
            continue
        if not files:
            missing.append(f"{point['id']}: {kind}")
    return missing


def _player_launch_lines(python_exe: str, player_py: Path) -> list[str]:
    player_exe_candidates = [
        application_path() / "ARStudioPlayer.exe",
        application_path().parent / "ARStudioPlayer" / "ARStudioPlayer.exe",
        application_path().parent / "Player" / "ARStudioPlayer.exe",
        application_path() / "Player" / "ARStudioPlayer.exe",
    ]
    lines = [
        "@echo off",
        "cd /d \"%~dp0\"",
        "set \"PLAYER=\"",
    ]
    for candidate in player_exe_candidates:
        lines.append(f"if exist \"{candidate}\" set \"PLAYER={candidate}\"")
    lines.extend(
        [
            "if defined PLAYER (",
            "  \"%PLAYER%\" \"%~dp0route.yaml\" --camera 0",
            ") else (",
            f"  \"{python_exe}\" \"{Path(player_py).resolve()}\" \"%~dp0route.yaml\" --camera 0",
            ")",
            "if errorlevel 1 pause",
            "",
        ]
    )
    if is_frozen():
        # Frozen Editor must launch the standalone Player, not a missing python.exe.
        lines = [
            "@echo off",
            "cd /d \"%~dp0\"",
            "set \"PLAYER=\"",
        ]
        for candidate in player_exe_candidates:
            lines.append(f"if exist \"{candidate}\" set \"PLAYER={candidate}\"")
        lines.extend(
            [
                "if not defined PLAYER (",
                "  echo ARStudioPlayer.exe not found.",
                "  pause",
                "  exit /b 1",
                ")",
                "\"%PLAYER%\" \"%~dp0route.yaml\" --camera 0",
                "if errorlevel 1 pause",
                "",
            ]
        )
    return lines


def export_package(route_path: str | Path, destination: str | Path, python_exe: str, player_py: Path) -> Path:
    missing = missing_assets(route_path)
    if missing:
        raise FileNotFoundError("Missing assets: " + "; ".join(missing))
    route = load_route(route_path)
    slug = re.sub(r"[^\w]+", "_", route["title"], flags=re.UNICODE).strip("_") or "route"
    dest = Path(destination) / slug
    dest.mkdir(parents=True, exist_ok=True)
    route_root = Path(route["root"])

    packed_points = []
    for point in route["points"]:
        kind = point["object"]
        packed = dict(point)
        extras = dict(point.get("extras") or {})
        packed["extras"] = extras
        if not is_builtin(kind):
            files = collect_model_files(kind, route_root)
            if not files:
                raise FileNotFoundError(f"Модель точки «{point['title']}» не найдена: {kind}")
            packed["object"] = import_model(files[0], dest)
        packed_points.append(packed)

    extras = dict(route.get("extras") or {})
    saved = save_route(dest / "route.yaml", route["title"], packed_points, extras=extras)
    save_route_markers(saved["points"], dest / "markers")
    save_print_sheet(saved["points"], dest / "markers" / "print_sheet.png")

    play_bat = dest / "play.bat"
    play_bat.write_text("\n".join(_player_launch_lines(python_exe, player_py)), encoding="utf-8")
    (dest / "README.txt").write_text(
        "\n".join([
            saved["title"],
            "",
            "Это готовый маршрут без редактора.",
            "1. Распечатайте метки из папки markers.",
            "2. Запустите play.bat или откройте route.yaml в ARStudioPlayer.",
            "3. Наведите камеру на метку.",
            "",
        ]),
        encoding="utf-8",
    )
    return dest
