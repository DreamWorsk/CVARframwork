"""Reproducible Windows onedir build for Editor, Player and Portable."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
DIST = ROOT / "dist"
PYI_WORK = BUILD / "pyi"


def _run(command: list[str], env: dict[str, str]) -> None:
    print("+", " ".join(command))
    subprocess.check_call(command, cwd=str(ROOT), env=env)


def ensure_icons() -> None:
    from PIL import Image, ImageDraw

    def write_icon(path: Path, fill: tuple[int, int, int]) -> None:
        image = Image.new("RGBA", (256, 256), (8, 8, 18, 255))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((24, 24, 232, 232), radius=36, fill=fill)
        draw.rectangle((78, 78, 178, 178), outline=(248, 250, 252, 255), width=10)
        draw.rectangle((108, 108, 148, 148), fill=(248, 250, 252, 255))
        image.save(path, sizes=[(256, 256), (64, 64), (48, 48), (32, 32), (16, 16)])

    editor = BUILD / "arstudio.ico"
    player = BUILD / "arstudio_player.ico"
    if not editor.is_file():
        write_icon(editor, (139, 92, 246, 255))
    if not player.is_file():
        write_icon(player, (37, 99, 235, 255))


def pyinstaller(spec: Path, env: dict[str, str]) -> None:
    _run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--clean",
            f"--distpath={DIST}",
            f"--workpath={PYI_WORK}",
            str(spec),
        ],
        env,
    )


def _copy_runtime_models(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    for name in (
        "owl.ply",
        "hearthstone.obj",
        "hearthstone.mtl",
        "waver_body.obj",
        "waver_body.mtl",
        "waver_arm.obj",
        "waver_arm.mtl",
        "waver.json",
        "exhibit_stand.obj",
        "exhibit_stand.mtl",
    ):
        source = ROOT / "models" / name
        if source.is_file():
            shutil.copy2(source, dest / name)


def _copy_license_notices(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "THIRD_PARTY_LICENSES.md", dest / "THIRD_PARTY_LICENSES.md")
    license_src = ROOT / "licenses"
    if license_src.is_dir():
        for item in license_src.iterdir():
            if item.is_file():
                shutil.copy2(item, dest / item.name)
    try:
        import cv2

        cv_root = Path(cv2.__file__).resolve().parent
        for name in ("LICENSE.txt", "LICENSE-3RD-PARTY.txt"):
            source = cv_root / name
            if source.is_file():
                shutil.copy2(source, dest / f"opencv-{name}")
    except Exception:
        pass
    site = Path(sys.executable).resolve().parent / "Lib" / "site-packages"
    for dist_name in (
        "pyside6-6.12.1.dist-info",
        "pyside6_essentials-6.12.1.dist-info",
        "pyside6_addons-6.12.1.dist-info",
        "shiboken6-6.12.1.dist-info",
        "numpy-2.5.4.dist-info",
        "pyyaml-6.0.5.dist-info",
        "pillow-13.0.0.dist-info",
        "opencv_python-5.1.0.95.dist-info",
    ):
        info = site / dist_name
        license_dir = info / "licenses"
        copied = False
        if license_dir.is_dir():
            target = dest / dist_name
            target.mkdir(exist_ok=True)
            for item in license_dir.rglob("*"):
                if item.is_file():
                    relative = item.relative_to(license_dir)
                    (target / relative.parent).mkdir(parents=True, exist_ok=True)
                    shutil.copy2(item, target / relative)
                    copied = True
        if not copied:
            for name in ("LICENSE", "LICENSE.txt", "LICENSE-3RD-PARTY.txt"):
                source = info / name
                if source.is_file():
                    shutil.copy2(source, dest / f"{dist_name}-{name}")


def assemble_portable() -> Path:
    portable = DIST / "ARStudio_Portable"
    if portable.exists():
        shutil.rmtree(portable)
    portable.mkdir(parents=True)
    shutil.copytree(DIST / "ARStudio", portable / "Editor")
    shutil.copytree(DIST / "ARStudioPlayer", portable / "Player")
    _copy_runtime_models(portable / "models")
    (portable / "projects").mkdir()
    shutil.copy2(ROOT / "routes" / "demo_museum.yaml", portable / "projects" / "demo_museum.yaml")
    shutil.copytree(ROOT / "routes" / "markers", portable / "projects" / "markers")
    (portable / "templates").mkdir()
    (portable / "config").mkdir()
    shutil.copy2(ROOT / "settings.yaml", portable / "config" / "settings.yaml")
    (portable / "logs").mkdir()
    (portable / "portable.marker").write_text("AR Studio portable package\n", encoding="utf-8")
    shutil.copy2(ROOT / "THIRD_PARTY_LICENSES.md", portable / "THIRD_PARTY_LICENSES.md")
    _copy_license_notices(portable / "licenses")
    (portable / "README.txt").write_text(
        "\n".join(
            [
                "AR Studio Portable 0.9.0",
                "",
                "Editor: Editor\\ARStudio.exe",
                "Player: Player\\ARStudioPlayer.exe",
                "Demo project: projects\\demo_museum.yaml",
                "",
                "Python is not required.",
                "Portable logs: logs\\",
                "Installed logs: %LOCALAPPDATA%\\ARStudio\\logs",
                "Temporary placeholder icons are used until branded icons exist.",
                "",
            ]
        ),
        encoding="utf-8",
    )
    (portable / "Start Editor.bat").write_text(
        '@echo off\r\ncd /d "%~dp0Editor"\r\nstart "" "ARStudio.exe"\r\n',
        encoding="utf-8",
    )
    (portable / "Start Player.bat").write_text(
        '@echo off\r\ncd /d "%~dp0Player"\r\nstart "" "ARStudioPlayer.exe"\r\n',
        encoding="utf-8",
    )
    return portable


def main() -> None:
    parser = argparse.ArgumentParser(description="Build AR Studio for Windows")
    parser.add_argument("--console", action="store_true", help="Diagnostic console build")
    parser.add_argument("--skip-portable", action="store_true")
    args = parser.parse_args()
    ensure_icons()
    env = os.environ.copy()
    env["ARSTUDIO_CONSOLE"] = "1" if args.console else "0"
    DIST.mkdir(exist_ok=True)
    pyinstaller(BUILD / "editor.spec", env)
    pyinstaller(BUILD / "player.spec", env)
    _copy_license_notices(DIST / "ARStudio" / "licenses")
    shutil.copy2(ROOT / "THIRD_PARTY_LICENSES.md", DIST / "ARStudio" / "THIRD_PARTY_LICENSES.md")
    _copy_license_notices(DIST / "ARStudioPlayer" / "licenses")
    shutil.copy2(ROOT / "THIRD_PARTY_LICENSES.md", DIST / "ARStudioPlayer" / "THIRD_PARTY_LICENSES.md")
    if not args.skip_portable:
        portable = assemble_portable()
        print("portable", portable)


if __name__ == "__main__":
    main()
