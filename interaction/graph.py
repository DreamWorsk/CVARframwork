"""Rule ↔ node graph. No Qt. Execution stays in InteractionEngine."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from interaction.schema import Action, Condition, EventSpec, Rule

KIND_EVENT = "event"
KIND_CONDITION = "condition"
KIND_ACTION = "action"

ALLOWED_EDGES = frozenset({
    (KIND_EVENT, KIND_CONDITION),
    (KIND_EVENT, KIND_ACTION),
    (KIND_CONDITION, KIND_CONDITION),
    (KIND_CONDITION, KIND_ACTION),
    (KIND_ACTION, KIND_ACTION),
})

COL_X = (20.0, 20.0, 280.0)
ROW_Y = 96.0


@dataclass
class GraphNode:
    id: str
    kind: str
    title: str
    x: float = 0.0
    y: float = 0.0
    event: EventSpec | None = None
    condition: Condition | None = None
    action: Action | None = None


@dataclass
class GraphEdge:
    source: str
    target: str


@dataclass
class RuleGraph:
    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdge] = field(default_factory=list)

    def node_map(self) -> dict[str, GraphNode]:
        return {node.id: node for node in self.nodes}

    def to_layout(self) -> dict[str, Any]:
        return {
            "nodes": {node.id: {"x": node.x, "y": node.y} for node in self.nodes},
            "edges": [{"from": edge.source, "to": edge.target} for edge in self.edges],
        }


def event_node_id() -> str:
    return "event"


def condition_node_id(index: int) -> str:
    return f"condition_{index}"


def action_node_id(index: int) -> str:
    return f"action_{index}"


def can_connect(source_kind: str, target_kind: str) -> bool:
    return (source_kind, target_kind) in ALLOWED_EDGES


def _default_chain_edges(conditions: int, actions: int) -> list[GraphEdge]:
    edges: list[GraphEdge] = []
    previous = event_node_id()
    for index in range(conditions):
        current = condition_node_id(index)
        edges.append(GraphEdge(previous, current))
        previous = current
    for index in range(actions):
        current = action_node_id(index)
        edges.append(GraphEdge(previous, current))
        previous = current
    return edges


def rule_to_graph(rule: Rule) -> RuleGraph:
    nodes: list[GraphNode] = [
        GraphNode(
            id=event_node_id(),
            kind=KIND_EVENT,
            title=rule.event.type.value,
            x=COL_X[0],
            y=0.0,
            event=rule.event,
        )
    ]
    for index, condition in enumerate(rule.conditions.items):
        nodes.append(
            GraphNode(
                id=condition_node_id(index),
                kind=KIND_CONDITION,
                title=condition.type.value,
                x=COL_X[1],
                y=(index + 1) * ROW_Y,
                condition=condition,
            )
        )
    action_x = COL_X[2]
    for index, action in enumerate(rule.actions):
        nodes.append(
            GraphNode(
                id=action_node_id(index),
                kind=KIND_ACTION,
                title=action.type.value,
                x=action_x,
                y=index * ROW_Y,
                action=action,
            )
        )
    stored = rule.layout if isinstance(rule.layout, dict) else {}
    positions = stored.get("nodes") if isinstance(stored.get("nodes"), dict) else {}
    for node in nodes:
        pos = positions.get(node.id)
        if isinstance(pos, dict):
            node.x = float(pos.get("x", node.x))
            node.y = float(pos.get("y", node.y))
        elif isinstance(pos, (list, tuple)) and len(pos) >= 2:
            node.x = float(pos[0])
            node.y = float(pos[1])
    raw_edges = stored.get("edges")
    if isinstance(raw_edges, list) and raw_edges:
        known = {node.id for node in nodes}
        edges = []
        for item in raw_edges:
            if not isinstance(item, dict):
                continue
            source = str(item.get("from", "") or "")
            target = str(item.get("to", "") or "")
            if source in known and target in known and source != target:
                edges.append(GraphEdge(source, target))
        if not edges:
            edges = _default_chain_edges(len(rule.conditions.items), len(rule.actions))
    else:
        edges = _default_chain_edges(len(rule.conditions.items), len(rule.actions))
    return RuleGraph(nodes=nodes, edges=edges)


def _has_cycle(nodes: list[GraphNode], edges: list[GraphEdge]) -> bool:
    outgoing: dict[str, list[str]] = {node.id: [] for node in nodes}
    for edge in edges:
        if edge.source in outgoing:
            outgoing[edge.source].append(edge.target)
    visiting: set[str] = set()
    seen: set[str] = set()

    def walk(node_id: str) -> bool:
        if node_id in visiting:
            return True
        if node_id in seen:
            return False
        visiting.add(node_id)
        for child in outgoing.get(node_id, []):
            if walk(child):
                return True
        visiting.remove(node_id)
        seen.add(node_id)
        return False

    return any(walk(node.id) for node in nodes)


def validate_graph(graph: RuleGraph) -> list[str]:
    issues: list[str] = []
    kinds = {node.id: node.kind for node in graph.nodes}
    events = [node for node in graph.nodes if node.kind == KIND_EVENT]
    if len(events) != 1:
        issues.append("A rule graph needs exactly one event node.")
    incoming: dict[str, int] = {node.id: 0 for node in graph.nodes}
    for edge in graph.edges:
        source_kind = kinds.get(edge.source)
        target_kind = kinds.get(edge.target)
        if source_kind is None or target_kind is None:
            issues.append(f"Edge {edge.source} → {edge.target} references a missing node.")
            continue
        if not can_connect(source_kind, target_kind):
            issues.append(f"Illegal connection {source_kind} → {target_kind}.")
        incoming[edge.target] = incoming.get(edge.target, 0) + 1
    for node_id, count in incoming.items():
        if kinds.get(node_id) == KIND_EVENT and count:
            issues.append("Event nodes cannot have inputs.")
        if kinds.get(node_id) != KIND_EVENT and count > 1:
            issues.append(f"Node {node_id} has more than one input.")
    if _has_cycle(graph.nodes, graph.edges):
        issues.append("Connections form a cycle.")
    reachable = _reachable(graph)
    for node in graph.nodes:
        if node.kind != KIND_EVENT and node.id not in reachable:
            issues.append(f"Unconnected node: {node.title}")
    return issues


def _reachable(graph: RuleGraph) -> set[str]:
    outgoing: dict[str, list[str]] = {node.id: [] for node in graph.nodes}
    for edge in graph.edges:
        if edge.source in outgoing:
            outgoing[edge.source].append(edge.target)
    start = next((node.id for node in graph.nodes if node.kind == KIND_EVENT), None)
    if start is None:
        return set()
    seen: set[str] = set()
    stack = [start]
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        stack.extend(outgoing.get(current, []))
    return seen


def _ordered(graph: RuleGraph, kind: str) -> list[GraphNode]:
    outgoing: dict[str, list[str]] = {node.id: [] for node in graph.nodes}
    for edge in graph.edges:
        if edge.source in outgoing:
            outgoing[edge.source].append(edge.target)
    nodes = graph.node_map()
    start = next((node.id for node in graph.nodes if node.kind == KIND_EVENT), None)
    ordered: list[GraphNode] = []
    seen: set[str] = set()
    stack: list[str] = [start] if start else []
    while stack:
        current = stack.pop(0)
        if current in seen:
            continue
        seen.add(current)
        node = nodes.get(current)
        if node and node.kind == kind:
            ordered.append(node)
        for child in outgoing.get(current, []):
            if child not in seen:
                stack.append(child)
    for node in graph.nodes:
        if node.kind == kind and node.id not in seen:
            ordered.append(node)
            seen.add(node.id)
    return ordered


def graph_to_rule(rule: Rule, graph: RuleGraph) -> Rule:
    """Rebuild condition/action order from graph. Does not execute anything."""
    event_node = next((node for node in graph.nodes if node.kind == KIND_EVENT), None)
    if event_node is not None and event_node.event is not None:
        rule.event = event_node.event
    condition_nodes = _ordered(graph, KIND_CONDITION)
    action_nodes = _ordered(graph, KIND_ACTION)
    rule.conditions.items = [node.condition for node in condition_nodes if node.condition is not None]
    rule.actions = [node.action for node in action_nodes if node.action is not None]
    remap = {}
    if event_node is not None:
        remap[event_node.id] = event_node_id()
    for index, node in enumerate(condition_nodes):
        remap[node.id] = condition_node_id(index)
    for index, node in enumerate(action_nodes):
        remap[node.id] = action_node_id(index)
    positions: dict[str, dict[str, float]] = {}
    for node in graph.nodes:
        new_id = remap.get(node.id)
        if new_id:
            positions[new_id] = {"x": node.x, "y": node.y}
    edges = []
    for edge in graph.edges:
        source = remap.get(edge.source)
        target = remap.get(edge.target)
        if source and target and source != target:
            edges.append({"from": source, "to": target})
    rule.layout = {"nodes": positions, "edges": edges}
    return rule
