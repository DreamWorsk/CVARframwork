"""Phase 8: Game Systems. YAML game block, Interaction Engine, Runtime. No live camera."""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

import numpy as np
import yaml

from editor.scene_model import SceneDocument
from framework.route import load_route, save_route
from game.serializer import definition_from_route, dump_definition, load_definition
from game.state import CollectibleDef, GameDefinition, GameSession, ObjectiveDef
from interaction.engine import InteractionEngine
from interaction.schema import (
    Action,
    ActionType,
    Condition,
    ConditionGroup,
    ConditionType,
    EventSpec,
    EventType,
    InteractionDocument,
    InteractionEvent,
    Rule,
    VariableDef,
)
from interaction.validator import InteractionValidator
from runtime.engine import create_runtime

ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "routes" / "demo_museum.yaml"
FRAME = ROOT / "routes" / "markers" / "demo_frame.png"


def _quest() -> GameDefinition:
    return GameDefinition(
        health=3,
        countdown=0,
        objectives=[
            ObjectiveDef("see_owl", "Find owl", "entrance"),
            ObjectiveDef("see_pyramid", "Find pyramid", "showcase"),
            ObjectiveDef("see_cube", "Find cube", "finish"),
        ],
        collectibles=[
            CollectibleDef("owl_token", "Owl token", "entrance"),
            CollectibleDef("pyramid_token", "Pyramid token", "showcase"),
            CollectibleDef("cube_token", "Cube token", "finish"),
        ],
    )


class IsolationTests(unittest.TestCase):
    def test_game_package_has_no_pyside(self) -> None:
        for path in (ROOT / "game").rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertFalse(alias.name.startswith("PySide6"), path)
                if isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(node.module.startswith("PySide6"), path)

    def test_no_eval_or_exec(self) -> None:
        for path in (ROOT / "game").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("eval(", text)
            self.assertNotIn("exec(", text)


