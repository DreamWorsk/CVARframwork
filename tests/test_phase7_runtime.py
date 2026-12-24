"""Phase 7: runtime scene state, transform, Qt preview sink. No second engine."""

from __future__ import annotations

import ast
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

from framework.route import is_identity_transform, load_route, save_route
from framework.transform import apply_local_transform, clamp_transform
from interaction.actions import ActionExecutor, WorldState
from interaction.engine import InteractionEngine
from interaction.schema import Action, ActionType, EventType, InteractionEvent, VariableDef
from interaction.variables import VariableStore
from runtime.engine import RuntimeEngine, create_runtime
from runtime.scene_state import RuntimeSceneState
from runtime.session import CaptureSession, capture_busy
from runtime.adapters import adapt_detector, adapt_renderer, adapt_source

ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "routes" / "demo_museum.yaml"
FRAME = ROOT / "routes" / "markers" / "demo_frame.png"


class SceneStateTests(unittest.TestCase):
    def test_old_yaml_identity_transform(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.yaml"
            save_route(path, "Plain", [{"id": "a", "marker_id": 0, "title": "A", "object": "cube"}])
            route = load_route(path)
            scene = RuntimeSceneState.from_route(route)
            self.assertTrue(is_identity_transform(scene.objects["a"].transform))

    def test_yaml_transform_loads(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.yaml"
            save_route(
                path,
                "Moved",
                [{
                    "id": "a",
                    "marker_id": 0,
                    "title": "A",
                    "object": "cube",
                    "transform": {
                        "position": [0.0, 0.0, 0.04],
                        "rotation": [0.0, 0.0, 15.0],
                        "scale": [1.0, 1.0, 1.2],
                    },
                }],
            )
            scene = RuntimeSceneState.from_route(load_route(path))
            self.assertAlmostEqual(scene.objects["a"].transform["position"][2], 0.04)
            self.assertAlmostEqual(scene.objects["a"].transform["rotation"][2], 15.0)

    def test_reset_clears_runtime_changes(self) -> None:
        scene = RuntimeSceneState.from_route(load_route(ROUTE))
        scene.set_visible("entrance", False)
        scene.set_position("entrance", [0.1, 0.0, 0.0])
        scene.reset()
        self.assertTrue(scene.objects["entrance"].visible)
        self.assertTrue(is_identity_transform(scene.objects["entrance"].transform))


class TransformTests(unittest.TestCase):
    def test_identity_leaves_vertices(self) -> None:
        vertices = np.array([[0.01, 0.0, 0.08]], dtype=np.float32)
        out = apply_local_transform(vertices, None)
        np.testing.assert_allclose(out, vertices, atol=1e-6)

    def test_local_then_marker_pose_order(self) -> None:
        vertices = np.array([[0.03, 0.0, 0.08]], dtype=np.float32)
        local = apply_local_transform(
            vertices,
            {"position": [0.0, 0.0, 0.02], "rotation": [0.0, 0.0, 0.0], "scale": [1.0, 1.0, 1.0]},
        )
        self.assertAlmostEqual(float(local[0, 2]), 0.10, places=5)
        rvec = np.zeros(3, dtype=np.float32)
        tvec = np.array([0.0, 0.0, 1.0], dtype=np.float32)
        import cv2

        camera = np.array([[800.0, 0.0, 400.0], [0.0, 800.0, 300.0], [0.0, 0.0, 1.0]], dtype=np.float32)
        projected, _ = cv2.projectPoints(local, rvec, tvec, camera, np.zeros(5))
        baseline, _ = cv2.projectPoints(vertices, rvec, tvec, camera, np.zeros(5))
        self.assertFalse(np.allclose(projected, baseline))

    def test_clamp_rejects_unbounded_values(self) -> None:
        clamped = clamp_transform({"position": [99.0, 0.0, 0.0], "rotation": [0, 0, 0], "scale": [0.0, 1, 1]})
        self.assertEqual(clamped["position"][0], 5.0)
        self.assertGreaterEqual(clamped["scale"][0], 0.05)


class InteractionStateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.scene = RuntimeSceneState.from_route(load_route(ROUTE))
        self.world = WorldState(
            variables=VariableStore([VariableDef("score", "int", 0)]),
            known_targets=set(self.scene.objects),
            scene=self.scene,
        )
        self.executor = ActionExecutor(self.world)

    def test_hide_and_show(self) -> None:
        hide = self.executor.execute_one(Action(type=ActionType.HIDE_OBJECT, target="entrance"))
        self.assertTrue(hide.ok)
        self.assertFalse(self.scene.objects["entrance"].visible)
        show = self.executor.execute_one(Action(type=ActionType.SHOW_OBJECT, target="entrance"))
        self.assertTrue(show.ok)
        self.assertTrue(self.scene.objects["entrance"].visible)

    def test_move_and_rotate_change_scene(self) -> None:
        move = Action.from_dict({
            "type": "move_object",
            "target": "entrance",
            "position": [0.02, 0.0, 0.01],
        })
        rotate = Action.from_dict({
            "type": "rotate_object",
            "target": "entrance",
            "rotation": [0.0, 0.0, 20.0],
        })
        self.assertTrue(self.executor.execute_one(move).ok)
        self.assertTrue(self.executor.execute_one(rotate).ok)
        self.assertAlmostEqual(self.scene.objects["entrance"].transform["position"][0], 0.02)
        self.assertAlmostEqual(self.scene.objects["entrance"].transform["rotation"][2], 20.0)

    def test_unavailable_actions_stay_unavailable(self) -> None:
        for kind in (ActionType.PLAY_ANIMATION, ActionType.PLAY_SOUND, ActionType.CHANGE_MATERIAL, ActionType.LOAD_SCENE):
            result = self.executor.execute_one(Action(type=kind, target="entrance"))
            self.assertEqual(result.status, "unavailable")

    def test_move_unknown_object_errors(self) -> None:
        action = Action.from_dict({"type": "move_object", "target": "missing", "position": [0, 0, 0]})
        result = self.executor.execute_one(action)
        self.assertEqual(result.status, "error")


class RuntimeRestartTests(unittest.TestCase):
    def test_restart_reinitializes_scene(self) -> None:
        engine, _route = create_runtime(str(ROUTE), image=str(FRAME), owner="phase7-restart")
        engine.start()
        engine.scene.set_visible("entrance", False)
        engine.tick()
        engine.stop()
        self.assertTrue(engine.scene.objects["entrance"].visible)
        engine.start()
        self.assertTrue(engine.scene.objects["entrance"].visible)
        frame = engine.tick()
        self.assertIsInstance(frame, np.ndarray)
        engine.stop()

    def test_runtime_core_has_no_pyside(self) -> None:
        for folder in ("runtime", "interaction", "framework", "renderers"):
            for path in (ROOT / folder).rglob("*.py"):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            self.assertFalse(alias.name.startswith("PySide6"), path)
                    if isinstance(node, ast.ImportFrom) and node.module:
                        self.assertFalse(node.module.startswith("PySide6"), path)


class SinkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_qt_sink_accepts_frame(self) -> None:
        from editor.qt_preview import QtFrameSink

        sink = QtFrameSink()
        frame = np.zeros((48, 64, 3), dtype=np.uint8)
        frame[:] = (10, 20, 30)
        self.assertTrue(sink.present(frame))
        image = sink.take()
        self.assertIsNotNone(image)
        self.assertEqual(image.width(), 64)
        sink.close()
        self.assertFalse(sink.present(frame))

    def test_missing_frame_is_sink_error(self) -> None:
        from editor.qt_preview import QtFrameSink

        sink = QtFrameSink()
        self.assertFalse(sink.present(None))
        self.assertTrue(sink.last_error)


class PreviewSessionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_preview_uses_image_source_and_restarts(self) -> None:
        from editor.qt_preview import PreviewSession

        session = PreviewSession()
        session.start(str(ROUTE), image=str(FRAME))
        deadline = time.time() + 8
        while session.sink.take() is None and time.time() < deadline:
            self.app.processEvents()
            time.sleep(0.02)
        self.assertIsNotNone(session.sink.take(), "Qt preview produced no frame")
        session.start(str(ROUTE), image=str(FRAME))
        self.assertTrue(session.is_running())
        session.stop(wait=True)
        self.assertFalse(session.is_running())
        self.assertFalse(capture_busy())
        session.start(str(ROUTE), image=str(FRAME))
        deadline = time.time() + 8
        while session.sink.take() is None and time.time() < deadline:
            self.app.processEvents()
            time.sleep(0.02)
        self.assertIsNotNone(session.sink.take())
        session.stop(wait=True)
        self.assertFalse(capture_busy())

    def test_preview_thread_does_not_touch_widgets(self) -> None:
        text = (ROOT / "editor" / "qt_preview.py").read_text(encoding="utf-8")
        self.assertNotIn("QWidget", text)
        self.assertNotIn("QLabel", text)
        self.assertNotIn("QMainWindow", text)

    def test_main_window_close_stops_preview(self) -> None:
        from editor.theme import apply_theme
        from editor.main_window import MainWindow

        apply_theme(self.app)
        window = MainWindow()
        window.source_box.setCurrentIndex(window.source_box.findData("image"))
        window.start_player()
        deadline = time.time() + 8
        while window.preview.sink.take() is None and time.time() < deadline:
            self.app.processEvents()
            time.sleep(0.02)
        window.close()
        self.app.processEvents()
        self.assertFalse(window.preview.is_running())
        self.assertFalse(capture_busy())

    def test_preview_stays_inside_editor_and_player(self) -> None:
        from editor.theme import apply_theme
        from editor.main_window import MainWindow
        from player_gui import PlayerWindow

        apply_theme(self.app)
        editor = MainWindow()
        player = None
        try:
            editor.resize(1320, 820)
            editor.show()
            self.app.processEvents()
            editor_label = editor.preview_label.width()
            editor_window = editor.width()
            editor.source_box.setCurrentIndex(editor.source_box.findData("image"))
            editor.start_player()
            deadline = time.time() + 2.0
            while time.time() < deadline:
                self.app.processEvents()
                editor._pull_preview()
                time.sleep(0.03)
            pixmap = editor.preview_label.pixmap()
            self.assertIsNotNone(pixmap)
            self.assertFalse(pixmap.isNull())
            from framework.i18n import t

            self.assertIn(t("diag.tracking.active"), editor.preview_diag.text())
            self.assertLessEqual(editor.preview_label.width(), editor_label + 2)
            self.assertLessEqual(pixmap.width(), editor.preview_label.width())
            self.assertEqual(editor.width(), editor_window)
            editor.stop_player()
            editor.close()
            self.app.processEvents()

            player = PlayerWindow(route=str(ROUTE), image=str(FRAME))
            player.resize(1100, 720)
            player.show()
            self.app.processEvents()
            player_window = player.width()
            player_view = player.view.width()
            player.start()
            deadline = time.time() + 2.0
            while time.time() < deadline:
                self.app.processEvents()
                player._pull()
                time.sleep(0.03)
            player_pix = player.view.pixmap()
            self.assertIsNotNone(player_pix)
            self.assertFalse(player_pix.isNull())
            self.assertLessEqual(player.view.width(), player_view + 2)
            self.assertLessEqual(player_pix.width(), player.view.width())
            self.assertEqual(player.width(), player_window)
        finally:
            if editor.preview.is_running():
                editor.stop_player()
            editor.close()
            if player is not None:
                if player.preview.is_running():
                    player.stop()
                player.close()
            self.app.processEvents()
        self.assertFalse(capture_busy())


class CompatibilityTests(unittest.TestCase):
    def test_cli_player_module_imports(self) -> None:
        import player

        self.assertTrue(callable(player.main))

    def test_demo_yaml_still_loads(self) -> None:
        route = load_route(ROUTE)
        self.assertEqual(route["points"][0]["id"], "entrance")
        self.assertIn("interactions", route.get("extras") or {})


if __name__ == "__main__":
    unittest.main()
