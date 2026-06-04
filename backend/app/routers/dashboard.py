"""Student dashboard: summary stats, quiz history, Claude study suggestions (FR-51, FR-82..FR-84)."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from fastapi import APIRouter, Depends

from app import services
from app.ai import llm_client, prompts
from app.db import get_db
from app.deps import require_student
from app.models import (
    Chapter,
    Course,
    Enrollment,
    Quiz,
    QuizAttempt,
    StudentProgress,
    User,
)

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("")
def dashboard(
    student: User = Depends(require_student), db: Session = Depends(get_db)
) -> dict:
    enrollments = list(
        db.scalars(select(Enrollment).where(Enrollment.student_id == student.id))
    )

    courses_summary = []
    total_chapters = 0
    completed_chapters = 0
    for enr in enrollments:
        course = db.get(Course, enr.course_id)
        if not course:
            continue
        chapter_ids = [c.id for c in course.chapters]
        total_chapters += len(chapter_ids)
        for cid in chapter_ids:
            prog = db.scalar(
                select(StudentProgress).where(
                    StudentProgress.student_id == student.id,
                    StudentProgress.chapter_id == cid,
                )
            )
            if prog and prog.completion_percentage >= 100:
                completed_chapters += 1
        completion = services.student_completion(db, student.id, course.id)
        total_secs = sum(
            db.scalars(
                select(StudentProgress.time_spent_seconds).where(
                    StudentProgress.student_id == student.id,
                    StudentProgress.chapter_id.in_(chapter_ids),
                )
            )
        )
        h, m = divmod(total_secs // 60, 60)
        courses_summary.append({
            "course_id": course.id,
            "name": course.name,
            "completion": completion,
            "time_spent_label": f"{h}h {m}m" if h else f"{m}m",
        })

    quiz_history = _quiz_history(db, student, enrollments)

    return {
        "chapters_completed": completed_chapters,
        "chapters_total": total_chapters,
        "streak_days": student.streak_days,
        "courses": courses_summary,
        "quiz_history": quiz_history,
    }


def _quiz_history(db: Session, student: User, enrollments: list[Enrollment]) -> list[dict]:
    history: list[dict] = []
    for enr in enrollments:
        course = db.get(Course, enr.course_id)
        if not course:
            continue
        for ch in sorted(course.chapters, key=lambda c: c.order_index):
            quizzes = db.scalars(select(Quiz).where(Quiz.chapter_id == ch.id))
            for quiz in quizzes:
                attempt = db.scalar(
                    select(QuizAttempt)
                    .where(
                        QuizAttempt.quiz_id == quiz.id,
                        QuizAttempt.student_id == student.id,
                    )
                    .order_by(QuizAttempt.created_at.desc())
                    .limit(1)
                )
                history.append({
                    "course": course.name,
                    "chapter": ch.title or f"Chapter {ch.order_index}",
                    "quiz": quiz.title,
                    "score": attempt.score if attempt else None,
                    "date": attempt.created_at.strftime("%b %d") if attempt else "—",
                    "state": "done" if attempt else "missed",
                })
    return history


@router.get("/suggestions")
def suggestions(
    student: User = Depends(require_student), db: Session = Depends(get_db)
) -> dict:
    """Claude-generated study suggestions grounded in the student's progress."""
    enrollments = list(
        db.scalars(select(Enrollment).where(Enrollment.student_id == student.id))
    )
    lines: list[str] = []
    for enr in enrollments:
        course = db.get(Course, enr.course_id)
        if not course:
            continue
        completion = services.student_completion(db, student.id, course.id)
        score = services.student_avg_score(db, student.id, course.id)
        lines.append(
            f"- {course.name}: {completion}% complete, average quiz score {score}%."
        )
    summary = "\n".join(lines) if lines else "The student has not started any course yet."

    try:
        raw = llm_client.complete(
            prompts.SUGGEST_SYSTEM, prompts.suggest_user(summary), max_tokens=240
        )
        items = [ln.strip(" -•\t") for ln in raw.splitlines() if ln.strip()][:3]
    except llm_client.LLMUnavailable:
        items = []

    if not items:
        items = ["Start your first lecture to get personalised recommendations."] if not lines else [
            "Keep your streak going — review your most recent chapter today.",
        ]
    return {"suggestions": items}
