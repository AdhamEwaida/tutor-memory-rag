"""Optional, server-only Bedrock generation for the synthetic demo."""
import hmac
import json
import logging
import os
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


def configured():
    if not os.getenv("BEDROCK_MODEL_ID"):
        return False
    deadline = os.getenv("RECALL_BEDROCK_EXPIRES_AT")
    if deadline:
        try:
            expiry = datetime.fromisoformat(deadline.replace("Z", "+00:00"))
            if expiry.tzinfo is None or expiry <= datetime.now(timezone.utc):
                return False
        except ValueError:
            return False
    return True


def authorized(access=None):
    if not configured():
        return False
    secret = os.getenv("RECALL_LIVE_ACCESS", "")
    if secret:
        return bool(access and hmac.compare_digest(access.encode(), secret.encode()))
    # An externally hosted deployment must never fall open if the
    # reviewer code is missing, including when Vercel system vars are off.
    return not any(os.getenv(name) for name in (
        "VERCEL", "RECALL_AWS_ROLE_ARN", "AWS_BEARER_TOKEN_BEDROCK",
    ))


def question(system, evidence, *, oidc_token=None):
    """Use the standard AWS credential chain, or a server-only bearer token."""
    model = os.environ["BEDROCK_MODEL_ID"]
    region = os.getenv("BEDROCK_REGION", os.getenv("AWS_REGION", "eu-central-1"))
    try:
        import boto3
        from botocore.config import Config

        credentials = {}
        role = os.getenv("RECALL_AWS_ROLE_ARN")
        if role:
            # Vercel exposes its short-lived token on the invocation
            # header at runtime, and as an environment var in local dev.
            token = oidc_token or os.getenv("VERCEL_OIDC_TOKEN")
            if not token:
                raise RuntimeError("Missing Vercel OIDC token")
            sts = boto3.client(
                "sts", region_name=region,
                config=Config(
                    connect_timeout=4, read_timeout=5,
                    retries={"total_max_attempts": 1, "mode": "standard"},
                ),
            )
            assumed = sts.assume_role_with_web_identity(
                RoleArn=role,
                RoleSessionName="RecallBedrock",
                WebIdentityToken=token,
                DurationSeconds=900,
            )["Credentials"]
            credentials = {
                "aws_access_key_id": assumed["AccessKeyId"],
                "aws_secret_access_key": assumed["SecretAccessKey"],
                "aws_session_token": assumed["SessionToken"],
            }
        client = boto3.client(
            "bedrock-runtime",
            region_name=region,
            **credentials,
            config=Config(
                connect_timeout=4,
                read_timeout=10,
                retries={"total_max_attempts": 1, "mode": "standard"},
            ),
        )
        response = client.converse(
            modelId=model,
            system=[{"text": system}],
            messages=[{"role": "user", "content": [{"text": json.dumps(evidence, ensure_ascii=False)}]}],
            inferenceConfig={"maxTokens": 384 if "claude-haiku-5-5" in model else 128},
        )
        return "".join(
            block.get("text", "")
            for block in response["output"]["message"]["content"]
        ).strip()
    except Exception as exc:
        # Log only the error class, never credentials, prompts or student data.
        logger.warning("Bedrock generation unavailable: %s", type(exc).__name__)
        return ""


def engine_label():
    model = os.getenv("BEDROCK_MODEL_ID", "")
    if "claude-haiku-5-5" in model:
        return "Bedrock / Claude Haiku 5.5"
    if "nova-2-lite" in model:
        return "Bedrock / Amazon Nova 2 Lite"
    return "Bedrock / " + model
