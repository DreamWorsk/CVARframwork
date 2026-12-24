# -*- mode: python ; coding: utf-8 -*-
"""AR Studio Player. onedir. GUI by default, CLI with a route argument."""

import os
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent
CONSOLE = os.environ.get("ARSTUDIO_CONSOLE", "").strip() in {"1", "true", "yes"}
ICON = ROOT / "build" / "arstudio_player.ico"

datas = [
    (str(ROOT / "settings.yaml"), "."),
    (str(ROOT / "routes"), "routes"),
]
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
    path = ROOT / "models" / name
    if path.is_file():
        datas.append((str(path), "models"))

a = Analysis(
    [str(ROOT / "player.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "cv2",
        "numpy",
        "yaml",
        "PIL",
        "PIL.Image",
        "PIL.ImageDraw",
        "PIL.ImageFont",
        "game",
        "game.state",
        "game.serializer",
        "interaction",
        "runtime",
        "player_gui",
        "editor.qt_preview",
        "editor.theme",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "ultralytics",
        "torch",
        "glfw",
        "OpenGL",
        "matplotlib",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtWebEngineQuick",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ARStudioPlayer",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=CONSOLE,
    icon=str(ICON) if ICON.is_file() else None,
    version=str(ROOT / "build" / "file_version_info.txt"),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="ARStudioPlayer",
)
