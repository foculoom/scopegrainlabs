"""Sliding window request counter used for the public 429 responses."""
import time
from collections import deque

WINDOW_S = 60


class SlidingWindowCounter:
    def __init__(self, limit, window_s=WINDOW_S, clock=time.monotonic):
        self.limit = limit
        self.window_s = window_s
        self.clock = clock
        self.hits = {}

    def allow(self, key):
        now = self.clock()
        q = self.hits.setdefault(key, deque())
        while q and q[0] <= now - self.window_s:
            q.popleft()
        if len(q) >= self.limit:
            return False, self.window_s - (now - q[0])
        q.append(now)
        return True, 0.0


def rate_limit_headers(limit, remaining, reset_s):
    return {
        "RateLimit-Limit": str(limit),
        "RateLimit-Remaining": str(max(0, remaining)),
        "RateLimit-Reset": str(int(reset_s)),
    }
