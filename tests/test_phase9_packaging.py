"""Phase 9: paths, export, spec files. EXE checks run when dist/ exists."""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from framework.package import export_package, missing_assets
from framework.paths import (
    application_path,
    demo_route_path,
    is_frozen,
    log_dir,
    resolve_existing,
    resource_path,
    source_root,
)
from framework.route import load_route
from renderers.obj_mesh import load_model, resolve_model

ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "routes" / "demo_museum.yaml"
FRAME = ROOT / "routes" / "markers" / "demo_frame.png"
EDITOR_EXE = ROOT / "dist" / "ARStudio" / "ARStudio.exe"
PLAYER_EXE = ROOT / "dist" / "ARStudioPlayer" / "ARStudioPlayer.exe"
PORTABLE = ROOT / "dist" / "ARStudio_Portable"


class PathTests(unittest.TestCase):
    def test_source_layout_is_not_frozen(self) -> None:
        self.assertFalse(is_frozen())
        self.assertEqual(application_path(), source_root())
        self.assertTrue(resource_path("models", "owl.ply").is_file())
        self.assertTrue(demo_route_path().is_file())

    def test_relative_route_resolves_from_repo(self) -> None:
        resolved = resolve_existing("routes/demo_museum.yaml")
        self.assertTrue(resolved.is_file())
        route = load_route("routes/demo_museum.yaml")
        self.assertEqual(route["points"][0]["id"], "entrance")

    def test_log_dir_is_writable_and_not_meipass(self) -> None:
        folder = log_dir()
        probe = folder / "phase9_probe.txt"
        probe.write_text("ok", encoding="utf-8")
        self.assertTrue(probe.is_file())
        probe.unlink()
        meipass = getattr(__import__("sys"), "_MEIPASS", None)
        if meipass:
            self.assertFalse(str(folder).startswith(str(meipass)))

    def test_source_logs_are_not_treated_as_portable(self) -> None:
        from framework.paths import is_portable

        self.assertFalse(is_portable())
        self.assertEqual(log_dir(), source_root() / "logs")


