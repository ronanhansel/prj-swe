"""Light RAG retriever unit tests — relevance ranking grounded in chapter chunks."""
from __future__ import annotations

from app.ai.retriever import retrieve
from app.models import Chapter, Course, DocumentChunk, User
from app.security import hash_password


def _seed_chunks(db):
    teacher = User(name="T", email="rag@test.edu", password_hash=hash_password("Passw0rd"), role="teacher")
    db.add(teacher)
    db.flush()
    course = Course(owner_id=teacher.id, name="C", join_code="RAGRAG")
    db.add(course)
    db.flush()
    chapter = Chapter(course_id=course.id, title="Ch", order_index=1)
    db.add(chapter)
    db.flush()
    contents = [
        ("Ch · Slide 1", "The software crisis was named at the 1968 NATO conference when projects ran late and over budget."),
        ("Ch · Slide 2", "Agile is an iterative and adaptive process model with short repeating cycles."),
        ("Ch · Slide 3", "Maintenance is the longest and most expensive phase of the software lifecycle."),
    ]
    for i, (label, text) in enumerate(contents):
        db.add(DocumentChunk(chapter_id=chapter.id, chunk_index=i, content=text, source_label=label, status="embedded"))
    db.commit()
    return chapter.id


def test_retrieve_ranks_relevant_chunk_first(db_session):
    chapter_id = _seed_chunks(db_session)
    results = retrieve(db_session, chapter_id, "Tell me about agile process models", k=2)
    assert results
    # the agile chunk should rank first
    assert "Agile" in results[0][1]


def test_retrieve_empty_chapter_returns_nothing(db_session):
    teacher = User(name="T2", email="rag2@test.edu", password_hash=hash_password("Passw0rd"), role="teacher")
    db_session.add(teacher)
    db_session.flush()
    course = Course(owner_id=teacher.id, name="C2", join_code="RAG222")
    db_session.add(course)
    db_session.flush()
    chapter = Chapter(course_id=course.id, title="Empty", order_index=1)
    db_session.add(chapter)
    db_session.commit()
    assert retrieve(db_session, chapter.id, "anything", k=4) == []


def test_retrieve_crisis_question(db_session):
    chapter_id = _seed_chunks(db_session)
    results = retrieve(db_session, chapter_id, "When was the software crisis named?", k=1)
    assert results
    assert "crisis" in results[0][1].lower()
