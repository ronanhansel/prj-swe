"""Material upload, replace, delete + text extraction/chunking (FR-23..FR-26, FR-43, FR-44)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app import storage
from app.config import settings
from app.db import get_db
from app.deps import require_teacher
from app.models import (
    CHUNK_EMBEDDED,
    Chapter,
    Course,
    DocumentChunk,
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


def _ingest(db: Session, chapter: Chapter, material: Material, raw: bytes) -> None:
    """Extract text, chunk, and store DocumentChunks for RAG grounding."""
    text = storage.extract_text(material.file_path, material.file_type)
    chunks = storage.chunk_text(text)
    if not chunks:
        material.embed_status = CHUNK_EMBEDDED  # nothing to embed, not an error
        db.commit()
        return
    for i, content in enumerate(chunks):
        db.add(
            DocumentChunk(
                chapter_id=chapter.id,
                material_id=material.id,
                chunk_index=i,
                content=content,
                source_label=f"{material.file_name} · part {i + 1}",
                status=CHUNK_EMBEDDED,
            )
        )
    db.commit()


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
    path = storage.save_upload(chapter.id, file.filename or "upload", raw)
    material = Material(
        chapter_id=chapter.id,
        file_name=file.filename or "upload",
        file_type=ftype,
        file_path=path,
        size_bytes=len(raw),
        embed_status=CHUNK_EMBEDDED,
    )
    db.add(material)
    db.commit()
    db.refresh(material)
    _ingest(db, chapter, material, raw)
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
