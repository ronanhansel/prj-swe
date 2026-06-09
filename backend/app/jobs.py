"""Background generation jobs — durable, at-least-once, type-dispatched.

The ``jobs`` table is the durable source of truth. ``dispatch(job_id)`` owns the
job lifecycle (PROCESSING → attempts++ → DONE | retry | FAILED); the per-type
handlers below just do the work and raise on failure. Because the table is
durable and the worker reconciles it on startup + on a timer, a job is never
lost: a process that dies mid-flight leaves a PROCESSING row that
``recover_pending()`` re-enqueues. Handlers are written to be idempotent so a
re-run is always safe (NFR-AVL-02).

Job types (Job.type, see models):
* ``script_generation`` — generate a per-slide deck via the LLM, then
  pre-synthesize narration audio so the student request is a cache hit.
* ``ingestion`` — extract text from an uploaded document, chunk it, and index
  the chunks for RAG grounding (moved off the request event loop).

The broker that runs dispatch is selected at runtime (in-process thread for the
demo, Redis + a separate worker process in production) — see ``broker.py``.
"""
from __future__ import annotations

import json
import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import llm_client, prompts
from app.config import settings
from app.db import SessionLocal
from app.models import (
    CHUNK_EMBEDDED,
    CHUNK_FAILED,
    CHUNK_PROCESSING,
    JOB_DONE,
    JOB_FAILED,
    JOB_INGESTION,
    JOB_PROCESSING,
    JOB_QUEUED,
    JOB_SCRIPT_GENERATION,
    SCRIPT_APPROVED,
    SCRIPT_PENDING,
    SCRIPT_PROCESSING,
    Chapter,
    DocumentChunk,
    Job,
    Material,
    Notification,
    Slide,
)

_MAX_DECK_ATTEMPTS = 3  # in-call LLM retries (fast); job-level retry is separate


def chapter_route(course_id: int, chapter_id: int) -> str:
    """Frontend deep-link for a chapter authoring page.

    Single source of truth for the notification link so it stays in lockstep
    with the Next.js route `app/teacher/course/[id]/chapter/[cid]` (singular
    segments — an earlier bug pluralised these and 404'd).
    """
    return f"/teacher/course/{course_id}/chapter/{chapter_id}"


def create_job(db: Session, chapter_id: int, job_type: str = JOB_SCRIPT_GENERATION) -> Job:
    """Insert a QUEUED job row. The caller enqueues it on the broker after commit."""
    job = Job(chapter_id=chapter_id, type=job_type, status=JOB_QUEUED)
    db.add(job)
    # script generation flips the chapter to processing so the UI reflects it
    # immediately; ingestion tracks state on the Material row instead.
    if job_type == JOB_SCRIPT_GENERATION:
        chapter = db.get(Chapter, chapter_id)
        if chapter:
            chapter.script_status = SCRIPT_PROCESSING
    db.commit()
    db.refresh(job)
    return job


# ---------------- dispatch (lifecycle owner) ----------------
def dispatch(job_id: int) -> None:
    """Run a job to completion. Entry point for every broker backend.

    Owns the durable lifecycle; the type handler does the actual work and
    signals failure by raising. Idempotent: a job already DONE is skipped, so a
    duplicate broker delivery (at-least-once) is harmless.
    """
    db = SessionLocal()
    try:
        job = db.get(Job, job_id)
        if not job:
            return
        if job.status == JOB_DONE:
            return  # already completed — duplicate delivery, skip
        handler = _HANDLERS.get(job.type)
        if handler is None:
            _fail(db, job, f"Unknown job type: {job.type}")
            return

        job.status = JOB_PROCESSING
        job.attempts += 1
        job.error = None
        db.commit()

        try:
            handler(db, job)
        except llm_client.LLMUnavailable as e:
            _retry_or_fail(db, job, f"AI generation failed: {e}")
        except Exception as e:  # noqa: BLE001 - background task must not crash silently
            _retry_or_fail(db, job, str(e)[:480])
    finally:
        db.close()


