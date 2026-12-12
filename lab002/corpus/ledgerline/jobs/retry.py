"""Retry delays for failed jobs: capped exponential backoff with full jitter."""
import os
import random

SGL_BASE_DELAY_MS = int(os.environ.get("SGL_BASE_DELAY_MS", "500"))
SGL_MAX_BACKOFF_MS = int(os.environ.get("SGL_MAX_BACKOFF_MS", "300000"))
MAX_ATTEMPTS = 8


def backoff_ms(attempt, rng=random.random):
    """Delay before the next try. Doubles each attempt, capped, then jittered."""
    ceiling = min(SGL_MAX_BACKOFF_MS, SGL_BASE_DELAY_MS * (2 ** (attempt - 1)))
    return int(ceiling * rng())


def should_retry(attempt, error):
    if attempt >= MAX_ATTEMPTS:
        return False
    return getattr(error, "retryable", True)


def reschedule(db, job, error, now):
    if not should_retry(job["attempts"], error):
        return False
    delay = backoff_ms(job["attempts"]) / 1000.0
    db.execute(
        "UPDATE jobs SET state = 'ready', run_at = ?, last_error = ? WHERE id = ?",
        (now + delay, repr(error), job["id"]),
    )
    return True
