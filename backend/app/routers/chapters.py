"""Teacher slide + script authoring and AI generation (FR-27..FR-44)."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import jobs
from app.db import get_db
from app.deps import require_teacher
from app.models import (
    SCRIPT_APPROVED,
    SCRIPT_PENDING,
    Chapter,
    Course,
    Job,
    Slide,
    User,
)
from app.schemas import (
    JobOut,
    SlideCreateIn,
    SlideOut,
    SlideHtmlIn,
    SlideScriptIn,
    SlideTitleIn,
)

router = APIRouter(prefix="/chapters", tags=["chapters"])


def _own_chapter(db: Session, chapter_id: int, teacher: User) -> Chapter:
    chapter = db.get(Chapter, chapter_id)
    if not chapter:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    course = db.get(Course, chapter.course_id)
    if not course or course.owner_id != teacher.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    return chapter


@router.get("/{chapter_id}/slides", response_model=list[SlideOut])
def list_slides(
    chapter_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> list[SlideOut]:
    chapter = _own_chapter(db, chapter_id, teacher)
    return [SlideOut.model_validate(s) for s in sorted(chapter.slides, key=lambda s: s.order_index)]


@router.post("/{chapter_id}/slides", response_model=SlideOut, status_code=201)
def add_slide(
    chapter_id: int,
    body: SlideCreateIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> SlideOut:
    chapter = _own_chapter(db, chapter_id, teacher)
    next_idx = max((s.order_index for s in chapter.slides), default=-1) + 1
    slide = Slide(
        chapter_id=chapter.id,
        order_index=next_idx,
        title=body.title,
        kicker=body.kicker or (chapter.title or "Chapter"),
        bullets=body.bullets,
        script=body.script,
        takeaways=body.takeaways,
    )
    db.add(slide)
    # editing structure invalidates an approved script
    if chapter.script_status == SCRIPT_APPROVED:
        chapter.script_status = SCRIPT_PENDING
    db.commit()
    db.refresh(slide)
    return SlideOut.model_validate(slide)


@router.put("/{chapter_id}/slides/{slide_id}/script", response_model=SlideOut)
def save_script(
    chapter_id: int,
    slide_id: int,
    body: SlideScriptIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> SlideOut:
    chapter = _own_chapter(db, chapter_id, teacher)
    slide = db.get(Slide, slide_id)
    if not slide or slide.chapter_id != chapter.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Slide not found."})
    slide.script = body.script
    # editing an approved script sends it back to pending (FR-42)
    if chapter.script_status == SCRIPT_APPROVED:
        chapter.script_status = SCRIPT_PENDING
    db.commit()
    db.refresh(slide)
    return SlideOut.model_validate(slide)


@router.put("/{chapter_id}/slides/{slide_id}/html", response_model=SlideOut)
def save_html(
    chapter_id: int,
    slide_id: int,
    body: SlideHtmlIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> SlideOut:
    chapter = _own_chapter(db, chapter_id, teacher)
    slide = db.get(Slide, slide_id)
    if not slide or slide.chapter_id != chapter.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Slide not found."})
    slide.html = body.html
    db.commit()
    db.refresh(slide)
    return SlideOut.model_validate(slide)


@router.put("/{chapter_id}/slides/{slide_id}/title", response_model=SlideOut)
def save_title(
    chapter_id: int,
    slide_id: int,
    body: SlideTitleIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> SlideOut:
    chapter = _own_chapter(db, chapter_id, teacher)
    slide = db.get(Slide, slide_id)
    if not slide or slide.chapter_id != chapter.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Slide not found."})
    slide.title = body.title
    db.commit()
    db.refresh(slide)
    return SlideOut.model_validate(slide)


@router.delete("/{chapter_id}/slides/{slide_id}", status_code=204)
def delete_slide(
    chapter_id: int,
    slide_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> None:
    chapter = _own_chapter(db, chapter_id, teacher)
    slide = db.get(Slide, slide_id)
    if not slide or slide.chapter_id != chapter.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Slide not found."})
    db.delete(slide)
    db.commit()


@router.post("/{chapter_id}/generate", response_model=JobOut, status_code=202)
def generate_lecture(
    chapter_id: int,
    background: BackgroundTasks,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> JobOut:
    chapter = _own_chapter(db, chapter_id, teacher)
    job = jobs.create_job(db, chapter.id)
    background.add_task(jobs.run_generation, job.id)
    return JobOut.model_validate(job)


@router.post("/{chapter_id}/approve", response_model=JobOut, status_code=200)
def approve_manually(
    chapter_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> JobOut:
    """Manual approval without AI generation (FR-33)."""
    chapter = _own_chapter(db, chapter_id, teacher)
    chapter.script_status = SCRIPT_APPROVED
    db.commit()
    return JobOut(
        id=0, chapter_id=chapter.id, type="manual_approval",
        status="done", progress=100, stage_label="Approved manually", error=None,
    )


@router.get("/{chapter_id}/job", response_model=JobOut | None)
def latest_job(
    chapter_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> JobOut | None:
    _own_chapter(db, chapter_id, teacher)
    job = db.scalar(
        select(Job).where(Job.chapter_id == chapter_id).order_by(Job.id.desc()).limit(1)
    )
    return JobOut.model_validate(job) if job else None