def recover_pending() -> None:
    """Re-enqueue jobs stranded by a crash/restart (startup reconciliation).

    A QUEUED row means the broker message may have been lost; a PROCESSING row
    means a worker died mid-flight. Either way the durable record lets us safely
    re-dispatch — handlers are idempotent. This is what closes the at-least-once
    guarantee across process restarts.
    """
    from app.broker import get_broker

    db = SessionLocal()
    try:
        stranded = list(
            db.scalars(
                select(Job).where(Job.status.in_([JOB_QUEUED, JOB_PROCESSING]))
            )
        )
        if not stranded:
            return
        # reset PROCESSING rows back to QUEUED so state is consistent before re-run
        for job in stranded:
            if job.status == JOB_PROCESSING:
                job.status = JOB_QUEUED
                job.stage_label = "Re-queued after restart"
        db.commit()
        broker = get_broker()
        for job in stranded:
            broker.enqueue(job.id)
    finally:
        db.close()


def _retry_or_fail(db: Session, job: Job, message: str) -> None:
    """Re-enqueue for another attempt, or mark FAILED once attempts are spent."""
    if job.attempts < settings.job_max_attempts:
        job.status = JOB_QUEUED
        job.stage_label = "Retrying"
        job.error = message
        db.commit()
        from app.broker import get_broker

        get_broker().enqueue(job.id)
    else:
        _fail(db, job, message)


def _fail(db: Session, job: Job, message: str) -> None:
    job.status = JOB_FAILED
    job.error = message
    job.stage_label = "Failed"
    if job.type == JOB_SCRIPT_GENERATION:
        chapter = db.get(Chapter, job.chapter_id)
        if chapter and chapter.script_status == SCRIPT_PROCESSING:
            chapter.script_status = SCRIPT_PENDING
    elif job.type == JOB_INGESTION:
        _mark_materials(db, job.chapter_id, CHUNK_FAILED)
    db.commit()


# ---------------- script generation handler ----------------
def _handle_script_generation(db: Session, job: Job) -> None:
    chapter = db.get(Chapter, job.chapter_id)
    if not chapter:
        raise ValueError("Chapter not found")

    existing = list(
        db.scalars(
            select(Slide)
            .where(Slide.chapter_id == chapter.id)
            .order_by(Slide.order_index)
        )
    )

    job.stage_label = "Reading chapter materials"
    job.progress = 15
    db.commit()

    course = chapter.course
    n_slides = len(existing) if existing else 6
    material = _chapter_material(db, chapter.id)

    job.stage_label = "Designing slides with AI"
    job.progress = 35
    db.commit()

    deck = _generate_deck_with_retry(course.name, chapter.title, material, n_slides)

    # replace the chapter's slides with the AI-generated deck (idempotent: a
    # re-run wipes the prior deck first, so retries never accumulate slides)
    for s in existing:
        db.delete(s)
    db.flush()
    for i, sd in enumerate(deck):
        html = str(sd.get("html", ""))
        title = str(sd.get("title", "")).strip() or _title_from_html(html)
        bullets = sd.get("bullets")
        db.add(
            Slide(
                chapter_id=chapter.id,
                order_index=i,
                kicker=str(sd.get("kicker", "")).strip(),
                title=title,
                bullets=[str(b) for b in bullets] if isinstance(bullets, list) else [],
                html=html,
                script=str(sd.get("script", "")),
            )
        )
    db.flush()

    # Pre-synthesize narration so the student's first /learn/tts call is a cache
    # hit instead of a live two-call synthesis. Best-effort: never fail the job.
    _pregenerate_tts(db, chapter.id, course.voice_persona, job)

    job.progress = 100
    job.status = JOB_DONE
    job.stage_label = "Complete"
    chapter.script_status = SCRIPT_APPROVED
    db.add(
        Notification(
            user_id=course.owner_id,
            message=f"Lecture for “{chapter.title}” is ready.",
            link_route=chapter_route(course.id, chapter.id),
        )
    )
    db.commit()


def _pregenerate_tts(db: Session, chapter_id: int, voice: str, job: Job) -> None:
    """Warm the TTS cache for every slide script (no-op unless Groq TTS is on).

    Routes through the same disk/object cache the live endpoint reads, so under
    the S3 backend a worker can warm a cache the API server later serves from.
    """
    if settings.tts_provider != "groq":
        return
    scripts = list(
        db.scalars(
            select(Slide.script)
            .where(Slide.chapter_id == chapter_id)
            .order_by(Slide.order_index)
        )
    )
    total = len([s for s in scripts if s and s.strip()])
    if not total:
        return
    job.stage_label = "Synthesizing narration"
    job.progress = 70
    db.commit()
    done = 0
    for script in scripts:
        if not script or not script.strip():
            continue
        try:
            llm_client.groq_tts_with_timings(script, voice=voice)
        except llm_client.LLMUnavailable:
            # narration is a nice-to-have warm-up; the live endpoint will retry
            # on demand, so a TTS outage must not fail script generation.
            break
        done += 1
        job.progress = 70 + int(25 * done / total)
        db.commit()


