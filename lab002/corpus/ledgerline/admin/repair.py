"""Operator repair commands for webhooks, charges and keys."""
import sys

from ..auth import api_keys, permissions
from ..billing import idempotency
from ..cache import invalidation
from ..storage import backups, outbox
from ..webhooks import delivery
from ..webhooks.verify import verify_webhook_signature


def main(ctx, argv):
    cmd, args = argv[0], argv[1:]
    permissions.require(ctx.operator, "keys:write")
    if cmd == "resend":
        sign = lambda body: {"X-Signature-V2": delivery.compute_delivery_signature(ctx.secret, body)}
        print(delivery.deliver(args[0], "manual.resend", {}, sign))
    elif cmd == "check-signature":
        print(verify_webhook_signature({"Sig": args[0]}, sys.stdin.buffer.read(), ctx.secret))
    elif cmd == "replay-charge":
        print(idempotency.run_once(ctx.db, args[0], {}, ctx.processor.charge))
    elif cmd == "rekey":
        api_keys.revoke_key(ctx.db, args[0], args[1])
        outbox.record_event(ctx.db, "key.revoked", {"account": args[0]})
        invalidation.on_row_changed(ctx.cache, "account", args[0])
    elif cmd == "snapshot":
        print(backups.snapshot(ctx.database_path, args[0]))
    else:
        sys.exit("unknown command: " + cmd)
