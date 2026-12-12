"""Reject inbound webhook events whose id was already processed."""
import time

SEEN_RETENTION_S = 3 * 86400


class DuplicateEvent(Exception):
    pass


def remember(db, event_id, now=None):
    """Insert the event id; a primary key conflict means it was seen before."""
    now = now or time.time()
    cur = db.execute(
        "INSERT INTO processed_events (event_id, seen_at) VALUES (?, ?) ON CONFLICT(event_id) DO NOTHING",
        (event_id, now),
    )
    if cur.rowcount == 0:
        raise DuplicateEvent(event_id)


def forget_old(db, now=None):
    now = now or time.time()
    db.execute("DELETE FROM processed_events WHERE seen_at < ?", (now - SEEN_RETENTION_S,))
