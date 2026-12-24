"""Phase 6: visual logic graph compiles to the same Interaction Engine rules."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import yaml

from editor.scene_model import SceneDocument
from framework.route import load_route
from interaction.engine import InteractionEngine
from interaction.graph import (
    KIND_ACTION,
    KIND_CONDITION,
    KIND_EVENT,
    GraphEdge,
    RuleGraph,
    can_connect,
    graph_to_rule,
    rule_to_graph,
    validate_graph,
)
from interaction.schema import EventType, InteractionEvent
from interaction.serializer import document_from_route, load_document

ROOT = Path(__file__).resolve().parents[1]
ROUTE = ROOT / "routes" / "demo_museum.yaml"


class ConnectionTests(unittest.TestCase):
    def test_allowed_and_rejected_links(self) -> None:
        self.assertTrue(can_connect(KIND_EVENT, KIND_CONDITION))
        self.assertTrue(can_connect(KIND_CONDITION, KIND_ACTION))
        self.assertTrue(can_connect(KIND_ACTION, KIND_ACTION))
        self.assertFalse(can_connect(KIND_ACTION, KIND_EVENT))
        self.assertFalse(can_connect(KIND_ACTION, KIND_CONDITION))
        self.assertFalse(can_connect(KIND_CONDITION, KIND_EVENT))

    def test_cycle_is_invalid(self) -> None:
        route = load_route(ROUTE)
        document = document_from_route(route)
        rule = document.get_rule("owl_wakeup")
        graph = rule_to_graph(rule)
        graph.edges.append(GraphEdge("action_0", "event"))
        issues = validate_graph(graph)
        self.assertTrue(any("Illegal" in item or "cycle" in item.lower() or "input" in item for item in issues))


class CompileTests(unittest.TestCase):
    def test_demo_rule_graph_roundtrip(self) -> None:
        route = load_route(ROUTE)
        document = document_from_route(route)
        rule = document.get_rule("owl_wakeup")
        graph = rule_to_graph(rule)
        kinds = {node.kind for node in graph.nodes}
        self.assertEqual(kinds, {KIND_EVENT, KIND_CONDITION, KIND_ACTION})
        self.assertGreaterEqual(len(graph.edges), 1)
        graph_to_rule(rule, graph)
        self.assertEqual(rule.event.type.value, "on_target_detected")
        self.assertEqual(rule.conditions.items[0].type.value, "variable_equals")
        types = [action.type.value for action in rule.actions]
        self.assertEqual(types[0], "show_text")
        self.assertIn("play_animation", types)

    def test_engine_still_executes_compiled_graph(self) -> None:
        route = load_route(ROUTE)
        document = document_from_route(route)
        rule = document.get_rule("owl_wakeup")
        graph_to_rule(rule, rule_to_graph(rule))
        engine = InteractionEngine(document, known_targets={"entrance", "showcase", "finish"})
        engine.start()
        engine.process_event(InteractionEvent(type=EventType.ON_TARGET_DETECTED, target="entrance"))
        self.assertEqual(engine.variables.get("owl_awake"), True)
        self.assertEqual(engine.world.score, 10)
        self.assertEqual(engine.world.overlay_text, "Сова проснулась")

    def test_layout_optional_and_saved(self) -> None:
        document = SceneDocument.load(ROUTE)
        rule = document.logic().get_rule("owl_wakeup")
        self.assertEqual(rule.layout, {})
        graph = rule_to_graph(rule)
        graph.nodes[0].x = 80
        graph.nodes[0].y = 40
        graph_to_rule(rule, graph)
        logic = document.logic()
        logic.get_rule("owl_wakeup").layout = rule.layout
        document.set_logic(logic)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "route.yaml"
            document.save(path)
            raw = yaml.safe_load(path.read_text(encoding="utf-8"))
            layout = raw["interactions"][0]["layout"]
            self.assertEqual(layout["nodes"]["event"]["x"], 80)
            loaded = load_document({"interactions": raw["interactions"], "variables": raw["variables"]})
            self.assertEqual(loaded.get_rule("owl_wakeup").layout["nodes"]["event"]["x"], 80)


class WidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from PySide6.QtWidgets import QApplication

        cls.app = QApplication.instance() or QApplication([])

    def test_graph_view_builds_nodes(self) -> None:
        from editor.logic_editor import InteractionLogicWidget
        from editor.logic_graph import NodeItem

        widget = InteractionLogicWidget()
        widget.set_document(SceneDocument.load(ROUTE))
        self.assertFalse(widget.document.dirty)
        nodes = [item for item in widget.graph_view.scene().items() if isinstance(item, NodeItem)]
        self.assertGreaterEqual(len(nodes), 3)
        kinds = {item.node.kind for item in nodes}
        self.assertIn(KIND_EVENT, kinds)
        self.assertIn(KIND_ACTION, kinds)

    def test_search_dims_non_matching_nodes(self) -> None:
        from editor.logic_editor import InteractionLogicWidget
        from editor.logic_graph import NodeItem

        widget = InteractionLogicWidget()
        widget.set_document(SceneDocument.load(ROUTE))
        widget.search_edit.setText("show_text")
        opacities = {
            item.node.title: item.opacity()
            for item in widget.graph_view.scene().items()
            if isinstance(item, NodeItem)
        }
        self.assertTrue(any(title == "show_text" and opacity == 1.0 for title, opacity in opacities.items()))
        self.assertTrue(any(opacity < 0.5 for opacity in opacities.values()))


if __name__ == "__main__":
    unittest.main()
