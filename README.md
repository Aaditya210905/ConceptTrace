<h1 align="center">ConceptTrace AI</h1>

<p align="center">
  <strong>Discover the root of every learning gap.</strong><br>
  Built for ConstructEd 2026 by Aaditya and Gireesh
</p>

<p align="center">
  <a href="https://concept-trace.vercel.app/"><strong>Try the live app</strong></a> ·
  <a href="#demo-walkthrough">Demo walkthrough</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#run-locally">Run locally</a> ·
  <a href="#testing">Testing</a>
</p>

ConceptTrace AI is an adaptive learning platform that uses a student's answers, reasoning and confidence to identify missing prerequisites and decide what to teach first.

**Try the example from our ConstructEd demo.** A student thinks 1/8 is larger than 1/4 because eight is larger than four. ConceptTrace looks for that reasoning across answers, then helps the student test it with equal-sized wholes and explain the result in their own words.

- **Try the visual in seconds.** Open the [fraction bars](https://concept-trace.vercel.app/learn/simulation), set the first denominator to 4, then choose **Show equivalent fractions**. One quarter and two eighths cover the same length. The three public exercises run in your browser without a guest session.
- **Follow the full learning journey.** Choose **Start diagnosis** on the [homepage](https://concept-trace.vercel.app/), enter `Comparing fractions`, choose `Beginner` and set the goal to `Compare unit fractions like 1/4 and 1/8`. Live questions vary. The assessment service may take a moment to start.

The same approach works outside mathematics. In this Python example, a student can trace a recursive function but expects a countdown to stop automatically at zero. Both missed questions point to **base cases**, so the roadmap starts there.

![Personalized roadmap for a beginner, with Base cases first and Python recursion second](assets/readme/roadmap.png)

*This example uses a fixed model response and sample answers in the local app. Live questions and lesson plans vary.*

## Demo walkthrough

1. **Pick a topic.** Use the fractions example above or try `Python recursion` at beginner level with the goal `Understand why a countdown stops at zero`. Select **Create assessment with AI**.
2. **Show your reasoning.** Answer each question, select a reason or explain your method, and rate your confidence. Low confidence or a mismatch between the answer and the reasoning can trigger a follow-up.
3. **Inspect the evidence.** Select a skill on the concept map to see how many answers were graded or skipped and what to practice next. Arrows run from each prerequisite to the skill it supports.
4. **Work through the roadmap.** Select **Start Personalized Learning**, then **Start lesson**. Ask for a hint or worked example, try **Spot the misconception** and complete each lesson.
5. **Teach it back.** Explain the concept and correct a false claim with a counterexample. Use the ungraded checklist to compare your explanation with the lesson, or opt into an AI estimate and feedback.
6. **Check progress.** Answer five practice questions. Each miss gets one retry with a hint. **My progress** separates first attempts from answers after hints. Reopen the plan from **My learning** in the same browser profile. With local SQLite, keep the same tab.

<details>
<summary><strong>See the two screens behind the base cases recommendation</strong></summary>

| What the student believes | What the concept map shows |
| --- | --- |
| ![The student selects Yes and reasons that a smaller input alone stops recursion](assets/readme/assessment.png) | ![Base cases has zero correct answers in two checks, while function calls and recursion are strong](assets/readme/concept-map.png) |
| The student expects `n - 1` to stop the countdown. | Both missed checks concern the stopping rule. The lesson asks what the function actually does at zero. |

</details>

## How the diagnosis works

The model proposes a topic, prerequisites, questions and answer keys. The backend validates the structure, grades answers against the saved keys and uses [explicit rules](backend/app/diagnosis/agents/workflow.py) to choose follow-ups and build the report.

| Decision | Evidence used |
| --- | --- |
| When to move on | Consistently correct, confident answers with sound reasoning can finish a skill early. The default limit is 12 questions, including skips and follow-ups. |
| When to score a skill | At least two graded responses are required. Skips are excluded. A skill with too little evidence stays **unknown**. |
| How to interpret a score | Overall accuracy counts correct answers. Skill estimates also weigh reasoning. Below 50% means **needs review**, 50% to below 80% means **developing**, and 80% or above means **strong**. |
| When to flag a misconception | A skill must need review and at least two explanations must point to the same mistaken rule. |
| What to study first | The prerequisite graph gives highest priority to gaps with no earlier identified gap on their path. |

### Evaluation and limits

Skill scores are estimates, and generated answer keys can contain errors. Practice for generated topics can reuse diagnostic questions, so the app reports practice separately and omits an improvement percentage. To evaluate learning gains, we would use unseen questions that test the same concepts and compare the diagnoses with teachers' assessments.

## Architecture

One Next.js app and one FastAPI service share a database. Each module owns its screens, API routes, workflow and tests. The saved **Diagnosis Report** connects them.

```mermaid
flowchart TD
    subgraph API["FastAPI"]
        D["Diagnose"] --> R["Diagnosis Report"]
        R --> L["Learn"]
    end
    Web["Next.js · Student workspace"] --> D
    Web --> L
    D --> AI["AI provider"]
    L --> AI
    D --> DB[("Shared database")]
    L --> DB
    L --> Q["Qdrant · Authored lessons"]
```

| Layer | Implementation |
| --- | --- |
| [Web app](frontend/src) | Next.js App Router, TypeScript, Tailwind CSS and TanStack Query. React Flow draws the concept map, KaTeX renders math and Recharts displays progress. |
| [Diagnosis](backend/app/diagnosis) | LangGraph coordinates grading and follow-ups. NetworkX traces prerequisites and SymPy checks numeric answers. |
| [Learning](backend/app/learning) | LangGraph guides tutoring from saved lesson material. Matching math lessons include interactive diagrams. Authored lessons also use Qdrant retrieval. Browser speech synthesis supports read-aloud, with optional AssemblyAI transcription. |
| [API](backend/app/main.py) and storage | FastAPI, Pydantic, SQLAlchemy and Alembic. Local development uses SQLite and guest sessions. Production uses PostgreSQL and Supabase anonymous sign-in. |

The browser sends only the diagnosis ID to `POST /api/v1/learning/start`. The server checks that the current learner owns the report, loads the saved curriculum and creates or resumes the roadmap. Answer keys stay on the server.

[API contract](contracts/api-contract.md) · [Report schema](contracts/diagnosis-report.schema.json) · [Sample report](contracts/sample-diagnosis.json)

## Run locally

Use **Python 3.12**, **Node.js 22.13+**, npm and Git. The commands below use PowerShell. New assessments need an AI provider. Without a key, try the [standalone learning demo](#standalone-learning-demo) or run the [integrated browser tests](#testing).

**Just exploring the public lab?** From a fresh checkout, run `npm.cmd --prefix frontend ci`, then `npm.cmd --prefix frontend run dev`. Open [the local lab](http://localhost:3000/learn/simulation) to try fractions, algebra and slope. This path needs only Node.js and npm.

### Install dependencies

```powershell
git clone https://github.com/Aaditya210905/ConceptTrace.git
Set-Location ConceptTrace
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

On macOS or Linux, use `cd`, `source .venv/bin/activate` and `npm`. For a new checkout, copy the environment template with `cp -n .env.example .env`.

### Configure the backend

Edit the root `.env` using [the template](.env.example). Keep API keys and database credentials server-side and out of Git.

| Setting | Local configuration |
| --- | --- |
| `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` | Choose `openai`, `groq`, `openrouter` or `custom`. Supply a matching model and key. For `custom`, also set `LLM_BASE_URL` to the OpenAI-compatible API root. |
| `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | Leave all three empty for local SQLite. Keep the same browser tab and hostname so the guest session carries over. |
| `LEARNING_LLM` | Leave blank to reuse the assessment provider for optional feedback, or set `off` for lesson notes only. |
| `ASSEMBLYAI_API_KEY` | Optional for microphone input. Typed answers work without it. |

Creating an assessment sends the topic, goal, level and difficulty to the configured provider. AI review of written reasoning is a separate choice. Leave personal details out of prompts.

### Start both services

In the first terminal, continue from the repository root with the virtual environment active.

```powershell
Set-Location backend
python -m alembic upgrade head
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

In a second terminal, start at the repository root.

```powershell
Set-Location frontend
npm.cmd run dev
```

Open [the app](http://localhost:3000), [API docs](http://127.0.0.1:8000/docs) or [health check](http://127.0.0.1:8000/health). If you change ports, update `FRONTEND_URL` in the root `.env` and `NEXT_PUBLIC_API_URL` in `frontend/.env.local`. The API base must end in `/api/v1`.

### Standalone learning demo

<details>
<summary>Explore five sample reports and interactive math lessons without an API key</summary>

After installing dependencies, stop any integrated servers on ports 8000 and 3000. Run each block in a separate terminal from the repository root.

```powershell
.\.venv\Scripts\Activate.ps1
Set-Location backend
python -m uvicorn app.learning.demo:app --host 127.0.0.1 --port 8000
```

```powershell
Set-Location frontend
$env:NEXT_PUBLIC_LEARNING_DEMO = "true"
npm.cmd run dev
```

Open the [demo roadmap](http://localhost:3000/learn/roadmap) and choose **Demo reports** → **Single gap** to explore fractions. Try the interactive fraction bars and explain why one tenth is larger than one hundredth. Stop both servers and open fresh terminals before returning to the integrated app.

</details>

## Testing

Stop the Next.js development server first. Use Chrome or set `$env:E2E_BROWSER = "msedge"` for Edge. Start at the repository root with the virtual environment active. The optional PyMuPDF install enables the PDF extraction test.

```powershell
python -m pip install pymupdf
python -m pytest -q backend/tests
Set-Location frontend
npm.cmd run lint
npm.cmd run build
npm.cmd run test:e2e
```

The [Playwright suite](frontend/tests/integrated.spec.ts) starts isolated servers on ports 3056 and 8056. It uses temporary SQLite storage and fixed model responses, so it needs no API keys. It checks the journey from topic entry to saved progress, the mobile fraction lesson and all three public exercises with API requests blocked.

Two additional checks run from `frontend/` against an already running app on port 3000.

- With the integrated app running, `npm.cmd run test:diagnosis` checks topic entry and recovery when a provider is unavailable.
- With the standalone demo running, `npm.cmd run test:demo` checks hinted retries, simulations, report switching and the mobile layout.

## Deployment

<details>
<summary>Vercel, Render and Supabase configuration</summary>

1. **Supabase.** Enable anonymous sign-ins. Set `DATABASE_URL` to the PostgreSQL connection string, `SUPABASE_URL` to the project origin and `SUPABASE_PUBLISHABLE_KEY` to the public `sb_publishable_` key on the backend. URL-encode special characters in the database password. Leave `LEARNING_DATABASE_URL` unset so both modules share the database.
2. **Render.** Use `backend/` as the service root. Set `APP_ENV=production`, `FRONTEND_URL` to the exact HTTPS frontend origin, and configure the assessment provider, model and private key. A custom provider requires an HTTPS `LLM_BASE_URL`. Supply the settings before running migrations.
3. **Vercel.** Deploy `frontend/` as Next.js. Set `NEXT_PUBLIC_API_URL` to the deployed HTTPS API base ending in `/api/v1`. Leave `NEXT_PUBLIC_LEARNING_DEMO` unset or `false`. Rebuild after changing public variables.
4. **Verify.** Check `/health` on the API, then complete a diagnosis and open its roadmap from the deployed frontend.

| Render step | Command |
| --- | --- |
| Install | `pip install -r requirements.txt` |
| Migrate | `python -m alembic upgrade head` |
| Start | `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT` |

Production requires PostgreSQL. The search index for authored lessons rebuilds on startup and uses in-memory Qdrant with lexical matching by default. For a remote index, configure `QDRANT_URL` and `QDRANT_API_KEY`. For semantic search, install [the optional dependencies](backend/requirements-semantic.txt), provision `sentence-transformers/all-MiniLM-L6-v2` locally and set `LEARNING_EMBEDDINGS=minilm`.

</details>

## Team

| Developer | Contribution |
| --- | --- |
| [Aaditya](https://github.com/Aaditya210905) | **Diagnose** · Onboarding, adaptive assessment, reasoning analysis, prerequisite graph and diagnosis report. |
| [Gireesh](https://github.com/gireesh7014) | **Learn** · Personalized roadmap, tutor, simulations, voice interaction, teach-back, reassessment and progress tracking. |

We used Codex to assist with development, testing and submission materials. Sarvam’s Shubh voice narrates the walkthrough, which uses sample student answers.
