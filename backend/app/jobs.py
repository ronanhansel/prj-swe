"""Background generation jobs.

Runs via FastAPI BackgroundTasks (the demo-grade stand-in for Celery/Redis,
isolated here so it can be swapped later). A job generates a spoken script for
every slide in a chapter via Claude, updates progress as it goes, retries on
LLM failure up to NFR-AVL-02's limit, and flips the chapter's script status.
"""
from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai import llm_client, prompts
from app.db import SessionLocal
from app.models import (
    JOB_DONE,
    JOB_FAILED,
    JOB_PROCESSING,
    SCRIPT_APPROVED,
    SCRIPT_PENDING,
    SCRIPT_PROCESSING,
    Chapter,
    DocumentChunk,
    Job,
    Notification,
    Slide,
)

_MAX_ATTEMPTS = 3


def chapter_route(course_id: int, chapter_id: int) -> str:
    """Frontend deep-link for a chapter authoring page.

    Single source of truth for the notification link so it stays in lockstep
    with the Next.js route `app/teacher/course/[id]/chapter/[cid]` (singular
    segments — an earlier bug pluralised these and 404'd).
    """
    return f"/teacher/course/{course_id}/chapter/{chapter_id}"


def create_job(db: Session, chapter_id: int) -> Job:
    job = Job(chapter_id=chapter_id, type="script_generation")
    db.add(job)
    # mark chapter as processing so the UI reflects it immediately
    chapter = db.get(Chapter, chapter_id)
    if chapter:
        chapter.script_status = SCRIPT_PROCESSING
    db.commit()
    db.refresh(job)
    return job


def run_generation(job_id: int) -> None:
    """Entry point handed to BackgroundTasks. Owns its own DB session."""
    db = SessionLocal()
    try:
        job = db.get(Job, job_id)
        if not job:
            return
        chapter = db.get(Chapter, job.chapter_id)
        if not chapter:
            _fail(db, job, "Chapter not found")
            return

        existing = list(
            db.scalars(
                select(Slide)
                .where(Slide.chapter_id == chapter.id)
                .order_by(Slide.order_index)
            )
        )

        job.attempts += 1
        job.status = JOB_PROCESSING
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

        # replace the chapter's slides with the AI-generated deck
        for s in existing:
            db.delete(s)
        db.flush()
        for i, sd in enumerate(deck):
            db.add(
                Slide(
                    chapter_id=chapter.id,
                    order_index=i,
                    html=str(sd.get("html", "")),
                    script=str(sd.get("script", "")),
                )
            )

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
    except llm_client.LLMUnavailable as e:
        job = db.get(Job, job_id)
        if job:
            _fail(db, job, f"AI generation failed: {e}")
    except Exception as e:  # noqa: BLE001 - background task must not crash silently
        job = db.get(Job, job_id)
        if job:
            _fail(db, job, str(e)[:480])
    finally:
        db.close()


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
    for _ in range(_MAX_ATTEMPTS):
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


def _fail(db: Session, job: Job, message: str) -> None:
    job.status = JOB_FAILED
    job.error = message
    job.stage_label = "Failed"
    chapter = db.get(Chapter, job.chapter_id)
    if chapter and chapter.script_status == SCRIPT_PROCESSING:
        chapter.script_status = SCRIPT_PENDING
    db.commit()
