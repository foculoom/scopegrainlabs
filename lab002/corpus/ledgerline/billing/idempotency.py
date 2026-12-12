"""Idempotency keys for POST /charges so client resubmits do not create new charges."""
import hashlib
import json
import time

ERR_IDEMPOTENCY_KEY_MISMATCH = "ERR_IDEMPOTENCY_KEY_MISMATCH"
KEY_RETENTION_S = 24 * 3600


def fingerprint(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def run_once(db, key, payload, operation, clock=time.time):
    """Replay the stored response for a known key; reject a reused key with a new body."""
    fp = fingerprint(payload)
    row = db.execute(
        "SELECT fingerprint, response FROM idempotency WHERE key = ? AND created_at > ?",
        (key, clock() - KEY_RETENTION_S),
    ).fetchone()
    if row is not None:
        stored_fp, response = row
        if stored_fp != fp:
            return 422, {"error": ERR_IDEMPOTENCY_KEY_MISMATCH}
        return 200, json.loads(response)
    result = operation(payload)
    db.execute(
        "INSERT INTO idempotency (key, fingerprint, response, created_at) VALUES (?, ?, ?, ?)",
        (key, fp, json.dumps(result), clock()),
    )
    return 201, result
