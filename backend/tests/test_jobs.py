"""Async job pipeline: storage seam, ingestion handler, idempotency, recovery.

These cover the worker-ready seams added on top of the durable ``jobs`` table:
the upload path no longer extracts inline (it enqueues an ``ingestion`` job), the
handlers are idempotent under duplicate/retried dispatch, and ``recover_pending``
re-runs jobs stranded by a crash — the at-least-once guarantee (NFR-AVL-02).
"""
from __future__ import annotations

import io

import pytest
from sqlalchemy import func, select

from app import jobs, storage
from app.models import (
    CHUNK_EMBEDDED,
    CHUNK_PENDING,
    JOB_DONE,
    JOB_INGESTION,
    JOB_PROCESSING,
    JOB_QUEUED,
    DocumentChunk,
    Job,
    Material,
    Slide,
)
from tests.conftest import auth_header


# ---------------- helpers ----------------
def _docx_bytes(text: str) -> bytes:
    """A minimal real .docx so extract_text exercises the actual parser path."""
    from docx import Document

    doc = Document()
    for line in text.split("\n"):
        doc.add_paragraph(line)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


@pytest.fixture()
def tmp_storage(tmp_path, monkeypatch):
    """Point LocalStorage at a temp dir so uploads don't litter ./uploads."""
    from app.config import settings

    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    storage.get_storage.cache_clear()
    yield
    storage.get_storage.cache_clear()


def _make_chapter(client, hdr) -> int:
    r = client.post("/api/v1/courses", headers=hdr, json={"name": "SE 101", "chapters": 1})
    assert r.status_code == 201
    return r.json()["chapters"][0]["id"]


