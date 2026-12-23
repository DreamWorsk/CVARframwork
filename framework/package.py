import re
import shutil
from pathlib import Path

from framework.markers import save_print_sheet, save_route_markers
from framework.route import is_builtin, load_route, save_route

PLATFORM_ROOT = Path(__file__).resolve().parents[1]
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
            path = PLATFORM_ROOT / relative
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


def export_package(route_path: str | Path, destination: str | Path, python_exe: str, player_py: Path) -> Path:
    route = load_route(route_path)
    slug = re.sub(r"[^\w]+", "_", route["title"], flags=re.UNICODE).strip("_") or "route"
    dest = Path(destination) / slug
    dest.mkdir(parents=True, exist_ok=True)
    route_root = Path(route["root"])

    packed_points = []
    for point in route["points"]:
        kind = point["object"]
        packed = dict(point)
        if not is_builtin(kind):
            files = collect_model_files(kind, route_root)
            if not files:
                raise FileNotFoundError(f"Модель точки «{point['title']}» не найдена: {kind}")
            packed["object"] = import_model(files[0], dest)
        packed_points.append(packed)

    saved = save_route(dest / "route.yaml", route["title"], packed_points)
    save_route_markers(saved["points"], dest / "markers")
    save_print_sheet(saved["points"], dest / "markers" / "print_sheet.png")

    play_bat = dest / "play.bat"
    play_bat.write_text(
        "\n".join([
            "@echo off",
            "cd /d \"%~dp0\"",
            f"\"{python_exe}\" \"{Path(player_py).resolve()}\" \"%~dp0route.yaml\" --camera 0",
            "if errorlevel 1 pause",
            "",
        ]),
        encoding="utf-8",
    )
    (dest / "README.txt").write_text(
        "\n".join([
            saved["title"],
            "",
            "Это готовый маршрут без редактора.",
            "1. Распечатайте метки из папки markers.",
            "2. Запустите play.bat.",
            "3. Наведите камеру на метку.",
            "",
        ]),
        encoding="utf-8",
    )
    return dest
