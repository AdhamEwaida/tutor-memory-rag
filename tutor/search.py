"""BM25 plus an explicit learner objective. No opaque similarity thresholds."""

import math
import re
from collections import Counter

from .data import SKILLS

STOP = set(
    "is it or to me the and i a my we in for on an how about at can could would do did what you your with want need am was this from that please tell give example hint".split()
)
ALIAS = {}
for tags in [
    "interview hiring interviews recruitment recruiter resume career مقابلة مقابلات وظيفة عمل",
    "work client clients proposal pitch business company meeting عميل عرض شركة اجتماع",
    "travel traveling trip journey travelling سفر السفر رحلة",
    "train station railway ticket platform قطار محطة",
    "directions اتجاهات",
    "social hobbies hobby friends تعارف هواية",
    "past yesterday finished الماضي ماضي امبارح مبارح",
    "request requests polite asking طلب بأدب",
    "impact savings quantify results numbers measurable metrics أرقام نتائج",
    "reason reasons because why سبب أسباب",
    "condition conditions conditional negotiate negotiation تفاوض شرط",
    "mistake errors error mistakes غلط أخطاء",
]:
    for word in tags.split():
        ALIAS[word] = tags.split()[0]


def terms(text):
    words = re.findall(r"[^\W_]+", text.casefold())
    return [ALIAS.get(w, w) for w in words if w not in STOP and len(w) > 1]


def rank(query, docs, fields):
    if not docs:
        return []
    bags = [Counter(terms(" ".join(str(d.get(f, "")) for f in fields))) for d in docs]
    df = Counter(w for bag in bags for w in bag)
    avg = max(1, sum(sum(b.values()) for b in bags) / len(bags))
    matches = []
    for doc, bag in zip(docs, bags):
        hit = sorted(set(terms(query)) & bag.keys())
        norm = 1.3 * (0.25 + 0.75 * sum(bag.values()) / avg)
        score = sum(
            math.log1p((len(docs) - df[w] + 0.5) / (df[w] + 0.5))
            * (bag[w] * 2.3)
            / (bag[w] + norm)
            for w in hit
        )
        matches.append((score, hit, doc))
    return sorted(matches, key=lambda x: -x[0])


def progress(person):
    # Fixed historical observations and reviewed, rubric-based attempts share a 0..100 scale.
    state = {}
    for event in person["sessions"]:
        for skill, value in event["scores"].items():
            state[skill] = round(0.55 * value + 0.45 * state.get(skill, value))
    return state


def recommend(person, lessons, query=""):
    scores = progress(person)
    target = min(scores, key=scores.get) if scores else "reason"
    reference = person["topic"]
    explicit = set(terms(query))
    # A topic request can temporarily override the usual goal, not the stored profile.
    requested = next(
        (x for x in ("interview", "travel", "work", "social") if x in explicit), None
    )
    focus = requested or reference
    selected_skill = next((skill for skill in SKILLS if skill in explicit), None)
    past = person["sessions"]
    ranked = rank(query, lessons, ("title", "topic", "skill", "tags", "rule"))
    best_bm = ranked[0][0] or 1
    results = []
    for bm, hit, row in ranked:
        parts = {
            "topic": (5 if requested else 2) if row["topic"] == focus else 0,
            "skill": 3 if row["skill"] == target else 0,
            "requested skill": 4 if row["skill"] == selected_skill else 0,
            "level": 0.45 if row["level"] == person["level"] else 0,
            "search": round(3.5 * bm / best_bm, 3),
            "repeat": -1
            if past
            and past[-1].get("lesson") == row["id"]
            and past[-1].get("hits", 0) >= 2
            else 0,
        }
        results.append(
            dict(row, score=round(sum(parts.values()), 3), signals=parts, matches=hit)
        )
    results.sort(key=lambda row: -row["score"])
    lesson = results[0]
    memories = recall(person, query, lesson)
    why = []
    if not scores:
        why.append(
            "No prior attempts yet. This starting point uses your stated goal and level."
        )
    elif lesson["skill"] == target:
        why.append(
            f"Your lowest practice signal is {SKILLS[target].lower()} ({scores[target]}/100)."
        )
    if query.strip() and lesson["matches"]:
        why.append(
            "Your topic matched this lesson through "
            + ", ".join(lesson["matches"][:4])
            + "."
        )
    elif lesson["topic"] == reference:
        why.append(
            "It supports your goal to "
            + person["goal"][0].lower()
            + person["goal"][1:]
            + "."
            if why
            else "Your goal is to "
            + person["goal"][0].lower()
            + person["goal"][1:]
            + "."
        )
    else:
        why.append("This is a nearby practice topic from the available lessons.")
    if query.strip() and not any(x["matches"] for x in results):
        why.insert(
            0,
            "No direct match in this small library. Showing a goal-based alternative.",
        )
    evidence = next((s for s in memories if s["skill"] == lesson["skill"]), None)
    if evidence:
        why.append(f"{evidence['id']} · {evidence['note']}")
    return {
        "lesson": lesson,
        "memories": memories,
        "why": why,
        "scores": scores,
        "alternatives": [
            {"id": r["id"], "title": r["title"], "score": r["score"]}
            for r in results[1:3]
        ],
    }


def recall(person, query, lesson):
    docs = list(reversed(person["sessions"]))
    ranked = rank(query, docs, ("excerpt", "note", "skill", "topic"))
    out = []
    for bm, hit, doc in ranked:
        value = (
            bm
            + 1.4 * (doc["skill"] == lesson["skill"])
            + 0.4 * (doc["topic"] == lesson["topic"])
        )
        if value:
            out.append(dict(doc, matches=hit, score=round(value, 3)))
    return sorted(out, key=lambda d: -d["score"])[:2]
