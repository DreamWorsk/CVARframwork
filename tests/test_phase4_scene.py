"""Phase 4: scene nodes, optional Transform, YAML roundtrip. No live camera."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import yaml

from editor.scene_mesh import MeshLoadError, apply_transform, load_preview_mesh
from editor.scene_model import MarkerPoolFullError, SceneDocument, SceneError, next_free_marker
from framework.route import is_identity_transform, load_route, save_route

ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "routes" / "demo_museum.yaml"


class TransformTests(unittest.TestCase):
    def test_missing_transform_is_identity(self) -> None:
        route = load_route(ROUTE)
        for point in route["points"]:
            self.assertTrue(is_identity_transform(point["transform"]))
            self.assertEqual(point["transform"]["scale"], [1.0, 1.0, 1.0])

    def test_apply_transform_moves_vertices(self) -> None:
        import numpy as np

        vertices = np.array([[1.0, 0.0, 0.0]], dtype=np.float32)
        moved = apply_transform(
            vertices,
            {"position": [0.0, 0.0, 2.0], "rotation": [0.0, 0.0, 90.0], "scale": [2.0, 1.0, 1.0]},
        )
        self.assertAlmostEqual(float(moved[0, 0]), 0.0, places=5)
        self.assertAlmostEqual(float(moved[0, 1]), 2.0, places=5)
        self.assertAlmostEqual(float(moved[0, 2]), 2.0, places=5)


class NodeOperationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.document = SceneDocument.load(ROUTE)

    def test_demo_has_three_nodes(self) -> None:
        self.assertEqual(len(self.document.nodes), 3)
        self.assertEqual(self.document.nodes[0].marker_id, 0)
        self.assertEqual(self.document.nodes[0].object, "owl")
        self.assertFalse(self.document.dirty)

    def test_add_uses_next_free_marker(self) -> None:
        node = self.document.add_node()
        self.assertEqual(node.marker_id, 3)
        self.assertTrue(self.document.dirty)

    def test_duplicate_does_not_collide(self) -> None:
        source = self.document.nodes[0]
        copy = self.document.duplicate_node(source.id)
        self.assertNotEqual(copy.id, source.id)
        self.assertNotEqual(copy.marker_id, source.marker_id)
        self.assertEqual(copy.object, source.object)
        markers = [node.marker_id for node in self.document.nodes]
        self.assertEqual(len(markers), len(set(markers)))

    def test_delete_removes_node(self) -> None:
        node_id = self.document.nodes[1].id
        self.document.delete_node(node_id)
        self.assertEqual(len(self.document.nodes), 2)
        with self.assertRaises(SceneError):
            self.document.get(node_id)

    def test_marker_collision_rejected(self) -> None:
        first = self.document.nodes[0]
        second = self.document.nodes[1]
        with self.assertRaises(SceneError):
            self.document.set_marker_id(second.id, first.marker_id)

    def test_pool_full_errors(self) -> None:
        used = set(range(50))
        with self.assertRaises(MarkerPoolFullError):
            next_free_marker(used)
        from editor.scene_model import SceneNode

        document = SceneDocument(title="full")
        for marker_id in range(50):
            document.nodes.append(
                SceneNode(id=f"p{marker_id}", marker_id=marker_id, title=f"P{marker_id}", object="cube")
            )
        with self.assertRaises(MarkerPoolFullError):
            document.add_node()
        with self.assertRaises(MarkerPoolFullError):
            document.duplicate_node("p0")


class YamlRoundtripTests(unittest.TestCase):
    def test_unknown_fields_survive_save(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.yaml"
            path.write_text(
                """
title: Extra fields
author: studio
points:
- id: gate
  marker_id: 4
  title: Gate
  task: Look
  object: cube
  color: [1, 2, 3]
  note: keep-me
  transform:
    position: [0.1, 0.0, 0.0]
    rotation: [0.0, 15.0, 0.0]
    scale: [1.0, 1.0, 1.5]
