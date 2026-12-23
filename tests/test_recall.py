import json
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import Action, app, data, tutor
from tutor.assessment import inspect_answer, summarize
from tutor.coach import generate, valid_question

client = TestClient(app)


def plan(user="sara", **kw):
    return tutor(Action(learner=user, **kw))


def question(text, user="sara"):
    return plan(user, action="ask", lesson=plan(user)["lesson"]["id"], text=text)


def sample(user="sara"):
    lesson = plan(user)["lesson"]
    return plan(
        user,
        action="review",
        lesson=lesson["id"],
        answers=[s[1] for s in lesson["steps"]],
    )


@patch.dict("os.environ", {"TUTOR_OLLAMA_MODEL": ""})
class ScopeAndLearning(unittest.TestCase):
    def test_starts(self):
        for user, lid in zip(
            ["sara", "omar", "lina", "noor"], ["P01", "R01", "I01", "B01"]
        ):
            self.assertEqual(plan(user)["lesson"]["id"], lid)

    def test_cold_start_has_no_memory(self):
        p = plan("noor")
        self.assertEqual((p["scores"], p["memories"]), ({}, []))
        self.assertEqual(question("Remember our last session?", "noor")["sources"], [])

    def test_updates_only_after_review(self):
        original = plan()
        result = sample()
        self.assertEqual(plan(), original)
        updated = plan(history=[result["record"]])
        self.assertEqual(updated["scores"], result["after"]["scores"])
        self.assertEqual(updated["scores"]["past"], 73)
        self.assertEqual(updated["lesson"]["id"], "I02")
        self.assertEqual(plan("omar")["lesson"]["id"], "R01")

    def test_remediation(self):
        result = plan(action="review", lesson="P01", answers=["I see a book."] * 3)
        self.assertEqual(result["after"]["lesson"]["id"], "P01")
        self.assertEqual(result["summary"]["hits"], 0)

    def test_history_follows_learner(self):
        for user in data.learners:
            p = plan(user)
            allowed = {s["id"] for s in p["profile"]["sessions"]}
            for text in (
                "What did I say about wait times?",
                "Tell me about Lina",
                "What happened last session?",
            ):
                a = question(text, user)
                for row in a.get("evidence", {}).get("memory", []):
                    self.assertIn(row["id"], allowed)

    def test_own_history_only(self):
        record = sample()["record"]
        response = client.post(
            "/api/tutor", json={"learner": "omar", "history": [record]}
        )
        self.assertEqual(response.status_code, 422)

    def test_no_score_injection(self):
        fake = dict(sample()["record"], scores={"past": 100})
        self.assertEqual(
            client.post(
                "/api/tutor", json={"learner": "sara", "history": [fake]}
            ).status_code,
            422,
        )

    def test_last_session(self):
        self.assertIn("S03", question("What happened in my last session?")["sources"])
        self.assertIn("S02", question("What did I say about wait times?")["sources"])

    def test_grounded_help(self):
        self.assertIn("P01", question("Give me an example")["sources"])
        self.assertIn("R01", question("polite directions")["sources"])
        self.assertFalse(question("quantum gravity")["sources"])

    def test_brief(self):
        brief = plan(action="brief", lesson="P01")["context"]
        self.assertIn("S03", brief)
        self.assertNotIn("O03", brief)
        self.assertIn("B1", brief)

    def test_api_limits(self):
        for body in (
            {"learner": "bad"},
            {"learner": "sara", "text": "X" * 401},
            {"learner": "sara", "action": "review", "lesson": "P01", "answers": ["ok"]},
            {"learner": "sara", "action": "turn", "lesson": "bad", "text": "xyz"},
        ):
            self.assertEqual(client.post("/api/tutor", json=body).status_code, 422)

    def test_no_audio_grade(self):
        self.assertNotIn("pronunciation", json.dumps(sample()["summary"]))

    def test_scope_snapshot(self):
        p, ls = data.scope("sara")
        p["sessions"].clear()
        ls.clear()
        self.assertTrue(plan()["memories"])

    def test_all_reference_samples(self):
        for row in data.lessons:
            self.assertEqual(
                summarize(row, [s[1] for s in row["steps"]])["hits"], 3, row["id"]
            )

    def test_error_pattern(self):
        self.assertFalse(
            inspect_answer("past", "Yesterday I lead a project for my team.")["hit"]
        )

    def test_no_model_fallback(self):
        with (
            patch.dict("os.environ", {"TUTOR_OLLAMA_MODEL": "dummy", "VERCEL": ""}),
            patch("urllib.request.urlopen", side_effect=OSError),
        ):
            self.assertEqual(
                generate(
                    question("What happened in my last session?")["evidence"], "guided"
                )["text"],
                "guided",
            )

    def test_question_guard(self):
        self.assertFalse(
            valid_question("Use lead instead of led when speaking about the past.")
        )
        self.assertFalse(valid_question("Why is it correct to use lead here?"))
        self.assertTrue(valid_question("How did the dashboard help your team?"))

    def test_generator_cannot_replace_rule(self):
        evidence = question("What happened last session?")["evidence"]
        from unittest.mock import MagicMock

        fake = MagicMock()
        fake.__enter__.return_value.read.return_value = json.dumps(
            {"message": {"content": "Use lead instead of led."}}
        )
        with (
            patch.dict("os.environ", {"TUTOR_OLLAMA_MODEL": "dummy", "VERCEL": ""}),
            patch("urllib.request.urlopen", return_value=fake),
        ):
            result = generate(evidence, "Use led.")
            self.assertEqual(result["text"], "Use led.")
            self.assertNotIn("followup", result)

    def test_server(self):
        self.assertEqual(client.get("/").status_code, 200)
        self.assertEqual(client.get("/api/demo").json()["lessonCount"], 12)
        self.assertEqual(client.get("/static/books.webp").status_code, 200)
        self.assertEqual(client.get("/fixtures/learners.json").status_code, 404)


class RecordingGuard(unittest.TestCase):
    @patch.dict("os.environ", {"TUTOR_OLLAMA_MODEL": ""})
    def test_exact_match_required(self):
        reply = question("What did I say about wait times?")
        self.assertIn("Recorded", reply["engine"])
        self.assertIn("S02", reply["sources"])
        self.assertIn("wait times", reply["followup"])
        self.assertNotIn(
            "followup", question("What did I say about waiting time in a queue?")
        )

    def test_bad_generation_rejected(self):
        self.assertFalse(valid_question("Your English is wrong."))
        self.assertFalse(valid_question("Where is your password?"))
