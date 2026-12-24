"""Thin wrappers around existing camera, detector and renderer classes."""

from __future__ import annotations

from framework.core import IDetector, IRenderer, IVideoSource
from sources.camera import CameraSource
from sources.image_source import ImageSource
from sources.ip_camera import IPCameraSource
from detectors.marker_detector import MarkerDetector
from renderers.excursion_renderer import ExcursionRenderer


class SourceAdapter:
    """Frame grab only. No AR, no UI."""

    def __init__(self, inner: IVideoSource) -> None:
        self.inner = inner

    def read(self):
        return self.inner.read()

    def stop(self) -> None:
        self.inner.stop()


class DetectorAdapter:
    def __init__(self, inner: IDetector) -> None:
        self.inner = inner

    def detect(self, frame) -> dict:
        result = self.inner.detect(frame)
        if not isinstance(result, dict):
            return {"valid": False, "points": [], "unknown_markers": []}
        return result


class RendererAdapter:
    """Uses the existing excursion renderer in headless mode (no OpenCV window)."""

    def __init__(self, inner: IRenderer) -> None:
        self.inner = inner
        if hasattr(inner, "headless"):
            inner.headless = True

    def render(self, frame, detection_result: dict):
        return self.inner.render(frame, detection_result)

    def stop(self) -> None:
        if hasattr(self.inner, "stop"):
            self.inner.stop()


def adapt_source(*, camera: int | None = 0, image: str = "", ip: str = "", width: int = 1280, height: int = 720) -> SourceAdapter:
    if image:
        source: IVideoSource = ImageSource(image, width=width, height=height)
    elif ip:
        source = IPCameraSource(ip, width=width, height=height)
    else:
        camera_source = CameraSource(device_id=int(camera or 0), width=width, height=height)
        camera_source._ensure_opened()
        source = camera_source
    return SourceAdapter(source)


def adapt_detector(route_path: str) -> DetectorAdapter:
    return DetectorAdapter(MarkerDetector(route_path))


def adapt_renderer(route_path: str, *, width: int = 1280, height: int = 720) -> RendererAdapter:
    return RendererAdapter(
        ExcursionRenderer(route_path, width=width, height=height, headless=True)
    )
