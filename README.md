# AI Lecturer

An AI-narrated learning platform. Teachers author lectures from their own
materials, Claude turns each slide into a spoken script, and students learn from
**Lumen** — an AI lecturer that narrates with browser text-to-speech, answers
questions grounded in the chapter's materials, and quizzes them. Teachers get
engagement analytics, slide heatmaps, CSV exports, and in-app notifications when
their AI generation jobs finish. Students get a sync'd narration stage, a
pause-to-ask grounded Q&A panel, and an end-of-lecture quiz prompt.

Built for a live project presentation: two golden paths (Teacher authors →
Student learns) run end-to-end against a **real local Claude (Sonnet 4.6)**.

- **Design language:** "Paper & Ink" — warm editorial, burnt-sienna accent. See [`docs/DESIGN.md`](docs/DESIGN.md).
- **Stack:** Next.js (App Router, TS) frontend + FastAPI (SQLAlchemy/SQLite) backend.

---

## Architecture

```
frontend/  Next.js · TS · design system in app/globals.css · API client in lib/
backend/   FastAPI · SQLAlchemy · SQLite · /api/v1 · AI adapter in app/ai/
```

| Concern        | Implementation                                                    |
|----------------|-------------------------------------------------------------------|
| LLM            | Local Claude proxy (Anthropic Messages API) via `httpx` adapter   |
| Narration      | Browser `SpeechSynthesis` (no external TTS), synced to captions   |
| RAG            | Keyword retrieval over extracted material text (no vector DB)     |
| Async jobs     | FastAPI `BackgroundTasks` + a polled `jobs` table                 |
| Storage / DB   | Local `uploads/` + SQLite (both Postgres/S3-swappable)            |
| Auth           | bcrypt + JWT (24h), role-based (teacher / student)                |

These are deliberate demo-grade simplifications, each isolated behind an adapter
(see `docs/DESIGN.md` → "SRS deviations").

---

## Prerequisites

- **Node** 18+ and **Python** 3.12 with [`uv`](https://docs.astral.sh/uv/).
- A **local Claude proxy** speaking the Anthropic Messages API.
  This build targets `http://localhost:20128`, model `claude-sonnet-4.6`.

### Configure Claude (`backend/.env`)

`backend/.env` is **authoritative** — it overrides any `ANTHROPIC_*` shell vars
(see `backend/app/config.py`), so a stale shell export can't hijack the endpoint:

```
ANTHROPIC_BASE_URL=http://localhost:20128
ANTHROPIC_AUTH_TOKEN=<your-proxy-token>
ANTHROPIC_MODEL=claude-sonnet-4.6
```

> The client appends `/v1/messages`, so `ANTHROPIC_BASE_URL` is the host root
> (no `/v1`). `.env` is gitignored — never commit the token.

---

## Run

**Backend** (port **2623** — `:20128` is the Claude proxy):

```bash
cd backend
uv run python -m app.seed                       # load demo data (idempotent reseed)
uv run uvicorn app.main:app --reload --port 2623
# API docs: http://localhost:2623/docs   ·   health: http://localhost:2623/health (+ /health/llm)
uv run pytest                                    # backend tests
```

**Frontend** (port 3000):

```bash
cd frontend
npm install                       # first run only
npm run dev                       # http://localhost:3000  (use `npm run dev -- -p 3001` if 3000 is taken)
./node_modules/.bin/tsc --noEmit  # typecheck
```

> The backend allows CORS from both `:3000` and `:3001`, so either port works.

## Demo logins (after seed)

| Role    | Email                        | Password   |
|---------|------------------------------|------------|
| Teacher | `linh.pham@hust.edu.vn`      | `Teach123` |
| Student | `an.nguyen@sis.hust.edu.vn`  | `Learn123` |

Join code for the seeded course: **`SE204X`**.

---

## Demo script (≈4 minutes)

**Teacher path** — sign in as the teacher:
1. Open the seeded course → open a chapter.
2. Upload a PDF/DOCX/PPTX (text is extracted + indexed) and click **Generate with AI** — watch the job poll while Claude writes the per-slide scripts, then **Approve**. When the job finishes, the sidebar **bell** lights up with a "Lecture is ready" notification linking straight back to the chapter.
   - Edit any narration script: it **autosaves** ~0.8s after you stop typing (the manual **Save script** button still works), and editing an approved script sends the chapter back to *pending*.
3. Click **Add quiz** → add a multiple-choice question, mark the correct option, save.
4. **Publish** the course (publishing validates that every chapter has an approved script).

**Student path** — sign in as the student (other browser/profile):
1. **My Courses** → already enrolled (or **Join course** with `SE204X`) → **Continue**.
2. On the learning stage, press play: Lumen narrates aloud, the caption types in sync, and slides auto-advance. Use prev/next.
3. Press the **chat** control to pause and **Ask Lumen** a question — the answer streams in with citation chips ("Ch.1 · Slide 3"), grounded in the chapter materials.
4. Let the lecture play to the end: when the final slide finishes narrating, an **end-of-lecture quiz prompt** appears. **Take quiz** → submit → see the score ring and per-question results → optionally retake.
5. **Dashboard** shows completion, streak, quiz history, and Claude study suggestions.

**Back to teacher:** open **Analytics** for that course → engagement states, per-student
table, slide heatmaps (replays + questions), and **Export CSV**.

---

## Project layout

```
backend/app/
  ai/            llm_client.py (Claude) · retriever.py (RAG) · prompts.py
  routers/       auth courses chapters materials enroll learning quiz chat analytics dashboard notifications
  models.py schemas.py services.py jobs.py storage.py seed.py
frontend/
  app/           login register profile styleguide · teacher/* · student/*
  components/    Lumen Icon UI Modal Toast AppShell Guard AskPanel QuizBuilder NotificationBell ...
  lib/           api.ts (fetch + streamChat SSE) · tts.ts · types.ts
docs/DESIGN.md · docs/SDD-COVERAGE.md
```

---

## SDD coverage & deliberate deviations

The implementation tracks the SRS/SDD feature set end-to-end; the technical
infrastructure is intentionally demo-grade, each simplification isolated behind
an adapter for a localized Phase-2 swap. See [`docs/SDD-COVERAGE.md`](docs/SDD-COVERAGE.md)
for the full SDD-vs-codebase map (what's covered, what's a deliberate deviation,
and the Phase-2 upgrade path).
