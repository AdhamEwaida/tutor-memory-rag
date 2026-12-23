"""Small transparent regression set, with one expected top result per case."""

import os

from tutor.coach import ask
from tutor.data import Fixtures
from tutor.search import recommend

os.environ.pop("TUTOR_OLLAMA_MODEL", None)
data = Fixtures()
cases = [
    ("sara", "", "P01"),
    ("omar", "", "R01"),
    ("lina", "", "I01"),
    ("noor", "", "B01"),
    ("sara", "travel delay", "P02"),
    ("sara", "مقابلة وظيفة", "P01"),
    ("omar", "polite directions", "R01"),
    ("lina", "client negotiation conditions", "C01"),
    ("noor", "train travel ticket", "B02"),
    ("sara", "quantify job results", "I02"),
    ("omar", "سفر محطة قطار", "R01"),
    ("lina", "sales pitch", "I01"),
]
lookups = [
    ("sara", "What did I say about wait times?", "S02"),
    ("sara", "What did I say about a dashboard?", "S01"),
    ("sara", "What happened last session?", "S03"),
    ("omar", "What did I say about the key?", "O01"),
    ("omar", "What happened in my last session?", "O03"),
    ("lina", "What did I say about the client?", "L02"),
]


def evaluate():
    correct = 0
    for learner, query, expected in cases:
        actual = recommend(*data.scope(learner), query)["lesson"]["id"]
        correct += actual == expected
        if actual != expected:
            print("lesson miss", learner, query, expected, actual)
    print(f"Lesson top-1 {correct}/{len(cases)}")
    hits = 0
    for learner, query, expected in lookups:
        person, lessons = data.scope(learner)
        lesson = recommend(person, lessons)["lesson"]
        cites = ask(person, lessons, lesson, query)["sources"]
        hits += expected in cites
        if expected not in cites:
            print("memory miss", learner, query, expected, cites)
    print(f"Memory hit {hits}/{len(lookups)}")


if __name__ == "__main__":
    evaluate()
