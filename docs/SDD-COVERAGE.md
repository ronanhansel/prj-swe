# SDD Coverage & Deliberate Deviations

This document maps the **SDD/SRS feature set** to the actual `prj-swe` codebase.
It exists to answer one question precisely: *does the app cover what the design
describes, and where it diverges, is that divergence intentional?*

The short answer: **functional scope and user flows match the SDD end-to-end.**
The **technical infrastructure** is intentionally demo-grade — every
simplification is isolated behind an adapter so a Phase-2 production swap is
localized (NFR-MNT-03). Those deviations are listed, not hidden.

> Two kinds of items appear below. **Covered** = the feature exists and works.
> **Deliberate deviation** = the SDD describes a production-grade mechanism; the
> demo implements the same *behavior* with a simpler mechanism behind an adapter.
> Nothing here is an accidental gap.

---

## 1. Functional coverage (matches SDD)

| Area | SDD intent | Implementation | Status |
|------|-----------|----------------|--------|
| Auth & RBAC | Register/login, role-gated routes | `routers/auth.py`, `security.py`, `deps.py` (JWT Bearer + bcrypt, `require_teacher`/`require_student`) | ✅ Covered |
| Course lifecycle | Draft → publish with validation | `routers/courses.py` — publish validates every chapter has an approved script | ✅ Covered |
| Chapter/slide authoring | Slide CRUD + per-slide narration script | `routers/chapters.py`, teacher chapter editor | ✅ Covered |
| Document ingestion | Upload PDF/DOC/DOCX/PPT/PPTX → text extract → index | `routers/materials.py`, `storage.py` | ✅ Covered |
| AI lecture generation | Async generation of per-slide scripts | `jobs.py` (`BackgroundTasks` + polled `jobs` table), Claude via `ai/llm_client.py` | ✅ Covered |
| Grounded Q&A | Answers restricted to chapter materials | `routers/chat.py`, `ai/retriever.py`, `ai/prompts.py` (`QA_SYSTEM`) | ✅ Covered |
| Quiz | MC auto-grade + text/file pending review | `routers/quiz.py`, `QuizBuilder.tsx`, `/student/quiz/[cid]` | ✅ Covered |
| **End-of-lecture quiz prompt** | Quiz milestone surfaced during the lecture (SDD: video-timestamp trigger) | Slide-analog: end-of-narration overlay in `student/learn/[cid]/page.tsx` → routes to quiz | ✅ Covered (slide-based) |
| Enrollment | Join by code, duplicate guard | `routers/enroll.py` | ✅ Covered |
| Progress tracking | Completion %, time spent, slide replays (monotonic) | `routers/learning.py`, `StudentProgress` | ✅ Covered |
| Analytics | Engagement states, per-slide heatmap, CSV export | `routers/analytics.py`, `services.py` | ✅ Covered |
| Study suggestions | AI-generated study tips | `routers/dashboard.py` (`SUGGEST_SYSTEM`) | ✅ Covered |
| **Notifications** | In-app alerts (e.g. generation complete) — FR-40 | Backend `routers/notifications.py` **+ NotificationBell UI** in `AppShell` (poll, unread pip, mark-read, deep-link) | ✅ Covered (UI added) |
| TTS narration | Spoken narration synced to captions | `lib/tts.ts` (browser `SpeechSynthesis`, optional Groq Orpheus) | ✅ Covered |

---

## 2. Deliberate deviations (demo-grade, adapter-isolated)

These match the SDD's *behavior* with a simpler mechanism. Each is documented in
[`DESIGN.md`](DESIGN.md) → "SRS deviations" and gated behind a single seam, so the
Phase-2 swap touches one module.

| SDD describes | Demo implements | Adapter seam | Phase-2 swap |
|---------------|-----------------|--------------|--------------|
| 4-tier microservices + message broker | 2-service monolith (Next.js + FastAPI) | — | Split workers / broker |
| PostgreSQL (ACID) | SQLite via SQLAlchemy | `DATABASE_URL` | Postgres (URL swap) |
| Vector DB (Qdrant/Milvus) + embeddings | Keyword (TF-IDF overlap) retrieval over `document_chunks` | `ai/retriever.py` `retrieve()` | pgvector / Qdrant behind same signature |
| Object storage (S3/MinIO) | Local `uploads/` | `storage.py` | Object-store adapter |
| Celery/Redis worker pools | FastAPI `BackgroundTasks` + polled `jobs` table | `jobs.py` | Real queue/worker |
| Avatar video API + FFmpeg | CSS **Lumen** avatar (idle/speaking/thinking) | `components/Lumen.tsx` | Rendered avatar video |
| Cloud TTS → object-store cache | Browser `SpeechSynthesis` / optional Groq Orpheus | `lib/tts.ts`, `/learn/tts` | Provider TTS pipeline |
| WebSocket (WSS) full-duplex chat | HTTP **SSE** streaming (`POST /chat/ask`) | `lib/api.ts` `streamChat()`, `routers/chat.py` | WebSocket transport behind same handlers |
| RS256 JWT + refresh token | HS256 JWT (24h), no refresh, bcrypt | `security.py` | RS256 + refresh rotation |
| LangChain/LangGraph orchestration | Direct Messages API via `httpx` | `ai/llm_client.py` `complete()`/`stream()` | Richer orchestration behind same interface |

**Why demo-grade:** the build targets a live ~4-minute presentation against a
real local Claude. The simplifications keep the system single-process and
zero-infra while preserving every user-facing behavior the SDD specifies.

---

## 3. Changes made in this pass

Driven by the SDD-vs-codebase analysis, the following genuine gaps were closed
(architecture deviations above were left intentional):

1. **Notifications UI** (FR-40 / M-32) — the backend created notifications and a
   `NotificationItem` type existed, but nothing rendered them. Added
   `components/NotificationBell.tsx` mounted in `AppShell` for both roles:
   30s polling, unread count pip, mark-read (single + all), and deep-linking to
   the notification's route. Seeded two demo notifications so the bell has
   content on first run.
2. **Dead notification link fixed** — `jobs.py` wrote `link_route` as
   `/teacher/courses/{id}/chapters/{id}` (plural), which 404s; the real route is
   `/teacher/course/{id}/chapter/{cid}` (singular). Corrected.
3. **End-of-lecture quiz prompt** (M-15) — the SDD's video-timestamp quiz
   milestone has no video analog, so the lecture now surfaces a quiz prompt
   overlay when the final slide finishes narrating (if the chapter has a quiz).
4. **Debounced script auto-save** (M-16) — the teacher script editor now
   autosaves 800ms after the last keystroke (quiet, with a "Saved" indicator),
   keeping the manual button as an explicit fallback.

---

## 4. Still outstanding (documentation artifacts, not code)

The SDD calls for UML artifacts that aren't checked into the repo. The raw
material to produce them all exists in code:

- **Component / Deployment / Class / Sequence / State diagrams** — derivable from
  `models.py`, `schemas.py`, the router map, and the status enums
  (`Course.status`, `Chapter.script_status`, `Job.status`). The professor's
  analysis note already drafts these in text form.
- **SRS ↔ module traceability table** — `FR-xx`/`NFR-xx` comments are scattered
  through the routers; a formal table needs the canonical SRS document.

These are report deliverables; they don't affect the running application.
