# Recall · Personalized English tutor

[Open the interactive demo](https://tutor-memory-rag.vercel.app/) · [Arabic walkthrough](docs/demo-ar.md) · [Integration guide](docs/integration.md)

What should an English learner practice **next**, and what evidence supports that choice? Recall is a small, inspectable retrieval-augmented tutoring prototype. It separates a learner's stated goal, observations from earlier sessions, and shared learning material. You can change a topic, ask about a different memory during practice, review feedback, and see the next recommendation change.

**Four fictional learners · 12 original exercises · 5 tracked patterns · 0 credentials required for guided mode.** All names, histories, assessments and activity records are synthetic. Please only use fictional answers.

## Try the 90-second walkthrough

1. Open Sara's profile. Her practice history shows repeated use of present verbs in project stories. **View sources** reveals the actual memories, the top three lessons and ranking components.
2. Choose **Start practice**. Ask “What did I say about wait times?” in the tutor box. The supporting example comes from S02, even though S03 was most recent.
3. Choose **Run sample session**. A preview shows three pattern checks and the proposed change. **Save & update plan** moves the past-action signal from 41 to 73 and shifts practice to quantifying achievements.
4. Reset Sara. Try three answers without a past verb to compare. Switch to Omar to see a different retrieval scope, or Noor for a cold start.

The guided demo performs real retrieval and scoring at request time. Its default responses use deterministic composition. Free-form LLM generation requires an available on-device browser model or the local Ollama option below. No paid API is required. The demo does not stream voice or award a language certificate.

## Design

```mermaid
flowchart TD
  A[Demo learner] --> B[Scoped history]
  B --> C[Skill signals]
  D[Shared lessons] --> E[BM25 retrieval]
  B --> E
  F[Current topic or question] --> E
  C --> G[Recommendation]
  E --> G
  G --> H[Practice and cited coaching]
  H --> I[Review pattern evidence]
  I -->|Accept| B
  I -->|Discard| J[No update]
```

- **Scope before ranking** — a data source returns one synthetic learner and shared lessons. Changing learner IDs is an intentional public demo feature. This is not production authentication.
- **Ranking** — BM25 over the small corpus, a bilingual keyword map, goal or selected topic, target skill, level proximity and a small repeat penalty. See [the exact weights](tutor/search.py). Scores are relative ranking units. The lexical approach is easy to audit and can miss paraphrases.
- **In-session retrieval** — an explicit memory question prioritizes previous utterances. “Last session” selects the most recent event. Out-of-domain prompts can return no source. The service attaches source IDs independently of model output.
- **Review** — three text responses produce transparent pattern matches. Each reviewed session updates the targeted signal to 55% of the latest observation plus 45% of the earlier signal, rounded to an integer. A new signal starts with its first observation. These heuristic weights are illustrative and uncalibrated.
- **State** — the browser stores the last accepted records per learner, capped at 25 practices. The stateless API reconstructs signals from submitted answers and rejects supplied scores. Practice data is sent to the API for processing. The application has no persistent server database. Reset clears the active learner's saved demo practices.
- **Generation** — model feedback is advisory. It cannot write memory or assign the numeric signals. A successful text pattern can still be part of a poor answer. No pronunciation, fluency or CEFR change is inferred.

## Run

Use Python 3.12 or 3.13 from the repository root.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app:app --host 127.0.0.1 --port 8766
```

On Windows, activate the environment with `.venv\Scripts\Activate.ps1`. Visit [the local tutor](http://127.0.0.1:8766/) or [interactive API docs](http://127.0.0.1:8766/docs).

### Optional local model

Install Ollama and start its local service. Run the following in PowerShell from an activated environment. The first command downloads model weights. Set the variable to another installed chat model if preferred.

```powershell
ollama pull qwen2.5:1.5b
$env:TUTOR_OLLAMA_MODEL = "qwen2.5:1.5b"
python -m uvicorn app:app --host 127.0.0.1 --port 8767
```

Open the local page on port 8767. Ask a question or send an individual practice answer. The response label identifies the actual engine. The sample-session button intentionally skips generation for a reproducible comparison. When a model times out, the same retrieval trace supports guided practice. Browser AI is opt-in and only shown if its model is already available. Session answers are untrusted input, so keep the model isolated from actions and sensitive data.

## Tests and evaluation

```sh
python -m unittest discover -s tests
python -m scripts.evaluate
```

The development set contains 12 lesson ranking checks and 6 memory lookups. The reported matches are regression results on handcrafted cases used to refine the algorithm. They do not measure effectiveness on real students. Add an independently labeled, held-out set before choosing ranking weights for deployment.

## Layout

- [Data adapter](tutor/data.py) and [synthetic fixtures](fixtures)
- [Retrieval and recommendation](tutor/search.py), [assessment](tutor/assessment.py) and [coach](tutor/coach.py)
- [Voice adapter](tutor/sonic.py) for pre-session context and turn-level lookup
- [FastAPI routes](app.py) and [browser UI](public)
- [Behavioral tests](tests) and [evaluation](scripts/evaluate.py)

Built as a standalone portfolio demonstration by Adham Ewaida. The illustration is AI-generated. No proprietary course materials, credentials or real learner records are included.
