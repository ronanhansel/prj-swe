"""Light keyword RAG retriever over stored document chunks.

No vector database: chunks are scored with a small TF-IDF-style overlap metric
against the question, scoped to the chapter. This keeps answers grounded in the
chapter's own material (NFR-AIP-03) with zero extra infrastructure. The
``Retriever`` seam can be swapped for pgvector/Qdrant in Phase 2 (NFR-MNT-03).
"""
from __future__ import annotations

import math
import re
from collections import Counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CHUNK_EMBEDDED, DocumentChunk

_WORD = re.compile(r"[a-z0-9]+")
_STOP = {
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "to", "of",
    "and", "or", "in", "on", "for", "with", "as", "by", "at", "it", "this",
    "that", "these", "those", "what", "why", "how", "when", "which", "who",
    "do", "does", "did", "can", "could", "i", "you", "we", "they", "about",
}


def _tokens(text: str) -> list[str]:
    return [t for t in _WORD.findall(text.lower()) if t not in _STOP and len(t) > 1]


def retrieve(
    db: Session, chapter_id: int, question: str, *, k: int = 4
) -> list[tuple[str, str]]:
    """Return up to k (source_label, content) chunks most relevant to question."""
    rows = list(
        db.scalars(
            select(DocumentChunk).where(
                DocumentChunk.chapter_id == chapter_id,
                DocumentChunk.status == CHUNK_EMBEDDED,
            )
        )
    )
    if not rows:
        return []

    q_tokens = _tokens(question)
    if not q_tokens:
        # no usable query terms — return the first few chunks as context
        return [(c.source_label or "Material", c.content) for c in rows[:k]]

    q_set = set(q_tokens)

    # document frequency for idf weighting
    doc_tokens = [_tokens(c.content) for c in rows]
    df: Counter[str] = Counter()
    for toks in doc_tokens:
        for t in set(toks):
            df[t] += 1
    n_docs = len(rows)

    scored: list[tuple[float, DocumentChunk]] = []
    for chunk, toks in zip(rows, doc_tokens):
        if not toks:
            continue
        tf = Counter(toks)
        length = len(toks)
        score = 0.0
        for term in q_set:
            if term in tf:
                idf = math.log((n_docs + 1) / (df[term] + 1)) + 1.0
                score += (tf[term] / length) * idf
        if score > 0:
            scored.append((score, chunk))

    scored.sort(key=lambda x: x[0], reverse=True)
    top = scored[:k] if scored else [(0.0, c) for c in rows[:k]]
    return [(c.source_label or "Material", c.content) for _, c in top]
