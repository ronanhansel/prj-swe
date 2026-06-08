"""Seed demo data for presentation.

Creates a teacher, a student, and a published "Introduction to Software
Engineering" course with one fully-authored chapter (slides + approved
scripts + a quiz + grounded chunks) plus a few extra chapters and some
analytics signal. Idempotent: clears and rebuilds on each run.

Run with:  uv run python -m app.seed
"""
from __future__ import annotations

from app.db import Base, SessionLocal, engine, init_db
from app.models import (
    COURSE_PUBLISHED,
    Q_MC,
    Q_TEXT,
    SCRIPT_APPROVED,
    SCRIPT_PENDING,
    AIChatLog,
    Chapter,
    Course,
    DocumentChunk,
    Enrollment,
    Notification,
    Quiz,
    QuizAttempt,
    QuizQuestion,
    Slide,
    Slide as SlideModel,
    StudentProgress,
    User,
)
from app.security import hash_password

CH1_SLIDES = [
    {
        "kicker": "Chapter 1 · Foundations",
        "title": "What is Software Engineering?",
        "bullets": [
            "The application of engineering principles to software",
            "Concerned with cost, time and quality at scale",
            "More than coding — it is process, people and product",
        ],
        "script": "Welcome to the course. Software engineering is the disciplined application of engineering principles to the design, development and maintenance of software. Unlike casual programming, it is concerned with building systems that are reliable, affordable and maintainable at scale, where teams, deadlines and quality all matter.",
        "takeaways": [
            "SE applies engineering rigour to software",
            "It balances cost, time and quality",
            "It spans the whole product, not just code",
        ],
    },
    {
        "kicker": "Chapter 1 · Foundations",
        "title": "Why software is different",
        "bullets": [
            "Software is intangible and endlessly malleable",
            "It does not wear out — it degrades through change",
            "Complexity grows non-linearly with size",
        ],
        "script": "Software is unlike physical products. It has no mass, it can be copied perfectly, and it can be changed at any time. But that flexibility is a trap: every change risks introducing defects, and as a system grows, the number of interactions between its parts grows far faster than the system itself.",
        "takeaways": [
            "Software is intangible and malleable",
            "Change, not wear, is what degrades it",
            "Interactions explode as systems grow",
        ],
    },
    {
        "kicker": "Chapter 1 · Foundations",
        "title": "The software crisis",
        "bullets": [
            "The 1968 NATO conference coined the term",
            "Projects ran over budget and behind schedule",
            "It sparked the search for engineering discipline",
        ],
        "script": "In 1968, a NATO conference gave a name to a problem the whole industry felt: the software crisis. Large projects were chronically late, over budget, and unreliable. This crisis is the reason the field of software engineering exists at all — it was a call to bring engineering discipline to a craft that had none.",
        "takeaways": [
            "1968 NATO conference named the crisis",
            "Projects were late, costly, unreliable",
            "The crisis motivated SE as a discipline",
        ],
    },
    {
        "kicker": "Chapter 1 · Foundations",
        "title": "The software lifecycle",
        "bullets": [
            "Requirements → Design → Implementation",
            "Verification → Deployment → Maintenance",
            "Each phase feeds and constrains the next",
        ],
        "script": "Every system moves through a lifecycle: we gather requirements, design a solution, implement it, verify that it works, deploy it, and then maintain it for years. Maintenance is usually the longest and most expensive phase, which is why decisions made early, in requirements and design, matter so much.",
        "takeaways": [
            "The lifecycle runs from requirements to maintenance",
            "Maintenance is the longest, costliest phase",
            "Early decisions dominate total cost",
        ],
    },
    {
        "kicker": "Chapter 1 · Foundations",
        "title": "Process models at a glance",
        "bullets": [
            "Waterfall: sequential and plan-driven",
            "Agile: iterative and adaptive",
            "The model should fit the problem",
        ],
        "script": "Finally, a process model is the shape we give to the lifecycle. Waterfall runs the phases in strict sequence and works when requirements are stable. Agile runs them in short, repeating iterations and works when requirements evolve. Neither is universally better — the skill is choosing the model that fits your problem.",
        "takeaways": [
            "Waterfall is sequential and plan-driven",
            "Agile is iterative and adaptive",
            "Match the model to the problem",
        ],
    },
]

CH1_QUIZ = {
    "title": "Chapter 1 — Foundations Quiz",
    "questions": [
        {"type": Q_MC, "text": "Which statement best describes software engineering?",
         "options": ["Writing code as quickly as possible", "The disciplined application of engineering principles to software", "A synonym for computer programming", "The study of computer hardware"], "correct_index": 1},
        {"type": Q_MC, "text": "Which event is credited with coining the term 'software crisis'?",
         "options": ["The 1968 NATO conference", "The release of UNIX", "The founding of the ACM", "The first Agile Manifesto"], "correct_index": 0},
        {"type": Q_MC, "text": "Why is software said to not wear out like hardware?",
         "options": ["It is made of more durable materials", "It degrades through change, not physical use", "It is never used long enough", "It repairs itself automatically"], "correct_index": 1},
        {"type": Q_MC, "text": "Which process model is iterative and adaptive?",
         "options": ["Waterfall", "The V-model", "Agile", "Big-design-up-front"], "correct_index": 2},
        {"type": Q_TEXT, "text": "In one sentence, explain why complexity grows non-linearly with system size."},
    ],
}

