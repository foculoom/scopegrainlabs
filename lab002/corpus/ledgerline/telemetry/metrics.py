"""Prometheus style counters and histograms exposed on /metrics."""
import bisect
import threading

LATENCY_BUCKETS_MS = [5, 10, 25, 50, 100, 250, 500, 1000, 2500]


class Counter:
    def __init__(self, name):
        self.name = name
        self.values = {}
        self._lock = threading.Lock()

    def inc(self, labels=(), amount=1):
        with self._lock:
            self.values[labels] = self.values.get(labels, 0) + amount


class Histogram:
    def __init__(self, name, buckets=LATENCY_BUCKETS_MS):
        self.name = name
        self.buckets = buckets
        self.counts = [0] * (len(buckets) + 1)
        self.total = 0.0

    def observe(self, value_ms):
        self.counts[bisect.bisect_left(self.buckets, value_ms)] += 1
        self.total += value_ms

    def exposition(self):
        lines, running = [], 0
        for bound, count in zip(self.buckets + ["+Inf"], self.counts):
            running += count
            lines.append(f'{self.name}_bucket{{le="{bound}"}} {running}')
        lines.append(f"{self.name}_sum {self.total}")
        return "\n".join(lines)
