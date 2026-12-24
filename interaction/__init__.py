"""Interaction Engine: EVENT → CONDITION → ACTION. No UI toolkit."""

from interaction.engine import InteractionEngine
from interaction.schema import Action, Condition, EventSpec, InteractionDocument, InteractionEvent, Rule

__all__ = [
    "Action",
    "Condition",
    "EventSpec",
    "InteractionDocument",
    "InteractionEngine",
    "InteractionEvent",
    "Rule",
]
