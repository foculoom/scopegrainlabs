"""Issue and check machine credentials for server to server calls."""
import hashlib
import hmac
import secrets

KEY_PREFIX = "llk_live_"
DISPLAY_CHARS = 6


def issue_key(db, account_id, label):
    raw = KEY_PREFIX + secrets.token_urlsafe(24)
    digest = hashlib.sha256(raw.encode()).hexdigest()
    db.execute(
        "INSERT INTO api_keys (account_id, label, digest, hint) VALUES (?, ?, ?, ?)",
        (account_id, label, digest, raw[-DISPLAY_CHARS:]),
    )
    return raw


def lookup_account(db, presented):
    if not presented.startswith(KEY_PREFIX):
        return None
    digest = hashlib.sha256(presented.encode()).hexdigest()
    row = db.execute(
        "SELECT account_id, digest FROM api_keys WHERE digest = ? AND revoked_at IS NULL",
        (digest,),
    ).fetchone()
    if row and hmac.compare_digest(row[1], digest):
        return row[0]
    return None


def revoke_key(db, account_id, hint):
    db.execute(
        "UPDATE api_keys SET revoked_at = CURRENT_TIMESTAMP WHERE account_id = ? AND hint = ?",
        (account_id, hint),
    )
