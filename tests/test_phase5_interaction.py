"""Phase 5: EVENT → CONDITION → ACTION. No live camera. No PySide6 in the engine."""

from __future__ import annotations

import ast
import tempfile
import unittest
from pathlib import Path

import numpy as np
import yaml

from editor.scene_model import SceneDocument
from framework.route import load_route, save_route
from interaction.actions import ActionExecutor, WorldState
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
from interaction.serializer import dump_document, load_document
from interaction.variables import VariableStore
from runtime.engine import RuntimeEngine, create_runtime
from runtime.adapters import adapt_detector, adapt_renderer, adapt_source

ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "routes" / "demo_museum.yaml"
FRAME = ROOT / "routes" / "markers" / "demo_frame.png"


class IsolationTests(unittest.TestCase):
    def test_interaction_package_has_no_pyside(self) -> None:
        for path in (ROOT / "interaction").rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        self.assertFalse(alias.name.startswith("PySide6"), path)
                if isinstance(node, ast.ImportFrom) and node.module:
                    self.assertFalse(node.module.startswith("PySide6"), path)

    def test_no_eval_or_exec(self) -> None:
        for path in (ROOT / "interaction").rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("eval(", text)
            self.assertNotIn("exec(", text)
            self.assertNotIn("__import__", text)


class VariableTests(unittest.TestCase):
    def test_set_and_compare(self) -> None:
        store = VariableStore([VariableDef("owl_awake", "bool", False), VariableDef("score", "int", 0)])
        self.assertFalse(store.get("owl_awake"))
        self.assertTrue(store.set("owl_awake", True))
        self.assertFalse(store.set("owl_awake", True))
        self.assertEqual(store.get("owl_awake"), True)

    def test_rejects_non_scalar(self) -> None:
        store = VariableStore()
        with self.assertRaises(ValueError):
            store.define("bad", {"os": "system"})


class ConditionTests(unittest.TestCase):
    def test_and_or_variable_conditions(self) -> None:
        document = InteractionDocument(
            variables=[VariableDef("owl_awake", "bool", False), VariableDef("score", "int", 5)],
            rules=[],
        )
        engine = InteractionEngine(document, known_targets={"entrance"})
        group_all = ConditionGroup(
            mode="all",
            items=[
                Condition(type=ConditionType.VARIABLE_EQUALS, name="owl_awake", value=False),
                Condition(type=ConditionType.VARIABLE_GREATER_THAN, name="score", value=1),
            ],
        )
        self.assertTrue(
            engine.conditions.evaluate(group_all, detected=set(), visible={}, completed_tasks=set())
        )
        group_any = ConditionGroup(
            mode="any",
            items=[
                Condition(type=ConditionType.VARIABLE_EQUALS, name="owl_awake", value=True),
                Condition(type=ConditionType.VARIABLE_LESS_THAN, name="score", value=10),
            ],
        )
        self.assertTrue(
            engine.conditions.evaluate(group_any, detected=set(), visible={}, completed_tasks=set())
        )


class ActionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.world = WorldState(
            variables=VariableStore([VariableDef("owl_awake", "bool", False), VariableDef("score", "int", 0)]),
            known_targets={"entrance"},
        )
        self.executor = ActionExecutor(self.world)

    def test_available_actions(self) -> None:
        results = self.executor.execute([
            Action(type=ActionType.SHOW_TEXT, text="Сова проснулась"),
            Action(type=ActionType.SET_VARIABLE, name="owl_awake", value=True),
            Action(type=ActionType.ADD_SCORE, amount=10),
            Action(type=ActionType.HIDE_OBJECT, target="entrance"),
            Action(type=ActionType.SHOW_OBJECT, target="entrance"),
            Action(type=ActionType.COMPLETE_TASK, target="entrance"),
        ])
        self.assertTrue(all(item.ok for item in results))
        self.assertEqual(self.world.overlay_text, "Сова проснулась")
        self.assertEqual(self.world.variables.get("owl_awake"), True)
        self.assertEqual(self.world.score, 10)
        self.assertTrue(self.world.is_visible("entrance"))
        self.assertIn("entrance", self.world.completed_tasks)

    def test_unavailable_actions_do_not_fake_success(self) -> None:
        result = self.executor.execute_one(Action(type=ActionType.PLAY_ANIMATION, target="entrance"))
        self.assertEqual(result.status, "unavailable")
        self.assertFalse(result.ok)

    def test_unknown_object(self) -> None:
        result = self.executor.execute_one(Action(type=ActionType.HIDE_OBJECT, target="missing"))
        self.assertEqual(result.status, "error")
        self.assertIn("Unknown object", result.message)

    def test_unknown_action(self) -> None:
        action = Action.from_dict({"type": "launch_shell", "target": "entrance"})
        result = self.executor.execute_one(action)
        self.assertEqual(result.status, "error")
        self.assertIn("Unknown action", result.message)


