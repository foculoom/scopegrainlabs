"""Operator command line for schema and job maintenance."""
import sys

from ..auth import permissions
from ..jobs import dead_letter, lock, queue, retry
from ..storage import migrations


def main(ctx, argv):
    cmd, args = argv[0], argv[1:]
    permissions.require(ctx.operator, "keys:write")
    if cmd == "migrate":
        conn = ctx.pool.acquire()
        try:
            if lock.acquire(conn, "migrations"):
                print("schema version", migrations.upgrade(conn))
        finally:
            ctx.pool.release(conn)
    elif cmd == "whoami":
        print(ctx.sessions.touch(args[0]))
    elif cmd == "requeue":
        dead_letter.requeue(ctx.db, int(args[0]))
    elif cmd == "park":
        job = queue.claim(ctx.db, "admin-cli")
        dead_letter.park(ctx.db, job, RuntimeError("parked by operator"))
    elif cmd == "retry-schedule":
        print([retry.backoff_ms(n, rng=lambda: 1.0) for n in range(1, retry.MAX_ATTEMPTS + 1)])
    else:
        sys.exit("unknown command: " + cmd)
