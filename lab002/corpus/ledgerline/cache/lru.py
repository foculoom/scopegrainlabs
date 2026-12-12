"""In process LRU cache with a per entry time to live."""
import os
import time
from collections import OrderedDict

SGL_CACHE_TTL_S = float(os.environ.get("SGL_CACHE_TTL_S", "30"))


class TTLCache:
    def __init__(self, max_entries=10000, ttl_s=SGL_CACHE_TTL_S, clock=time.monotonic):
        self.max_entries = max_entries
        self.ttl_s = ttl_s
        self.clock = clock
        self._data = OrderedDict()

    def get(self, key, default=None):
        item = self._data.get(key)
        if item is None:
            return default
        value, expires = item
        if expires < self.clock():
            del self._data[key]
            return default
        self._data.move_to_end(key)
        return value

    def set(self, key, value):
        self._data[key] = (value, self.clock() + self.ttl_s)
        self._data.move_to_end(key)
        while len(self._data) > self.max_entries:
            self._data.popitem(last=False)

    def delete(self, key):
        self._data.pop(key, None)
