"""Material upload, replace, delete + async text extraction/chunking (FR-23..FR-26, FR-43, FR-44).

Upload persists the file and enqueues an ``ingestion`` job, returning 201
immediately — extraction/chunking runs off the request path (in-process thread
for the demo, a separate worker in production) so a large PDF never stalls the
event loop or blocks concurrent requests. The Material's ``embed_status`` tracks
progress (pending → processing → embedded); the teacher UI can poll the job.
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app import jobs, storage
from app.broker import get_broker
from app.config import settings
from app.db import get_db
from app.deps import require_teacher
from app.models import (
    CHUNK_PENDING,
    JOB_INGESTION,
    Chapter,
    Course,
    Material,
    User,
)
from app.schemas import MaterialOut

router = APIRouter(prefix="/chapters", tags=["materials"])


def _own_chapter(db: Session, chapter_id: int, teacher: User) -> Chapter:
    chapter = db.get(Chapter, chapter_id)
    if not chapter:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    course = db.get(Course, chapter.course_id)
    if not course or course.owner_id != teacher.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    return chapter


@router.get("/{chapter_id}/materials", response_model=list[MaterialOut])
def list_materials(
    chapter_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> list[MaterialOut]:
    chapter = _own_chapter(db, chapter_id, teacher)
    return [MaterialOut.model_validate(m) for m in chapter.materials]


@router.post("/{chapter_id}/materials", response_model=MaterialOut, status_code=201)
async def upload_material(
    chapter_id: int,
    file: UploadFile = File(...),
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> MaterialOut:
    chapter = _own_chapter(db, chapter_id, teacher)
    ftype = storage.file_type_for(file.filename or "")
    if not ftype:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "bad_type", "message": "Unsupported file type. Please upload PDF, DOC, DOCX, PPT, or PPTX files."},
        )
    raw = await file.read()
    if len(raw) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={"code": "too_large", "message": f"File is too large. Maximum allowed size is {settings.max_upload_mb} MB."},
        )
    key = storage.save_upload(chapter.id, file.filename or "upload", raw)
    material = Material(
        chapter_id=chapter.id,
        file_name=file.filename or "upload",
        file_type=ftype,
        file_path=key,
        size_bytes=len(raw),
        embed_status=CHUNK_PENDING,
    )
    db.add(material)
    db.commit()
    db.refresh(material)

    # Extraction/chunking runs off the request path. Return immediately; the
    # ingestion job flips embed_status to "embedded" when the chunks are indexed.
    job = jobs.create_job(db, chapter.id, job_type=JOB_INGESTION)
    get_broker().enqueue(job.id)
    db.refresh(material)
    return MaterialOut.model_validate(material)


@router.delete("/{chapter_id}/materials/{material_id}", status_code=204)
def delete_material(
    chapter_id: int,
    material_id: int,
    teacher: User = Depends(require_teacher),
    db: Session = Depends(get_db),
) -> None:
    chapter = _own_chapter(db, chapter_id, teacher)
    material = db.get(Material, material_id)
    if not material or material.chapter_id != chapter.id:
        raise HTTPException(404, detail={"code": "not_found", "message": "Material not found."})
    # purge chunks + file (IR-022)
    for chunk in list(material.chapter.chunks):
        if chunk.material_id == material.id:
            db.delete(chunk)
    storage.delete_file(material.file_path)
    db.delete(material)
    db.commit()
