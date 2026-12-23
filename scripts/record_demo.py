"""Generate evidence-bound example follow-ups from the fictional fixtures only."""

import json
import os

from tutor.coach import ask
from tutor.data import ROOT, Fixtures
from tutor.search import recommend

if __name__ == "__main__":
    if os.environ.get("TUTOR_OLLAMA_MODEL") != "qwen2.5:1.5b":
        raise SystemExit(
            "Set TUTOR_OLLAMA_MODEL to qwen2.5:1.5b on your local machine first."
        )
    data = Fixtures()
    records = []
    for learner in data.learners:
        p, lessons = data.scope(learner)
        selected = recommend(p, lessons)["lesson"]
        questions = ["What happened in my last session?", "Please give me an example"]
        if learner == "sara":
            questions.insert(0, "What did I say about wait times?")
        for question in questions:
            result = ask(p, lessons, selected, question)
            if result["engine"].startswith("Ollama"):
                records.append(
                    {"evidence": result["evidence"], "followup": result["followup"]}
                )
                print(learner, question, result["followup"], flush=True)
    (ROOT / "fixtures/recordings.json").write_text(
        json.dumps(records, indent=2), encoding="utf8"
    )
