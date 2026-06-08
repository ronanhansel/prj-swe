"""Local file storage adapter + document text extraction and chunking.

Storage is abstracted behind ``StorageBackend`` so the API server and a separate
worker process can share files. The demo default (``LocalStorage``) writes under
``settings.upload_dir``; ``S3Storage`` (optional, needs boto3) lets multiple
processes on different hosts read the same objects. Both are selected by
``settings.storage_backend`` — see ``get_storage()``. This is the single seam to
swap for S3/R2 object storage (IR-SW-07, NFR-MNT-03). Text extraction supports
the SRS-mandated formats: PDF, DOC/DOCX, PPT/PPTX.
"""
from __future__ import annotations

import io
import os
import re
import uuid
from functools import lru_cache
from typing import Protocol, runtime_checkable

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


# ---------------- storage backend abstraction ----------------
@runtime_checkable
class StorageBackend(Protocol):
    """Object-store seam. A ``key`` is an opaque path-like string.

    Implementations must round-trip bytes (write→read) and tolerate deleting a
    missing key without raising, so job handlers stay idempotent.
    """

    def write(self, key: str, data: bytes) -> str: ...
    def read(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
    def exists(self, key: str) -> bool: ...


class LocalStorage:
    """Filesystem backend rooted at ``settings.upload_dir`` (demo default)."""

    def __init__(self, root: str) -> None:
        self.root = root

    def _abs(self, key: str) -> str:
        # keys are relative; join under root and guard against escaping it
        path = os.path.normpath(os.path.join(self.root, key))
        if not path.startswith(os.path.normpath(self.root)):
            raise ValueError("storage key escapes root")
        return path

    def write(self, key: str, data: bytes) -> str:
        path = self._abs(key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return key

    def read(self, key: str) -> bytes:
        with open(self._abs(key), "rb") as f:
            return f.read()

    def delete(self, key: str) -> None:
        try:
            os.remove(self._abs(key))
        except OSError:
            pass

    def exists(self, key: str) -> bool:
        return os.path.exists(self._abs(key))


class S3Storage:
    """Object-store backend (S3/MinIO/R2). Imported lazily so boto3 stays
    optional for the demo. Keys map directly to object keys in the bucket."""

    def __init__(self) -> None:
        import boto3  # optional dependency; only needed when storage_backend=s3

        self._bucket = settings.s3_bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url or None,
            region_name=settings.s3_region,
            aws_access_key_id=settings.aws_access_key_id or None,
            aws_secret_access_key=settings.aws_secret_access_key or None,
        )

    def write(self, key: str, data: bytes) -> str:
        self._client.put_object(Bucket=self._bucket, Key=key, Body=data)
        return key

    def read(self, key: str) -> bytes:
        obj = self._client.get_object(Bucket=self._bucket, Key=key)
        return obj["Body"].read()

    def delete(self, key: str) -> None:
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except Exception:  # noqa: BLE001 - delete is best-effort/idempotent
            pass

    def exists(self, key: str) -> bool:
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
            return True
        except Exception:  # noqa: BLE001
            return False


@lru_cache
def get_storage() -> StorageBackend:
    """Active backend, chosen by settings.storage_backend (cached singleton)."""
    if settings.storage_backend == "s3":
        return S3Storage()
    return LocalStorage(settings.upload_dir)


# ---------------- upload helpers (key-based, backend-routed) ----------------
def upload_key(chapter_id: int, filename: str) -> str:
    """Deterministic, collision-resistant object key for an uploaded file."""
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", filename)
    unique = f"{uuid.uuid4().hex[:8]}_{safe}"
    return f"chapter_{chapter_id}/{unique}"


def save_upload(chapter_id: int, filename: str, data: bytes) -> str:
    """Persist bytes via the active backend and return the storage key.

    The returned key is stored as ``Material.file_path`` — under LocalStorage it
    is a path relative to upload_dir; under S3Storage it is the object key. Both
    are read back through ``get_storage().read()`` so a worker on another host
    can fetch the same bytes.
    """
    key = upload_key(chapter_id, filename)
    return get_storage().write(key, data)


def delete_file(key: str) -> None:
    get_storage().delete(key)


# ---------------- text extraction ----------------
def extract_text(key: str, file_type: str) -> str:
    """Extract text from a stored document, read via the active backend.

    pypdf / python-docx / python-pptx all accept a file-like object, so we feed
    them an in-memory buffer of the object's bytes rather than a local path —
    this is what lets extraction run in a worker process that never touched the
    original upload.
    """
    try:
        raw = get_storage().read(key)
    except (OSError, FileNotFoundError):
        return ""
    buf = io.BytesIO(raw)
    try:
        if file_type == "pdf":
            return _extract_pdf(buf)
        if file_type == "doc":
            return _extract_docx(buf)
        if file_type == "ppt":
            return _extract_pptx(buf)
    except Exception:  # noqa: BLE001 - extraction failure is non-fatal, returns ""
        return ""
    return ""


def _extract_pdf(buf: io.BytesIO) -> str:
    from pypdf import PdfReader

    reader = PdfReader(buf)
    return "\n".join((page.extract_text() or "") for page in reader.pages)


def _extract_docx(buf: io.BytesIO) -> str:
    from docx import Document

    doc = Document(buf)
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())


def _extract_pptx(buf: io.BytesIO) -> str:
    from pptx import Presentation

    prs = Presentation(buf)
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
