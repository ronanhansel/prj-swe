# AI Lecturer — Backend (FastAPI)

FastAPI + SQLAlchemy + SQLite. Serves `/api/v1`, talks to a local Claude proxy
(Anthropic Messages API) for script generation, grounded Q&A, and study
suggestions. All Claude access is server-side; the auth token never reaches the
browser.

## Run

```bash
uv run python -m app.seed                       # demo data (reseed)
uv run uvicorn app.main:app --reload --port 8080
uv run pytest                                    # 20 tests
```

- Docs: `http://localhost:8080/docs` · Health: `GET /health` · LLM reachability: `GET /health/llm` (reports `llm_reachable` + `model`).
- Port **8080** — `:20128` is the Claude proxy.

## Configuration (`.env`, authoritative)

`config.py` orders sources so `backend/.env` **beats process env**, preventing a
stale shell `ANTHROPIC_*` export from redirecting Claude calls.

```
ANTHROPIC_BASE_URL=http://localhost:20128   # host root; client appends /v1/messages
ANTHROPIC_AUTH_TOKEN=<token>                # Bearer; gitignored, never commit
ANTHROPIC_MODEL=claude-sonnet-4.6
```

Other settings (defaults in `config.py`): `JWT_SECRET`, `JWT_EXPIRE_HOURS=24`,
`DATABASE_URL=sqlite:///./ai_lecturer.db`, `UPLOAD_DIR=./uploads`,
`MAX_UPLOAD_MB=25`, `DAILY_QA_LIMIT=50`, `CORS_ORIGINS`.

## Layout

```
app/
  main.py            app, CORS, /api/v1 mount, health
  config.py          pydantic-settings (.env-first)
  db.py models.py    SQLAlchemy engine + tables
  schemas.py         Pydantic request/response
  security.py deps.py  bcrypt + JWT, require_teacher/require_student
  services.py        derived metrics (scores, engagement, heatmaps)
  jobs.py            BackgroundTasks script generation + jobs table
  storage.py         local uploads adapter
  seed.py            demo course/users/slides/quiz
  ai/
    llm_client.py    complete() (stream:false) + stream() (SSE); parses
                     Anthropic AND OpenAI response shapes; LLMUnavailable fallback
    retriever.py     keyword RAG over document_chunks
    prompts.py       script / QA (grounded, refuses off-context) / suggestions
  routers/           auth courses chapters materials enroll learning quiz
                     chat(SSE) analytics dashboard notifications
```

## API surface (highlights, all `/api/v1`)

- **auth** `POST /auth/register` · `POST /auth/login` · `GET/PATCH /auth/me`
- **courses** CRUD · `POST /courses/{id}/publish` · chapters CRUD
- **chapters** slides CRUD · `POST /chapters/{id}/generate` (+ `/job`) · `/approve` · materials upload
- **enroll** `GET /enroll` · `POST /enroll {join_code}`
- **learning** `GET /learn/courses/{id}` · `GET /learn/chapters/{id}` · `POST /learn/progress`
- **quiz** `POST /chapters/{id}/quizzes` · `DELETE /quizzes/{id}` · `GET /chapters/{id}/quiz` · `POST /quizzes/{id}/submit`
- **chat** `POST /chat/ask` → SSE (`sources` → `delta`* → `done`/`error`)
- **dashboard** `GET /dashboard` · `GET /dashboard/suggestions` → `{suggestions:[]}`
- **analytics** `GET /analytics/courses/{id}` · `GET /analytics/chapters/{id}/heatmap` · `GET /analytics/courses/{id}/export.csv`

Errors are normalized to `{"error": {"code", "message", "problems?"}}` — no stack
traces to clients.

## Notes
- Uses the `bcrypt` library directly (not passlib).
- `StudentProgress` ORM defaults apply at INSERT; freshly-built rows set explicit
  zeros before read-back (`learning.py`).
