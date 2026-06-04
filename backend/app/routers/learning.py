"""Student learning: chapter content access + progress sync (FR-52..FR-60, FR-79, FR-80)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import services
from app.ai import llm_client
from app.config import settings
from app.db import get_db
from app.deps import require_student
from app.models import (
    COURSE_PUBLISHED,
    Chapter,
    Course,
    Enrollment,
    Material,
    Slide,
    StudentProgress,
    User,
    utcnow,
)
from app.schemas import (
    AvatarConfig,
    ChapterOut,
    MaterialOut,
    ProgressSyncIn,
    SlideOut,
    TTSIn,
)

router = APIRouter(prefix="/learn", tags=["learning"])


@router.post("/tts")
def tts(body: TTSIn, student: User = Depends(require_student)) -> Response:
    """Synthesize narration audio server-side (Groq Orpheus 'troy')."""
    if settings.tts_provider != "groq":
        raise HTTPException(400, detail={"code": "tts_disabled", "message": "Server TTS is not enabled."})
    try:
        audio = llm_client.groq_tts(body.text)
    except llm_client.LLMUnavailable:
        raise HTTPException(503, detail={"code": "tts_unavailable", "message": "Text-to-speech is temporarily unavailable."})
    return Response(content=audio, media_type="audio/wav")


def _enrolled_course(db: Session, course_id: int, student: User) -> Course:
    course = db.get(Course, course_id)
    if not course or course.status != COURSE_PUBLISHED:
        raise HTTPException(404, detail={"code": "not_found", "message": "Course not found."})
    enr = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student.id,
            Enrollment.course_id == course_id,
        )
    )
    if not enr:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"code": "not_enrolled", "message": "You are not enrolled in this course."},
        )
    return course


@router.get("/courses/{course_id}")
def course_overview(
    course_id: int,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> dict:
    course = _enrolled_course(db, course_id, student)
    chapters_out = []
    for ch in sorted(course.chapters, key=lambda c: c.order_index):
        prog = db.scalar(
            select(StudentProgress).where(
                StudentProgress.student_id == student.id,
                StudentProgress.chapter_id == ch.id,
            )
        )
        co = services.build_chapter_out(db, ch)
        chapters_out.append(
            {**co.model_dump(), "completion": prog.completion_percentage if prog else 0.0}
        )
    return {
        "id": course.id,
        "name": course.name,
        "avatar": AvatarConfig(
            avatar_name=course.avatar_name,
            voice_language=course.voice_language,
            voice_accent=course.voice_accent,
            speech_rate=course.speech_rate,
        ).model_dump(),
        "chapters": chapters_out,
    }


@router.get("/chapters/{chapter_id}")
def chapter_content(
    chapter_id: int,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> dict:
    chapter = db.get(Chapter, chapter_id)
    if not chapter:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    course = _enrolled_course(db, chapter.course_id, student)

    # update recently-accessed pointer
    enr = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student.id,
            Enrollment.course_id == course.id,
        )
    )
    if enr:
        enr.last_chapter_id = chapter.id
        enr.last_accessed_at = utcnow()
        db.commit()

    prog = db.scalar(
        select(StudentProgress).where(
            StudentProgress.student_id == student.id,
            StudentProgress.chapter_id == chapter.id,
        )
    )
    slides = sorted(chapter.slides, key=lambda s: s.order_index)
    return {
        "id": chapter.id,
        "title": chapter.title,
        "course_id": course.id,
        "course_name": course.name,
        "avatar": AvatarConfig(
            avatar_name=course.avatar_name,
            voice_language=course.voice_language,
            voice_accent=course.voice_accent,
            speech_rate=course.speech_rate,
        ).model_dump(),
        "slides": [SlideOut.model_validate(s).model_dump() for s in slides],
        "materials": [MaterialOut.model_validate(m).model_dump() for m in chapter.materials],
        "has_quiz": services.build_chapter_out(db, chapter).has_quiz,
        "last_slide_index": prog.last_slide_index if prog else 0,
        "completion": prog.completion_percentage if prog else 0.0,
    }


@router.post("/progress")
def sync_progress(
    body: ProgressSyncIn,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> dict:
    chapter = db.get(Chapter, body.chapter_id)
    if not chapter:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    _enrolled_course(db, chapter.course_id, student)

    prog = db.scalar(
        select(StudentProgress).where(
            StudentProgress.student_id == student.id,
            StudentProgress.chapter_id == chapter.id,
        )
    )
    if not prog:
        # column defaults apply at INSERT time, so set explicit zeros for the
        # in-memory object we read back below before the flush.
        prog = StudentProgress(
            student_id=student.id,
            chapter_id=chapter.id,
            time_spent_seconds=0,
            completion_percentage=0.0,
            slide_replays={},
        )
        db.add(prog)

    prog.last_slide_index = body.last_slide_index
    prog.slides_visited = sorted(set(body.slides_visited))
    # monotonically increase recorded values to survive out-of-order syncs
    prog.time_spent_seconds = max(prog.time_spent_seconds or 0, body.time_spent_seconds)
    prog.completion_percentage = max(
        prog.completion_percentage or 0.0, body.completion_percentage
    )

    if body.replayed_slide is not None:
        key = str(body.replayed_slide)
        replays = dict(prog.slide_replays or {})
        replays[key] = replays.get(key, 0) + 1
        prog.slide_replays = replays

    _bump_streak(db, student)
    db.commit()
    return {"ok": True, "completion": prog.completion_percentage}


def _bump_streak(db: Session, student: User) -> None:
    today = utcnow().strftime("%Y-%m-%d")
    if student.streak_last_date == today:
        return
    from datetime import datetime, timedelta

    yesterday = (utcnow() - timedelta(days=1)).strftime("%Y-%m-%d")
    if student.streak_last_date == yesterday:
        student.streak_days += 1
    else:
        student.streak_days = 1
    student.streak_last_date = today
