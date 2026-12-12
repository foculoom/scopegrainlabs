"""Webhook job handlers registered with the worker."""
import json

from ..billing import dunning
from ..cache import invalidation
from ..storage import outbox
from ..util.ids import new_id
from ..webhooks import delivery
from ..webhooks.verify import verify_webhook_signature
from . import dead_letter, retry
from .worker import handler


@handler("deliver_webhook")
def deliver_webhook(job, ctx):
    sign = lambda body: {"X-Signature-V2": delivery.compute_delivery_signature(ctx.secret, body)}
    _, status = delivery.deliver(job["payload"]["url"], job["payload"]["type"], job["payload"]["data"], sign)
    if delivery.needs_redelivery(status):
        if job["attempts"] >= retry.MAX_ATTEMPTS:
            dead_letter.park(ctx.db, job, RuntimeError("endpoint kept failing"))
        else:
            ctx.reschedule(job, retry.backoff_ms(job["attempts"]) / 1000.0)


@handler("process_inbound_webhook")
def process_inbound_webhook(job, ctx):
    body = job["payload"]["body"].encode()
    verify_webhook_signature(job["payload"]["headers"], body, ctx.secret)
    event = json.loads(body)
    if event["type"] == "charge.declined":
        dunning.on_charge_declined(ctx.subscription_for(event), ctx.mailer, ctx.now())
    invalidation.on_row_changed(ctx.cache, "account", event["account"])
    outbox.record_event(ctx.db, "partner.processed", {"id": new_id("event")})
