"""Park jobs that exhausted their attempts so operators can inspect and requeue."""
import json
import time
from dataclasses import dataclass


@dataclass
class DeadLetterRecord:
    job_id: int
    kind: str
    payload: dict
    attempts: int
    last_error: str
    parked_at: float


def park(db, job, error):
    record = DeadLetterRecord(job["id"], job["kind"], job["payload"], job["attempts"], repr(error), time.time())
    db.execute(
        "INSERT INTO dead_letters (job_id, kind, payload, attempts, last_error, parked_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (record.job_id, record.kind, json.dumps(record.payload), record.attempts, record.last_error, record.parked_at),
    )
    db.execute("UPDATE jobs SET state = 'dead' WHERE id = ?", (record.job_id,))
    return record


def requeue(db, job_id):
    """Operator action: give a parked job a fresh set of attempts."""
    db.execute("UPDATE jobs SET state = 'ready', attempts = 0, run_at = ? WHERE id = ?", (time.time(), job_id))
    db.execute("DELETE FROM dead_letters WHERE job_id = ?", (job_id,))
