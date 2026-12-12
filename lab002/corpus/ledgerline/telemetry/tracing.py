"""W3C trace context propagation between ledgerline services."""
import os
import re

_TRACEPARENT = re.compile(r"^00-([0-9a-f]{32})-([0-9a-f]{16})-([0-9a-f]{2})$")


def new_span_id():
    return os.urandom(8).hex()


def parse_traceparent(header):
    match = _TRACEPARENT.match(header or "")
    if not match:
        return None
    trace_id, parent_id, flags = match.groups()
    if trace_id == "0" * 32 or parent_id == "0" * 16:
        return None
    return {"trace_id": trace_id, "parent_id": parent_id, "sampled": flags == "01"}


def child_headers(incoming_headers):
    """Continue the caller's trace, or start a new one, for an outgoing call."""
    ctx = parse_traceparent(incoming_headers.get("traceparent"))
    trace_id = ctx["trace_id"] if ctx else os.urandom(16).hex()
    sampled = "01" if (ctx is None or ctx["sampled"]) else "00"
    return {"traceparent": f"00-{trace_id}-{new_span_id()}-{sampled}"}