# ---------------- ingestion handler ----------------
def _handle_ingestion(db: Session, job: Job) -> None:
    """Extract + chunk + index every not-yet-embedded material in the chapter.

    Idempotent: each material's prior chunks are deleted before re-indexing, so
    a retried or duplicate dispatch converges to the same result rather than
    accumulating duplicate chunks.
    """
    from app import storage

    materials = list(
        db.scalars(select(Material).where(Material.chapter_id == job.chapter_id))
    )
    pending = [m for m in materials if m.embed_status != CHUNK_EMBEDDED]
    if not pending:
        job.progress = 100
        job.status = JOB_DONE
        job.stage_label = "Complete"
        db.commit()
        return

    job.stage_label = "Extracting document text"
    job.progress = 20
    db.commit()

    for idx, material in enumerate(pending):
        material.embed_status = CHUNK_PROCESSING
        db.commit()

        # idempotency: clear any chunks from a prior run of this material
        for chunk in list(
            db.scalars(
                select(DocumentChunk).where(DocumentChunk.material_id == material.id)
            )
        ):
            db.delete(chunk)
        db.flush()

        text = storage.extract_text(material.file_path, material.file_type)
        chunks = storage.chunk_text(text)
        for i, content in enumerate(chunks):
            db.add(
                DocumentChunk(
                    chapter_id=job.chapter_id,
                    material_id=material.id,
                    chunk_index=i,
                    content=content,
                    source_label=f"{material.file_name} · part {i + 1}",
                    status=CHUNK_EMBEDDED,
                )
            )
        material.embed_status = CHUNK_EMBEDDED  # nothing to embed is still success
        job.progress = 20 + int(70 * (idx + 1) / len(pending))
        db.commit()

    job.progress = 100
    job.status = JOB_DONE
    job.stage_label = "Complete"
    db.commit()


def _mark_materials(db: Session, chapter_id: int, status: str) -> None:
    for m in db.scalars(
        select(Material).where(
            Material.chapter_id == chapter_id,
            Material.embed_status == CHUNK_PROCESSING,
        )
    ):
        m.embed_status = status
    db.commit()


# ---------------- helpers ----------------
def _title_from_html(html: str) -> str:
    """Fallback slide title: the first heading in the markup, tags stripped.

    Used only when the model omits the ``title`` field, so the editable title
    field is never left blank when the slide clearly has a heading.
    """
    m = re.search(r"<h[1-6][^>]*>(.*?)</h[1-6]>", html, re.IGNORECASE | re.DOTALL)
    if not m:
        return ""
    return re.sub(r"<[^>]+>", "", m.group(1)).strip()


def _chapter_material(db: Session, chapter_id: int) -> str:
    chunks = list(
        db.scalars(
            select(DocumentChunk.content)
            .where(DocumentChunk.chapter_id == chapter_id)
            .order_by(DocumentChunk.chunk_index)
        )
    )
    return "\n\n".join(chunks)


def _parse_deck(text: str) -> list[dict]:
    """Tolerantly extract a JSON array of slide objects from the model output."""
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("\n") + 1:] if "\n" in t else t
    start, end = t.find("["), t.rfind("]")
    if start != -1 and end != -1 and end > start:
        t = t[start:end + 1]
    data = json.loads(t)
    if not isinstance(data, list) or not data:
        raise ValueError("deck is not a non-empty JSON array")
    return [d for d in data if isinstance(d, dict)]


def _generate_deck_with_retry(course_name: str, chapter_title: str, material: str, n: int) -> list[dict]:
    last: Exception | None = None
    for _ in range(_MAX_DECK_ATTEMPTS):
        try:
            raw = llm_client.complete(
                prompts.DECK_SYSTEM,
                prompts.deck_user(course_name, chapter_title, material, n),
                max_tokens=4096,
                temperature=0.5,
            )
            return _parse_deck(raw)
        except llm_client.LLMUnavailable as e:
            last = e
        except (ValueError, json.JSONDecodeError) as e:
            last = e
    raise llm_client.LLMUnavailable(str(last) if last else "deck generation failed")


_HANDLERS = {
    JOB_SCRIPT_GENERATION: _handle_script_generation,
    JOB_INGESTION: _handle_ingestion,
}