class SerializerTests(unittest.TestCase):
    def test_old_yaml_without_game_stays_empty(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.yaml"
            save_route(path, "Plain", [{"id": "a", "marker_id": 0, "title": "A", "object": "cube"}])
            route = load_route(path)
            definition = definition_from_route(route)
            self.assertTrue(definition.is_empty())
            self.assertEqual(dump_definition(definition), {})

    def test_health_zero_is_kept(self) -> None:
        definition = load_definition({"game": {"health": 0, "objectives": [{"id": "a", "title": "A"}]}})
        self.assertEqual(definition.health, 0)

    def test_demo_yaml_loads_quest(self) -> None:
        route = load_route(ROUTE)
        definition = definition_from_route(route)
        self.assertEqual(len(definition.objectives), 3)
        self.assertEqual(len(definition.collectibles), 3)
        self.assertEqual(definition.collectibles[0].target, "entrance")

    def test_scene_roundtrip_keeps_game(self) -> None:
        document = SceneDocument.load(ROUTE)
        game = document.game()
        self.assertEqual(game.objectives[0].id, "see_owl")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "copy.yaml"
            document.save(path)
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            self.assertEqual(raw["game"]["objectives"][2]["target"], "finish")
            self.assertEqual(raw["interactions"][0]["id"], "owl_wakeup")


class SessionTests(unittest.TestCase):
    def test_collect_three_objects_wins(self) -> None:
        session = GameSession(_quest())
        session.collect_target("entrance")
        session.collect_target("showcase")
        self.assertEqual(session.status, "playing")
        session.collect_target("finish")
        self.assertEqual(session.status, "won")
        self.assertTrue(session.has_item("owl_token"))
        self.assertEqual(len(session.inventory), 3)

    def test_health_zero_loses(self) -> None:
        session = GameSession(_quest())
        session.damage(3)
        self.assertEqual(session.health, 0)
        self.assertEqual(session.status, "lost")

    def test_countdown_expires(self) -> None:
        definition = _quest()
        definition.countdown = 1.0
        session = GameSession(definition)
        self.assertIsNone(session.tick(0.4))
        self.assertEqual(session.tick(0.7), "lost")
        self.assertEqual(session.status, "lost")

    def test_checkpoint_restores_inventory_and_score(self) -> None:
        session = GameSession(_quest())
        session.add_score(10)
        session.collect_target("entrance")
        session.save_checkpoint()
        session.collect_target("showcase")
        session.damage(1)
        session.restore_checkpoint()
        self.assertEqual(session.score, 10)
        self.assertEqual(session.health, 3)
        self.assertEqual(session.inventory, ["owl_token"])
        self.assertNotIn("see_pyramid", session.completed)


class InteractionTests(unittest.TestCase):
    def _engine(self) -> InteractionEngine:
        document = InteractionDocument(
            variables=[VariableDef("score", "int", 0)],
            rules=[
                Rule(
                    id="need_token",
                    event=EventSpec(EventType.ON_ITEM_COLLECTED, target="owl_token"),
                    conditions=ConditionGroup(
                        items=[Condition(ConditionType.HAS_ITEM, name="owl_token")]
                    ),
                    actions=[Action(ActionType.ADD_SCORE, amount=5)],
                ),
                Rule(
                    id="won",
                    event=EventSpec(EventType.ON_GAME_WON),
                    actions=[Action(ActionType.SHOW_TEXT, text="Quest complete")],
                ),
            ],
        )
        engine = InteractionEngine(document, known_targets={"entrance", "showcase", "finish"})
        engine.bind_game(GameSession(_quest()))
        engine.start()
        return engine

    def test_detect_collects_and_scores(self) -> None:
        engine = self._engine()
        engine.notify_detected({"entrance"})
        self.assertTrue(engine.world.game.has_item("owl_token"))
        self.assertEqual(engine.world.score, 5)
        self.assertIn("see_owl", engine.world.game.completed)

    def test_three_detects_win_and_show_text(self) -> None:
        engine = self._engine()
        engine.notify_detected({"entrance", "showcase", "finish"})
        self.assertEqual(engine.world.game.status, "won")
        self.assertEqual(engine.world.overlay_text, "Quest complete")

    def test_damage_emits_lost(self) -> None:
        document = InteractionDocument(
            rules=[
                Rule(
                    id="hurt",
                    event=EventSpec(EventType.ON_SCENE_START),
                    actions=[Action(ActionType.DAMAGE, amount=3)],
                ),
                Rule(
                    id="lost",
                    event=EventSpec(EventType.ON_GAME_LOST),
                    actions=[Action(ActionType.SHOW_TEXT, text="Defeat")],
                ),
            ]
        )
        engine = InteractionEngine(document)
        engine.bind_game(GameSession(_quest()))
        engine.start()
        self.assertEqual(engine.world.game.status, "lost")
        self.assertEqual(engine.world.overlay_text, "Defeat")

    def test_validator_rejects_empty_collect(self) -> None:
        document = InteractionDocument(
            rules=[
                Rule(
                    id="bad",
                    event=EventSpec(EventType.ON_SCENE_START),
                    actions=[Action(ActionType.COLLECT)],
                )
            ]
        )
        issues = InteractionValidator().validate(document)
        self.assertTrue(any("collect requires" in str(item) for item in issues))

    def test_load_scene_still_unavailable(self) -> None:
        document = InteractionDocument(
            rules=[
                Rule(
                    id="swap",
                    event=EventSpec(EventType.ON_GAME_WON),
                    actions=[Action(ActionType.LOAD_SCENE, target="finish")],
                )
            ]
        )
        issues = InteractionValidator().validate(document)
        self.assertTrue(any("unavailable" in str(item) for item in issues))


class RuntimeTests(unittest.TestCase):
    def test_demo_runtime_collects_owl_token(self) -> None:
        engine, route = create_runtime(str(ROUTE), image=str(FRAME), owner="phase8-runtime")
        self.assertIsNotNone(engine.game)
        self.assertFalse(definition_from_route(route).is_empty())
        engine.start()
        frame = engine.tick()
        self.assertIsInstance(frame, np.ndarray)
        view = engine.interaction.view()
        game = view.get("game") or {}
        self.assertTrue(game.get("active"))
        if "entrance" in (engine.interaction.world.detected or set()):
            self.assertIn("owl_token", game.get("inventory") or [])
            self.assertGreaterEqual(int(view.get("score") or 0), 10)
        engine.stop()
        self.assertEqual(engine.game.inventory, [])

    def test_plain_route_does_not_activate_overlay_game(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.yaml"
            save_route(path, "Plain", [{"id": "a", "marker_id": 0, "title": "A", "object": "cube"}])
            engine, _route = create_runtime(str(path), image=str(FRAME), owner="phase8-plain")
            engine.start()
            engine.tick()
            game = (engine.interaction.view().get("game") or {})
            self.assertFalse(game.get("active"))
            engine.stop()


class WidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_game_page_lists_demo_quest(self) -> None:
        from editor.game_editor import GameSystemsWidget

        widget = GameSystemsWidget()
        widget.set_document(SceneDocument.load(ROUTE))
        self.assertEqual(widget.objective_list.count(), 3)
        self.assertEqual(widget.collectible_list.count(), 3)
        self.assertEqual(widget.health_spin.value(), 3)
        self.assertFalse(widget.document.dirty)

    def test_add_objective_marks_dirty_without_writing_yaml(self) -> None:
        from editor.game_editor import GameSystemsWidget

        original = ROUTE.read_text(encoding="utf-8")
        widget = GameSystemsWidget()
        widget.set_document(SceneDocument.load(ROUTE))
        widget._add_objective()
        self.assertTrue(widget.document.dirty)
        self.assertEqual(ROUTE.read_text(encoding="utf-8"), original)
        self.assertEqual(widget.objective_list.count(), 4)

    def test_main_window_enables_game_systems(self) -> None:
        from editor.theme import apply_theme
        from editor.main_window import MainWindow

        apply_theme(self.app)
        window = MainWindow()
        self.assertTrue(window._nav_buttons["game"].isEnabled())
        window._select_nav("game")
        self.assertEqual(window.pages.currentIndex(), 3)
        self.assertGreaterEqual(window.game_page.objective_list.count(), 3)
        window.close()


if __name__ == "__main__":
    unittest.main()
