"""Worker loop: claim, dispatch to a handler, ack or reschedule."""
import logging
import signal
import time

from . import queue, retry, dead_letter

log = logging.getLogger("ledgerline.worker")
HANDLERS = {}


def handler(kind):
    def register(fn):
        HANDLERS[kind] = fn
        return fn
    return register


class Worker:
    def __init__(self, db, worker_id, idle_sleep=1.0):
        self.db = db
        self.worker_id = worker_id
        self.idle_sleep = idle_sleep
        self.stopping = False
        signal.signal(signal.SIGTERM, self._stop)

    def _stop(self, *_):
        self.stopping = True

    def run_forever(self):
        while not self.stopping:
            job = queue.claim(self.db, self.worker_id)
            if job is None:
                time.sleep(self.idle_sleep)
                continue
            try:
                HANDLERS[job["kind"]](job["payload"])
                queue.ack(self.db, job["id"])
            except Exception as exc:
                log.warning("job %s failed: %r", job["id"], exc)
                if not retry.reschedule(self.db, job, exc, time.time()):
                    dead_letter.park(self.db, job, exc)
