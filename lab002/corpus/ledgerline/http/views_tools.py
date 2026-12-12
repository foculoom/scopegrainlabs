"""Developer tools views: send a test webhook to a customer endpoint."""
from ..config import feature_flags
from ..webhooks.delivery import deliver


def send_test_event(ctx, request):
    if not feature_flags.is_enabled(ctx.flags, "test_events", request.account_id):
        return 404, {"error": "not_found"}
    delivery_id, status = deliver(request.json["url"], "test.event", {}, ctx.signer)
    return 202, {"delivery": delivery_id, "endpoint_status": status}
