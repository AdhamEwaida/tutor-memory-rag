# Enable live Bedrock on Vercel

The public demo is intentionally useful without cloud inference. To enable
live reviewer-only questions, an authorized AWS administrator must approve
and create a dedicated IAM role. Do not reuse a personal or production
application access key. No real learner data should be used in this demo.

## AWS administrator checklist

1. Verify that the AWS account is authorized to fund this external demo.
2. Check the Vercel project's OIDC issuer mode in its security settings.
   The example below assumes **Team** issuer mode, with
   `https://oidc.vercel.com/adhamewaidas-projects` as issuer and
   `https://vercel.com/adhamewaidas-projects` as audience.
3. Create or reuse the matching IAM OIDC identity provider. Do not change
   an existing provider's configuration unless necessary and approved.
4. Create a dedicated role, for example `RecallVercelBedrockRole`, with
   the following trust policy. Replace `<ACCOUNT_ID>` with the AWS
   account ID. The subject matches this one production project only.

```json
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/oidc.vercel.com/adhamewaidas-projects"
    },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "oidc.vercel.com/adhamewaidas-projects:aud": "https://vercel.com/adhamewaidas-projects",
        "oidc.vercel.com/adhamewaidas-projects:sub": "owner:adhamewaidas-projects:project:tutor-memory-rag:environment:production"
      }
    }
  }]
}
```

5. Attach only the following model invocation permissions to that role.
   These resources match the active EU Haiku 5.5 inference profile and
   its six destination models as checked on December 23, 2026. Verify
   the destination list again if the profile changes. The condition on
   the foundation model resources prevents direct invocation outside
   the selected inference profile. This demo uses Converse, which
   requires `bedrock:InvokeModel`, not streaming permissions.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "InvokeSelectedProfile",
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": "arn:aws:bedrock:eu-central-1:<ACCOUNT_ID>:inference-profile/eu.anthropic.claude-haiku-5-5"
    },
    {
      "Sid": "InvokeOnlyThroughSelectedProfile",
      "Effect": "Allow",
      "Action": "bedrock:InvokeModel",
      "Resource": [
        "arn:aws:bedrock:eu-north-1::foundation-model/anthropic.claude-haiku-5-5",
        "arn:aws:bedrock:eu-west-3::foundation-model/anthropic.claude-haiku-5-5",
        "arn:aws:bedrock:eu-south-1::foundation-model/anthropic.claude-haiku-5-5",
        "arn:aws:bedrock:eu-south-2::foundation-model/anthropic.claude-haiku-5-5",
        "arn:aws:bedrock:eu-west-1::foundation-model/anthropic.claude-haiku-5-5",
        "arn:aws:bedrock:eu-central-1::foundation-model/anthropic.claude-haiku-5-5"
      ],
      "Condition": {
        "StringEquals": {
          "bedrock:InferenceProfileArn": "arn:aws:bedrock:eu-central-1:<ACCOUNT_ID>:inference-profile/eu.anthropic.claude-haiku-5-5"
        }
      }
    }
  ]
}
```

6. Check that organization SCPs allow the inference profile's EU destinations.
   Do not loosen an organization SCP just for this demo. Share only the
   new role ARN with the deployer.

## Vercel configuration

In the `tutor-memory-rag` project, enable Secure Backend Access with OIDC
Federation. Verify the issuer mode matches the trust policy.

Set the following **production-only** server environment variables:

| Name | Value |
| --- | --- |
| BEDROCK_REGION | eu-central-1 |
| BEDROCK_MODEL_ID | eu.anthropic.claude-haiku-5-5 |
| RECALL_AWS_ROLE_ARN | Authorized role ARN |
| RECALL_LIVE_ACCESS | Newly generated high-entropy reviewer code (Sensitive) |

The request-time Vercel OIDC token is exchanged with STS for a 15-minute
session. The application does not persist the token or temporary credentials.
No AWS access keys are required in Vercel. Redeploy after setting the variables.

Share the reviewer code privately with authorized reviewers only, not in a
public README or a URL. The public site remains usable in guided mode.
The access code is a prototype gate, not a substitute for real account
authentication, durable per-user rate limiting or a hard spending limit.
Review AWS usage and disable live mode when the demo is no longer needed.

## Verification

### Temporary alternative for an authorized reviewer demo

If IAM federation is not yet available, the authorized AWS account holder
may generate a short-term Bedrock API key for the invocation region using
their existing credentials. It is service-specific, inherits the creator's
Bedrock permissions, and expires at the earlier of 12 hours or the session
expiration. This is not a production alternative to the scoped role.
Use the private Vercel production Secret `AWS_BEARER_TOKEN_BEDROCK` in
place of `RECALL_AWS_ROLE_ARN`, and set `RECALL_BEDROCK_EXPIRES_AT`
to an ISO-8601 UTC timestamp no later than the token expiration.
Keep `RECALL_LIVE_ACCESS` mandatory and share the reviewer code privately.
The application falls back to guided mode after the deadline. Delete the
temporary secret when the demo finishes; renewing it is a manual action.

From the repository root:

```sh
python -m scripts.smoke_bedrock https://tutor-memory-rag.vercel.app
```

Enter the reviewer code when prompted. The check verifies anonymous
requests do not enter live mode and that an authorized synthetic student
question retrieves session S02 and obtains a validated Bedrock follow-up.
If the check fails, guided tutoring should remain available. Remove
`BEDROCK_MODEL_ID` and redeploy to disable live mode.

## References

- [Vercel OIDC with AWS](https://vercel.com/docs/oidc/aws)
- [AWS cross-region inference](https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html)
- [Amazon Bedrock Converse](https://docs.aws.amazon.com/bedrock/latest/userguide/conversation-inference.html)
