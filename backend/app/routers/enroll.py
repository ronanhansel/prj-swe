"""Student enrollment + course/chapter access (FR-45..FR-51)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import services
from app.db import get_db
from app.deps import require_student
from app.models import (
    COURSE_PUBLISHED,
    Course,
    Enrollment,
    StudentProgress,
    User,
    utcnow,
)
from app.schemas import EnrolledCourseOut, EnrollIn

router = APIRouter(prefix="/enroll", tags=["enrollment"])


def _time_label(seconds: int) -> str:
    h, m = divmod(seconds // 60, 60)
    return f"{h}h {m}m" if h else f"{m}m"


def _enrolled_out(db: Session, enr: Enrollment) -> EnrolledCourseOut:
    course = db.get(Course, enr.course_id)
    chapter_ids = [c.id for c in course.chapters]
    completion = services.student_completion(db, enr.student_id, course.id)
    total_secs = sum(
        db.scalars(
            select(StudentProgress.time_spent_seconds).where(
                StudentProgress.student_id == enr.student_id,
                StudentProgress.chapter_id.in_(chapter_ids),
            )
        )
    )
    return EnrolledCourseOut(
        course_id=course.id,
        name=course.name,
        join_code=course.join_code,
        chapter_count=len(course.chapters),
        completion=completion,
        time_spent_label=_time_label(total_secs),
        current=enr.last_chapter_id is not None,
        last_chapter_id=enr.last_chapter_id,
    )


@router.get("", response_model=list[EnrolledCourseOut])
def my_courses(
    student: User = Depends(require_student), db: Session = Depends(get_db)
) -> list[EnrolledCourseOut]:
    enrollments = list(
        db.scalars(
            select(Enrollment)
            .where(Enrollment.student_id == student.id)
            .order_by(Enrollment.last_accessed_at.desc())
        )
    )
    return [_enrolled_out(db, e) for e in enrollments]


@router.post("", response_model=EnrolledCourseOut, status_code=201)
def join_course(
    body: EnrollIn,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> EnrolledCourseOut:
    code = body.join_code.strip().upper()
    course = db.scalar(select(Course).where(Course.join_code == code))
    if not course or course.status != COURSE_PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "invalid_code", "message": "Invalid course code. Please check the code and try again."},
        )
    existing = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student.id,
            Enrollment.course_id == course.id,
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "already_enrolled", "message": "You are already enrolled in this course."},
        )
    enr = Enrollment(student_id=student.id, course_id=course.id)
    db.add(enr)
    db.commit()
    db.refresh(enr)
    return _enrolled_out(db, enr)