def _upload(client, hdr, chapter_id, name="notes.docx", data=None):
    data = data if data is not None else _docx_bytes("Software engineering is the study of building software.")
    return client.post(
        f"/api/v1/chapters/{chapter_id}/materials",
        headers=hdr,
        files={"file": (name, data, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )


# ---------------- storage seam ----------------
def test_local_storage_roundtrip_and_docx_extraction(tmp_storage):
    key = storage.save_upload(1, "notes.docx", _docx_bytes("Hello world.\nSecond line."))
    backend = storage.get_storage()
    assert backend.exists(key)
    # extract_text reads via the backend (BytesIO), so a worker on another host
    # could parse the same object without touching the original local file.
    text = storage.extract_text(key, "doc")
    assert "Hello world." in text
    backend.delete(key)
    assert not backend.exists(key)


def test_local_storage_key_cannot_escape_root(tmp_storage):
    with pytest.raises(ValueError):
        storage.get_storage().write("../escape.txt", b"x")


# ---------------- ingestion job ----------------
def test_upload_enqueues_ingestion_and_indexes_chunks(client, db_session, sync_broker, tmp_storage):
    hdr = auth_header(client, role="teacher", email="ingest@test.edu")
    chapter_id = _make_chapter(client, hdr)

    resp = _upload(client, hdr, chapter_id)
    assert resp.status_code == 201

    # sync broker dispatched the ingestion job inline → material is embedded and
    # chunks exist, all produced off the request handler's own code path.
    material = db_session.scalar(select(Material).where(Material.chapter_id == chapter_id))
    assert material.embed_status == CHUNK_EMBEDDED
    n_chunks = db_session.scalar(
        select(func.count(DocumentChunk.id)).where(DocumentChunk.material_id == material.id)
    )
    assert n_chunks >= 1

    job = db_session.scalar(select(Job).where(Job.type == JOB_INGESTION))
    assert job is not None and job.status == JOB_DONE


def test_ingestion_is_idempotent_under_redispatch(client, db_session, sync_broker, tmp_storage):
    hdr = auth_header(client, role="teacher", email="idem@test.edu")
    chapter_id = _make_chapter(client, hdr)
    _upload(client, hdr, chapter_id)

    material = db_session.scalar(select(Material).where(Material.chapter_id == chapter_id))
    job = db_session.scalar(select(Job).where(Job.type == JOB_INGESTION))

    def chunk_count() -> int:
        return db_session.scalar(
            select(func.count(DocumentChunk.id)).where(DocumentChunk.material_id == material.id)
        )

    first = chunk_count()
    assert first >= 1

    # force a genuine re-run (not the DONE short-circuit): reset job + material,
    # then dispatch again. The handler must delete prior chunks before reindexing
    # so the count converges rather than doubling.
    job.status = JOB_QUEUED
    material.embed_status = CHUNK_PENDING
    db_session.commit()
    jobs.dispatch(job.id)
    db_session.expire_all()
    assert chunk_count() == first


def test_done_job_skips_on_duplicate_delivery(client, db_session, sync_broker, tmp_storage):
    hdr = auth_header(client, role="teacher", email="dup@test.edu")
    chapter_id = _make_chapter(client, hdr)
    _upload(client, hdr, chapter_id)
    job = db_session.scalar(select(Job).where(Job.type == JOB_INGESTION))
    assert job.status == JOB_DONE
    attempts_before = job.attempts
    # duplicate at-least-once delivery → dispatch returns early, no extra attempt
    jobs.dispatch(job.id)
    db_session.refresh(job)
    assert job.attempts == attempts_before


# ---------------- crash recovery ----------------
def test_recover_pending_reruns_stranded_job(client, db_session, sync_broker, tmp_storage):
    hdr = auth_header(client, role="teacher", email="recover@test.edu")
    chapter_id = _make_chapter(client, hdr)

    # simulate a worker that died mid-flight: an ingestion job left PROCESSING,
    # with no pending materials so the re-run completes deterministically.
    job = Job(chapter_id=chapter_id, type=JOB_INGESTION, status=JOB_PROCESSING)
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    jobs.recover_pending()  # uses patched SessionLocal + synchronous broker

    db_session.expire_all()
    reran = db_session.get(Job, job.id)
    assert reran.status == JOB_DONE


# ---------------- script generation: slide title is populated ----------------
def _offline_ai(monkeypatch):
    """Force the canned offline deck so generation runs without a live model."""
    from app.config import settings

    monkeypatch.setattr(settings, "ai_provider", "offline")
    monkeypatch.setattr(settings, "tts_provider", "browser")  # skip TTS warm-up


def test_generation_populates_slide_titles_from_structured_deck(
    client, db_session, sync_broker, tmp_storage, monkeypatch
):
    """The bug: generated slides came back with a blank title because the handler
    stored only html+script. Every generated slide must now have a title."""
    _offline_ai(monkeypatch)
    hdr = auth_header(client, role="teacher", email="title@test.edu")
    chapter_id = _make_chapter(client, hdr)

    resp = client.post(f"/api/v1/chapters/{chapter_id}/generate", headers=hdr)
    assert resp.status_code == 202

    slides = db_session.scalars(
        select(Slide).where(Slide.chapter_id == chapter_id).order_by(Slide.order_index)
    ).all()
    assert slides, "generation produced no slides"
    assert all(s.title.strip() for s in slides), "a generated slide has a blank title"
    # the canned offline deck carries kicker + script too
    assert all(s.script.strip() for s in slides)
    assert any(s.kicker.strip() for s in slides)


def test_title_falls_back_to_html_heading_when_field_missing(
    client, db_session, sync_broker, tmp_storage, monkeypatch
):
    """If the model returns html but omits the title field, the title is derived
    from the slide's heading rather than left blank."""
    import json as _json

    from app.ai import llm_client

    deck = _json.dumps([
        {"html": '<div class="sl-slide sl-bullets"><h2 class="sl-title">Derived Title</h2></div>',
         "script": "Some narration."},
    ])
    monkeypatch.setattr(llm_client, "complete", lambda *a, **k: deck)
    from app.config import settings
    monkeypatch.setattr(settings, "tts_provider", "browser")

    hdr = auth_header(client, role="teacher", email="fallback@test.edu")
    chapter_id = _make_chapter(client, hdr)

    resp = client.post(f"/api/v1/chapters/{chapter_id}/generate", headers=hdr)
    assert resp.status_code == 202

    slide = db_session.scalar(select(Slide).where(Slide.chapter_id == chapter_id))
    assert slide.title == "Derived Title"
