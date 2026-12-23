import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app import app
from tutor import bedrock
from tutor.coach import generate


class BedrockTests(unittest.TestCase):
    def test_cloud_gate_fails_closed(self):
        with patch.dict("os.environ", {"VERCEL": "1", "BEDROCK_MODEL_ID": "test", "RECALL_LIVE_ACCESS": ""}):
            self.assertFalse(bedrock.authorized())
        with patch.dict("os.environ", {"VERCEL": "1", "BEDROCK_MODEL_ID": "test", "RECALL_LIVE_ACCESS": "secret"}):
            self.assertFalse(bedrock.authorized("wrong"))
            self.assertTrue(bedrock.authorized("secret"))

    def test_live_scope_and_fallback(self):
        client = TestClient(app)
        payload = {"learner": "sara", "action": "ask", "lesson": "P01", "text": "What did I say about wait times?"}
        with patch.dict("os.environ", {"VERCEL": "1", "BEDROCK_MODEL_ID": "eu.anthropic.claude-haiku-5-5", "RECALL_LIVE_ACCESS": "secret"}):
            with patch("tutor.bedrock.question", return_value="How did you reduce wait times?") as call:
                locked = client.post("/api/tutor", json=payload).json()
                self.assertNotIn("Bedrock", locked["engine"])
                call.assert_not_called()
                live = client.post("/api/tutor", json=payload, headers={
                    "X-Recall-Access": "secret",
                    "X-Vercel-OIDC-Token": "fake-oidc",
                }).json()
                self.assertIn("Bedrock", live["engine"])
                self.assertIn("S02", live["sources"])
                self.assertEqual(locked["text"], live["text"])
                self.assertIn("wait", call.call_args.args[1]["prior_example"].lower())
                self.assertEqual(call.call_args.kwargs["oidc_token"], "fake-oidc")
                self.assertNotIn("fake-oidc", str(live))
            with patch("tutor.bedrock.question", return_value="Your answer is wrong."):
                fallback = client.post("/api/tutor", json=payload, headers={"X-Recall-Access": "secret"}).json()
                self.assertNotIn("followup", fallback)
                self.assertEqual(fallback["text"], locked["text"])

    def test_remote_role_and_bearer_fail_closed_without_access_code(self):
        for name in ("RECALL_AWS_ROLE_ARN", "AWS_BEARER_TOKEN_BEDROCK"):
            with patch.dict("os.environ", {
                "VERCEL": "", "BEDROCK_MODEL_ID": "test",
                "RECALL_LIVE_ACCESS": "", name: "configured",
            }):
                self.assertFalse(bedrock.authorized())

    def test_temporary_mode_expires(self):
        with patch.dict("os.environ", {
            "BEDROCK_MODEL_ID": "test", "RECALL_LIVE_ACCESS": "secret",
            "RECALL_BEDROCK_EXPIRES_AT": "2020-01-01T00:00:00Z",
        }):
            self.assertFalse(bedrock.configured())
            self.assertFalse(bedrock.authorized("secret"))
        with patch.dict("os.environ", {
            "BEDROCK_MODEL_ID": "test", "RECALL_LIVE_ACCESS": "secret",
            "RECALL_BEDROCK_EXPIRES_AT": "not-a-date",
        }):
            self.assertFalse(bedrock.configured())

    def test_oidc_exchange_and_converse_are_separate(self):
        aws = MagicMock()
        sts, runtime = MagicMock(), MagicMock()
        aws.client.side_effect = [sts, runtime]
        sts.assume_role_with_web_identity.return_value = {"Credentials": {
            "AccessKeyId": "mock-ak",
            "SecretAccessKey": "mock-sk",
            "SessionToken": "mock-session",
        }}
        runtime.converse.return_value = {"output": {"message": {"content": [
            {"text": "How did you reduce wait times?"}
        ]}}}
        with patch.dict("sys.modules", {
            "boto3": aws, "botocore": MagicMock(), "botocore.config": MagicMock(),
        }), patch.dict("os.environ", {
            "BEDROCK_MODEL_ID": "eu.anthropic.claude-haiku-5-5",
            "BEDROCK_REGION": "eu-central-1", "RECALL_AWS_ROLE_ARN": "mock-role",
        }):
            result = bedrock.question("test prompt", {"level": "B1"}, oidc_token="fake-oidc")
        self.assertEqual(result, "How did you reduce wait times?")
        self.assertEqual(sts.assume_role_with_web_identity.call_args.kwargs["WebIdentityToken"], "fake-oidc")
        self.assertEqual(aws.client.call_args.kwargs["aws_session_token"], "mock-session")
        self.assertEqual(runtime.converse.call_args.kwargs["modelId"], "eu.anthropic.claude-haiku-5-5")
        self.assertNotIn("fake-oidc", str(runtime.converse.call_args))

    def test_missing_oidc_fails_without_runtime_call(self):
        aws = MagicMock()
        with patch.dict("sys.modules", {
            "boto3": aws, "botocore": MagicMock(), "botocore.config": MagicMock(),
        }), patch.dict("os.environ", {
            "BEDROCK_MODEL_ID": "test", "RECALL_AWS_ROLE_ARN": "mock-role",
            "VERCEL_OIDC_TOKEN": "",
        }):
            self.assertEqual(bedrock.question("test", {}), "")
        aws.client.assert_not_called()
