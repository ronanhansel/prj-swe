"""Quiz creation (teacher) + delivery/grading (student) (FR-61..FR-72)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user, require_student, require_teacher
from app.models import (
    COURSE_PUBLISHED,
    Q_MC,
    Chapter,
    Course,
    Enrollment,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    User,
)
from app.schemas import (
    QuizCreateIn,
    QuizOut,
    QuizResultOut,
    QuizSubmitIn,
)

router = APIRouter(tags=["quiz"])


def _own_chapter(db: Session, chapter_id: int, teacher: User) -> Chapter:
    chapter = db.get(Chapter, chapter_id)
    if not chapter:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    course = db.get(Course, chapter.course_id)
    if not course or course.owner_id != teacher.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    return chapter


@router.post("/chapters/{chapter_id}/quizzes", response_model=QuizOut, status_code=201)
def create_quiz(
    chapter_id: int,
    body: QuizCreateIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> QuizOut:
    chapter = _own_chapter(db, chapter_id, teacher)
    # validation: MC questions need >= 2 options and a valid correct index
    for i, q in enumerate(body.questions):
        if not q.text.strip():
            raise HTTPException(422, detail={"code": "bad_question", "message": f"Question {i + 1} is missing text."})
        if q.type == Q_MC:
            if len(q.options) < 2:
                raise HTTPException(422, detail={"code": "bad_question", "message": f"Question {i + 1} needs at least 2 options."})
            if q.correct_index is None or not (0 <= q.correct_index < len(q.options)):
                raise HTTPException(422, detail={"code": "bad_question", "message": f"Question {i + 1} needs a valid correct answer."})

    quiz = Quiz(chapter_id=chapter.id, title=body.title.strip())
    db.add(quiz)
    db.flush()
    for i, q in enumerate(body.questions):
        db.add(
            QuizQuestion(
                quiz_id=quiz.id,
                order_index=i,
                type=q.type,
                text=q.text.strip(),
                options=q.options,
                correct_index=q.correct_index,
            )
        )
    db.commit()
    db.refresh(quiz)
    return QuizOut.model_validate(quiz)


@router.delete("/quizzes/{quiz_id}", status_code=204)
def delete_quiz(
    quiz_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> None:
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(404, detail={"code": "not_found", "message": "Quiz not found."})
    _own_chapter(db, quiz.chapter_id, teacher)
    db.delete(quiz)
    db.commit()


@router.get("/chapters/{chapter_id}/quiz", response_model=QuizOut | None)
def get_chapter_quiz(
    chapter_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> QuizOut | None:
    """First quiz for a chapter, without correct answers (student-safe)."""
    quiz = db.scalar(select(Quiz).where(Quiz.chapter_id == chapter_id).limit(1))
    return QuizOut.model_validate(quiz) if quiz else None


@router.post("/quizzes/{quiz_id}/submit", response_model=QuizResultOut)
def submit_quiz(
    quiz_id: int,
    body: QuizSubmitIn,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> QuizResultOut:
    quiz = db.get(Quiz, quiz_id)
    if not quiz:
        raise HTTPException(404, detail={"code": "not_found", "message": "Quiz not found."})
    # must be enrolled in the owning course
    chapter = db.get(Chapter, quiz.chapter_id)
    enrolled = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student.id,
            Enrollment.course_id == chapter.course_id,
        )
    )
    if not enrolled:
        raise HTTPException(403, detail={"code": "not_enrolled", "message": "You are not enrolled in this course."})

    questions = sorted(quiz.questions, key=lambda q: q.order_index)
    auto_total = 0
    correct = 0
    pending = 0
    per_question: list[dict] = []

    for q in questions:
        ans = body.answers.get(str(q.id))
        if q.type == Q_MC:
            auto_total += 1
            try:
                chosen = int(ans) if ans is not None else -1
            except (ValueError, TypeError):
                chosen = -1
            is_correct = chosen == q.correct_index
            if is_correct:
                correct += 1
            per_question.append({
                "id": q.id,
                "type": q.type,
                "correct": is_correct,
                "chosen": chosen,
                "correct_index": q.correct_index,
            })
        else:
            pending += 1
            per_question.append({
                "id": q.id,
                "type": q.type,
                "pending": True,
                "answer": ans,
            })

    score = round((correct / auto_total) * 100, 1) if auto_total else 0.0
    attempt = QuizAttempt(
        quiz_id=quiz.id,
        student_id=student.id,
        score=score,
        answers_json={str(k): v for k, v in body.answers.items()},
        pending_review=pending,
    )
    db.add(attempt)
    db.commit()
    db.refresh(attempt)

    return QuizResultOut(
        attempt_id=attempt.id,
        score=score,
        total=auto_total,
        correct=correct,
        pending_review=pending,
        per_question=per_question,
    )
