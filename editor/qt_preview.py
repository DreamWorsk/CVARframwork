"""In-process Qt Preview. Runtime stays free of PySide6."""

from __future__ import annotations

from threading import Lock

import cv2
import numpy as np
from PySide6.QtCore import QObject, QThread, Signal
from PySide6.QtGui import QImage

from runtime.engine import RuntimeEngine, create_runtime
from runtime.session import capture_busy


def bgr_to_qimage(frame: np.ndarray) -> QImage:
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    height, width, channels = rgb.shape
    image = QImage(rgb.data, width, height, channels * width, QImage.Format.Format_RGB888)
    return image.copy()


class QtFrameSink:
    """FrameSink adapter. Stores the latest frame; GUI pulls it on the UI thread."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._image: QImage | None = None
        self._closed = False
        self.last_error: str | None = None

    def present(self, frame: np.ndarray) -> bool:
        if self._closed:
            return False
        if frame is None:
            self.last_error = "Sink received no frame"
            return False
        try:
            image = bgr_to_qimage(frame)
        except Exception as error:
            self.last_error = str(error)
            return False
        with self._lock:
            self._image = image
        return True

    def take(self) -> QImage | None:
        with self._lock:
            return self._image

    def close(self) -> None:
        self._closed = True
        with self._lock:
            self._image = None


class PreviewThread(QThread):
    failed = Signal(str)
    started_ok = Signal()
    stopped = Signal()

    def __init__(
        self,
        route_path: str,
        sink: QtFrameSink,
        *,
        camera: int = 0,
        image: str = "",
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._route_path = route_path
        self._sink = sink
        self._camera = camera
        self._image = image
        self._stop = False
        self.engine: RuntimeEngine | None = None
        self.diagnostics: dict = {}

    def request_stop(self) -> None:
        self._stop = True

    def run(self) -> None:
        engine = None
        try:
            engine, _route = create_runtime(
                self._route_path,
                camera=self._camera,
                image=self._image,
                owner="qt-preview",
            )
            self.engine = engine
            engine.start()
            self.started_ok.emit()
            while not self._stop and engine.is_running():
                frame = engine.tick()
                self.diagnostics = engine.diagnostics()
                if frame is None:
                    self.failed.emit(engine.last_error or "No video frame")
                    break
                if not self._sink.present(frame):
                    self.failed.emit(self._sink.last_error or "Sink error")
                    break
        except Exception as error:
            self.failed.emit(str(error))
        finally:
            if engine is not None:
                try:
                    engine.stop()
                except Exception:
                    pass
            self.engine = None
            self.stopped.emit()


class PreviewSession(QObject):
    state_changed = Signal(str)
    failed = Signal(str)
    diagnostics = Signal(dict)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.sink = QtFrameSink()
        self._thread: PreviewThread | None = None
        self._state = "ready"

    @property
    def state(self) -> str:
        return self._state

    def is_running(self) -> bool:
        return self._state in {"starting", "running", "stopping"}

    def engine(self) -> RuntimeEngine | None:
        if self._thread is None:
            return None
        return self._thread.engine

    def start(self, route_path: str, *, camera: int = 0, image: str = "") -> None:
        if self.is_running():
            self.failed.emit("Preview is already running.")
            return
        if capture_busy():
            self.failed.emit("Camera is already in use.")
            return
        self.sink.close()
        self.sink = QtFrameSink()
        self._set_state("starting")
        thread = PreviewThread(route_path, self.sink, camera=camera, image=image, parent=self)
        thread.started_ok.connect(self._on_started)
        thread.failed.connect(self._on_failed)
        thread.stopped.connect(self._on_stopped)
        self._thread = thread
        thread.start()

    def stop(self, wait: bool = True) -> None:
        thread = self._thread
        if thread is None:
            self._set_state("ready")
            return
        self._set_state("stopping")
        thread.request_stop()
        if wait:
            thread.wait(8000)
            if thread.isRunning():
                thread.terminate()
                thread.wait(2000)
            self.sink.close()
            self._thread = None
            self._set_state("ready")

    def handle_click(self, x: int, y: int) -> None:
        engine = self.engine()
        if engine is not None:
            engine.handle_click(x, y)

    def poll_diagnostics(self) -> dict:
        if self._thread is not None:
            data = dict(self._thread.diagnostics or {})
            if data:
                self.diagnostics.emit(data)
            return data
        return {"runtime": "stopped", "camera": "idle", "tracking": "lost", "fps": 0, "error": None}

    def _on_started(self) -> None:
        if self._state == "starting":
            self._set_state("running")

    def _on_failed(self, message: str) -> None:
        self._set_state("error")
        self.failed.emit(message)

    def _on_stopped(self) -> None:
        if self.sender() is not self._thread:
            return
        if self._state != "error":
            self._set_state("ready")

    def _set_state(self, state: str) -> None:
        self._state = state
        self.state_changed.emit(state)
