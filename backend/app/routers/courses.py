"""Teacher course + chapter management (FR-13..FR-22, FR-34..FR-37, publish)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import services
from app.db import get_db
from app.deps import require_teacher
from app.models import (
    COURSE_DRAFT,
    COURSE_PUBLISHED,
    SCRIPT_APPROVED,
    Chapter,
    Course,
    User,
)
from app.schemas import (
    AvatarConfig,
    ChapterUpdateIn,
    CourseCreateIn,
    CourseDetailOut,
    CourseOut,
    CourseUpdateIn,
)

router = APIRouter(prefix="/courses", tags=["courses"])


def _own_course(db: Session, course_id: int, teacher: User) -> Course:
    course = db.get(Course, course_id)
    if not course or course.owner_id != teacher.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Course not found."})
    return course


@router.get("", response_model=list[CourseOut])
def list_courses(
    teacher: User = Depends(require_teacher), db: Session = Depends(get_db)
) -> list[CourseOut]:
    courses = db.scalars(
        select(Course).where(Course.owner_id == teacher.id).order_by(Course.created_at.desc())
    )
    return [services.build_course_out(db, c) for c in courses]


@router.post("", response_model=CourseDetailOut, status_code=201)
def create_course(
    body: CourseCreateIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> CourseDetailOut:
    course = Course(
        owner_id=teacher.id,
        name=body.name.strip(),
        join_code=services.generate_join_code(db),
        status=COURSE_DRAFT,
    )
    db.add(course)
    db.flush()
    for i in range(1, body.chapters + 1):
        db.add(Chapter(course_id=course.id, title="", order_index=i))
    db.commit()
    db.refresh(course)
    return _detail(db, course)


@router.get("/{course_id}", response_model=CourseDetailOut)
def get_course(
    course_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> CourseDetailOut:
    return _detail(db, _own_course(db, course_id, teacher))


@router.patch("/{course_id}", response_model=CourseDetailOut)
def update_course(
    course_id: int,
    body: CourseUpdateIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> CourseDetailOut:
    course = _own_course(db, course_id, teacher)
    # name/structure editable only while DRAFT (FR-16)
    if body.name is not None:
        if course.status != COURSE_DRAFT:
            raise HTTPException(409, detail={"code": "locked", "message": "Course name can only be changed while in draft."})
        course.name = body.name.strip()
    if body.avatar_name is not None:
        course.avatar_name = body.avatar_name
    if body.voice_language is not None:
        course.voice_language = body.voice_language
    if body.voice_accent is not None:
        course.voice_accent = body.voice_accent
    if body.speech_rate is not None:
        course.speech_rate = body.speech_rate
    db.commit()
    db.refresh(course)
    return _detail(db, course)


@router.put("/{course_id}/avatar", response_model=CourseDetailOut)
def configure_avatar(
    course_id: int,
    body: AvatarConfig,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> CourseDetailOut:
    course = _own_course(db, course_id, teacher)
    course.avatar_name = body.avatar_name
    course.voice_language = body.voice_language
    course.voice_accent = body.voice_accent
    course.speech_rate = body.speech_rate
    db.commit()
    db.refresh(course)
    return _detail(db, course)


@router.post("/{course_id}/chapters", response_model=CourseDetailOut, status_code=201)
def add_chapter(
    course_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> CourseDetailOut:
    course = _own_course(db, course_id, teacher)
    next_idx = max((c.order_index for c in course.chapters), default=0) + 1
    db.add(Chapter(course_id=course.id, title="", order_index=next_idx))
    db.commit()
    db.refresh(course)
    return _detail(db, course)


@router.patch("/{course_id}/chapters/{chapter_id}", response_model=CourseDetailOut)
def update_chapter(
    course_id: int,
    chapter_id: int,
    body: ChapterUpdateIn,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> CourseDetailOut:
    course = _own_course(db, course_id, teacher)
    chapter = db.get(Chapter, chapter_id)
    if not chapter or chapter.course_id != course.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    if body.title is not None:
        chapter.title = body.title.strip()
    if body.order_index is not None:
        chapter.order_index = body.order_index
    db.commit()
    db.refresh(course)
    return _detail(db, course)


@router.post("/{course_id}/publish", response_model=CourseDetailOut)
def publish_course(
    course_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> CourseDetailOut:
    course = _own_course(db, course_id, teacher)
    # validation: every chapter needs an approved script (FR-17)
    problems: list[str] = []
    for ch in course.chapters:
        if ch.script_status != SCRIPT_APPROVED:
            label = ch.title or f"Chapter {ch.order_index}"
            problems.append(f"{label}: script not approved")
    if problems:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "incomplete", "message": "Some chapters are not ready to publish.", "problems": problems},
        )
    course.status = COURSE_PUBLISHED
    db.commit()
    db.refresh(course)
    return _detail(db, course)


@router.delete("/{course_id}", status_code=204)
def delete_course(
    course_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> None:
    course = _own_course(db, course_id, teacher)
    db.delete(course)
    db.commit()


@router.delete("/{course_id}/chapters/{chapter_id}", status_code=204)
def delete_chapter(
    course_id: int,
    chapter_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> None:
    course = _own_course(db, course_id, teacher)
    chapter = db.get(Chapter, chapter_id)
    if not chapter or chapter.course_id != course.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    db.delete(chapter)
    db.commit()


def _detail(db: Session, course: Course) -> CourseDetailOut:
    base = services.build_course_out(db, course)
    chapters = sorted(course.chapters, key=lambda c: c.order_index)
    return CourseDetailOut(
        **base.model_dump(),
        chapters=[services.build_chapter_out(db, c) for c in chapters],
    )
