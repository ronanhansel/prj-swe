"""Teacher analytics + report export (FR-85..FR-94)."""
from __future__ import annotations

import csv
import io

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app import services
from app.db import get_db
from app.deps import require_teacher
from app.models import Chapter, Course, User

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _own_course(db: Session, course_id: int, teacher: User) -> Course:
    course = db.get(Course, course_id)
    if not course or course.owner_id != teacher.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Course not found."})
    return course


@router.get("/courses/{course_id}")
def course_analytics(
    course_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> dict:
    course = _own_course(db, course_id, teacher)
    students = services.course_students(db, course.id)
    engagement = {"active": 0, "missed": 0, "finished": 0}
    for s in students:
        engagement[s.state] = engagement.get(s.state, 0) + 1
    return {
        "course_id": course.id,
        "name": course.name,
        "enrolled": services.course_enrolled_count(db, course.id),
        "avg_score": services.course_avg_score(db, course.id),
        "ai_questions": services.course_ai_questions(db, course.id),
        "engagement": engagement,
        "students": [s.model_dump() for s in students],
        "chapters": [
            {"id": c.id, "title": c.title, "order_index": c.order_index}
            for c in sorted(course.chapters, key=lambda x: x.order_index)
        ],
    }


@router.get("/chapters/{chapter_id}/heatmap")
def chapter_heatmap(
    chapter_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> dict:
    chapter = db.get(Chapter, chapter_id)
    if not chapter:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    _own_course(db, chapter.course_id, teacher)
    return services.chapter_heatmaps(db, chapter)


@router.get("/courses/{course_id}/export.csv")
def export_csv(
    course_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    course = _own_course(db, course_id, teacher)
    students = services.course_students(db, course.id)

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Student", "Engagement", "Avg Quiz Score (%)", "AI Questions", "Completion (%)"])
    for s in students:
        writer.writerow([s.name, s.state, s.score, s.questions, s.completion])
    buf.seek(0)

    filename = f"{course.name.replace(' ', '_')}_analytics.csv"
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
