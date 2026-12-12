"""Sortable prefixed identifiers such as acct_01HV... for public objects."""
import os
import time

_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
PREFIXES = {"account": "acct", "invoice": "inv", "charge": "ch", "event": "evt"}


def _encode(value, length):
    chars = []
    for _ in range(length):
        value, rem = divmod(value, 32)
        chars.append(_ALPHABET[rem])
    return "".join(reversed(chars))


def new_id(kind, now_ms=None):
    """48 bits of milliseconds then 80 random bits, Crockford base32 encoded."""
    now_ms = int(time.time() * 1000) if now_ms is None else now_ms
    rand = int.from_bytes(os.urandom(10), "big")
    return PREFIXES[kind] + "_" + _encode(now_ms, 10) + _encode(rand, 16)


def kind_of(public_id):
    prefix = public_id.split("_", 1)[0]
    for kind, p in PREFIXES.items():
        if p == prefix:
            return kind
    raise ValueError("unknown id prefix: " + prefix)
