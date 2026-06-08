"""FastAPI application entry point.

Mounts every /api/v1 router, configures CORS for the Next.js dev origin,
normalises error responses to a machine-readable {code, message} shape (so the
frontend never sees stack traces, NFR-USA-04), and creates tables on startup.
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from sqlalchemy import text

from app.ai import llm_client
from app.config import settings
from app.db import engine, init_db
from app.routers import (
    analytics,
    auth,
    chapters,
    chat,
    courses,
    dashboard,
    enroll,
    learning,
    materials,
    notifications,
    quiz,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    with engine.connect() as conn:
        try:
            conn.execute(text("ALTER TABLE slides ADD COLUMN html TEXT DEFAULT ''"))
            conn.commit()
        except Exception:
            pass  # column already exists
    # Startup reconciliation: re-enqueue any job stranded QUEUED/PROCESSING by a
    # prior crash so nothing is lost across restarts (at-least-once, NFR-AVL-02).
    # Under the in-process broker this re-dispatches on background threads; under
    # Redis it re-pushes for the separate worker(s) to pick up.
    from app import jobs

    jobs.recover_pending()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="AI Lecturer Platform API — HUST Software Engineering project.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- error normalisation ----------------
@app.exception_handler(StarletteHTTPException)
async def http_exc_handler(request: Request, exc: StarletteHTTPException):
    detail = exc.detail
    if isinstance(detail, dict):
        body = {"error": detail}
    else:
        body = {"error": {"code": "error", "message": str(detail)}}
    return JSONResponse(status_code=exc.status_code, content=body)


@app.exception_handler(RequestValidationError)
async def validation_exc_handler(request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    msg = first.get("msg", "Invalid input.")
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "validation_error", "message": msg}},
    )


# ---------------- health ----------------
@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "service": settings.app_name}


@app.get("/health/llm", tags=["meta"])
def health_llm() -> dict:
    return {"llm_reachable": llm_client.health(), "model": settings.anthropic_model}


@app.get(f"{settings.api_prefix}/config", tags=["meta"])
def config() -> dict:
    """Public runtime config the frontend reads to pick TTS/AI behavior."""
    return {
        "ai_provider": settings.ai_provider,
        "tts_provider": settings.tts_provider,
        "tts_voice": settings.groq_tts_voice,
        "tts_voices": settings.tts_voices,
    }


# ---------------- routers ----------------
_routers = [
    auth.router,
    courses.router,
    chapters.router,
    materials.router,
    enroll.router,
    learning.router,
    quiz.router,
    chat.router,
    dashboard.router,
    analytics.router,
    notifications.router,
]
for r in _routers:
    app.include_router(r, prefix=settings.api_prefix)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.port, reload=True)
