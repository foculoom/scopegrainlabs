"""Billing and maintenance job handlers."""
from ..billing import idempotency, proration
from ..storage import backups, outbox
from . import lock
from .worker import handler


@handler("refund_charge")
def refund_charge(job, ctx):
    key = "refund:" + job["payload"]["charge_id"]
    return idempotency.run_once(ctx.db, key, job["payload"], ctx.processor.refund)


@handler("apply_plan_change")
def apply_plan_change(job, ctx):
    p = job["payload"]
    lines = proration.plan_change_lines(p["old_price"], p["new_price"], p["start"], p["end"], p["changed_at"])
    outbox.record_event(ctx.db, "plan.changed", {"account": p["account"], "lines": len(lines)})
    return lines


@handler("nightly_snapshot")
def nightly_snapshot(job, ctx):
    owner = lock.acquire(ctx.db, "snapshot")
    if owner:
        backups.snapshot(ctx.database_path, ctx.backup_dir)
