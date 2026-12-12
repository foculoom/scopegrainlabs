"""Request pipeline: authentication, body limits and error mapping."""
import json
import logging

from ..auth import api_keys, csrf

log = logging.getLogger("ledgerline.http")
MAX_BODY_BYTES = 1_048_576
ERR_IDEMPOTENCY_KEY_MISSING = "ERR_IDEMPOTENCY_KEY_MISSING"


def authenticate(db, request):
    header = request.headers.get("Authorization", "")
    if header.startswith("Bearer "):
        request.account_id = api_keys.lookup_account(db, header[7:])
    return request.account_id is not None


def require_session(sessions, request, allowed_origins):
    request.user_id = sessions.touch(request.cookies.get("ll_sid", ""))
    if request.user_id is None:
        return 401, {"error": "signed_out"}
    problem = csrf.check_request(request.method, request.headers, request.form, request.session, allowed_origins)
    return (403, {"error": problem}) if problem else None


def require_idempotency_key(request):
    if request.method == "POST" and request.path.startswith("/charges"):
        if not request.headers.get("Idempotency-Key"):
            return 400, {"error": ERR_IDEMPOTENCY_KEY_MISSING}
    return None


def error_boundary(app):
    def wrapped(request):
        if int(request.headers.get("Content-Length", "0")) > MAX_BODY_BYTES:
            return 413, json.dumps({"error": "body_too_large"})
        try:
            return app(request)
        except PermissionError:
            return 403, json.dumps({"error": "forbidden"})
        except Exception:
            log.exception("unhandled error on %s", request.path)
            return 500, json.dumps({"error": "internal"})
    return wrapped
