"""Small connection pool for SQLite in WAL mode."""
import queue
import sqlite3
import threading

PRAGMAS = [
    "PRAGMA journal_mode = WAL",
    "PRAGMA synchronous = NORMAL",
    "PRAGMA foreign_keys = ON",
    "PRAGMA busy_timeout = 5000",
]


class Pool:
    def __init__(self, path, size=4):
        self._idle = queue.Queue()
        self._lock = threading.Lock()
        for _ in range(size):
            conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
            for pragma in PRAGMAS:
                conn.execute(pragma)
            self._idle.put(conn)

    def acquire(self, timeout=5.0):
        return self._idle.get(timeout=timeout)

    def release(self, conn):
        if conn.in_transaction:
            conn.rollback()
        self._idle.put(conn)

    def close(self):
        while not self._idle.empty():
            self._idle.get_nowait().close()
