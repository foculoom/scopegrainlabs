"""Outbound webhook delivery to customer endpoints."""
import hashlib
import hmac
import json
import urllib.error
import urllib.request
import uuid

from ..jobs import retry

DELIVERY_HEADER = "X-Ledgerline-Delivery"
TIMEOUT_S = 10


def compute_delivery_signature(secret, body):
    return "v2=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


def deliver(endpoint_url, event_type, data, sign):
    body = json.dumps({"type": event_type, "data": data}).encode()
    delivery_id = str(uuid.uuid4())
    req = urllib.request.Request(endpoint_url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header(DELIVERY_HEADER, delivery_id)
    for name, value in sign(body).items():
        req.add_header(name, value)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:
            return delivery_id, resp.status
    except urllib.error.HTTPError as exc:
        return delivery_id, exc.code
    except (urllib.error.URLError, TimeoutError):
        return delivery_id, None


def needs_redelivery(status):
    """Network errors and 5xx answers are retried through the job queue; 4xx are not."""
    return status is None or status >= 500


def next_redelivery_delay_s(attempt):
    return retry.backoff_ms(attempt) / 1000.0
