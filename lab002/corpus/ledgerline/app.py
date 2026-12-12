"""Process wiring: settings, pool, schema, sessions and shared state."""
from .auth.session import SessionStore
from .cache.lru import TTLCache
from .config import feature_flags, settings
from .http.router import Router
from .ratelimit.tenant_quota import FairShare
from .storage import migrations
from .storage.sqlite_pool import Pool


def build(env):
    cfg = settings.load(env)
    pool = Pool(cfg.database_path)
    conn = pool.acquire()
    try:
        migrations.upgrade(conn)
    finally:
        pool.release(conn)
    return {
        "cfg": cfg,
        "pool": pool,
        "router": Router(),
        "cache": TTLCache(),
        "sessions": SessionStore(pool.acquire()),
        "fair_share": FairShare(pool_size=64),
        "buckets": {},
        "flags": feature_flags.load_flags(),
    }
