"""Transport-independent integration points. These functions never initiate a paid call."""

from .assessment import replay
from .coach import context, voice_brief
from .data import DataSource
from .search import rank, recall, recommend


def prepare(source: DataSource, subject: str, history: list, topic: str = "") -> dict:
    """Call after authentication, before starting a voice stream."""
    person, lessons = source.scope(subject)
    replay(person, lessons, history)
    plan = recommend(person, lessons, topic)
    chosen = plan["lesson"]
    return {
        "mode": chosen["mode"],
        "lesson_id": chosen["id"],
        "system_context": voice_brief(person, chosen, plan["memories"]),
    }


def lookup(
    source: DataSource, subject: str, history: list, lesson_id: str, question: str
) -> dict:
    """Execute on a trusted server on a retrieval tool call within a lesson."""
    person, lessons = source.scope(subject)
    replay(person, lessons, history)
    active = next((item for item in lessons if item["id"] == lesson_id), None)
    if active is None:
        raise ValueError("Unknown lesson")
    results = rank(question, lessons, ("title", "tags", "topic", "skill", "rule"))
    best = results[0][2] if results[0][0] else active
    return context(person, best, recall(person, question, best))
