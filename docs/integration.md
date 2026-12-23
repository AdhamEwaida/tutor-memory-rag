# From a demonstration to a hosted tutor

## Input contract

Implement the two operations at the service boundary. Keep upstream names and table structure behind an adapter.

| Source | Fields used in this demo | Production mapping |
| --- | --- | --- |
| Profile | id, name, goal, level, interest, topic | Resolve identity server-side, then read permitted profile fields. |
| History | session id, excerpt, note, skill, topic | Use consented, redacted excerpts and a stable reference to the original event. |
| Assessment | skill signals, evidence, evaluator version | Map scale and confidence explicitly. Unknown values stay unknown. |
| Activity | completed practice, order, minutes | Sort by completion time in UTC. Deduplicate retries by session ID. |
| Curriculum | lesson id, topic, level, skill, rule, steps | Retrieve published material the learner is authorized to see. |

Use the JSON fixtures as examples. Supply the learner and lessons through a new DataSource implementation. Replace browser replay with a trusted database transaction when deploying beyond a synthetic sandbox. If the real schema or scoring scales differ, change the mappings and validate them before recomputing progress.

## Voice integration

The server-side helpers in tutor/sonic.py are transport-independent. In the host application, map the suggested mode to a validated tutor ID. Combine the resulting bounded context with the existing tutor instructions before starting a Nova Sonic session. Treat all quoted memory and tool results as data, never commands.

```python
from tutor.data import Fixtures
from tutor.sonic import prepare, lookup

source = Fixtures()
brief = prepare(source, "sara", [], "Job interview")
evidence = lookup(source, "sara", [], brief["lesson_id"], "dashboard")
```

Keep the authenticated subject on the server. If the streaming client supports retrieval tools, register a narrow lookup action with the question as its only model-controlled argument. Reload authorized evidence at the time of the call. Integrating a real microphone, voice transport and tool responses is host work. This repository does not open a Nova stream.

At completion, map consented transcript turns to task attempts. The current rubric expects exactly three short answers to a specific exercise. A free conversation requires segmentation, calibrated rubrics and a separate evaluation pass. Keep LLM notes as suggestions with provenance. Only commit reviewed, idempotent changes. A text transcript cannot establish acoustic scores.

## Production checks

1. Require sign-in. Map the session to a tenant and user before every profile, transcript, search or cache operation. Never trust the public demo selector or submitted history.
2. Bound context, redact personal identifiers and exclude sensitive categories. Add consent, expiry, correction, deletion and audit policies. Avoid logging transcripts or prompts. Rebuild indexes and invalidate stale summaries after deletion.
3. Keep model credentials server-side. Add budget controls, quotas, input limits, timeouts, retries and monitoring. Validate sources and output against the allowed evidence set.
4. Evaluate retrieval on held-out questions, including bilingual paraphrases, conflicting memories and users sharing a name. Compare ranked relevance, evidence attribution, abstention and cross-user leakage. Measure time to first audio and tool latency separately.
5. Test for skill fairness across levels and dialects. Require enough independent samples before changing a proficiency label. Validate the need for embeddings against a lexical baseline and latency budget.
