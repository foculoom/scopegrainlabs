"""Classic token bucket for smoothing bursts on a single API key."""
import time


class TokenBucket:
    def __init__(self, capacity, refill_per_s, clock=time.monotonic):
        self.capacity = capacity
        self.refill_per_s = refill_per_s
        self.tokens = float(capacity)
        self.clock = clock
        self.updated = clock()

    def _refill(self):
        now = self.clock()
        self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.refill_per_s)
        self.updated = now

    def consume(self, n=1):
        self._refill()
        if self.tokens >= n:
            self.tokens -= n
            return True
        return False

    def retry_after_s(self, n=1):
        self._refill()
        missing = max(0.0, n - self.tokens)
        return missing / self.refill_per_s
