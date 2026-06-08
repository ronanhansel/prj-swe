"""SQLAlchemy 2.0 ORM models.

Table names mirror the SRS data dictionary (USERS, COURSES, CHAPTERS,
MATERIALS, DOCUMENT_CHUNKS, QUIZZES, QUIZ_QUESTIONS, QUIZ_ATTEMPTS,
ENROLLMENTS, STUDENT_PROGRESS, AI_CHAT_LOGS) plus supporting tables for the
generation job queue and in-app notifications.

Status/role values are plain strings (not SQL enums) for SQLite portability;
the allowed values are documented next to each column and centralised below.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

# --- allowed string values (documented, not enforced by SQL) ---
ROLE_TEACHER = "teacher"
ROLE_STUDENT = "student"

COURSE_DRAFT = "draft"
COURSE_PUBLISHED = "published"

SCRIPT_PENDING = "pending"
SCRIPT_PROCESSING = "processing"
SCRIPT_APPROVED = "approved"

JOB_QUEUED = "queued"
JOB_PROCESSING = "processing"
JOB_DONE = "done"
JOB_FAILED = "failed"

# Job.type discriminators — dispatched by jobs.dispatch().
JOB_SCRIPT_GENERATION = "script_generation"
JOB_INGESTION = "ingestion"

# Material.embed_status lifecycle. CHUNK_EMBEDDED is the terminal success state
# (kept as the column default so the SQLite demo path, which still ingests
# inline-then-flips, is unaffected). PENDING/PROCESSING track async ingestion.
CHUNK_PENDING = "pending"
CHUNK_PROCESSING = "processing"
CHUNK_EMBEDDED = "embedded"
CHUNK_FAILED = "failed"

Q_MC = "mc"
Q_TEXT = "text"
Q_FILE = "file"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(16))  # teacher | student
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    # learning streak (students)
    streak_days: Mapped[int] = mapped_column(Integer, default=0)
    streak_last_date: Mapped[str | None] = mapped_column(String(10), nullable=True)  # YYYY-MM-DD

    courses: Mapped[list["Course"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )

    @property
    def initials(self) -> str:
        parts = [p for p in self.name.split() if p]
        if not parts:
            return "?"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()


class Course(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str] = mapped_column(String(200))
    join_code: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    status: Mapped[str] = mapped_column(String(16), default=COURSE_DRAFT)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    # avatar / voice configuration (applies to all chapters by default)
    avatar_name: Mapped[str] = mapped_column(String(60), default="Lumen")
    # Orpheus persona id (canopylabs/orpheus-v1-english), e.g. "troy".
    voice_persona: Mapped[str] = mapped_column(String(40), default="troy")

    owner: Mapped["User"] = relationship(back_populates="courses")
    chapters: Mapped[list["Chapter"]] = relationship(
        back_populates="course",
        cascade="all, delete-orphan",
        order_by="Chapter.order_index",
    )
    enrollments: Mapped[list["Enrollment"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )


class Chapter(Base):
    __tablename__ = "chapters"

    id: Mapped[int] = mapped_column(primary_key=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    title: Mapped[str] = mapped_column(String(200), default="")
    order_index: Mapped[int] = mapped_column(Integer, default=1)
    # lecture-level script state (browser TTS narrates approved slide scripts)
    script_status: Mapped[str] = mapped_column(String(16), default=SCRIPT_PENDING)

    course: Mapped["Course"] = relationship(back_populates="chapters")
    slides: Mapped[list["Slide"]] = relationship(
        back_populates="chapter",
        cascade="all, delete-orphan",
        order_by="Slide.order_index",
    )
    materials: Mapped[list["Material"]] = relationship(
        back_populates="chapter", cascade="all, delete-orphan"
    )
    quizzes: Mapped[list["Quiz"]] = relationship(
        back_populates="chapter", cascade="all, delete-orphan"
    )
    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="chapter", cascade="all, delete-orphan"
    )


class Slide(Base):
    __tablename__ = "slides"

    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    kicker: Mapped[str] = mapped_column(String(160), default="")
    title: Mapped[str] = mapped_column(String(200), default="")
    bullets: Mapped[list] = mapped_column(JSON, default=list)
    html: Mapped[str] = mapped_column(Text, default="")
    script: Mapped[str] = mapped_column(Text, default="")
    takeaways: Mapped[list] = mapped_column(JSON, default=list)

    chapter: Mapped["Chapter"] = relationship(back_populates="slides")


class Material(Base):
    __tablename__ = "materials"

    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    file_name: Mapped[str] = mapped_column(String(255))
    file_type: Mapped[str] = mapped_column(String(12))  # pdf | doc | ppt
    file_path: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    embed_status: Mapped[str] = mapped_column(String(16), default=CHUNK_EMBEDDED)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    chapter: Mapped["Chapter"] = relationship(back_populates="materials")


class DocumentChunk(Base):
    """Extracted text chunk used for light keyword RAG grounding."""

    __tablename__ = "document_chunks"

    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    material_id: Mapped[int | None] = mapped_column(
        ForeignKey("materials.id"), nullable=True
    )
    chunk_index: Mapped[int] = mapped_column(Integer, default=0)
    content: Mapped[str] = mapped_column(Text)
    source_label: Mapped[str] = mapped_column(String(160), default="")
    status: Mapped[str] = mapped_column(String(16), default=CHUNK_EMBEDDED)

    chapter: Mapped["Chapter"] = relationship(back_populates="chunks")


class Quiz(Base):
    __tablename__ = "quizzes"

    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    title: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    chapter: Mapped["Chapter"] = relationship(back_populates="quizzes")
    questions: Mapped[list["QuizQuestion"]] = relationship(
        back_populates="quiz",
        cascade="all, delete-orphan",
        order_by="QuizQuestion.order_index",
    )


class QuizQuestion(Base):
    __tablename__ = "quiz_questions"

    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id"))
    order_index: Mapped[int] = mapped_column(Integer, default=0)
    type: Mapped[str] = mapped_column(String(8), default=Q_MC)  # mc | text | file
    text: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(JSON, default=list)  # for mc
    correct_index: Mapped[int | None] = mapped_column(Integer, nullable=True)

    quiz: Mapped["Quiz"] = relationship(back_populates="questions")


class QuizAttempt(Base):
    __tablename__ = "quiz_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    quiz_id: Mapped[int] = mapped_column(ForeignKey("quizzes.id"))
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    score: Mapped[float] = mapped_column(Float, default=0.0)  # percentage 0-100
    answers_json: Mapped[dict] = mapped_column(JSON, default=dict)
    pending_review: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Enrollment(Base):
    __tablename__ = "enrollments"
    __table_args__ = (UniqueConstraint("student_id", "course_id", name="uq_enroll"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    enrolled_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_accessed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    last_chapter_id: Mapped[int | None] = mapped_column(Integer, nullable=True)

    course: Mapped["Course"] = relationship(back_populates="enrollments")


class StudentProgress(Base):
    __tablename__ = "student_progress"
    __table_args__ = (
        UniqueConstraint("student_id", "chapter_id", name="uq_progress"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    completion_percentage: Mapped[float] = mapped_column(Float, default=0.0)
    time_spent_seconds: Mapped[int] = mapped_column(Integer, default=0)
    last_slide_index: Mapped[int] = mapped_column(Integer, default=0)
    slides_visited: Mapped[list] = mapped_column(JSON, default=list)
    # per-slide replay counts, keyed by slide index (string) -> count, for heatmap
    slide_replays: Mapped[dict] = mapped_column(JSON, default=dict)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )


class AIChatLog(Base):
    __tablename__ = "ai_chat_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    slide_index: Mapped[int] = mapped_column(Integer, default=0)
    question: Mapped[str] = mapped_column(Text)
    response: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    message: Mapped[str] = mapped_column(String(300))
    link_route: Mapped[str | None] = mapped_column(String(200), nullable=True)
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Job(Base):
    """Async generation job (script/lecture). Polled by the teacher UI."""

    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    chapter_id: Mapped[int] = mapped_column(ForeignKey("chapters.id"))
    type: Mapped[str] = mapped_column(String(40), default="script_generation")
    status: Mapped[str] = mapped_column(String(16), default=JOB_QUEUED)
    progress: Mapped[int] = mapped_column(Integer, default=0)
    stage_label: Mapped[str] = mapped_column(String(80), default="Queued")
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )
