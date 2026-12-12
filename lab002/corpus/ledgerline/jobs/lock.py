"""Lease based mutual exclusion so a singleton task runs on one host only."""
import os
import socket
import time

SGL_LOCK_TTL_S = int(os.environ.get("SGL_LOCK_TTL_S", "60"))


class LeaseLost(Exception):
    pass


def acquire(db, name, owner=None, now=None):
    """Take or steal an expired lease. Returns the owner string on success."""
    owner = owner or socket.gethostname() + ":" + str(os.getpid())
    now = now or time.time()
    cur = db.execute(
        "INSERT INTO leases (name, owner, expires_at) VALUES (?, ?, ?) "
        "ON CONFLICT(name) DO UPDATE SET owner = excluded.owner, expires_at = excluded.expires_at "
        "WHERE leases.expires_at < ? OR leases.owner = excluded.owner",
        (name, owner, now + SGL_LOCK_TTL_S, now),
    )
    return owner if cur.rowcount == 1 else None


def renew(db, name, owner, now=None):
    now = now or time.time()
    cur = db.execute(
        "UPDATE leases SET expires_at = ? WHERE name = ? AND owner = ?",
        (now + SGL_LOCK_TTL_S, name, owner),
    )
    if cur.rowcount != 1:
        raise LeaseLost(name)


def release(db, name, owner):
    db.execute("DELETE FROM leases WHERE name = ? AND owner = ?", (name, owner))