class EngineTests(unittest.TestCase):
    def test_event_condition_action(self) -> None:
        document = InteractionDocument(
            variables=[VariableDef("owl_awake", "bool", False), VariableDef("score", "int", 0)],
            rules=[
                Rule(
                    id="owl_wakeup",
                    event=EventSpec(type=EventType.ON_TARGET_DETECTED, target="entrance"),
                    conditions=ConditionGroup(
                        items=[Condition(type=ConditionType.VARIABLE_EQUALS, name="owl_awake", value=False)]
                    ),
                    actions=[
                        Action(type=ActionType.SHOW_TEXT, text="Сова проснулась"),
                        Action(type=ActionType.SET_VARIABLE, name="owl_awake", value=True),
                        Action(type=ActionType.ADD_SCORE, amount=10),
                        Action(type=ActionType.PLAY_ANIMATION, target="entrance"),
                    ],
                )
            ],
        )
        engine = InteractionEngine(document, known_targets={"entrance"})
        engine.start()
        first = engine.process_event(InteractionEvent(type=EventType.ON_TARGET_DETECTED, target="entrance"))
        statuses = [item.status for item in first]
        self.assertIn("ok", statuses)
        self.assertIn("unavailable", statuses)
        self.assertEqual(engine.variables.get("owl_awake"), True)
        self.assertEqual(engine.world.score, 10)
        second = engine.process_event(InteractionEvent(type=EventType.ON_TARGET_DETECTED, target="entrance"))
        self.assertEqual(second, [])

    def test_duplicate_event_uid_is_ignored(self) -> None:
        document = InteractionDocument(
            rules=[
                Rule(
                    id="start_text",
                    event=EventSpec(type=EventType.ON_SCENE_START),
                    actions=[Action(type=ActionType.SHOW_TEXT, text="once")],
                )
            ]
        )
        engine = InteractionEngine(document, known_targets={"entrance"})
        engine.start()
        event = InteractionEvent(type=EventType.ON_OBJECT_CLICKED, target="entrance")
        engine.document.rules.append(
            Rule(
                id="click",
                event=EventSpec(type=EventType.ON_OBJECT_CLICKED, target="entrance"),
                actions=[Action(type=ActionType.ADD_SCORE, amount=1)],
            )
        )
        engine.variables.ensure_int("score", 0)
        engine.process_event(event)
        engine.process_event(event)
        self.assertEqual(engine.world.score, 1)

    def test_timer_and_stop(self) -> None:
        document = InteractionDocument(
            variables=[VariableDef("score", "int", 0)],
            rules=[
                Rule(
                    id="arm",
                    event=EventSpec(type=EventType.ON_SCENE_START),
                    actions=[Action(type=ActionType.START_TIMER, timer="t1", duration=0.2)],
                ),
                Rule(
                    id="fire",
                    event=EventSpec(type=EventType.ON_TIMER, timer="t1"),
                    actions=[Action(type=ActionType.ADD_SCORE, amount=3)],
                ),
            ],
        )
        engine = InteractionEngine(document, known_targets={"entrance"})
        engine.start()
        engine.update(0.05)
        self.assertEqual(engine.world.score, 0)
        engine.update(0.2)
        self.assertEqual(engine.world.score, 3)
        engine.stop()
        self.assertFalse(engine.running)
        self.assertEqual(engine.process_event(InteractionEvent(type=EventType.ON_SCENE_START)), [])

    def test_entered_has_no_source(self) -> None:
        document = InteractionDocument(
            rules=[
                Rule(
                    id="enter",
                    event=EventSpec(type=EventType.ON_ENTERED, target="entrance"),
                    actions=[Action(type=ActionType.SHOW_TEXT, text="no")],
                )
            ]
        )
        engine = InteractionEngine(document, known_targets={"entrance"})
        issues = engine.validate()
        self.assertTrue(any("no runtime source" in issue.message for issue in issues))
        engine.start()
        self.assertEqual(engine.world.overlay_text, "")