EXTRA_CHAPTERS = [
    ("Requirements Engineering", SCRIPT_APPROVED),
    ("Software Design & Architecture", SCRIPT_APPROVED),
    ("Testing & Verification", SCRIPT_PENDING),
]


def reset() -> None:
    Base.metadata.drop_all(bind=engine)
    init_db()


def run() -> None:
    reset()
    db = SessionLocal()
    try:
        teacher = User(
            name="Dr. Linh Pham", email="linh.pham@hust.edu.vn",
            password_hash=hash_password("Teach123"), role="teacher",
        )
        student = User(
            name="An Nguyen", email="an.nguyen@sis.hust.edu.vn",
            password_hash=hash_password("Learn123"), role="student",
            streak_days=7, streak_last_date=None,
        )
        db.add_all([teacher, student])
        db.flush()

        course = Course(
            owner_id=teacher.id,
            name="Introduction to Software Engineering",
            join_code="SE204X",
            status=COURSE_PUBLISHED,
            avatar_name="Lumen", voice_persona="troy",
        )
        db.add(course)
        db.flush()

        # chapter 1 — fully authored
        ch1 = Chapter(course_id=course.id, title="What is Software Engineering?",
                      order_index=1, script_status=SCRIPT_APPROVED)
        db.add(ch1)
        db.flush()
        for i, s in enumerate(CH1_SLIDES):
            db.add(SlideModel(
                chapter_id=ch1.id, order_index=i, kicker=s["kicker"], title=s["title"],
                bullets=s["bullets"], script=s["script"], takeaways=s["takeaways"],
            ))
        # grounding chunks for RAG (from the slide scripts)
        for i, s in enumerate(CH1_SLIDES):
            db.add(DocumentChunk(
                chapter_id=ch1.id, chunk_index=i, content=s["script"],
                source_label=f"Ch.1 · Slide {i + 1}", status="embedded",
            ))
        # quiz
        quiz = Quiz(chapter_id=ch1.id, title=CH1_QUIZ["title"])
        db.add(quiz)
        db.flush()
        for i, q in enumerate(CH1_QUIZ["questions"]):
            db.add(QuizQuestion(
                quiz_id=quiz.id, order_index=i, type=q["type"], text=q["text"],
                options=q.get("options", []), correct_index=q.get("correct_index"),
            ))

        # extra chapters
        for idx, (title, status) in enumerate(EXTRA_CHAPTERS, start=2):
            ch = Chapter(course_id=course.id, title=title, order_index=idx, script_status=status)
            db.add(ch)
            db.flush()
            if status == SCRIPT_APPROVED:
                for i, s in enumerate(CH1_SLIDES[:3]):
                    db.add(SlideModel(
                        chapter_id=ch.id, order_index=i, kicker=f"Chapter {idx}",
                        title=s["title"], bullets=s["bullets"], script=s["script"],
                        takeaways=s["takeaways"],
                    ))
                    db.add(DocumentChunk(
                        chapter_id=ch.id, chunk_index=i, content=s["script"],
                        source_label=f"Ch.{idx} · Slide {i + 1}", status="embedded",
                    ))

        # enroll the demo student + some progress/analytics signal
        db.add(Enrollment(student_id=student.id, course_id=course.id, last_chapter_id=ch1.id))
        db.add(StudentProgress(
            student_id=student.id, chapter_id=ch1.id, completion_percentage=100.0,
            time_spent_seconds=1080, last_slide_index=4, slides_visited=[0, 1, 2, 3, 4],
            slide_replays={"2": 3, "3": 1},
        ))
        db.add(QuizAttempt(quiz_id=quiz.id, student_id=student.id, score=80.0,
                           answers_json={}, pending_review=1))
        db.add(AIChatLog(
            session_id="seed", student_id=student.id, chapter_id=ch1.id, slide_index=2,
            question="What was the software crisis?",
            response="The software crisis was named at the 1968 NATO conference.",
        ))

        # a couple of seeded notifications so the bell has content on first run
        db.add(Notification(
            user_id=teacher.id,
            message="Lecture for “What is Software Engineering?” is ready.",
            link_route=f"/teacher/course/{course.id}/chapter/{ch1.id}",
            read=False,
        ))
        db.add(Notification(
            user_id=teacher.id,
            message="An Nguyen scored 80% on the Chapter 1 quiz.",
            link_route=f"/teacher/analytics?course={course.id}",
            read=True,
        ))
        db.commit()
        print("Seed complete.")
        print("  Teacher:  linh.pham@hust.edu.vn / Teach123")
        print("  Student:  an.nguyen@sis.hust.edu.vn / Learn123")
        print("  Join code: SE204X")
    finally:
        db.close()


if __name__ == "__main__":
    run()
