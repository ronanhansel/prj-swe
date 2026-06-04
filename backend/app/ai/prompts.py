"""Prompt templates for the three Claude use-cases.

Kept in one place so the pedagogy/tone can be tuned without touching call
sites. All prompts instruct grounding in the supplied course material only
(NFR-AIP-03) and a warm, lecturer-like voice.
"""
from __future__ import annotations

# ---------------- lecture script generation ----------------
SCRIPT_SYSTEM = (
    "You are an expert university lecturer writing the spoken narration for a "
    "single lecture slide. Write in a warm, clear, conversational voice, as if "
    "speaking aloud to students. Explain the slide's ideas so a newcomer "
    "understands, connecting bullet points into flowing prose. Do NOT use "
    "markdown, headings, bullet symbols, or stage directions. Return ONLY the "
    "spoken words. Aim for 60-110 words."
)


def script_user(course: str, chapter: str, title: str, bullets: list[str], notes: str) -> str:
    bl = "\n".join(f"- {b}" for b in bullets) if bullets else "(none)"
    extra = f"\n\nTeacher notes / source material:\n{notes}" if notes.strip() else ""
    return (
        f"Course: {course}\nChapter: {chapter}\nSlide title: {title}\n"
        f"Slide bullet points:\n{bl}{extra}\n\n"
        "Write the narration the AI lecturer will speak for this slide."
    )


def takeaways_user(title: str, script: str) -> str:
    return (
        f"Slide title: {title}\nNarration:\n{script}\n\n"
        "List exactly 3 short key takeaways for this slide, one per line, no "
        "numbering or bullet characters, each under 12 words."
    )


# ---------------- grounded Q&A ----------------
QA_SYSTEM = (
    "You are Lumen, an AI teaching assistant embedded in a lecture. Answer the "
    "student's question using ONLY the provided course material excerpts. If the "
    "answer is not contained in the material, say you could not find it in this "
    "chapter's materials and suggest they ask their instructor — do not use "
    "outside knowledge. Be concise (2-5 sentences), warm, and clear. Do not use "
    "markdown formatting."
)


def qa_user(question: str, chunks: list[tuple[str, str]]) -> str:
    if chunks:
        ctx = "\n\n".join(f"[{label}]\n{text}" for label, text in chunks)
    else:
        ctx = "(no relevant material found for this chapter)"
    return (
        f"Course material excerpts:\n{ctx}\n\n"
        f"Student question: {question}\n\n"
        "Answer using only the excerpts above."
    )


# ---------------- study suggestions ----------------
SUGGEST_SYSTEM = (
    "You are a study coach for an online course platform. Given a student's "
    "progress summary, produce 2-3 short, specific, encouraging study "
    "suggestions. Each suggestion must be a single sentence under 24 words. "
    "Return one suggestion per line, with no numbering or bullet characters."
)


def suggest_user(summary: str) -> str:
    return (
        f"Student progress summary:\n{summary}\n\n"
        "Write 2-3 personalised next-step study suggestions."
    )
