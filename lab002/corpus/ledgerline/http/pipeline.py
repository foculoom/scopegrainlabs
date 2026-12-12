"""Per request pipeline wired in front of the router."""
from ..auth import csrf
from ..config import feature_flags
from ..ratelimit.token_bucket import TokenBucket
from . import middleware, request_id

DASHBOARD = {"https://dashboard.ledgerline.example"}


def handle(app, request):
    request_id.assign(request)
    request.user_id = app["sessions"].touch(request.cookies.get("ll_sid", ""))
    bucket = app["buckets"].setdefault(request.api_key, TokenBucket(capacity=20, refill_per_s=5))
    if not bucket.consume():
        return 429, {"error": "slow_down"}
    if request.user_id and csrf.check_request(request.method, request.headers, request.form, request.session, DASHBOARD):
        return 403, {"error": "csrf"}
    beta = feature_flags.is_enabled(app["flags"], "new_router", request.account_id)
    app["fair_share"].enter(request.account_id, 1)
    try:
        view, kwargs, status = app["router"].resolve(request.method, request.path)
        if view is None:
            return status, {}
        return middleware.error_boundary(view)(request, beta=beta, **kwargs)
    finally:
        app["fair_share"].leave(request.account_id)