class SerializerTests(unittest.TestCase):
    def test_demo_yaml_loads_logic(self) -> None:
        route = load_route(ROUTE)
        engine = InteractionEngine.from_route(route)
        self.assertGreaterEqual(len(engine.rules()), 1)
        self.assertTrue(engine.variables.has("owl_awake"))
        ids = {rule.id for rule in engine.rules()}
        self.assertIn("owl_wakeup", ids)

    def test_old_yaml_without_logic(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.yaml"
            save_route(path, "Plain", [{"id": "a", "marker_id": 0, "title": "A", "object": "cube"}])
            route = load_route(path)
            document = load_document(route.get("extras") or {})
            self.assertTrue(document.is_empty())
            dumped = dump_document(document)
            self.assertEqual(dumped, {})

    def test_roundtrip_preserves_unknown_route_fields(self) -> None:
        document = SceneDocument.load(ROUTE)
        self.assertEqual(document.extras.get("interaction_version"), 1)
        logic = document.logic()
        self.assertEqual(logic.rules[0].id, "owl_wakeup")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "copy.yaml"
            document.save(path)
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            self.assertEqual(raw["title"], "Показательный маршрут")
            self.assertEqual(raw["interactions"][0]["id"], "owl_wakeup")
            self.assertIn("play_animation", [item["type"] for item in raw["interactions"][0]["actions"]])

    def test_save_is_explicit(self) -> None:
        original = ROUTE.read_text(encoding="utf-8")
        document = SceneDocument.load(ROUTE)
        logic = document.logic()
        logic.rules[0].enabled = False
        document.set_logic(logic)
        self.assertTrue(document.dirty)
        self.assertEqual(ROUTE.read_text(encoding="utf-8"), original)


class RuntimeHookTests(unittest.TestCase):
    def test_create_runtime_attaches_interaction(self) -> None:
        engine, route = create_runtime(str(ROUTE), image=str(FRAME), owner="phase5-a")
        self.assertIsNotNone(engine.interaction)
        self.assertTrue(route["title"])
        engine.start()
        self.assertTrue(engine.interaction.running)
        frame = engine.tick()
        self.assertIsInstance(frame, np.ndarray)
        engine.stop()
        self.assertFalse(engine.interaction.running)

    def test_click_hit_test_queues_object(self) -> None:
        source = adapt_source(image=str(FRAME))
        detector = adapt_detector(str(ROUTE))
        renderer = adapt_renderer(str(ROUTE))
        logic = InteractionEngine.from_route(load_route(ROUTE))
        engine = RuntimeEngine(source, detector, renderer, owner="phase5-click", interaction=logic)
        engine.start()
        engine.tick()
        if engine._click_targets:
            target_id, corners = engine._click_targets[0]
            x, y = float(corners[:, 0].mean()), float(corners[:, 1].mean())
            hit = engine.handle_click(int(x), int(y))
            self.assertEqual(hit, target_id)
            self.assertIn(target_id, engine._pending_clicks)
        engine.stop()


class WidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_logic_page_lists_demo_rules(self) -> None:
        from editor.logic_editor import InteractionLogicWidget

        widget = InteractionLogicWidget()
        widget.set_document(SceneDocument.load(ROUTE))
        self.assertGreaterEqual(widget.rule_list.count(), 2)
        self.assertFalse(widget.document.dirty)
        self.assertIn("owl_wakeup", widget.validation_label.text() + widget.rule_list.item(0).text())


if __name__ == "__main__":
    unittest.main()
