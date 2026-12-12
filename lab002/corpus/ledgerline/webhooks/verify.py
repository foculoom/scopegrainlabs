"""Check the HMAC signature header on inbound partner webhooks."""
import hashlib
import hmac
import time

SIGNATURE_HEADER = "X-Ledgerline-Signature"
TOLERANCE_S = 300


class InvalidSignature(Exception):
    pass


def compute_signature(secret, timestamp, body):
    signed = f"{timestamp}.".encode() + body
    return hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()


def verify_webhook_signature(headers, body, secret, now=None):
    """Header format: t=<unix seconds>,v1=<hex digest>. Raises InvalidSignature."""
    now = now or time.time()
    try:
        parts = dict(item.split("=", 1) for item in headers[SIGNATURE_HEADER].split(","))
        timestamp = int(parts["t"])
        supplied = parts["v1"]
    except (KeyError, ValueError):
        raise InvalidSignature("malformed signature header")
    if abs(now - timestamp) > TOLERANCE_S:
        raise InvalidSignature("timestamp outside tolerance")
    expected = compute_signature(secret, timestamp, body)
    if not hmac.compare_digest(expected, supplied):
        raise InvalidSignature("digest mismatch")
    return timestamp
