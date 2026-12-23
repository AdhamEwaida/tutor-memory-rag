"""Interpretable indicators, not proficiency grades. No acoustic inference."""

import re

PATTERNS = {
    "past": r"\b(built|led|sent|went|took|met|made|wrote|gave|did|cut|saw|ran|found|spoke|had|was|were|[a-z]{3,}ed)\b",
    "request": r"\b(could|can|may|would) (you|i|we)\s+[a-z]+",
    "reason": r"\b(because|since|as)\s+\w+\s+\w+",
    "condition": r"\bif\b.+\b(will|can|could|would|'ll)\b",
    "impact": r"\b(reduc\w+|increas\w+|sav\w+|cut|grew|rais\w+|improv\w+|gain\w+|lower\w+)\b.{0,55}?\b(\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten)\s*(%|percent\b|hours?\b|days?\b|minutes?\b|seconds?\b|dollars?\b|users?\b)",
}
TIPS = {
    "past": "Use a past verb like built or led for a finished action.",
    "request": "Try starting with Could you or Could I.",
    "reason": "Use because and add a reason.",
    "condition": "Try If …, we will … or If …, we can …",
    "impact": "Link a result to a number and unit, e.g. saved five hours.",
}


def inspect_answer(skill, text):
    text = " ".join(text.lower().split())
    hit = re.search(PATTERNS[skill], text)
    if skill == "past" and re.search(
        r"\b(yesterday|last \w+)\s+(i|we) (lead|build|go|send|write)\b", text
    ):
        hit = None
    return {
        "hit": bool(hit),
        "signal": hit.group() if hit else "",
        "feedback": f"Found the target pattern “{hit.group()}”."
        if hit
        else TIPS[skill],
    }


def summarize(lesson, answers):
    if len(answers) != 3 or any(len(a.strip()) < 2 or len(a) > 400 for a in answers):
        raise ValueError("Three answers of 2–400 characters are required.")
    checks = [inspect_answer(lesson["skill"], answer) for answer in answers]
    hits = sum(c["hit"] for c in checks)
    sample = next((a for a, c in zip(answers, checks) if not c["hit"]), answers[-1])
    label = f"{hits}/3 responses contained the target pattern."
    return {
        "lesson": lesson["id"],
        "skill": lesson["skill"],
        "topic": lesson["topic"],
        "scores": {lesson["skill"]: round(hits * 100 / 3)},
        "hits": hits,
        "note": label
        + " "
        + ("Try the next skill." if hits == 3 else TIPS[lesson["skill"]]),
        "excerpt": sample,
        "checks": checks,
        "words": sum(len(a.split()) for a in answers),
    }


def replay(person, lessons, history):
    index = {l["id"]: l for l in lessons}
    for n, record in enumerate(history, 1):
        if record["owner"] != person["id"] or record["lesson"] not in index:
            raise ValueError(
                "This practice record does not belong to this learner or lesson."
            )
        result = summarize(index[record["lesson"]], record["answers"])
        person["sessions"].append({"id": f"Practice {n}", **result})
