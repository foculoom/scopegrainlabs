"""Durable job table backed by SQLite with claim and ack."""
import json
import time

VISIBILITY_TIMEOUT_S = 300


def enqueue(db, kind, payload, run_at=None):
    db.execute(
        "INSERT INTO jobs (kind, payload, run_at, attempts, state) VALUES (?, ?, ?, 0, 'ready')",
        (kind, json.dumps(payload), run_at or time.time()),
    )


def claim(db, worker_id, now=None):
    """Atomically take the oldest ready job; expired claims become visible again."""
    now = now or time.time()
    row = db.execute(
        "UPDATE jobs SET state = 'claimed', claimed_by = ?, claimed_until = ?, attempts = attempts + 1 "
        "WHERE id = (SELECT id FROM jobs WHERE run_at <= ? AND "
        "(state = 'ready' OR (state = 'claimed' AND claimed_until < ?)) ORDER BY run_at LIMIT 1) "
        "RETURNING id, kind, payload, attempts",
        (worker_id, now + VISIBILITY_TIMEOUT_S, now, now),
    ).fetchone()
    if row is None:
        return None
    job_id, kind, payload, attempts = row
    return {"id": job_id, "kind": kind, "payload": json.loads(payload), "attempts": attempts}


def ack(db, job_id):
    db.execute("UPDATE jobs SET state = 'done' WHERE id = ?", (job_id,))
