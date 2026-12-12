"""Transactional outbox: write domain rows and event rows in one commit, publish later."""
import json
import time

OUTBOX_BATCH_SIZE = 100


def record_event(conn, topic, body):
    """Call inside the same transaction as the state change it describes."""
    conn.execute("INSERT INTO outbox (topic, body, sent_at) VALUES (?, ?, NULL)", (topic, json.dumps(body)))


def relay(conn, publish):
    rows = conn.execute(
        "SELECT id, topic, body FROM outbox WHERE sent_at IS NULL ORDER BY id LIMIT ?",
        (OUTBOX_BATCH_SIZE,),
    ).fetchall()
    sent = 0
    for row_id, topic, body in rows:
        publish(topic, json.loads(body))
        conn.execute("UPDATE outbox SET sent_at = ? WHERE id = ?", (time.time(), row_id))
        sent += 1
    return sent


def purge_sent(conn, older_than_s=7 * 86400):
    conn.execute("DELETE FROM outbox WHERE sent_at IS NOT NULL AND sent_at < ?", (time.time() - older_than_s,))
