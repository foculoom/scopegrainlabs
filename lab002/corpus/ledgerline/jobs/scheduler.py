"""Cron style periodic jobs, enqueued by whichever host holds the scheduler lease."""
import time
from datetime import datetime, timezone

from . import lock, queue

PERIODIC = [
    ("*/5", "sync_usage_counters"),
    ("0", "close_billing_periods"),
    ("30", "purge_expired_sessions"),
]


def minute_matches(spec, minute):
    if spec.startswith("*/"):
        return minute % int(spec[2:]) == 0
    return minute == int(spec)


def tick(db, now=None):
    now = now or time.time()
    owner = lock.acquire(db, "scheduler", now=now)
    if owner is None:
        return []
    minute = datetime.fromtimestamp(now, tz=timezone.utc).minute
    queued = []
    for spec, kind in PERIODIC:
        if minute_matches(spec, minute):
            queue.enqueue(db, kind, {"scheduled_for": int(now // 60) * 60})
            queued.append(kind)
    return queued
