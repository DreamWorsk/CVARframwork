"""Managed AR tick. Uses existing pipeline pieces. No UI toolkit."""

from __future__ import annotations

import threading
import time
from typing import Any

import cv2
import numpy as np

from framework.route import load_route, resolve_route_file
from game.serializer import definition_from_route
from game.state import GameSession
from interaction.engine import InteractionEngine
from interaction.schema import EventType, InteractionEvent
from runtime.adapters import RendererAdapter, SourceAdapter, adapt_detector, adapt_renderer, adapt_source
from runtime.scene_state import RuntimeSceneState
from runtime.session import SESSION, CaptureSession


class RuntimeEngine:
    """start() / tick() / stop(). Safe to import without PySide6."""

    def __init__(
        self,
        source: SourceAdapter,
        detector: Any,
        renderer: RendererAdapter,
        *,
        owner: str = "runtime",
        session: CaptureSession | None = None,
        interaction: InteractionEngine | None = None,
        scene: RuntimeSceneState | None = None,
        game: GameSession | None = None,
    ) -> None:
        self._source = source
        self._detector = detector
        self._renderer = renderer
        self._owner = owner
        self._session = session or SESSION
        self.interaction = interaction
        self.scene = scene
        self.game = game
        if self.interaction is not None and self.scene is not None:
            self.interaction.bind_scene(self.scene)
        if self.interaction is not None and self.game is not None:
            self.interaction.bind_game(self.game)
        self._click_lock = threading.Lock()
        self._running = False
        self.last_error: str | None = None
        self.last_detection: dict | None = None
        self._fps = 0
        self._frames = 0
        self._fps_t0 = time.time()
        self._last_tick_t: float | None = None
        self._prev_targets: set[str] = set()
        self._pending_clicks: list[str] = []
        self._click_targets: list[tuple[str, np.ndarray]] = []

    @property
    def running(self) -> bool:
        return self._running

    def is_running(self) -> bool:
        return self._running

    def start(self) -> None:
        if self._running:
            return
        self._session.acquire(self._owner)
        self.last_error = None
        try:
            from framework.applog import get_logger

            get_logger().info("runtime start owner=%s", self._owner)
        except Exception:
            pass
        if self.scene is not None:
            self.scene.reset()
        if self.game is not None:
            self.game.reset()
        self._running = True
        self._frames = 0
        self._fps_t0 = time.time()
        self._last_tick_t = None
        self._prev_targets = set()
        self._pending_clicks = []
        self._click_targets = []
        if self.interaction is not None:
            self.interaction.start()

    def tick(self) -> np.ndarray | None:
        if not self._running:
            return None
        try:
            frame = self._source.read()
            if frame is None:
                self.last_error = "No video frame"
                self.stop()
                return None
            detection = self._detector.detect(frame)
            self._frames += 1
            now = time.time()
            if now - self._fps_t0 >= 1.0:
                self._fps = self._frames
                self._frames = 0
                self._fps_t0 = now
            detection["_fps"] = self._fps
            self._dispatch_interaction(detection, frame, now)
            self._apply_scene(detection)
            self.last_detection = detection
            return self._renderer.render(frame, detection)
        except Exception as error:
            self.last_error = str(error)
            self.stop()
            raise

    def handle_click(self, x: int, y: int) -> str | None:
        """Queue On Object Clicked from a 2D hit-test. Safe to call from the window sink."""
        target = self._hit_test(float(x), float(y))
        if target:
            with self._click_lock:
                self._pending_clicks.append(target)
        return target

    def _dispatch_interaction(self, detection: dict, frame: np.ndarray, now: float) -> None:
        targets = {
            str(item.get("point", {}).get("id", ""))
            for item in detection.get("points") or []
            if item.get("point")
        }
        targets.discard("")
        self._store_click_targets(detection, frame)
        logic = self.interaction
        if logic is None or not logic.running:
            self._prev_targets = targets
            return
        dt = 0.0 if self._last_tick_t is None else max(0.0, now - self._last_tick_t)
        self._last_tick_t = now
        logic.world.detected = set(targets)
        for target in sorted(targets - self._prev_targets):
            logic.process_event(InteractionEvent(type=EventType.ON_TARGET_DETECTED, target=target))
        for target in sorted(self._prev_targets - targets):
            logic.process_event(InteractionEvent(type=EventType.ON_TARGET_LOST, target=target))
        with self._click_lock:
            clicks = list(self._pending_clicks)
            self._pending_clicks.clear()
        for target in clicks:
            logic.process_event(InteractionEvent(type=EventType.ON_OBJECT_CLICKED, target=target))
        logic.update(dt, detected=targets)
        logic.notify_detected(targets)
        detection["_interaction"] = logic.view()
        self._prev_targets = targets

    def _store_click_targets(self, detection: dict, frame: np.ndarray) -> None:
        source_h, source_w = frame.shape[:2]
        inner = getattr(self._renderer, "inner", None)
        out_w = int(getattr(inner, "width", source_w) or source_w)
        out_h = int(getattr(inner, "height", source_h) or source_h)
        scale_x = out_w / float(source_w or 1)
        scale_y = out_h / float(source_h or 1)
        targets: list[tuple[str, np.ndarray]] = []
        for item in detection.get("points") or []:
            point = item.get("point") or {}
            target_id = str(point.get("id", "") or "")
            corners = np.array(item.get("corners") or [], dtype=np.float32)
            if not target_id or corners.size != 8:
                continue
            scaled = corners.reshape(4, 2).copy()
            scaled[:, 0] *= scale_x
            scaled[:, 1] *= scale_y
            targets.append((target_id, scaled))
        self._click_targets = targets

    def _hit_test(self, x: float, y: float) -> str | None:
        point = (float(x), float(y))
        for target_id, corners in self._click_targets:
            inside = cv2.pointPolygonTest(corners.astype(np.float32), point, False)
            if inside >= 0:
                return target_id
        return None

    def diagnostics(self) -> dict:
        detection = self.last_detection or {}
        points = detection.get("points") or []
        if self.last_error == "No video frame":
            camera = "unavailable"
        elif self._running:
            camera = "connected"
        else:
            camera = "idle"
        return {
            "runtime": "running" if self._running else "stopped",
            "camera": camera,
            "tracking": "active" if points else "lost",
            "fps": int(self._fps),
            "error": self.last_error,
        }

    def _apply_scene(self, detection: dict) -> None:
        if self.scene is None:
            return
        hidden: list[str] = []
        for item in detection.get("points") or []:
            point = dict(item.get("point") or {})
            state = self.scene.objects.get(str(point.get("id", "") or ""))
            if state is not None:
                point["transform"] = dict(state.transform)
                if not state.visible:
                    hidden.append(state.id)
            item["point"] = point
        overlay = dict(detection.get("_interaction") or {})
        overlay["hidden"] = hidden
        detection["_interaction"] = overlay
        detection["_scene"] = self.scene.snapshot()

    def stop(self) -> None:
        was_running = self._running
        self._running = False
        try:
            from framework.applog import get_logger

            get_logger().info("runtime stop owner=%s", self._owner)
        except Exception:
            pass
        if self.scene is not None:
            self.scene.reset()
        if self.game is not None:
            self.game.reset()
        if self.interaction is not None:
            try:
                self.interaction.stop()
            except Exception:
                pass
        try:
            self._source.stop()
        except Exception:
            pass
        try:
            self._renderer.stop()
        except Exception:
            pass
        if was_running or self._session.owner == self._owner:
            self._session.release(self._owner)


def create_runtime(
    route_path: str,
    *,
    camera: int = 0,
    image: str = "",
    ip: str = "",
    width: int = 1280,
    height: int = 720,
    owner: str = "runtime",
) -> tuple[RuntimeEngine, dict]:
    from framework.paths import resolve_existing

    route_file = str(resolve_route_file(resolve_existing(route_path)))
    route = load_route(route_file)
    detector = adapt_detector(route_file)
    renderer = adapt_renderer(route_file, width=width, height=height)
    source = adapt_source(camera=camera, image=image, ip=ip, width=width, height=height)
    interaction = InteractionEngine.from_route(route)
    scene = RuntimeSceneState.from_route(route)
    game = GameSession(definition_from_route(route))
    engine = RuntimeEngine(
        source,
        detector,
        renderer,
        owner=owner,
        interaction=interaction,
        scene=scene,
        game=game,
    )
    return engine, route
