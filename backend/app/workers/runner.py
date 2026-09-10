"""Wk3 runner: prefer RQ/Redis (Upstash in prod); fall back to a daemon thread
locally so the async path is provably non-blocking with zero external infra.
Both paths run the same app.workers.jobs.process_bytes."""
import threading
import time
from app.core.config import settings
from app.core.logging import log

# Lite circuit breaker: after a failed RQ attempt, skip Redis probing for 60s
# so enqueue stays in the millisecond range when no Redis is configured.
_rq_down_until: float = 0.0
_COOLDOWN_S = 60.0


def _try_rq(job_id: str, raw: bytes, filename: str) -> bool:
    global _rq_down_until
    if time.time() < _rq_down_until:
        return False
    try:
        from redis import Redis
        from rq import Queue
        from app.workers.jobs import process_bytes

        conn = Redis.from_url(settings.redis_url, socket_connect_timeout=1, socket_timeout=2)
        conn.ping()
        Queue(connection=conn).enqueue(process_bytes, job_id, raw, filename)
        return True
    except Exception as e:
        _rq_down_until = time.time() + _COOLDOWN_S
        log.warning("rq_unavailable_thread_fallback", error=str(e)[:200])
        return False


def enqueue(job_id: str, raw: bytes, filename: str) -> str:
    """Returns 'rq' or 'thread'. Raises only if the payload itself is unusable."""
    if _try_rq(job_id, raw, filename):
        return "rq"
    from app.workers.jobs import process_bytes

    threading.Thread(target=process_bytes, args=(job_id, raw, filename), daemon=True).start()
    return "thread"
