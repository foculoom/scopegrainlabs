"""Cross site request forgery defence for cookie authenticated form posts."""
import hmac
import secrets

ERR_CSRF_ORIGIN_MISMATCH = "ERR_CSRF_ORIGIN_MISMATCH"
ERR_CSRF_TOKEN_INVALID = "ERR_CSRF_TOKEN_INVALID"
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def issue_form_token(session):
    token = session.get("csrf")
    if token is None:
        token = secrets.token_urlsafe(32)
        session["csrf"] = token
    return token


def check_request(method, headers, form, session, allowed_origins):
    """Return None when the post is allowed, otherwise an error code."""
    if method in SAFE_METHODS:
        return None
    origin = headers.get("Origin") or headers.get("Referer", "")
    if not any(origin.startswith(o) for o in allowed_origins):
        return ERR_CSRF_ORIGIN_MISMATCH
    expected = session.get("csrf", "")
    supplied = form.get("csrf_token", "")
    if not expected or not hmac.compare_digest(expected, supplied):
        return ERR_CSRF_TOKEN_INVALID
    return None
