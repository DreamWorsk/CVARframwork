from pathlib import Path
import math
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from framework.core import IRenderer
from framework.i18n import t
from framework.route import load_route
from framework.transform import apply_local_transform
from renderers.obj_mesh import load_model, load_owl_parts, load_waver


class ExcursionRenderer(IRenderer):
    """Показывает маршрут: объект на метке, задание точки и пройденные точки."""

    def __init__(
        self,
        route_path: str,
        width: int = 1280,
        height: int = 720,
        show_fps: bool = True,
        headless: bool = False,
        marker_length: float = 0.08,
    ):
        self.route = load_route(route_path)
        self.width = width
        self.height = height
        self.show_fps = show_fps
        self.headless = headless
        self.marker_length = float(marker_length)
        self.window = t("player.window")
        self.visited = set()
        self._closed = False
        self._window_released = False
        self.font = _load_font(22)
        self.font_small = _load_font(18)
        self.font_title = _load_font(28)
        if not self.headless:
            cv2.namedWindow(self.window, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(self.window, self.width, self.height)

    def render(self, frame: np.ndarray, detection_result: dict) -> np.ndarray:
        canvas = cv2.resize(frame, (self.width, self.height))
        scale_x = self.width / frame.shape[1]
        scale_y = self.height / frame.shape[0]

        overlay = detection_result.get("_interaction") or {}
        hidden = set(overlay.get("hidden") or [])
        for item in detection_result.get("points", []):
            corners = np.array(item["corners"], dtype=np.float32)
            corners[:, 0] *= scale_x
            corners[:, 1] *= scale_y
            self._draw_marker(canvas, corners, item, hidden=hidden)
            self.visited.add(item["point"]["id"])

        canvas = self._draw_interface(canvas, detection_result)

        if not self.headless:
            cv2.imshow(self.window, canvas)
            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), 27) or cv2.getWindowProperty(self.window, cv2.WND_PROP_VISIBLE) < 1:
                self._closed = True
        return canvas

    def should_close(self) -> bool:
        return self._closed

    def stop(self):
        self._closed = True
        if self.headless or self._window_released:
            return
        self._window_released = True
        try:
            cv2.destroyWindow(self.window)
        except cv2.error:
            pass

    def _draw_marker(self, canvas, corners, item, hidden=None):
        color = tuple(int(channel) for channel in item["point"]["color"])
        cv2.polylines(canvas, [corners.astype(np.int32)], True, color, 2)
        point_id = str(item.get("point", {}).get("id", ""))
        if hidden and point_id in hidden:
            return
        if item.get("rvec") is None or item.get("tvec") is None:
            return

        camera_matrix = np.array([
            [float(self.width), 0.0, self.width / 2.0],
            [0.0, float(self.width), self.height / 2.0],
            [0.0, 0.0, 1.0],
        ], dtype=np.float32)
        rvec = np.array(item["rvec"], dtype=np.float32)
        tvec = np.array(item["tvec"], dtype=np.float32)
        _draw_object(
            canvas,
            item["point"].get("object", "cube"),
            rvec,
            tvec,
            camera_matrix,
            self.marker_length,
            color,
            self.route.get("root"),
            item["point"].get("transform"),
        )

    def _draw_interface(self, canvas, detection_result):
        image = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(image, "RGBA")
        draw.rectangle((0, 0, self.width, 64), fill=(14, 11, 9, 190))
        draw.text((20, 16), self.route["title"], font=self.font_title, fill=(244, 236, 227, 255))

        overlay = detection_result.get("_interaction") or {}
        game = overlay.get("game") or {}
        game_active = bool(game.get("active"))
        progress = f"{len(self.visited)} / {len(self.route['points'])}"
        score = overlay.get("score")
        if score is not None:
            progress = f"{t('hud.score')} {int(score)}    {progress}"
        if game_active:
            progress = f"{t('hud.hp')} {int(game.get('health', 0))}    {progress}"
            remaining = float(game.get("remaining") or 0)
            if remaining > 0 or game.get("status") == "lost":
                progress = f"{int(remaining)}s    {progress}"
        draw.text((self.width - 420, 20), progress, font=self.font, fill=(244, 236, 227, 255))

        active = (detection_result.get("points") or [None])[0]
        panel_top = self.height - 150
        draw.rectangle((0, panel_top, self.width, self.height), fill=(14, 11, 9, 200))
        overlay_text = str(overlay.get("text") or "")
        game = overlay.get("game") or {}
        game_active = bool(game.get("active"))
        status = str(game.get("status") or "")
        if game_active and status in {"won", "lost"} and not overlay_text:
            overlay_text = t("hud.victory") if status == "won" else t("hud.defeat")
        inventory = game.get("inventory") or [] if game_active else []
        if inventory and overlay_text:
            overlay_text = f"{overlay_text}   [{' '.join(str(item) for item in inventory)}]"
        elif inventory:
            overlay_text = t("hud.inventory", items=", ".join(str(item) for item in inventory))
        if active:
            point = active["point"]
            draw.text((20, panel_top + 16), point["title"], font=self.font, fill=(244, 236, 227, 255))
            body = overlay_text or point["task"]
            draw.text((20, panel_top + 52), body, font=self.font_small, fill=(214, 196, 176, 255))
        elif overlay_text:
            draw.text((20, panel_top + 28), overlay_text, font=self.font, fill=(244, 236, 227, 255))
        elif detection_result.get("unknown_markers"):
            draw.text(
                (20, panel_top + 28),
                t("player.unknown"),
                font=self.font,
                fill=(244, 236, 227, 255),
            )
        else:
            draw.text(
                (20, panel_top + 28),
                t("player.aim"),
                font=self.font,
                fill=(244, 236, 227, 255),
            )

        list_bottom = 108 + 26 * len(self.route["points"])
        draw.rectangle((12, 76, 280, list_bottom), fill=(14, 11, 9, 180))

        if self.show_fps:
            fps = detection_result.get("_fps", 0)
            draw.text((24, 82), f"FPS: {fps}", font=self.font_small, fill=(244, 236, 227, 255))

        y = 108
        for point in self.route["points"]:
            mark = "●" if point["id"] in self.visited else "○"
            draw.text((24, y), f"{mark}  {point['title']}", font=self.font_small, fill=(244, 236, 227, 255))
            y += 26

        return cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)


