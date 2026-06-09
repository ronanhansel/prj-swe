"""AI Q&A chat: grounded RAG over chapter chunks, streamed via SSE (FR-73..FR-78)."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai import llm_client, prompts, retriever
from app.config import settings
from app.db import SessionLocal, get_db
from app.deps import require_student
from app.models import (
    COURSE_PUBLISHED,
    AIChatLog,
    Chapter,
    Course,
    Enrollment,
    Slide,
    User,
)
from app.schemas import ChatAskIn

router = APIRouter(prefix="/chat", tags=["chat"])


def _check_access_and_limit(db: Session, student: User, chapter_id: int) -> Chapter:
    chapter = db.get(Chapter, chapter_id)
    if not chapter:
        raise HTTPException(404, detail={"code": "not_found", "message": "Chapter not found."})
    course = db.get(Course, chapter.course_id)
    if not course or course.status != COURSE_PUBLISHED:
        raise HTTPException(404, detail={"code": "not_found", "message": "Course not found."})
    enrolled = db.scalar(
        select(Enrollment).where(
            Enrollment.student_id == student.id,
            Enrollment.course_id == course.id,
        )
    )
    if not enrolled:
        raise HTTPException(403, detail={"code": "not_enrolled", "message": "You are not enrolled in this course."})

    # daily per-user rate limit (NFR-AIP-05)
    start_of_day = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    used_today = (
        db.scalar(
            select(func.count(AIChatLog.id)).where(
                AIChatLog.student_id == student.id,
                AIChatLog.created_at >= start_of_day,
            )
        )
        or 0
    )
    if used_today >= settings.daily_qa_limit:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "rate_limited", "message": "You have reached your daily question limit. It resets tomorrow."},
        )
    return chapter


@router.post("/ask")
def ask(
    body: ChatAskIn,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    """Stream a grounded answer as Server-Sent Events.

    Retrieval + access checks happen synchronously up front; the answer is then
    streamed token-by-token. The full answer is logged to AI_CHAT_LOGS when the
    stream completes.
    """
    chapter = _check_access_and_limit(db, student, body.chapter_id)
    chunks = retriever.retrieve(db, chapter.id, body.question, k=4)
    sources = [label for label, _ in chunks]

    # the slide the student is viewing — the immediate context for "this"/"here"
    slide = db.scalar(
        select(Slide).where(
            Slide.chapter_id == chapter.id,
            Slide.order_index == body.slide_index,
        )
    )
    slide_ctx = (
        prompts.slide_context(
            slide.title, slide.bullets, slide.script, slide.order_index
        )
        if slide
        else ""
    )

    system = prompts.QA_SYSTEM
    user_msg = prompts.qa_user(body.question, chunks, slide_ctx)

    # capture ids before leaving the request-scoped session
    student_id = student.id
    chapter_id = chapter.id

    def event_stream():
        # send sources first so the UI can render the citation chip
        yield f"event: sources\ndata: {json.dumps(sources[:3])}\n\n"
        collected: list[str] = []
        try:
            for delta in llm_client.stream(
                system, [{"role": "user", "content": user_msg}], max_tokens=600
            ):
                collected.append(delta)
                yield f"event: delta\ndata: {json.dumps(delta)}\n\n"
        except llm_client.LLMUnavailable:
            yield (
                'event: error\ndata: '
                + json.dumps("AI Q&A is temporarily unavailable. Please try again later.")
                + "\n\n"
            )
            return

        answer = "".join(collected).strip()
        # log to AI_CHAT_LOGS with its own session (request session is closing)
        if answer:
            log_db = SessionLocal()
            try:
                log_db.add(
                    AIChatLog(
                        session_id=body.session_id,
                        student_id=student_id,
                        chapter_id=chapter_id,
                        slide_index=body.slide_index,
                        question=body.question,
                        response=answer,
                    )
                )
                log_db.commit()
            finally:
                log_db.close()
        yield "event: done\ndata: \"\"\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream")
