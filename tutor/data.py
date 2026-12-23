"""The adapter boundary. In production resolve this scope from the authenticated principal."""

import json
from copy import deepcopy
from pathlib import Path
from typing import Protocol

ROOT = Path(__file__).resolve().parents[1]
SKILLS = {
    "past": "Past actions",
    "impact": "Measurable results",
    "reason": "Giving reasons",
    "condition": "Conditional offers",
    "request": "Polite requests",
}


class DataSource(Protocol):
    def scope(self, learner_id: str) -> tuple[dict, list[dict]]: ...


class Fixtures:
    def __init__(self):
        folder = ROOT / "fixtures"
        self.learners = {
            r["id"]: r for r in json.loads((folder / "learners.json").read_text("utf8"))
        }
        self.lessons = json.loads((folder / "lessons.json").read_text("utf8"))
        assert len({r["id"] for r in self.lessons}) == len(self.lessons)

    def scope(self, learner_id):
        # Personal data is scoped before indexing. All demo personas are intentionally public.
        if learner_id not in self.learners:
            raise ValueError("Unknown demo learner")
        return deepcopy(self.learners[learner_id]), deepcopy(self.lessons)

    def directory(self):
        return [
            {k: p[k] for k in ("id", "name", "level", "goal")}
            for p in self.learners.values()
        ]
