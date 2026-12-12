"""POST /charges and GET /charges view functions."""
from ..auth import permissions
from ..billing import idempotency, tax
from ..jobs import queue
from ..storage import outbox
from ..util.ids import new_id
from . import pagination


def create_charge(ctx, request):
    permissions.require(request.member, "billing:write")
    ctx.fair_share.enter(request.account_id, ctx.waiting_accounts())
    try:
        if not ctx.buckets[request.api_key].consume():
            return 429, {"error": "slow_down"}

        def operation(payload):
            charge_id = new_id("charge")
            amount = payload["amount"] + tax.tax_for(payload["amount"], payload["state"])
            outbox.record_event(ctx.db, "charge.created", {"id": charge_id, "amount": str(amount)})
            queue.enqueue(ctx.db, "capture_charge", {"charge_id": charge_id})
            return {"id": charge_id, "amount": str(amount)}

        key = request.headers["Idempotency-Key"]
        return idempotency.run_once(ctx.db, key, request.json, operation)
    finally:
        ctx.fair_share.leave(request.account_id)


def list_charges(ctx, request):
    permissions.require(request.member, "billing:read")
    return 200, pagination.page(ctx.db, "charges", request.account_id, request.query.get("cursor"))
