"""Standalone job worker — ``python -m app.worker``.

Runs the same ``jobs.dispatch`` path the in-process broker uses, but in its own
process so heavy work (document extraction, deck generation, TTS synthesis) is
fully isolated from the API server's event loop and thread pool. Pair it with
``broker_url=redis://…`` so the API enqueues onto Redis and one or more of these
processes consume.

Two consumption paths, always both active:

* **Redis BLPOP** (when ``broker_url`` is a redis URL) — low-latency: the worker
  blocks on the queue and dispatches the moment a job id arrives.
* **Reconciliation poll** (always) — every ``worker_poll_seconds`` the worker
  scans the ``jobs`` table for QUEUED rows and dispatches them. This is the
  safety net that makes the pipeline at-least-once: a dropped Redis message, or
  a job left QUEUED by a crash, is still picked up. Under the in-process broker
  (no Redis) this poll is the *only* path, so ``python -m app.worker`` also works
  against the SQLite demo — useful for testing the worker without infra.

On startup it runs ``jobs.recover_pending()`` to re-enqueue anything stranded by
a previous crash, then loops until SIGINT/SIGTERM.
"""
from __future__ import annotations

import signal
import threading

from sqlalchemy import select

from app import jobs
from app.broker import REDIS_QUEUE_KEY
from app.config import settings
from app.db import SessionLocal
from app.models import JOB_QUEUED, Job

_stop = threading.Event()


def _on_signal(signum, frame) -> None:  # noqa: ANN001 - signal handler signature
    _stop.set()


def _poll_once() -> int:
    """Dispatch every QUEUED job currently in the table. Returns the count."""
    db = SessionLocal()
    try:
        ids = list(db.scalars(select(Job.id).where(Job.status == JOB_QUEUED)))
    finally:
        db.close()
    for job_id in ids:
        if _stop.is_set():
            break
        jobs.dispatch(job_id)
    return len(ids)


def _redis_loop() -> None:
    """BLPOP job ids off Redis and dispatch them until stopped."""
    import redis

    client = redis.Redis.from_url(settings.broker_url)
    while not _stop.is_set():
        # short timeout so the stop flag is checked promptly
        item = client.blpop(REDIS_QUEUE_KEY, timeout=1)
        if item is None:
            continue
        _, raw = item
        try:
            job_id = int(raw)
        except (TypeError, ValueError):
            continue
        jobs.dispatch(job_id)


def main() -> None:
    signal.signal(signal.SIGINT, _on_signal)
    signal.signal(signal.SIGTERM, _on_signal)

    uses_redis = settings.broker_url.startswith(("redis://", "rediss://"))
    print(
        f"[worker] starting — broker={'redis' if uses_redis else 'poll-only'} "
        f"poll={settings.worker_poll_seconds}s"
    )

    # re-enqueue anything stranded by a previous crash before consuming
    jobs.recover_pending()

    # the Redis BLPOP loop runs on a daemon thread; the main thread polls so a
    # dropped message is always reconciled (and so poll-only mode works alone).
    if uses_redis:
        threading.Thread(target=_redis_loop, name="redis-consumer", daemon=True).start()

    while not _stop.is_set():
        try:
            _poll_once()
        except Exception as e:  # noqa: BLE001 - worker loop must survive a bad job
            print(f"[worker] poll error: {e}")
        _stop.wait(settings.worker_poll_seconds)

    print("[worker] stopped")


if __name__ == "__main__":
    main()
