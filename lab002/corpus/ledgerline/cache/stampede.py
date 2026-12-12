"""Collapse concurrent misses for one key into a single loader call."""
import threading


class _Call:
    def __init__(self):
        self.done = threading.Event()
        self.value = None
        self.error = None


class SingleFlightGroup:
    """Only the first caller for a key runs the loader; the others wait for its result."""

    def __init__(self):
        self._lock = threading.Lock()
        self._calls = {}

    def do(self, key, loader):
        with self._lock:
            call = self._calls.get(key)
            leader = call is None
            if leader:
                call = self._calls[key] = _Call()
        if not leader:
            call.done.wait()
            if call.error:
                raise call.error
            return call.value
        try:
            call.value = loader()
        except Exception as exc:
            call.error = exc
            raise
        finally:
            with self._lock:
                del self._calls[key]
            call.done.set()
        return call.value