""".strip(),
                encoding="utf-8",
            )
            document = SceneDocument.load(path)
            self.assertEqual(document.extras.get("author"), "studio")
            self.assertEqual(document.nodes[0].extras.get("note"), "keep-me")
            self.assertEqual(document.nodes[0].transform["position"][0], 0.1)
            document.nodes[0].title = "Gate updated"
            saved = document.save()
            raw = yaml.safe_load(saved.read_text(encoding="utf-8"))
            self.assertEqual(raw["author"], "studio")
            self.assertEqual(raw["points"][0]["note"], "keep-me")
            self.assertEqual(raw["points"][0]["transform"]["scale"][2], 1.5)
            self.assertEqual(raw["points"][0]["title"], "Gate updated")

    def test_identity_transform_omitted(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.yaml"
            save_route(path, "Plain", [{"id": "a", "marker_id": 0, "title": "A", "object": "cube"}])
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            self.assertNotIn("transform", raw["points"][0])
            loaded = load_route(path)
            self.assertTrue(is_identity_transform(loaded["points"][0]["transform"]))

    def test_save_is_explicit(self) -> None:
        document = SceneDocument.load(ROUTE)
        original = ROUTE.read_text(encoding="utf-8")
        document.add_node()
        self.assertTrue(document.dirty)
        self.assertEqual(ROUTE.read_text(encoding="utf-8"), original)


class MeshPreviewTests(unittest.TestCase):
    def test_builtin_cube_and_owl_load(self) -> None:
        cube = load_preview_mesh("cube", ROOT)
        self.assertGreater(len(cube.faces), 0)
        self.assertTrue(cube.source.startswith("primitive:"))
        owl = load_preview_mesh("owl", ROOT)
        self.assertGreater(len(owl.vertices), 0)
        self.assertGreater(len(owl.faces), 0)
        self.assertIn("owl", owl.source.replace("\\", "/"))

    def test_missing_model_errors(self) -> None:
        with self.assertRaises(MeshLoadError):
            load_preview_mesh("models/does_not_exist.obj", ROOT)


class FontTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_theme_registers_readable_font(self) -> None:
        from PySide6.QtGui import QFont, QFontDatabase
        from PySide6.QtWidgets import QLabel

        from editor.theme import apply_theme

        family = apply_theme(self.app)
        self.assertTrue(QFontDatabase.families(), "Qt font database is empty")
        self.assertIn(family, set(QFontDatabase.families()) | {"Sans Serif"})
        label = QLabel("Scene Editor")
        label.setFont(QFont(family, 16))
        label.resize(240, 48)
        image = label.grab().toImage()
        mid = max(0, image.height() // 2)
        colors = {
            image.pixelColor(x, y).name()
            for y in range(max(0, mid - 6), min(image.height(), mid + 7))
            for x in range(0, image.width(), 4)
        }
        self.assertGreater(len(colors), 2, "Label rendered as empty tofu/boxes")


class ViewportWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_viewport_draws_marker_and_mesh(self) -> None:
        from PySide6.QtWidgets import QGraphicsPixmapItem

        from editor.scene_viewport import MeshGraphicsItem, SceneViewport

        document = SceneDocument.load(ROUTE)
        view = SceneViewport()
        view.show_node(document.nodes[0], document.root)
        items = view.scene().items()
        self.assertTrue(any(isinstance(item, QGraphicsPixmapItem) for item in items))
        self.assertTrue(any(isinstance(item, MeshGraphicsItem) for item in items))
        from framework.i18n import t

        self.assertIn(str(document.nodes[0].marker_id), view._status)
        self.assertTrue(view._status)
        self.assertNotEqual(view._status, t("scene.empty"))

    def test_viewport_shows_mesh_error(self) -> None:
        from editor.scene_model import SceneNode
        from editor.scene_viewport import SceneViewport

        node = SceneNode(id="x", marker_id=0, title="Broken", object="missing.obj")
        view = SceneViewport()
        view.show_node(node, ROOT)
        self.assertIn("not found", view._status.lower())


if __name__ == "__main__":
    unittest.main()
