"""Keyset pagination with opaque cursors for list endpoints."""
import base64
import json

DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 200


def encode_cursor(created_at, row_id):
    raw = json.dumps([created_at, row_id]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor):
    padded = cursor + "=" * (-len(cursor) % 4)
    created_at, row_id = json.loads(base64.urlsafe_b64decode(padded))
    return created_at, row_id


def page(db, table, account_id, cursor=None, limit=DEFAULT_PAGE_SIZE):
    """Stable ordering by (created_at, id) so concurrent inserts never shift a page."""
    limit = max(1, min(limit, MAX_PAGE_SIZE))
    params = [account_id]
    where = "account_id = ?"
    if cursor:
        created_at, row_id = decode_cursor(cursor)
        where += " AND (created_at, id) > (?, ?)"
        params += [created_at, row_id]
    rows = db.execute(
        f"SELECT id, created_at, data FROM {table} WHERE {where} ORDER BY created_at, id LIMIT ?",
        params + [limit + 1],
    ).fetchall()
    has_more = len(rows) > limit
    rows = rows[:limit]
    next_cursor = encode_cursor(rows[-1][1], rows[-1][0]) if has_more else None
    return {"data": [r[2] for r in rows], "next_cursor": next_cursor}
