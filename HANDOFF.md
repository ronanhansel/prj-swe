# AI Lecturer — Build Handoff

Resume doc for continuing the frontend build. Backend is **done + tested**; frontend
is ~60% done. Read this top-to-bottom, then jump to "RESUME HERE".

Plan file: `/Users/ronan/.claude/plans/vectorized-floating-key.md`
Design language: "Paper & Ink" (warm editorial, burnt-sienna accent).
Two services: **Next.js** frontend (port 3000) + **FastAPI** backend (port 8080).

---

## How to run

Backend (port 8080 — NOT 8000, that's the Claude proxy):
```
cd backend
uv run uvicorn app.main:app --reload --port 8080
uv run python -m app.seed     # load demo data (idempotent-ish; wipes/reseeds)
uv run pytest                 # 20 tests, all green
```

Frontend (port 3000):
```
cd frontend
npm run dev
./node_modules/.bin/tsc --noEmit   # typecheck (NOTE: `npx tsc` installs wrong pkg)
```

Env for Claude (backend reads from shell env or backend/.env):
- `ANTHROPIC_BASE_URL=http://localhost:8000`
- `ANTHROPIC_AUTH_TOKEN=<token>`  (Bearer)
- `ANTHROPIC_DEFAULT_SONNET_MODEL=claude-sonnet-4-6`
- response `content[]` has a `thinking` block BEFORE `text` — already handled in llm_client.

Demo logins (after seed):
- Teacher: `linh.pham@hust.edu.vn` / `Teach123`
- Student: `an.nguyen@sis.hust.edu.vn` / `Learn123`
- Join code: `SE204X`

---

## DONE — backend (all of it)

Fully built + tested. 45 routes under `/api/v1`. Don't rebuild; just call it.
- `auth` (register/login/me/PATCH me), bcrypt + JWT 24h, RBAC deps `require_teacher`/`require_student`.
- `courses` (CRUD/publish/avatar), `chapters` (slides/script/generate/approve/job),
  `materials` (upload+extract+chunk), `enroll`, `learning`, `quiz`, `chat` (SSE),
  `analytics`, `dashboard`, `notifications`.
- AI: `app/ai/llm_client.py` (complete + stream, skips thinking block), `prompts.py`, `retriever.py` (keyword RAG).
- Errors normalized to `{"error": {"code", "message", "problems?"}}`.

## DONE — frontend

Design system + plumbing:
- `app/globals.css` — full Paper & Ink system + `.lumen` avatar CSS + auth split-screen CSS.
- `app/layout.tsx` — fonts (Fraunces/Newsreader/Inter/Spline Mono) + `<Providers>`.
- `lib/api.ts` — fetch wrapper (`api.get/post/patch/put/del/upload/blob`), `streamChat()` SSE, `ApiError`. Token in localStorage `ail_token`. BASE `http://localhost:8080/api/v1`.
- `lib/tts.ts` — `speak/pause/resume/cancel/warmVoices/listVoices/previewVoice`, fallback timer if no SpeechSynthesis.
- `lib/types.ts` — all TS interfaces mirroring backend schemas.
- Components: `Lumen`, `Icon` (PATHS dict ~35 icons), `Toast` (useToast), `Auth` (useAuth + homeFor), `Providers`, `UI.tsx` (Badge/Bar/Ring/Stat/Skeleton/Spinner/Empty), `Modal` + `ConfirmModal`, `AppShell` (sidebar nav), `Guard` (route+role guard), `AuthAside`, `AvatarConfigCard`.

Screens shipped:
- `/login`, `/register` (role pick), `/profile`.
- `/` routes by auth state; `/styleguide` (design artifact).
- `/teacher` (course list + create modal).
- `/teacher/course/[id]` (header, join code, chapters list, add/rename chapter, KPIs, AvatarConfigCard, publish w/ validation problems).
- `/teacher/course/[id]/chapter/[cid]` (3-col: slide list / slide+script editor / materials upload; AI generate w/ job polling; approve). **This is the biggest screen — done + typechecks.**
- `app/teacher/layout.tsx` + `app/student/layout.tsx` wrap children in `<Guard role>` + `<AppShell>`.

---

## RESUME HERE — remaining work (tasks #6–#10)

Build these screens. All wiring/components exist; follow patterns in `app/teacher/*`.
Directories already created: `app/student/courses`, `app/student/learn/[cid]`,
`app/student/quiz/[cid]`, `app/teacher/analytics`.

### Task #6 — Student courses list + learning screen  (IN PROGRESS, nothing written yet)

**`app/student/page.tsx`** = student dashboard (see task #9 — can stub first or build together).

**`app/student/courses/page.tsx`** — enrolled courses + join-by-code:
- `GET /enroll` → `EnrolledCourse[]` (course_id, name, join_code, chapter_count, completion, time_spent_label, current, last_chapter_id).
- `POST /enroll {join_code}` → 201 or 404 invalid_code / 409 already_enrolled.
- Card per course; "Continue" → `/student/learn/[cid]` using last_chapter_id (or first chapter via overview).
- "Join course" modal with `code-input` class. On success, toast + refresh.

**`app/student/learn/[cid]/page.tsx`** — THE core student screen (cid = chapter id):
- `GET /learn/chapters/{cid}` → ChapterContent (slides[], avatar{voice_language,speech_rate}, last_slide_index, completion, has_quiz, course_id, course_name).
- Dark `--stage` surface. Big `<Lumen state="speaking|idle|thinking">`. Current slide: kicker, title, bullets, and the narration script as caption.
- Browser TTS: `import { speak, pause, resume, cancel } from "@/lib/tts"`. On play, `speak(slide.script, {lang: avatar.voice_language, rate: avatar.speech_rate, onBoundary, onEnd})`. `onBoundary(charIndex)` drives a caption typewriter (slice script to charIndex) + keep Lumen `speaking`. `onEnd` → auto-advance to next slide (and speak it). Pause/resume buttons. Prev/Next. Lumen `idle` when paused.
- Progress sync: `POST /learn/progress {chapter_id, last_slide_index, slides_visited:[...], time_spent_seconds, completion_percentage, replayed_slide?}`. Call on slide change + every ~10s + on unmount. completion = (max slide reached+1)/slides.length*100. Send `replayed_slide` when user manually goes back to an already-visited slide.
- Pause-to-ask: a button/panel opens the AI Q&A (task #7) with current slide_index.
- "Take quiz" CTA if has_quiz → `/student/quiz/[cid]`.
- Use `warmVoices()` on mount. Guard against no-TTS (lib already falls back to a timer).

### Task #7 — AI Q&A chat (RAG + streaming)

Build as a component, e.g. `components/AskPanel.tsx`, embedded in the learning screen
(slide-over or side panel). Real Claude, grounded, streamed.
- Use `streamChat(body, handlers)` from `lib/api.ts` (already written). 
  - body: `{ chapter_id, session_id, slide_index, question }`. `session_id` = a stable uuid per learning session (`crypto.randomUUID()` once per mount).
  - handlers: `onSources(string[])` (render citation chips first — up to 3, mono small-caps), `onDelta(text)` (append to streaming answer), `onError(msg)` (show inline), `onDone()` (finalize). Returns a cancel fn — call on unmount/new question.
- Chat transcript UI: user bubble + Lumen answer bubble. While streaming, Lumen avatar shows `thinking` → `speaking`. Pause TTS narration while asking.
- Rate limit: backend returns 429 `rate_limited` → surface the message via onError.
- Backend already logs to AIChatLog. Grounding/refusal handled server-side (QA_SYSTEM).

### Task #8 — Quiz (teacher builder + student delivery)

**Teacher builder** — add to chapter authoring page (`app/teacher/course/[id]/chapter/[cid]`) OR a sub-route. Simpler: a "Quiz" tab/modal on the chapter page.
- `GET /chapters/{cid}/quiz` → `QuizOut | null` (id, title, questions[{id,order_index,type,text,options}]).
- `POST /chapters/{cid}/quizzes {title, questions:[{type:"mc"|"text"|"file", text, options:[], correct_index?}]}` → 201 QuizOut. (Recreate to edit; `DELETE /quizzes/{quiz_id}` to remove.)
- MC needs options[] + correct_index. text/file need no options.

**Student delivery** — `app/student/quiz/[cid]/page.tsx` (cid = chapter id):
- `GET /chapters/{cid}/quiz` → render questions (NO correct answers exposed).
- MC = radio options; text = textarea; file = file input (record only).
- `POST /quizzes/{quiz_id}/submit { answers: { "<question_id>": <option_index|text> } }` → QuizResultOut {attempt_id, score, total, correct, pending_review, per_question[]}.
- Results screen: score ring, per-question correct/incorrect (per_question has correct, chosen, correct_index, pending). Retake button (re-submits, attempts allowed).

### Task #9 — Dashboards & analytics

**Student dashboard** `app/student/page.tsx`:
- `GET /dashboard` → {chapters_completed, chapters_total, streak_days, courses[{course_id,name,completion,time_spent_label}], quiz_history[{course,chapter,quiz,score,date,state}]}.
- `GET /dashboard/suggestions` → {items: string[]} (Claude-generated; may be fallback strings). Render in a Lumen card.
- KPIs (use `Stat`/`Ring`/`Bar`), streak with flame icon, quiz history table (`tnum` for scores), continue-learning cards.

**Teacher analytics** `app/teacher/analytics/page.tsx` (reads `?course=<id>` query, else course picker):
- `GET /analytics/courses/{id}` → {name, enrolled, avg_score, ai_questions, engagement{active,missed,finished}, students[{name,state,score,questions,completion}], chapters[{id,title,order_index}]}.
- `GET /analytics/chapters/{cid}/heatmap` → {slides[], replay[], question[]} — render two bar rows (replay counts + question counts per slide).
- `GET /analytics/courses/{id}/export.csv` → use `api.blob(path)` then trigger a download (createObjectURL + <a download>). 
- Engagement states: active/missed/finished — color via good/warn/ink badges.

### Task #10 — Polish + docs + verify

- Empty/loading/error states on every screen (Skeleton/Empty/Spinner exist).
- Responsive ≥375px for the student golden path.
- `docs/DESIGN.md` (tokens, decisions, screens) + root `README.md` (run + demo script). Backend README.md is currently EMPTY — fill it.
- Delete `frontend/app/page.tsx` Next default leftovers if any (already replaced).
- Optional `docker-compose.yml` (defer).
- **End-to-end browser verification** of both golden paths (see plan's Verification section). Use the `verify` or `run` skill to launch + drive the app.

---

## Gotchas (learned the hard way)

- **Typecheck:** `cd frontend && ./node_modules/.bin/tsc --noEmit`. `npx tsc` installs the WRONG package (tsc@2.0.4). Don't use it.
- **Shell cwd does NOT persist** between Bash tool calls — always `cd` in the same command or use absolute paths.
- **Backend port is 8080.** Port 8000 is the Claude proxy.
- **bcrypt:** backend uses the `bcrypt` lib directly (passlib breaks with bcrypt 5). Don't reintroduce passlib CryptContext.
- **SQLAlchemy defaults apply at INSERT, not object construction** — set explicit zeros on freshly-built ORM objects you read back before flush (see learning.py sync_progress).
- **Claude response:** `content[]` array has a `thinking` block before `text`; extract `type=="text"`. Already handled.
- **Password policy:** `^(?=.*[A-Z])(?=.*\d).{8,}$` (8+ chars, 1 uppercase, 1 digit). Mirrored in register/profile.
- **Edit in small chunks** — user's CLI interrupts large single writes. Prefer multiple small Edits over one huge Write.
- `app/student/page.tsx` does NOT exist yet — `/student` will 404 until task #9. The student layout + Guard already exist.

## Suggested order to resume
1. `app/student/courses/page.tsx` (enroll + list) — unblocks navigation.
2. `app/student/page.tsx` (dashboard, task #9 student half) — so `/student` resolves.
3. `app/student/learn/[cid]/page.tsx` + `AskPanel` (tasks #6 + #7 together — they share the screen).
4. Quiz builder + delivery (#8).
5. Teacher analytics (#9 teacher half).
6. Polish + docs + browser verify (#10).





