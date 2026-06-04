"""Local file storage adapter + document text extraction and chunking.

For the demo, uploaded files live under ``settings.upload_dir``. The Storage
functions are the single seam to swap for S3/R2 object storage later
(IR-SW-07, NFR-MNT-03). Text extraction supports the SRS-mandated formats:
PDF, DOC/DOCX, PPT/PPTX.
"""
from __future__ import annotations

import os
import re
import uuid

from app.config import settings

# map file extension -> coarse type stored on the material row
_EXT_TYPE = {
    ".pdf": "pdf",
    ".doc": "doc",
    ".docx": "doc",
    ".ppt": "ppt",
    ".pptx": "ppt",
}
ALLOWED_EXTS = set(_EXT_TYPE.keys())


def file_type_for(filename: str) -> str | None:
    _, ext = os.path.splitext(filename.lower())
    return _EXT_TYPE.get(ext)


def save_upload(chapter_id: int, filename: str, data: bytes) -> str:
    """Persist bytes under uploads/chapter_<id>/ and return the stored path."""
    folder = os.path.join(settings.upload_dir, f"chapter_{chapter_id}")
    os.makedirs(folder, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    unique = f"{uuid.uuid4().hex[:8]}_{safe}"
    path = os.path.join(folder, unique)
    with open(path, "wb") as f:
        f.write(data)
    return path


def delete_file(path: str) -> None:
    try:
        os.remove(path)
    except OSError:
        pass


# ---------------- text extraction ----------------
def extract_text(path: str, file_type: str) -> str:
    try:
        if file_type == "pdf":
            return _extract_pdf(path)
        if file_type == "doc":
            return _extract_docx(path)
        if file_type == "ppt":
            return _extract_pptx(path)
    except Exception:
        return ""
    return ""


def _extract_pdf(path: str) -> str:
    from pypdf import PdfReader

    reader = PdfReader(path)
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _extract_docx(path: str) -> str:
    from docx import Document

    doc = Document(path)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def _extract_pptx(path: str) -> str:
    from pptx import Presentation

    prs = Presentation(path)
    out: list[str] = []
    for i, slide in enumerate(prs.slides, start=1):
        parts = [
            shape.text
            for shape in slide.shapes
            if shape.has_text_frame and shape.text.strip()
        ]
        if parts:
            out.append(f"Slide {i}: " + " ".join(parts))
    return "\n".join(out)


# ---------------- chunking ----------------
def chunk_text(text: str, *, target_words: int = 120) -> list[str]:
    """Split text into ~target_words chunks on paragraph/sentence boundaries."""
    text = re.sub(r"[ \t]+", " ", text).strip()
    if not text:
        return []
    paragraphs = [p.strip() for p in re.split(r"\n{1,}", text) if p.strip()]
    chunks: list[str] = []
    buf: list[str] = []
    count = 0
    for para in paragraphs:
        words = para.split()
        if count + len(words) > target_words and buf:
            chunks.append(" ".join(buf))
            buf, count = [], 0
        buf.extend(words)
        count += len(words)
    if buf:
        chunks.append(" ".join(buf))
    return chunks