def _draw_object(canvas, kind, rvec, tvec, camera_matrix, marker_length, color, route_root=None, transform=None):
    if kind == "waver":
        _draw_waver(canvas, rvec, tvec, camera_matrix, transform)
        return
    if kind == "owl":
        _draw_owl(canvas, rvec, tvec, camera_matrix, transform)
        return
    mesh = load_model(kind, route_root)
    if mesh is not None:
        _draw_mesh(canvas, mesh, rvec, tvec, camera_matrix, transform)
        return

    half = marker_length / 2.0
    height = marker_length
    if kind == "pyramid":
        vertices = np.array([
            [-half, -half, 0.0],
            [half, -half, 0.0],
            [half, half, 0.0],
            [-half, half, 0.0],
            [0.0, 0.0, height],
        ], dtype=np.float32)
        edges = [(0, 1), (1, 2), (2, 3), (3, 0), (0, 4), (1, 4), (2, 4), (3, 4)]
    else:
        vertices = np.array([
            [-half, -half, 0.0],
            [half, -half, 0.0],
            [half, half, 0.0],
            [-half, half, 0.0],
            [-half, -half, height],
            [half, -half, height],
            [half, half, height],
            [-half, half, height],
        ], dtype=np.float32)
        edges = [
            (0, 1), (1, 2), (2, 3), (3, 0),
            (4, 5), (5, 6), (6, 7), (7, 4),
            (0, 4), (1, 5), (2, 6), (3, 7),
        ]

    vertices = apply_local_transform(vertices, transform)
    projected, _ = cv2.projectPoints(vertices, rvec, tvec, camera_matrix, np.zeros(5))
    pixels = projected.reshape(-1, 2).astype(int)
    for start, end in edges:
        cv2.line(canvas, tuple(pixels[start]), tuple(pixels[end]), color, 2, cv2.LINE_AA)


def _draw_owl(canvas, rvec, tvec, camera_matrix, transform=None):
    parts = load_owl_parts()
    yaw = _facing_yaw(rvec, tvec)
    flap = 0.48 * math.sin(time.time() * 7.0)
    body = dict(parts["body"])
    left = dict(parts["left_wing"])
    right = dict(parts["right_wing"])
    left["vertices"] = _rotate_y(left["vertices"], parts["left_pivot"], flap)
    right["vertices"] = _rotate_y(right["vertices"], parts["right_pivot"], -flap)
    body["vertices"] = _rotate_z(body["vertices"], yaw)
    left["vertices"] = _rotate_z(left["vertices"], yaw)
    right["vertices"] = _rotate_z(right["vertices"], yaw)
    _draw_mesh(canvas, body, rvec, tvec, camera_matrix, transform)
    _draw_mesh(canvas, left, rvec, tvec, camera_matrix, transform)
    _draw_mesh(canvas, right, rvec, tvec, camera_matrix, transform)


