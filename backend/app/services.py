"""Shared computed-field helpers and analytics aggregation.

Centralises the derived metrics that several routers need (course enrollment
counts, average quiz score, AI-question totals, per-student engagement state,
slide heatmaps) so the logic lives in one place.
"""
from __future__ import annotations

import random
import string
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    AIChatLog,
    Chapter,
    Course,
    Enrollment,
    Quiz,
    QuizAttempt,
    Slide,
    StudentProgress,
    User,
    utcnow,
)
from app.schemas import (
    AvatarConfig,
    ChapterOut,
    CourseOut,
    StudentStatOut,
)

# a student is "missed"/at-risk if inactive beyond this window
MISSED_DAYS = 7


def generate_join_code(db: Session) -> str:
    alphabet = string.ascii_uppercase + string.digits
    while True:
        code = "".join(random.choices(alphabet, k=6))
        if not db.scalar(select(Course).where(Course.join_code == code)):
            return code


def avatar_of(course: Course) -> AvatarConfig:
    return AvatarConfig(
        avatar_name=course.avatar_name,
        voice_language=course.voice_language,
        voice_accent=course.voice_accent,
        speech_rate=course.speech_rate,
    )


def _course_chapter_ids(db: Session, course_id: int) -> list[int]:
    return list(
        db.scalars(select(Chapter.id).where(Chapter.course_id == course_id))
    )


def course_enrolled_count(db: Session, course_id: int) -> int:
    return (
        db.scalar(
            select(func.count(Enrollment.id)).where(
                Enrollment.course_id == course_id
            )
        )
        or 0
    )


def course_ai_questions(db: Session, course_id: int) -> int:
    chapter_ids = _course_chapter_ids(db, course_id)
    if not chapter_ids:
        return 0
    return (
        db.scalar(
            select(func.count(AIChatLog.id)).where(
                AIChatLog.chapter_id.in_(chapter_ids)
            )
        )
        or 0
    )


def course_avg_score(db: Session, course_id: int) -> float:
    chapter_ids = _course_chapter_ids(db, course_id)
    if not chapter_ids:
        return 0.0
    quiz_ids = list(
        db.scalars(select(Quiz.id).where(Quiz.chapter_id.in_(chapter_ids)))
    )
    if not quiz_ids:
        return 0.0
    avg = db.scalar(
        select(func.avg(QuizAttempt.score)).where(QuizAttempt.quiz_id.in_(quiz_ids))
    )
    return round(float(avg), 1) if avg is not None else 0.0


def build_course_out(db: Session, course: Course) -> CourseOut:
    return CourseOut(
        id=course.id,
        name=course.name,
        join_code=course.join_code,
        status=course.status,
        avatar=avatar_of(course),
        chapter_count=len(course.chapters),
        enrolled=course_enrolled_count(db, course.id),
        avg_score=course_avg_score(db, course.id),
        ai_questions=course_ai_questions(db, course.id),
    )


def build_chapter_out(db: Session, chapter: Chapter) -> ChapterOut:
    slide_count = (
        db.scalar(
            select(func.count(Slide.id)).where(Slide.chapter_id == chapter.id)
        )
        or 0
    )
    has_quiz = bool(
        db.scalar(select(Quiz.id).where(Quiz.chapter_id == chapter.id).limit(1))
    )
    return ChapterOut(
        id=chapter.id,
        title=chapter.title,
        order_index=chapter.order_index,
        script_status=chapter.script_status,
        slide_count=slide_count,
        material_count=len(chapter.materials),
        has_quiz=has_quiz,
    )


# ---------------- per-student analytics ----------------
def student_completion(db: Session, student_id: int, course_id: int) -> float:
    chapter_ids = _course_chapter_ids(db, course_id)
    if not chapter_ids:
        return 0.0
    rows = list(
        db.scalars(
            select(StudentProgress.completion_percentage).where(
                StudentProgress.student_id == student_id,
                StudentProgress.chapter_id.in_(chapter_ids),
            )
        )
    )
    if not rows:
        return 0.0
    # average completion across all chapters (un-started chapters count as 0)
    return round(sum(rows) / len(chapter_ids), 1)


def student_avg_score(db: Session, student_id: int, course_id: int) -> float:
    chapter_ids = _course_chapter_ids(db, course_id)
    quiz_ids = list(
        db.scalars(select(Quiz.id).where(Quiz.chapter_id.in_(chapter_ids)))
    )
    if not quiz_ids:
        return 0.0
    avg = db.scalar(
        select(func.avg(QuizAttempt.score)).where(
            QuizAttempt.student_id == student_id,
            QuizAttempt.quiz_id.in_(quiz_ids),
        )
    )
    return round(float(avg), 1) if avg is not None else 0.0


def student_question_count(db: Session, student_id: int, course_id: int) -> int:
    chapter_ids = _course_chapter_ids(db, course_id)
    if not chapter_ids:
        return 0
    return (
        db.scalar(
            select(func.count(AIChatLog.id)).where(
                AIChatLog.student_id == student_id,
                AIChatLog.chapter_id.in_(chapter_ids),
            )
        )
        or 0
    )


def engagement_state(
    db: Session, student_id: int, course_id: int, completion: float
) -> str:
    if completion >= 100:
        return "finished"
    enr = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student_id,
            Enrollment.course_id == course_id,
        )
    )
    if enr and enr.last_accessed_at:
        last = enr.last_accessed_at
        # normalise naive/aware comparison
        cutoff = utcnow().replace(tzinfo=None) - timedelta(days=MISSED_DAYS)
        ref = last.replace(tzinfo=None) if last.tzinfo else last
        if ref < cutoff:
            return "missed"
    return "active"


def course_students(db: Session, course_id: int) -> list[StudentStatOut]:
    enrollments = list(
        db.scalars(select(Enrollment).where(Enrollment.course_id == course_id))
    )
    out: list[StudentStatOut] = []
    for enr in enrollments:
        user = db.get(User, enr.student_id)
        if not user:
            continue
        completion = student_completion(db, user.id, course_id)
        out.append(
            StudentStatOut(
                name=user.name,
                state=engagement_state(db, user.id, course_id, completion),
                score=student_avg_score(db, user.id, course_id),
                questions=student_question_count(db, user.id, course_id),
                completion=completion,
            )
        )
    return out


def chapter_heatmaps(db: Session, chapter: Chapter) -> dict:
    """Return per-slide replay and AI-question frequency arrays for a chapter."""
    slides = sorted(chapter.slides, key=lambda s: s.order_index)
    n = len(slides)
    replay = [0] * n
    question = [0] * n

    for prog in db.scalars(
        select(StudentProgress).where(StudentProgress.chapter_id == chapter.id)
    ):
        for k, v in (prog.slide_replays or {}).items():
            try:
                idx = int(k)
            except (ValueError, TypeError):
                continue
            if 0 <= idx < n:
                replay[idx] += int(v)

    for log in db.scalars(
        select(AIChatLog).where(AIChatLog.chapter_id == chapter.id)
    ):
        idx = log.slide_index
        if 0 <= idx < n:
            question[idx] += 1

    return {
        "slides": [s.title for s in slides],
        "replay": replay,
        "question": question,
    }
