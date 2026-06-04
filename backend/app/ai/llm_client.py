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

import json
from collections.abc import Iterator

import httpx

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
    """Blocking single-turn completion. Used by background script generation."""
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
    text = complete(system, user_text, max_tokens=max_tokens, temperature=temperature)
    if text:
        yield text


def health() -> bool:
    """Quick reachability check for the /health endpoint."""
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
