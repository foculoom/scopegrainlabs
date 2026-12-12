"""Liveness and readiness endpoints for the orchestrator."""
import time

STARTED_AT = time.time()
WARMUP_S = 5


def liveness():
    return 200, {"status": "alive", "uptime_s": int(time.time() - STARTED_AT)}


def readiness(pool, migrations_module):
    """Only accept traffic once the schema is current and a pooled connection answers."""
    if time.time() - STARTED_AT < WARMUP_S:
        return 503, {"status": "warming_up"}
    try:
        conn = pool.acquire(timeout=1.0)
    except Exception:
        return 503, {"status": "no_database_connection"}
    try:
        conn.execute("SELECT 1")
        version = migrations_module.current_version(conn)
    finally:
        pool.release(conn)
    if version < len(migrations_module.MIGRATIONS):
        return 503, {"status": "schema_behind", "version": version}
    return 200, {"status": "ready", "schema_version": version}