def _facing_yaw(rvec, tvec) -> float:
    rotation, _ = cv2.Rodrigues(np.array(rvec, dtype=np.float32))
    camera = -rotation.T @ np.array(tvec, dtype=np.float32).reshape(3)
    return math.atan2(float(camera[0]), -float(camera[1]))


def _rotate_y(vertices, pivot, angle):
    shifted = vertices - pivot
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    x, z = shifted[:, 0].copy(), shifted[:, 2].copy()
    shifted[:, 0] = x * cos_a + z * sin_a
    shifted[:, 2] = -x * sin_a + z * cos_a
    return (shifted + pivot).astype(np.float32)


def _rotate_z(vertices, angle):
    cos_a, sin_a = math.cos(angle), math.sin(angle)
    x, y = vertices[:, 0].copy(), vertices[:, 1].copy()
    rotated = vertices.copy()
    rotated[:, 0] = x * cos_a - y * sin_a
    rotated[:, 1] = x * sin_a + y * cos_a
    return rotated.astype(np.float32)


def _draw_waver(canvas, rvec, tvec, camera_matrix, transform=None):
    model = load_waver()
    phase = time.time() * 6.0
    lift = 0.95 + 0.25 * math.sin(phase)
    flap = 0.85 * math.sin(phase * 2.0)
    arm = dict(model["arm"])
    arm["vertices"] = _swing_arm(model["arm"]["vertices"], model["shoulder"], lift, flap)
    _draw_mesh(canvas, model["body"], rvec, tvec, camera_matrix, transform)
    _draw_mesh(canvas, arm, rvec, tvec, camera_matrix, transform)


def _swing_arm(vertices, shoulder, lift, flap):
    shifted = vertices - shoulder
    cos_l, sin_l = math.cos(lift), math.sin(lift)
    x, z = shifted[:, 0].copy(), shifted[:, 2].copy()
    shifted[:, 0] = x * cos_l + z * sin_l
    shifted[:, 2] = -x * sin_l + z * cos_l
    cos_f, sin_f = math.cos(flap), math.sin(flap)
    x, y = shifted[:, 0].copy(), shifted[:, 1].copy()
    shifted[:, 0] = x * cos_f - y * sin_f
    shifted[:, 1] = x * sin_f + y * cos_f
    return (shifted + shoulder).astype(np.float32)


def _draw_mesh(canvas, mesh, rvec, tvec, camera_matrix, transform=None):
    vertices = apply_local_transform(np.array(mesh["vertices"], dtype=np.float32), transform)
    rotation, _ = cv2.Rodrigues(rvec)
    camera_points = (rotation @ vertices.T).T + np.array(tvec, dtype=np.float32).reshape(1, 3)
    projected, _ = cv2.projectPoints(vertices, rvec, tvec, camera_matrix, np.zeros(5))
    pixels = projected.reshape(-1, 2)

    triangles = []
    for a, b, c, color, glow in mesh["faces"]:
        depth = float(camera_points[a, 2] + camera_points[b, 2] + camera_points[c, 2])
        if depth <= 0:
            continue
        triangles.append((depth, a, b, c, color, glow))
    triangles.sort(key=lambda item: -item[0])

    glow_layer = np.zeros_like(canvas)
    glow_drawn = False
    for _depth, a, b, c, color, glow in triangles:
        poly = np.array([pixels[a], pixels[b], pixels[c]], dtype=np.int32)
        if glow:
            center = poly.mean(axis=0)
            halo = (poly + (poly - center) * 0.7).astype(np.int32)
            cv2.fillConvexPoly(glow_layer, halo, (255, 190, 60), lineType=cv2.LINE_AA)
            cv2.fillConvexPoly(canvas, poly, color, lineType=cv2.LINE_AA)
            glow_drawn = True
        else:
            cv2.fillConvexPoly(canvas, poly, color, lineType=cv2.LINE_AA)
    if glow_drawn:
        cv2.addWeighted(glow_layer, 0.75, canvas, 1.0, 0, canvas)


def _load_font(size: int):
    candidates = [
        Path(r"C:\Windows\Fonts\segoeui.ttf"),
        Path(r"C:\Windows\Fonts\arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for path in candidates:
        if path.is_file():
            return ImageFont.truetype(str(path), size)
    return ImageFont.load_default()
