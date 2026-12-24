"""Phase 3: runtime tick, adapters, exclusive capture. No live camera."""

from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np

from detectors.marker_detector import MarkerDetector
from renderers.excursion_renderer import ExcursionRenderer
from runtime.adapters import DetectorAdapter, RendererAdapter, SourceAdapter, adapt_detector, adapt_renderer, adapt_source
from runtime.engine import RuntimeEngine, create_runtime
from runtime.session import CaptureBusyError, CaptureSession
from sources.image_source import ImageSource

ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "routes" / "demo_museum.yaml"
FRAME = ROOT / "routes" / "markers" / "demo_frame.png"


class AdapterTests(unittest.TestCase):
    def test_source_adapter_reads_image(self) -> None:
        adapter = adapt_source(image=str(FRAME))
        self.assertIsInstance(adapter, SourceAdapter)
        self.assertIsInstance(adapter.inner, ImageSource)
        frame = adapter.read()
        self.assertIsInstance(frame, np.ndarray)
        adapter.stop()

    def test_detector_adapter_wraps_marker_detector(self) -> None:
        adapter = adapt_detector(str(ROUTE))
        self.assertIsInstance(adapter.inner, MarkerDetector)
        frame = ImageSource(str(FRAME)).read()
        result = adapter.detect(frame)
        self.assertIn("points", result)

    def test_renderer_is_headless(self) -> None:
        adapter = adapt_renderer(str(ROUTE))
        self.assertIsInstance(adapter.inner, ExcursionRenderer)
        self.assertTrue(adapter.inner.headless)
        adapter.stop()


class RuntimeTests(unittest.TestCase):
    def test_start_tick_stop_without_pyside(self) -> None:
        engine, route = create_runtime(str(ROUTE), image=str(FRAME), owner="test-a")
        self.assertTrue(route["title"])
        engine.start()
        self.assertTrue(engine.is_running())
        frame = engine.tick()
        self.assertIsInstance(frame, np.ndarray)
        self.assertEqual(frame.shape[0], 720)
        self.assertEqual(frame.shape[1], 1280)
        engine.stop()
        self.assertFalse(engine.is_running())
        self.assertIsNone(engine.tick())

    def test_tick_before_start_returns_none(self) -> None:
        engine, _route = create_runtime(str(ROUTE), image=str(FRAME), owner="test-b")
        self.assertIsNone(engine.tick())
        engine.stop()

    def test_exclusive_capture(self) -> None:
        session = CaptureSession()
        first = RuntimeEngine(
            adapt_source(image=str(FRAME)),
            adapt_detector(str(ROUTE)),
            adapt_renderer(str(ROUTE)),
            owner="first",
            session=session,
        )
        second = RuntimeEngine(
            adapt_source(image=str(FRAME)),
            adapt_detector(str(ROUTE)),
            adapt_renderer(str(ROUTE)),
            owner="second",
            session=session,
        )
        first.start()
        with self.assertRaises(CaptureBusyError):
            second.start()
        first.stop()
        second.start()
        self.assertTrue(second.is_running())
        second.stop()

    def test_stop_releases_even_after_error(self) -> None:
        session = CaptureSession()
        engine = RuntimeEngine(
            adapt_source(image=str(FRAME)),
            adapt_detector(str(ROUTE)),
            adapt_renderer(str(ROUTE)),
            owner="err",
            session=session,
        )
        engine.start()
        engine._source.read = lambda: None  # type: ignore[method-assign]
        self.assertIsNone(engine.tick())
        self.assertFalse(engine.is_running())
        self.assertFalse(session.busy())


if __name__ == "__main__":
    unittest.main()
