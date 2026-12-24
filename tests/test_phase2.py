"""Phase 2 checks: YAML unchanged, player command, no Qt in the engine."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class RouteCompatibilityTests(unittest.TestCase):
    def test_demo_museum_loads(self) -> None:
        from framework.route import load_route

        route = load_route(ROOT / "routes" / "demo_museum.yaml")
        self.assertTrue(route["title"])
        self.assertGreaterEqual(len(route["points"]), 1)
        self.assertEqual(route["points"][0]["marker_id"], 0)

    def test_package_folder_resolves(self) -> None:
        from framework.route import resolve_route_file

        pack = ROOT / "exports" / "Показательный_маршрут"
        if not pack.is_dir():
            self.skipTest("export package not present")
        self.assertEqual(resolve_route_file(pack).name, "route.yaml")


class PlayerAdapterTests(unittest.TestCase):
    def test_command_uses_existing_player(self) -> None:
        from editor.player_adapter import PLAYER_SCRIPT, build_player_command

        command = build_player_command("routes/demo_museum.yaml", camera=0, lang="ru")
        self.assertEqual(command[1], str(PLAYER_SCRIPT))
        self.assertIn("routes/demo_museum.yaml", command)
        self.assertIn("--camera", command)
        self.assertEqual(PLAYER_SCRIPT.name, "player.py")

    def test_image_source_flag(self) -> None:
        from editor.player_adapter import build_player_command

        command = build_player_command("routes/demo_museum.yaml", image="routes/markers/demo_frame.png")
        self.assertIn("--image", command)
        self.assertNotIn("--camera", command)


class IsolationTests(unittest.TestCase):
    def test_engine_modules_do_not_import_pyside(self) -> None:
        forbidden = "PySide6"
        engine_dirs = ("framework", "sources", "detectors", "renderers", "runtime", "interaction", "game")
        for folder in engine_dirs:
            for path in (ROOT / folder).rglob("*.py"):
                tree = ast.parse(path.read_text(encoding="utf-8"))
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            self.assertFalse(
                                alias.name.startswith(forbidden),
                                f"{path} imports {alias.name}",
                            )
                    if isinstance(node, ast.ImportFrom) and node.module:
                        self.assertFalse(
                            node.module.startswith(forbidden),
                            f"{path} imports {node.module}",
                        )


if __name__ == "__main__":
    unittest.main()
