from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from framework.paths import resource_path

DICTIONARY = "DICT_4X4_50"
MARKER_DIR = resource_path("routes", "markers")


def dictionary():
    return cv2.aruco.getPredefinedDictionary(getattr(cv2.aruco, DICTIONARY))


def marker_sheet(marker_id: int, side: int = 480, border: int = 40) -> np.ndarray:
    marker = cv2.aruco.generateImageMarker(dictionary(), int(marker_id), side)
    sheet = np.full((side + border * 2, side + border * 2), 255, dtype=np.uint8)
    sheet[border:border + side, border:border + side] = marker
    return sheet


def save_marker(marker_id: int, folder: Path | None = None) -> Path:
    folder = Path(folder or MARKER_DIR)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"marker_{int(marker_id)}.png"
    Image.fromarray(marker_sheet(marker_id)).save(path)
    return path


def save_route_markers(points: list, folder: Path | None = None) -> list[Path]:
    return [save_marker(point["marker_id"], folder) for point in points]


def save_print_sheet(points: list, path: Path | None = None) -> Path:
    path = Path(path or (MARKER_DIR / "print_sheet.png"))
    path.parent.mkdir(parents=True, exist_ok=True)
    cell = 420
    columns = min(3, max(1, len(points)))
    rows = max(1, (len(points) + columns - 1) // columns)
    image = Image.new("RGB", (columns * cell + 40, rows * (cell + 48) + 40), (255, 255, 255))
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 18)
    except OSError:
        font = ImageFont.load_default()
    for index, point in enumerate(points):
        col, row = index % columns, index // columns
        marker = Image.fromarray(marker_sheet(point["marker_id"], side=360, border=30))
        x, y = 20 + col * cell, 20 + row * (cell + 48)
        image.paste(marker, (x, y))
        draw.text((x, y + cell - 8), f"{point['marker_id']}: {point['title']}", fill=(20, 20, 20), font=font)
    image.save(path)
    return path
