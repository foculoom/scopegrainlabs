"""POST /inbound/partner: accept, verify and queue partner callbacks."""
import json
import logging

from ..config import secrets_loader
from ..jobs import queue
from ..util.ids import new_id
from ..webhooks import replay_guard
from ..webhooks.verify import InvalidSignature, verify_webhook_signature

log = logging.getLogger("ledgerline.inbound")


def receive(ctx, request):
    if not ctx.buckets["partner"].consume():
        return 429, {"error": "slow_down"}
    secret = secrets_loader.webhook_signing_secret()
    try:
        verify_webhook_signature(request.headers, request.body, secret)
    except InvalidSignature as exc:
        log.warning("rejected partner callback: %s", exc)
        return 401, {"error": "bad_signature"}
    event = json.loads(request.body)
    try:
        replay_guard.remember(ctx.db, event["id"])
    except replay_guard.DuplicateEvent:
        return 200, {"status": "already_processed"}
    ctx.fair_share.enter("partner", ctx.waiting_accounts())
    try:
        job_ref = new_id("event")
        queue.enqueue(ctx.db, "process_inbound_webhook", {"ref": job_ref, "body": request.body.decode()})
    finally:
        ctx.fair_share.leave("partner")
    return 202, {"status": "queued", "ref": job_ref}
