"""Server side sessions stored in SQLite with idle and absolute expiry."""
import os
import secrets
import time

SGL_SESSION_TTL_S = int(os.environ.get("SGL_SESSION_TTL_S", "1800"))
ABSOLUTE_LIFETIME_S = 12 * 3600
COOKIE_NAME = "ll_sid"


class SessionStore:
    def __init__(self, db, clock=time.time):
        self.db = db
        self.clock = clock

    def create(self, user_id):
        sid = secrets.token_urlsafe(32)
        now = self.clock()
        self.db.execute(
            "INSERT INTO sessions (sid, user_id, created_at, last_seen) VALUES (?, ?, ?, ?)",
            (sid, user_id, now, now),
        )
        return sid

    def touch(self, sid):
        """Return the user id, or None when the session is idle or too old."""
        row = self.db.execute(
            "SELECT user_id, created_at, last_seen FROM sessions WHERE sid = ?", (sid,)
        ).fetchone()
        if row is None:
            return None
        user_id, created_at, last_seen = row
        now = self.clock()
        if now - last_seen > SGL_SESSION_TTL_S or now - created_at > ABSOLUTE_LIFETIME_S:
            self.db.execute("DELETE FROM sessions WHERE sid = ?", (sid,))
            return None
        self.db.execute("UPDATE sessions SET last_seen = ? WHERE sid = ?", (now, sid))
        return user_id

    def revoke_all(self, user_id):
        self.db.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
