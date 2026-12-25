# ConceptTrace AI · Learn

Gireesh owns the learning experience from the diagnosis handoff to the improvement report. The standalone development app starts with a guest and five simulated reports. The original fraction prototype still runs separately from the repository root.

For the full project use the [integrated startup guide](../README.md#run-the-integrated-app-on-windows).

## Run the standalone demo on Windows

Use Python 3.12, uv and Node 22.13 or newer. Run the following commands at the repository root. On an existing installation, skip the environment creation and dependency installation commands.

```powershell
uv venv --python 3.12 .venv
uv pip install -r backend/requirements-learning.txt
.\.venv\Scripts\python.exe -m uvicorn app.learning.demo:app --app-dir backend --host 127.0.0.1 --port 8000
```

In another terminal, start the frontend.

```powershell
Set-Location frontend
$env:NEXT_PUBLIC_LEARNING_DEMO = "true"
npm.cmd ci
npm.cmd run dev
```

Open [the roadmap](http://127.0.0.1:3000/learn/roadmap). The [API explorer](http://127.0.0.1:8000/docs) and [health check](http://127.0.0.1:8000/health) are on port 8000. Use the same browser and hostname to resume. The guest token is stored in local storage. Demo data persists in `data/learning.sqlite3` unless a database URL is supplied. Use synthetic data for the demo. A private window creates a fresh guest.

### Two-minute demo

1. Choose **Demo reports → Single gap**. Start the unit fractions lesson. Ask for an analogy, then compare sixths and eighths in the visualizer. Select **Show equivalent fractions**.
2. Complete the lesson and teach the idea in your own words. Respond to the counterexample about tenths and hundredths.
3. Take the five questions. Miss one to demonstrate a hinted retry. The independent score uses only the first five responses. For four correct out of five and one successful retry, the report shows 80% independent, 100% with retries, and +20 percentage points against the single-gap baseline of 60%.
4. Open each answer in the report to review the reasoning. Switch to **Conflicting reasoning** for algebra or **Insufficient evidence** for slope. An unscored baseline yields no improvement figure.

| Fixture | Starting point | Learning path |
| --- | --- | --- |
| Multiple gaps | 40% | Denominator, unit fractions, equivalence, comparison |
| Single gap | 60% | Unit fractions |
| Strong understanding | 100% | Transfer to unlike fractions |
| Conflicting reasoning | 60% | Inverse operations and equations |
| Insufficient evidence | Unscored | Coordinates and slope |

### Models and voice

Copy `backend/.env.learning.example` to `backend/.env` if it does not already exist. Edit that file and restart the API after changing providers. Keep permanent keys out of the browser, Git, chat and screenshots.

| LEARNING_LLM | Setup |
| --- | --- |
| ollama | Default. The local server at `http://127.0.0.1:11434/v1` uses `qwen2.5-coder:7b`. Set OLLAMA_MODEL to another installed chat model as needed. |
| gemini | Add GEMINI_API_KEY and optionally GEMINI_MODEL. The adapter uses the [Gemini compatibility endpoint](https://ai.google.dev/gemini-api/docs/openai). Check your [Gemini quota and pricing](https://ai.google.dev/gemini-api/docs/pricing) before enabling it. |
| groq | Add GROQ_API_KEY and optionally GROQ_MODEL. Check [Groq model limits](https://console.groq.com/docs/rate-limits) for your account. |
| off | Use authored explanations and the keyword checklist only. |

The local AI checkbox starts on. Hosted model calls require the learner to enable the provider checkbox. Chat sends the current text, up to three recent exchanges, the objective, a misconception if present, and retrieved notes. Teach-back sends both explanations for review when enabled at the second step. Model calls do not retry or switch providers automatically. Missing keys, unavailable models and invalid output fall back to labeled notes or a checklist. LangSmith tracing is disabled for student content.

The two-turn teach-back rubric weights correctness, completeness, misconception correction and transfer at 40, 25, 20 and 15 percent. Neither the model nor the keyword fallback is calibrated for formal grading. Reassessment uses server-authored answer keys and exact fraction arithmetic. The first wrong answer brings a reasoning question forward. Each missed item can be retried once with a hint. Current question banks cover the five demonstration paths and are fixed per path. The v1 report omits initial question IDs, so reuse across a future diagnosis bank must be checked when integrating.

Read-aloud uses browser speech synthesis. Dictation needs a microphone, HTTPS or localhost, and ASSEMBLYAI_API_KEY. The browser uses a [temporary token](https://www.assemblyai.com/docs/streaming/api-spec/generate-streaming-token) to stream audio directly to AssemblyAI. Stop, edit the transcript and submit it explicitly. Text input works without a voice account.

### Retrieval

The demo indexes the original notes in `backend/app/learning/curriculum.py` in an in-memory Qdrant collection. Note page numbers identify the ordered concept sections. Each request filters by concept, keeps a rule, worked example and misconception note, and ranks relevant material. Without a cached embedding model, the default uses hashed token vectors. To enable local MiniLM, run the following once at the repository root, then restart the API.

```powershell
uv pip install -r backend/requirements-semantic.txt
$env:HF_HOME = "$PWD\data\huggingface"
.\.venv\Scripts\python.exe -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', device='cpu')"
```

The health response includes the selected index suffix, `_minilm` or `_lexical`. The two indexes have different dimensions. Set QDRANT_URL, QDRANT_API_KEY and a dedicated QDRANT_COLLECTION prefix for a remote collection. Only index reviewed material you may share. To import a text-based PDF for a single concept with PyMuPDF, run the command below and restart. Check mathematical notation after extraction. Scanned pages need OCR elsewhere.

```powershell
.\.venv\Scripts\python.exe -m backend.app.learning.ingest unit_fractions .\notes.pdf "Team notes"
```

## Handoff to Aaditya

Navigate to `/learn/roadmap?diagnosisId={diagnosis_id}`. The only field accepted by `POST /api/v1/learning/start` is `diagnosis_id`. The API obtains the report server-side. The read model and five JSON examples are under `backend/app/learning/schemas.py` and `fixtures/`. The demo scopes report IDs to the authenticated guest. Starting an existing plan resumes its saved snapshot.

The shared FastAPI host installs the router with the verified owner and shared session. The owned report reader in `backend/app/handoff.py` loads the saved curriculum. The shared migration `learn_v1` adds eight tables. Only the standalone demo uses `LEARNING_DATABASE_URL` and its separate guest identity table. The integrated browser reads authentication settings and learning capabilities directly from the API.

### Verification and deployment

```powershell
.\.venv\Scripts\python.exe -m pytest -q backend/tests/learning test_app.py
.\.venv\Scripts\ruff.exe check --config backend/app/learning/ruff.toml backend/app/learning backend/tests/learning
Set-Location frontend
npm.cmd run lint
npm.cmd run build
npm.cmd run start
```

With both services running, execute `npm.cmd run test:demo` from another terminal in `frontend`. Tests use installed Chrome and can use Edge by setting E2E_BROWSER=msedge. The PDF test skips if PyMuPDF is absent. Cloud adapter tests use doubles.

For Vercel use `frontend` as the project root, install with `npm ci`, build with `npm run build` and set the public variables at build time. Configure the matching frontend origin on the API. A remote frontend requires a reachable HTTPS backend. Keep the standalone guest demo on localhost. Before exposing model or voice endpoints publicly, use the shared authenticated host, add usage limits and define a retention policy for stored text.
