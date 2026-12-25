# ConceptTrace AI

- [Aaditya’s diagnosis guide](docs/diagnosis.md) covers topic entry, adaptive assessments, the concept map and the saved diagnosis report.
- [Gireesh’s learning guide](docs/learning.md) covers the learning roadmap, tutor, teach-back, reassessment and standalone demo.
- [The handoff contract](contracts/api-contract.md) describes how both modules share a diagnosis ID and verify ownership.

## Run the integrated app on Windows

Use Python 3.12 in the project Conda environment and Node 22.13 or newer. Run both terminals from the repository root. The shared frontend is in `frontend`. FastAPI serves both modules from `backend/app/main.py`. Use the standalone learning demo only for fixture-based testing.

### First setup

Keep existing settings in the root `.env`. For a new checkout, copy `.env.example` to `.env` and configure `LLM_PROVIDER`, `LLM_MODEL` and `LLM_API_KEY`. An AI provider is required for new assessments. Leave `LEARNING_LLM` blank to reuse it for optional AI feedback or set it to `off` for lesson notes only.

For Supabase set `DATABASE_URL`, `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` and enable anonymous sign-ins. Use a public `sb_publishable_` key. Encode special characters in the database password component, including `%23` for a literal hash. Leave all three variables empty to use local SQLite. The backend supplies public authentication settings to the browser. No frontend secrets or second database are required.

```powershell
conda activate venv/
python -m pip install -r requirements.txt
Set-Location backend
python -m alembic upgrade head
Set-Location ../frontend
npm.cmd ci
```

The root `requirements.txt` includes the backend dependency list. Deployment from `backend/` uses the same list directly.

### Start the API in terminal 1

```powershell
conda activate venv/
Set-Location backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Start Next.js in terminal 2

```powershell
conda activate venv/
Set-Location frontend
npm.cmd run dev
```

Visit [ConceptTrace](http://localhost:3000) and [FastAPI docs](http://127.0.0.1:8000/docs). Keep the same browser and hostname throughout the session. If you change ports, update `FRONTEND_URL` in the root `.env` and `NEXT_PUBLIC_API_URL` in `frontend/.env.local` with an API URL ending in `/api/v1`. Restart both services. Leave `NEXT_PUBLIC_LEARNING_DEMO` unset or false.

Start a diagnosis, complete it and select **Start Personalized Learning**. The server verifies ownership and builds the roadmap from the saved curriculum. Complete the unlocked lessons, explain the focus concept, correct a misconception and answer the five practice questions. Generated topics use a reveal activity and reuse diagnosis material for practice. The progress page separates these scores because repeated questions can inflate improvement. Reopen the same report to resume.

### Test the integrated app

Stop the Next.js dev server before running the build or browser test. Run from the repository root with Chrome installed. For Edge, set `$env:E2E_BROWSER = "msedge"` before the browser test.

```powershell
conda activate venv/
python -m pytest -q backend/tests
Set-Location frontend
npm.cmd run lint
npm.cmd run build
npm.cmd run test:e2e
```

Playwright starts isolated servers on ports 3056 and 8056. It uses a fixed model response and temporary SQLite, so it does not require a live provider or Supabase account. To check a real integration, follow the browser steps above with your configured services. Creating a real assessment uses provider quota.

With the frontend running on port 3000, run `npm.cmd run test:diagnosis` in `frontend/` to check free-text topic entry and provider recovery. This test mocks provider availability by default.

## Production settings

Keep the local `.env` for development. Configure the following values in the hosting dashboards.

| Service | Setting | Value |
|---|---|---|
| Backend | `APP_ENV` | `production` (Render is also detected automatically) |
| Backend | `DATABASE_URL` | PostgreSQL connection URL including host and database name |
| Backend | `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | HTTPS Supabase origin and the project's `sb_publishable_` key |
| Backend | `FRONTEND_URL` | Exact HTTPS frontend origin, such as `https://your-project.vercel.app` |
| Backend | `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY` | Assessment provider, model and private API key. The provider defaults to `openai`. Set `LLM_BASE_URL` to an HTTPS API endpoint for `custom`. |
| Frontend | `NEXT_PUBLIC_API_URL` | Deployed API base, such as `https://your-api.onrender.com/api/v1` |
| Frontend | `NEXT_PUBLIC_LEARNING_DEMO` | Leave unset or use `false`. |

From `backend/`, install with `pip install -r requirements.txt`, apply `python -m alembic upgrade head` and start `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Supply the backend settings before running migrations. Production startup rejects SQLite and missing required settings. The integrated app uses the same PostgreSQL database for diagnosis and learning. Leave `LEARNING_DATABASE_URL` unset. The standalone demo is development-only.

The search index rebuilds from notes and database resources on startup. Production uses lexical search by default, with an in-memory index unless `QDRANT_URL` is configured. Only select `LEARNING_EMBEDDINGS=minilm` if you also provision the model and its optional dependencies.

Deploy `frontend/` as a Next.js project. Vercel and Render builds check the API URL and demo flag. For other hosts set `APP_ENV=production` in the frontend build environment. Rebuild after changing public variables. Verify `/health` on the API and complete a diagnosis from the deployed frontend.
