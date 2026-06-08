"""Job broker seam — the enqueue side of the durable job queue.

The ``jobs`` table is the source of truth; the broker only carries a *hint*
("job N is ready") to whatever will run it. Because the table is durable and the
worker also reconciles it on a timer, a dropped broker message never strands a
job — it is picked up by the next reconciliation pass. That is what makes the
pipeline at-least-once (NFR-AVL-02).

Three backends, selected by ``settings.broker_url`` via ``get_broker()``:

* ``InProcessBroker`` (default, ``broker_url=""``) — runs ``jobs.dispatch`` on a
  daemon thread. Zero infra, non-blocking, and exercises the exact same dispatch
  path a real worker uses, so the demo behaves like production minus the network.
* ``RedisBroker`` (``broker_url=redis://…``) — ``RPUSH``es the job id onto a list
  that a separate ``python -m app.worker`` process ``BLPOP``s. boto3-style
  optional import so redis stays out of the demo's dependency surface.
* ``SynchronousBroker`` — dispatches inline on the calling thread. Used by tests
  so job side effects are observable immediately and no threads leak.

``jobs.dispatch`` is imported lazily inside each method: jobs.py re-enqueues
itself on retry, so a module-level import here would be circular.
"""
from __future__ import annotations

import threading
from functools import lru_cache
from typing import Protocol, runtime_checkable

from app.config import settings

# Redis list key for queued job ids (RedisBroker / worker BLPOP share this).
REDIS_QUEUE_KEY = "ai_lecturer:jobs:queued"


@runtime_checkable
class Broker(Protocol):
    def enqueue(self, job_id: int) -> None: ...


class InProcessBroker:
    """Dispatch on a background daemon thread (demo default).

    Mirrors real-worker semantics: ``enqueue`` returns immediately and the work
    happens off the request thread, so the HTTP handler never blocks. Threads are
    daemonic so they never hold up interpreter shutdown.
    """

    def enqueue(self, job_id: int) -> None:
        from app import jobs

        t = threading.Thread(
            target=jobs.dispatch, args=(job_id,), name=f"job-{job_id}", daemon=True
        )
        t.start()


class SynchronousBroker:
    """Dispatch inline on the calling thread (tests / strictly-ordered runs)."""

    def enqueue(self, job_id: int) -> None:
        from app import jobs

        jobs.dispatch(job_id)


class RedisBroker:
    """Push job ids to a Redis list consumed by a separate worker process."""

    def __init__(self, url: str) -> None:
        import redis  # optional dependency; only needed when broker_url=redis://

        self._client = redis.Redis.from_url(url)

    def enqueue(self, job_id: int) -> None:
        self._client.rpush(REDIS_QUEUE_KEY, str(job_id))


@lru_cache
def get_broker() -> Broker:
    """Active broker, chosen by settings.broker_url (cached singleton)."""
    if settings.broker_url.startswith("redis://") or settings.broker_url.startswith(
        "rediss://"
    ):
        return RedisBroker(settings.broker_url)
    return InProcessBroker()
