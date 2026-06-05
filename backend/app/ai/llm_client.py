"""Claude client for the local Sonnet 4.6 proxy (Anthropic Messages API).

Verified endpoint shape (probed):
    POST {base}/v1/messages
    headers: authorization: Bearer <token>, anthropic-version: 2023-06-01
    body:    {model, max_tokens, system?, messages:[{role, content}]}
    response.content is a LIST that may contain a `thinking` block BEFORE the
    `text` block, so we must select the block whose type == "text" rather than
    assuming content[0].

All Claude access is server-side; the auth token is never sent to the browser
(IR-SW-09). LangChain is intentionally not used for the demo — this thin
adapter is the single seam to swap for a richer provider later (NFR-MNT-03).
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import re
from collections.abc import Iterator
from pathlib import Path

import httpx

from app.ai import prompts
from app.config import settings


class LLMUnavailable(RuntimeError):
    """Raised when Claude cannot be reached or fails after retries."""


def _headers() -> dict[str, str]:
    return {
        "content-type": "application/json",
        "authorization": f"Bearer {settings.anthropic_auth_token}",
        "anthropic-version": settings.anthropic_version,
    }


def _extract_text(data: dict) -> str:
    """Pull assistant text from either Anthropic or OpenAI response shapes.

    The local proxy returns Anthropic `content[]` (with a leading `thinking`
    block) when streaming, but OpenAI `choices[].message.content` when
    `stream=false`. Handle both so blocking completions never come back empty.
    """
    content = data.get("content")
    if isinstance(content, list):
        text = "".join(b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text")
        if text.strip():
            return text.strip()
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        msg = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
        c = msg.get("content")
        if isinstance(c, str):
            return c.strip()
        if isinstance(c, list):
            return "".join(b.get("text", "") for b in c if isinstance(b, dict)).strip()
    return ""


def complete(
    system: str,
    user: str,
    *,
    max_tokens: int = 1024,
    temperature: float = 0.4,
) -> str:
    """Blocking single-turn completion (dispatched by settings.ai_provider)."""
    if settings.ai_provider == "offline":
        return _offline_complete(system, user)
    if settings.ai_provider == "groq":
        return _groq_complete(system, user, max_tokens, temperature)
    return _claude_complete(system, user, max_tokens=max_tokens, temperature=temperature)


def _claude_complete(
    system: str,
    user: str,
    *,
    max_tokens: int = 1024,
    temperature: float = 0.4,
) -> str:
    """Blocking single-turn completion via the local Claude proxy."""
    body = {
        "model": settings.anthropic_model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
        "system": system,
        "messages": [{"role": "user", "content": user}],
    }
    last_err: Exception | None = None
    for attempt in range(settings.llm_max_retries + 1):
        try:
            with httpx.Client(
                base_url=settings.anthropic_base_url,
                timeout=settings.llm_timeout_seconds,
            ) as client:
                resp = client.post("/v1/messages", headers=_headers(), json=body)
                resp.raise_for_status()
                return _extract_text(resp.json())
        except httpx.HTTPStatusError as e:
            last_err = e
            # 4xx (bad request / auth) won't improve on retry.
            if e.response is not None and 400 <= e.response.status_code < 500:
                break
        except (httpx.HTTPError, json.JSONDecodeError) as e:
            last_err = e
    raise LLMUnavailable(str(last_err) if last_err else "LLM request failed")


def stream(
    system: str,
    messages: list[dict],
    *,
    max_tokens: int = 1024,
    temperature: float = 0.3,
) -> Iterator[str]:
    """Yield text deltas (dispatched by settings.ai_provider)."""
    if settings.ai_provider == "offline":
        yield from _offline_stream(system, messages)
        return
    if settings.ai_provider == "groq":
        yield from _groq_stream(system, messages, max_tokens, temperature)
        return
    yield from _claude_stream(system, messages, max_tokens=max_tokens, temperature=temperature)


def _claude_stream(
    system: str,
    messages: list[dict],
    *,
    max_tokens: int = 1024,
    temperature: float = 0.3,
) -> Iterator[str]:
    """Yield text deltas using Anthropic SSE streaming.

    Falls back to a single blocking completion (yielded whole) if the proxy
    does not support streaming, so the chat always produces an answer.
    """
    body = {
        "model": settings.anthropic_model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "system": system,
        "messages": messages,
        "stream": True,
    }
    try:
        with httpx.Client(
            base_url=settings.anthropic_base_url,
            timeout=settings.llm_timeout_seconds,
        ) as client:
            with client.stream(
                "POST", "/v1/messages", headers=_headers(), json=body
            ) as resp:
                resp.raise_for_status()
                got_any = False
                for line in resp.iter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    payload = line[len("data:"):].strip()
                    if not payload or payload == "[DONE]":
                        continue
                    try:
                        evt = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    if evt.get("type") == "content_block_delta":
                        delta = evt.get("delta", {})
                        # only surface text deltas, never thinking deltas
                        if delta.get("type") == "text_delta" and delta.get("text"):
                            got_any = True
                            yield delta["text"]
                if got_any:
                    return
    except httpx.HTTPError:
        pass  # fall through to blocking fallback

    # Fallback: non-streaming single call.
    user_text = messages[-1]["content"] if messages else ""
    text = _claude_complete(system, user_text, max_tokens=max_tokens, temperature=temperature)
    if text:
        yield text


def health() -> bool:
    """Quick reachability check for the /health endpoint (provider-aware)."""
    if settings.ai_provider == "offline":
        return True
    if settings.ai_provider == "groq":
        try:
            with httpx.Client(base_url=settings.groq_base_url, timeout=8.0) as client:
                r = client.get("/models", headers={"authorization": f"Bearer {settings.groq_api_key}"})
                return r.status_code == 200
        except httpx.HTTPError:
            return False
    try:
        with httpx.Client(
            base_url=settings.anthropic_base_url, timeout=8.0
        ) as client:
            resp = client.post(
                "/v1/messages",
                headers=_headers(),
                json={
                    "model": settings.anthropic_model,
                    "max_tokens": 8,
                    "messages": [{"role": "user", "content": "ping"}],
                },
            )
            return resp.status_code == 200
    except httpx.HTTPError:
        return False


# ---------------- Groq (OpenAI-compatible chat + Orpheus TTS) ----------------
def _groq_headers() -> dict[str, str]:
    return {
        "content-type": "application/json",
        "authorization": f"Bearer {settings.groq_api_key}",
    }


def _groq_complete(system: str, user: str, max_tokens: int, temperature: float) -> str:
    body = {
        "model": settings.groq_model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    }
    try:
        with httpx.Client(base_url=settings.groq_base_url, timeout=settings.llm_timeout_seconds) as c:
            r = c.post("/chat/completions", headers=_groq_headers(), json=body)
            r.raise_for_status()
            return _extract_text(r.json())
    except httpx.HTTPError as e:
        raise LLMUnavailable(str(e))


def _groq_stream(system: str, messages: list[dict], max_tokens: int, temperature: float) -> Iterator[str]:
    body = {
        "model": settings.groq_model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": True,
        "messages": [{"role": "system", "content": system}, *messages],
    }
    try:
        with httpx.Client(base_url=settings.groq_base_url, timeout=settings.llm_timeout_seconds) as c:
            with c.stream("POST", "/chat/completions", headers=_groq_headers(), json=body) as r:
                r.raise_for_status()
                got = False
                for line in r.iter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    payload = line[len("data:"):].strip()
                    if not payload or payload == "[DONE]":
                        continue
                    try:
                        evt = json.loads(payload)
                    except json.JSONDecodeError:
                        continue
                    delta = (evt.get("choices") or [{}])[0].get("delta", {}).get("content")
                    if delta:
                        got = True
                        yield delta
                if got:
                    return
    except httpx.HTTPError:
        pass
    user_text = messages[-1]["content"] if messages else ""
    text = _groq_complete(system, user_text, max_tokens, temperature)
    if text:
        yield text


def groq_tts(text: str, voice: str | None = None) -> bytes:
    """Synthesize speech via Groq Orpheus. Returns WAV bytes."""
    wav, _ = groq_tts_with_timings(text, voice=voice)
    return wav


def _tts_cache_path(text: str, voice: str) -> Path:
    key = hashlib.sha256(f"{voice}:{text}".encode()).hexdigest()[:24]
    cache_dir = Path(settings.upload_dir) / "tts_cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    return cache_dir / key


def groq_tts_with_timings(text: str, voice: str | None = None) -> tuple[bytes, list[dict]]:
    """Synthesize via Groq Orpheus + Whisper word timestamps; disk-cached.

    Returns (wav_bytes, [{word, start, end}, ...]).
    On cache hit both network calls are skipped entirely.
    """
    resolved_voice = voice or settings.groq_tts_voice
    cache = _tts_cache_path(text, resolved_voice)
    wav_path = cache.with_suffix(".wav")
    timing_path = cache.with_suffix(".json")

    if wav_path.exists() and timing_path.exists():
        return wav_path.read_bytes(), json.loads(timing_path.read_text())

    body = {
        "model": settings.groq_tts_model,
        "voice": resolved_voice,
        "input": text,
        "response_format": "wav",
    }
    try:
        with httpx.Client(base_url=settings.groq_base_url, timeout=settings.llm_timeout_seconds) as c:
            r = c.post("/audio/speech", headers=_groq_headers(), json=body)
            r.raise_for_status()
            wav = r.content
    except httpx.HTTPError as e:
        raise LLMUnavailable(str(e))

    timings: list[dict] = []
    try:
        with httpx.Client(base_url=settings.groq_base_url, timeout=settings.llm_timeout_seconds) as c:
            r = c.post(
                "/audio/transcriptions",
                headers={"authorization": f"Bearer {settings.groq_api_key}"},
                files={"file": ("audio.wav", io.BytesIO(wav), "audio/wav")},
                data={
                    "model": "whisper-large-v3-turbo",
                    "response_format": "verbose_json",
                    "timestamp_granularities[]": "word",
                },
            )
            if r.status_code == 200:
                timings = [
                    {"word": w.get("word", "").strip(), "start": w.get("start", 0.0), "end": w.get("end", 0.0)}
                    for w in r.json().get("words", [])
                ]
    except httpx.HTTPError:
        pass

    wav_path.write_bytes(wav)
    timing_path.write_text(json.dumps(timings))
    return wav, timings


# ---------------- offline (canned sample answers, no network) ----------------
def _offline_complete(system: str, user: str) -> str:
    u = user.lower()
    if "json array" in u or "slide objects" in u:
        return json.dumps([
            {"kicker": "OVERVIEW", "title": "Introduction", "bullets": ["Why this topic matters", "What we'll cover", "How the pieces fit"], "script": "Welcome. In this chapter we map out the big picture before diving into detail, so you always know where each idea fits. This is a sample offline deck that mimics the AI without a live model.", "takeaways": ["Know the goal", "See the structure", "Stay oriented"]},
            {"kicker": "CORE IDEA", "title": "The Key Concept", "bullets": ["Definition in plain terms", "A concrete example", "A common pitfall"], "script": "Here is the central idea, explained simply and tied to a concrete example so it sticks. We also flag a common pitfall to avoid. Sample offline narration.", "takeaways": ["Define it clearly", "Anchor with an example", "Avoid the pitfall"]},
            {"kicker": "WRAP UP", "title": "Summary", "bullets": ["Recap of the main points", "How to practice", "What comes next"], "script": "To wrap up, we revisit the main points and suggest a quick way to practice before the next chapter. Sample offline narration.", "takeaways": ["Recap the essentials", "Practice deliberately", "Prepare for next"]},
        ])
    if "takeaway" in u:
        return "Grasp the core idea\nConnect it to the bigger picture\nApply it with a quick example"
    if "study suggestion" in u or system is prompts.SUGGEST_SYSTEM:
        return (
            "Review your most recent chapter for ten focused minutes today.\n"
            "Re-take any quiz scoring under 80% to firm up weak spots.\n"
            "Keep your streak alive with one short session."
        )
    m = re.search(r"Slide title:\s*(.+)", user)
    title = m.group(1).strip() if m else "this topic"
    return (
        f"Let's talk about {title}. The key idea here is to connect each point into a "
        "single clear thread you can follow. We start from the motivation, see why it "
        "matters in practice, then walk through how the pieces fit together so the whole "
        "picture makes sense. (Sample offline narration.)"
    )


def _offline_stream(system: str, messages: list[dict]) -> Iterator[str]:
    answer = (
        "Based on this chapter's materials, here is a concise answer. This is a sample "
        "offline response that mimics the AI lecturer without calling a live model — see "
        "the cited slides above for full detail."
    )
    for word in answer.split(" "):
        yield word + " "