class ResourceTests(unittest.TestCase):
    def test_obj_and_ply_load(self) -> None:
        owl = resolve_model("owl")
        stone = resolve_model("hearthstone")
        self.assertIsNotNone(owl)
        self.assertIsNotNone(stone)
        self.assertIsNotNone(load_model("owl"))
        self.assertIsNotNone(load_model("hearthstone"))

    def test_missing_asset_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.yaml"
            path.write_text(
                "title: Broken\npoints:\n- id: a\n  marker_id: 0\n  title: A\n  object: models/missing.obj\n",
                encoding="utf-8",
            )
            missing = missing_assets(path)
            self.assertTrue(missing)

    def test_cyrillic_and_spaces_in_path(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "проект тест"
            dest.mkdir()
            target = dest / "demo_museum.yaml"
            target.write_text(ROUTE.read_text(encoding="utf-8"), encoding="utf-8")
            route = load_route(target)
            self.assertEqual(route["title"], "Показательный маршрут")


class ExportTests(unittest.TestCase):
    def test_export_keeps_game_and_interactions(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            packed = export_package(ROUTE, folder, "python", ROOT / "player.py")
            raw = (packed / "route.yaml").read_text(encoding="utf-8")
            self.assertIn("interactions:", raw)
            self.assertIn("game:", raw)
            self.assertTrue((packed / "play.bat").is_file())
            loaded = load_route(packed)
            self.assertIn("game", loaded.get("extras") or {})
            self.assertIn("interactions", loaded.get("extras") or {})

    def test_exported_project_runs_in_runtime(self) -> None:
        from runtime.engine import create_runtime

        with tempfile.TemporaryDirectory() as folder:
            packed = export_package(ROUTE, folder, "python", ROOT / "player.py")
            engine, _route = create_runtime(str(packed / "route.yaml"), image=str(FRAME), owner="phase9-export")
            engine.start()
            frame = engine.tick()
            engine.stop()
            self.assertIsNotNone(frame)


class BuildFileTests(unittest.TestCase):
    def test_spec_and_build_script_exist(self) -> None:
        self.assertTrue((ROOT / "build" / "editor.spec").is_file())
        self.assertTrue((ROOT / "build" / "player.spec").is_file())
        self.assertTrue((ROOT / "build" / "build_windows.py").is_file())
        self.assertTrue((ROOT / "THIRD_PARTY_LICENSES.md").is_file())

    def test_specs_have_no_hardcoded_user_paths(self) -> None:
        for name in ("editor.spec", "player.spec"):
            text = (ROOT / "build" / name).read_text(encoding="utf-8")
            self.assertNotIn("C:\\\\Users", text)
            self.assertNotIn("qwqae", text)
            self.assertIn("COLLECT", text)
            self.assertIn("exclude_binaries=True", text)

    def test_opencv_aruco_available(self) -> None:
        import cv2

        self.assertTrue(hasattr(cv2, "aruco"))
        self.assertTrue(hasattr(cv2.aruco, "DICT_4X4_50"))
        dictionary = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50)
        self.assertIsNotNone(dictionary)


@unittest.skipUnless(EDITOR_EXE.is_file() and PLAYER_EXE.is_file(), "frozen build is not present")
class FrozenBuildTests(unittest.TestCase):
    def test_editor_self_test(self) -> None:
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        result = subprocess.run(
            [str(EDITOR_EXE), "--self-test"],
            cwd=str(EDITOR_EXE.parent),
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_editor_preview_self_test(self) -> None:
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        result = subprocess.run(
            [str(EDITOR_EXE), "--preview-self-test"],
            cwd=str(EDITOR_EXE.parent),
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_player_self_test_demo_frame(self) -> None:
        result = subprocess.run(
            [
                str(PLAYER_EXE),
                "--self-test",
                str(ROUTE),
                "--image",
                str(FRAME),
            ],
            cwd=str(PLAYER_EXE.parent),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_portable_layout(self) -> None:
        if not PORTABLE.is_dir():
            self.skipTest("portable package is not present")
        self.assertTrue((PORTABLE / "Editor" / "ARStudio.exe").is_file())
        self.assertTrue((PORTABLE / "Player" / "ARStudioPlayer.exe").is_file())
        self.assertTrue((PORTABLE / "models" / "owl.ply").is_file())
        self.assertTrue((PORTABLE / "projects" / "demo_museum.yaml").is_file())
        self.assertTrue((PORTABLE / "THIRD_PARTY_LICENSES.md").is_file())
        self.assertTrue((PORTABLE / "README.txt").is_file())
        self.assertTrue((PORTABLE / "portable.marker").is_file())

    def test_player_from_directory_with_spaces(self) -> None:
        if not PORTABLE.is_dir():
            self.skipTest("portable package is not present")
        with tempfile.TemporaryDirectory() as folder:
            dest = Path(folder) / "AR Studio Portable"
            import shutil

            shutil.copytree(PORTABLE / "Player", dest)
            exe = dest / "ARStudioPlayer.exe"
            result = subprocess.run(
                [str(exe), "--self-test", str(PORTABLE / "projects" / "demo_museum.yaml"), "--image", str(FRAME)],
                cwd=str(dest),
                capture_output=True,
                text=True,
                timeout=60,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


class SourceLaunchTests(unittest.TestCase):
    def test_editor_preview_self_test_from_source(self) -> None:
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        result = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), "--preview-self-test"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=40,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertTrue((ROOT / "logs" / "preview_self_test.png").is_file())

    def test_editor_self_test_from_source(self) -> None:
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "offscreen"
        result = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), "--self-test"],
            cwd=str(ROOT),
            env=env,
            capture_output=True,
            text=True,
            timeout=40,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_player_self_test_from_source(self) -> None:
        result = subprocess.run(
            [sys.executable, str(ROOT / "player.py"), "--self-test", str(ROUTE), "--image", str(FRAME)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=40,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
