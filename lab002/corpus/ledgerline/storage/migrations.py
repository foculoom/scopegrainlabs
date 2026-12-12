"""Forward only schema upgrades tracked by PRAGMA user_version."""
MIGRATIONS = [
    "CREATE TABLE sessions (sid TEXT PRIMARY KEY, user_id TEXT, created_at REAL, last_seen REAL)",
    "CREATE TABLE jobs (id INTEGER PRIMARY KEY, kind TEXT, payload TEXT, run_at REAL, attempts INT, state TEXT)",
    "ALTER TABLE jobs ADD COLUMN claimed_by TEXT",
    "ALTER TABLE jobs ADD COLUMN claimed_until REAL",
    "CREATE TABLE leases (name TEXT PRIMARY KEY, owner TEXT, expires_at REAL)",
    "CREATE TABLE outbox (id INTEGER PRIMARY KEY, topic TEXT, body TEXT, sent_at REAL)",
]


def current_version(conn):
    return conn.execute("PRAGMA user_version").fetchone()[0]


def upgrade(conn):
    """Apply every step after the stored version inside one transaction."""
    start = current_version(conn)
    if start > len(MIGRATIONS):
        raise RuntimeError("database is newer than this build; refusing to start")
    conn.execute("BEGIN IMMEDIATE")
    try:
        for step, sql in enumerate(MIGRATIONS[start:], start=start + 1):
            conn.execute(sql)
            conn.execute(f"PRAGMA user_version = {step}")
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    return current_version(conn)
