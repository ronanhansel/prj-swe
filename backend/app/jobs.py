"""Background generation jobs.

Runs via FastAPI BackgroundTasks (the demo-grade stand-in for Celery/Redis,
isolated here so it can be swapped later). A job generates a spoken script for
every slide in a chapter via Claude, updates progress as it goes, retries on
LLM failure up to NFR-AVL-02's limit, and flips the chapter's script status.
"""
from __future__ import annotations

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
    Job,
    Notification,
    Slide,
)

_MAX_ATTEMPTS = 3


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

        slides = list(
            db.scalars(
                select(Slide)
                .where(Slide.chapter_id == chapter.id)
                .order_by(Slide.order_index)
            )
        )
        if not slides:
            _fail(db, job, "No slides to generate")
            return

        job.attempts += 1
        job.status = JOB_PROCESSING
        db.commit()

        course = chapter.course
        total = len(slides)
        for i, slide in enumerate(slides):
            job.stage_label = f"Generating narration {i + 1}/{total}"
            job.progress = int((i / total) * 90)
            db.commit()

            script = _generate_with_retry(
                course.name, chapter.title, slide
            )
            slide.script = script
            # derive lightweight takeaways from the generated script
            try:
                tk = llm_client.complete(
                    prompts.SCRIPT_SYSTEM,
                    prompts.takeaways_user(slide.title, script),
                    max_tokens=120,
                    temperature=0.3,
                )
                slide.takeaways = [
                    ln.strip(" -•\t") for ln in tk.splitlines() if ln.strip()
                ][:3]
            except llm_client.LLMUnavailable:
                slide.takeaways = slide.takeaways or []
            db.commit()

        job.progress = 100
        job.status = JOB_DONE
        job.stage_label = "Complete"
        chapter.script_status = SCRIPT_APPROVED
        db.add(
            Notification(
                user_id=course.owner_id,
                message=f"Lecture for “{chapter.title}” is ready.",
                link_route=f"/teacher/courses/{course.id}/chapters/{chapter.id}",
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


def _generate_with_retry(course_name: str, chapter_title: str, slide: Slide) -> str:
    notes = "\n".join(slide.bullets or [])
    last: Exception | None = None
    for _ in range(_MAX_ATTEMPTS):
        try:
            return llm_client.complete(
                prompts.SCRIPT_SYSTEM,
                prompts.script_user(
                    course_name, chapter_title, slide.title, slide.bullets or [], notes
                ),
                max_tokens=400,
            )
        except llm_client.LLMUnavailable as e:
            last = e
    raise llm_client.LLMUnavailable(str(last) if last else "generation failed")


def _fail(db: Session, job: Job, message: str) -> None:
    job.status = JOB_FAILED
    job.error = message
    job.stage_label = "Failed"
    chapter = db.get(Chapter, job.chapter_id)
    if chapter and chapter.script_status == SCRIPT_PROCESSING:
        chapter.script_status = SCRIPT_PENDING
    db.commit()
